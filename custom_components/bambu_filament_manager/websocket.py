"""WebSocket API used by the dashboard card."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback

from .const import DOMAIN
from .manager import FilamentManager
from .model import FilamentModelError


def _manager(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> FilamentManager | None:
    manager = hass.data.get(DOMAIN, {}).get(msg["config_entry_id"])
    if manager is None:
        connection.send_error(msg["id"], "not_loaded", "Manager is not loaded")
    return manager


def _send_model_error(
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    err: FilamentModelError,
) -> None:
    connection.send_error(msg["id"], "invalid_operation", str(err))


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/entries"})
@callback
def ws_entries(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """List loaded manager entries."""
    entries = [
        {"entry_id": entry.entry_id, "title": entry.title}
        for entry in hass.config_entries.async_entries(DOMAIN)
        if entry.entry_id in hass.data.get(DOMAIN, {})
    ]
    connection.send_result(msg["id"], entries)


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/list",
        vol.Required("config_entry_id"): str,
    }
)
@callback
def ws_list(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Return the inventory."""
    manager = _manager(hass, connection, msg)
    if manager:
        connection.send_result(msg["id"], manager.summary())


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/create_roll",
        vol.Required("config_entry_id"): str,
        vol.Required("material"): str,
        vol.Optional("manufacturer", default=""): str,
        vol.Optional("color", default=""): str,
        vol.Optional("color_hex", default="#808080"): str,
        vol.Required("initial_weight"): vol.Coerce(float),
        vol.Optional("slot"): vol.Any(None, vol.Coerce(int)),
    }
)
@websocket_api.async_response
async def ws_create_roll(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Create a roll."""
    connection.require_admin()
    manager = _manager(hass, connection, msg)
    if not manager:
        return
    try:
        result = await manager.async_mutate(
            "create_roll",
            material=msg["material"],
            manufacturer=msg["manufacturer"],
            color=msg["color"],
            color_hex=msg["color_hex"],
            initial_weight=msg["initial_weight"],
            slot=msg.get("slot"),
        )
    except FilamentModelError as err:
        _send_model_error(connection, msg, err)
        return
    connection.send_result(msg["id"], result)


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/update_roll",
        vol.Required("config_entry_id"): str,
        vol.Required("roll_id"): str,
        vol.Optional("material"): str,
        vol.Optional("manufacturer"): str,
        vol.Optional("color"): str,
        vol.Optional("color_hex"): str,
        vol.Optional("initial_weight"): vol.Coerce(float),
        vol.Optional("remaining_weight"): vol.Coerce(float),
    }
)
@websocket_api.async_response
async def ws_update_roll(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Update a roll."""
    connection.require_admin()
    manager = _manager(hass, connection, msg)
    if not manager:
        return
    changes = {
        key: msg[key]
        for key in (
            "material",
            "manufacturer",
            "color",
            "color_hex",
            "initial_weight",
            "remaining_weight",
        )
        if key in msg
    }
    try:
        result = await manager.async_mutate(
            "update_roll", roll_id=msg["roll_id"], **changes
        )
    except FilamentModelError as err:
        _send_model_error(connection, msg, err)
        return
    connection.send_result(msg["id"], result)


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/delete_roll",
        vol.Required("config_entry_id"): str,
        vol.Required("roll_id"): str,
    }
)
@websocket_api.async_response
async def ws_delete_roll(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Delete a roll."""
    connection.require_admin()
    manager = _manager(hass, connection, msg)
    if not manager:
        return
    try:
        await manager.async_mutate("delete_roll", roll_id=msg["roll_id"])
    except FilamentModelError as err:
        _send_model_error(connection, msg, err)
        return
    connection.send_result(msg["id"], {"success": True})


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/assign_slot",
        vol.Required("config_entry_id"): str,
        vol.Required("slot"): vol.Coerce(int),
        vol.Optional("roll_id"): vol.Any(None, str),
    }
)
@websocket_api.async_response
async def ws_assign_slot(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Assign or clear an AMS slot."""
    connection.require_admin()
    manager = _manager(hass, connection, msg)
    if not manager:
        return
    try:
        await manager.async_mutate(
            "assign_slot", slot=msg["slot"], roll_id=msg.get("roll_id")
        )
    except FilamentModelError as err:
        _send_model_error(connection, msg, err)
        return
    connection.send_result(msg["id"], {"success": True})


def async_register(hass: HomeAssistant) -> None:
    """Register all WebSocket commands."""
    websocket_api.async_register_command(hass, ws_entries)
    websocket_api.async_register_command(hass, ws_list)
    websocket_api.async_register_command(hass, ws_create_roll)
    websocket_api.async_register_command(hass, ws_update_roll)
    websocket_api.async_register_command(hass, ws_delete_roll)
    websocket_api.async_register_command(hass, ws_assign_slot)
