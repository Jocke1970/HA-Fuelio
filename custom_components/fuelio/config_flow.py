"""Configure local Fuelio ZIP backups through the Home Assistant UI."""
from __future__ import annotations

from typing import Any

from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.data_entry_flow import FlowResult
import voluptuous as vol

from .const import (
    CONF_ENABLE_CALENDAR,
    CONF_FILE_PATH,
    DEFAULT_BACKUP_PATH,
    DEFAULT_ENABLE_CALENDAR,
    DOMAIN,
)
from .backup_path import resolve_backup_path
from .parser import load_snapshot


class FuelioConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """One config entry per locally stored Fuelio backup ZIP."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: config_entries.ConfigEntry) -> config_entries.OptionsFlow:
        """Return the options flow for optional Fuelio features."""
        return FuelioOptionsFlow()

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        """Validate the ZIP and keep import paths inside HA's config folder."""
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                candidate = await self.hass.async_add_executor_job(
                    resolve_backup_path, self.hass.config.config_dir, user_input[CONF_FILE_PATH]
                )
                await self.hass.async_add_executor_job(load_snapshot, str(candidate))
                await self.async_set_unique_id(str(candidate))
                self._abort_if_unique_id_configured()
                # No registration or vehicle name in the entry title.
                return self.async_create_entry(
                    title="Fuelio", data={CONF_FILE_PATH: str(candidate)}
                )
            except PermissionError:
                errors["base"] = "outside_config"
            except (OSError, ValueError):
                errors["base"] = "invalid_backup"

        schema = vol.Schema({vol.Required(CONF_FILE_PATH, default=DEFAULT_BACKUP_PATH): str})
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)


class FuelioOptionsFlow(config_entries.OptionsFlow):
    """Update ZIP path and optional platforms without recreating HA entities."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        """Validate any new ZIP before changing effective configuration."""
        errors: dict[str, str] = {}
        current_path = self.config_entry.options.get(
            CONF_FILE_PATH, self.config_entry.data[CONF_FILE_PATH]
        )
        if user_input is not None:
            try:
                candidate = await self.hass.async_add_executor_job(
                    resolve_backup_path,
                    self.hass.config.config_dir,
                    user_input[CONF_FILE_PATH],
                )
                # Only a successfully parsed ZIP can replace a working path.
                await self.hass.async_add_executor_job(load_snapshot, str(candidate))
                # Prevent selecting the same file for two different config entries.
                duplicate = any(
                    other.entry_id != self.config_entry.entry_id
                    and other.options.get(CONF_FILE_PATH, other.data[CONF_FILE_PATH])
                    == str(candidate)
                    for other in self.hass.config_entries.async_entries(DOMAIN)
                )
                if duplicate:
                    errors["base"] = "already_configured"
                else:
                    updated = dict(self.config_entry.options)
                    updated[CONF_ENABLE_CALENDAR] = user_input[CONF_ENABLE_CALENDAR]
                    updated[CONF_FILE_PATH] = str(candidate)
                    # Home Assistant's existing options listener reloads the entry.
                    # Its entry_id and sensor unique IDs remain unchanged.
                    return self.async_create_entry(title="", data=updated)
            except PermissionError:
                errors["base"] = "outside_config"
            except (OSError, ValueError):
                errors["base"] = "invalid_backup"

        schema = vol.Schema({
            vol.Required(
                CONF_FILE_PATH,
                default=user_input.get(CONF_FILE_PATH, current_path) if user_input else current_path,
            ): str,
            vol.Required(
                CONF_ENABLE_CALENDAR,
                default=(
                    user_input.get(CONF_ENABLE_CALENDAR)
                    if user_input and CONF_ENABLE_CALENDAR in user_input
                    else self.config_entry.options.get(CONF_ENABLE_CALENDAR, DEFAULT_ENABLE_CALENDAR)
                ),
            ): bool,
        })
        return self.async_show_form(step_id="init", data_schema=schema, errors=errors)
