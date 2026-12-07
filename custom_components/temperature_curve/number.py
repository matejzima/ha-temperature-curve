"""Offset: shifts the whole curve up or down (eco / comfort)."""

from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import TemperatureCurveConfigEntry
from .const import OFFSET_MAX, OFFSET_MIN, OFFSET_STEP
from .entity import CurveEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: TemperatureCurveConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([OffsetNumber(entry.runtime_data)])


class OffsetNumber(CurveEntity, NumberEntity):
    """Temperature delta added to the curve. No device_class: it's a delta,
    so it must not be unit-converted like an absolute temperature."""

    _attr_icon = "mdi:thermometer-plus"
    _attr_native_min_value = OFFSET_MIN
    _attr_native_max_value = OFFSET_MAX
    _attr_native_step = OFFSET_STEP
    _attr_native_unit_of_measurement = "°C"
    _attr_mode = NumberMode.SLIDER

    def __init__(self, schedule) -> None:
        super().__init__(schedule, "offset")

    @property
    def native_value(self) -> float:
        return self.schedule.offset

    async def async_set_native_value(self, value: float) -> None:
        await self.schedule.async_set_offset(value)
