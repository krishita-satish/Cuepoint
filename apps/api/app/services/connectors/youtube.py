"""Official YouTube Data API v3 Connector with quota tracking & disabled-comment handling."""
from __future__ import annotations

from typing import Any

import httpx

from app.core.config import get_settings
from app.schemas.signals import ConnectorTestResult
from app.services.connectors.base import BaseConnector, ConnectorFetchResult, RetrievedSignal
from app.services.normalization import normalize_content, standardize_timestamp
from app.services.storage import utc_now_iso


class YouTubeConnector(BaseConnector):
    connector_type = "youtube_api"
    display_name = "YouTube Data API v3"
    access_policy = "Official Google Data API v3"
    required_env_vars = ["YOUTUBE_API_KEY"]
    description = (
        "Retrieves public video metadata and permitted comment threads via YouTube Data API v3 "
        "with daily quota accounting and respectful handling of disabled comments."
    )

    def __init__(self, http_client: httpx.Client | None = None) -> None:
        self._client = http_client

    def is_configured(self) -> bool:
        return bool(get_settings().youtube_api_key)

    def validate_credentials(self) -> tuple[bool, str]:
        if not self.is_configured():
            return False, "NOT CONFIGURED: Set YOUTUBE_API_KEY in server environment."
        return True, "YouTube Data API key present."

    def test_connection(self, **kwargs: Any) -> ConnectorTestResult:
        checked_at = utc_now_iso()
        ok, msg = self.validate_credentials()
        if not ok:
            return ConnectorTestResult(
                connector_type="youtube_api",
                status="NOT_CONFIGURED",
                ok=False,
                message=msg,
                checked_at=checked_at,
            )
        s = get_settings()
        close_after = self._client is None
        client = self._client or httpx.Client(timeout=10)
        try:
            resp = client.get(
                "https://www.googleapis.com/youtube/v3/videoCategories",
                params={"part": "snippet", "regionCode": "US", "key": s.youtube_api_key},
            )
            if resp.status_code in (400, 401, 403):
                return ConnectorTestResult(
                    connector_type="youtube_api",
                    status="AUTH_ERROR",
                    ok=False,
                    message=f"YouTube API rejected credentials (HTTP {resp.status_code}).",
                    checked_at=checked_at,
                )
            resp.raise_for_status()
            return ConnectorTestResult(
                connector_type="youtube_api",
                status="CONNECTED",
                ok=True,
                message="YouTube Data API v3 connectivity verified (1 quota unit used).",
                checked_at=checked_at,
                details={"quota_units_used": 1, "daily_quota_limit": s.youtube_daily_quota_limit},
            )
        except Exception as exc:
            return ConnectorTestResult(
                connector_type="youtube_api",
                status="ERROR",
                ok=False,
                message=str(exc),
                checked_at=checked_at,
            )
        finally:
            if close_after:
                client.close()

    def fetch(self, **kwargs: Any) -> ConnectorFetchResult:
        ok, msg = self.validate_credentials()
        if not ok:
            raise RuntimeError(msg)

        s = get_settings()
        query = str(kwargs.get("query") or "sunscreen review").strip()
        max_videos = min(10, max(1, int(kwargs.get("max_videos") or 3)))
        include_comments = bool(kwargs.get("include_comments", True))
        category = kwargs.get("product_category")

        quota_used = 0
        warnings: list[str] = []
        items: list[RetrievedSignal] = []

        close_after = self._client is None
        client = self._client or httpx.Client(timeout=15)
        try:
            search_resp = client.get(
                "https://www.googleapis.com/youtube/v3/search",
                params={
                    "part": "snippet",
                    "type": "video",
                    "q": query,
                    "maxResults": max_videos,
                    "key": s.youtube_api_key,
                },
            )
            quota_used += 100
            if search_resp.status_code == 403:
                raise RuntimeError("YouTube API quota exceeded or forbidden (HTTP 403).")
            search_resp.raise_for_status()
            data = search_resp.json()
            next_token = data.get("nextPageToken")

            for entry in data.get("items", []):
                vid = entry.get("id", {}).get("videoId")
                snip = entry.get("snippet", {})
                if not vid:
                    continue
                video_url = f"https://www.youtube.com/watch?v={vid}"
                iso_pub, _ = standardize_timestamp(snip.get("publishedAt"))
                title_desc = normalize_content(f"{snip.get('title', '')}. {snip.get('description', '')}")
                if title_desc:
                    items.append(
                        RetrievedSignal(
                            source_type="youtube_api",
                            source_name=f"YouTube: {snip.get('channelTitle') or 'Channel'}",
                            source_record_id=f"video:{vid}",
                            original_url=video_url,
                            content=title_desc,
                            author_reference=snip.get("channelId"),
                            published_at=iso_pub,
                            product_category=category,
                            metadata={"video_id": vid, "kind": "video_metadata"},
                        )
                    )

                if include_comments:
                    c_resp = client.get(
                        "https://www.googleapis.com/youtube/v3/commentThreads",
                        params={
                            "part": "snippet",
                            "videoId": vid,
                            "maxResults": 10,
                            "textFormat": "plainText",
                            "key": s.youtube_api_key,
                        },
                    )
                    quota_used += 1
                    if c_resp.status_code == 403:
                        warnings.append(f"Comments disabled or restricted on video {vid}; skipped respectfully.")
                        continue
                    if c_resp.status_code >= 400:
                        warnings.append(f"Failed to fetch comments for video {vid} (HTTP {c_resp.status_code}).")
                        continue
                    for thread in c_resp.json().get("items", []):
                        top = thread.get("snippet", {}).get("topLevelComment", {})
                        c_snip = top.get("snippet", {})
                        text = normalize_content(c_snip.get("textDisplay", ""))
                        if not text:
                            continue
                        c_pub, _ = standardize_timestamp(c_snip.get("publishedAt"))
                        items.append(
                            RetrievedSignal(
                                source_type="youtube_api",
                                source_name="YouTube Comments",
                                source_record_id=f"comment:{top.get('id')}",
                                original_url=video_url,
                                content=text,
                                author_reference=c_snip.get("authorChannelId", {}).get("value"),
                                published_at=c_pub,
                                product_category=category,
                                metadata={"video_id": vid, "like_count": c_snip.get("likeCount", 0)},
                            )
                        )

            return ConnectorFetchResult(
                items=items,
                next_cursor=next_token,
                quota_units_used=quota_used,
                warnings=warnings,
            )
        finally:
            if close_after:
                client.close()
