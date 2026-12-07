"""Config + options flow: one entry = one Temperature Curve device."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.const import CONF_NAME
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
)

from .const import (
    CONF_MAX_TEMP,
    CONF_MIN_TEMP,
    CONF_PRECISION,
    DEFAULT_MAX_TEMP,
    DEFAULT_MIN_TEMP,
    DEFAULT_PRECISION,
    DOMAIN,
    PRECISION_OPTIONS,
)

_TEMP_SELECTOR = NumberSelector(
    NumberSelectorConfig(
        min=-20, max=50, step=0.5, mode=NumberSelectorMode.BOX, unit_of_measurement="°C"
    )
)


def _limits_schema() -> dict:
    return {
        vol.Required(CONF_MIN_TEMP, default=DEFAULT_MIN_TEMP): _TEMP_SELECTOR,
        vol.Required(CONF_MAX_TEMP, default=DEFAULT_MAX_TEMP): _TEMP_SELECTOR,
        vol.Required(CONF_PRECISION, default=str(DEFAULT_PRECISION)): SelectSelector(
            SelectSelectorConfig(
                options=PRECISION_OPTIONS, mode=SelectSelectorMode.DROPDOWN
            )
        ),
    }


def _clean(user_input: dict[str, Any]) -> tuple[dict[str, float], dict[str, str]]:
    options = {
        CONF_MIN_TEMP: float(user_input[CONF_MIN_TEMP]),
        CONF_MAX_TEMP: float(user_input[CONF_MAX_TEMP]),
        CONF_PRECISION: float(user_input[CONF_PRECISION]),
    }
    errors = {}
    if options[CONF_MIN_TEMP] >= options[CONF_MAX_TEMP]:
        errors["base"] = "min_max"
    return options, errors


class TemperatureCurveConfigFlow(ConfigFlow, domain=DOMAIN):
    """Create a new curve device."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        schema = vol.Schema({vol.Required(CONF_NAME): TextSelector(), **_limits_schema()})
        if user_input is not None:
            options, errors = _clean(user_input)
            if not errors:
                return self.async_create_entry(
                    title=user_input[CONF_NAME], data={}, options=options
                )
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(schema, user_input),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return TemperatureCurveOptionsFlow()


class TemperatureCurveOptionsFlow(OptionsFlow):
    """Change min/max/precision. Presets are edited in the card or via services."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            options, errors = _clean(user_input)
            if not errors:
                return self.async_create_entry(data=options)
        current = {
            **self.config_entry.options,
            CONF_PRECISION: _precision_str(
                self.config_entry.options.get(CONF_PRECISION, DEFAULT_PRECISION)
            ),
        }
        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(
                vol.Schema(_limits_schema()), user_input or current
            ),
            errors=errors,
        )


def _precision_str(value: float) -> str:
    """0.1 -> '0.1', 1.0 -> '1' (matches PRECISION_OPTIONS)."""
    return f"{value:g}"
