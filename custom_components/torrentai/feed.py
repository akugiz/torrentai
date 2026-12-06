"""Read recent releases from one Prowlarr Torznab indexer."""
import asyncio
from datetime import timezone
from email.utils import parsedate_to_datetime
from xml.etree import ElementTree

from aiohttp import ClientError

CATEGORIES = {"movies": "2000", "tv": "5000"}


class FeedError(Exception):
    """Prowlarr could not provide a valid feed."""


class FeedTreeBuilder(ElementTree.TreeBuilder):
    def doctype(self, name, pubid, system):
        raise FeedError("Unexpected document type in feed")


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
        releases.append({"title": title, "published": published,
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
