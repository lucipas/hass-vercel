"""Data coordinator for Vercel."""

from __future__ import annotations

from datetime import timedelta
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import VercelApiError, VercelClient
from .const import (
    CONF_POLL_INTERVAL,
    CONF_PROJECTS,
    CONF_TEAM_ID,
    CONF_TOKEN,
    DEFAULT_POLL_INTERVAL_MINUTES,
    DOMAIN,
    EVENT_DEPLOYMENT_FAILED,
    EVENT_DEPLOYMENT_READY,
)
from .models import STATE_ERROR, STATE_READY, VercelData, filter_projects, state_transitions

_LOGGER = logging.getLogger(__name__)


class VercelCoordinator(DataUpdateCoordinator[VercelData]):
    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.entry = entry
        interval = entry.options.get(
            CONF_POLL_INTERVAL,
            entry.data.get(CONF_POLL_INTERVAL, DEFAULT_POLL_INTERVAL_MINUTES),
        )
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(minutes=interval),
        )
        self.client = VercelClient(
            async_get_clientsession(hass),
            entry.data[CONF_TOKEN],
            entry.data.get(CONF_TEAM_ID),
        )
        self._previous_states: dict[str, str] | None = None

    @property
    def project_names(self) -> list[str]:
        return self.entry.options.get(
            CONF_PROJECTS, self.entry.data.get(CONF_PROJECTS, [])
        )

    async def _async_update_data(self) -> VercelData:
        try:
            data = await self.client.async_fetch()
        except VercelApiError as err:
            raise UpdateFailed(str(err)) from err
        data = filter_projects(data, self.project_names)
        self._fire_events(data)
        return data

    def _fire_events(self, data: VercelData) -> None:
        current = {d.id: d.state for d in data.deployments}
        if self._previous_states is not None:
            for deployment in state_transitions(self._previous_states, data.deployments):
                if deployment.state == STATE_READY:
                    event = EVENT_DEPLOYMENT_READY
                elif deployment.state == STATE_ERROR:
                    event = EVENT_DEPLOYMENT_FAILED
                else:
                    continue
                self.hass.bus.async_fire(
                    event,
                    {
                        "entry_id": self.entry.entry_id,
                        "deployment_id": deployment.id,
                        "project": deployment.project_name,
                        "target": deployment.target,
                        "url": deployment.url,
                        "inspector_url": deployment.inspector_url,
                        "commit_message": deployment.commit_message,
                        "commit_ref": deployment.commit_ref,
                    },
                )
        self._previous_states = current
