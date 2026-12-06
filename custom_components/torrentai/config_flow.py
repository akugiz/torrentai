"""Set up a Prowlarr indexer."""
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from yarl import URL

from . import DOMAIN
from .feed import FeedError, fetch


def normalize_url(value):
    """Accept an HTTP(S) base URL, optionally including a reverse-proxy path."""
    url = URL(value.strip())
    if (url.scheme not in {"http", "https"} or not url.host or url.user is not None
            or url.query_string or url.fragment):
        raise ValueError("Invalid Prowlarr base URL")
    return str(url).rstrip("/")


class ConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            try:
                url = normalize_url(user_input["url"])
            except ValueError:
                errors["url"] = "invalid_url"
            indexer = user_input["indexer"]
            if indexer < 1 or not float(indexer).is_integer():
                errors["indexer"] = "invalid_indexer"
            if not errors:
                data = {**user_input, "url": url, "indexer": int(indexer)}
                await self.async_set_unique_id(f"{url}/{data['indexer']}")
                self._abort_if_unique_id_configured()
                try:
                    await fetch(async_get_clientsession(self.hass), data)
                except FeedError:
                    errors["base"] = "cannot_connect"
                else:
                    return self.async_create_entry(title="Torrent.ai new releases", data=data)
        schema = vol.Schema({
            vol.Required("url"): selector.TextSelector({"type": "url"}),
            vol.Required("api_key"): selector.TextSelector({"type": "password"}),
            vol.Required("indexer"): selector.NumberSelector({"min": 1, "step": 1, "mode": "box"}),
        })
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)
