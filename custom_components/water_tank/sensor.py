
"""Diagnostic sensors for Water Tank Monitor devices."""

from datetime import datetime

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
)
from homeassistant.const import EntityCategory
from homeassistant.core import callback
from homeassistant.helpers.dispatcher import (
    async_dispatcher_connect,
)
from homeassistant.helpers.entity import DeviceInfo

from . import DOMAIN
from .registry import DEVICE_UPDATED_SIGNAL


async def async_setup_entry(hass, entry, async_add_entities):
    """Set up diagnostic sensors for Water Tank Monitor devices."""

    registry = hass.data[DOMAIN][entry.entry_id]["registry"]
    entities = {}

    @callback
    def add_device_entities(unique_id):
        """Create diagnostic entities for a device."""

        if unique_id in entities:
            return

        device = registry.devices.get(unique_id)
        if device is None:
            return

        device_entities = [
            DeviceDiagnosticSensor(unique_id, "last_seen", "Last seen"),
            DeviceDiagnosticSensor(
                unique_id, "firmware_version", "Firmware version"
            ),
            DeviceDiagnosticSensor(
                unique_id, "registration_status", "Registration status"
            ),
            DeviceDiagnosticSensor(
                unique_id, "assigned_tank", "Assigned tank"
            ),
            DeviceDiagnosticSensor(
                unique_id, "config_version", "Configured version"
            ),
            DeviceDiagnosticSensor(
                unique_id,
                "reported_config_version",
                "Reported configuration version",
            ),
            DeviceDiagnosticSensor(
                unique_id, "config_status", "Configuration status"
            ),
            DeviceDiagnosticSensor(
                unique_id,
                "config_ack_at",
                "Last configuration acknowledgement",
            ),
        ]

        entities[unique_id] = device_entities
        async_add_entities(device_entities)

    @callback
    def handle_device_update(unique_id):
        """Handle registry updates for a device."""

        if unique_id not in entities:
            add_device_entities(unique_id)
            return

        for entity in entities[unique_id]:
            entity.async_write_ha_state()

    # Create entities for devices already in the registry.
    for unique_id in registry.devices:
        add_device_entities(unique_id)

    # Listen for updates and newly registered devices.
    unsubscribe = async_dispatcher_connect(
        hass,
        DEVICE_UPDATED_SIGNAL,
        handle_device_update,
    )

    # Clean up the listener when the platform is unloaded.
    entry.async_on_unload(unsubscribe)


class DeviceDiagnosticSensor(SensorEntity):
    """Diagnostic sensor for a Water Tank Monitor device."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, device_id, field, name):
        """Initialize the diagnostic sensor."""

        self._device_id = device_id
        self._field = field
        self._attr_name = name
        self._attr_unique_id = f"{device_id}_{field}"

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
    def native_value(self):
        """Return the current diagnostic value."""

        device = None

        for entry_data in self.hass.data[DOMAIN].values():
            device = entry_data["registry"].devices.get(self._device_id)
            if device is not None:
                break

        if device is None:
            return None

        value = device.get(self._field)

        if self._field in ("last_seen", "config_ack_at") and value:
            try:
                return datetime.fromisoformat(value)
            except (TypeError, ValueError):
                return None

        return value

    @property
    def device_class(self):
        """Return the sensor device class where applicable."""

        if self._field in ("last_seen", "config_ack_at"):
            return SensorDeviceClass.TIMESTAMP

        return None
