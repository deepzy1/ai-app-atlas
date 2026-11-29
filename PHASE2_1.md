# AI App Atlas — Phase 2.1 delivery

Implemented November 29, 2026, inside the existing FastAPI, SQLAlchemy, SQLite, HTML/CSS/vanilla JavaScript and Docker application.

The public positioning is **“Discover AI projects. Build your business idea.”** Discovery remains useful on its own. Contact options appear in project guides, comparisons, recommendation cards and build plans, plus a restrained service section. Qualification is tracked explicitly in the private dashboard.

## Use the feature

- Open `/saas-builder`, describe a workflow and optionally specify industry, audience, complexity, budget and stack.
- Explore real catalog foundations, source evidence, reusable capabilities, customization requirements, gaps and business hypotheses. Generate and download a project-specific MVP roadmap.
- Choose **Contact Developer** from a result, plan, comparison or project guide. Guests can submit without an account. The form carries the selected project's canonical GitHub source and available opportunity context.
- Submission confirms persistence and displays a private deletion code. Save it to delete the enquiry at `/privacy` later.
- Sign in as an administrator, then open `/admin/leads` to review, search, filter, edit and export enquiries. Notes and quotes stay private. Email/WhatsApp links open composition/conversation screens; the app does not send developer replies.

## Administrator setup

There is no public administrator registration route. Register an ordinary account, then grant it access from the server:

```bash
docker compose exec -T atlas python -m backend.admin --email you@example.com
```

Sign in again after granting access. Grant/revoke changes invalidate outstanding sessions. Revoke with the same command plus `--revoke`. The account supplied by the owner during this implementation has been granted administrator access in the running Docker database.

On this workstation the Snap Docker launcher fails its confinement check. The existing Compose plugin works directly:

```bash
/snap/docker/current/usr/libexec/docker/cli-plugins/docker-compose exec -T atlas python -m backend.admin --email you@example.com
```

## Qualification and quotations

A qualified enquiry is one marked `requirements_gathered`, `quotation_sent` or `won`. The dashboard shows total/new/contacted/requirements/quotation/won/lost counts, qualification rate, won/all conversion and won/closed win rate. Open quoted amounts are summed separately for INR, USD, EUR and GBP; unquoted budgets are not turned into invented pipeline values. This is a record of quotes, not a revenue prediction.

## Persistence and privacy

New tables are additive: `administrators`, `opportunities`, and `developer_leads`. Existing account and catalog schemas and the `atlas_data` volume are preserved. The lead has indexed source/ opportunity relationships, status, email and timestamps. Source names and URLs come from the catalog, never from caller-controlled URLs.

Public submissions return only confirmation and a random deletion code. They do not return client email addresses, lead IDs, quotations, private notes or deletion hashes. All lead listing, detail, statistics, editing, deletion and CSV routes enforce administrator authorization on the server. The HTML admin route is protected too.

Inputs have length/type bounds, plain-text validation, contact consent and phone/email checks. The UI escapes data. SameSite/HttpOnly session cookies, Origin/Fetch Metadata checks and JSON request bodies protect browser mutations from CSRF; API bodies are capped at 64 KiB. Public enquiry attempts are limited to five per connected client address per 15 minutes, opportunity matching to 20, and privacy deletion to 10; enquiries also have a honeypot. CSV exports protect against spreadsheet formula injection.

Opportunity drafts use an unguessable capability token; anyone possessing that token can view the draft. Only tokens are remembered in tab-scoped session storage. No public draft listing exists. Unlinked drafts older than 30 days are removed on the next matching request. Linked drafts remain for enquiry context. Self-deletion removes an associated draft if no other enquiry references it. Enquiry records remain until the client or administrator deletes them. The privacy page explains collection, retention and deletion.

## Optional email

SMTP is disabled unless `SMTP_HOST`, `SMTP_FROM` and `DEVELOPER_EMAIL` are configured. Set the optional environment variables in `.env` and recreate the service. The complete list is in `.env.example` and passed through by Compose:

- `SMTP_HOST`, `SMTP_PORT` (587 for STARTTLS; use 465 for implicit TLS).
- `SMTP_SSL` (`true` for implicit TLS; otherwise STARTTLS is required).
- `SMTP_USERNAME`, `SMTP_PASSWORD` if the server requires authentication.
- `SMTP_FROM`, `DEVELOPER_EMAIL`.
- `SMTP_CLIENT_CONFIRMATION=true` to also acknowledge the client.

The enquiry commits before notification delivery. Notifications run in a background task; SMTP failure is logged without client details or credentials and does not reject or remove the enquiry. Developer notifications point to the private dashboard rather than including full contact/business data.

## Files created

- `backend/admin.py`: protected server-side grant/revoke command.
- `backend/lead_schemas.py`: bounded input, consent, contact and quotation validation.
- `backend/leads.py`: opportunity/roadmap routes, guest enquiries, privacy deletion, admin CRUD, statistics and CSV.
- `backend/notifications.py`: optional SMTP delivery with failure isolation.
- `backend/opportunities.py`: catalog-based lexical ranking and structured MVP planning.
- `frontend/static/js/opportunities.js`: SaaS Builder, prefilled enquiry modal, lead dashboard and privacy UI.
- `frontend/static/css/opportunities.css`: theme-aware responsive feature styles.
- `tests/conftest.py`: shared isolated database/client and limiter reset fixtures.
- `tests/test_leads.py`: enquiry, privacy, authorization, ranking, roadmap and notification tests.
- `scripts/check_phase21_browser.py`: isolated Chromium journey and responsive regression checks.
- `scripts/check_phase21_docker.py`: real Docker restart/persistence check with disposable enquiry cleanup.
- `PHASE2_1.md`: this delivery/setup report.

## Files modified

- `backend/models.py`: additive administrator, opportunity and lead models.
- `backend/main.py`: routes, admin profile flag, request limits, CSRF checks and private caching policy.
- `frontend/templates/index.html`: navigation, feature assets, dialogs and contextual developer CTA.
- `frontend/static/js/app.js`: positioning, feature routes, guide/comparison CTAs and administrator navigation.
- `docker-compose.yml`, `.env.example`: optional SMTP settings.
- `tests/test_api.py`: moved common fixtures into `conftest.py`; original regression checks retained.
- `Readme.md`, `VALIDATION.md`: setup and validation documentation.

## Validation

- `node --check frontend/static/js/app.js` and `node --check frontend/static/js/opportunities.js`.
- `.venv/bin/python -m pytest -q`: 25 passing tests, including the existing catalog and account regressions. The existing Starlette/httpx adapter emits a deprecation warning.
- `.venv/bin/python scripts/check_phase21_browser.py`: passes the discovery → matching → reuse/gaps → roadmap download → guest enquiry → private administrator edit/export → privacy deletion journey, plus comparison/detail CTAs, saved apps, progress, search/filter/list behavior, all 12 themes and theme persistence. Widths: 1536, 1024, 768, 390 and 320 pixels. No page errors or page-wide horizontal overflow. It uses a temporary database and removes its QA server afterward.
- Docker rebuilt and started with the existing Compose project and volume. The pre-existing one account, one saved app, one preference, zero progress rows and all 216 catalog entries remain intact. The requested administrator role was added separately.
- `scripts/check_phase21_docker.py`: verifies a new enquiry and its opportunity survive a real container restart, the signing secret and original records remain unchanged, and admin endpoints still reject guests. Removes its own test enquiry and linked draft afterward.
- Visual QA screenshots and machine-readable browser results are under ignored `tmp/phase21/`; no real client details are used in them.

## Known limits

- Matching is deterministic lexical ranking over catalog metadata. It needs no external AI provider, and does not infer verified integrations, production readiness, commercial demand, implementation time or quotations. Match scores are relative relevance, not success percentages. Industry/audience become planning context; budget is context for discussion, not an affordability guarantee.
- Rate limits are in memory for the existing single-worker deployment and reset on restart. A multi-worker/multi-instance deployment needs shared limiting at the proxy or a shared store. Connected client addresses must be configured correctly behind trusted proxies.
- Opportunity history is per browser tab, not account-synchronized. Draft expiration is opportunistic, not a scheduled job.
- Background notifications have no durable retry queue. Real SMTP delivery has not been verified because SMTP is unconfigured; failure handling is tested.
- Privacy deletion removes active database records. Operators must apply their own backup retention policy; emailed notifications cannot be recalled.
- This updates the local Docker instance. No hosted Render deployment was performed. Upstream catalog projects were not executed or production-certified.
