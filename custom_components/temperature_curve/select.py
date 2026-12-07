"""Preset dropdown: picks which saved curve is active."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import TemperatureCurveConfigEntry
from .entity import CurveEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: TemperatureCurveConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([PresetSelect(entry.runtime_data)])


class PresetSelect(CurveEntity, SelectEntity):
    """Active preset. Options are the saved preset names."""

    _attr_icon = "mdi:chart-bell-curve-cumulative"

    def __init__(self, schedule) -> None:
        super().__init__(schedule, "preset")

    @property
    def options(self) -> list[str]:
        return self.schedule.preset_names

    @property
    def current_option(self) -> str:
        return self.schedule.active_preset

    async def async_select_option(self, option: str) -> None:
        await self.schedule.async_set_active(option)
