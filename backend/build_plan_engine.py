"""Deterministic, catalog-grounded planning; no provider calls or new dependencies."""
from .build_plan_schemas import Blueprint, MilestoneDraft, TaskDraft
from .opportunities import GROUPS, roadmap, words

NOTICE = ('Catalog-based planning guidance. Source capabilities and integrations must be verified. '
          'Effort is an editable engineering estimate, not a delivery promise or quotation. '
          'Milestones describe recommended work; they do not certify an implementation.')

def task(title, description, hours=4, priority='high', application_id=None):
    return TaskDraft(title=title, description=description, estimated_hours=hours,
                     priority=priority, application_id=application_id)

def generate_blueprint(opportunity, matches):
    preferences = opportunity.preferences
    audience = preferences.get('target_audience') or 'the first pilot customer segment'
    industry = preferences.get('industry') or 'the chosen business domain'
    requested_stack = preferences.get('technology') or 'the selected source stacks'
    requirements = [name for name, terms in GROUPS.items() if words(opportunity.business_idea) & terms]
    workflow = ', '.join(requirements) or 'the primary business workflow'
    # Reuse Phase 2.1 scope and source-review guidance instead of creating a second matcher.
    outline = roadmap(matches[0], opportunity.business_idea)
    milestones = []
    def add(key, title, description, criteria, tasks):
        milestones.append(MilestoneDraft(key=key, title=title, description=description,
            depends_on=[milestones[-1].key] if milestones else [], acceptance_criteria=criteria, tasks=tasks))

    add('architecture', 'Define the product & architecture',
        f'Design {workflow} for {audience} in {industry}. Requested stack: {requested_stack}.',
        ['One pilot workflow has measurable acceptance criteria.', 'Source boundaries and the request/data flow are documented.'], [
        task('Define the pilot workflow', f'Use the idea: {opportunity.business_idea}\nIdentify inputs, outputs, failure cases and an acceptance example with {audience}.', 4, 'critical'),
        task('Draw the application boundaries', f'Document browser, API, database, background work and model calls. Evaluate {requested_stack}; separate upstream project code from SaaS account and tenant services.', 6),
        task('Validate scope against constraints', f'Industry: {industry}. Complexity preference: {preferences.get("difficulty") or "Unspecified"}. Budget context: {preferences.get("budget_range") or "Unspecified"}. Prioritize one workflow and record deferred features; confirm affordability separately.', 3),
        *[task(f'Review foundation: {m["name"]}'[:240],
               f'Source: {m["github_url"]}\nSnapshot: {m.get("source_sha") or "Check upstream revision"}.\n' + '\n'.join(outline['phases'][0]['deliverables']) + '\nCheck licensing, dependencies and compatibility before copying code.',
               4, application_id=m['application_id']) for m in matches],
    ])
    add('database', 'Design the database & persistence',
        f'Model account ownership and the records required for {workflow}.',
        ['Schema and migrations run on an empty and an existing database.', 'Tenant constraints and restore behavior are verified.'], [
        task('Model tenant and workflow records', f'Define users, organizations, roles and records for {workflow}; annotate ownership, retention, indexes and foreign keys. Keep sensitive input out of logs.', 6),
        task('Implement safe schema changes', 'Create versioned or additive migrations, constraints and repository operations. Test upgrades against a copy of existing data and document rollback.', 5),
        task('Define data retention and backups', 'Choose retention and deletion rules for customer inputs and model outputs. Implement backups and demonstrate restoration to an isolated database.', 4),
    ])
    add('backend', 'Build the backend workflow',
        f'Expose validated, authenticated APIs for {audience}.',
        ['The pilot workflow persists results and handles errors.', 'All resource operations enforce account and tenant permissions.'], [
        task('Implement account and tenant access', 'Add sign-in, session expiry and role checks using the selected backend framework. Derive account and tenant IDs from the authenticated session.', 8, 'critical'),
        task('Implement workflow APIs', f'Build create, retrieve, update and history operations for {workflow}. Validate bounded inputs, paginate lists and use transactions for related writes.', 10),
        task('Handle slow and failed operations', 'Set timeouts and bounded retries; use idempotency for repeated submissions. Return safe, actionable errors and add structured logs without private payloads.', 5),
    ])
    add('frontend', 'Build the customer experience',
        f'Create a responsive path from input to a useful result for {audience}.',
        ['A customer can complete the pilot workflow on desktop and mobile.', 'Loading, empty, error and keyboard interaction states are usable.'], [
        task('Build the workflow screens', f'Create input, result, detail and history views for {workflow}. Use {industry} terminology, clear validation and editable saved state.', 10),
        task('Connect screens to the real APIs', 'Render persisted data, display request progress, prevent duplicate submissions and preserve input when a request fails.', 6),
        task('Check responsive and accessible behavior', 'Test small screens, focus order, labels, contrast, keyboard navigation and empty/error states. Escape user and model output before rendering.', 4),
    ])
    ai_tasks = []
    for match in matches:
        integrations = ', '.join(match.get('integrations', [])) or 'Verify model/provider requirements in the source'
        ai_tasks.extend([
            task(f'Adapt AI capabilities: {match["name"]}'[:240],
                 f'Source: {match["github_url"]}\nCandidate reuse:\n' + '\n'.join(match['reusable_features']) +
                 '\nRequired adaptation:\n' + '\n'.join(match['customizations']) +
                 f'\nCatalog integration mentions: {integrations}. Verify APIs and source behavior in an isolated prototype.', 10, application_id=match['application_id']),
            task(f'Close source gaps: {match["name"]}'[:240],
                 '\n'.join(match['missing_features']) + '\nConfirm each gap against source and record the implementation decision. Do not assume the upstream example provides SaaS readiness.', 6, application_id=match['application_id']),
        ])
    ai_tasks.append(task('Validate model outputs and cost controls', 'Create representative inputs with expected outputs; test hallucinations, unavailable providers, malformed responses and prompt injection. Validate structured outputs, cap token/cost budgets and keep credentials server-side.', 6, 'critical'))
    add('ai', 'Integrate & evaluate the AI foundations',
        f'Adapt {len(matches)} selected project(s) and verify their behavior against the pilot workflow.',
        ['Each selected source has a tested reuse decision and documented gaps.', 'AI quality and failure tests meet the pilot acceptance examples.'], ai_tasks)
    add('security', 'Harden accounts & customer data',
        'Review the complete browser, API, storage and model data path before launch.',
        ['Cross-tenant access and unauthenticated writes are rejected.', 'Secrets, private data and untrusted AI output have explicit controls.'], [
        task('Verify authorization and tenant isolation', 'Test a second account against every list, read and mutation endpoint. Cover guessed IDs, file access and background jobs. Deny access by default.', 6, 'critical'),
        task('Protect browser and provider boundaries', 'Add CSRF protection, secure cookies, output escaping, payload limits and rate limits. Restrict uploaded file types, outbound tools and model permissions.', 6, 'critical'),
        task('Review privacy and dependency risks', 'Audit secrets and dependencies; redact logs; verify data deletion, consent and provider data handling with the intended customer requirements.', 4),
    ])
    add('testing', 'Verify the full pilot journey',
        'Prove success, failure, persistence and regression behavior before release.',
        ['Unit, database, API and browser checks pass.', 'A returning user can resume their saved workflow without losing updates.'], [
        task('Test workflow and persistence', f'Cover {workflow} with valid/invalid input, retries, database reloads and transaction failures; verify schema upgrades preserve existing records.', 6),
        task('Test source integrations and regressions', 'Use deterministic fixtures for CI and separately verify configured providers. Run existing application tests and compare expected source capability behavior.', 6),
        task('Run customer journey and accessibility checks', f'Exercise sign-in through completed results and reopening history with {audience}; cover mobile, keyboard, offline errors and two-account isolation.', 5),
    ])
    add('deployment', 'Deploy & run a measured pilot',
        'Package a reproducible release, verify recovery and launch a small customer pilot.',
        ['Staging smoke tests and a restore/rollback drill pass.', 'Monitoring, ownership and pilot feedback channels are established.'], [
        task('Prepare staging and release configuration', 'Package the app with pinned dependencies, environment-based secrets, TLS, persistent storage, health checks and an automated build/test pipeline.', 6),
        task('Verify operations and rollback', 'Configure error/latency monitoring, model usage budgets and alerts. Run migrations and smoke tests in staging; restore a backup and document rollback steps.', 5, 'critical'),
        task('Launch a limited pilot', f'Invite a small group from {audience}; compare observed workflow outcomes with acceptance criteria, collect feedback and prioritize the next iteration.', 4, 'medium'),
    ])
    return Blueprint(title=f'{matches[0]["name"]} — SaaS roadmap'[:180],
                     summary=f'Build {workflow} for {audience}, using {len(matches)} catalog foundation(s). Start with source validation, then deliver and verify one complete customer workflow.',
                     notice=NOTICE, milestones=milestones)
