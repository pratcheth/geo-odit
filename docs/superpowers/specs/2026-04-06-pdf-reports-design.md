# PDF Reports — Design Spec

## Goal

Generate professional, client-facing PDF audit reports with white-label branding support for Agency plan users. Reports are auto-generated on audit completion and downloadable on-demand.

## Audience

Agency users sending reports to their clients. Must look professional and "sellable." Non-Agency users get GEO-SEO Platform branding.

## Plan Restrictions

- **Free:** No PDF access
- **Starter/Pro:** PDF with GEO-SEO Platform default branding
- **Agency:** PDF with full white-label branding (custom logo, colors, company name, footer)

## PDF Content — 7 Sections

### 1. Cover Page
- Logo (white-label or default)
- Audited URL
- Date of audit
- GEO Score (large, centered, color-coded)
- Business type badge (SaaS, LocalBusiness, etc.)

### 2. Executive Summary
- One paragraph summarizing the result: "Your website scores X/100 for AI search readiness..."
- Top 3 key highlights (strengths and weaknesses)
- Benchmark context vs business type average

### 3. Score Breakdown
- 6-dimension score table: Citability, Brand, E-E-A-T, Technical, Schema, Platform
- Each score color-coded (75+ excellent/teal, 50-74 good/yellow-green, 25-49 fair/orange, 0-24 poor/red)
- Radar chart (ReportLab Graphics spider/radar plot)
- Benchmark context text per dimension

### 4. Platform Readiness
- Horizontal bar chart showing scores per AI platform
- Dynamic — renders whatever platforms the audit returns (currently: ChatGPT, Perplexity, Google AIO, Gemini, Bing Copilot; Claude to be added later)
- Each bar color-coded by score range

### 5. Issues Found
- Table sorted by severity (CRITICAL → HIGH → MEDIUM → LOW)
- Columns: Severity, Category, Issue title, Description, Fix suggestion
- Severity color-coded

### 6. Action Plan
- Prioritized list (high → medium → low)
- Each item: priority badge, title, impact description, numbered steps
- Visually distinct from Issues — this is the "what to do" section

### 7. Glossary / Methodology
- Brief explanation of GEO (Generative Engine Optimization)
- What each of the 6 dimensions measures and its weight
- Score range legend (Excellent/Good/Fair/Poor)
- Custom footer text (white-label) or default

## Architecture

### Generation Flow

1. Audit completes in Celery worker
2. Worker calls PDF generator module with audit result + branding config
3. PDF saved to filesystem at `/data/reports/{user_id}/{audit_id}.pdf`
4. `pdf_path` column updated in `audits` table
5. If user plan is Free, skip PDF generation

### Storage

- **PDF files:** `/data/reports/{user_id}/{audit_id}.pdf` on local filesystem
- **Logo uploads:** `/data/uploads/logos/{user_id}/logo.{ext}` on local filesystem
- **Database:** `pdf_path` column on `audits` table stores relative path

### PDF Generator Module

New module: `packages/geo-core/geo_core/pdf_generator.py`

Responsibilities:
- Accept audit data (GeoResult or equivalent dict) + branding config
- Build PDF using ReportLab
- Draw radar chart using ReportLab Graphics (SpiderChart or custom polygon drawing)
- Draw horizontal bar charts for platform readiness
- Render issues table and action plan
- Apply branding (logo, colors, company name, footer)
- Return bytes or write to file path

### Branding

**New table: `branding_settings`**
- `id` (UUID, PK)
- `user_id` (FK → users, unique)
- `company_name` (string, nullable)
- `logo_path` (string, nullable — relative path to uploaded logo)
- `primary_color` (string, nullable — hex color, e.g. "#2563eb")
- `footer_text` (string, nullable)
- `created_at`, `updated_at` (timestamps)

**New column on `projects` table:**
- `branding_overrides` (JSON, nullable) — same shape as branding_settings fields

**Branding cascade (at PDF generation time):**
1. Check project `branding_overrides` → if set, use those fields
2. Fall back to user's `branding_settings` row
3. Fall back to default GEO-SEO Platform branding (hardcoded logo, colors, name)

White-label branding is only available for Agency plan users. Other plans always get default branding regardless of any stored settings.

### New Database Migration

- Add `pdf_path` (string, nullable) to `audits` table
- Add `branding_overrides` (JSON, nullable) to `projects` table
- Create `branding_settings` table

## API Endpoints

### PDF Download
`GET /api/v1/projects/{project_id}/audits/{audit_id}/report`
- Auth required, ownership check
- Returns PDF file (Content-Type: application/pdf, Content-Disposition: attachment)
- 404 if no PDF generated
- 403 if Free plan

### PDF Regenerate
`POST /api/v1/projects/{project_id}/audits/{audit_id}/report/regenerate`
- Auth required, ownership check
- Triggers synchronous PDF regeneration (uses current branding settings)
- Returns 200 with `{"status": "ok", "pdf_path": "..."}`
- 403 if Free plan
- Only works on completed audits

### Branding Settings
`GET /api/v1/branding`
- Auth required
- Returns current branding settings for user
- 403 if not Agency plan

`PUT /api/v1/branding`
- Auth required, Agency only
- Body: `{ "company_name": "...", "primary_color": "#...", "footer_text": "..." }`
- Returns updated settings

`POST /api/v1/branding/logo`
- Auth required, Agency only
- Multipart file upload (PNG/JPG, max 2MB)
- Saves to `/data/uploads/logos/{user_id}/logo.{ext}`
- Returns `{"logo_url": "..."}`

### Project Branding Override
`PUT /api/v1/projects/{project_id}/branding`
- Auth required, Agency only
- Body: `{ "company_name": "...", "primary_color": "#...", "footer_text": "...", "logo_path": "..." }`
- Updates `branding_overrides` JSON column on project
- Returns updated project

## Frontend Changes

### Audit Results Page
- "Download PDF" button (visible for Starter+ plans)
- "Regenerate PDF" button next to it
- Both disabled with tooltip for Free plan users ("Upgrade to Starter to access PDF reports")
- Loading state while regenerating

### Settings Page — New "Report Branding" Section
- Only visible for Agency plan users
- Logo upload with preview
- Company name input
- Color picker for primary color
- Footer text input
- Save button

### Project Settings (future consideration)
- Per-project branding override UI could be added later
- For now, per-project override is API-only (can be set but no UI)

## Tech Stack

- **PDF generation:** ReportLab (already installed in both api and worker)
- **Charts:** ReportLab Graphics (reportlab.graphics.charts for spider/bar charts, or manual canvas drawing)
- **File storage:** Local filesystem
- **No new dependencies required**

## Testing Strategy

- Unit tests for PDF generator module (verify PDF is created, has correct number of pages, contains expected text)
- API tests for download/regenerate/branding endpoints
- Integration test: mock audit completion → verify PDF is generated and downloadable
