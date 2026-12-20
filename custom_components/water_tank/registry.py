
import logging

from homeassistant.helpers.storage import Store
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.util import dt as dt_util

_LOGGER = logging.getLogger(__name__)

STORE_VERSION = 1


def device_updated_signal(unique_id):
    """Return the update signal for a specific device."""
    return f"water_tank_device_updated_{unique_id}"


DEVICE_UPDATED_SIGNAL = "water_tank_device_updated"


class DeviceRegistry:
    """Persistent registry of water tank devices."""

    def __init__(self, hass, entry_id):
        self.hass = hass
        self.store = Store(
            hass,
            STORE_VERSION,
            f"water_tank_registry_{entry_id}",
        )
        self.devices = {}

    async def async_load(self):
        """Load registered devices from persistent storage."""
        self.devices = await self.store.async_load() or {}

    def _notify_device_updated(self, unique_id):
        """Notify listeners that a device record has changed."""
        async_dispatcher_send(
            self.hass,
            DEVICE_UPDATED_SIGNAL,
            unique_id,
        )

    async def async_process_registration(self, payload):
        """Process a device registration announcement."""

        if not isinstance(payload, dict):
            return

        unique_id = str(payload.get("unique_id", "")).strip().upper()

        if not unique_id:
            return

        now = dt_util.utcnow().isoformat()
        is_new = unique_id not in self.devices

        if is_new:
            self.devices[unique_id] = {
                "unique_id": unique_id,
                "registration_status": "pending",
                "assigned_tank": None,
                "first_seen": now,
            }

        device = self.devices[unique_id]

        for field in ("mac_address", "model", "firmware_version"):
            value = payload.get(field)
            if value is not None:
                device[field] = value

        device["last_seen"] = now

        await self.store.async_save(self.devices)
        self._notify_device_updated(unique_id)

        return is_new, device

    async def async_process_device_status(self, unique_id, payload):
        """Process a device configuration acknowledgement."""

        if not isinstance(payload, dict):
            return False

        unique_id = str(unique_id).strip().upper()
        if not unique_id:
            return False

        device = self.devices.get(unique_id)
        if device is None:
            return False

        config_version = payload.get("config_version")
        config_status = payload.get("config_status")
        firmware_version = payload.get("firmware_version")

        if (
            isinstance(config_version, bool)
            or not isinstance(config_version, int)
            or config_version <= 0
        ):
            return False

        if config_status not in ("applied", "already_applied"):
            return False

        now = dt_util.utcnow().isoformat()

        device["reported_config_version"] = config_version
        device["config_status"] = config_status
        device["config_ack_at"] = now
        device["last_seen"] = now

        if firmware_version is not None:
            device["reported_firmware_version"] = firmware_version

        await self.store.async_save(self.devices)
        self._notify_device_updated(unique_id)

        _LOGGER.debug(
            "Device %s acknowledged configuration version %s: %s",
            unique_id,
            config_version,
            config_status,
        )

        return True

    async def async_update_device(self, unique_id, updates):
        """Update device management and configuration information."""

        unique_id = str(unique_id).strip().upper()
        if not unique_id:
            return False

        device = self.devices.get(unique_id)
        if device is None:
            return False

        allowed_fields = {
            "registration_status",
            "assigned_tank",
            "configuration",
            "config_version",
        }

        for field, value in updates.items():
            if field in allowed_fields:
                device[field] = value

        device["updated_at"] = dt_util.utcnow().isoformat()

        await self.store.async_save(self.devices)
        self._notify_device_updated(unique_id)

        return True
