"""Config flow for Bambu Filament Manager."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.const import CONF_NAME
from homeassistant.core import callback
from homeassistant.helpers import selector

from .const import (
    CONF_FINISHED_STATE,
    CONF_PRINT_STATUS_ENTITY,
    CONF_PRINT_WEIGHT_ENTITY,
    CONF_SLOT_COUNT,
    CONF_WEIGHT_ATTRIBUTE_PREFIX,
    DEFAULT_FINISHED_STATE,
    DEFAULT_SLOT_COUNT,
    DEFAULT_WEIGHT_ATTRIBUTE_PREFIX,
    DOMAIN,
)


def _schema(defaults: dict[str, Any]) -> vol.Schema:
    """Build the user-facing configuration schema."""
    status_key = vol.Required(CONF_PRINT_STATUS_ENTITY)
    weight_key = vol.Required(CONF_PRINT_WEIGHT_ENTITY)
    if defaults.get(CONF_PRINT_STATUS_ENTITY):
        status_key = vol.Required(
            CONF_PRINT_STATUS_ENTITY,
            default=defaults[CONF_PRINT_STATUS_ENTITY],
        )
    if defaults.get(CONF_PRINT_WEIGHT_ENTITY):
        weight_key = vol.Required(
            CONF_PRINT_WEIGHT_ENTITY,
            default=defaults[CONF_PRINT_WEIGHT_ENTITY],
        )
    return vol.Schema(
        {
            vol.Required(CONF_NAME, default=defaults.get(CONF_NAME, "Bambu printer")): selector.TextSelector(),
            status_key: selector.EntitySelector(
                selector.EntitySelectorConfig(domain="sensor")
            ),
            weight_key: selector.EntitySelector(
                selector.EntitySelectorConfig(domain="sensor")
            ),
            vol.Required(
                CONF_FINISHED_STATE,
                default=defaults.get(CONF_FINISHED_STATE, DEFAULT_FINISHED_STATE),
            ): selector.TextSelector(),
            vol.Required(
                CONF_SLOT_COUNT,
                default=defaults.get(CONF_SLOT_COUNT, DEFAULT_SLOT_COUNT),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=1, max=16, step=1, mode=selector.NumberSelectorMode.BOX
                )
            ),
            vol.Required(
                CONF_WEIGHT_ATTRIBUTE_PREFIX,
                default=defaults.get(
                    CONF_WEIGHT_ATTRIBUTE_PREFIX, DEFAULT_WEIGHT_ATTRIBUTE_PREFIX
                ),
            ): selector.TextSelector(),
        }
    )


class BambuFilamentManagerConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle setup through the Home Assistant UI."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Create a new manager instance."""
        if user_input is not None:
            status_entity = user_input[CONF_PRINT_STATUS_ENTITY]
            await self.async_set_unique_id(status_entity)
            self._abort_if_unique_id_configured()
            return self.async_create_entry(
                title=user_input[CONF_NAME], data=user_input
            )

        return self.async_show_form(step_id="user", data_schema=_schema({}))

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> config_entries.OptionsFlow:
        """Return the options flow."""
        return BambuFilamentManagerOptionsFlow(config_entry)


class BambuFilamentManagerOptionsFlow(config_entries.OptionsFlow):
    """Allow changing sensor and AMS settings."""

    def __init__(self, config_entry: config_entries.ConfigEntry) -> None:
        self.config_entry = config_entry

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Edit integration options."""
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)
        defaults = {**self.config_entry.data, **self.config_entry.options}
        return self.async_show_form(step_id="init", data_schema=_schema(defaults))
