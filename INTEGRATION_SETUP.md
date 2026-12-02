# Platform Integration Setup

## Environment variables

| Variable | Platform | Required |
|---|---|---|
| `YOUTUBE_API_KEY` | YouTube | Yes |
| `YOUTUBE_REGION_CODE` | YouTube | No; defaults to `IN` |
| `INSTAGRAM_ACCESS_TOKEN` | Instagram | Yes |
| `INSTAGRAM_USER_ID` | Instagram | Yes |
| `INSTAGRAM_HASHTAGS` | Instagram | No; defaults to `viral,trending,reels` |
| `FACEBOOK_ACCESS_TOKEN` | Facebook | Yes |
| `FACEBOOK_PUBLIC_PAGE_IDS` | Facebook | Yes for third-party public Page discovery |
| `FACEBOOK_OWN_PAGE_IDS` | Facebook | No; owned Pages to exclude |
| `FACEBOOK_PAGE_ID` | Facebook | No; legacy own Page ID, excluded from public discovery |
| `FACEBOOK_PAGE_IDS` | Facebook | Legacy third-party target list; owned Page IDs are filtered out |
| `META_GRAPH_API_VERSION` | Instagram/Facebook | No; defaults to `v27.0` |
| `OPENAI_API_KEY` | AI insights | No |
| `OPENAI_INSIGHTS_MODEL` | AI insights | No; defaults to `gpt-4o-mini` |

Credentials are read only by the backend. They must not be placed in `NEXT_PUBLIC_*` variables.

## Provider connection status

Use:

```bash
curl http://localhost:8000/api/v1/providers/status
```

A provider state of `configured` means the required environment variables are present. It does **not** prove that the token is valid, the app is approved, or the Page/account grants the required permissions. The first real discovery call is the live acceptance test.

## Test one platform at a time

```bash
curl 'http://localhost:8000/api/v1/discover?providers=youtube&limit=10'
curl 'http://localhost:8000/api/v1/discover?providers=instagram&limit=10'
curl 'http://localhost:8000/api/v1/discover?providers=facebook&limit=10'
```

Each response includes `source_results` with success, result count and provider error. Do not mark a platform connected based on environment variables alone.

## Platform-specific acceptance criteria

### YouTube

- API key is valid and restricted to YouTube Data API v3.
- Trending request returns real video IDs, titles, thumbnails and source-reported statistics.
- Search request returns results for a keyword.
- Quota and HTTP 403/quotaExceeded responses are logged and visible in `source_results`.

### Instagram

- Token is current and belongs to the eligible professional account.
- Account ID is correct.
- App permissions and review level support hashtag search and media reading.
- A configured hashtag returns actual `VIDEO`/`REELS` media; image-only records are filtered out.
- Missing/hidden metrics remain null; no metrics are inferred.

### Facebook

- Token can read the configured Page feed.
- The token holder has a qualifying Page role for video-post reads, or the app has the applicable Page Public Content Access feature.
- Feed response includes video attachments and metadata.
- Page Reels are not treated as available because Meta's current Page Video Reels edge is not readable.

## Data quality rules

- Missing view/like/comment counts remain null.
- Reddit post score is stored as source metadata, not mislabeled as video views.
- Each persisted video retains one or more provider provenance rows in `video_sources`.
- A provider result is not considered fully verified just because its page returned HTTP 200.
- Search/RSS/HTML providers are best-effort; official APIs are preferred for stable metadata and metrics.
