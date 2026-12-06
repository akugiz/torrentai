"""Send a feed release to the configured Prowlarr download client."""
import asyncio

from aiohttp import ClientError
from homeassistant.exceptions import HomeAssistantError

from .feed import CATEGORIES, release_key


async def grab(session, config, category, key):
    endpoint = config["url"].rstrip("/") + "/api/v1/search"
    indexer = config["indexer"]
    headers = {"X-Api-Key": config["api_key"]}
    params = [("indexerIds", str(indexer)), ("type", "search"), ("limit", "50")]
    params.extend(("categories", cat) for cat in CATEGORIES[category].split(","))
    try:
        # Prowlarr's grab endpoint requires a release cached by its JSON search.
        async with asyncio.timeout(60):
            async with session.get(endpoint, params=params, headers=headers, allow_redirects=False) as response:
                response.raise_for_status()
                results = await response.json()
            guid = next((r["guid"] for r in results if r.get("indexerId") == indexer
                         and release_key(r.get("guid")) == key), None)
            if not guid:
                raise HomeAssistantError("Release is no longer in the latest Prowlarr results.")
            async with session.post(endpoint, json={"indexerId": indexer, "guid": guid},
                                    headers=headers, allow_redirects=False) as response:
                if not 200 <= response.status < 300:
                    raise HomeAssistantError(f"Prowlarr declined the download (HTTP {response.status}). Check its download client.")
    except (TimeoutError, ClientError, ValueError) as err:
        raise HomeAssistantError("Could not confirm the download. Check Prowlarr history before retrying.") from err
