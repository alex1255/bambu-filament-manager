"""Constants for the Bambu Filament Manager integration."""

from typing import Final

DOMAIN: Final = "bambu_filament_manager"
PLATFORMS: Final = ["sensor"]

CONF_PRINT_STATUS_ENTITY: Final = "print_status_entity"
CONF_PRINT_WEIGHT_ENTITY: Final = "print_weight_entity"
CONF_FINISHED_STATE: Final = "finished_state"
CONF_SLOT_COUNT: Final = "slot_count"
CONF_WEIGHT_ATTRIBUTE_PREFIX: Final = "weight_attribute_prefix"

DEFAULT_FINISHED_STATE: Final = "finish"
DEFAULT_SLOT_COUNT: Final = 4
DEFAULT_WEIGHT_ATTRIBUTE_PREFIX: Final = "AMS 1 Tray "

STORAGE_VERSION: Final = 1
STORAGE_KEY_PREFIX: Final = f"{DOMAIN}.storage"

SIGNAL_DATA_UPDATED: Final = f"{DOMAIN}_data_updated"
CARD_URL: Final = f"/{DOMAIN}/bambu-filament-manager-card.js"

SERVICE_CREATE_ROLL: Final = "create_roll"
SERVICE_UPDATE_ROLL: Final = "update_roll"
SERVICE_DELETE_ROLL: Final = "delete_roll"
SERVICE_ASSIGN_SLOT: Final = "assign_slot"
SERVICE_ADJUST_WEIGHT: Final = "adjust_weight"

ATTR_CONFIG_ENTRY_ID: Final = "config_entry_id"
