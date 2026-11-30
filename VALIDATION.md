# Validation - November 29, 2026

The implementation was built and checked locally. No external deployment was performed.

- Catalog: complete, non-truncated GitHub tree at `e1b69da564c5721a1baffade073ebad43c7a2403`; 225 project README files retrieved without download errors; 216 catalog entries including course examples and standalone scripts. Six entries have missing or empty README content. Two index links point to external repositories and are recorded separately in `data/catalog/import-report.json`.
- API integration: all four test groups pass, including requests to every catalog API detail route and HTML detail URL, all category counts, search, combined filters, pagination, input validation, password hashing, JWT invalidation, duplicate registration, saved-app idempotency, account isolation, progress, all 12 preferences, and origin validation behind HTTPS proxies.
- Browser: Chromium passes registration, search, Ctrl K, filtering, list view, comparison, saving, detail guides, completion tracking, all themes, persisted preferences, logout, and mobile navigation. No JavaScript page errors. Layouts checked at 1586, 1024, 768, 390, and 320 pixels with no page-wide horizontal overflow.
- Containers: a Docker build from an initially uncached Python base image succeeded. An isolated Compose instance on port 8001 started successfully. A real container restart preserved the user, password hash, saved app, progress, theme, and existing JWT session. The disposable test account was removed afterward.
- PDF: `output/pdf/egudie.pdf` contains six pages. All pages were rendered to PNG and visually reviewed. Page numbering and extracted text were checked. The guide includes actual desktop and mobile screenshots.
- Knowledge graph: `graphify update .` regenerated the project graph without LLM calls.

The tests verify the directory application, not the runtime behavior of the upstream AI projects. Setup blocks are source excerpts; source applications were not executed. Difficulty, learning sequences, and SaaS prompts are editorial suggestions. Render configuration is supplied; deployment to Render has not been tested. The upstream Starlette test client emits a deprecation warning about its httpx adapter; tests pass.


## Phase 2.1 — SaaS opportunities and developer enquiries

- The API suite now has 25 passing tests, covering guest submissions, strict consent/field validation, honeypot/rate limits, oversized bodies, cross-origin rejection, persistence, privacy deletion, guest/regular-user administrator rejection, all lead statuses, private notes, quotations, filtering, formula-safe CSV exports, catalog-grounded ranking, roadmap context and SMTP failure isolation. Existing catalog and account tests remain.
- The new isolated browser check in `scripts/check_phase21_browser.py` passes the full public-to-private enquiry journey and existing discovery regressions. It checks all 12 themes and layouts at 1536, 1024, 768, 390 and 320 pixels with no JavaScript page errors or page-wide overflow. Screenshots and results: `tmp/phase21/`.
- Docker is rebuilt with the existing Compose project and SQLite volume. Original user/saved/preference/progress/catalog counts are preserved. `scripts/check_phase21_docker.py` checks enquiry/opportunity persistence across a real restart and cleans up its own records.
- The owner-selected existing account has administrator access through the server-only grant command. No public administrator setup endpoint exists.
- Real SMTP delivery remains unconfigured/unverified. Notifications are optional, and failure cannot roll back the saved enquiry. In-memory rate limits target the existing single-worker setup. Matching is lexical and source-grounded; upstream applications are not tested or certified by this work. Hosted Render deployment was not performed.

See `PHASE2_1.md` for the full file manifest, setup and known limitations.


## Phase 2.2 — SaaS build plans (November 30, 2026)

- Full API/regression suite: **56 passed**, including the original 25 cases and 31 Phase 2.2 cases. Verifies catalog-grounded multi-project generation, bounded input/output contracts, persistence, task/overview/milestone editing, every task status, progress through 100%, optimistic revision conflicts, authentication, ownership, task-parent isolation, history pagination, retained snapshots after opportunity expiry, legacy SQLite upgrade preservation, CSRF and generation rate limits.
- `scripts/check_phase22_browser.py`: **passed**, including idea → selected foundations → registration continuation → generation → editing/status updates → history/resume → 100% completion. Two tabs verify stale-edit rejection. A real local API server restart preserves plans, tasks and authentication. All 12 themes and widths 1536, 1024, 768, 390 and 320px pass with no page errors or page-wide overflow. Roadmap and mobile editor screenshots were visually reviewed. Evidence: `tmp/phase22/`.
- `scripts/check_phase21_browser.py`: **passed** again; existing discovery, matching, guest roadmap/download, enquiry/admin/privacy, saved apps, comparison, progress, search/filter/list and responsive/theme flows remain operational.
- JavaScript syntax checks and `git diff --check` pass. No dependencies added. Tests use disposable SQLite databases and temporary local servers; real application data is untouched.
- TestClient startup stalls inside this sandbox; successful API/browser checks used approved execution outside it. The pre-existing Starlette/httpx deprecation warning remains. Running Docker and hosted deployments were not updated in this phase.

All Phase 2.2 acceptance criteria pass. See `PHASE2_2.md` for endpoints, database details, the file manifest and remaining limitations.


## Phase 2.3 — enquiry and conversion system (November 30, 2026)

- Full API/regression suite: **76 passed** (56 existing + 20 Phase 2.3 cases). Covers owner-verified roadmap enquiry linkage, snapshots and custom requirements, strict consent and server-field protection, qualification, quotations/status updates, stale revisions, communication records, follow-ups/parent isolation, filters/CSV, exact multi-currency analytics and zero denominators, authorization and privacy deletion cascades.
- A real legacy SQLite upgrade preserves enquiries/private notes/amounts/consent, user/password/session records, opportunity drafts and saved plans. An injected mid-upgrade error rolls back schema changes; repeated successful upgrades are safe. Legacy consent and sent-quote timestamps are not fabricated.
- `scripts/check_phase23_browser.py`: **passed** for the complete idea → saved multi-project roadmap → enquiry → developer qualification → quotation → won workflow. Includes memory-draft restoration, custom edits, fresh consent, private records, email/WhatsApp compose logging without delivery claims, manually reported communications, follow-up completion/reopening, stale edit rejection, filter/export, exact conversion metrics, actual API-server restart and customer deletion while preserving the owner's roadmap.
- `scripts/check_phase21_browser.py` and `scripts/check_phase22_browser.py`: **passed** again. Existing discovery/account/enquiry/privacy and roadmap generation/editing/history/progress flows remain operational.
- All 12 themes and widths 1536, 1024, 768, 390 and 320px pass, with no page errors or page-wide overflow. Customer and CRM dialogs also have no internal horizontal overflow. Desktop/mobile enquiry, qualification and follow-up views were visually reviewed. Evidence: ignored `tmp/phase23/`, `tmp/phase21/` and `tmp/phase22/`.
- JavaScript syntax checks, Python compilation and `git diff --check` pass. No dependencies added. All tests used disposable databases and local servers; existing customer data, Docker volumes and signing secrets were untouched.
- Successful API/browser runs used approved execution outside the sandbox's TestClient restriction. Browser tools were unavailable in-session, so the established Playwright/Chromium scripts supplied browser QA. WhatsApp navigation was intercepted; no real customer messages were sent. Real SMTP delivery remains unverified, as does hosted deployment. The existing Starlette/httpx deprecation warning remains.

All Phase 2.3 acceptance criteria pass. See `PHASE2_3.md` for the pre-implementation audit, complete file/schema/API inventory, analytics definitions and operational limits. Restart/rebuild the existing app to activate the code and startup migration.

## Phase 2.4 — local production preparation (November 30, 2026)

- Application regression suite: **87 passed**, including 11 production configuration,
  private error/header, WAL backup and restoration cases. One existing Starlette/httpx
  adapter deprecation warning remains.
- All three existing Chromium suites pass across five viewport widths and 12 themes.
  Phase 2.1 now also visits all nine guide links in the three learning paths.
- Isolated production Docker test passes: 216 applications, non-root/read-only
  execution, private port binding, HTTPS via a local test CA, HTTP redirection,
  secure sessions, protected admin, enquiry deletion, rate limits, container
  restart/recreation, full-row backup comparison and booting the restored application.
- The snap Docker host rejects `no-new-privileges` before executing Python. The
  isolated run uses explicit `--snap-compat` to omit only that option; production
  retains it and needs verification on Oracle's official Docker installation.
- Public Oracle deployment, actual ARM64 execution, Let's Encrypt renewal and VM
  reboot are pending external access. No cloud resource was created or upgraded;
  existing tenancy billing state is unknown. Current local app data remains untouched.
- Full audit, precise commands, dependency evidence, file manifest and limitations
  are in `PHASE2_4.md`; `PRODUCTION_CHECKLIST.md` keeps remote acceptance open.
