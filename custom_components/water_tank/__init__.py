
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.const import Platform

from . import mqtt
from .registry import DeviceRegistry

DOMAIN = "water_tank"
PLATFORMS = [
    Platform.SENSOR,
    Platform.BINARY_SENSOR,
]

_LOGGER = logging.getLogger(__name__)


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    """Set up the Water Tank Monitor integration."""
    return True


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
) -> bool:
    """Set up Water Tank Monitor from a config entry."""

    registry = DeviceRegistry(hass, entry.entry_id)
    await registry.async_load()

    unsubscribe_registration = await mqtt.async_setup_registration_listener(
        hass,
        registry,
    )

    unsubscribe_status = await mqtt.async_setup_device_status_listener(
        hass,
        registry,
    )

    hass.data.setdefault(DOMAIN, {})
    hass.data[DOMAIN][entry.entry_id] = {
        "registry": registry,
        "unsubscribe_registration": unsubscribe_registration,
        "unsubscribe_status": unsubscribe_status,
    }

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    _LOGGER.info(
        "Water Tank Monitor registration and status listeners started"
    )

    return True


async def async_unload_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
) -> bool:
    """Unload Water Tank Monitor."""

    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return False

    data = hass.data[DOMAIN].pop(entry.entry_id)

    data["unsubscribe_registration"]()
    data["unsubscribe_status"]()

    return True
