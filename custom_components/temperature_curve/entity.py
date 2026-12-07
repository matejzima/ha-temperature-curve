"""Shared base entity: one device per config entry, push updates from the schedule."""

from __future__ import annotations

from homeassistant.core import callback
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity import Entity

from .const import DOMAIN, VERSION
from .schedule import CurveSchedule


class CurveEntity(Entity):
    """Base for all Temperature Curve entities."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, schedule: CurveSchedule, key: str) -> None:
        self.schedule = schedule
        entry = schedule.entry
        self._attr_translation_key = key
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="Temperature Curve",
            model="24h target schedule",
            sw_version=VERSION,
            entry_type=DeviceEntryType.SERVICE,
        )

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self.schedule.async_add_listener(self._handle_update))

    @callback
    def _handle_update(self) -> None:
        self.async_write_ha_state()
