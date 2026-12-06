"""Torrent.ai new releases."""
from datetime import timedelta
import logging
from pathlib import Path

from homeassistant.components.http import StaticPathConfig
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .feed import FeedError, fetch

DOMAIN = "torrentai"


async def async_setup(hass, config):
    await hass.http.async_register_static_paths([
        StaticPathConfig("/torrentai-assets/torrentai-card.js",
                         str(Path(__file__).with_name("torrentai-card.js")), False)
    ])
    return True


async def async_setup_entry(hass, entry):
    async def update():
        try:
            return await fetch(async_get_clientsession(hass), entry.data)
        except FeedError as err:
            raise UpdateFailed(str(err)) from err

    coordinator = DataUpdateCoordinator(hass, logging.getLogger(__name__), name=DOMAIN,
                                        config_entry=entry, update_method=update,
                                        update_interval=timedelta(minutes=15))
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, ["sensor"])
    return True


async def async_unload_entry(hass, entry):
    return await hass.config_entries.async_unload_platforms(entry, ["sensor"])
