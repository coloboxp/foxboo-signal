"""Optional social API clients used by the collector orchestrator."""

from __future__ import annotations

import base64
import binascii
import json
from collections.abc import Callable
from typing import Any

import httpx

from .models import SocialFetchResult, SocialItem, SocialPullRequest

GRAPH_API_BASE = "https://graph.facebook.com/v20.0"
TIKTOK_TOKEN_URL = "https://open.tiktokapis.com/v2/oauth/token/"
TIKTOK_RESEARCH_QUERY_URL = "https://open.tiktokapis.com/v2/research/video/query/"
SOCIAL_CURSOR_PREFIX = "foxboo-social-cursor:v1:"


def fetch_social_items(
    request: SocialPullRequest,
    env: dict[str, str],
) -> SocialFetchResult:
    """Fetch source items through the approved client for the requested source."""
    source = request.source
    if source in {"instagram", "instagram_hashtag"}:
        return fetch_instagram_graph(request, env)
    if source == "facebook":
        return fetch_facebook_graph(request, env)
    if source == "meta_content_library":
        return fetch_meta_content_library(request, env)
    if source == "tiktok":
        return fetch_tiktok_research(request, env)
    if source == "x":
        return fetch_x_recent_search(request, env)
    if source == "youtube":
        return fetch_youtube_videos(request, env)
    if source == "youtube_comments":
        return fetch_youtube_comments(request, env)
    if source == "reddit":
        return fetch_reddit(request, env)
    if source == "google_trends":
        return fetch_google_trends(request, env)
    raise ValueError(f"Unsupported source collector: {source}")


def fetch_instagram_graph(
    request: SocialPullRequest,
    env: dict[str, str],
    *,
    get: Callable[..., httpx.Response] | None = None,
) -> SocialFetchResult:
    """Fetch Instagram media through approved Meta Graph API access."""
    _init_meta_sdk(env)
    token = _required(env, "META_GRAPH_ACCESS_TOKEN")
    business_account_id = request.source_params.get("business_account_id") or env.get(
        "INSTAGRAM_BUSINESS_ACCOUNT_ID"
    )
    hashtag_ids = request.source_params.get("hashtag_ids") or _csv(env.get("INSTAGRAM_HASHTAG_IDS"))
    if hashtag_ids and not business_account_id:
        raise ValueError("Instagram hashtag pulls require INSTAGRAM_BUSINESS_ACCOUNT_ID")
    if hashtag_ids:
        items: list[SocialItem] = []
        next_cursor = None
        for hashtag_id in hashtag_ids:
            url = f"{GRAPH_API_BASE}/{hashtag_id}/recent_media"
            response = _http_get(
                get,
                url,
                params={
                    "user_id": business_account_id,
                    "fields": "id,caption,permalink,timestamp,like_count,comments_count",
                    "limit": min(request.max_results, 50),
                    "access_token": token,
                    "after": request.cursor,
                },
                timeout=30,
            )
            response.raise_for_status()
            payload = response.json()
            next_cursor = _paging_after(payload) or next_cursor
            items.extend(_meta_items(payload, platform="instagram", content_type="instagram_hashtag"))
        return SocialFetchResult(items=items[: request.max_results], next_cursor=next_cursor)
    if not business_account_id:
        raise ValueError("Instagram pulls require INSTAGRAM_BUSINESS_ACCOUNT_ID")
    response = _http_get(
        get,
        f"{GRAPH_API_BASE}/{business_account_id}/media",
        params={
            "fields": "id,caption,permalink,timestamp,like_count,comments_count",
            "limit": min(request.max_results, 50),
            "access_token": token,
            "after": request.cursor,
        },
        timeout=30,
    )
    response.raise_for_status()
    payload = response.json()
    return SocialFetchResult(
        items=_meta_items(payload, platform="instagram", content_type="instagram_media"),
        next_cursor=_paging_after(payload),
    )


def fetch_facebook_graph(
    request: SocialPullRequest,
    env: dict[str, str],
    *,
    get: Callable[..., httpx.Response] | None = None,
) -> SocialFetchResult:
    """Fetch Facebook page posts through approved Graph API access."""
    _init_meta_sdk(env)
    token = _required(env, "META_GRAPH_ACCESS_TOKEN")
    page_ids = request.source_params.get("page_ids") or _csv(env.get("FACEBOOK_PAGE_IDS"))
    if not page_ids:
        raise ValueError("Facebook pulls require FACEBOOK_PAGE_IDS or page_ids")
    items: list[SocialItem] = []
    next_cursor = None
    for page_id in page_ids:
        response = _http_get(
            get,
            f"{GRAPH_API_BASE}/{page_id}/posts",
            params={
                "fields": "id,message,permalink_url,created_time,shares,comments.summary(true),likes.summary(true)",
                "limit": min(request.max_results, 50),
                "access_token": token,
                "after": request.cursor,
            },
            timeout=30,
        )
        response.raise_for_status()
        payload = response.json()
        next_cursor = _paging_after(payload) or next_cursor
        items.extend(_facebook_items(payload, page_id=page_id))
    return SocialFetchResult(items=items[: request.max_results], next_cursor=next_cursor)


def fetch_meta_content_library(request: SocialPullRequest, env: dict[str, str]) -> SocialFetchResult:
    """Guard Meta Content Library until the approved endpoint contract is known."""
    _ = request, env
    raise ValueError(
        "Meta Content Library is registered but not live. Add the approved endpoint adapter "
        "before using collect_meta_content_library."
    )


def fetch_tiktok_research(
    request: SocialPullRequest,
    env: dict[str, str],
    *,
    client_factory: Callable[..., httpx.Client] | None = None,
) -> SocialFetchResult:
    """Fetch TikTok Research API videos when approved credentials exist."""
    token = _tiktok_client_access_token(env, client_factory=client_factory)
    fields = env.get("TIKTOK_RESEARCH_DEFAULT_FIELDS") or (
        "id,create_time,username,region_code,video_description,like_count,comment_count,"
        "share_count,view_count,music_id,hashtag_names,effect_ids,playlist_id,voice_to_text,"
        "favorites_count,video_duration,video_mention_list"
    )
    region_codes = request.source_params.get("region_codes") or _csv(env.get("TIKTOK_RESEARCH_DEFAULT_REGION_CODES"))
    query = request.query or env.get("TIKTOK_DEFAULT_QUERY")
    if not query:
        raise ValueError("TikTok Research API pulls require a query")
    body: dict[str, Any] = {
        "query": {
            "and": [
                {"operation": "IN", "field_name": "keyword", "field_values": [query]},
            ]
        },
        "max_count": min(request.max_results, int(env.get("TIKTOK_RESEARCH_DEFAULT_MAX_COUNT") or 100)),
        "is_random": False,
    }
    if region_codes:
        body["query"]["and"].append(
            {"operation": "IN", "field_name": "region_code", "field_values": region_codes}
        )
    if request.since:
        body["start_date"] = request.since
    if request.until:
        body["end_date"] = request.until
    resume = decode_social_cursor("tiktok", request.cursor)
    tiktok_cursor = resume.get("cursor") or (_legacy_cursor_value("tiktok", request.cursor) if request.cursor else None)
    if tiktok_cursor:
        body["cursor"] = tiktok_cursor
    search_id = request.source_params.get("search_id") or resume.get("search_id")
    if search_id:
        body["search_id"] = search_id
    with _http_client(client_factory, timeout=30) as client:
        response = client.post(
            TIKTOK_RESEARCH_QUERY_URL,
            params={"fields": fields},
            json=body,
            headers={"Authorization": f"Bearer {token}"},
        )
        response.raise_for_status()
        payload = response.json()
    rows = payload.get("data", {}).get("videos") or payload.get("videos") or []
    items = [_tiktok_item(row) for row in rows]
    data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
    next_cursor = str(data.get("cursor") or payload.get("cursor") or "") or None
    next_search_id = str(data.get("search_id") or payload.get("search_id") or search_id or "") or None
    has_more = _payload_bool(data, payload, "has_more")
    return SocialFetchResult(
        items=[item for item in items if item.text],
        next_cursor=encode_social_cursor(
            "tiktok",
            {"cursor": next_cursor, "search_id": next_search_id, "has_more": has_more},
        )
        if next_cursor or next_search_id or has_more is not None
        else None,
        warnings=[] if has_more else ["No further TikTok cursor returned."],
    )


def fetch_x_recent_search(request: SocialPullRequest, env: dict[str, str]) -> SocialFetchResult:
    """Fetch X recent search results through Tweepy and official API access."""
    try:
        import tweepy
    except ImportError as exc:  # pragma: no cover - optional dependency guard.
        raise RuntimeError("Install the x extra with: pip install -e '.[x]'") from exc

    query = request.query or env.get("X_DEFAULT_QUERY")
    if not query:
        raise ValueError("X recent search requires a query")
    max_results = min(max(request.max_results, 10), 100)
    client = tweepy.Client(_required(env, "X_BEARER_TOKEN"), wait_on_rate_limit=True)
    response = client.search_recent_tweets(
        query=query,
        max_results=max_results,
        start_time=request.since,
        end_time=request.until,
        next_token=request.cursor or request.source_params.get("next_token"),
        tweet_fields=["created_at", "public_metrics", "author_id", "lang"],
        expansions=["author_id", "attachments.media_keys", "geo.place_id", "referenced_tweets.id"],
        media_fields=["type", "url", "preview_image_url", "duration_ms"],
        place_fields=["country", "country_code", "full_name", "geo", "name", "place_type"],
        user_fields=["username"],
    )
    users = {
        str(user.id): getattr(user, "username", None)
        for user in (getattr(response, "includes", {}) or {}).get("users", [])
    }
    return SocialFetchResult(
        items=[_x_item(tweet, users=users) for tweet in response.data or []],
        next_cursor=(response.meta or {}).get("next_token"),
    )


def fetch_youtube_videos(
    request: SocialPullRequest,
    env: dict[str, str],
    *,
    build_service: Callable[..., Any] | None = None,
) -> SocialFetchResult:
    """Fetch YouTube search results through the official Data API."""
    if build_service is None:
        try:
            from googleapiclient.discovery import build as build_service
        except ImportError as exc:  # pragma: no cover - optional dependency guard.
            raise RuntimeError("Install the collectors extra before using YouTube collectors.") from exc

    service = build_service("youtube", "v3", developerKey=_required(env, "YOUTUBE_API_KEY"))
    page_token = _youtube_page_token("youtube", request.cursor)
    response = (
        service.search()
        .list(
            part="snippet",
            q=request.query,
            type="video",
            maxResults=min(request.max_results, 50),
            publishedAfter=request.since,
            regionCode=request.source_params.get("region_code") or env.get("YOUTUBE_DEFAULT_REGION"),
            pageToken=page_token,
        )
        .execute()
    )
    next_page_token = response.get("nextPageToken")
    return SocialFetchResult(
        items=[_youtube_item(row) for row in response.get("items", [])],
        next_cursor=encode_social_cursor("youtube", {"page_token": next_page_token}) if next_page_token else None,
    )


def fetch_youtube_comments(
    request: SocialPullRequest,
    env: dict[str, str],
    *,
    build_service: Callable[..., Any] | None = None,
) -> SocialFetchResult:
    """Fetch YouTube comments through the official Data API."""
    if build_service is None:
        try:
            from googleapiclient.discovery import build as build_service
        except ImportError as exc:  # pragma: no cover - optional dependency guard.
            raise RuntimeError("Install the collectors extra before using YouTube collectors.") from exc

    video_id = request.source_params.get("video_id")
    if not video_id:
        raise ValueError("YouTube comment pulls require video_id")
    service = build_service("youtube", "v3", developerKey=_required(env, "YOUTUBE_API_KEY"))
    page_token = _youtube_page_token("youtube_comments", request.cursor)
    response = (
        service.commentThreads()
        .list(
            part="snippet",
            videoId=video_id,
            maxResults=min(request.max_results, 100),
            pageToken=page_token,
            textFormat="plainText",
        )
        .execute()
    )
    next_page_token = response.get("nextPageToken")
    return SocialFetchResult(
        items=[_youtube_comment_item(row, video_id=video_id) for row in response.get("items", [])],
        next_cursor=encode_social_cursor("youtube_comments", {"page_token": next_page_token})
        if next_page_token
        else None,
    )


def fetch_reddit(request: SocialPullRequest, env: dict[str, str]) -> SocialFetchResult:
    """Fetch public Reddit search results through PRAW."""
    try:
        import praw
    except ImportError as exc:  # pragma: no cover - optional dependency guard.
        raise RuntimeError("Install the collectors extra before using Reddit collectors.") from exc

    query = request.query
    if not query:
        raise ValueError("Reddit pulls require a query")
    reddit = praw.Reddit(
        client_id=_required(env, "REDDIT_CLIENT_ID"),
        client_secret=_required(env, "REDDIT_CLIENT_SECRET"),
        user_agent=_required(env, "REDDIT_USER_AGENT"),
        check_for_async=False,
    )
    subreddits = request.source_params.get("subreddits") or _csv(env.get("REDDIT_DEFAULT_SUBREDDITS")) or ["all"]
    items: list[SocialItem] = []
    for subreddit_name in subreddits:
        subreddit = reddit.subreddit(subreddit_name)
        for post in subreddit.search(
            query,
            sort=request.source_params.get("sort") or "relevance",
            time_filter=request.source_params.get("time_window") or env.get("REDDIT_DEFAULT_TIME_WINDOW") or "month",
            limit=request.max_results,
        ):
            items.append(_reddit_item(post, subreddit_name=subreddit_name))
            if len(items) >= request.max_results:
                break
    return SocialFetchResult(items=items[: request.max_results])


def fetch_google_trends(request: SocialPullRequest, env: dict[str, str]) -> SocialFetchResult:
    """Fetch Google Trends interest rows through pytrends when available."""
    try:
        from pytrends.request import TrendReq
    except ImportError as exc:  # pragma: no cover - optional dependency guard.
        raise RuntimeError("Install the collectors extra before using Google Trends collectors.") from exc

    keywords = request.source_params.get("keywords")
    if not keywords and request.query:
        keywords = [request.query]
    keywords = keywords or []
    keywords = [keyword for keyword in keywords if keyword]
    if not keywords:
        raise ValueError("Google Trends pulls require at least one keyword")
    pytrends = TrendReq(hl=env.get("GOOGLE_TRENDS_HL") or "en-US", tz=int(env.get("GOOGLE_TRENDS_TZ") or 360))
    pytrends.build_payload(
        keywords,
        timeframe=request.source_params.get("timeframe") or env.get("GOOGLE_TRENDS_TIMEFRAME") or "today 3-m",
        geo=request.source_params.get("geo") or env.get("GOOGLE_TRENDS_GEO") or "",
        gprop=request.source_params.get("property") or env.get("GOOGLE_TRENDS_PROPERTY") or "",
    )
    frame = pytrends.interest_over_time()
    items: list[SocialItem] = []
    for index, row in frame.head(request.max_results).iterrows():
        values = {keyword: int(row[keyword]) for keyword in keywords if keyword in row}
        text = ", ".join(f"{key}: {value}" for key, value in values.items())
        items.append(
            SocialItem(
                platform="google_trends",
                external_id=f"trends:{index.isoformat()}:{','.join(keywords)}",
                title=f"Google Trends {index.date()}",
                text=text,
                content_type="trend_signal",
                published_at=index.isoformat(),
                engagement=values,
                raw={"date": index.isoformat(), "values": values},
            )
        )
    return SocialFetchResult(items=items)


def _init_meta_sdk(env: dict[str, str]) -> None:
    try:
        from facebook_business.api import FacebookAdsApi
    except ImportError as exc:  # pragma: no cover - optional dependency guard.
        raise RuntimeError("Install the collectors extra before using Meta collectors.") from exc
    FacebookAdsApi.init(
        app_id=_required(env, "META_APP_ID"),
        app_secret=_required(env, "META_APP_SECRET"),
        access_token=_required(env, "META_GRAPH_ACCESS_TOKEN"),
    )


def _tiktok_client_access_token(
    env: dict[str, str],
    *,
    client_factory: Callable[..., httpx.Client] | None,
) -> str:
    with _http_client(client_factory, timeout=30) as client:
        response = client.post(
            TIKTOK_TOKEN_URL,
            data={
                "client_key": _required(env, "TIKTOK_RESEARCH_CLIENT_KEY"),
                "client_secret": _required(env, "TIKTOK_RESEARCH_CLIENT_SECRET"),
                "grant_type": "client_credentials",
            },
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        response.raise_for_status()
        payload = response.json()
    token = str(payload.get("access_token") or payload.get("data", {}).get("access_token") or "")
    if not token:
        raise ValueError("TikTok token endpoint did not return an access token")
    return token


def encode_social_cursor(source: str, fields: dict[str, Any]) -> str:
    """Encode source-specific resume data so job output can expose only fingerprints."""
    normalized = source.strip().lower().replace(" ", "_").replace("-", "_")
    payload = {
        key: value
        for key, value in fields.items()
        if value is not None and value != "" and value != [] and value != {}
    }
    if not payload:
        raise ValueError("Social cursor payload must include at least one resume field")
    payload["source"] = normalized
    rendered = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    encoded = base64.urlsafe_b64encode(rendered).decode("ascii").rstrip("=")
    return f"{SOCIAL_CURSOR_PREFIX}{encoded}"


def decode_social_cursor(source: str, cursor: str | None) -> dict[str, Any]:
    """Decode source-specific resume data, accepting legacy raw cursors for compatibility."""
    normalized = source.strip().lower().replace(" ", "_").replace("-", "_")
    if not cursor:
        return {}
    if not cursor.startswith(SOCIAL_CURSOR_PREFIX):
        value = _legacy_cursor_value(normalized, cursor)
        if normalized in {"youtube", "youtube_comments"}:
            return {"page_token": value}
        if normalized == "tiktok":
            return {"cursor": value}
        return {"cursor": value}
    encoded = cursor.removeprefix(SOCIAL_CURSOR_PREFIX)
    padded = encoded + "=" * (-len(encoded) % 4)
    try:
        payload = json.loads(base64.urlsafe_b64decode(padded).decode("utf-8"))
    except (binascii.Error, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("Social cursor payload is not valid") from exc
    if not isinstance(payload, dict) or payload.get("source") != normalized:
        raise ValueError("Social cursor source does not match the requested source")
    return {key: value for key, value in payload.items() if key != "source"}


def _http_get(
    get: Callable[..., httpx.Response] | None,
    url: str,
    **kwargs: Any,
) -> httpx.Response:
    if get is None:
        return httpx.get(url, trust_env=False, **kwargs)
    return get(url, **kwargs)


def _http_client(client_factory: Callable[..., httpx.Client] | None, **kwargs: Any) -> httpx.Client:
    if client_factory is None:
        return httpx.Client(trust_env=False, **kwargs)
    if client_factory is httpx.Client:
        return client_factory(trust_env=False, **kwargs)
    return client_factory(**kwargs)


def _youtube_page_token(source: str, cursor: str | None) -> str | None:
    if not cursor:
        return None
    return str(decode_social_cursor(source, cursor).get("page_token") or cursor)


def _legacy_cursor_value(source: str, cursor: str | None) -> str | None:
    _ = source
    return cursor


def _payload_bool(primary: dict[str, Any], secondary: dict[str, Any], key: str) -> bool | None:
    for source in (primary, secondary):
        if key not in source:
            continue
        value = source[key]
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            return value.strip().lower() in {"1", "true", "yes", "on"}
        return bool(value)
    return None


def _meta_items(payload: dict[str, Any], *, platform: str, content_type: str) -> list[SocialItem]:
    return [
        SocialItem(
            platform=platform,
            external_id=str(row.get("id")) if row.get("id") else None,
            url=row.get("permalink") or row.get("permalink_url"),
            text=row.get("caption") or row.get("message") or "",
            content_type=content_type,
            published_at=row.get("timestamp") or row.get("created_time"),
            engagement={
                "likes": row.get("like_count") or _summary_count(row.get("likes")),
                "comments": row.get("comments_count") or _summary_count(row.get("comments")),
                "shares": (row.get("shares") or {}).get("count") if isinstance(row.get("shares"), dict) else None,
            },
            raw=row,
        )
        for row in payload.get("data", [])
        if row.get("caption") or row.get("message")
    ]


def _facebook_items(payload: dict[str, Any], *, page_id: str) -> list[SocialItem]:
    items = _meta_items(payload, platform="facebook", content_type="facebook_post")
    for item in items:
        item.metadata["page_id"] = page_id
    return items


def _tiktok_item(row: dict[str, Any]) -> SocialItem:
    return SocialItem(
        platform="tiktok",
        external_id=str(row.get("id")) if row.get("id") else None,
        url=row.get("share_url"),
        title=row.get("video_description")[:80] if row.get("video_description") else None,
        text=row.get("video_description") or row.get("text") or "",
        content_type="tiktok_video",
        published_at=str(row.get("create_time")) if row.get("create_time") else None,
        author=row.get("username"),
        engagement={
            "likes": row.get("like_count"),
            "comments": row.get("comment_count"),
            "shares": row.get("share_count"),
            "views": row.get("view_count"),
            "favorites_count": row.get("favorites_count"),
        },
        raw=row,
        metadata={
            "region_code": row.get("region_code"),
            "hashtags": row.get("hashtag_names") or [],
            "music_id": row.get("music_id"),
            "effect_ids": row.get("effect_ids") or [],
            "playlist_id": row.get("playlist_id"),
            "video_duration": row.get("video_duration"),
            "video_mention_list": row.get("video_mention_list") or [],
        },
    )


def _x_item(tweet: Any, *, users: dict[str, str | None]) -> SocialItem:
    metrics = getattr(tweet, "public_metrics", {}) or {}
    author_id = str(getattr(tweet, "author_id", "")) if getattr(tweet, "author_id", None) else None
    referenced = getattr(tweet, "referenced_tweets", None) or []
    relation_metadata = {}
    for relation in referenced:
        relation_type = getattr(relation, "type", None)
        relation_id = str(getattr(relation, "id", "")) if getattr(relation, "id", None) else None
        if relation_type == "replied_to":
            relation_metadata["reply_to"] = relation_id
        elif relation_type == "quoted":
            relation_metadata["quote_of"] = relation_id
        elif relation_type == "retweeted":
            relation_metadata["repost_of"] = relation_id
    return SocialItem(
        platform="x",
        external_id=str(tweet.id),
        url=f"https://x.com/i/web/status/{tweet.id}",
        text=tweet.text,
        content_type="x_post",
        published_at=getattr(getattr(tweet, "created_at", None), "isoformat", lambda: None)(),
        author=users.get(author_id or ""),
        engagement={
            "likes": metrics.get("like_count"),
            "reposts": metrics.get("retweet_count"),
            "replies": metrics.get("reply_count"),
            "quotes": metrics.get("quote_count"),
        },
        raw=getattr(tweet, "data", {}) or {},
        metadata={"author_id": author_id, **relation_metadata},
    )


def _youtube_item(row: dict[str, Any]) -> SocialItem:
    snippet = row.get("snippet") or {}
    video_id = (row.get("id") or {}).get("videoId")
    return SocialItem(
        platform="youtube",
        external_id=video_id,
        url=f"https://www.youtube.com/watch?v={video_id}" if video_id else None,
        title=snippet.get("title"),
        text=" ".join(part for part in [snippet.get("title"), snippet.get("description")] if part),
        content_type="youtube_video",
        published_at=snippet.get("publishedAt"),
        author=snippet.get("channelTitle"),
        raw=row,
        metadata={"channel_id": snippet.get("channelId")},
    )


def _youtube_comment_item(row: dict[str, Any], *, video_id: str) -> SocialItem:
    comment = ((row.get("snippet") or {}).get("topLevelComment") or {}).get("snippet") or {}
    return SocialItem(
        platform="youtube",
        external_id=row.get("id"),
        url=f"https://www.youtube.com/watch?v={video_id}&lc={row.get('id')}",
        text=comment.get("textDisplay") or comment.get("textOriginal") or "",
        content_type="youtube_comment",
        published_at=comment.get("publishedAt"),
        author=comment.get("authorDisplayName"),
        engagement={"likes": comment.get("likeCount")},
        raw=row,
        metadata={"video_id": video_id},
    )


def _reddit_item(post: Any, *, subreddit_name: str) -> SocialItem:
    return SocialItem(
        platform="reddit",
        external_id=getattr(post, "id", None),
        url=f"https://www.reddit.com{getattr(post, 'permalink', '')}",
        title=getattr(post, "title", None),
        text=" ".join(
            part for part in [getattr(post, "title", None), getattr(post, "selftext", None)] if part
        ),
        content_type="reddit_post",
        published_at=str(getattr(post, "created_utc", "")) or None,
        author=str(getattr(post, "author", "")) if getattr(post, "author", None) else None,
        engagement={
            "score": getattr(post, "score", None),
            "comments": getattr(post, "num_comments", None),
            "upvote_ratio": getattr(post, "upvote_ratio", None),
        },
        raw={"id": getattr(post, "id", None), "subreddit": subreddit_name},
        metadata={"subreddit": subreddit_name},
    )


def _required(env: dict[str, str], key: str) -> str:
    value = (env.get(key) or "").strip()
    if not value:
        raise ValueError(f"Missing required source setting: {key}")
    return value


def _csv(value: str | None) -> list[str]:
    return [part.strip() for part in (value or "").split(",") if part.strip()]


def _paging_after(payload: dict[str, Any]) -> str | None:
    cursors = (payload.get("paging") or {}).get("cursors") or {}
    return cursors.get("after")


def _summary_count(value: Any) -> Any:
    if isinstance(value, dict):
        return (value.get("summary") or {}).get("total_count")
    return None
