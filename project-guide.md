# Viral Video Discovery Platform

## Project Overview
**AI-Powered Multi-Source Viral Video Discovery Platform** - A production-ready system that discovers, validates, analyzes, and ranks trending videos from multiple independent sources across the internet. Platform-independent (NOT dependent on YouTube/TikTok/Instagram).

## Tech Stack
- **Backend**: FastAPI (Python 3.12) + PostgreSQL + Redis
- **Frontend**: Next.js 14 + React 18 + Tailwind CSS + Framer Motion
- **Orchestration**: Docker Compose (5 services)
- **Architecture**: 8 specialized AI agents (Discovery, Metadata, Verification, Content Analysis, Trend Detection, Ranking, Quality Assurance, Insights)

## Running the Project

```bash
# Start all services
cd /Users/sagarkudu/Viral Video Finder
docker-compose up -d

# Services available at:
# Frontend: http://localhost:3000
# Backend API: http://localhost:8000
# API Docs: http://localhost:8000/docs
# Health: http://localhost:8000/health
# Redis Commander: http://localhost:8081

# View logs
docker-compose logs -f

# Stop all
docker-compose down

# Rebuild after changes
docker-compose build --no-cache && docker-compose up -d
```

## API Endpoints (All Working)
- `GET /api/v1/health` - Health check
- `GET /api/v1/trending` - Top 10 trending videos
- `GET /api/v1/videos/{id}` - Video details
- `GET /api/v1/videos/{id}/metrics` - Engagement metrics
- `GET /api/v1/videos/{id}/verification` - Verification status
- `GET /api/v1/categories` - Available categories
- `GET /api/v1/insights` - AI insights
- `GET /api/v1/discover` - Manual discovery
- `GET /api/v1/search?q=...` - Search videos
- `GET /api/v1/sources` - Source providers

## Key Features
- **Anti-Fabrication**: Never shows fake URLs, thumbnails, or metrics
- **Multi-Source**: Provider-agnostic discovery framework
- **Verification Pipeline**: 10-point validation before display
- **Viral Scoring**: Multi-factor algorithm (growth 30%, engagement 20%, recency 15%, etc.)
- **Dark Theme UI**: Horizontal auto-scrolling gallery, category filter, AI insights

## Project Structure
```
viral-video-discovery/
├── backend/
│   ├── app/
│   │   ├── api/v1/endpoints/   # All API routes
│   │   ├── core/config.py      # Settings
│   │   ├── db/base.py          # DB setup
│   │   ├── models/             # SQLAlchemy models
│   │   └── main.py             # FastAPI entry
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── app/                    # Next.js App Router pages
│   ├── components/             # React components
│   ├── lib/                    # API client
│   ├── Dockerfile
│   └── package.json
├── docker-compose.yml
├── .gitignore
├── ARCHITECTURE.md             # Full technical docs
├── README.md                   # Quick start
└── PROJECT_PROMPT.md           # This file
```

## Documentation
- `ARCHITECTURE.md` - Complete technical documentation
- `README.md` - Quick start guide

## Common Commands
```bash
# View logs
docker-compose logs -f backend
docker-compose logs -f frontend

# Restart specific service
docker-compose restart backend

# Rebuild after code changes
docker-compose build backend && docker-compose up -d

# Database shell
docker-compose exec db psql -U postgres -d viral_video_db

# Redis CLI
docker-compose exec redis redis-cli
```