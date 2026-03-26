# GEO-SEO Platform — Design Specification

## Overview

A unified SaaS platform for Generative Engine Optimization (GEO) — optimizing websites for AI search engines (ChatGPT, Claude, Perplexity, Gemini, Google AI Overviews). Based on the open-source [geo-seo-claude](https://github.com/zubair-trabzada/geo-seo-claude) repository.

## Target Audience

- **Solo SEO specialists / Freelancers** — managing 1-5 client sites
- **In-house marketing teams** — optimizing 1-2 company domains

## Business Model

**Freemium** — free plan with 3 audits/month, paid plans for more.

### Pricing Tiers

| Feature | FREE ($0) | STARTER ($29/mo) | PRO ($79/mo) | AGENCY ($199/mo) |
|---------|-----------|-------------------|--------------|------------------|
| Audits/month | 3 | 30 | Unlimited | Unlimited |
| Projects | 1 | 5 | 20 | 100 |
| History | 30 days | 90 days | 1 year | 2 years |
| PDF Reports | ✗ | ✓ | ✓ | ✓ (white-label) |
| Monitoring | ✗ | Weekly | Daily | Daily |
| Alerts | ✗ | Email | Email+Slack | Email+Slack+Webhook |
| Content Optimizer | ✗ | ✗ | ✓ | ✓ |
| API Access | ✗ | ✗ | ✓ | ✓ |
| White-label | ✗ | ✗ | ✗ | ✓ |
| Client Portal | ✗ | ✗ | ✗ | ✓ |
| Bulk Audits | ✗ | ✗ | ✗ | ✓ |
| Team Seats | 1 | 1 | 3 | 10 |
| Support | Community | Email | Priority | Dedicated |

### Rate Limiting (Redis)

- FREE: 3 audits/month, 10 API calls/min
- STARTER: 30 audits/month, 60 API calls/min
- PRO: Unlimited audits, 200 API calls/min
- AGENCY: Unlimited audits, 500 API calls/min

### Audit Counting Strategy

Audit limits are enforced by querying the database: `SELECT COUNT(*) FROM audits WHERE user_id = ? AND created_at >= start_of_billing_period`. The billing period start is derived from `subscriptions.current_period_start`. For performance, a Redis atomic counter (INCR with TTL matching billing cycle) is used as a fast check, with the database as the source of truth for disputes. Failed audits do NOT count toward the monthly limit.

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
├── Makefile                      — Polyglot task runner (dev, test, lint, build)
├── package.json                  — Root (Next.js workspace only)
├── docker-compose.yml            — Local dev (Postgres + Redis + API + Workers)
├── .env.example                  — Required env vars template
└── .github/workflows/
    ├── deploy-web.yml
    └── deploy-api.yml
```

### Data Flow (Audit)

1. User clicks "Run Audit" → Next.js → FastAPI `POST /api/v1/projects/{project_id}/audits`
2. FastAPI verifies user owns the project, checks audit limit (Redis counter + DB fallback)
3. FastAPI creates audit record (status: `pending`) in PostgreSQL
4. FastAPI dispatches Celery task → Redis queue
5. Celery worker picks up task, runs `geo-core` engine
6. `geo-core` runs parallel analyzers (citability, crawlers, brand, content)
7. Worker saves results to PostgreSQL (status: `completed`)
8. If audit fails: status → `failed`, error_message saved, audit count NOT incremented
9. Audit timeout: 5 minutes. Workers mark stale `running` audits as `failed` via Celery Beat cleanup task

### Worker-to-API Communication (WebSocket)

Celery workers and FastAPI run in separate containers. Real-time progress uses Redis Pub/Sub:
1. Celery worker publishes progress events to Redis channel `audit:{audit_id}`
2. FastAPI subscribes to the channel via `aioredis` and relays events to the client WebSocket
3. Client receives step-by-step progress updates in real-time

## Database Schema

### users
| Column | Type | Notes |
|--------|------|-------|
| id | UUID (PK) | |
| clerk_id | VARCHAR | UNIQUE INDEX, from Clerk |
| stripe_customer_id | VARCHAR | UNIQUE, nullable until first checkout |
| email | VARCHAR | |
| plan | ENUM | free, starter, pro, agency |
| created_at | TIMESTAMP | |
| updated_at | TIMESTAMP | |

### subscriptions
| Column | Type | Notes |
|--------|------|-------|
| id | UUID (PK) | |
| user_id | UUID (FK) | → users.id, UNIQUE |
| stripe_subscription_id | VARCHAR | UNIQUE |
| status | ENUM | active, past_due, canceled, trialing |
| plan | ENUM | starter, pro, agency |
| current_period_start | TIMESTAMP | For audit counting |
| current_period_end | TIMESTAMP | |
| created_at | TIMESTAMP | |
| updated_at | TIMESTAMP | |

### projects
| Column | Type | Notes |
|--------|------|-------|
| id | UUID (PK) | |
| user_id | UUID (FK) | → users.id, INDEX |
| name | VARCHAR | |
| domain | VARCHAR | Validated: valid hostname, no protocol |
| created_at | TIMESTAMP | |
| updated_at | TIMESTAMP | |
| **CONSTRAINT** | | UNIQUE(user_id, domain) — no duplicate domains per user |

### audits
| Column | Type | Notes |
|--------|------|-------|
| id | UUID (PK) | |
| user_id | UUID (FK) | → users.id (denormalized for fast counting) |
| project_id | UUID (FK) | → projects.id |
| url | VARCHAR | Audited URL |
| status | ENUM | pending, running, completed, failed |
| geo_score | FLOAT | Composite 0-100 |
| citability_score | FLOAT | |
| crawler_score | FLOAT | |
| brand_score | FLOAT | |
| content_quality_score | FLOAT | 30% of composite |
| results | JSONB | Full audit output |
| error_message | TEXT | Nullable, populated on failure |
| created_at | TIMESTAMP | |
| updated_at | TIMESTAMP | |
| completed_at | TIMESTAMP | Nullable, set on completion/failure |
| **INDEX** | | (project_id, created_at DESC) — audit history |
| **INDEX** | | (user_id, created_at) — monthly count queries |

### audit_details
| Column | Type | Notes |
|--------|------|-------|
| id | UUID (PK) | |
| audit_id | UUID (FK) | → audits.id, INDEX |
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
| **INDEX** | | (project_id, checked_at DESC) |

### alerts
| Column | Type | Notes |
|--------|------|-------|
| id | UUID (PK) | |
| user_id | UUID (FK) | → users.id |
| project_id | UUID (FK) | → projects.id |
| type | ENUM | score_drop, citation_gained, citation_lost |
| message | TEXT | |
| is_read | BOOLEAN | Default: false |
| created_at | TIMESTAMP | |
| **INDEX** | | (user_id, is_read, created_at DESC) — unread alerts |

## API Endpoints

```
/api/v1/
├── /auth
│   └── /webhook              POST   — Clerk webhook (sync user → DB)
│
├── /projects
│   ├── /                     GET    — List user projects
│   ├── /                     POST   — Create project (validates domain)
│   ├── /{id}                 GET    — Project details + latest audit
│   ├── /{id}                 DELETE — Remove project
│   │
│   └── /{id}/audits                 — Audits scoped to project (ownership enforced by route)
│       ├── /                 GET    — Audit history for project (paginated, filtered)
│       ├── /                 POST   — Start new audit (→ Celery, checks limit)
│       └── /{audit_id}       GET    — Single audit results
│
├── /audits
│   ├── /{id}/report          GET    — Download PDF report (Starter+ only)
│   ├── /{id}/retry           POST   — Retry failed audit (free, no count)
│   └── /recent               GET    — Recent audits across all projects (dashboard)
│
├── /monitoring                       — (Phase 2)
│   ├── /{project_id}         GET    — Monitoring dashboard data
│   └── /{project_id}/alerts  GET    — Project alerts
│
├── /content                          — (Phase 3)
│   ├── /analyze              POST   — Score content block
│   ├── /schema-generate      POST   — Generate schema markup
│   └── /llms-txt             POST   — Generate llms.txt
│
├── /billing
│   ├── /usage                GET    — Current usage & limits
│   ├── /checkout-session     POST   — Create Stripe checkout session
│   ├── /portal               POST   — Redirect to Stripe Customer Portal (manage/cancel/downgrade)
│   └── /webhook              POST   — Stripe webhook (invoice.paid, subscription.updated, subscription.deleted, checkout.session.completed)
│
└── /ws
    └── /audits/{id}          WS     — Real-time audit progress
```

### Security

- **CORS:** FastAPI middleware allows only the Vercel frontend origin
- **HTTPS:** Enforced by Vercel and Railway
- **Webhook verification:** Clerk webhook signatures verified via `svix`, Stripe via `stripe.Webhook.construct_event()`
- **Auth middleware:** All `/api/v1/*` routes (except webhooks) require valid Clerk JWT, verified via `clerk-backend-python`
- **CSP headers:** Set via Next.js middleware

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
│   ├── page.tsx             — Dashboard overview (recent audits, score cards)
│   ├── projects/
│   │   ├── page.tsx         — Project list
│   │   ├── new/page.tsx     — Create project (domain validation)
│   │   └── [id]/
│   │       ├── page.tsx     — Project overview + latest score
│   │       ├── audits/
│   │       │   ├── page.tsx     — Audit history for this project
│   │       │   ├── new/page.tsx — Run new audit (with limit check)
│   │       │   └── [auditId]/page.tsx — Full audit results
│   │       └── monitoring/page.tsx — (Phase 2)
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

## Environment Variables

### apps/web (.env.local)
```
NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY=
CLERK_SECRET_KEY=
NEXT_PUBLIC_API_URL=http://localhost:8000
NEXT_PUBLIC_STRIPE_PUBLISHABLE_KEY=
```

### apps/api (.env)
```
DATABASE_URL=postgresql://user:pass@localhost:5432/geoseo
REDIS_URL=redis://localhost:6379/0
CLERK_SECRET_KEY=
CLERK_WEBHOOK_SECRET=
STRIPE_SECRET_KEY=
STRIPE_WEBHOOK_SECRET=
CORS_ORIGINS=http://localhost:3000
```

### workers (.env)
```
DATABASE_URL=postgresql://user:pass@localhost:5432/geoseo
REDIS_URL=redis://localhost:6379/0
```

## Data Retention & Cleanup

A Celery Beat scheduled task runs daily at 03:00 UTC:
- **Free plan:** Soft-delete audits older than 30 days
- **Starter plan:** Soft-delete audits older than 90 days
- **Pro plan:** Soft-delete audits older than 1 year
- **Agency plan:** Soft-delete audits older than 2 years

Soft-deleted records are permanently purged after 30 additional days. Monitoring data follows the same retention policy.

## Local Development

```bash
# Start infrastructure
docker-compose up -d postgres redis

# Start API (in apps/api/)
cd apps/api && python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload

# Start Next.js (in apps/web/)
cd apps/web && npm install && npm run dev

# Start Celery worker (in workers/)
cd workers && celery -A tasks worker --loglevel=info

# Or run everything via Makefile:
make dev
```
