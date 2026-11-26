# AI-Powered Multi-Source Viral Video Discovery Platform

> Discover what's going viral across the internet, verified by AI.

## Overview

This is an intelligent, platform-independent viral video discovery engine that searches the internet through multiple authorized sources, identifies genuine trending videos, verifies their authenticity and accessibility, evaluates their viral momentum, and displays the **Top 10 verified results** in a beautiful, continuously updating web application.

**Key Principle**: Accuracy and authenticity take priority over displaying exactly 10 results.

## Quick Start

```bash
# Clone and enter directory
git clone <repo-url>
cd viral-video-discovery

# Set up environment
cp .env.example .env
# Add your OPENAI_API_KEY

# Start all services
docker-compose up -d

# The application is now running at:
# - Frontend: http://localhost:3000
# - API: http://localhost:8000
# - API Docs: http://localhost:8000/docs
```

## Architecture Highlights

- **Backend**: Python FastAPI with PostgreSQL and Redis
- **Frontend**: Next.js 14 with Tailwind CSS and Framer Motion  
- **AI Agents**: 8 specialized agents for discovery, verification, and ranking
- **Scoring**: Multi-factor viral score (0-100) based on growth, engagement, recency

## Features

✅ **Multi-Source Discovery** - Find videos across the internet, not just one platform  
✅ **Authenticity Verified** - Every video is validated before appearing  
✅ **AI-Powered Intelligence** - Agents understand content and trends  
✅ **No Fabrication** - Never shows fake URLs, timestamps, or metrics  
✅ **Real-Time Updates** - Background workers keep results current  

## See the Full Architecture

See [ARCHITECTURE.md](./ARCHIVECTURE.md) for detailed documentation on:
- Multi-agent architecture
- Viral scoring algorithm
- Data flow pipeline
- API endpoints
- Source provider framework
- Security considerations

## Development

```bash
# Backend only
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload

# Frontend only  
cd frontend
npm install
npm run dev
```

## License

MIT - See LICENSE file for details.