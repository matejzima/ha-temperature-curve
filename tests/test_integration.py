"""End-to-end tests against a real Home Assistant core (pytest-homeassistant-custom-component)."""

from unittest.mock import patch

import pytest

from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import ServiceValidationError

from custom_components.temperature_curve.const import DOMAIN

SENSOR = "sensor.living_room_target_temperature"
SELECT = "select.living_room_preset"
NUMBER = "number.living_room_offset"


@pytest.fixture(autouse=True)
def _custom(enable_custom_integrations):
    yield


@pytest.fixture
async def setup(hass: HomeAssistant, freezer):
    await hass.config.async_set_time_zone("Europe/Prague")
    freezer.move_to("2026-12-07T06:00:00+00:00")  # 07:00 Prague
    # The card registration needs the real frontend/http stack; not under test here.
    hass.config.components.add("frontend")
    hass.config.components.add("http")
    with (
        patch("custom_components.temperature_curve.add_extra_js_url"),
        patch.object(hass, "http", create=True) as http,
    ):
        http.async_register_static_paths = _async_noop
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_USER}
        )
        assert result["type"] is FlowResultType.FORM
        bad = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {"name": "Living room", "min_temp": 25, "max_temp": 20, "precision": "0.1"},
        )
        assert bad["errors"] == {"base": "min_max"}
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {"name": "Living room", "min_temp": 5, "max_temp": 30, "precision": "0.1"},
        )
        assert result["type"] is FlowResultType.CREATE_ENTRY
        await hass.async_block_till_done()
        yield result["result"]


async def _async_noop(*_a, **_k):
    return None


async def test_entities_and_default_curve(hass: HomeAssistant, setup, freezer):
    st = hass.states.get(SENSOR)
    assert float(st.state) == 21.0  # 07:00 sits on the 06:30-21:30 plateau
    assert st.attributes["active_preset"] == "Default"
    assert st.attributes["next_point_time"] == "21:30"
    assert hass.states.get(SELECT).attributes["options"] == ["Default"]
    assert float(hass.states.get(NUMBER).state) == 0.0

    # Mid-ramp: 06:00 Prague is halfway 18.5 -> 21.0, recalculated by the minute tick
    freezer.move_to("2026-12-08T04:59:00+00:00")  # next day 05:59, tick -> 06:00
    await _tick(hass, freezer)
    assert 19.6 <= float(hass.states.get(SENSOR).state) <= 19.9


async def _tick(hass, freezer):
    from pytest_homeassistant_custom_component.common import async_fire_time_changed

    freezer.tick(60)
    async_fire_time_changed(hass)
    await hass.async_block_till_done()


async def test_services_presets_offset(hass: HomeAssistant, setup):
    await hass.services.async_call(
        DOMAIN,
        "set_points",
        {
            "entity_id": SENSOR,
            "points": [
                {"time": "06:00", "temperature": 22},
                {"time": "22:00", "temperature": 17},
            ],
        },
        blocking=True,
    )
    st = hass.states.get(SENSOR)
    assert st.attributes["points"] == [
        {"time": "06:00", "temperature": 22.0},
        {"time": "22:00", "temperature": 17.0},
    ]
    assert 17.0 < float(st.state) <= 22.0

    await hass.services.async_call(
        DOMAIN,
        "save_preset",
        {"entity_id": SELECT, "name": "Holiday", "points": [{"time": "08:00", "temperature": 19}]},
        blocking=True,
    )
    assert hass.states.get(SELECT).state == "Holiday"
    assert hass.states.get(SELECT).attributes["options"] == ["Default", "Holiday"]
    assert float(hass.states.get(SENSOR).state) == 19.0

    await hass.services.async_call(
        "number", "set_value", {"entity_id": NUMBER, "value": 1.5}, blocking=True
    )
    assert float(hass.states.get(SENSOR).state) == 20.5

    await hass.services.async_call(
        "select", "select_option", {"entity_id": SELECT, "option": "Default"}, blocking=True
    )
    assert hass.states.get(SENSOR).attributes["active_preset"] == "Default"

    await hass.services.async_call(
        DOMAIN, "delete_preset", {"entity_id": SENSOR, "name": "Holiday"}, blocking=True
    )
    assert hass.states.get(SELECT).attributes["options"] == ["Default"]

    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN, "delete_preset", {"entity_id": SENSOR, "name": "Default"}, blocking=True
        )
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN,
            "set_points",
            {"entity_id": SENSOR, "points": [{"time": "06:00", "temperature": 40}]},
            blocking=True,
        )
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN,
            "set_points",
            {
                "entity_id": SENSOR,
                "points": [
                    {"time": "06:00", "temperature": 20},
                    {"time": "06:00", "temperature": 21},
                ],
            },
            blocking=True,
        )


async def test_options_and_persistence(hass: HomeAssistant, setup):
    entry = setup
    await hass.services.async_call(
        DOMAIN,
        "save_preset",
        {"entity_id": SENSOR, "name": "Eco", "points": [{"time": "00:00", "temperature": 17.3}]},
        blocking=True,
    )
    with patch("custom_components.temperature_curve.add_extra_js_url"):
        result = await hass.config_entries.options.async_init(entry.entry_id)
        result = await hass.config_entries.options.async_configure(
            result["flow_id"], {"min_temp": 5, "max_temp": 30, "precision": "0.5"}
        )
        assert result["type"] is FlowResultType.CREATE_ENTRY
        await hass.async_block_till_done()
    # Reloaded from storage: preset survived, rounding now 0.5
    st = hass.states.get(SENSOR)
    assert st.attributes["active_preset"] == "Eco"
    assert float(st.state) == 17.5
