"""Target temperature sensor: the curve value right now (+ offset)."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import UnitOfTemperature
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.event import async_track_time_change
from homeassistant.util import dt as dt_util

from . import TemperatureCurveConfigEntry
from .entity import CurveEntity
from .schedule import format_minute


async def async_setup_entry(
    hass: HomeAssistant,
    entry: TemperatureCurveConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([TargetTemperatureSensor(entry.runtime_data)])


class TargetTemperatureSensor(CurveEntity, SensorEntity):
    """Current target temperature, recalculated every minute."""

    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    # Card data, no need to bloat the recorder with it.
    _unrecorded_attributes = frozenset({"points", "min_temp", "max_temp", "precision"})

    def __init__(self, schedule) -> None:
        super().__init__(schedule, "target_temperature")
        self._attr_suggested_display_precision = 0 if schedule.precision >= 1 else 1

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(
            async_track_time_change(self.hass, self._tick, second=0)
        )

    @callback
    def _tick(self, _now: datetime) -> None:
        # No state_changed event is fired when the rounded value is unchanged.
        self.async_write_ha_state()

    @property
    def native_value(self) -> float:
        return self.schedule.target_value()

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        s = self.schedule
        now = dt_util.now()
        nxt = s.next_point(now)
        return {
            "active_preset": s.active_preset,
            "base_temperature": round(s.base_value(now), 2),
            "offset": s.offset,
            "next_point_time": format_minute(nxt[0]) if nxt else None,
            "next_point_temperature": nxt[1] if nxt else None,
            "points": [
                {"time": format_minute(p["t"]), "temperature": p["v"]}
                for p in s.points()
            ],
            "min_temp": s.min_temp,
            "max_temp": s.max_temp,
            "precision": s.precision,
        }
