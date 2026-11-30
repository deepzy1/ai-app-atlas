# AI App Atlas

Discover AI projects. Build your business idea.

A responsive directory of the projects in [Awesome LLM Apps](https://github.com/shubhamsaboo/awesome-llm-apps), built with FastAPI, SQLite, SQLAlchemy, HTML, CSS, and vanilla JavaScript. The UI follows the supplied AI App Atlas mockup and [Byte-Sized Algorithms](https://byte-sized-algorithms.vercel.app/).

## Run locally

```bash
cp -n .env.example .env
# Set JWT_SECRET in .env to a random value of at least 32 characters.
docker compose up --build
```

Open http://localhost:8000. SQLite persists in the `atlas_data` Docker volume. Public browsing does not need an account. Accounts enable saved apps, progress, and synchronized theme preferences. This workspace includes a generated, ignored `.env` for local use; preserve it when restarting so existing sessions remain valid.

Without Docker (Python 3.12+):

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
export JWT_SECRET="$(python3 -c 'import secrets; print(secrets.token_urlsafe(48))')"
.venv/bin/uvicorn backend.main:app --host 0.0.0.0 --port 8000
```

## SaaS opportunities and developer enquiries

Open `/saas-builder` to describe a business idea, explore catalog-grounded foundations, inspect reuse/customization requirements and generate an MVP roadmap. Guests can submit a prefilled development enquiry without creating an account. The private `/admin/leads` dashboard tracks qualification, quotations, conversion and open pipeline, with search/filtering, editing and CSV export.

Grant your existing account access from the server, then sign in again:

```bash
docker compose exec -T atlas python -m backend.admin --email you@example.com
```

Public registration never grants administrator permissions. SMTP notifications are optional and disabled by default; configure the variables in `.env.example`. The privacy page supports enquiry deletion with the private code shown after submission. See [Phase 2.1 delivery and setup](PHASE2_1.md) for security, API behavior, files changed, verification and limitations.

## Phase 2.2 — SaaS Build Plan Generator

Use `/saas-builder` to analyze an idea, select recommended foundations and generate a private roadmap. Sign in to save plans with eight development milestones, project-specific tasks, editable priorities/effort/status, progress and account-owned history at `/build-plans`. Existing guest outlines and developer enquiries remain available. No external provider key or new dependencies are required. Effort estimates are editable planning guidance.

Phase 2.2 introduced the additive `saas_build_plans` and `build_plan_tasks` tables. Restart the application with this source (or rebuild the existing Docker service) to activate it. See [Phase 2.2 delivery](PHASE2_2.md) for the complete file manifest, schema, endpoint contracts, acceptance evidence and limitations.

```bash
.venv/bin/python -m pytest -q
.venv/bin/python scripts/check_phase22_browser.py
.venv/bin/python scripts/check_phase21_browser.py
```

Both phase-specific browser scripts start temporary local servers and databases; Chromium must already be installed.

## Phase 2.3 — developer enquiry and conversion workflow

Open a saved build plan and choose **Discuss this build plan** to share its current roadmap and all selected foundations with the developer. Catalog, opportunity and guest enquiry entry points remain available. The contact dialog prefills available scope, features, budget and technology, accepts custom requirements and preserves unsubmitted edits when closed/reopened while the page stays open. Reload or sign-out clears those contact drafts; existing opportunity drafts and saved roadmaps keep their prior persistence.

Administrators use `/admin/leads` to review qualification/missing details, manage the lifecycle and private notes, record quotation scope and draft/sent/accepted/declined states, schedule and complete follow-ups, inspect activity history, filter and export CSV. Analytics use actual records and keep currency totals separate. Email/WhatsApp compose links never count as messages sent; manual communication records are labelled developer reported.

Restart the application or rebuild the existing Docker service while preserving its database volume and signing secret. Startup performs an idempotent, transactional SQLite upgrade; it retains existing enquiries, drafts, plans and legacy consent without inventing historical timestamps. New consent records include wording, version and acceptance time. The dashboard and all CRM APIs remain administrator-only. See [Phase 2.3 audit and acceptance report](PHASE2_3.md) for the complete file inventory, schema/API changes, metric definitions and remaining limits.

```bash
.venv/bin/python -m pytest -q
.venv/bin/python scripts/check_phase23_browser.py
```

The complete API suite has 76 passing cases. Phase 2.1, 2.2 and 2.3 isolated browser suites also pass. Real SMTP delivery and hosted deployment remain outside local verification.

## Catalog provenance

`data/catalog/catalog.json` is a checked-in snapshot generated from upstream README files and the complete GitHub tree. Each record includes a commit-pinned source, exact source setup blocks, relevant files, and source documentation. Difficulty and SaaS ideas are explicitly editorial; extracted technologies are keyword-based evidence and do not guarantee a working integration. Missing information is shown as unavailable instead of invented. The import report records coverage, skipped documentation, missing README files, and download failures.

Refresh the public upstream snapshot (network required):

```bash
.venv/bin/python scripts/import_catalog.py
```

Restart the application after refreshing. Removed entries are archived from discovery while their saved history and detail URLs are retained. Upstream files are treated as untrusted reference data: the importer never executes their code, commands, or embedded instructions. Source text is displayed as escaped text, not HTML.

## Project files

- `backend/`: database models, authentication, validated API routes, and server.
- `frontend/`: reusable HTML shell, responsive CSS, JavaScript, and local Lucide icons.
- `data/catalog/`: catalog, original README snapshots, and coverage report.
- `scripts/`: catalog importer and PDF guide generator.
- `tests/`: API integration, persistence, and browser interaction checks.
- `output/pdf/egudie.pdf`: UI/UX and usage guide.

## Pages and API

Pages: `/`, `/explore`, `/apps/{slug}`, `/learning-paths`, `/compare`, `/saved`, `/login`, `/register`, `/dashboard`, `/saas-builder`, `/build-plans`, `/build-plans/{plan_id}`, `/privacy`, and protected `/admin/leads`. Detail pages share one template backed by SQLite. Browser back/forward navigation is supported.

API docs: `/docs`. Public endpoints: `/api/apps`, `/api/apps/{slug}`, `/api/categories`, `/api/search`. Account endpoints: `/api/auth/register`, `/api/auth/login`, `/api/auth/logout`, `/api/auth/me`, `/api/saved`, `/api/saved/{app_id}`, `/api/progress`, `/api/progress/{app_id}`, `/api/preferences`. Authentication uses an expiring JWT in an HttpOnly, SameSite cookie; passwords use Argon2. Logout revokes existing tokens by increasing the user's token version. Set `COOKIE_SECURE=true` behind production HTTPS.

## Oracle production deployment — Phase 2.4

Production setup is in [DEPLOYMENT.md](DEPLOYMENT.md), with account and cost checks
in [ORACLE_CLOUD_SETUP.md](ORACLE_CLOUD_SETUP.md). Use the standalone production
Compose file and `.env.production.example`; keep the existing SQLite volume and
signing secret. Production disables `/docs`, `/redoc` and `/openapi.json`.

See [PHASE2_4.md](PHASE2_4.md) for the audit, tests, fixes and remaining external
steps; [PRODUCTION_CHECKLIST.md](PRODUCTION_CHECKLIST.md) for acceptance;
[BACKUP_RESTORE.md](BACKUP_RESTORE.md) for recovery; and
[ENVIRONMENT_VARIABLES.md](ENVIRONMENT_VARIABLES.md) for configuration.
Oracle provisioning, public HTTPS and VM reboot acceptance remain pending.

## Render

Create a Docker web service from this repository. Set `JWT_SECRET`, `COOKIE_SECURE=true`, and `DATABASE_URL=sqlite:////var/data/atlas.db`. Attach a persistent disk at `/var/data`; free ephemeral containers do not preserve SQLite. Render supplies `PORT`, which the Docker entrypoint respects (default 8000). The health endpoint is `/api/health`. Do not commit `.env` or the database.

## Validation

```bash
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest -q
.venv/bin/python scripts/check_browser.py
```

Browser checks require a running server at http://127.0.0.1:8000 and Chromium installed using `.venv/bin/playwright install chromium`. See `VALIDATION.md` for actual results and environment limitations.


https://ai-app-atlas.onrender.com
