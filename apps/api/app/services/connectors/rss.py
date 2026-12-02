"""Permitted Public RSS / Atom Connector with strict SSRF, redirect, timeout & size guards."""
from __future__ import annotations

import xml.etree.ElementTree as ET
from typing import Any
from urllib.parse import urljoin

import httpx

from app.core.config import get_settings
from app.core.security import SSRFError, validate_external_url
from app.schemas.signals import ConnectorTestResult
from app.services.connectors.base import BaseConnector, ConnectorFetchResult, RetrievedSignal
from app.services.normalization import normalize_content, standardize_timestamp
from app.services.storage import utc_now_iso


def _local_tag(tag: str) -> str:
    return tag.split("}", 1)[-1].lower() if "}" in tag else tag.lower()


def parse_feed_xml(xml_text: str, feed_url: str, *, category: str | None = None) -> list[RetrievedSignal]:
    """Parse RSS 2.0 or Atom XML safely (rejecting DOCTYPE/ENTITY declarations)."""
    if "<!DOCTYPE" in xml_text.upper() or "<!ENTITY" in xml_text.upper():
        raise ValueError("Feed rejected: XML DOCTYPE/ENTITY declarations are forbidden.")

    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        raise ValueError(f"Malformed RSS/Atom XML: {exc}") from exc

    root_name = _local_tag(root.tag)
    items: list[RetrievedSignal] = []

    if root_name == "rss" or root_name == "rdf":
        channel = next((child for child in root if _local_tag(child.tag) == "channel"), root)
        feed_title = (
            next((c.text.strip() for c in channel if _local_tag(c.tag) == "title" and c.text), None)
            or feed_url
        )
        for node in channel:
            if _local_tag(node.tag) != "item":
                continue
            title = ""
            desc = ""
            link = None
            guid = None
            pub_date = None
            author = None
            for child in node:
                t = _local_tag(child.tag)
                val = (child.text or "").strip()
                if t == "title":
                    title = val
                elif t in ("description", "encoded", "summary"):
                    if len(val) > len(desc):
                        desc = val
                elif t == "link" and val:
                    link = val
                elif t == "guid" and val:
                    guid = val
                elif t in ("pubdate", "date") and val:
                    pub_date = val
                elif t in ("author", "creator") and val:
                    author = val

            combined = normalize_content(f"{title}. {desc}" if title and desc else (title or desc))
            if not combined:
                continue
            iso_pub, _ = standardize_timestamp(pub_date)
            items.append(
                RetrievedSignal(
                    source_type="rss_feed",
                    source_name=f"RSS: {feed_title}",
                    source_record_id=guid or link,
                    original_url=link,
                    content=combined,
                    author_reference=author,
                    published_at=iso_pub,
                    product_category=category,
                    metadata={"feed_url": feed_url, "title": title},
                )
            )
    elif root_name == "feed":
        feed_title = (
            next((c.text.strip() for c in root if _local_tag(c.tag) == "title" and c.text), None)
            or feed_url
        )
        for entry in root:
            if _local_tag(entry.tag) != "entry":
                continue
            title = ""
            summary = ""
            link = None
            entry_id = None
            published = None
            author = None
            for child in entry:
                t = _local_tag(child.tag)
                val = (child.text or "").strip()
                if t == "title":
                    title = val
                elif t in ("summary", "content") and len(val) > len(summary):
                    summary = val
                elif t == "link":
                    href = child.attrib.get("href")
                    rel = child.attrib.get("rel", "alternate")
                    if href and (link is None or rel == "alternate"):
                        link = href
                elif t == "id" and val:
                    entry_id = val
                elif t in ("published", "updated") and val and not published:
                    published = val
                elif t == "author":
                    name_el = next((a for a in child if _local_tag(a.tag) == "name" and a.text), None)
                    if name_el and name_el.text:
                        author = name_el.text.strip()

            combined = normalize_content(f"{title}. {summary}" if title and summary else (title or summary))
            if not combined:
                continue
            iso_pub, _ = standardize_timestamp(published)
            items.append(
                RetrievedSignal(
                    source_type="rss_feed",
                    source_name=f"Atom: {feed_title}",
                    source_record_id=entry_id or link,
                    original_url=link,
                    content=combined,
                    author_reference=author,
                    published_at=iso_pub,
                    product_category=category,
                    metadata={"feed_url": feed_url, "title": title},
                )
            )
    else:
        raise ValueError(f"Unsupported feed root element '<{root_name}>'. Expected RSS or Atom.")

    return items


class RssFeedConnector(BaseConnector):
    connector_type = "rss_feed"
    display_name = "Public RSS / Atom Feeds"
    access_policy = "Open Permitted Syndication"
    required_env_vars = []
    description = (
        "Retrieves permitted public editorial, trade, and community RSS/Atom feeds with "
        "SSRF protection, private-network blocking, redirect validation, and size caps."
    )

    def __init__(self, http_client: httpx.Client | None = None, *, resolve_dns: bool = True) -> None:
        self._client = http_client
        self._resolve_dns = resolve_dns

    def is_configured(self) -> bool:
        return True

    def validate_credentials(self) -> tuple[bool, str]:
        return True, "No API credentials required for permitted public RSS/Atom feeds."

    def _safe_get(self, url: str) -> str:
        settings = get_settings()
        current_url = validate_external_url(url, resolve_dns=self._resolve_dns)
        max_bytes = settings.rss_max_response_bytes
        timeout = settings.rss_timeout_seconds
        max_redirects = settings.rss_max_redirects

        close_after = self._client is None
        client = self._client or httpx.Client(timeout=timeout, follow_redirects=False)
        try:
            for hop in range(max_redirects + 1):
                resp = client.get(
                    current_url,
                    headers={"User-Agent": settings.reddit_user_agent, "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml"},
                )
                if resp.status_code in (301, 302, 303, 307, 308):
                    location = resp.headers.get("location")
                    if not location:
                        raise ValueError("Redirect response missing Location header.")
                    if hop >= max_redirects:
                        raise ValueError(f"Exceeded maximum redirect limit ({max_redirects}).")
                    next_url = urljoin(current_url, location)
                    current_url = validate_external_url(next_url, resolve_dns=self._resolve_dns)
                    continue

                if resp.status_code >= 400:
                    raise ValueError(f"Feed returned HTTP {resp.status_code}.")

                raw_bytes = resp.content
                if len(raw_bytes) > max_bytes:
                    raise ValueError(
                        f"Feed response ({len(raw_bytes)} bytes) exceeds security limit ({max_bytes} bytes)."
                    )
                return raw_bytes.decode(resp.encoding or "utf-8", errors="replace")
            raise ValueError("Exceeded maximum redirect limit.")
        finally:
            if close_after:
                client.close()

    def test_connection(self, **kwargs: Any) -> ConnectorTestResult:
        feed_url = str(kwargs.get("feed_url") or "").strip()
        checked_at = utc_now_iso()
        if not feed_url:
            return ConnectorTestResult(
                connector_type="rss_feed",
                status="READY",
                ok=True,
                message="RSS/Atom connector ready. Supply a public feed URL to test connectivity.",
                checked_at=checked_at,
            )
        try:
            xml_text = self._safe_get(feed_url)
            parsed = parse_feed_xml(xml_text, feed_url)
            return ConnectorTestResult(
                connector_type="rss_feed",
                status="CONNECTED",
                ok=True,
                message=f"Connected and parsed {len(parsed)} feed entries from {feed_url}.",
                checked_at=checked_at,
                details={"entry_count": len(parsed), "feed_url": feed_url},
            )
        except (SSRFError, ValueError, httpx.HTTPError) as exc:
            return ConnectorTestResult(
                connector_type="rss_feed",
                status="ERROR",
                ok=False,
                message=str(exc),
                checked_at=checked_at,
                details={"feed_url": feed_url},
            )

    def fetch(self, **kwargs: Any) -> ConnectorFetchResult:
        feed_url = str(kwargs.get("feed_url") or "").strip()
        if not feed_url:
            raise ValueError("feed_url is required for RSS/Atom ingestion.")
        category = kwargs.get("product_category")
        limit = int(kwargs.get("limit") or 50)
        xml_text = self._safe_get(feed_url)
        items = parse_feed_xml(xml_text, feed_url, category=category)[:limit]
        return ConnectorFetchResult(items=items)
