"""Safe proxy for public Facebook/Instagram thumbnail images.

The browser cannot reliably load some signed social CDN URLs directly. This
endpoint fetches only known social-media image CDN hosts, follows a small
number of validated redirects, and returns image bytes with a short cache.
"""
from __future__ import annotations

from urllib.parse import urljoin, urlparse

import httpx
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import Response

router = APIRouter()
_ALLOWED_SUFFIXES = ("cdninstagram.com", "fbcdn.net", "fbsbx.com")
_MAX_IMAGE_BYTES = 8 * 1024 * 1024


def is_allowed_social_image_url(value: str) -> bool:
    try:
        parsed = urlparse(value)
        host = (parsed.hostname or "").lower().rstrip(".")
        return (
            parsed.scheme == "https"
            and bool(host)
            and parsed.username is None
            and parsed.password is None
            and (parsed.port in (None, 443))
            and any(host == suffix or host.endswith("." + suffix) for suffix in _ALLOWED_SUFFIXES)
        )
    except ValueError:
        return False


@router.get("/media/thumbnail")
async def proxy_social_thumbnail(url: str = Query(..., min_length=12, max_length=4096)):
    """Return a public social CDN thumbnail without exposing CDN hotlink rules."""
    if not is_allowed_social_image_url(url):
        raise HTTPException(status_code=400, detail="Unsupported thumbnail host")

    current_url = url
    timeout = httpx.Timeout(12.0, connect=5.0)
    try:
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=False) as client:
            for _ in range(4):
                if not is_allowed_social_image_url(current_url):
                    raise HTTPException(status_code=400, detail="Thumbnail redirect host is not allowed")
                host = (urlparse(current_url).hostname or "").lower()
                referer = "https://www.instagram.com/" if host.endswith("cdninstagram.com") else "https://www.facebook.com/"
                async with client.stream(
                    "GET",
                    current_url,
                    headers={
                        "User-Agent": "Mozilla/5.0 (compatible; ViralScopeThumbnail/1.0)",
                        "Accept": "image/avif,image/webp,image/apng,image/*,*/*;q=0.8",
                        "Referer": referer,
                    },
                ) as upstream:
                    if upstream.status_code in {301, 302, 303, 307, 308}:
                        location = upstream.headers.get("location")
                        if not location:
                            raise HTTPException(status_code=502, detail="Thumbnail redirect was incomplete")
                        current_url = urljoin(current_url, location)
                        continue
                    if upstream.status_code != 200:
                        raise HTTPException(status_code=502, detail=f"Thumbnail provider returned HTTP {upstream.status_code}")
                    content_type = upstream.headers.get("content-type", "").split(";", 1)[0].strip().lower()
                    if not content_type.startswith("image/"):
                        raise HTTPException(status_code=415, detail="Thumbnail provider did not return an image")
                    declared_length = upstream.headers.get("content-length")
                    if declared_length and declared_length.isdigit() and int(declared_length) > _MAX_IMAGE_BYTES:
                        raise HTTPException(status_code=413, detail="Thumbnail image is too large")
                    chunks: list[bytes] = []
                    size = 0
                    async for chunk in upstream.aiter_bytes():
                        size += len(chunk)
                        if size > _MAX_IMAGE_BYTES:
                            raise HTTPException(status_code=413, detail="Thumbnail image is too large")
                        chunks.append(chunk)
                    return Response(
                        content=b"".join(chunks),
                        media_type=content_type,
                        headers={
                            "Cache-Control": "public, max-age=21600, stale-while-revalidate=86400",
                            "X-Content-Type-Options": "nosniff",
                        },
                    )
    except HTTPException:
        raise
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail="Could not retrieve thumbnail from social CDN") from exc
    raise HTTPException(status_code=502, detail="Too many thumbnail redirects")
