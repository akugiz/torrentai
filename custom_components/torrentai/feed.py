"""Read recent releases from one Prowlarr Torznab indexer."""
import asyncio
from hashlib import sha256
from datetime import timezone
from email.utils import parsedate_to_datetime
from urllib.parse import parse_qsl, urlsplit
from xml.etree import ElementTree

from aiohttp import ClientError

# Prowlarr exposes Torrent.LT's native category IDs with a 100000 offset.
CATEGORIES = {
    "movies": "2000",
    "tv": "100058,100042,100059,100079,100056,100084",
    "animation": "100076,100027,100081,100086,100035,100080,100052,100085",
}


class FeedError(Exception):
    """Prowlarr could not provide a valid feed."""


class FeedTreeBuilder(ElementTree.TreeBuilder):
    def doctype(self, name, pubid, system):
        raise FeedError("Unexpected document type in feed")


def display_url(value, *, tracker_only=False):
    """Keep public HTTP(S) display links out of the download/authentication flow."""
    url = (value or "").strip()
    try:
        parts = urlsplit(url)
        if parts.scheme not in {"http", "https"} or not parts.hostname or parts.username is not None:
            return None
        if tracker_only and parts.hostname not in {"torrent.ai", "www.torrent.ai", "torrent.lt", "www.torrent.lt"}:
            return None
        if any(key.lower() in {"apikey", "api_key", "passkey", "token"} for key, _ in parse_qsl(parts.query)):
            return None
    except ValueError:
        return None
    return url


def release_key(guid):
    return sha256(guid.encode()).hexdigest() if guid else None


def parse_feed(body):
    parser = ElementTree.XMLParser(target=FeedTreeBuilder())
    root = ElementTree.fromstring(body, parser=parser)
    channel = root.find("channel")
    if channel is None or root.find(".//error") is not None:
        raise FeedError("Indexer returned an invalid feed")
    releases = []
    for item in channel.findall("item"):
        title = item.findtext("title")
        if not title:
            continue
        try:
            date = parsedate_to_datetime(item.findtext("pubDate") or "")
            if date.tzinfo is None:
                date = date.replace(tzinfo=timezone.utc)
            published = date.timestamp()
        except (ValueError, TypeError, OverflowError):
            published = None
        enclosure = item.find("enclosure")
        size = item.findtext("size") or (enclosure.get("length") if enclosure is not None else "")
        category_values = [node.text for node in item.findall("category")]
        category_values.extend(attr.get("value") for attr in item.findall("{*}attr")
                               if attr.get("name") == "category")
        tracker_ids = sorted({int(value) - 100000 for value in category_values
                              if value and value.isascii() and value.isdecimal()
                              and 100000 < int(value) < 200000})
        attributes = {attr.get("name"): attr.get("value") for attr in item.findall("{*}attr")}
        seeders = (attributes.get("seeders") or "").strip()
        releases.append({"release_key": release_key(item.findtext("guid")),
                         "seeders": int(seeders) if seeders.isascii() and seeders.isdigit() else None,
                         "details_url": display_url(item.findtext("comments"), tracker_only=True),
                         "tracker_ids": tracker_ids, "title": title, "published": published, "cover": display_url(attributes.get("coverurl")),
                         "size": int(size) if size and size.isascii() and size.isdigit() else None})
    releases.sort(key=lambda release: release["published"] or 0, reverse=True)
    return releases[:50]


async def fetch(session, config):
    endpoint = f"{config['url'].rstrip('/')}/{config['indexer']}/api"

    async def page(category):
        try:
            async with asyncio.timeout(45):
                async with session.get(endpoint, params={"t": "search", "cat": category, "limit": 50},
                                       headers={"X-Api-Key": config["api_key"]},
                                       allow_redirects=False) as response:
                    response.raise_for_status()
                    return parse_feed(await response.read())
        except (ClientError, TimeoutError, ElementTree.ParseError, ValueError) as err:
            raise FeedError("Could not read the Prowlarr feed") from err

    pages = await asyncio.gather(*(page(category) for category in CATEGORIES.values()))
    return dict(zip(CATEGORIES, pages, strict=True))
