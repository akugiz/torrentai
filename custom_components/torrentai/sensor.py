"""Expose release metadata to dashboard cards."""
from homeassistant.components.sensor import SensorEntity
from homeassistant.helpers.update_coordinator import CoordinatorEntity


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([Releases(entry)])


class Releases(CoordinatorEntity, SensorEntity):
    _attr_name = "Torrent.ai new releases"
    _attr_icon = "mdi:movie-open-outline"
    _unrecorded_attributes = frozenset({"movies", "tv", "animation"})

    def __init__(self, entry):
        super().__init__(entry.runtime_data)
        self._attr_unique_id = entry.entry_id

    @property
    def native_value(self):
        return sum(len(items) for items in self.coordinator.data.values())

    @property
    def extra_state_attributes(self):
        return self.coordinator.data
