# AI App Atlas — Phase 2.2 delivery

Implemented and verified November 30, 2026. All Phase 2.2 acceptance criteria pass in the existing FastAPI, SQLAlchemy, SQLite and HTML/CSS/vanilla JavaScript application. No dependencies were added.

## Use the generator

1. Open `/saas-builder`, describe a business workflow and run **Find My Matches**.
2. Select one or more recommended foundations in **Build an actionable roadmap**. Select up to the six recommendations supplied by Phase 2.1.
3. Choose **Generate & save roadmap**. Guests are directed through sign-in or registration and return to their selected opportunity before generation. A single recommendation also offers **Create interactive roadmap**.
4. Work through architecture, database, backend, frontend, AI integration, security, testing and deployment milestones. Each milestone has dependencies, acceptance criteria, tasks and progress.
5. Set tasks to To do, In progress, Blocked or Done. Edit task title, description, priority and estimated effort. Edit the roadmap overview and milestone titles/descriptions. Changes are persisted immediately after saving.
6. Open **My build plans** or `/build-plans` to resume account-owned roadmaps, ordered by latest update. Download a complete JSON snapshot when useful.

The existing Phase 2.1 guest matching, MVP outline, text download, developer enquiries and administrator workflows remain operational.

## Engine and task breakdown

The deterministic engine consumes the persisted Phase 2.1 business idea, preferences and selected recommendation snapshots. It reuses the existing source-review roadmap and requirement vocabulary instead of implementing another matcher or provider layer. Generated tasks reference selected source URLs/revisions, candidate reusable capabilities, integration mentions, customizations and gaps. Audience, industry, stack, complexity and budget context shape the planning instructions.

Pydantic validates the eight unique milestones, ordered dependencies, task fields, allowed statuses/priorities and finite effort bounds before persistence. Generation and detail/update API responses have validated response contracts. Plan/task mutations accept only bounded plain-text fields, reject explicit nulls and unknown fields, and require a current `expected_revision`.

Effort is expressed in hours, editable from 0.5 to 160 per task. It is a planning assumption, not a quotation, source-derived benchmark or promised completion date. Total/remaining effort and task/milestone/roadmap progress are derived from the task rows. All-done tasks produce 100% completion; blocked tasks are surfaced explicitly. There is no second mutable copy of tasks in roadmap JSON.

## Database changes

The existing startup `Base.metadata.create_all(engine)` safely creates two additive tables. Existing tables and columns are unchanged. Restart the application with the updated source to initialize them; no destructive migration or data reset is required.

- `saas_build_plans`: indexed owner, optional source opportunity, title, summary, idea, preferences, selected-project snapshots, versioned milestone metadata, optimistic revision, indexed timestamps.
- `build_plan_tasks`: indexed parent plan, milestone key and position, title, description, priority, estimated hours, status, optional source application and update timestamp.
- Tasks have a unique plan/milestone/position constraint plus database checks for status, priority and effort bounds. Plan/task ownership is inherited from the authenticated plan owner.
- Owner deletion cascades to plans; plan deletion cascades to tasks at database/model level. No deletion UI or endpoint was added because it is outside this phase's requested operations.
- Opportunity deletion sets the plan's opportunity reference to null. Its private snapshot and task progress remain available after draft expiration or enquiry deletion. The privacy page now explains this behavior.
- Generation saves the plan and all tasks in one transaction. Updates compare and increment the plan revision atomically; a stale edit receives HTTP 409 without overwriting newer changes.

## API endpoints

Every endpoint requires the existing authenticated session cookie and reuses the existing CSRF, request-size and no-store middleware.

- `POST /api/build-plans`: generate and persist a plan. Body: `opportunity_token`, `application_ids`. Returns 201. IDs must belong to the analyzed opportunity. Generation is limited to 20 requests per connected address per 15 minutes using the existing limiter.
- `GET /api/build-plans?limit=12&offset=0`: paginated history belonging only to the current user; includes progress, selected sources and timestamps. Maximum page size: 100.
- `GET /api/build-plans/{plan_id}`: retrieve the owner's complete roadmap and task state.
- `PATCH /api/build-plans/{plan_id}`: update title, summary or one milestone's title/description; requires `expected_revision`.
- `PATCH /api/build-plans/{plan_id}/tasks/{task_id}`: update task title, description, priority, estimated_hours and/or status; requires `expected_revision`.

Guest requests return 401. Missing and other-user plans return 404. A task must also belong to the plan in the route. Invalid inputs return 422; stale revisions return 409. Responses omit opportunity capability tokens and owner identifiers. Interactive API contracts are available at `/docs`.

Example generation body:

```json
{"opportunity_token":"<token returned by Phase 2.1>","application_ids":[1,2]}
```

Example task update body:

```json
{"status":"in_progress","estimated_hours":4,"expected_revision":1}
```

Use the IDs and revision returned by the actual application, rather than the illustrative values above.

## Files created

- `backend/build_plan_engine.py`: project-specific milestone/task generation.
- `backend/build_plan_schemas.py`: generation, editing and output contracts.
- `backend/build_plans.py`: authenticated APIs, serialization, progress, history and transactional revision checks.
- `frontend/static/js/build-plans.js`: project selection, roadmap/history views, task controls, editing, filtering, JSON export and conflict feedback.
- `frontend/static/css/build-plans.css`: responsive Atlas-themed roadmap, timeline, cards, history and editor styles.
- `tests/test_build_plans.py`: Phase 2.2 API, persistence, authorization, editing, progress and upgrade tests.
- `scripts/check_phase22_browser.py`: disposable-database browser journey and real server restart checks.
- `PHASE2_2.md`: delivery and usage report.

## Files modified

- `backend/models.py`: the two additive models and constraints.
- `backend/main.py`: API router and `/build-plans` / `/build-plans/{plan_id}` HTML shells.
- `frontend/templates/index.html`: assets, private workspace navigation and editor dialog.
- `frontend/static/js/app.js`: roadmap routes, dashboard access and safe sign-in/registration continuation.
- `frontend/static/js/opportunities.js`: selection/generation entry points and saved-roadmap privacy explanation.
- `Readme.md`: Phase 2.2 usage and validation instructions.
- `VALIDATION.md`: current acceptance evidence.

## Tests and results

- `.venv/bin/python -m pytest -q`: **56 passed**, including all 25 existing tests and 31 new cases. Coverage includes successful multi-project generation, selected-source context, invalid/unknown/duplicate inputs, persistence, all task states, plan/milestone/task editing, stale revisions, complete progress aggregation, guest and other-user rejection, foreign-plan task rejection, owner-scoped paginated history, expired-opportunity snapshots, repeated initialization, legacy SQLite upgrade preservation, CSRF and rate limiting.
- `.venv/bin/python scripts/check_phase22_browser.py`: **passed**. Exercises idea submission, two-project selection, sign-in/registration continuation, generation of eight milestones and 28 tasks, overview/milestone/task editing, filtering, status/progress updates, JSON download, stale edits in two tabs, reload, real server restart, history/resume, completing every task and guest access. All 12 themes tested; widths 1536, 1024, 768, 390 and 320px; zero page errors or page-wide horizontal overflow. Desktop/mobile roadmap and mobile editor screenshots were visually reviewed.
- `.venv/bin/python scripts/check_phase21_browser.py`: **passed**. Existing discovery, matching, guest outline/download, enquiry, CLI admin grant, private lead editing/export, qualification, saved apps, comparison, project progress, search/filter/list, theme, privacy deletion and authorization flows remain working at all five widths.
- `node --check` passes for `app.js`, `opportunities.js` and `build-plans.js`; `git diff --check` passes.
- Browser results/screenshots/logs are in ignored `tmp/phase22/` and `tmp/phase21/`. Tests use temporary databases and remove their temporary servers. No real client records or live database volumes were modified.

FastAPI's TestClient stalls during startup within this environment's sandbox; the successful API and Chromium runs used approved execution outside that restriction. The suite still emits the existing Starlette/httpx adapter deprecation warning. It does not affect test results.

## Acceptance and remaining limits

All requested Phase 2.2 capabilities and checks pass: structured source-aware generation; eight required development areas; actionable editable tasks with priorities, effort and status; additive SQLite persistence; authenticated generation/retrieval/update/history APIs with ownership; responsive roadmap/history UI; and Phase 2.1 regression coverage.

No known blocking Phase 2.2 issues remain. Generation uses deterministic catalog guidance and does not call an external LLM or certify upstream repositories. Saved history is a collection of current roadmaps, not an audit log of every edit. The existing in-memory rate limiter is suitable for the current single-worker setup; shared limiting remains a deployment concern for multiple workers. This phase did not rebuild the running Docker service or deploy the hosted site; use the normal application restart/rebuild workflow to activate the new code in those environments.
