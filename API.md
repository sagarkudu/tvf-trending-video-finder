# API Reference

> **Version:** API v1  
> **Base URL (local):** `http://localhost:8000/api/v1`  
> Examples below use illustrative values. They show the response structure; they are not live API results.

## Contents

1. [Overview](#overview)
2. [Endpoint index](#endpoint-index)
3. [Health](#1-health)
4. [Trending feeds](#2-trending-feeds)
5. [Historical trending archive](#3-historical-trending-archive)
6. [Video details and metrics](#4-video-details-and-metrics)
7. [Discovery and search](#5-discovery-and-search)
8. [Provider and source status](#6-provider-and-source-status)
9. [Categories and insights](#7-categories-and-insights)
10. [Workflow](#8-workflow)
11. [Thumbnail proxy](#9-thumbnail-proxy)
12. [Errors, limits, and integration guidance](#errors-limits-and-integration-guidance)

## Overview

TVF exposes REST endpoints for current trending videos, historical ranking analysis, video metadata, discovery, provider status, AI insights, workflow execution, and social thumbnail retrieval.

- All API v1 routes use the `/api/v1` prefix.
- HTTP methods and parameter names below reflect the backend routes in this project.
- Most read endpoints return JSON. The thumbnail endpoint returns image bytes.
- The current and public trending feeds use persisted database records by default. Provider refresh is an explicit option on the current trending and discovery endpoints.
- Historical archive dates are inclusive calendar dates interpreted in `Asia/Kolkata` (IST).

## Endpoint index

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/health` | Service, database, cache, and provider health |
| GET | `/trending` | Current trending feed; optional refresh |
| GET | `/trending/archive` | Historical trending archive and rank history |
| GET | `/public/trending` | Stable persisted feed for external consumers |
| GET | `/videos/{video_id}` | Video details |
| GET | `/videos/{video_id}/metrics` | Captured engagement metrics history |
| GET | `/videos/{video_id}/verification` | Latest verification result |
| GET | `/discover` | Multi-provider discovery |
| GET | `/search` | Keyword-based video search |
| GET | `/providers/status` | Provider configuration and availability |
| GET | `/sources` | Registered source/provider information |
| GET | `/categories` | Available categories |
| GET | `/insights` | Latest AI-generated insights |
| POST | `/workflow/run` | Run the LangGraph discovery workflow |
| GET | `/media/thumbnail` | Safely proxy supported public Instagram/Facebook CDN thumbnails |

---

## 1. Health

### `GET /health`

Returns application and dependency health.

**Request**

```bash
curl http://localhost:8000/api/v1/health
```

**Example response**

```json
{
  "status": "healthy",
  "service": "viral-video-discovery",
  "timestamp": "2026-12-17T08:30:00+00:00",
  "database": "up",
  "cache": "up",
  "providers_registered": 8
}
```

`status` is `healthy` when the database and cache are available; otherwise it is `degraded`. Provider registration count is informational and does not by itself mean every provider has credentials configured.

## 2. Trending feeds

### `GET /trending`

Returns the current trending feed. It prefers persisted database results. Set `refresh=true` to request a provider refresh.

| Query parameter | Type | Default | Constraints / meaning |
|---|---|---:|---|
| `limit` | integer | `60` | 1–100 |
| `refresh` | boolean | `false` | `true` requests fresh provider data |

**Examples**

```bash
# Read persisted trending results
curl "http://localhost:8000/api/v1/trending?limit=60"

# Request a provider refresh
curl "http://localhost:8000/api/v1/trending?limit=60&refresh=true"
```

The response is produced by the discovery service. The exact item fields depend on the normalized video representation; use Swagger's live schema/response for the deployed build.

### `GET /public/trending`

Stable persisted-data endpoint intended for external applications. Supports platform/category filters, freshness windows, and per-platform limits. Use `/trending/archive` for date-based historical analysis.

| Query parameter | Type | Default | Constraints / meaning |
|---|---|---:|---|
| `limit` | integer | `60` | 1–500 overall response cap |
| `platform` | string | none | e.g. `youtube`, `instagram`, `facebook` |
| `category` | string | none | e.g. `gaming`, `music` |
| `min_per_platform` | integer | `5` | 0–100; minimum target, not a guarantee if data is unavailable |
| `max_per_platform` | integer | `10` | 1–100 per-platform cap |
| `freshness_days` | integer | `7` | 1–365; filters by the record's `updated_at` |
| `platform_limits` | JSON string | none | Optional per-platform `{ "min": n, "max": n }` rules |

**Examples**

```bash
# General external feed
curl "http://localhost:8000/api/v1/public/trending?limit=60"

# YouTube only, last 7 days
curl "http://localhost:8000/api/v1/public/trending?limit=60&platform=youtube&freshness_days=7"

# Up to 10 per platform, target at least 5, over a 30-day freshness window
curl "http://localhost:8000/api/v1/public/trending?limit=100&freshness_days=30&min_per_platform=5&max_per_platform=10"

# Different limits for selected platforms
curl --get "http://localhost:8000/api/v1/public/trending" \
  --data-urlencode 'platform_limits={"youtube":{"min":5,"max":10},"instagram":{"min":5,"max":10},"facebook":{"min":5,"max":10}}'
```

**Example response**

```json
{
  "items": [
    {
      "id": 505,
      "title": "SCRIMS WITH TEAM | BGMI LIVE",
      "platform_name": "youtube",
      "thumbnail_url": "https://i.ytimg.com/vi/OY3ls1YpYYc/maxresdefault.jpg",
      "original_url": "https://www.youtube.com/watch?v=OY3ls1YpYYc",
      "views": 1026758,
      "comments_number": 18,
      "published_at": "2026-12-14T21:26:00",
      "category": "gaming",
      "tags": ["BGMI", "gaming"],
      "updated_at": "2026-12-17T02:30:00"
    }
  ],
  "count": 1,
  "filters": {
    "platform": null,
    "category": null,
    "freshness_days": 7
  },
  "platforms": {
    "youtube": {
      "available": 24,
      "returned": 10,
      "minimum_target": 5,
      "maximum": 10,
      "minimum_met": true
    }
  },
  "generated_at": "2026-12-17T08:30:00Z"
}
```

The minimum is a target, not a promise: the API cannot return five records if fewer than five eligible records exist. The overall `limit` can also reduce the final count after per-platform selection.

## 3. Historical trending archive

### `GET /trending/archive`

Returns unique videos that appeared in saved `TrendingRanking` snapshots, including their ranking history within the selected date range. This endpoint is intended for trend analysis and historical reporting.

Date boundaries are inclusive and interpreted in IST. Supported periods are `7d`, `14d`, `30d`, `365d`, and `custom`.

| Query parameter | Type | Default | Constraints / meaning |
|---|---|---|---|
| `period` | string | `7d` | `7d`, `14d`, `30d`, `365d`, or `custom` |
| `start_date` | date | none | `YYYY-MM-DD`; required for `custom` |
| `end_date` | date | none | `YYYY-MM-DD`; required for `custom` |
| `platform` | string | none | Optional platform filter |
| `category` | string | none | Optional category filter |
| `limit` | integer | `200` | 1–500 unique videos |

**Examples**

```bash
# Last 7 days
curl "http://localhost:8000/api/v1/trending/archive?period=7d"

# Last 14 days, YouTube only
curl "http://localhost:8000/api/v1/trending/archive?period=14d&platform=youtube"

# Last 30 days, gaming category
curl "http://localhost:8000/api/v1/trending/archive?period=30d&category=gaming"

# Last 365 days
curl "http://localhost:8000/api/v1/trending/archive?period=365d&limit=500"

# Custom inclusive date range
curl "http://localhost:8000/api/v1/trending/archive?period=custom&start_date=2026-01-01&end_date=2026-01-31"

# Custom range with filters
curl "http://localhost:8000/api/v1/trending/archive?period=custom&start_date=2026-01-01&end_date=2026-01-31&platform=youtube&category=gaming"
```

**Example response**

```json
{
  "items": [
    {
      "id": 505,
      "title": "SCRIMS WITH TEAM | BGMI LIVE",
      "description": "Competitive BGMI gameplay and team scrims.",
      "original_url": "https://www.youtube.com/watch?v=OY3ls1YpYYc",
      "thumbnail_url": "https://i.ytimg.com/vi/OY3ls1YpYYc/maxresdefault.jpg",
      "creator_name": "LoLzZ Gaming",
      "source_platform": "youtube",
      "category": "gaming",
      "tags": ["BGMI", "gaming"],
      "published_at": "2026-12-14T21:26:00",
      "created_at": "2026-12-15T02:30:00",
      "updated_at": "2026-12-17T02:30:00",
      "verified_view_count": 1026758,
      "verified_like_count": 27945,
      "verified_comment_count": 18,
      "source_metadata": {
        "statistics": {
          "viewCount": "1026758",
          "likeCount": "27945",
          "commentCount": "18"
        }
      },
      "viral_score": 87.4,
      "ranking_position": 3,
      "trending_rank": 3,
      "verification_confidence": 0.96,
      "status": "active",
      "first_trending_at": "2026-12-15T02:30:00",
      "last_trending_at": "2026-12-17T02:30:00",
      "appearances": 3,
      "best_rank": 1,
      "latest_rank": 3,
      "trend_history": [
        {
          "date": "2026-12-15T02:30:00",
          "rank": 1,
          "score": 91.2,
          "reason": "High engagement and velocity"
        },
        {
          "date": "2026-12-16T02:30:00",
          "rank": 2,
          "score": 89.1,
          "reason": "Sustained engagement"
        },
        {
          "date": "2026-12-17T02:30:00",
          "rank": 3,
          "score": 87.4,
          "reason": "Relative ranking movement"
        }
      ]
    }
  ],
  "count": 1,
  "filters": {
    "period": "7d",
    "start_date": "2026-12-11",
    "end_date": "2026-12-17",
    "platform": null,
    "category": null,
    "limit": 200
  },
  "generated_at": "2026-12-17T08:30:00Z"
}
```

**Important:** Historical results represent videos that appeared in saved daily ranking snapshots. They do not reconstruct rankings from before snapshot collection began. The archive's configured retention is 365 days. A video that was discovered but never included in a saved ranking snapshot will not appear in this ranking archive.

## 4. Video details and metrics

### `GET /videos/{video_id}`

Returns a single video record.

```bash
curl http://localhost:8000/api/v1/videos/505
```

**Example response**

```json
{
  "id": 505,
  "title": "SCRIMS WITH TEAM | BGMI LIVE",
  "description": "Competitive BGMI gameplay and team scrims.",
  "original_url": "https://www.youtube.com/watch?v=OY3ls1YpYYc",
  "thumbnail_url": "https://i.ytimg.com/vi/OY3ls1YpYYc/maxresdefault.jpg",
  "creator_name": "LoLzZ Gaming",
  "source_platform": "youtube",
  "category": "gaming",
  "tags": ["BGMI", "gaming"],
  "summary": null,
  "published_at": "2026-12-14T21:26:00",
  "status": "active",
  "verification_confidence": 0.96,
  "verified_view_count": 1026758,
  "verified_like_count": 27945,
  "verified_comment_count": 18
}
```

Returns `404` when the video ID does not exist.

### `GET /videos/{video_id}/metrics`

Returns stored engagement metric captures for the video, ordered newest first.

```bash
curl http://localhost:8000/api/v1/videos/505/metrics
```

**Illustrative response shape**

```json
[
  {
    "video_id": 505,
    "captured_at": "2026-12-17T08:00:00",
    "view_count": 1026758,
    "like_count": 27945,
    "comment_count": 18
  }
]
```

The response contains serialized `VideoMetrics` database records. Field availability depends on the model and captured data in the deployed database.

### `GET /videos/{video_id}/verification`

Returns the most recent verification record.

```bash
curl http://localhost:8000/api/v1/videos/505/verification
```

**Example response**

```json
{
  "id": 81,
  "video_id": 505,
  "status": "verified",
  "confidence": 0.96,
  "verified_at": "2026-12-17T08:05:00",
  "url_resolves": true,
  "has_video_content": true,
  "thumbnail_valid": true,
  "metadata_consistent": true,
  "issues": []
}
```

Returns `404` when no verification record exists for the video.

## 5. Discovery and search

### `GET /discover`

Runs discovery through registered providers. Optional parameters let callers supply a keyword/category, choose providers, set a result limit, and request a refresh.

| Query parameter | Type | Default | Meaning |
|---|---|---|---|
| `q` | string | none | Discovery keyword |
| `category` | string | none | Category used when `q` is absent |
| `providers` | comma-separated string | all eligible | Provider IDs, e.g. `youtube,socialcrawl` |
| `limit` | integer | `60` | 1–100 |
| `refresh` | boolean | `false` | Force a fresh provider fetch |

```bash
# General discovery
curl "http://localhost:8000/api/v1/discover?limit=60"

# Search for gaming content using selected providers
curl "http://localhost:8000/api/v1/discover?q=BGMI&providers=youtube,socialcrawl&limit=30&refresh=true"

# Discover a category
curl "http://localhost:8000/api/v1/discover?category=technology&limit=40"
```

The endpoint returns the discovery service result. Results depend on provider configuration, quotas, indexing coverage, and upstream availability; empty results are possible.

### `GET /search`

Searches using a required keyword of at least two characters.

| Query parameter | Type | Required | Meaning |
|---|---|---|---|
| `q` | string | yes | Search term, minimum 2 characters |
| `limit` | integer | no | 1–100; default `60` |
| `providers` | comma-separated string | no | Optional provider IDs |

```bash
curl "http://localhost:8000/api/v1/search?q=BGMI&limit=25"
curl "http://localhost:8000/api/v1/search?q=AI%20tools&providers=youtube,vimeo&limit=30"
```

## 6. Provider and source status

### `GET /providers/status`

Returns provider-by-provider configuration and connection information, including missing credential names and discovery scope where available.

```bash
curl http://localhost:8000/api/v1/providers/status
```

**Illustrative response shape**

```json
{
  "youtube": {
    "configured": true,
    "connection_state": "configured",
    "required_configuration": null
  },
  "socialcrawl": {
    "configured": false,
    "connection_state": "credentials_missing",
    "required_configuration": "SOCIALCRAWL_API_KEY",
    "source_type": "third_party_public_social_api",
    "discovery_scope": "Public Instagram Reels/search and Facebook video search"
  }
}
```

The actual response includes the provider information returned by each registered provider; the example is abbreviated.

### `GET /sources`

Returns registered provider status information.

```bash
curl http://localhost:8000/api/v1/sources
```

This is the registry's provider status response. Use `/providers/status` when you need the additional configuration classification implemented by the API endpoint.

## 7. Categories and insights

### `GET /categories`

Returns the available category names.

```bash
curl http://localhost:8000/api/v1/categories
```

**Example response**

```json
["gaming", "music", "technology", "entertainment", "education"]
```

The values shown are examples; the endpoint returns categories present in the database.

### `GET /insights`

Returns up to five most recently created AI insight records.

```bash
curl http://localhost:8000/api/v1/insights
```

**Illustrative response shape**

```json
[
  {
    "id": 12,
    "insight_type": "workflow_rule_based",
    "title": "Video discovery insight",
    "content": "Gaming videos show increased engagement in the selected sample.",
    "confidence": 0.82,
    "created_at": "2026-12-17T08:15:00"
  }
]
```

The endpoint serializes stored `AIInsight` records; exact fields follow the database model.

## 8. Workflow

### `POST /workflow/run`

Executes the LangGraph video discovery workflow, persists returned videos, and stores generated insights.

**Request body**

| Field | Type | Default | Constraints |
|---|---|---:|---|
| `keywords` | array of strings or null | `null` | Optional discovery keywords |
| `discovery_limit` | integer | `30` | 1–100 |

**Example request**

```bash
curl -X POST "http://localhost:8000/api/v1/workflow/run" \
  -H "Content-Type: application/json" \
  -d '{
    "keywords": ["BGMI", "AI tools", "technology trends"],
    "discovery_limit": 30
  }'
```

**Example JSON body**

```json
{
  "keywords": ["BGMI", "AI tools", "technology trends"],
  "discovery_limit": 30
}
```

The response is the workflow result returned by the LangGraph orchestration layer. If LangGraph is unavailable, the endpoint returns `503`. Workflow execution failures return `500`.

## 9. Thumbnail proxy

### `GET /media/thumbnail`

Fetches and returns image bytes from supported public social CDN hosts. This endpoint is intended to handle social thumbnail URLs that browsers may not load directly.

| Query parameter | Type | Required | Constraints |
|---|---|---|---|
| `url` | string | yes | 12–4096 characters; must be HTTPS and from an allowed social CDN host |

Allowed host suffixes in the current implementation:

- `cdninstagram.com`
- `fbcdn.net`
- `fbsbx.com`

**Example**

```bash
curl -L --get "http://localhost:8000/api/v1/media/thumbnail" \
  --data-urlencode "url=https://scontent.cdninstagram.com/example-image.jpg" \
  --output thumbnail.jpg
```

The URL above is a placeholder; use a real public CDN image URL. The endpoint validates the initial URL and redirect hosts. It enforces an 8 MB maximum image size and returns image content rather than JSON.

Possible errors include `400` for unsupported hosts, `413` for oversized images, `415` for non-image content, and `502` for upstream/redirect failures.

## Errors, limits, and integration guidance

### Common HTTP statuses

| Status | Meaning |
|---:|---|
| `200` | Request succeeded |
| `400` | Invalid or unsupported request, such as an unsupported thumbnail host |
| `404` | Requested video or verification record not found |
| `413` | Thumbnail exceeds the allowed size |
| `415` | Upstream response is not an image |
| `422` | Query/body validation failed, including invalid archive period or date range |
| `500` | Unexpected server/workflow error |
| `502` | Upstream thumbnail retrieval failed |
| `503` | Workflow dependency (LangGraph) unavailable |

FastAPI validation errors generally use a JSON `detail` array describing the invalid field.

### Historical archive versus public current feed

Use the endpoints for different jobs:

- **External application showing current videos:** `GET /public/trending`.
- **Dashboard date filters and historical analysis:** `GET /trending/archive`.
- **Current internal feed with optional provider refresh:** `GET /trending`.
- **Engagement time series for one video:** `GET /videos/{video_id}/metrics`.

`freshness_days` on `/public/trending` filters the current feed by the video's `updated_at`; it is not a historical ranking query. `/trending/archive` reads ranking snapshots and returns rank appearances and rank history.

### One-year retention and snapshot coverage

The project is configured for a 365-day historical retention window. Historical analysis is only as complete as the snapshots collected during that period. Previously unrecorded rankings cannot be recreated retroactively from the current video row alone.

### Suggested external integration sequence

1. Call `GET /health` to check service availability.
2. Call `GET /public/trending` for the latest persisted feed.
3. Use `GET /trending/archive` when the user selects a historical date range.
4. Call `GET /videos/{video_id}` for a selected video's details.
5. Call `GET /videos/{video_id}/metrics` for captured metric history.
6. Optionally call `GET /providers/status` for provider diagnostics.

### Interactive schema

For the exact live OpenAPI schema, examples generated from FastAPI, and the **Try it out** interface, use `/docs` on the running backend. This Markdown reference documents the endpoint implementation included in this project archive.
