import csv
import hashlib
import io
import secrets
import threading
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from urllib.parse import quote

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request
from fastapi.responses import Response
from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session

from .auth import current_user
from .database import get_db
from .lead_schemas import (CONSENT_TEXT, CONSENT_VERSION, CommunicationInput, FollowUpInput,
    FollowUpUpdate, LeadStatus, LeadSubmission, LeadUpdate, OpportunityRequest, PrivacyDeletion,
    QualificationStatus)
from .models import Administrator, Application, DeveloperLead, LeadActivity, LeadFollowUp, Opportunity, User, utcnow
from .notifications import notify_lead
from .opportunities import recommend, roadmap

router = APIRouter()
buckets = defaultdict(deque)
bucket_lock = threading.Lock()

def limit_requests(request, scope='lead', maximum=5, seconds=900):
    # Use the connected peer, not a spoofable X-Forwarded-For header.
    key = (scope, request.client.host if request.client else 'unknown')
    now = time.monotonic()
    with bucket_lock:
        bucket = buckets[key]
        while bucket and now - bucket[0] > seconds: bucket.popleft()
        if len(bucket) >= maximum:
            raise HTTPException(429, 'Too many requests. Please try again later.', headers={'Retry-After': str(seconds)})
        bucket.append(now)
        if len(buckets) > 10000:
            for address in list(buckets):
                if not buckets[address] or now - buckets[address][-1] > 3600: del buckets[address]

def require_admin(user: User = Depends(current_user), db: Session = Depends(get_db)):
    if not db.get(Administrator, user.id):
        raise HTTPException(403, 'Administrator access is required')
    return user

def find_lead(db, lead_id):
    lead = db.get(DeveloperLead, lead_id)
    if not lead: raise HTTPException(404, 'Enquiry not found')
    return lead

def find_opportunity(db, token):
    if not token or len(token) > 64: raise HTTPException(404, 'Opportunity not found')
    result = db.scalar(select(Opportunity).where(Opportunity.token == token))
    if not result: raise HTTPException(404, 'Opportunity not found')
    return result

def timestamp(value):
    if value is None: return None
    return value.replace(tzinfo=timezone.utc).isoformat() if value.tzinfo is None else value.isoformat()


def qualification(lead):
    fields = {'Business requirements': lead.business_idea, 'Project scope': lead.project_scope,
              'Budget': lead.budget_range, 'Timeline': lead.expected_timeline,
              'Technology preferences': lead.technology_preferences, 'Required features': lead.required_features}
    unknown = {'', 'not sure yet', 'exploring', 'flexible', 'undecided'}
    missing = [name for name, value in fields.items() if value.strip().lower() in unknown]
    return {'status': lead.qualification_status, 'missing': missing,
            'captured': len(fields) - len(missing), 'total': len(fields)}


def add_activity(db, lead_id, kind, summary, actor_id=None, **extra):
    activity = LeadActivity(lead_id=lead_id, kind=kind, summary=summary, actor_id=actor_id, **extra)
    db.add(activity)
    return activity


def serialize_activity(item):
    return {**{key: getattr(item, key) for key in ['id','kind','channel','outcome','summary','details']},
            'created_at': timestamp(item.created_at)}


def serialize_follow_up(item):
    return {**{key: getattr(item, key) for key in ['id','summary']},
            'due_at': timestamp(item.due_at), 'completed_at': timestamp(item.completed_at)}


def serialize_lead(lead):
    data = {column.name: getattr(lead, column.name) for column in DeveloperLead.__table__.columns
            if column.name != 'deletion_token_hash'}
    for name in ['created_at', 'updated_at', 'consent_at', 'quote_sent_at']: data[name] = timestamp(data[name])
    data['qualification'] = qualification(lead)
    data['quoted_amount'] = str(lead.quoted_amount) if lead.quoted_amount is not None else None
    data['application_slug'] = lead.application.slug if lead.application else None
    data['email_link'] = 'mailto:' + quote(lead.email, safe='@') + '?subject=' + quote('Your AI App Atlas project enquiry')
    digits = ''.join(c for c in lead.phone if c.isdigit())
    data['whatsapp_link'] = 'https://wa.me/' + digits if lead.phone.startswith('+') and 7 <= len(digits) <= 15 else None
    return data

@router.post('/api/opportunities', status_code=201)
def create_opportunity(data: OpportunityRequest, request: Request, db: Session = Depends(get_db)):
    limit_requests(request, 'opportunity', 20, 900)
    records = list(db.scalars(select(Application).where(Application.data['active'].as_boolean() == True)))
    requirements, matches = recommend(records, data)
    opportunity = Opportunity(token=secrets.token_urlsafe(32), business_idea=data.business_idea,
                              preferences=data.model_dump(exclude={'business_idea'}), recommendations=matches)
    # Unlinked guest drafts expire after 30 days; enquiry-linked drafts remain for context.
    cutoff = datetime.now(timezone.utc) - timedelta(days=30)
    for old in db.scalars(select(Opportunity).where(Opportunity.created_at < cutoff,
            ~Opportunity.id.in_(select(DeveloperLead.opportunity_id).where(DeveloperLead.opportunity_id.is_not(None))))):
        db.delete(old)
    db.add(opportunity); db.commit()
    return {'token': opportunity.token, 'business_idea': data.business_idea, 'preferences': opportunity.preferences,
            'requirements': requirements, 'recommendations': matches,
            'method': 'Explainable keyword ranking over catalog metadata. Scores are relative relevance, not success probabilities.'}

@router.get('/api/opportunities/{token}')
def get_opportunity(token: str, db: Session = Depends(get_db)):
    opportunity = find_opportunity(db, token)
    return {'token': opportunity.token, 'business_idea': opportunity.business_idea,
            'preferences': opportunity.preferences, 'recommendations': opportunity.recommendations}

@router.get('/api/opportunities/{token}/plans/{application_id}')
def build_plan(token: str, application_id: int, db: Session = Depends(get_db)):
    opportunity = find_opportunity(db, token)
    match = next((m for m in opportunity.recommendations if m['application_id'] == application_id), None)
    if not match: raise HTTPException(404, 'Project is not part of this opportunity')
    return roadmap(match, opportunity.business_idea)

@router.post('/api/leads', status_code=201)
def submit_lead(data: LeadSubmission, request: Request, background: BackgroundTasks, db: Session = Depends(get_db)):
    limit_requests(request)
    if data.website: raise HTTPException(400, 'Enquiry could not be accepted')
    plan = None
    snapshot = {}
    if data.build_plan_id:
        # A plan ID is never a public capability. Only its signed-in owner can submit it.
        user = current_user(atlas_session=request.cookies.get('atlas_session'), db=db)
        from .build_plans import owned_plan, serialize
        plan = owned_plan(db, data.build_plan_id, user.id)
        snapshot = serialize(plan)
    application = db.get(Application, data.application_id) if data.application_id else None
    if data.application_id and not application: raise HTTPException(404, 'Application not found')
    opportunity = find_opportunity(db, data.opportunity_token) if data.opportunity_token else None
    if plan:
        if opportunity and opportunity.id != plan.opportunity_id:
            raise HTTPException(422, 'Opportunity does not belong to this build plan')
        if data.application_id and not any(m['application_id'] == data.application_id for m in plan.selected_projects):
            raise HTTPException(422, 'Selected project does not belong to this build plan')
        if not opportunity and plan.opportunity_id:
            opportunity = db.get(Opportunity, plan.opportunity_id)
    elif opportunity and data.application_id and not any(m['application_id'] == data.application_id for m in opportunity.recommendations):
        raise HTTPException(422, 'Selected application does not belong to this opportunity')
    projects = plan.selected_projects if plan else ([{
        'application_id': application.id, 'name': application.name, 'slug': application.slug,
        'github_url': application.data['github_url'], 'technologies': application.data.get('technologies', [])
    }] if application else [])
    values = data.model_dump(exclude={'website', 'opportunity_token'})
    if not values['technology_preferences']:
        values['technology_preferences'] = (plan.preferences if plan else opportunity.preferences if opportunity else {}).get('technology', '')
    deletion_token = secrets.token_urlsafe(32)
    lead = DeveloperLead(**values, opportunity_id=opportunity.id if opportunity else None,
        project_name=plan.title if plan else application.name if application else '',
        project_url=application.data['github_url'] if application else '',
        selected_projects=projects, build_plan_snapshot=snapshot,
        consent_at=utcnow(), consent_version=CONSENT_VERSION, consent_text=CONSENT_TEXT,
        deletion_token_hash=hashlib.sha256(deletion_token.encode()).hexdigest())
    db.add(lead); db.flush()
    add_activity(db, lead.id, 'enquiry_created', 'Customer submitted enquiry with contact consent.')
    db.commit()
    background.add_task(notify_lead, lead.id, lead.email)
    # Never echo contact information or allow public lead lookup by numeric ID.
    return {'message': 'Your enquiry is saved. The developer will review your requirements and contact you.',
            'deletion_token': deletion_token}

@router.post('/api/leads/deletion')
def delete_own_enquiry(data: PrivacyDeletion, request: Request, db: Session = Depends(get_db)):
    limit_requests(request, 'privacy', 10, 900)
    lead = db.scalar(select(DeveloperLead).where(DeveloperLead.deletion_token_hash == hashlib.sha256(data.deletion_token.encode()).hexdigest()))
    if not lead: raise HTTPException(404, 'Deletion code is invalid or the enquiry has already been deleted')
    opportunity_id = lead.opportunity_id
    db.delete(lead); db.flush()
    if opportunity_id and not db.scalar(select(DeveloperLead.id).where(DeveloperLead.opportunity_id == opportunity_id).limit(1)):
        opportunity = db.get(Opportunity, opportunity_id)
        if opportunity: db.delete(opportunity)
    db.commit()
    return {'message': 'Your enquiry and its associated private opportunity draft have been deleted.'}

def filtered_leads(q='', status=None, qualification_status=None, follow_up=None):
    statement = select(DeveloperLead)
    if status: statement = statement.where(DeveloperLead.status == status)
    if qualification_status: statement = statement.where(DeveloperLead.qualification_status == qualification_status)
    if follow_up:
        due = select(LeadFollowUp.lead_id).where(LeadFollowUp.completed_at.is_(None))
        if follow_up == 'overdue': due = due.where(LeadFollowUp.due_at <= utcnow())
        statement = statement.where(DeveloperLead.id.in_(due))
    if q.strip():
        term = '%' + q.strip().replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_') + '%'
        statement = statement.where(or_(*(getattr(DeveloperLead, c).ilike(term, escape='\\') for c in ['name', 'email', 'company', 'project_name', 'business_idea', 'project_scope', 'technology_preferences', 'required_features'])))
    return statement

@router.get('/api/admin/leads/stats', dependencies=[Depends(require_admin)])
def lead_statistics(db: Session = Depends(get_db)):
    counts = dict(db.execute(select(DeveloperLead.status, func.count()).group_by(DeveloperLead.status)).all())
    total, won, lost = sum(counts.values()), counts.get('won', 0), counts.get('lost', 0)
    pipeline = db.execute(select(DeveloperLead.quote_currency, func.sum(DeveloperLead.quoted_amount)).where(
        DeveloperLead.status.not_in(['won', 'lost']), DeveloperLead.quote_status.in_(['draft', 'sent']), DeveloperLead.quoted_amount.is_not(None)).group_by(DeveloperLead.quote_currency)).all()
    qualified = db.scalar(select(func.count()).select_from(DeveloperLead).where(DeveloperLead.qualification_status == 'qualified'))
    quotations_sent = db.scalar(select(func.count()).select_from(DeveloperLead).where(DeveloperLead.quote_was_sent == True))
    overdue = db.scalar(select(func.count()).select_from(LeadFollowUp).where(
        LeadFollowUp.completed_at.is_(None), LeadFollowUp.due_at <= utcnow()))
    return {'total': total, 'counts': counts, 'qualified': qualified, 'quotations_sent': quotations_sent, 'overdue_follow_ups': overdue,
            'qualification_rate': round(qualified / total * 100, 1) if total else 0,
            'conversion_rate': round(won / total * 100, 1) if total else 0,
            'closed_win_rate': round(won / (won + lost) * 100, 1) if won + lost else 0,
            'pipeline_by_currency': {currency: str(amount) for currency, amount in pipeline}}

@router.get('/api/admin/leads/export', dependencies=[Depends(require_admin)])
def export_leads(q: str = Query('', max_length=200), status: LeadStatus | None = None,
                 qualification_status: QualificationStatus | None = None,
                 follow_up: str | None = Query(None, pattern='^(pending|overdue)$'), db: Session = Depends(get_db)):
    fields = [c.name for c in DeveloperLead.__table__.columns if c.name != 'deletion_token_hash']
    output = io.StringIO(newline='')
    writer = csv.DictWriter(output, fieldnames=fields, extrasaction='ignore'); writer.writeheader()
    for lead in db.scalars(filtered_leads(q, status, qualification_status, follow_up).order_by(DeveloperLead.created_at.desc())):
        row = serialize_lead(lead)
        # Protect spreadsheet users from formula injection, including leading whitespace.
        for key, value in row.items():
            if isinstance(value, str) and value.lstrip().startswith(('=', '+', '-', '@')): row[key] = "'" + value
        writer.writerow(row)
    return Response('\ufeff' + output.getvalue(), media_type='text/csv', headers={
        'Content-Disposition': 'attachment; filename="atlas-enquiries.csv"', 'Cache-Control': 'no-store'})

@router.get('/api/admin/leads', dependencies=[Depends(require_admin)])
def list_leads(q: str = Query('', max_length=200), status: LeadStatus | None = None,
               limit: int = Query(25, ge=1, le=100), offset: int = Query(0, ge=0),
               qualification_status: QualificationStatus | None = None,
               follow_up: str | None = Query(None, pattern='^(pending|overdue)$'), db: Session = Depends(get_db)):
    statement = filtered_leads(q, status, qualification_status, follow_up)
    total = db.scalar(select(func.count()).select_from(statement.subquery()))
    leads = db.scalars(statement.order_by(DeveloperLead.created_at.desc(), DeveloperLead.id.desc()).limit(limit).offset(offset))
    return {'items': [serialize_lead(lead) for lead in leads], 'total': total, 'limit': limit, 'offset': offset}

@router.get('/api/admin/leads/{lead_id}', dependencies=[Depends(require_admin)])
def lead_detail(lead_id: int, db: Session = Depends(get_db)):
    lead = find_lead(db, lead_id)
    return {**serialize_lead(lead),
            'activities': [serialize_activity(a) for a in db.scalars(select(LeadActivity).where(LeadActivity.lead_id == lead_id).order_by(LeadActivity.id.desc()))],
            'follow_ups': [serialize_follow_up(f) for f in db.scalars(select(LeadFollowUp).where(LeadFollowUp.lead_id == lead_id).order_by(LeadFollowUp.due_at, LeadFollowUp.id))]}

@router.patch('/api/admin/leads/{lead_id}')
def update_lead(lead_id: int, data: LeadUpdate, user: User = Depends(require_admin), db: Session = Depends(get_db)):
    lead = find_lead(db, lead_id)
    changes = data.model_dump(exclude_unset=True, exclude={'expected_revision'})
    if not changes: raise HTTPException(422, 'Provide enquiry changes')
    expected = data.expected_revision if data.expected_revision is not None else lead.revision
    result = db.execute(update(DeveloperLead).where(DeveloperLead.id == lead_id, DeveloperLead.revision == expected)
        .values(revision=DeveloperLead.revision + 1), execution_options={'synchronize_session': False})
    if result.rowcount != 1:
        db.rollback()
        raise HTTPException(409, 'This enquiry changed in another tab. Reopen it before saving your edits.')
    before = {key: str(getattr(lead, key)) if getattr(lead, key) is not None else None
              for key in ['status', 'quoted_amount', 'quote_currency', 'quote_status', 'quote_description', 'qualification_status']}
    if 'qualification_status' not in changes and changes.get('status') in ['requirements_gathered','quotation_sent','won']:
        changes['qualification_status'] = 'qualified'
    if 'quote_status' not in changes and changes.get('status') == 'quotation_sent':
        changes['quote_status'] = 'sent'
    for key, value in changes.items(): setattr(lead, key, value)
    if lead.quote_status in ['sent','accepted'] and lead.quoted_amount is None:
        db.rollback()
        raise HTTPException(422, 'Record a quote amount before marking the quotation sent or accepted')
    if lead.quote_status in ['sent','accepted'] and not lead.quote_was_sent:
        lead.quote_was_sent = True
        lead.quote_sent_at = utcnow()
    target_status = {'sent':'quotation_sent','accepted':'won','declined':'lost'}.get(lead.quote_status)
    if 'quote_status' in changes and target_status:
        if 'status' in changes and changes['status'] not in [before['status'], target_status]:
            db.rollback()
            raise HTTPException(422, 'Quotation state conflicts with the selected lead lifecycle')
        lead.status = target_status
        if target_status in ['quotation_sent', 'won'] and 'qualification_status' not in changes:
            lead.qualification_status = 'qualified'
    lead.updated_at = utcnow()
    after = {key: str(getattr(lead, key)) if getattr(lead, key) is not None else None for key in before}
    add_activity(db, lead_id, 'lead_updated', 'Developer updated: ' + ', '.join(changes), user.id,
                 details={'before': before, 'after': after})
    db.commit(); db.refresh(lead)
    return serialize_lead(lead)


@router.post('/api/admin/leads/{lead_id}/communications', status_code=201)
def record_communication(lead_id: int, data: CommunicationInput, user: User = Depends(require_admin), db: Session = Depends(get_db)):
    find_lead(db, lead_id)
    if data.outcome == 'compose_opened' and data.channel not in ['email','whatsapp']:
        raise HTTPException(422, 'Compose links support email and WhatsApp')
    item = add_activity(db, lead_id, 'communication', data.summary, user.id,
                        channel=data.channel, outcome=data.outcome,
                        details={'source': 'external_compose_link' if data.outcome == 'compose_opened' else 'developer_reported'})
    db.commit()
    return serialize_activity(item)


@router.post('/api/admin/leads/{lead_id}/follow-ups', status_code=201)
def create_follow_up(lead_id: int, data: FollowUpInput, user: User = Depends(require_admin), db: Session = Depends(get_db)):
    find_lead(db, lead_id)
    item = LeadFollowUp(lead_id=lead_id, **data.model_dump())
    db.add(item)
    add_activity(db, lead_id, 'follow_up_scheduled', data.summary, user.id, details={'due_at': timestamp(data.due_at)})
    db.commit()
    return serialize_follow_up(item)


@router.patch('/api/admin/leads/{lead_id}/follow-ups/{follow_up_id}')
def complete_follow_up(lead_id: int, follow_up_id: int, data: FollowUpUpdate,
                       user: User = Depends(require_admin), db: Session = Depends(get_db)):
    find_lead(db, lead_id)
    item = db.get(LeadFollowUp, follow_up_id)
    if not item or item.lead_id != lead_id: raise HTTPException(404, 'Follow-up not found')
    if bool(item.completed_at) != data.completed:
        item.completed_at = utcnow() if data.completed else None
        add_activity(db, lead_id, 'follow_up_completed' if data.completed else 'follow_up_reopened', item.summary, user.id)
    db.commit()
    return serialize_follow_up(item)


@router.delete('/api/admin/leads/{lead_id}', dependencies=[Depends(require_admin)])
def delete_lead(lead_id: int, db: Session = Depends(get_db)):
    db.delete(find_lead(db, lead_id)); db.commit()
    return {'deleted': True}
