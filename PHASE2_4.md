# Phase 2.4 — final testing and production preparation

Date: 30 November 2026. **Local implementation and QA completed; Oracle deployment
and public HTTPS acceptance remain pending. Phase 2.4 is not complete.**

No Oracle resources were created or upgraded. No existing local customer database,
running application container, persistent volume or signing secret was changed.
All mutation tests used temporary databases or uniquely named disposable Docker
volumes. There is no new public Oracle URL to report, and the existing tenancy's
resource/billing state is unknown without account access.

## Audit before changes

Inspected the backend modules, frontend shell/scripts/styles, catalog data and
import report, models and migration, auth/admin/notification code, Docker files,
environment examples, repository ignore rules, tests and existing browser scripts.
The working tree was clean at entry. Graphify supplied navigation using existing
vocabulary (`main`, `auth`, `database`, `user`, `cookie`, `rate`, `lead`, `catalog`,
`health`, `docker`, `schema`). Its graph predates the saved-roadmap and CRM phases;
the current source and executable tests were used for conclusions.

- Backend entry: `backend.main:app`, FastAPI under one Uvicorn worker. Lifespan
  creates missing tables, runs the additive SQLite upgrade, then refreshes catalog
  metadata while retaining user/CRM records.
- Frontend entry: `frontend/templates/index.html`, with `app.js`, `theme.js`,
  `opportunities.js`, `build-plans.js` and `crm.js`; local CSS and Lucide assets.
  Existing vanilla JavaScript design, behavior and 12 themes are preserved.
- Public HTML routes: `/`, `/explore`, `/apps/{slug}`, `/learning-paths`, `/compare`,
  `/saved`, `/login`, `/register`, `/dashboard`, `/saas-builder`, `/privacy`,
  `/build-plans`, `/build-plans/{plan_id}`. `/admin/leads` requires admin auth.
  A public shell does not grant access to its protected data APIs.
- Public APIs: `/api/health`, `/api/categories`, `/api/apps`, `/api/search`,
  `/api/apps/{slug}`, `/api/catalog-report`, registration/login, opportunity
  creation and capability-token retrieval/guest outline, enquiry submission and
  receipt-based deletion. No public lead lookup exposes numeric lead IDs.
- Signed-in APIs: profile/logout, saved apps, learning progress, theme preference,
  roadmap generation/history/retrieval/editing/task changes. Plans are owner-scoped;
  edits use revision checks. Roadmap-linked enquiries verify ownership.
- Admin APIs: lead listing/detail/edit/delete, qualification, stats, CSV export,
  communications and follow-ups. Authorization queries the server-only admin table.
  Role grants/revokes use `python -m backend.admin`, invalidate sessions and require
  server access. Registration cannot grant administrator privileges.
- Auth: Argon2 password hashes and expiring HS256 JWT sessions in HTTP-only,
  SameSite=Lax cookies, with per-user revocation versions. Production requires
  secure cookies and an explicit signing secret. No hardcoded production secret
  was found; development's existing file fallback remains development-only.
- Database: `users`, `categories`, `applications`, `saved_apps`, `user_progress`,
  `user_preferences`, `administrators`, `opportunities`, `developer_leads`,
  `lead_activities`, `lead_follow_ups`, `saas_build_plans`, `build_plan_tasks`.
  SQLite foreign keys, WAL mode and a 30-second connection timeout are enabled.
  Existing legacy upgrade tests verify preserved records and rollback/repeated runs.
- External runtime dependency: optional TLS SMTP only. Recommendation/build-plan
  engines operate locally against catalog evidence. GitHub source links, email and
  WhatsApp compose links do not execute or certify upstream projects or delivery.
- Existing local Docker app: `llm_apps-atlas-1`, public port 8000,
  volume `llm_apps_atlas_data` mounted at `/var/data`. Read-only inspection only.
  OCI CLI/configuration was absent; no cloud API inventory was performed.

No genuine SQLite limitation was identified for this single-host workload. It
remains the database. Scaling to multiple independent hosts/workers would need a
separate review of storage, locking and shared rate limits.

## Bugs fixed and security changes

1. Authentication rate-limit buckets were modified by synchronous request threads
   without a lock. Bucket checks/appends/cleanup now share a lock, and 429 includes
   `Retry-After`. Existing limits remain 20 auth attempts/minute/address, 5 enquiries
   per 15 minutes, 10 deletion attempts per 15 minutes and 20 opportunity/roadmap
   generations per 15 minutes, with separate scopes for those operations.
2. Early CSRF/body-size rejections bypassed normal security/no-store headers. All
   guarded responses now receive them; malformed Origin values return a safe 403.
   Production mutations require the configured exact HTTPS browser origin. No
   permissive CORS middleware or wildcard credential origin was introduced.
3. Validation responses echoed raw submitted input. Errors now retain field
   locations/types/messages while omitting raw inputs and exception contexts.
4. Production now refuses missing/short secrets, insecure cookies, wildcard/missing
   host configuration, non-HTTPS public origins and ephemeral/relative databases.
   TrustedHost validates request hosts; public API docs/OpenAPI are disabled.
5. Referrer policy is `no-referrer` to protect capability-bearing URLs. CSP, frame
   protection, MIME sniff protection, permissions restrictions, HSTS in production,
   and no-store for API/admin responses are set. Logout expires the cookie with
   matching secure/HTTP-only/SameSite attributes.
6. Production logs use route templates and status codes. Raw Uvicorn access logs
   are disabled, validation bodies are not logged, and unexpected request failures
   return a generic 500 without logging customer data or SQL. Nginx access logs
   omit URLs, query strings and customer identifiers. Docker logs have size limits.
7. Production runs as non-root UID 1000, with read-only root, writable persistent
   volume, temporary `/tmp`, no Linux capabilities, resource limits, restart policy,
   health checks and loopback binding. `no-new-privileges` is configured for Oracle.
8. Nginx terminates HTTPS, rejects unknown hosts, limits auth/general request rates,
   caps bodies at 64 KB, and overwrites client forwarding headers. Uvicorn trusts
   only the configured private bridge gateway. Plain HTTP redirects after setup.
9. Git/Docker ignore patterns now exclude production env files, private keys,
   backups and generated config; Docker also excludes development's secret file.
   `requirements.lock` pins all 21 resolved production packages. The image installs
   that lock. `pytest.ini` restricts collection to application tests so temporary
   downloaded audit-tool tests are not collected as project tests.

No working application feature was rewritten, and no new product feature was added.

## Functional testing report

The baseline suite passed **76 tests** before changes. The final application suite
passes **87 tests**, adding 11 production/security/backup cases. Existing
Starlette/httpx adapter deprecation warning: one; no application test failures.

1. Catalog/discovery: all 216 active catalog records, all detail APIs, shell/static
   routes, summaries and source metadata pass existing API coverage and browser use.
2. Categories/filtering: API category counts, technology/difficulty filters,
   pagination/validation and browser filter/list view pass.
3. Search: API search and browser navigation/results/filter combination pass.
4. Saved applications: authenticated save/unsave, account isolation, reload and
   real production-container restart/recreation/restore persistence pass.
5. Comparison: add/remove/compare and project enquiry CTAs pass browser checks.
6. Learning paths: three curated paths contain nine guides; Chromium visits every
   guide and verifies its setup section. Learning progress and persisted completion
   pass API and Docker checks.
7. SaaS opportunities: real catalog-grounded matching, preference filtering,
   empty/invalid cases, capability retrieval and scoped rate limits pass.
8. Recommendations: source-specific reuse/gap/context output and ranking regressions
   pass existing tests. Relative relevance remains explicitly distinct from a
   probability or proof of production readiness.
9. Build generation: guest outline/download and authenticated multi-project,
   eight-milestone/28-task saved plan generation pass browser/API checks.
10. Plan persistence/editing: overview/milestone/task edits, all task states,
    progress aggregation, history, two-tab conflicts, parent/owner isolation,
    reload, server restart, Docker recreation and restored-app use pass.
11. Enquiries: guest, source-prefilled and owner-verified saved-roadmap submissions,
    retained custom input, fresh consent, private snapshots, validation/honeypot
    and stored records pass. Optional SMTP failure isolation is tested with mocks.
12. CRM: guest/member/admin access boundaries, private detail/notes, search,
    filters, CSV formula protection and accurate database-derived metrics pass.
13. Qualification/status: missing-information checklist, review outcomes,
    lifecycle transitions, stale revisions and empty analytics pass.
14. Quotes: bounded amounts/currencies, draft/sent/accepted/declined transitions,
    status synchronization, history and independent currency totals pass.
15. Communication: email/WhatsApp compose links and private activity/follow-up
    schedule/complete/reopen pass. Browser QA intercepts WhatsApp; no real message
    was sent. Compose-open and developer-reported send remain distinct events.
16. Privacy: no public contact/CRM lookup, owner isolation, receipt deletion,
    cascading child deletion, invalid/reused receipt rejection, and preservation
    of the owner's roadmap pass.

All three browser suites pass at 1536, 1024, 768, 390 and 320 px, covering all
12 themes, with zero page errors or page-wide horizontal overflow. Phase 2.3 also
checks customer/CRM dialog overflow. Current mobile CRM and desktop enquiry
screenshots were visually inspected. Actual API-server restart is exercised by the
saved-plan and CRM browser suites.

## Production and recovery verification

`scripts/check_phase24_docker.py` uses a unique Compose project/volume and local
Nginx TLS proxy. It validates the built production image, not just a TestClient:

- All important public page shells and APIs load; 216 applications are present.
- Unknown hosts fail, production docs are absent, secure cookies work over HTTPS,
  guests and ordinary users cannot access admin data, cross-origin mutations fail,
  oversized bodies fail and rate limiting returns 429.
- User/theme/saved app/progress/roadmap/session survive actual container restart
  and forced recreation with the same external volume/signing secret.
- An online WAL snapshot containing account, catalog, opportunity, roadmap and
  enquiry records is restored; every dumped table/row matches the snapshot.
- The production service is stopped, its database/sidecars preserved, the snapshot
  restored into its mounted volume, and the actual app restarted. Its original
  cookie, saved app, theme, roadmap and enquiry-deletion workflow work after recovery.
- App and Nginx logs are accessible and checked for absence of tested passwords,
  emails, requirements and opportunity/deletion tokens.
- Unit cases separately verify WAL inclusion, mode-600 snapshots, no overwrite,
  missing/corrupt sources and broken foreign-key rejection.

Local TLS uses a dedicated self-signed test CA and hostname validation. It proves
TLS proxy/session behavior, **not** a publicly trusted Let's Encrypt certificate.

This host's snap Docker rejects `no-new-privileges` before executing even Python;
isolated probes confirmed non-root/read-only/capability restrictions work separately.
The passing local run explicitly uses `--snap-compat` to omit only that option.
Production retains it; full unmodified execution must be checked on Oracle. The
optional init shim was omitted because this runtime also rejected it; Uvicorn is
executed as PID 1 and handles termination directly.

Dependency review: pip-audit 2.10.1 reports **zero known vulnerabilities for all
21 locked production packages**, checked 30 November 2026. Evidence is in
`deploy/dependency-audit.json`. ARM64 CPython 3.12 wheel resolution/download passes
for all 21 packages using modern/legacy manylinux tags. This is a packaging check,
not actual ARM64 execution. OS/base-image vulnerability scanning is not included;
rebuild with current base updates and review advisories before deployment.

## Commands and evidence

```bash
.venv/bin/python -m pytest -q
.venv/bin/python scripts/check_phase21_browser.py
.venv/bin/python scripts/check_phase22_browser.py
.venv/bin/python scripts/check_phase23_browser.py
.venv/bin/python scripts/check_phase24_docker.py
```

On this machine the last command uses:

```bash
.venv/bin/python scripts/check_phase24_docker.py \
  --docker /snap/docker/current/bin/docker \
  --compose /snap/docker/current/usr/libexec/docker/cli-plugins/docker-compose --snap-compat
```

API/browser/Docker tests needed approved execution outside sandbox restrictions;
the initial sandbox TestClient run stalled and was interrupted, not counted as a
pass. Python compilation, four application JS syntax checks, shell syntax,
template rendering/invalid domain rejection, `pip check` and `git diff --check` pass.
Temporary evidence is in ignored `tmp/phase21`, `tmp/phase22`, `tmp/phase23` and
`tmp/phase24`; dependency evidence and lock are tracked deliverables.

Re-audit dependencies with an installed `pip-audit`:

```bash
pip-audit --disable-pip --no-deps -r requirements.lock --format json --output dependency-audit-new.json
```

The explicit pinned-package pass verifies all 21 entries; dependency resolution
and ARM64 wheel checks are separate. The first resolver-based advisory output
listed only 19 entries, so it was followed by this complete explicit-lock scan.
The audit tool was installed into ignored `tmp/phase24-audit-tools`, outside the
application dependencies. No vulnerability scanner was added to the runtime image.

## Files changed

Modified: `.dockerignore`, `.gitignore`, `Dockerfile`, `docker-compose.yml`,
`backend/auth.py`, `backend/main.py`, `scripts/check_phase21_browser.py`,
`Readme.md`, `VALIDATION.md`.

Added: `backend/settings.py`, `tests/test_production.py`, `pytest.ini`,
`requirements.lock`, `.env.production.example`, `docker-compose.production.yml`,
`scripts/sqlite_backup.py`, `scripts/production.sh`, `scripts/backup-production.sh`,
`scripts/render_nginx.py`, `scripts/setup-ubuntu.sh`, `scripts/oci-preflight.sh`,
`scripts/check_phase24_docker.py`, `deploy/nginx/http.conf`,
`deploy/nginx/https.conf`, `deploy/nginx/proxy.conf`, `deploy/reload-nginx.sh`,
`deploy/systemd/atlas-backup.service`, `deploy/systemd/atlas-backup.timer`,
`deploy/dependency-audit.json`, and the six Phase 2.4 documents including this report.

## Deployment, backup and remaining acceptance

Target: one Always Free eligible Ubuntu A1 ARM64 VM, **at most 2 OCPUs / 12 GB
remaining allowance**, a default 50 GB boot disk within tenancy storage limits,
Nginx → loopback Docker → SQLite external volume. Actual allocation: **none made**.
Public Oracle URL: **not available**. Current quotas: **not checked without access**.

Use `DEPLOYMENT.md` for exact installation/build/DNS/HTTPS/admin commands,
`ENVIRONMENT_VARIABLES.md` for values, `BACKUP_RESTORE.md` for consistent migration,
daily snapshots/offline restoration, and `ORACLE_CLOUD_SETUP.md` for the required
Console/SSH/DNS handoff. Retain the existing volume/signing secret and take a final
consistent snapshot after stopping old writes before cutover. Scheduled backups
are private local files; arrange encrypted off-host storage separately.

Remaining: review live tenancy quotas/costs and existing resources; provision/reuse
the eligible VM; transfer real data and secret; build/run on ARM64 with all security
flags; configure controlled DNS and real public HTTPS; test certificate renewal,
backup timer, public workflows and VM reboot; and verify no unintended paid resources
in the actual account. Optional live SMTP remains unconfigured/unverified.

Single-worker rate limits reset on process restart; Nginx provides another local
layer, not distributed abuse protection. Backup snapshots retain deleted records
until retention expires; replay deletion records before reopening an older restore.
No application-layer SQLite encryption, load balancing or external monitoring was
added. These limits and live checks are explicit in `PRODUCTION_CHECKLIST.md`.
