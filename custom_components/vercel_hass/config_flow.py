"""Config + options flow for Vercel."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import VercelApiError, VercelClient
from .const import (
    CONF_POLL_INTERVAL,
    CONF_PROJECTS,
    CONF_TEAM_ID,
    CONF_TOKEN,
    DEFAULT_POLL_INTERVAL_MINUTES,
    DOMAIN,
)
from .models import parse_project_names


class VercelConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Vercel."""

    VERSION = 1

    @staticmethod
    def async_get_options_flow(entry):
        return VercelOptionsFlow(entry)

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            team_id = (user_input.get(CONF_TEAM_ID) or "").strip() or None
            client = VercelClient(
                async_get_clientsession(self.hass),
                user_input[CONF_TOKEN],
                team_id,
            )
            try:
                user = await client.async_user()
                # Also prove the token can see deployments (team scope).
                await client.async_fetch()
            except VercelApiError:
                errors["base"] = "invalid_auth"
            else:
                unique = user.get("id") or user.get("username")
                if team_id:
                    unique = f"{unique}:{team_id}"
                await self.async_set_unique_id(unique)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=f"Vercel ({user.get('username', 'account')})",
                    data={
                        CONF_TOKEN: user_input[CONF_TOKEN],
                        CONF_TEAM_ID: team_id,
                        CONF_PROJECTS: parse_project_names(
                            user_input.get(CONF_PROJECTS) or ""
                        ),
                    },
                )

        schema = vol.Schema(
            {
                vol.Required(CONF_TOKEN): str,
                vol.Optional(CONF_TEAM_ID, default=""): str,
                vol.Optional(CONF_PROJECTS, default=""): str,
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)


class VercelOptionsFlow(config_entries.OptionsFlow):
    """Project filter + poll interval."""

    def __init__(self, entry) -> None:
        self._entry = entry

    async def async_step_init(self, user_input=None):
        if user_input is not None:
            return self.async_create_entry(
                title="",
                data={
                    CONF_PROJECTS: parse_project_names(
                        user_input.get(CONF_PROJECTS) or ""
                    ),
                    CONF_POLL_INTERVAL: user_input[CONF_POLL_INTERVAL],
                },
            )
        entry = self._entry
        current = entry.options.get(
            CONF_PROJECTS, entry.data.get(CONF_PROJECTS, [])
        )
        interval = entry.options.get(
            CONF_POLL_INTERVAL,
            entry.data.get(CONF_POLL_INTERVAL, DEFAULT_POLL_INTERVAL_MINUTES),
        )
        schema = vol.Schema(
            {
                vol.Optional(CONF_PROJECTS, default=", ".join(current)): str,
                vol.Required(CONF_POLL_INTERVAL, default=interval): vol.All(
                    int, vol.Range(min=1, max=60)
                ),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
