"""Binary sensors: anything building / recently failed."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import VercelConfigEntry
from .entity import VercelEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: VercelConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    async_add_entities([BuildingSensor(coordinator), FailedSensor(coordinator)])


class BuildingSensor(VercelEntity, BinarySensorEntity):
    _attr_name = "Deployment building"
    _attr_device_class = BinarySensorDeviceClass.RUNNING

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "is_building")

    @property
    def is_on(self) -> bool:
        return bool(self.coordinator.data.in_progress)


class FailedSensor(VercelEntity, BinarySensorEntity):
    _attr_name = "Recent deployment failed"
    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "has_failed")

    @property
    def is_on(self) -> bool:
        return bool(self.coordinator.data.failed_recent)
