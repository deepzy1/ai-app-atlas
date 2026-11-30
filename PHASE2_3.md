# Phase 2.3 — developer enquiry and conversion workflow

## Pre-implementation audit (30 November 2026)

Reviewed the backend modules, frontend shell, scripts and tests, database initialization,
Phase 2.1/2.2 delivery reports, deployment configuration and catalog serialization.
Graphify was used for navigation; the graph predates Phase 2.2, so current source is authoritative.

### Already implemented — extend these paths

- `backend/leads.py`: guest enquiry creation, catalog application and opportunity links,
  trusted source name/URL lookup, deletion receipts, lifecycle editing, search, pagination,
  CSV export with formula protection and database-derived metrics.
- `backend/lead_schemas.py`: bounded plain-text input, strict contact consent,
  contact validation, honeypot; `backend/main.py`: same-origin checks, body limits,
  no-store responses, CSP and protected `/admin/leads` shell.
- `backend/auth.py` and `backend/admin.py`: signed HTTP-only sessions, server-granted
  administrator role, revocable session versions. Administrative lead APIs check the role.
- `frontend/static/js/opportunities.js`: customer contact dialog, opportunity match
  prefilling, private CRM, notes, editable quote amount/currency and compose links.
- `backend/build_plans.py`: owner-scoped saved multi-project roadmaps with tasks,
  snapshots, revisions and progress. Guests can also preview opportunity outlines.
- Optional SMTP notifications commit the enquiry first and omit requirements from
  developer notifications. Email/WhatsApp links open external clients; no delivery proof exists.

### Partial functionality and gaps

- Selected catalog project/opportunity linkage exists; saved roadmap linkage and a
  submitted snapshot of all selected foundations are missing.
- Customer requirements, features, budget and timeline exist. Explicit scope,
  technology preferences, review outcome and missing-information checklist are absent.
- The six lifecycle states and private notes exist. Scheduled follow-ups,
  completion tracking and chronological communication/status/quote records are absent.
- Quote amount/currency exist. Quote scope, draft/sent/accepted/declined state,
  sent timestamp and change history are absent.
- Metrics are real queries, but qualification depends solely on lifecycle and
  quotation counts lose earlier sent quotes when leads advance. Pipeline needs an
  explicit definition and separate currency totals.
- Consent boolean exists; consent wording/version/time provenance is absent.
  New collection must not fabricate historical consent timestamps.
- Opportunity draft tokens survive in the tab. Unsubmitted contact form edits are
  lost when reopening the dialog; project selection changes only the source URL.
- Database startup uses `create_all`; it cannot add columns to an existing table.
  An idempotent, transactional SQLite upgrade is required before querying new columns.

## Implementation and acceptance

All acceptance checks pass. The final implementation, upgrade behavior and evidence
are recorded below; the pre-implementation findings above are retained for comparison.

## Delivered workflow

1. A visitor can enquire from a catalog project, an opportunity match or a guest
   outline. A signed-in roadmap owner can use **Discuss this build plan** to share
   its selected foundations, requirements and current roadmap snapshot.
2. The existing contact dialog prefills source context, features, scope, budget
   and technology when available. Customers can replace or extend every requirement.
   Changing projects updates generated fields without replacing custom edits.
3. Unsubmitted enquiry edits are retained in memory per account/source while the
   page stays open, including dialog close/reopen and SPA navigation. They are
   cleared after successful submission or sign-out. Reload clears contact drafts;
   this is explained in the dialog. Existing opportunity token drafts and saved
   account roadmaps continue to persist as before. Contact drafts are not added to
   browser persistent storage.
4. Submission validates project membership and verifies roadmap ownership on the
   server. All selected foundations and the current roadmap are captured privately.
   A guessed roadmap ID grants no access. The public response remains only the
   acknowledgement and private deletion receipt, without contact or CRM fields.
5. Administrators review the six qualification fields: business requirements,
   scope, budget, timeline, technology preferences and required features. A
   checklist identifies missing/undecided details. Outcomes are `needs_review`,
   `qualified` and `not_fit`, with private qualification notes. Field completeness
   is separate from the developer's judgement. Advancing a lead to requirements
   gathered, quotation sent or won retains the existing automatic qualification
   behavior unless the developer explicitly selects a different outcome.
6. The existing lifecycle, contact editor and private notes are extended with
   draft/sent/accepted/declined quote states, quote scope/terms, revision checks,
   scheduled follow-ups, completion/reopening and chronological private activity.
   Quote revisions retain previous/current amounts, currencies, terms and states
   in the activity history. One current quote is maintained per enquiry.
7. Email and international WhatsApp compose links remain available. Clicking them
   records `compose_opened`, never a send or lifecycle advancement. Developers
   can separately record sent/received communications, explicitly labelled as
   developer reported. These records are not provider delivery receipts.
8. Existing search and CSV export now also filter by qualification and pending/
   overdue follow-ups. Search includes scope, technology and required features.
   Main-form edits survive communication/follow-up refreshes. Stale CRM saves
   return 409 and keep the unsaved form for the developer to copy or review.

## Database changes

No new runtime dependencies or third-party services. SQLite remains the store.

- `developer_leads`: additive `project_scope`, `technology_preferences`,
  `build_plan_id` (nullable FK), `build_plan_snapshot` (JSON), `selected_projects`
  (JSON), `consent_at`, `consent_version`, `consent_text`,
  `qualification_status`, `qualification_notes`, `quote_status`,
  `quote_description`, `quote_sent_at`, `quote_was_sent` and `revision`.
- `lead_activities`: lead FK, optional actor FK, kind, channel, outcome, summary,
  JSON change details and creation time. Supports submission, CRM changes,
  quotation history, communication and follow-up events.
- `lead_follow_ups`: lead FK, next-action summary, timezone-normalized due time,
  completion time and creation time; indexed by lead and due time.
- `backend/migrations.py` runs after `create_all` at startup. Its explicit
  `BEGIN IMMEDIATE` transaction serializes column upgrades and backfills. Repeated
  execution is safe; an interrupted upgrade rolls back added columns/backfills.
- Existing leads, notes, amounts, deletion hashes, users, sessions, opportunity
  drafts and saved plans are preserved. Legacy qualification is backfilled from
  the existing lifecycle. Legacy `quotation_sent` establishes the known sent
  flag, but receives no invented sent timestamp. Legacy consent keeps its boolean
  and `phase21-legacy` provenance with no fabricated wording or acceptance time.
- Enquiry deletion cascades to activity/follow-up rows. Deleting an enquiry may
  remove its unshared source opportunity as before; the owner's saved roadmap
  remains. Plan deletion uses `SET NULL` for the lead link and leaves its submitted
  snapshot intact.

Startup performs this migration against the configured database when the updated
application is restarted. The acceptance runs upgraded disposable databases;
no running Docker volume, live customer database, signing secret or hosted service
was modified. Preserve existing storage and configuration when rebuilding.

## APIs added

All require the existing signed-in administrator role, and inherit body limits,
same-origin checks, output escaping in the frontend and no-store API responses.

- `POST /api/admin/leads/{lead_id}/communications`: record an email, WhatsApp,
  phone, meeting or internal interaction. Outcomes: `compose_opened`, `sent`,
  `received`, `note`; compose events are limited to email/WhatsApp.
- `POST /api/admin/leads/{lead_id}/follow-ups`: schedule a bounded summary and
  timezone-aware `due_at`. Naive or invalid timestamps are rejected.
- `PATCH /api/admin/leads/{lead_id}/follow-ups/{follow_up_id}`: strictly boolean
  `completed`; the follow-up must belong to that enquiry. Reopening is supported.

## APIs modified

- `POST /api/leads`: optional owner-verified `build_plan_id`, customer scope and
  technology preferences; trusted project/plan context and consent provenance
  stored server-side. Customer-supplied internal/context fields remain forbidden.
- `GET /api/admin/leads`: qualification information and new
  `qualification_status` / `follow_up=pending|overdue` filters.
- `GET /api/admin/leads/{lead_id}`: submitted context, qualification, consent,
  activity history and follow-ups. No public equivalent was added.
- `PATCH /api/admin/leads/{lead_id}`: scope, technology, qualification, quote
  state/terms and optional `expected_revision`. The browser sends its revision;
  older API callers remain compatible. Stale revisions return 409. Sent/accepted
  quotes require an amount; incompatible simultaneous quote/lifecycle edits
  return 422. Quote-state changes synchronize the lifecycle when its selection
  is unchanged: sent → quotation_sent, accepted → won, declined → lost.
- `GET /api/admin/leads/stats`: independent qualification and historical quote-sent
  counts, overdue follow-up count, defined pipeline states and existing rates.
- `GET /api/admin/leads/export`: new fields and matching qualification/follow-up
  filters; formula protection, administrator access and no-store remain enforced.
- Existing customer/admin deletion APIs now cascade to the two new child tables
  through foreign keys. Existing paths and public submission response remain intact.

## Analytics definitions

Every metric is computed from the current database; no seeded display totals.

- Total enquiries: number of retained lead records.
- New/won/lost: records currently in each lifecycle state.
- Qualified: records currently reviewed as `qualified`, independently of lifecycle.
- Quotations sent: number of enquiries with `quote_was_sent`; an enquiry is counted
  once even if the quote is revised. This survives later state changes and includes
  the reliable legacy quotation-sent state. It is a recorded business event, not
  provider-verified delivery. Unknown historical events are not inferred.
- Qualification rate: qualified / total × 100.
- Conversion rate: won / total × 100.
- Closed win rate: won / (won + lost) × 100.
- Open quote pipeline: current amounts of draft/sent quotes on leads outside
  won/lost, summed separately by currency. Accepted/declined quotes are excluded.
  Drafts are included intentionally and the dashboard explains this definition.
- Overdue follow-ups: incomplete follow-up records with due time at/before now.
- Empty denominators produce zero, and absent pipeline currencies are omitted.

## Files added

- `backend/migrations.py` — transactional, additive SQLite upgrade.
- `frontend/static/js/crm.js` — qualification/quote controls, follow-up forms,
  communication logging, submitted context and private history.
- `tests/test_crm.py` — 20 additional acceptance cases including parametrizations.
- `scripts/check_phase23_browser.py` — isolated end-to-end browser/restart checks.
- `PHASE2_3.md` — pre-implementation audit and delivery/acceptance report.

## Files modified

- `backend/models.py` — additive lead fields and activity/follow-up models.
- `backend/lead_schemas.py` — bounded customer/administrator contracts and consent constants.
- `backend/leads.py` — owner checks, snapshots, CRM operations, metrics and filters.
- `backend/main.py` — startup upgrade invocation.
- `frontend/static/js/opportunities.js` — source-aware dialog, memory drafts,
  existing CRM integration, filters, privacy notice and revision-aware saves.
- `frontend/static/js/build-plans.js` — saved-roadmap enquiry action.
- `frontend/static/js/app.js` — clear private dialog/draft state on sign-out.
- `frontend/static/css/opportunities.css` — themed responsive CRM controls and history.
- `frontend/templates/index.html` — load the CRM extension.
- `Readme.md` — workflow, activation and validation instructions.
- `VALIDATION.md` — current acceptance evidence.

## Acceptance results (30 November 2026)

- `.venv/bin/python -m pytest -q`: **76 passed**, comprising all 56 existing cases
  and 20 Phase 2.3 cases. Covers customer submissions, custom requirements,
  consent provenance, owner-only plan linkage, private snapshots, source membership,
  internal-field rejection, qualification, quote validation/transitions/history,
  stale edits, communications, follow-ups, parent isolation, search/filter/export,
  exact multi-currency metrics, empty denominators and deletion cascades.
- The legacy database test performs a real file-backed SQLite upgrade, injects
  a mid-migration failure to prove rollback, then reruns twice. Existing lead
  notes/amounts/consent, users/passwords/session versions, drafts and plans survive.
- `scripts/check_phase23_browser.py`: **passed**. Exercises idea → multi-project
  roadmap → registration → prefilled enquiry → restored draft/custom requirements
  → fresh consent → private developer review → qualification → draft/sent/accepted
  quotation → won conversion. Also verifies follow-up schedule/complete/reopen,
  communication history, email/WhatsApp compose semantics, retained unsaved CRM
  edits, filters/CSV, stale form rejection, exact analytics, actual server restart,
  customer privacy deletion and preservation of the owner's roadmap.
- `scripts/check_phase21_browser.py`: **passed**, retaining discovery/matching,
  guest outlines/downloads/enquiries, CLI administrator grants, private CRM,
  qualification metrics/export, saved apps/comparison/progress, privacy and logout.
- `scripts/check_phase22_browser.py`: **passed**, retaining multi-project generation,
  eight milestones/28 tasks, editing, progress, history, two-tab conflicts,
  completion and restart persistence.
- All three browser suites check 1536, 1024, 768, 390 and 320px and all 12 themes.
  No JavaScript page errors or page-wide overflow. Phase 2.3 also checks customer
  and developer dialog overflow. Desktop/mobile screenshots were visually reviewed.
- `node --check` for all four modified/new application scripts, Python compilation,
  and `git diff --check`: **passed**.

The in-app browser execution tool is not exposed in this session. Browser evidence
uses the repository's established Playwright/Chromium scripts. TestClient stalls
inside this sandbox, so successful API/browser runs used approved execution
outside that restriction, with disposable databases and local-only servers.
WhatsApp destinations were intercepted, and no real customer messages were sent.
Evidence is in ignored `tmp/phase23/`, `tmp/phase21/` and `tmp/phase22/`.

## Remaining limits

- No known blocking acceptance issues. Phase 2.3 is complete in source and local QA.
- Running Docker/hosted deployments were not rebuilt or published. Restart/rebuild
  the existing application with its current database volume and signing secret to
  activate the updated code and startup migration.
- Real SMTP delivery remains unconfigured/unverified. Existing notification failure
  isolation is tested. Compose links and manually entered communication/quote
  states cannot prove external delivery; the UI makes this distinction explicit.
- Follow-ups are persisted CRM reminders, not background email/WhatsApp dispatches.
- One current quotation is tracked per enquiry, with revision history in activities;
  this is not invoicing, payment processing or multiple simultaneous offers.
- Unsubmitted contact drafts intentionally last only for the current page session.
  Existing persisted opportunity drafts and saved plans retain their prior behavior.
- The existing in-memory limiter remains intended for a single worker. No shared
  multi-worker limiter or external communication provider was introduced.
- The pre-existing Starlette/httpx adapter deprecation warning remains; tests pass.
