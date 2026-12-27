"""Vercel integration for Home Assistant."""

from __future__ import annotations

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv

from .api import VercelApiError
from .const import DOMAIN, SERVICE_CANCEL_DEPLOYMENT, SERVICE_REDEPLOY, SERVICE_REFRESH
from .coordinator import VercelCoordinator

PLATFORMS = [Platform.SENSOR, Platform.BINARY_SENSOR]

type VercelConfigEntry = ConfigEntry[VercelCoordinator]


async def async_setup_entry(hass: HomeAssistant, entry: VercelConfigEntry) -> bool:
    coordinator = VercelCoordinator(hass, entry)
    entry.runtime_data = coordinator
    await coordinator.async_config_entry_first_refresh()
    entry.async_on_unload(entry.add_update_listener(_async_reload_entry))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    _register_services(hass)
    return True


async def _async_reload_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: VercelConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


def _coordinators(hass: HomeAssistant) -> list[VercelCoordinator]:
    return [
        entry.runtime_data
        for entry in hass.config_entries.async_entries(DOMAIN)
        if getattr(entry, "runtime_data", None) is not None
    ]


def _find_deployment(hass: HomeAssistant, wanted: str):
    """Resolve a deployment id, or 'latest:<project>' / project name."""
    for coordinator in _coordinators(hass):
        data = coordinator.data
        if not data:
            continue
        for deployment in data.deployments:
            if deployment.id == wanted:
                return coordinator, deployment
        for deployment in data.deployments:
            if deployment.project_name.lower() == wanted.lower():
                return coordinator, deployment
    return None, None


def _register_services(hass: HomeAssistant) -> None:
    if hass.services.has_service(DOMAIN, SERVICE_REDEPLOY):
        return

    async def _redeploy(call: ServiceCall) -> None:
        coordinator, deployment = _find_deployment(hass, call.data["deployment"])
        if deployment is None:
            raise HomeAssistantError(
                f"deployment/project {call.data['deployment']} not in recent deployments"
            )
        try:
            await coordinator.client.async_redeploy(
                deployment.id, deployment.project_name
            )
        except VercelApiError as err:
            raise HomeAssistantError(str(err)) from err
        await coordinator.async_request_refresh()

    async def _cancel(call: ServiceCall) -> None:
        coordinator, deployment = _find_deployment(hass, call.data["deployment"])
        if deployment is None:
            raise HomeAssistantError(
                f"deployment/project {call.data['deployment']} not in recent deployments"
            )
        try:
            await coordinator.client.async_cancel_deployment(deployment.id)
        except VercelApiError as err:
            raise HomeAssistantError(str(err)) from err
        await coordinator.async_request_refresh()

    async def _refresh(call: ServiceCall) -> None:
        for coordinator in _coordinators(hass):
            await coordinator.async_request_refresh()

    schema = vol.Schema({vol.Required("deployment"): cv.string})
    hass.services.async_register(DOMAIN, SERVICE_REDEPLOY, _redeploy, schema=schema)
    hass.services.async_register(
        DOMAIN, SERVICE_CANCEL_DEPLOYMENT, _cancel, schema=schema
    )
    hass.services.async_register(DOMAIN, SERVICE_REFRESH, _refresh)
