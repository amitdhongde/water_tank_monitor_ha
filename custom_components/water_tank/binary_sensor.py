
"""Heartbeat connectivity sensors for Water Tank Monitor devices."""

from datetime import timedelta

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.const import EntityCategory
from homeassistant.core import callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.util import dt as dt_util

from . import DOMAIN
from .registry import DEVICE_UPDATED_SIGNAL


DEFAULT_OFFLINE_TIMEOUT_MINUTES = 5


async def async_setup_entry(hass, entry, async_add_entities):
    """Set up heartbeat sensors for registered devices."""

    registry = hass.data[DOMAIN][entry.entry_id]["registry"]
    entities = {}

    @callback
    def add_device_entity(unique_id):
        """Create a heartbeat sensor for a device."""

        if unique_id in entities:
            return

        if unique_id not in registry.devices:
            return

        entity = DeviceHeartbeatSensor(unique_id, entry)
        entities[unique_id] = entity
        async_add_entities([entity])

    @callback
    def handle_device_update(unique_id):
        """Handle registration and status updates."""

        if unique_id not in entities:
            add_device_entity(unique_id)
        else:
            entities[unique_id].async_write_ha_state()

    # Create sensors for devices already registered.
    for unique_id in registry.devices:
        add_device_entity(unique_id)

    # Listen for newly registered devices and heartbeat updates.
    unsubscribe = async_dispatcher_connect(
        hass,
        DEVICE_UPDATED_SIGNAL,
        handle_device_update,
    )
    entry.async_on_unload(unsubscribe)

    # Re-evaluate connectivity as time passes, even without MQTT messages.
    @callback
    def refresh_heartbeat_sensors(now):
        """Refresh all heartbeat sensors."""
        for entity in entities.values():
            entity.async_write_ha_state()

    unsubscribe_timer = async_track_time_interval(
        hass,
        refresh_heartbeat_sensors,
        timedelta(seconds=30),
    )
    entry.async_on_unload(unsubscribe_timer)


class DeviceHeartbeatSensor(BinarySensorEntity):
    """Heartbeat connectivity sensor for an ESP device."""

    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, device_id, entry):
        """Initialize the heartbeat sensor."""

        self._device_id = device_id
        self._entry = entry
        self._attr_name = "Connectivity"
        self._attr_unique_id = f"{device_id}_connectivity"

    @property
    def device_info(self):
        """Return device registry information."""

        return DeviceInfo(
            identifiers={(DOMAIN, self._device_id)},
            name=f"Water Tank Monitor {self._device_id}",
            manufacturer="DIY",
            model="Water Tank Monitor",
        )

    @property
    def is_on(self):
        """Return whether the device heartbeat is recent."""

        registry = self.hass.data[DOMAIN][self._entry.entry_id]["registry"]
        device = registry.devices.get(self._device_id)

        if device is None:
            return False

        last_seen = dt_util.parse_datetime(device.get("last_seen", ""))

        if last_seen is None:
            return False

        last_seen = dt_util.as_utc(last_seen)

        timeout_minutes = self._entry.options.get(
            "offline_timeout_minutes",
            DEFAULT_OFFLINE_TIMEOUT_MINUTES,
        )

        elapsed = dt_util.utcnow() - last_seen

        return elapsed <= timedelta(minutes=timeout_minutes)
