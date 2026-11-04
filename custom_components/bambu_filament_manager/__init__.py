"""Bambu Filament Manager integration."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import voluptuous as vol

from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_NAME
from homeassistant.core import Event, HomeAssistant, ServiceCall
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.event import async_track_state_change_event

from .const import (
    ATTR_CONFIG_ENTRY_ID,
    CARD_URL,
    CONF_FINISHED_STATE,
    CONF_PRINT_STATUS_ENTITY,
    CONF_PRINT_WEIGHT_ENTITY,
    CONF_SLOT_COUNT,
    CONF_WEIGHT_ATTRIBUTE_PREFIX,
    DEFAULT_FINISHED_STATE,
    DEFAULT_SLOT_COUNT,
    DEFAULT_WEIGHT_ATTRIBUTE_PREFIX,
    DOMAIN,
    PLATFORMS,
    SERVICE_ADJUST_WEIGHT,
    SERVICE_ASSIGN_SLOT,
    SERVICE_CREATE_ROLL,
    SERVICE_DELETE_ROLL,
    SERVICE_UPDATE_ROLL,
)
from .manager import FilamentManager
from .model import FilamentModelError
from .websocket import async_register as async_register_websocket

_LOGGER = logging.getLogger(__name__)


def _settings(entry: ConfigEntry) -> dict[str, Any]:
    return {**entry.data, **entry.options}


def _get_manager(hass: HomeAssistant, entry_id: str) -> FilamentManager:
    manager = hass.data.get(DOMAIN, {}).get(entry_id)
    if not isinstance(manager, FilamentManager):
        raise vol.Invalid(f"Bambu Filament Manager entry is not loaded: {entry_id}")
    return manager


async def async_setup(hass: HomeAssistant, config: dict[str, Any]) -> bool:
    """Register the frontend resource, WebSocket API and service actions."""
    domain_data = hass.data.setdefault(DOMAIN, {})
    if domain_data.get("_registered"):
        return True

    frontend_path = Path(__file__).parent / "frontend" / "bambu-filament-manager-card.js"
    await hass.http.async_register_static_paths(
        [StaticPathConfig(CARD_URL, str(frontend_path), cache_headers=False)]
    )
    async_register_websocket(hass)
    _register_services(hass)
    domain_data["_registered"] = True
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up one filament manager."""
    settings = _settings(entry)
    manager = FilamentManager(
        hass, entry, int(settings.get(CONF_SLOT_COUNT, DEFAULT_SLOT_COUNT))
    )
    await manager.async_load()
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = manager

    status_entity = settings[CONF_PRINT_STATUS_ENTITY]
    weight_entity = settings[CONF_PRINT_WEIGHT_ENTITY]
    finished_state = str(
        settings.get(CONF_FINISHED_STATE, DEFAULT_FINISHED_STATE)
    ).casefold()
    attribute_prefix = str(
        settings.get(CONF_WEIGHT_ATTRIBUTE_PREFIX, DEFAULT_WEIGHT_ATTRIBUTE_PREFIX)
    )

    async def _handle_status_event(event: Event) -> None:
        old_state = event.data.get("old_state")
        new_state = event.data.get("new_state")
        if new_state is None or str(new_state.state).casefold() != finished_state:
            return
        if old_state is not None and str(old_state.state).casefold() == finished_state:
            return

        weight_state = hass.states.get(weight_entity)
        if weight_state is None:
            _LOGGER.warning(
                "Cannot deduct filament because weight sensor %s is unavailable",
                weight_entity,
            )
            return
        slot_weights = {
            slot: weight_state.attributes.get(f"{attribute_prefix}{slot}")
            for slot in range(1, manager.inventory.slot_count + 1)
        }
        print_key = "|".join(
            (
                new_state.last_changed.isoformat(),
                new_state.context.id,
                repr(sorted(slot_weights.items())),
            )
        )
        source = next(
            (
                str(weight_state.attributes[key])
                for key in ("task_name", "subtask_name", "file", "filename")
                if weight_state.attributes.get(key)
            ),
            None,
        )
        result = await manager.async_deduct_print(
            print_key=print_key, slot_weights=slot_weights, source=source
        )
        if not result.get("duplicate"):
            _LOGGER.info(
                "Deducted %.1f g from %d assigned roll(s)",
                result["total"],
                len(result["deductions"]),
            )

    entry.async_on_unload(
        async_track_state_change_event(hass, [status_entity], _handle_status_event)
    )
    entry.async_on_unload(entry.add_update_listener(_async_reload_entry))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload one manager."""
    if await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        hass.data[DOMAIN].pop(entry.entry_id, None)
        return True
    return False


async def _async_reload_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    settings = _settings(entry)
    if settings.get(CONF_NAME) and entry.title != settings[CONF_NAME]:
        hass.config_entries.async_update_entry(entry, title=settings[CONF_NAME])
    await hass.config_entries.async_reload(entry.entry_id)


def _register_services(hass: HomeAssistant) -> None:
    async def _handle_service(call: ServiceCall) -> None:
        manager = _get_manager(hass, call.data[ATTR_CONFIG_ENTRY_ID])
        data = dict(call.data)
        data.pop(ATTR_CONFIG_ENTRY_ID)
        try:
            if call.service == SERVICE_CREATE_ROLL:
                await manager.async_mutate("create_roll", **data)
            elif call.service == SERVICE_UPDATE_ROLL:
                roll_id = data.pop("roll_id")
                await manager.async_mutate("update_roll", roll_id=roll_id, **data)
            elif call.service == SERVICE_DELETE_ROLL:
                await manager.async_mutate("delete_roll", **data)
            elif call.service == SERVICE_ASSIGN_SLOT:
                await manager.async_mutate("assign_slot", **data)
            elif call.service == SERVICE_ADJUST_WEIGHT:
                await manager.async_mutate("adjust_weight", **data)
        except FilamentModelError as err:
            raise vol.Invalid(str(err)) from err

    common = {vol.Required(ATTR_CONFIG_ENTRY_ID): cv.string}
    hass.services.async_register(
        DOMAIN,
        SERVICE_CREATE_ROLL,
        _handle_service,
        schema=vol.Schema(
            {
                **common,
                vol.Required("material"): cv.string,
                vol.Optional("manufacturer", default=""): cv.string,
                vol.Optional("color", default=""): cv.string,
                vol.Optional("color_hex", default="#808080"): cv.string,
                vol.Required("initial_weight"): vol.Coerce(float),
                vol.Optional("slot"): vol.Coerce(int),
            }
        ),
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_UPDATE_ROLL,
        _handle_service,
        schema=vol.Schema(
            {
                **common,
                vol.Required("roll_id"): cv.string,
                vol.Optional("material"): cv.string,
                vol.Optional("manufacturer"): cv.string,
                vol.Optional("color"): cv.string,
                vol.Optional("color_hex"): cv.string,
                vol.Optional("initial_weight"): vol.Coerce(float),
                vol.Optional("remaining_weight"): vol.Coerce(float),
            }
        ),
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_DELETE_ROLL,
        _handle_service,
        schema=vol.Schema({**common, vol.Required("roll_id"): cv.string}),
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_ASSIGN_SLOT,
        _handle_service,
        schema=vol.Schema(
            {
                **common,
                vol.Required("slot"): vol.Coerce(int),
                vol.Optional("roll_id"): vol.Any(None, cv.string),
            }
        ),
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_ADJUST_WEIGHT,
        _handle_service,
        schema=vol.Schema(
            {
                **common,
                vol.Required("roll_id"): cv.string,
                vol.Optional("remaining_weight"): vol.Coerce(float),
                vol.Optional("delta"): vol.Coerce(float),
            }
        ),
    )
