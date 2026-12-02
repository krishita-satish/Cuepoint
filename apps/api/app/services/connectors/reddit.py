"""Official Reddit OAuth API Connector (zero unauthorized scraping)."""
from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from typing import Any

import httpx

from app.core.config import get_settings
from app.schemas.signals import ConnectorTestResult
from app.services.connectors.base import BaseConnector, ConnectorFetchResult, RetrievedSignal
from app.services.normalization import normalize_content
from app.services.storage import utc_now_iso


class RedditConnector(BaseConnector):
    connector_type = "reddit_api"
    display_name = "Reddit Official OAuth API"
    access_policy = "Official OAuth 2.0 API"
    required_env_vars = ["REDDIT_CLIENT_ID", "REDDIT_CLIENT_SECRET"]
    description = (
        "Retrieves public subreddit posts and permitted comments via Reddit OAuth API with "
        "cursor pagination, anonymized author hashing, and rate-limit handling."
    )

    def __init__(self, http_client: httpx.Client | None = None) -> None:
        self._client = http_client

    def is_configured(self) -> bool:
        s = get_settings()
        return bool(s.reddit_client_id and s.reddit_client_secret)

    def validate_credentials(self) -> tuple[bool, str]:
        if not self.is_configured():
            return False, "NOT CONFIGURED: Set REDDIT_CLIENT_ID and REDDIT_CLIENT_SECRET in server environment."
        return True, "Reddit OAuth credentials present."

    def _obtain_token(self, client: httpx.Client) -> str:
        s = get_settings()
        resp = client.post(
            "https://www.reddit.com/api/v1/access_token",
            auth=(s.reddit_client_id, s.reddit_client_secret),
            data={"grant_type": "client_credentials"},
            headers={"User-Agent": s.reddit_user_agent},
        )
        if resp.status_code == 401:
            raise PermissionError("Reddit OAuth rejected credentials (HTTP 401).")
        if resp.status_code == 429:
            raise RuntimeError("Reddit API rate limited (HTTP 429).")
        resp.raise_for_status()
        token = resp.json().get("access_token")
        if not token:
            raise RuntimeError("Reddit OAuth response did not include access_token.")
        return str(token)

    def test_connection(self, **kwargs: Any) -> ConnectorTestResult:
        checked_at = utc_now_iso()
        ok, msg = self.validate_credentials()
        if not ok:
            return ConnectorTestResult(
                connector_type="reddit_api",
                status="NOT_CONFIGURED",
                ok=False,
                message=msg,
                checked_at=checked_at,
            )

        close_after = self._client is None
        client = self._client or httpx.Client(timeout=10)
        try:
            self._obtain_token(client)
            return ConnectorTestResult(
                connector_type="reddit_api",
                status="CONNECTED",
                ok=True,
                message="Reddit OAuth token exchange succeeded.",
                checked_at=checked_at,
            )
        except PermissionError as exc:
            return ConnectorTestResult(
                connector_type="reddit_api",
                status="AUTH_ERROR",
                ok=False,
                message=str(exc),
                checked_at=checked_at,
            )
        except Exception as exc:
            status = "RATE_LIMITED" if "429" in str(exc) else "ERROR"
            return ConnectorTestResult(
                connector_type="reddit_api",
                status=status,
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

        subreddit = str(kwargs.get("subreddit") or "SkincareAddiction").strip()
        query = str(kwargs.get("query") or "").strip()
        limit = min(100, max(1, int(kwargs.get("limit") or 25)))
        after = kwargs.get("after")
        category = kwargs.get("product_category")
        s = get_settings()

        close_after = self._client is None
        client = self._client or httpx.Client(timeout=15)
        try:
            token = self._obtain_token(client)
            headers = {"Authorization": f"Bearer {token}", "User-Agent": s.reddit_user_agent}
            params: dict[str, Any] = {"limit": limit, "restrict_sr": "on"}
            if after:
                params["after"] = after

            if query:
                url = f"https://oauth.reddit.com/r/{subreddit}/search"
                params["q"] = query
                params["sort"] = "new"
            else:
                url = f"https://oauth.reddit.com/r/{subreddit}/new"

            resp = client.get(url, headers=headers, params=params)
            if resp.status_code == 429:
                raise RuntimeError("Reddit API rate limited (HTTP 429). Retry after backoff.")
            resp.raise_for_status()
            payload = resp.json().get("data", {})
            children = payload.get("children", [])
            next_cursor = payload.get("after")
            remaining_hdr = resp.headers.get("x-ratelimit-remaining")
            rate_remaining = int(float(remaining_hdr)) if remaining_hdr else None

            items: list[RetrievedSignal] = []
            for child in children:
                post = child.get("data", {})
                title = post.get("title", "")
                selftext = post.get("selftext", "")
                text = normalize_content(f"{title}. {selftext}" if selftext else title)
                if not text:
                    continue
                created_utc = post.get("created_utc")
                pub_iso = (
                    datetime.fromtimestamp(float(created_utc), tz=timezone.utc).isoformat()
                    if created_utc
                    else None
                )
                author_raw = post.get("author") or ""
                author_ref = (
                    f"reddit:{hashlib.sha256(author_raw.encode('utf-8')).hexdigest()[:10]}"
                    if author_raw and author_raw != "[deleted]"
                    else None
                )
                permalink = post.get("permalink")
                original_url = f"https://www.reddit.com{permalink}" if permalink else None
                items.append(
                    RetrievedSignal(
                        source_type="reddit_api",
                        source_name=f"Reddit r/{subreddit}",
                        source_record_id=post.get("id"),
                        original_url=original_url,
                        content=text,
                        author_reference=author_ref,
                        published_at=pub_iso,
                        product_category=category,
                        metadata={
                            "subreddit": subreddit,
                            "score": post.get("score"),
                            "num_comments": post.get("num_comments"),
                        },
                    )
                )

            return ConnectorFetchResult(
                items=items,
                next_cursor=next_cursor,
                rate_limit_remaining=rate_remaining,
            )
        finally:
            if close_after:
                client.close()
