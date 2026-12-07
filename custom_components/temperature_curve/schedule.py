"""Runtime state of one Temperature Curve device (presets, offset, storage)."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from datetime import datetime, time
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from . import curve
from .const import (
    CONF_MAX_TEMP,
    CONF_MIN_TEMP,
    CONF_PRECISION,
    DAY_MINUTES,
    DEFAULT_MAX_TEMP,
    DEFAULT_MIN_TEMP,
    DEFAULT_POINTS,
    DEFAULT_PRECISION,
    DEFAULT_PRESET,
    DOMAIN,
    MAX_POINTS,
    OFFSET_MAX,
    OFFSET_MIN,
    STORAGE_VERSION,
)


def storage_key(entry_id: str) -> str:
    """Storage file name for one config entry (.storage/temperature_curve.<id>)."""
    return f"{DOMAIN}.{entry_id}"


def minute_of_day(now: datetime) -> float:
    """Wall-clock minute of day, including seconds."""
    return now.hour * 60 + now.minute + now.second / 60


def format_minute(minute: float) -> str:
    """Minute of day -> 'HH:MM'."""
    m = int(minute) % DAY_MINUTES
    return f"{m // 60:02d}:{m % 60:02d}"


class CurveSchedule:
    """Presets, active preset and offset of one device, persisted in .storage."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self._store: Store[dict[str, Any]] = Store(
            hass, STORAGE_VERSION, storage_key(entry.entry_id)
        )
        self._data: dict[str, Any] = {}
        self._listeners: list[CALLBACK_TYPE] = []

    # ---------------------------------------------------------------- config
    def _opt(self, key: str, default: float) -> float:
        return float(self.entry.options.get(key, self.entry.data.get(key, default)))

    @property
    def min_temp(self) -> float:
        return self._opt(CONF_MIN_TEMP, DEFAULT_MIN_TEMP)

    @property
    def max_temp(self) -> float:
        return self._opt(CONF_MAX_TEMP, DEFAULT_MAX_TEMP)

    @property
    def precision(self) -> float:
        return self._opt(CONF_PRECISION, DEFAULT_PRECISION)

    # ----------------------------------------------------------------- state
    @property
    def preset_names(self) -> list[str]:
        return list(self._data["presets"])

    @property
    def active_preset(self) -> str:
        return self._data["active_preset"]

    @property
    def offset(self) -> float:
        return float(self._data.get("offset", 0.0))

    def points(self, preset: str | None = None) -> list[dict[str, float]]:
        """Points of a preset as stored: [{'t': minute, 'v': temp}], sorted."""
        return list(self._data["presets"][preset or self.active_preset])

    def _tuples(self) -> list[tuple[float, float]]:
        return [(p["t"], p["v"]) for p in self.points()]

    def base_value(self, now: datetime | None = None) -> float:
        """Curve value without offset, unrounded."""
        now = now or dt_util.now()
        return curve.evaluate(self._tuples(), minute_of_day(now))

    def target_value(self, now: datetime | None = None) -> float:
        """Curve + offset, clamped to min/max and rounded to the precision."""
        value = self.base_value(now) + self.offset
        value = min(max(value, self.min_temp), self.max_temp)
        step = self.precision
        return round(round(value / step) * step, 2)

    def next_point(self, now: datetime | None = None) -> tuple[float, float] | None:
        now = now or dt_util.now()
        return curve.next_point(self._tuples(), minute_of_day(now))

    # ------------------------------------------------------------- lifecycle
    async def async_load(self) -> None:
        stored = await self._store.async_load()
        if not stored or not stored.get("presets"):
            stored = {
                "active_preset": DEFAULT_PRESET,
                "offset": 0.0,
                "presets": {DEFAULT_PRESET: [dict(p) for p in DEFAULT_POINTS]},
            }
            await self._store.async_save(stored)
        if stored.get("active_preset") not in stored["presets"]:
            stored["active_preset"] = next(iter(stored["presets"]))
        self._data = stored

    @callback
    def async_add_listener(self, update: CALLBACK_TYPE) -> Callable[[], None]:
        """Register an entity callback, returns the remover."""
        self._listeners.append(update)

        @callback
        def _remove() -> None:
            self._listeners.remove(update)

        return _remove

    async def _async_commit(self) -> None:
        await self._store.async_save(self._data)
        for update in list(self._listeners):
            update()

    # --------------------------------------------------------------- writers
    def normalize_points(
        self, raw: Iterable[Mapping[str, Any]]
    ) -> list[dict[str, float]]:
        """Validate service input [{'time': time|str, 'temperature': float}]."""
        result: dict[int, float] = {}
        for item in raw:
            t_raw = item["time"]
            if isinstance(t_raw, time):
                minute = t_raw.hour * 60 + t_raw.minute
            else:  # already minutes (internal callers)
                minute = int(t_raw)
            if not 0 <= minute < DAY_MINUTES:
                raise ServiceValidationError(f"Time out of range: {t_raw}")
            temp = float(item["temperature"])
            if not self.min_temp <= temp <= self.max_temp:
                raise ServiceValidationError(
                    f"Temperature {temp} at {format_minute(minute)} is outside "
                    f"{self.min_temp}..{self.max_temp}"
                )
            if minute in result:
                raise ServiceValidationError(
                    f"Duplicate point at {format_minute(minute)}"
                )
            result[minute] = round(temp, 2)
        if not result:
            raise ServiceValidationError("At least one point is required")
        if len(result) > MAX_POINTS:
            raise ServiceValidationError(f"Max {MAX_POINTS} points per preset")
        return [{"t": t, "v": v} for t, v in sorted(result.items())]

    def _check_preset(self, name: str) -> None:
        if name not in self._data["presets"]:
            raise ServiceValidationError(f"Unknown preset: {name}")

    async def async_set_points(
        self, points: list[dict[str, float]], preset: str | None = None
    ) -> None:
        name = preset or self.active_preset
        self._check_preset(name)
        self._data["presets"][name] = points
        await self._async_commit()

    async def async_save_preset(
        self, name: str, points: list[dict[str, float]] | None, activate: bool
    ) -> None:
        name = name.strip()
        if not name:
            raise ServiceValidationError("Preset name can't be empty")
        self._data["presets"][name] = points if points is not None else self.points()
        if activate:
            self._data["active_preset"] = name
        await self._async_commit()

    async def async_delete_preset(self, name: str) -> None:
        self._check_preset(name)
        if len(self._data["presets"]) == 1:
            raise ServiceValidationError("Can't delete the last preset")
        del self._data["presets"][name]
        if self._data["active_preset"] == name:
            self._data["active_preset"] = next(iter(self._data["presets"]))
        await self._async_commit()

    async def async_set_active(self, name: str) -> None:
        self._check_preset(name)
        self._data["active_preset"] = name
        await self._async_commit()

    async def async_set_offset(self, value: float) -> None:
        self._data["offset"] = round(min(max(value, OFFSET_MIN), OFFSET_MAX), 2)
        await self._async_commit()
