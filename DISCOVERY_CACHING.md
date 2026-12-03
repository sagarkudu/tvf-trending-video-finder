# Persistent discovery, on-demand refresh, and scheduled fetching

## Runtime behaviour

- `GET /api/v1/trending` serves previously discovered videos from PostgreSQL. It does not call platform providers when records already exist.
- `GET /api/v1/trending?refresh=true` bypasses the saved feed and fetches fresh results from active providers. Successful results are upserted into `videos` and their provider metadata is retained in `video_sources`.
- The home page's **Fetch latest** button uses the forced-refresh endpoint. Normal page loads use the database-backed feed.
- The Discovery Sources page's **Test live discovery** action forces a fresh run of the selected provider on demand and persists returned results.
- Redis remains an optional short-lived acceleration cache for live discovery/search requests. PostgreSQL is the durable source of truth for the trending feed.

## Scheduled discovery

Celery Beat is already part of the Docker Compose stack (`scheduler` service). The default discovery cadence is now 900 seconds (15 minutes).

Set this in `.env` to change it:

```env
DISCOVERY_INTERVAL_SECONDS=900
```

The value is clamped to at least 60 seconds. Rebuild/recreate the scheduler after changing it:

```bash
docker compose up -d --build scheduler worker backend
```

Ensure the `scheduler` and `worker` services are running; Beat only enqueues the task and the worker executes it.

## Reels and platform limitations

Instagram and Facebook indexed-search providers discover publicly indexed Reel/video URLs. Their coverage depends on search-engine indexing and is not a complete real-time platform feed. The authorized Instagram Graph API provider only returns media exposed to the configured professional account and permissions. The Facebook Graph API provider reads eligible video attachments from configured authorized Page feeds; Meta does not expose a generally readable Page Reels discovery edge through this implementation.

The database serializer retains provider-specific media metadata, including `media_type`, `media_product_type`, and discovery method, so the Reels/Videos filter can classify persisted records after reload.

## Verification

Backend tests: `python -m pytest -q` (69 passed in the updated project snapshot).

## YouTube Shorts discovery

The YouTube provider runs a separate `search.list` pass for Shorts candidates in addition to the standard `mostPopular` chart. It requests short-duration results for the configured `YOUTUBE_REGION_CODE`, fetches details, excludes items longer than 180 seconds, and stores qualifying results with `content_type=short`, `media_type=SHORT`, and a `/shorts/{videoId}` permalink. The provider mixes Shorts and regular videos in the returned limit so the standard trending chart cannot crowd all Shorts out of the feed. YouTube Data API does not expose a definitive vertical-orientation/Shorts flag, so this is a best-effort classification based on Shorts search results and duration, not a guarantee of complete Shorts coverage.
