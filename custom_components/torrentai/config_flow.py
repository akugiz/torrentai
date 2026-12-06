"""Set up a Prowlarr indexer."""
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.helpers import config_validation as cv, selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from . import DOMAIN
from .feed import FeedError, fetch


class ConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            url = user_input["url"].rstrip("/")
            await self.async_set_unique_id(f"{url}/{user_input['indexer']}")
            self._abort_if_unique_id_configured()
            try:
                await fetch(async_get_clientsession(self.hass), user_input)
            except FeedError:
                errors["base"] = "cannot_connect"
            else:
                return self.async_create_entry(title="Torrent.ai new releases", data=user_input)
        schema = vol.Schema({
            vol.Required("url"): cv.url,
            vol.Required("api_key"): selector.TextSelector(selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)),
            vol.Required("indexer"): vol.All(vol.Coerce(int), vol.Range(min=1)),
        })
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)
