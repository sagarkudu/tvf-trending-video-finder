# ViralScope Architecture

This document reflects the current source tree. For deployment and API configuration, see [README.md](README.md), [INTEGRATION_SETUP.md](INTEGRATION_SETUP.md) and [PRODUCTION_READINESS.md](PRODUCTION_READINESS.md).

## Runtime topology

```mermaid
flowchart LR
  UI[Next.js live dashboard] --> API[FastAPI REST API]
  API --> REG[Provider registry]
  REG --> YT[YouTube Data API]
  REG --> IG[Instagram Graph API]
  REG --> FB[Facebook Page Feed API]
  REG --> RSS[RSS feeds]
  REG --> SEARCH[Search / Media / Web Indexer]
  REG --> REDDIT[Reddit API]
  API --> DB[(PostgreSQL)]
  API --> REDIS[(Redis cache)]
  BEAT[Celery Beat] --> WORKER[Celery worker]
  WORKER --> REG
  WORKER --> DB
  API --> GRAPH[LangGraph workflow]
  GRAPH --> AGENTS[Eight specialized agents]
  AGENTS --> DB
```

## Provider contract

Every provider implements `VideoProvider` and returns a `ProviderResult` containing normalized `VideoInfo` records. Provider metadata is retained in `source_metadata`; missing source metrics remain `None`. A video can have multiple `VideoSource` rows so cross-source sightings are preserved without duplicating the video record.

### Providers

| Provider | Discovery method | Access model |
|---|---|---|
| YouTube | `videos.list(chart=mostPopular)` and `search.list` + `videos.list` | API key and quota |
| Instagram | `ig_hashtag_search` + `recent_media` | Eligible professional account, token, permissions and app access |
| Facebook | `/{page-id}/feed` video attachments | Authorized Page token/role or applicable public-content access |
| Reddit | Reddit public/OAuth endpoints | Rate limits and Reddit policies |
| RSS | RSS/Atom feeds | Public feeds and source terms |
| Search | DuckDuckGo HTML results | Best-effort HTML parsing |
| Media/News | Configured publisher pages | Best-effort HTML parsing |
| Web Indexer | Playwright against configured sources | Site terms, robots rules and rate limits must be respected |

The platform APIs are permission constrained. Facebook Page Feed does not provide a global video search and does not return Page Reels; Meta documents the Page Video Reels edge as not readable. Instagram API does not provide unrestricted public Reels search. See official links in [README.md](README.md).

## Eight-agent LangGraph pipeline

The `VideoDiscoveryWorkflow` builds a LangGraph `StateGraph` with sequential nodes:

1. Multi-Source Discovery
2. Metadata Extraction
3. Video Verification
4. Content Analysis
5. Viral Trend Detection
6. Viral Ranking
7. Quality Assurance
8. AI Intelligence / Insights

The workflow endpoint is `POST /api/v1/workflow/run`. It returns provider results, ranked/validated video records, insights and execution diagnostics. It persists source-backed records and generated insights.

The intelligence agent uses OpenAI Chat Completions when `OPENAI_API_KEY` is configured. It sends only supplied video metadata and instructs the model not to infer unsupported growth, reach or statistics. Without an API key, it uses deterministic evidence-grounded rules.

## Persistence

- `videos`: one normalized video row per canonical source URL.
- `video_sources`: provider provenance, source metadata and primary-source marker.
- `video_metrics`: timestamped source-reported metric snapshots.
- `viral_scores` and `trending_rankings`: calculated scores and rankings.
- `video_verifications`: verification checks and outcomes.
- `discovery_jobs`: background discovery execution history.
- `ai_insights`: generated insight records.

The Celery worker registers its own providers because it runs in a separate process. The scheduled metric refresh fetches fresh metrics only from providers that implement an official metric method; it does not manufacture historical values from stale records.

## Frontend data flow

The Next.js pages call `frontend/lib/api.ts`. There is no mock-data fallback. If a provider is not configured or returns no results, the page shows an empty state or an error rather than fabricated videos. The browser API URL is configured through `NEXT_PUBLIC_API_URL` at build time and must be reachable from the browser.

## Operational boundaries

The repository includes a production-oriented Compose topology, but public production launch still requires authentication/authorization, rate limiting, secrets management, HTTPS, backups, monitoring, platform credential approvals and successful live build/acceptance tests. See [PRODUCTION_READINESS.md](PRODUCTION_READINESS.md).
