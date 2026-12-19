
import json
import logging

from homeassistant.components import mqtt

REGISTRATION_TOPIC = "water_tank/devices/register"
DEVICE_STATUS_TOPIC = "water_tank/devices/+/status"

_LOGGER = logging.getLogger(__name__)


async def async_setup_registration_listener(hass, registry):
    """Subscribe to water tank device registration announcements."""

    async def message_received(message):
        try:
            payload = json.loads(message.payload)
        except (json.JSONDecodeError, TypeError):
            _LOGGER.warning("Invalid device registration payload")
            return

        result = await registry.async_process_registration(payload)

        if result is None:
            _LOGGER.warning("Registration message has no unique_id")
            return

        is_new, device = result

        if is_new:
            _LOGGER.info(
                "New water tank device detected: %s",
                device["unique_id"],
            )
        else:
            _LOGGER.info(
                "Existing water tank device updated: %s",
                device["unique_id"],
            )

    return await mqtt.async_subscribe(
        hass,
        REGISTRATION_TOPIC,
        message_received,
        qos=0,
    )


async def async_setup_device_status_listener(hass, registry):
    """Subscribe to device configuration acknowledgements."""

    async def message_received(message):
        try:
            payload = json.loads(message.payload)
        except (json.JSONDecodeError, TypeError):
            _LOGGER.warning("Invalid device status payload")
            return

        # Extract the hardware ID from the MQTT topic.
        topic_parts = message.topic.split("/")

        if len(topic_parts) != 4:
            _LOGGER.warning("Invalid device status topic: %s", message.topic)
            return

        unique_id = topic_parts[2].strip().upper()

        if not unique_id:
            return

        # Pass the device identity separately from the payload.
        payload_result = await registry.async_process_device_status(
            unique_id,
            payload,
        )

        if payload_result:
            _LOGGER.info(
                "Device %s acknowledged configuration version %s: %s",
                unique_id,
                payload.get("config_version"),
                payload.get("config_status"),
            )
        else:
            _LOGGER.warning(
                "Unable to process configuration acknowledgement from %s",
                unique_id,
            )

    return await mqtt.async_subscribe(
        hass,
        DEVICE_STATUS_TOPIC,
        message_received,
        qos=0,
    )


async def async_publish_device_config(hass, unique_id, configuration):
    """Publish retained configuration for a device."""

    topic = f"water_tank/devices/{unique_id}/config"

    payload = json.dumps(configuration)

    await mqtt.async_publish(
        hass,
        topic,
        payload,
        qos=0,
        retain=True,
    )

    _LOGGER.info(
        "Published configuration version %s for device %s",
        configuration["config_version"],
        unique_id,
    )
