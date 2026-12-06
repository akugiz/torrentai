"""Torrent.ai new releases."""
from datetime import timedelta
import logging
from pathlib import Path
from time import monotonic

import voluptuous as vol

from homeassistant.components.http import StaticPathConfig
from homeassistant.const import CONF_API_KEY, CONF_URL, CONF_VERIFY_SSL
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.service import async_register_admin_service
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .download import grab
from .feed import FeedError, fetch

DOMAIN = "torrentai"


async def async_setup(hass, config):
    await hass.http.async_register_static_paths([
        StaticPathConfig("/torrentai-assets/torrentai-card.js",
                         str(Path(__file__).with_name("torrentai-card.js")), False)
    ])
    pending = set()
    sent = {}

    async def download(call):
        entity = er.async_get(hass).async_get(call.data["entity_id"])
        entry = hass.config_entries.async_get_entry(entity.config_entry_id) if entity and entity.platform == DOMAIN and entity.config_entry_id else None
        category = call.data["category"]
        key = call.data["release_key"]
        coordinator = getattr(entry, "runtime_data", None)
        if not coordinator or not any(row.get("release_key") == key for row in coordinator.data.get(category, [])):
            raise HomeAssistantError("Release is no longer available on this card.")
        domain = "radarr" if category == "movies" else "sonarr"
        managers = list(hass.config_entries.async_loaded_entries(domain))
        if len(managers) != 1:
            raise HomeAssistantError(f"Expected one loaded {domain.title()} integration in Home Assistant, found {len(managers)}.")
        manager = managers[0]
        identity = (entry.entry_id, manager.entry_id, key)
        now = monotonic()
        for old in [old for old, expiry in sent.items() if expiry <= now]:
            del sent[old]
        if identity in sent:
            return
        if identity in pending:
            raise HomeAssistantError("This release is already being sent.")
        pending.add(identity)
        try:
            await grab(async_get_clientsession(hass), entry.data, category, key,
                       async_get_clientsession(hass, manager.data.get(CONF_VERIFY_SSL, True)),
                       manager.data[CONF_URL], manager.data[CONF_API_KEY], domain.title())
            sent[identity] = monotonic() + 900
        finally:
            pending.discard(identity)

    async_register_admin_service(hass, DOMAIN, "download", download, schema=vol.Schema({
        vol.Required("entity_id"): str,
        vol.Required("category"): vol.In(["movies", "tv"]),
        vol.Required("release_key"): vol.Match(r"^[0-9a-f]{64}$"),
    }))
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
