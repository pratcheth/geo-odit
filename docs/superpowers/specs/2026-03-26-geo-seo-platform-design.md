# GEO-SEO Platform — Design Specification

## Overview

A unified SaaS platform for Generative Engine Optimization (GEO) — optimizing websites for AI search engines (ChatGPT, Claude, Perplexity, Gemini, Google AI Overviews). Based on the open-source [geo-seo-claude](https://github.com/zubair-trabzada/geo-seo-claude) repository.

## Target Audience

- **Solo SEO specialists / Freelancers** — managing 1-5 client sites
- **In-house marketing teams** — optimizing 1-2 company domains

## Business Model

**Freemium** — free plan with 3 audits/month, paid plans for more.

### Pricing Tiers

| Feature | FREE ($0) | STARTER ($29/mo) | PRO ($79/mo) |
|---------|-----------|-------------------|--------------|
| Audits/month | 3 | 30 | Unlimited |
| Projects | 1 | 5 | 20 |
| History | 30 days | 90 days | 1 year |
| PDF Reports | ✗ | ✓ | ✓ |
| Monitoring | ✗ | Weekly | Daily |
| Alerts | ✗ | Email | Email+Slack |
| Content Optimizer | ✗ | ✗ | ✓ |
| API Access | ✗ | ✗ | ✓ |
| Support | Community | Email | Priority |

### Rate Limiting (Redis)

- FREE: 3 audits/month, 10 API calls/min
- STARTER: 30 audits/month, 60 API calls/min
- PRO: Unlimited audits, 200 API calls/min

## Tech Stack

| Layer | Technology | Hosting |
|-------|-----------|---------|
| Frontend | Next.js 14 (App Router) + Tailwind + shadcn/ui | Vercel |
| Backend | FastAPI (Python) | Railway |
| Database | PostgreSQL | Railway |
| Cache/Queue | Redis | Railway |
| Workers | Celery | Railway |
| Auth | Clerk | Managed |
| Payments | Stripe | Managed |
| Audit Engine | geo-core (adapted from repo) | In workers |

## Architecture

### Monorepo Structure

```
geo-seo-platform/
├── apps/
│   ├── web/                      → Next.js 14 (Vercel)
│   │   ├── app/
│   │   │   ├── (marketing)/      — Landing, pricing
│   │   │   ├── (auth)/           — Clerk sign-in/up
│   │   │   ├── (dashboard)/      — Main app
│   │   │   └── api/webhooks/     — Clerk + Stripe webhooks
│   │   ├── components/
│   │   ├── lib/
│   │   ├── next.config.js
│   │   ├── tailwind.config.js
│   │   └── package.json
│   │
│   └── api/                      → FastAPI
│       ├── app/
│       │   ├── main.py
│       │   ├── routers/
│       │   │   ├── audits.py
│       │   │   ├── projects.py
│       │   │   ├── billing.py
│       │   │   ├── monitoring.py  — (Phase 2)
│       │   │   └── content.py     — (Phase 3)
│       │   ├── models/           — SQLAlchemy models
│       │   ├── schemas/          — Pydantic schemas
│       │   ├── services/         — Business logic
│       │   ├── middleware/       — Auth, rate limiting
│       │   └── websockets/      — Audit progress WS
│       ├── requirements.txt
│       └── Dockerfile
│
├── packages/
│   └── geo-core/                 → Python audit engine
│       ├── geo_core/
│       │   ├── engine.py
│       │   ├── analyzers/
│       │   │   ├── citability.py
│       │   │   ├── crawlers.py
│       │   │   ├── brand_mentions.py
│       │   │   ├── content_quality.py
│       │   │   └── platform_specific.py
│       │   ├── generators/
│       │   │   ├── llms_txt.py
│       │   │   ├── schema_markup.py
│       │   │   └── report_pdf.py
│       │   ├── scoring/
│       │   │   ├── composite.py
│       │   │   └── weights.py
│       │   └── utils/
│       │       ├── fetcher.py
│       │       ├── parser.py
│       │       └── cache.py
│       ├── pyproject.toml
│       └── tests/
│
├── workers/
│   └── audit-worker/             → Celery workers
│       ├── tasks/
│       │   ├── audit_task.py
│       │   ├── monitoring_task.py — (Phase 2)
│       │   └── report_task.py
│       ├── celery_config.py
│       └── Dockerfile
│
├── turbo.json
├── package.json
├── docker-compose.yml
└── .github/workflows/
    ├── deploy-web.yml
    └── deploy-api.yml
```

### Data Flow (Audit)

1. User clicks "Run Audit" → Next.js → FastAPI `POST /api/v1/audits`
2. FastAPI creates audit record (status: `pending`) in PostgreSQL
3. FastAPI dispatches Celery task → Redis queue
4. Celery worker picks up task, runs `geo-core` engine
5. `geo-core` runs parallel analyzers (citability, crawlers, brand, content)
6. Worker saves results to PostgreSQL (status: `completed`)
7. FastAPI notifies Next.js via WebSocket → UI updates real-time

## Database Schema

### users
| Column | Type | Notes |
|--------|------|-------|
| id | UUID (PK) | |
| clerk_id | VARCHAR | Unique, from Clerk |
| email | VARCHAR | |
| plan | ENUM | free, starter, pro |
| audit_count | INT | Monthly counter |
| monthly_limit | INT | Based on plan |
| created_at | TIMESTAMP | |

### projects
| Column | Type | Notes |
|--------|------|-------|
| id | UUID (PK) | |
| user_id | UUID (FK) | → users.id |
| name | VARCHAR | |
| domain | VARCHAR | |
| created_at | TIMESTAMP | |
| updated_at | TIMESTAMP | |

### audits
| Column | Type | Notes |
|--------|------|-------|
| id | UUID (PK) | |
| project_id | UUID (FK) | → projects.id |
| url | VARCHAR | Audited URL |
| status | ENUM | pending, running, completed, failed |
| geo_score | FLOAT | Composite 0-100 |
| citability_score | FLOAT | |
| crawler_score | FLOAT | |
| brand_score | FLOAT | |
| results | JSONB | Full audit output |
| created_at | TIMESTAMP | |

### audit_details
| Column | Type | Notes |
|--------|------|-------|
| id | UUID (PK) | |
| audit_id | UUID (FK) | → audits.id |
| category | ENUM | citability, crawlers, brand, content |
| findings | JSONB | |
| recommendations | JSONB | |

### monitoring
| Column | Type | Notes |
|--------|------|-------|
| id | UUID (PK) | |
| project_id | UUID (FK) | → projects.id |
| check_type | VARCHAR | |
| status | VARCHAR | |
| result | JSONB | |
| checked_at | TIMESTAMP | |

### alerts
| Column | Type | Notes |
|--------|------|-------|
| id | UUID (PK) | |
| user_id | UUID (FK) | → users.id |
| project_id | UUID (FK) | → projects.id |
| type | ENUM | score_drop, citation_gained, citation_lost |
| message | TEXT | |
| is_read | BOOLEAN | |
| created_at | TIMESTAMP | |

## API Endpoints

```
/api/v1/
├── /auth
│   └── /webhook          POST   — Clerk webhook (sync user → DB)
│
├── /projects
│   ├── /                 GET    — List user projects
│   ├── /                 POST   — Create project
│   ├── /{id}             GET    — Project details + latest audit
│   └── /{id}             DELETE — Remove project
│
├── /audits
│   ├── /                 POST   — Start new audit (→ Celery)
│   ├── /{id}             GET    — Audit results
│   ├── /{id}/report      GET    — Download PDF report
│   └── /history          GET    — Audit history (filters)
│
├── /monitoring                   — (Phase 2)
│   ├── /{project_id}     GET    — Monitoring dashboard data
│   └── /{project_id}/alerts GET — Project alerts
│
├── /content                      — (Phase 3)
│   ├── /analyze          POST   — Score content block
│   ├── /schema-generate  POST   — Generate schema markup
│   └── /llms-txt         POST   — Generate llms.txt
│
├── /billing
│   ├── /usage            GET    — Current usage & limits
│   └── /upgrade          POST   — Stripe checkout session
│
└── /ws
    └── /audits/{id}      WS     — Real-time audit progress
```

## Frontend Pages

```
app/
├── (marketing)/
│   ├── page.tsx             — Landing page
│   └── pricing/page.tsx     — Pricing plans
│
├── (auth)/
│   ├── sign-in/page.tsx
│   └── sign-up/page.tsx
│
├── (dashboard)/
│   ├── layout.tsx           — Sidebar + header
│   ├── page.tsx             — Dashboard overview
│   ├── projects/
│   │   ├── page.tsx         — Project list
│   │   ├── new/page.tsx     — Create project
│   │   └── [id]/
│   │       ├── page.tsx     — Project overview
│   │       ├── audits/page.tsx
│   │       └── monitoring/page.tsx — (Phase 2)
│   ├── audit/
│   │   ├── new/page.tsx     — Run new audit
│   │   └── [id]/page.tsx    — Audit results
│   ├── content/             — (Phase 3)
│   │   ├── optimizer/page.tsx
│   │   └── schema/page.tsx
│   └── settings/
│       ├── page.tsx
│       └── billing/page.tsx
│
└── api/webhooks/
    └── clerk/route.ts
```

### Key UI Components

- **GeoScoreCard** — Large circular score (0-100) with color coding
- **ScoreTrend** — Line chart of score over time
- **AuditProgress** — Real-time progress via WebSocket
- **CitabilityPanel** — Passage-by-passage citability breakdown
- **CrawlerPanel** — AI crawler access matrix (14+ bots)
- **BrandPanel** — Brand mentions across platforms
- **ActionPlan** — Prioritized recommendations with quick wins
- **UsageMeter** — "3/3 audits used" progress bar
- **UpgradeModal** — Shown when free limit reached

## Geo-Core Engine Adaptation

### Key changes from original CLI repo

| Original (CLI) | Our Adaptation (SaaS) |
|----------------|----------------------|
| Claude Code subagents | asyncio.gather() parallel tasks |
| CLI stdin/stdout | Python API: engine.run(url) → dict |
| Markdown terminal report | JSON for DB + PDF for download |
| One-shot execution | Celery task with progress callbacks |
| No caching | Redis cache (robots.txt, pages) |
| No rate limiting | Respectful crawling (1 req/sec) |

### Composite Score Weights

- Citability: 30%
- Content Quality: 30%
- AI Crawlers: 20%
- Brand Mentions: 20%

### Audit Pipeline

1. Fetch URL (aiohttp)
2. Run 4 parallel analyzers (citability, crawlers, brand, content)
3. Calculate composite score (weighted average)
4. Generate action plan (prioritized recommendations)
5. Produce JSON result + optional PDF report

## Phased Implementation

### Phase 1: MVP (4-6 weeks)
"User can run a GEO audit and see results"

- **Week 1-2:** Monorepo setup, Clerk auth, DB schema, FastAPI + Next.js skeletons
- **Week 3-4:** geo-core engine, Celery workers, audit flow, WebSocket progress, results page
- **Week 5-6:** Dashboard, projects CRUD, Stripe billing, usage limits, landing page

### Phase 2: Monitoring & Alerts (3-4 weeks)
- Celery Beat scheduled tasks (daily/weekly)
- Monitoring dashboard with trend charts
- Alert system (email + in-app notifications)
- Competitor tracking

### Phase 3: Content Optimizer (3-4 weeks)
- Real-time content editor with citability scoring
- Passage length analysis (134-167 words optimal)
- Schema markup generator (JSON-LD)
- llms.txt builder

### Phase 4: Agency Features (4-5 weeks)
- White-label reports (custom branding)
- Client portal (read-only views)
- Bulk audits (CSV upload)
- Automated monthly reports
- Team management (Clerk organizations)

## Local Development

```bash
docker-compose up -d postgres redis
cd apps/api && uvicorn app.main:app --reload
cd apps/web && npm run dev
cd workers && celery -A tasks worker --loglevel=info
```
