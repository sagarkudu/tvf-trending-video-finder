# ViralScope — Live Viral Video Discovery

ViralScope is a multi-source video discovery application. The dashboard reads from FastAPI endpoints backed by registered discovery providers. **The frontend has no mock-data fallback and the sample seed-data script has been removed.** Empty results mean that providers returned no records, are not configured, or could not be reached; the UI does not substitute demo videos.

## Current implementation

- FastAPI backend with live discovery, search, provider status, categories, video persistence and health endpoints.
- Discovery providers for YouTube Data API v3, SocialCrawl public Facebook/Instagram discovery, optional authorized Instagram Graph API hashtag discovery and Facebook Page feed video posts, Reddit, RSS, media/news and Playwright-based web indexing.
- PostgreSQL persistence with provider provenance (`video_sources`) and historical metric snapshots.
- Eight-agent workflow orchestrated with LangGraph: discovery, metadata, verification, content analysis, trend detection, ranking, quality assurance and intelligence/insights.
- Optional OpenAI-backed insight generation. Without `OPENAI_API_KEY`, the insights agent uses deterministic, evidence-grounded rules.
- Celery worker and Beat schedule for discovery, verification, metric refresh, scoring and daily insights.
- Next.js dashboard pages use the live API client: Home, Trending, Search, Categories, Insights and Sources.

## Balanced platform quota policy

Trending defaults to a 60-item selection budget and targets 5–10 Reels/Shorts plus 5–10 standard videos for each of YouTube, Facebook and Instagram. The response `feed_balance` reports `*_available`, `*_selected`, `*_target_met`, and `*_supply_sufficient` for all three platforms, including zero-result platforms. The policy is a strict selection cap, not a promise that a provider can return five valid public videos for every bucket. A shortage is exposed instead of filling the gap with another platform or non-video content.

### Recommended social discovery provider

SocialCrawl is the native public-data provider for Facebook and Instagram. Instagram uses its documented Reels Trending, Search Reels, and Search Popular endpoints. Facebook uses documented Search Videos with cursor paging; SocialCrawl does not document a global Facebook trending feed, so Facebook results are topic/search-ranked public videos rather than an official global trend chart. No search-engine-index fallback is used for Facebook or Instagram. YouTube remains on the official YouTube Data API. Add `SOCIALCRAWL_API_KEY` to `.env`; Docker Compose passes it to backend, worker and scheduler. Facebook cursor paging is configurable with `SOCIALCRAWL_MAX_PAGES`. The integration is enabled when `SOCIALCRAWL_API_KEY` is configured; it replaces the former indexed-search fallback for these two platforms.

## Important platform limitations

The official APIs do **not** provide unrestricted access to every public video on each platform.

| Platform | Implemented access | What it does not provide |
|---|---|---|
| YouTube | Data API v3 popular videos and keyword search | Unlimited search; quota applies |
| Instagram | Graph API hashtag recent-media search for public video/reel media, using an eligible professional account and token | Unrestricted global Reels search or arbitrary personal-account content |
| Facebook | Authorized Page feed video attachments | Global keyword search across Facebook; unrestricted public videos; Page Reels reading through `/{page-id}/video_reels` |
| RSS / media / web search | Public RSS feeds and best-effort source discovery | Guaranteed coverage, freshness or uptime; source terms and robots rules still apply |

Facebook Page feed video access is permission-gated. The Page Feed API requires Page access and permissions such as `pages_read_engagement` and `pages_read_user_content`; reading video posts also requires the requester to be an admin of the Page. Meta documents that Page feed does not return Reels and that the Page Video Reels edge is not readable. See [Page Feed](https://developers.facebook.com/docs/graph-api/reference/page/feed/), [Page Post](https://developers.facebook.com/docs/graph-api/reference/pagepost) and [Page Video Reels](https://developers.facebook.com/docs/graph-api/reference/page/video_reels).

Instagram hashtag search is permission- and rate-limit-controlled. Instagram media fields and metrics differ by API login type and ownership. See [Instagram Media API reference](https://developers.facebook.com/docs/instagram-platform/reference/instagram-media/).

YouTube `search.list` has a separate default quota bucket of 100 calls/day; other API methods also consume quota. See [YouTube Data API quota costs](https://developers.google.com/youtube/data/determine_quota_cost).

## Quick start with Docker Compose

1. Install Docker Engine and Docker Compose.
2. Copy the environment template:

   ```bash
   cp .env.example .env
   ```

3. Edit `.env`. Add platform credentials and replace the database password and secret placeholders. Do not commit `.env`.
4. Set `NEXT_PUBLIC_API_URL` to an API URL reachable by the user's browser. It is embedded into the frontend at build time. For a local deployment use `http://localhost:8000`; for a public deployment use your HTTPS API domain.
5. Build and start:

   ```bash
   docker compose up --build -d
   ```

6. Check service health and logs:

   ```bash
   docker compose ps
   docker compose logs -f backend worker scheduler frontend
   curl http://localhost:8000/api/v1/health
   ```

7. Open `http://localhost:3000`. Provider status is available at `/sources`.

Redis Commander is disabled by default. Start it only for development/debugging:

```bash
docker compose --profile debug up -d redis-commander
```

The API docs are disabled when `DEBUG=false`. Set `DEBUG=true` only in a protected development environment to enable `/docs`.

## Platform credential setup

### YouTube

1. Create a project in Google Cloud Console.
2. Enable YouTube Data API v3.
3. Create an API key and restrict it to the YouTube Data API.
4. Set `YOUTUBE_API_KEY` and optionally `YOUTUBE_REGION_CODE=IN`.

The provider uses `videos.list(chart=mostPopular)` for the regional popular-video chart and one `search.list` request for keyword searches. Important: since July 21, 2025, the `mostPopular` chart no longer represents YouTube's former Trending Now list; treat it as a popular-content source, not a replica of YouTube Trending. The default `search.list` quota bucket is 100 calls/day (1 quota unit per call under the current quota calculator). Avoid repeated search requests. See [YouTube API revision history](https://developers.google.com/youtube/data/revision_history) and [quota costs](https://developers.google.com/youtube/data/determine_quota_cost).

### Instagram

1. Create a Meta developer app and add the Instagram Graph API product.
2. Use an eligible Instagram professional account (Business or Creator).
3. Configure the Facebook Login for Business / Instagram Graph API flow and obtain a Facebook User access token. This implementation calls `graph.facebook.com`; the Instagram Login product (`graph.instagram.com`) is not the flow used here.
4. Request the required approved permissions for this flow, including `instagram_basic` and `pages_read_engagement`; ensure the app user has the required Page relationship and any additional access Meta requires for hashtag search.
5. Set `INSTAGRAM_ACCESS_TOKEN` and the connected professional account's `INSTAGRAM_USER_ID`.
5. Set `INSTAGRAM_HASHTAGS` to a comma-separated list, e.g. `viral,trending,reels`.
6. Complete App Review/Advanced Access where Meta requires it.

The provider searches recent media for configured hashtags. It does not scrape Instagram pages and does not use the retired Basic Display API. The code expects a token and account ID to be provisioned by the operator; an OAuth consent/token-refresh UI is not included in this build. Rotate/refresh tokens according to Meta's current token rules.

### Facebook

1. Create a Meta developer app.
2. Add the relevant Facebook Login / Graph API product and configure Page access.
3. Obtain a Page access token for each Page the app is allowed to read.
4. Grant and obtain the required permissions (`pages_read_engagement`, `pages_read_user_content`, and any additional access required by your app mode and Page role).
5. Set `FACEBOOK_ACCESS_TOKEN` and `FACEBOOK_PUBLIC_PAGE_IDS` (comma-separated approved third-party Page IDs). Keep owned Pages in `FACEBOOK_PAGE_ID` or `FACEBOOK_OWN_PAGE_IDS`; they are excluded from public discovery.
6. If reading Pages you do not own/manage, obtain Page Public Content Access where eligible.

The provider reads video attachments from configured Page feeds. The person requesting the token must have an eligible Page task and the `pages_read_engagement` and `pages_read_user_content` permissions; reading Page video posts requires Page admin access. If you do not manage a Page, Page Public Content Access is required where approved. Meta also documents a maximum of 100 feed posts per request and approximately 600 ranked published posts per year. It is not a global Facebook video search provider. The current Graph API explicitly says the Page Video Reels edge cannot be read, so Facebook Reels are not supported by this integration. See [Page Feed requirements and limitations](https://developers.facebook.com/docs/graph-api/reference/page/feed/) and [Page Video Reels](https://developers.facebook.com/docs/graph-api/reference/page/video_reels/).

## API endpoints

| Endpoint | Method | Purpose |
|---|---|---|
| `/api/v1/health` | GET | Database, cache and provider health |
| `/api/v1/trending` | GET | Live provider discovery for current popular content |
| `/api/v1/discover` | GET | Live discovery, optional query/category/provider filter |
| `/api/v1/search?q=...` | GET | Search live providers |
| `/api/v1/providers/status` | GET | Provider credential/configuration status |
| `/api/v1/sources` | GET | Provider registry health |
| `/api/v1/categories` | GET | Categories from persisted real results |
| `/api/v1/videos/{id}` | GET | Persisted video details |
| `/api/v1/videos/{id}/metrics` | GET | Historical metrics |
| `/api/v1/videos/{id}/verification` | GET | Verification record |
| `/api/v1/insights` | GET | Persisted insights |
| `/api/v1/workflow/run` | POST | Execute the eight-agent LangGraph pipeline and persist results |

Example full-agent workflow request:

```bash
curl -X POST http://localhost:8000/api/v1/workflow/run \
  -H 'Content-Type: application/json' \
  -d '{"keywords":["AI","technology","gaming"],"discovery_limit":30}'
```

## Local development

Backend:

```bash
cd backend
python -m venv .venv
# Windows: .venv\\Scripts\\activate
source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium
uvicorn app.main:app --reload
```

For local SQLite development, set `DATABASE_URL=sqlite:///./viral.db` and `REDIS_URL=redis://localhost:6379/0` in your environment. The full Celery schedule requires Redis.

Frontend (in another terminal):

```bash
cd frontend
npm ci
npm run dev
```

Set `NEXT_PUBLIC_API_URL=http://localhost:8000` before the Next.js build/dev process.

## Tests

Backend unit tests:

```bash
cd backend
pytest -q
python -m compileall -q app tests
```

Frontend:

```bash
cd frontend
npm ci
npm run build
npm run lint
```

## Production deployment checklist

Before exposing this service publicly:

- Use HTTPS and a reverse proxy/WAF; restrict CORS to the real frontend origin.
- Add authentication/authorization and rate limits to discovery/workflow endpoints. The current dashboard/API does not implement user login or role-based access control.
- Use managed PostgreSQL and Redis, backups, monitoring and alerting.
- Store tokens in a secrets manager; never put platform tokens in the browser or source control.
- Implement token rotation/refresh and monitor provider quota/permission errors.
- Review source-site terms, robots directives, copyright/privacy requirements and Meta/Google platform policies before enabling HTML/browser discovery.
- Validate all provider permissions using your actual developer accounts.
- Run the frontend production build and Docker image build in an environment with package-registry access.
- Run the LangGraph workflow with actual provider credentials and verify its output, runtime and cost before scheduling it at scale.

The repository contains the implementation and backend test suite, but external account approval, production secrets, live platform acceptance tests, frontend dependency installation/build and Docker image build must be completed in the target deployment environment before calling the deployment production-ready.


## Configure live platform credentials

See [PLATFORM_SETUP.md](PLATFORM_SETUP.md) for the official Google/Meta setup steps, exact token types, required permissions, environment variables, and live connection tests. Keep `.env` local; it is intentionally excluded from distributable ZIP files.

### Facebook third-party Page configuration

This project runs Facebook in **third-party Page discovery mode**. Set `FACEBOOK_ACCESS_TOKEN` and `FACEBOOK_PUBLIC_PAGE_IDS` to comma-separated third-party Page IDs that the Meta app is approved and authorized to read. Keep owned Page IDs in `FACEBOOK_PAGE_ID` or `FACEBOOK_OWN_PAGE_IDS`; the provider always removes those IDs from the public target list. `FACEBOOK_PAGE_IDS` remains supported as a legacy target variable, with the same owned-Page exclusion.

The Sources page distinguishes `credentials_missing`, `no_public_targets`, `configured`, `permission_error`, `auth_error`, `target_error`, `connection_error`, and `no_results`. A configured token without any eligible third-party Page IDs is reported as `no_public_targets`, not as missing credentials. After a live discovery attempt, Meta Graph API error codes and a token-safe diagnostic message are exposed in provider status. Third-party Page content requires Meta Page Public Content Access approval where applicable. The Graph API does not provide a global Facebook trending feed, and this integration cannot bypass Meta app review or permissions.

## Public Facebook and Instagram discovery (SocialCrawl)

The `socialcrawl` provider is the only public discovery source for Facebook and Instagram. Instagram uses `/v1/instagram/reels/trending`, `/v1/instagram/search/reels`, and `/v1/instagram/search/popular`. Facebook uses `/v1/facebook/search/videos` with cursor pagination and no per-video `include=details` enrichment by default, avoiding unnecessary credit spend. Instagram exposes a native trending-Reels surface; Facebook's documented search endpoint returns keyword-ranked public videos and does not claim a global trending feed. Facebook search results can include both Reels and standard videos; the adapter classifies them from their permalink and media metadata.

Set `SOCIALCRAWL_API_KEY` in `.env`. Docker Compose passes it to backend, worker and scheduler. `SOCIALCRAWL_TIMEOUT`, `SOCIALCRAWL_MAX_RESULTS`, and `SOCIALCRAWL_MAX_PAGES` control request timeouts and paging. YouTube remains on the official YouTube Data API. The optional Meta Graph API integrations remain available only for explicitly authorized accounts/pages.

## Platform integrations

See [PLATFORM_INTEGRATION_GUIDE.md](PLATFORM_INTEGRATION_GUIDE.md) for the nine-platform discovery matrix, credential setup, API limitations, and validation endpoints.
### Latest social video quality controls

Facebook and Instagram indexed results are included in the Trending feed only when the public result provides a direct Reel/video permalink, a thumbnail URL, a verifiable upload date within the latest window, and at least one source-reported engagement counter. Search-index crawl age alone is not treated as an upload date. Configure the defaults with:

```env
VIRAL_VIDEO_MAX_AGE_DAYS=30
VIRAL_MIN_VIEW_COUNT=100000
VIRAL_MIN_LIKE_COUNT=10000
VIRAL_MIN_COMMENT_COUNT=1000
```

The Virality badge is evidence-based: the `Viral candidate` label requires the configured view threshold; `High engagement` uses the likes/comments thresholds. The numeric Trend signal is a heuristic ranking signal, not proof that a video is viral. Public Facebook/Instagram results may be omitted when those platforms do not expose upload dates, thumbnails, or engagement metrics.
