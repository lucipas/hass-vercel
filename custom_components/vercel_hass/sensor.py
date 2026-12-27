"""Sensors: latest deployment, building/failed counts, projects."""

from __future__ import annotations

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import VercelConfigEntry
from .entity import VercelEntity
from .models import VercelDeployment


def _deployment_attrs(deployments: list[VercelDeployment]) -> list[dict]:
    return [
        {
            "id": d.id,
            "project": d.project_name,
            "state": d.state,
            "target": d.target,
            "url": d.url,
            "inspector_url": d.inspector_url,
            "commit_message": d.commit_message,
            "commit_ref": d.commit_ref,
            "created": d.created.isoformat() if d.created else None,
        }
        for d in deployments
    ]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: VercelConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    async_add_entities(
        [
            LatestDeploymentSensor(coordinator),
            BuildingSensor(coordinator),
            FailedSensor(coordinator),
            ProjectsSensor(coordinator),
        ]
    )


class LatestDeploymentSensor(VercelEntity, SensorEntity):
    _attr_name = "Latest deployment"
    _attr_icon = "mdi:rocket-launch-outline"

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "latest_deployment")

    @property
    def native_value(self) -> str | None:
        latest = self.coordinator.data.latest
        return latest.state.lower() if latest else None

    @property
    def extra_state_attributes(self) -> dict:
        latest = self.coordinator.data.latest
        if not latest:
            return {}
        return _deployment_attrs([latest])[0]


class BuildingSensor(VercelEntity, SensorEntity):
    _attr_name = "Deployments building"
    _attr_icon = "mdi:hammer-wrench"
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "building")

    @property
    def native_value(self) -> int:
        return len(self.coordinator.data.in_progress)

    @property
    def extra_state_attributes(self) -> dict:
        return {"deployments": _deployment_attrs(self.coordinator.data.in_progress)}


class FailedSensor(VercelEntity, SensorEntity):
    _attr_name = "Failed deployments (24h)"
    _attr_icon = "mdi:alert-circle-outline"
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "failed_24h")

    @property
    def native_value(self) -> int:
        return len(self.coordinator.data.failed_recent)

    @property
    def extra_state_attributes(self) -> dict:
        return {"deployments": _deployment_attrs(self.coordinator.data.failed_recent)}


class ProjectsSensor(VercelEntity, SensorEntity):
    _attr_name = "Projects"
    _attr_icon = "mdi:folder-multiple-outline"
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "projects")

    @property
    def native_value(self) -> int:
        return len(self.coordinator.data.projects)

    @property
    def extra_state_attributes(self) -> dict:
        return {
            "projects": [
                {
                    "name": p.name,
                    "framework": p.framework,
                    "latest_state": p.latest_state,
                    "latest_url": p.latest_url,
                }
                for p in self.coordinator.data.projects
            ]
        }
