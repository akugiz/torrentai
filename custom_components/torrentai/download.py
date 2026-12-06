"""Send a feed release to the matching movie or series manager."""
import asyncio

from aiohttp import ClientError
from homeassistant.exceptions import HomeAssistantError

from .feed import CATEGORIES, release_key


async def grab(session, config, category, key, manager_session, manager_url, manager_key, manager_name):
    endpoint = config["url"].rstrip("/") + "/api/v1/search"
    indexer = config["indexer"]
    headers = {"X-Api-Key": config["api_key"]}
    params = [("indexerIds", str(indexer)), ("type", "search"), ("limit", "50")]
    params.extend(("categories", cat) for cat in CATEGORIES[category].split(","))
    try:
        async with asyncio.timeout(60):
            async with session.get(endpoint, params=params, headers=headers, allow_redirects=False) as response:
                response.raise_for_status()
                results = await response.json()
            release = next((r for r in results if r.get("indexerId") == indexer
                            and release_key(r.get("guid")) == key), None)
            if not release:
                raise HomeAssistantError("Release is no longer in the latest Prowlarr results.")
            if not release.get("downloadUrl"):
                raise HomeAssistantError("Prowlarr did not return a download URL for this release.")
            payload = {field: release[field] for field in
                       ("title", "downloadUrl", "publishDate", "size", "indexer", "seeders", "infoHash")
                       if release.get(field) is not None}
            payload["protocol"] = "torrent"
            base = manager_url.rstrip("/")
            if not base.endswith("/api/v3"):
                base += "/api/v3"
            async with manager_session.post(f"{base}/release/push", json=payload,
                                            headers={"X-Api-Key": manager_key},
                                            allow_redirects=False) as response:
                if response.status != 200:
                    raise HomeAssistantError(f"{manager_name} declined the release (HTTP {response.status}). Check its logs.")
                decisions = await response.json()
            if not isinstance(decisions, list) or not decisions:
                raise HomeAssistantError(f"Check {manager_name} history to confirm this release.")
            decision = decisions[0]
            if decision.get("rejected") or decision.get("rejections"):
                reasons = [reason for reason in decision.get("rejections") or []
                           if isinstance(reason, str) and "://" not in reason and "apikey" not in reason.lower()]
                reason = " · ".join(reasons) or "Check monitoring and the quality profile."
                raise HomeAssistantError(f"{manager_name} declined this release. {reason}")
    except (TimeoutError, ClientError, ValueError) as err:
        raise HomeAssistantError(f"Could not confirm submission. Check {manager_name} history before retrying.") from err
