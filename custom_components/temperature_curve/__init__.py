"""Temperature Curve: a 24h target temperature schedule with smooth transitions."""

from __future__ import annotations

from pathlib import Path

import voluptuous as vol

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.const import ATTR_ENTITY_ID, Platform
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv, entity_registry as er
from homeassistant.helpers.storage import Store
from homeassistant.helpers.typing import ConfigType

from .const import (
    ATTR_ACTIVATE,
    ATTR_NAME,
    ATTR_POINTS,
    ATTR_PRESET,
    ATTR_TEMPERATURE,
    ATTR_TIME,
    CARD_FILENAME,
    CARD_URL,
    DOMAIN,
    SERVICE_DELETE_PRESET,
    SERVICE_SAVE_PRESET,
    SERVICE_SET_POINTS,
    STORAGE_VERSION,
    VERSION,
)
from .schedule import CurveSchedule, storage_key

PLATFORMS: list[Platform] = [Platform.SENSOR, Platform.SELECT, Platform.NUMBER]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

type TemperatureCurveConfigEntry = ConfigEntry[CurveSchedule]

POINT_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_TIME): cv.time,
        vol.Required(ATTR_TEMPERATURE): vol.Coerce(float),
    }
)
POINTS_SCHEMA = vol.All(cv.ensure_list, [POINT_SCHEMA])

SET_POINTS_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_ENTITY_ID): cv.entity_id,
        vol.Required(ATTR_POINTS): POINTS_SCHEMA,
        vol.Optional(ATTR_PRESET): cv.string,
    }
)
SAVE_PRESET_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_ENTITY_ID): cv.entity_id,
        vol.Required(ATTR_NAME): cv.string,
        vol.Optional(ATTR_POINTS): POINTS_SCHEMA,
        vol.Optional(ATTR_ACTIVATE, default=True): cv.boolean,
    }
)
DELETE_PRESET_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_ENTITY_ID): cv.entity_id,
        vol.Required(ATTR_NAME): cv.string,
    }
)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Serve the bundled card and register domain services (once)."""
    await hass.http.async_register_static_paths(
        [
            StaticPathConfig(
                CARD_URL, str(Path(__file__).parent / "frontend" / CARD_FILENAME), True
            )
        ]
    )
    # Loaded on every dashboard, no manual Lovelace resource needed.
    add_extra_js_url(hass, f"{CARD_URL}?v={VERSION}")
    _async_register_services(hass)
    return True


async def async_setup_entry(
    hass: HomeAssistant, entry: TemperatureCurveConfigEntry
) -> bool:
    schedule = CurveSchedule(hass, entry)
    await schedule.async_load()
    entry.runtime_data = schedule
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    return True


async def _async_update_listener(
    hass: HomeAssistant, entry: TemperatureCurveConfigEntry
) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(
    hass: HomeAssistant, entry: TemperatureCurveConfigEntry
) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Delete the stored presets when the device is removed."""
    await Store(hass, STORAGE_VERSION, storage_key(entry.entry_id)).async_remove()


def _schedule_for(hass: HomeAssistant, call: ServiceCall) -> CurveSchedule:
    """Resolve any entity of a Temperature Curve device to its schedule."""
    entity_id = call.data[ATTR_ENTITY_ID]
    reg_entry = er.async_get(hass).async_get(entity_id)
    if reg_entry is None or reg_entry.platform != DOMAIN or not reg_entry.config_entry_id:
        raise ServiceValidationError(f"{entity_id} is not a Temperature Curve entity")
    entry = hass.config_entries.async_get_entry(reg_entry.config_entry_id)
    if entry is None or entry.state is not ConfigEntryState.LOADED:
        raise ServiceValidationError(f"{entity_id}: device is not loaded")
    return entry.runtime_data


def _async_register_services(hass: HomeAssistant) -> None:
    async def set_points(call: ServiceCall) -> None:
        schedule = _schedule_for(hass, call)
        points = schedule.normalize_points(call.data[ATTR_POINTS])
        await schedule.async_set_points(points, call.data.get(ATTR_PRESET))

    async def save_preset(call: ServiceCall) -> None:
        schedule = _schedule_for(hass, call)
        raw = call.data.get(ATTR_POINTS)
        points = schedule.normalize_points(raw) if raw is not None else None
        await schedule.async_save_preset(
            call.data[ATTR_NAME], points, call.data[ATTR_ACTIVATE]
        )

    async def delete_preset(call: ServiceCall) -> None:
        schedule = _schedule_for(hass, call)
        await schedule.async_delete_preset(call.data[ATTR_NAME])

    hass.services.async_register(
        DOMAIN, SERVICE_SET_POINTS, set_points, schema=SET_POINTS_SCHEMA
    )
    hass.services.async_register(
        DOMAIN, SERVICE_SAVE_PRESET, save_preset, schema=SAVE_PRESET_SCHEMA
    )
    hass.services.async_register(
        DOMAIN, SERVICE_DELETE_PRESET, delete_preset, schema=DELETE_PRESET_SCHEMA
    )
