# Multi-Source AI-Powered Viral Video Discovery Platform

## Architecture Overview

This document describes the architecture of the **AI-Powered Multi-Source Viral Video Discovery Platform** - a production-ready system that automatically discovers, validates, analyzes, and ranks the top trending videos from multiple independent sources across the internet.

---

## System Goals

- **Platform Independent**: The system discovers videos from multiple sources, NOT dependent on any single platform
- **Authenticity Verified**: Never fabricate videos, thumbnails, statistics, or engagement metrics
- **AI-Powered**: Uses specialized AI agents for discovery, verification, and ranking
- **Real Results**: Only verified, accessible, and genuine videos appear in results

---

## Technology Stack

### Backend
- **Framework**: FastAPI (Python 3.12+)
- **Database**: PostgreSQL with SQLAlchemy ORM
- **Caching**: Redis
- **Background Tasks**: Celery with Redis broker
- **Authentication**: OpenAI API integration

### Frontend
- **Framework**: Next.js 14 (React 18, TypeScript)
- **Styling**: Tailwind CSS
- **Animations**: Framer Motion
- **Deployment**: Dockerized for production

### Orchestration
- **Agent Framework**: Custom multi-agent system with LangGraph-style patterns
- **8 Specialized Agents**: Each handles a specific stage of the pipeline

---

## Multi-Agent Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                    Workflow Orchestration                        │
│                                                                  │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐              │
│  │  Discovery  │──│ Metadata    │──│ Verification│              │
│  │     Agent   │  │  Agent      │  │    Agent    │              │
│  └─────────────┘  └─────────────┘  └─────────────┘              │
│         │               │                   │                   │
│         ▼               ▼                   ▼                   │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐              │
│  │ Content     │  │ Trend       │  │ Ranking     │              │
│  │ Analysis    │──│ Detection   │──│    Agent    │              │
│  │    Agent    │  │    Agent    │  │             │              │
│  └─────────────┘  └─────────────┘  └─────────────┘              │
│         │                                 │                      │
│         ▼                                 ▼                      │
│  ┌─────────────┐                  ┌─────────────┐              │
│  │ Quality     │                  │  Insights   │              │
│  │ Assurance   │                  │    Agent    │              │
│  │    Agent    │                  │             │              │
│  └─────────────┘                  └─────────────┘              │
│                                                                  │
│                         ↓                                      │
│              ┌──────────────────────┐                          │
│              │   Top 10 Verified    │                          │
│              │    Trending Videos     │                          │
│              └──────────────────────┘                          │
└─────────────────────────────────────────────────────────────────┘
```

### Agent Details

| Agent | Responsibilities | Key Outputs |
|-------|---------------|-------------|
| **Multi-Source Discovery Agent** | Discovers videos from multiple independent sources | List of VideoInfo objects with URLs and basic metadata |
| **Metadata Extraction Agent** | Extracts and normalizes video titles, descriptions, creators | Clean, consistent metadata structure |
| **Video Verification Agent** | Validates video URLs, checks accessibility, verifies authenticity | VERIFIED / PARTIALLY_VERIFIED / REJECTED status |
| **Content Analysis Agent** | Identifies topics, categories, extracts keywords | Category classification, tags, AI-generated summaries |
| **Viral Trend Detection Agent** | Detects rapid growth patterns, identifies viral signals | Trend velocity indicators, growth metrics |
| **Viral Ranking Agent** | Calculates viral scores, ranks videos for Top 10 | Final ranking positions, viral scores |
| **Quality Assurance Agent** | Final validation, ensures no fake/unverified content | Confirmed top 10 verified videos |
| **AI Intelligence Agent** | Generates insights about trends and patterns | Daily trend reports, category insights |

---

## Viral Scoring Algorithm

The scoring system calculates viral potential using these weighted factors:

| Factor | Weight | Description |
|--------|--------|-------------|
| View Growth Velocity | 30% | How quickly views are increasing |
| Engagement Rate | 20% | Likes, comments, shares relative to views |
| Engagement Growth | 15% | Historical engagement acceleration |
| Content Recency | 15% | How recent the video is |
| Cross-Source Signals | 10% | Popularity across multiple platforms |
| Topic Momentum | 10% | Emerging trends and categories |

**Formula:**
```
Viral Score = (0.30 × View Growth) 
            + (0.20 × Engagement Rate) 
            + (0.15 × Engagement Growth) 
            + (0.15 × Recency) 
            + (0.10 × Cross-Source Signals) 
            + (0.10 × Topic Momentum)
```

Each factor is normalized to a 0-100 scale for fair comparison.

---

## Data Flow Pipeline

```
Source Providers → Discovery → Verification → Content Analysis → Trend Detection → Scoring → Ranking → Quality Check → Insights → API Response
```

### Pipeline Steps:

1. **Discovery**: Run discovery from all active providers in parallel
2. **Normalization**: Convert diverse source formats to standard VideoInfo
3. **Deduplication**: Remove duplicate videos appearing across sources
4. **Verification**: Check each video URL resolves and contains real content
5. **Metadata Extraction**: Pull detailed information from verified URLs
6. **Content Analysis**: Categorize and tag videos using semantic analysis
7. **Trend Detection**: Calculate growth velocity and momentum
8. **Scoring**: Apply viral scoring algorithm
9. **Ranking**: Sort by score and select Top 10
10. **Quality Assurance**: Final validation before publishing
11. **Insights**: Generate AI insights about the trending results

---

## Database Schema

### Core Tables

```
videos
├── id (PK)
├── title, description, original_url
├── thumbnail_url, creator_name, source_platform
├── category, tags, summary
├── published_at, created_at, updated_at
├── status (VERIFIED/PARTIALLY_VERIFIED/REJECTED/PENDING)
├── verification_confidence
├── verified_view_count, like_count, comment_count
└── last_verified_at

trending_rankings
├── id, video_id (FK), position
├── rank_date, ranking_reason, score

viral_scores
├── id, video_id (FK), calculated_at
├── All factor scores (view_growth, engagement_rate, etc.)
├── total_score, confidence
└── score_breakdown

ai_insights
├── id, created_at, insight_type
├── title, content
├── confidence, related_videos
```

---

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/v1/health` | GET | Health check with database/cache status |
| `/api/v1/trending` | GET | Top 10 trending videos |
| `/api/v1/videos/{id}` | GET | Video details |
| `/api/v1/videos/{id}/metrics` | GET | Historical engagement metrics |
| `/api/v1/videos/{id}/verification` | GET | Verification status |
| `/api/v1/categories` | GET | Available video categories |
| `/api/v1/insights` | GET | AI-generated daily insights |
| `/api/v1/discover` | GET | Manual video discovery |
| `/api/v1/search?q=...` | GET | Search videos by query |
| `/api/v1/sources` | GET | Available discovery sources |

---

## Verification Requirements (Anti-Fabrication)

The system will **NEVER**:

- ✗ Fabricate video URLs
- ✗ Generate fake thumbnails
- ✗ Invent view counts or engagement metrics
- ✗ Label a video viral without supporting evidence
- ✗ Show a rejected or unavailable video
- ✗ Present estimated metrics as actual measurements

### Verification Process

1. URL must resolve with HTTP 200
2. Page must contain actual video content
3. Thumbnail must be valid and accessible
4. Metadata must match page content
5. Video must not be duplicate of another source
6. Engagement metrics must be from reliable sources
7. Video must pass content-quality checks

---

## Source Provider Framework

New discovery sources can be added without modifying core logic:

```python
class MyProvider(VideoProvider):
    @property
    def provider_name(self) -> str:
        return "my_video_source"
    
    @property
    def display_name(self) -> str:
        return "My Video Source"
    
    async def discover_videos(self, query: str = None, limit: int = 10):
        # Implement discovery logic
        return ProviderResult(
            success=True,
            videos=[VideoInfo(...), ...],
        )
```

---

## Frontend Features

### Homepage Layout

```
┌─────────────────────────────────────────────────────────────────┐
│  Header: Logo, Navigation, Search                             │
├─────────────────────────────────────────────────────────────────┤
│  Hero Section: "Discover What's Going Viral"                    │
│  Stats: Verified Videos, Exploding Content, Daily Insights      │
├─────────────────────────────────────────────────────────────────┤
│  Category Filter: Dropdown to filter by content type            │
├─────────────────────────────────────────────────────────────────┤
│  Video Gallery: Top 10 Trending Videos (Horizontal Auto-Scroll) │
│  - Shows 5 cards on desktop, 3 on tablet, 1-2 on mobile        │
│  - Auto-advance every 4 seconds                                 │
│  - Manual left/right navigation                                 │
│  - Pause on hover                                               │
│  - Position indicators                                          │
├─────────────────────────────────────────────────────────────────┤
│  AI Insights Section: Generated trend analysis                 │
└─────────────────────────────────────────────────────────────────┘
```

### Video Card Features

- Thumbnail image
- Video title (with truncation)
- Creator/publisher name
- Original source platform
- View count (if verified)
- Engagement metrics
- Publication date
- Viral score
- Trending rank
- Verification badge

---

## Security & Compliance

- Respects robots.txt and platform terms of service
- Uses only authorized public data sources
- Environment variables protect API keys (no hardcoded secrets)
- Request throttling prevents abuse
- URL validation prevents SSRF attacks
- Content sanitization prevents XSS
- Links to original publishers (no unauthorized redistribution)

---

## Deployment Instructions

```bash
# 1. Clone repository
git clone <repository-url>
cd viral-video-discovery

# 2. Set up environment
cp .env.example .env
# Edit .env with your OPENAI_API_KEY

# 3. Start services
docker-compose up -d

# 4. Initialize database
docker-compose exec backend python -c "from app.db.base import init_db; init_db()"

# 5. Access the application
# Frontend: http://localhost:3000
# API Docs: http://localhost:8000/docs
# Redis Commander: http://localhost:8081
```

---

## Project Structure

```
viral-video-discovery/
├── backend/
│   ├── app/
│   │   ├── api/v1/endpoints/     # API route handlers
│   │   ├── agents/                 # 8 specialized AI agents
│   │   ├── orchestration/          # Multi-agent workflow
│   │   ├── core/                   # Configuration
│   │   ├── db/                     # Database setup
│   │   ├── discovery/providers/    # Source provider framework
│   │   ├── models/                 # SQLAlchemy models
│   │   ├── services/              # Scoring, caching
│   │   ├── workers/               # Celery tasks
│   │   └── main.py                 # FastAPI entry point
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── app/                        # Page components
│   ├── components/                 # React components
│   ├── lib/                        # API client
│   ├── Dockerfile
│   ├── package.json
│   └── tailwind.config.js
├── docker-compose.yml
└── .env.example
```

---

## Key Differentiators

1. **Multi-Source**: Not locked to YouTube, Instagram, TikTok, or any single platform
2. **Verified Content**: Only shows videos that pass 10-point verification
3. **No Fabrication**: Never invents data - if data doesn't exist, it's not shown
4. **AI-Powered**: Agents use LLMs for semantic understanding, not for fabricating data
5. **Transparent**: Shows verification status, viral scores, and reasoning
6. **Extensible**: New discovery sources can be added via provider interface