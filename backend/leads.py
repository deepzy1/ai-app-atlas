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
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from .auth import current_user
from .database import get_db
from .lead_schemas import LeadStatus, LeadSubmission, LeadUpdate, OpportunityRequest, PrivacyDeletion
from .models import Administrator, Application, DeveloperLead, Opportunity, User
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

def serialize_lead(lead):
    data = {column.name: getattr(lead, column.name) for column in DeveloperLead.__table__.columns
            if column.name != 'deletion_token_hash'}
    for name in ['created_at', 'updated_at']: data[name] = data[name].isoformat() + 'Z' if data[name].tzinfo is None else data[name].isoformat()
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
    application = db.get(Application, data.application_id) if data.application_id else None
    if data.application_id and not application: raise HTTPException(404, 'Application not found')
    opportunity = find_opportunity(db, data.opportunity_token) if data.opportunity_token else None
    if opportunity and data.application_id and not any(m['application_id'] == data.application_id for m in opportunity.recommendations):
        raise HTTPException(422, 'Selected application does not belong to this opportunity')
    deletion_token = secrets.token_urlsafe(32)
    lead = DeveloperLead(**data.model_dump(exclude={'website', 'opportunity_token'}),
                         opportunity_id=opportunity.id if opportunity else None,
                         project_name=application.name if application else '',
                         project_url=application.data['github_url'] if application else '',
                         deletion_token_hash=hashlib.sha256(deletion_token.encode()).hexdigest())
    db.add(lead); db.commit()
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

def filtered_leads(q='', status=None):
    statement = select(DeveloperLead)
    if status: statement = statement.where(DeveloperLead.status == status)
    if q.strip():
        term = '%' + q.strip().replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_') + '%'
        statement = statement.where(or_(*(getattr(DeveloperLead, c).ilike(term, escape='\\') for c in ['name', 'email', 'company', 'project_name', 'business_idea'])))
    return statement

@router.get('/api/admin/leads/stats', dependencies=[Depends(require_admin)])
def lead_statistics(db: Session = Depends(get_db)):
    counts = dict(db.execute(select(DeveloperLead.status, func.count()).group_by(DeveloperLead.status)).all())
    total, won, lost = sum(counts.values()), counts.get('won', 0), counts.get('lost', 0)
    pipeline = db.execute(select(DeveloperLead.quote_currency, func.sum(DeveloperLead.quoted_amount)).where(
        DeveloperLead.status.not_in(['won', 'lost']), DeveloperLead.quoted_amount.is_not(None)).group_by(DeveloperLead.quote_currency)).all()
    qualified = sum(counts.get(s, 0) for s in ['requirements_gathered', 'quotation_sent', 'won'])
    return {'total': total, 'counts': counts, 'qualified': qualified,
            'qualification_rate': round(qualified / total * 100, 1) if total else 0,
            'conversion_rate': round(won / total * 100, 1) if total else 0,
            'closed_win_rate': round(won / (won + lost) * 100, 1) if won + lost else 0,
            'pipeline_by_currency': {currency: str(amount) for currency, amount in pipeline}}

@router.get('/api/admin/leads/export', dependencies=[Depends(require_admin)])
def export_leads(q: str = Query('', max_length=200), status: LeadStatus | None = None, db: Session = Depends(get_db)):
    fields = [c.name for c in DeveloperLead.__table__.columns if c.name != 'deletion_token_hash']
    output = io.StringIO(newline='')
    writer = csv.DictWriter(output, fieldnames=fields, extrasaction='ignore'); writer.writeheader()
    for lead in db.scalars(filtered_leads(q, status).order_by(DeveloperLead.created_at.desc())):
        row = serialize_lead(lead)
        # Protect spreadsheet users from formula injection, including leading whitespace.
        for key, value in row.items():
            if isinstance(value, str) and value.lstrip().startswith(('=', '+', '-', '@')): row[key] = "'" + value
        writer.writerow(row)
    return Response('\ufeff' + output.getvalue(), media_type='text/csv', headers={
        'Content-Disposition': 'attachment; filename="atlas-enquiries.csv"', 'Cache-Control': 'no-store'})

@router.get('/api/admin/leads', dependencies=[Depends(require_admin)])
def list_leads(q: str = Query('', max_length=200), status: LeadStatus | None = None,
               limit: int = Query(25, ge=1, le=100), offset: int = Query(0, ge=0), db: Session = Depends(get_db)):
    statement = filtered_leads(q, status)
    total = db.scalar(select(func.count()).select_from(statement.subquery()))
    leads = db.scalars(statement.order_by(DeveloperLead.created_at.desc(), DeveloperLead.id.desc()).limit(limit).offset(offset))
    return {'items': [serialize_lead(lead) for lead in leads], 'total': total, 'limit': limit, 'offset': offset}

@router.get('/api/admin/leads/{lead_id}', dependencies=[Depends(require_admin)])
def lead_detail(lead_id: int, db: Session = Depends(get_db)):
    return serialize_lead(find_lead(db, lead_id))

@router.patch('/api/admin/leads/{lead_id}', dependencies=[Depends(require_admin)])
def update_lead(lead_id: int, data: LeadUpdate, db: Session = Depends(get_db)):
    lead = find_lead(db, lead_id)
    for key, value in data.model_dump(exclude_unset=True).items(): setattr(lead, key, value)
    db.commit(); db.refresh(lead)
    return serialize_lead(lead)

@router.delete('/api/admin/leads/{lead_id}', dependencies=[Depends(require_admin)])
def delete_lead(lead_id: int, db: Session = Depends(get_db)):
    db.delete(find_lead(db, lead_id)); db.commit()
    return {'deleted': True}
