
import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import callback

from . import DOMAIN
from . import mqtt


class WaterTankConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle initial configuration."""

    VERSION = 1

    async def async_step_user(self, user_input=None):
        if user_input is not None:
            return self.async_create_entry(
                title="Water Tank Monitor",
                data={},
            )

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({}),
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return WaterTankOptionsFlow(config_entry)


class WaterTankOptionsFlow(config_entries.OptionsFlow):
    """Manage water tank devices."""

    def __init__(self, config_entry):
        self.selected_unique_id = None

    async def async_step_init(self, user_input=None):
        """Show the options menu."""

        return self.async_show_menu(
            step_id="init",
            menu_options=[
                "select_device",
                "heartbeat_settings",
            ],
        )

    async def async_step_select_device(self, user_input=None):
        """Select a device."""

        registry = self.hass.data[DOMAIN][self.config_entry.entry_id]["registry"]

        if not registry.devices:
            return self.async_abort(reason="no_devices")

        if user_input is not None:
            self.selected_unique_id = user_input["unique_id"]
            return await self.async_step_manage_device()

        device_options = {
            unique_id: (
                f"{device.get('model', 'Unknown')} - "
                f"{device.get('mac_address', unique_id)}"
            )
            for unique_id, device in registry.devices.items()
        }

        return self.async_show_form(
            step_id="select_device",
            data_schema=vol.Schema({
                vol.Required("unique_id"): vol.In(device_options),
            }),
        )

    async def async_step_heartbeat_settings(self, user_input=None):
        """Configure the global heartbeat timeout."""

        current_timeout = self.config_entry.options.get(
            "offline_timeout_minutes", 5
        )

        schema = vol.Schema({
            vol.Required(
                "offline_timeout_minutes",
                default=current_timeout,
            ): vol.All(
                vol.Coerce(int),
                vol.Range(min=1, max=30),
            ),
        })

        if user_input is None:
            return self.async_show_form(
                step_id="heartbeat_settings",
                data_schema=schema,
            )

        return self.async_create_entry(
            title="",
            data={
                "offline_timeout_minutes": user_input[
                    "offline_timeout_minutes"
                ],
            },
        )

    async def async_step_manage_device(self, user_input=None):
        """Manage device and tank configuration."""

        registry = self.hass.data[DOMAIN][self.config_entry.entry_id]["registry"]

        device = registry.devices.get(self.selected_unique_id)

        if device is None:
            return self.async_abort(reason="device_not_found")

        current = device.get("configuration", {})

        defaults = {
            "registration_status": device.get(
                "registration_status", "pending"
            ),
            "assigned_tank": device.get("assigned_tank") or "",
            "tank_name": current.get("tank_name", ""),
            "tank_area_cm2": current.get("tank_area_cm2", 7853.98),
            "full_distance_cm": current.get("full_distance_cm", 25.0),
            "empty_distance_cm": current.get("empty_distance_cm", 65.0),
            "warning_threshold_percent": current.get(
                "warning_threshold_percent", 40.0
            ),
            "measurement_interval_seconds": current.get(
                "measurement_interval_seconds", 60
            ),
        }

        schema = vol.Schema({
            vol.Required(
                "registration_status",
                default=defaults["registration_status"],
            ): vol.In(["pending", "registered", "disabled"]),

            vol.Optional(
                "assigned_tank",
                default=defaults["assigned_tank"],
            ): str,

            vol.Optional(
                "tank_name",
                default=defaults["tank_name"],
            ): str,

            vol.Required(
                "tank_area_cm2",
                default=defaults["tank_area_cm2"],
            ): vol.All(vol.Coerce(float), vol.Range(min=1)),

            vol.Required(
                "full_distance_cm",
                default=defaults["full_distance_cm"],
            ): vol.All(vol.Coerce(float), vol.Range(min=0)),

            vol.Required(
                "empty_distance_cm",
                default=defaults["empty_distance_cm"],
            ): vol.All(vol.Coerce(float), vol.Range(min=0)),

            vol.Required(
                "warning_threshold_percent",
                default=defaults["warning_threshold_percent"],
            ): vol.All(
                vol.Coerce(float),
                vol.Range(min=0, max=100),
            ),

            vol.Required(
                "measurement_interval_seconds",
                default=defaults["measurement_interval_seconds"],
            ): vol.All(
                vol.Coerce(int),
                vol.Range(min=10, max=86400),
            ),
        })

        if user_input is None:
            return self.async_show_form(
                step_id="manage_device",
                data_schema=schema,
                description_placeholders={
                    "unique_id": self.selected_unique_id,
                    "model": device.get("model", "Unknown"),
                    "mac_address": device.get("mac_address", "Unknown"),
                },
            )

        if user_input["full_distance_cm"] >= user_input["empty_distance_cm"]:
            return self.async_show_form(
                step_id="manage_device",
                data_schema=schema,
                errors={"empty_distance_cm": "invalid_distance"},
                description_placeholders={
                    "unique_id": self.selected_unique_id,
                    "model": device.get("model", "Unknown"),
                    "mac_address": device.get("mac_address", "Unknown"),
                },
            )
        # Validate that if an assigned tank is provided
        assigned_tank = user_input["assigned_tank"].strip() or None

        # Extract and strip the tank name from user input
        tank_name = user_input["tank_name"].strip()

        # Validate that if an assigned tank is provided
        if assigned_tank and not tank_name:
            return self.async_show_form(
                step_id="manage_device",
                data_schema=schema,
                errors={"tank_name": "required"},
                description_placeholders={
                    "unique_id": self.selected_unique_id,
                    "model": device.get("model", "Unknown"),
                    "mac_address": device.get("mac_address", "Unknown"),
                },
            )

        # Validate that a registered device has an assigned tank
        if user_input["registration_status"] == "registered":
            if not assigned_tank:
                return self.async_show_form(
                    step_id="manage_device",
                    data_schema=schema,
                    errors={"assigned_tank": "required"},
                    description_placeholders={
                        "unique_id": self.selected_unique_id,
                        "model": device.get("model", "Unknown"),
                        "mac_address": device.get("mac_address", "Unknown"),
                    },
                )

        # Build the proposed device configuration without changing its version.
        new_configuration = {
            "schema_version": 1,
            "registration_status": user_input["registration_status"],
            "tank_id": assigned_tank,
            "tank_name": tank_name,
            "tank_area_cm2": user_input["tank_area_cm2"],
            "full_distance_cm": user_input["full_distance_cm"],
            "empty_distance_cm": user_input["empty_distance_cm"],
            "warning_threshold_percent": user_input[
                "warning_threshold_percent"
            ],
            "measurement_interval_seconds": user_input[
                "measurement_interval_seconds"
            ],
        }

        # Check whether any ESP32 configuration field has changed.
        configuration_changed = any(
            current.get(key) != value
            for key, value in new_configuration.items()
        )

        previous_status = device.get("registration_status", "pending")

        if configuration_changed:
            config_version = device.get("config_version", 0) + 1
            new_configuration["config_version"] = config_version
        else:
            config_version = device.get("config_version", 0)
            new_configuration["config_version"] = config_version

        updates = {
            "registration_status": user_input["registration_status"],
            "assigned_tank": assigned_tank,
        }

        if configuration_changed:
            updates["configuration"] = new_configuration
            updates["config_version"] = config_version

        await registry.async_update_device(
            self.selected_unique_id,
            updates,
        )

        # Publish when the device configuration or registration status changes.
        status_changed = (
            previous_status != user_input["registration_status"]
        )

        should_publish = (
            assigned_tank
            and config_version > 0
            and (
                configuration_changed
                or status_changed
                or device.get("reported_config_version") != config_version
            )
        )

        if should_publish:
            await mqtt.async_publish_device_config(
                self.hass,
                self.selected_unique_id,
                new_configuration,
            )

        return self.async_create_entry(
            title="",
            data={},
        )
