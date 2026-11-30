"""Authenticated, account-owned roadmaps and transactional task updates."""
from copy import deepcopy
from datetime import timezone
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session, selectinload
from .auth import current_user
from .build_plan_engine import generate_blueprint
from .build_plan_schemas import BuildPlanResponse, BuildPlanUpdate, GenerateBuildPlan, TaskUpdate
from .database import get_db
from .leads import find_opportunity, limit_requests
from .models import BuildPlanTask, SaaSBuildPlan, User, utcnow

router = APIRouter(prefix='/api/build-plans', tags=['Build plans'])

def timestamp(value):
    return value.replace(tzinfo=timezone.utc).isoformat() if value.tzinfo is None else value.astimezone(timezone.utc).isoformat()

def progress(tasks):
    total = len(tasks)
    done = sum(t.status == 'done' for t in tasks)
    active = sum(t.status == 'in_progress' for t in tasks)
    blocked = sum(t.status == 'blocked' for t in tasks)
    return {'total': total, 'done': done, 'in_progress': active, 'blocked': blocked,
            'percent': round(100 * done / total, 1) if total else 0,
            'estimated_hours': sum(t.estimated_hours for t in tasks),
            'remaining_hours': sum(t.estimated_hours for t in tasks if t.status != 'done'),
            'status': 'done' if total and done == total else 'blocked' if blocked else 'in_progress' if active or done else 'todo'}

def owned_plan(db, plan_id, user_id):
    plan = db.scalar(select(SaaSBuildPlan).options(selectinload(SaaSBuildPlan.tasks)).where(
        SaaSBuildPlan.id == plan_id, SaaSBuildPlan.user_id == user_id))
    if not plan:
        raise HTTPException(404, 'Build plan not found')
    return plan

def serialize(plan, detail=True):
    result = {key: getattr(plan, key) for key in ['id', 'title', 'summary', 'revision']}
    result.update(created_at=timestamp(plan.created_at), updated_at=timestamp(plan.updated_at),
                  selected_projects=plan.selected_projects, progress=progress(plan.tasks))
    if detail:
        milestones = []
        for milestone in plan.roadmap['milestones']:
            tasks = [t for t in plan.tasks if t.milestone_key == milestone['key']]
            milestones.append({**milestone, 'progress': progress(tasks), 'tasks': [
                {**{key: getattr(t, key) for key in ['id', 'milestone_key', 'position', 'title', 'description',
                                                    'priority', 'estimated_hours', 'status', 'application_id']},
                 'updated_at': timestamp(t.updated_at)} for t in tasks]})
        result.update(business_idea=plan.business_idea, preferences=plan.preferences,
                      schema_version=plan.roadmap['schema_version'], notice=plan.roadmap['notice'], milestones=milestones)
    return result

def reserve_revision(db, plan, expected):
    # Compare-and-swap covers concurrent tabs as well as stale local edits.
    changed = db.execute(update(SaaSBuildPlan).where(SaaSBuildPlan.id == plan.id,
        SaaSBuildPlan.user_id == plan.user_id, SaaSBuildPlan.revision == expected).values(
        revision=SaaSBuildPlan.revision + 1, updated_at=utcnow()), execution_options={'synchronize_session': False})
    if changed.rowcount != 1:
        db.rollback()
        raise HTTPException(409, 'This roadmap changed in another tab. Reload it before saving your edits.')

def refreshed(db, plan_id, user_id):
    db.commit()
    db.expire_all()
    return serialize(owned_plan(db, plan_id, user_id))

@router.post('', status_code=201, response_model=BuildPlanResponse)
def generate(data: GenerateBuildPlan, request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    limit_requests(request, 'build-plan', 20, 900)
    opportunity = find_opportunity(db, data.opportunity_token)
    indexed = {m['application_id']: m for m in opportunity.recommendations}
    if any(i not in indexed for i in data.application_ids):
        raise HTTPException(422, 'Select projects from this opportunity\'s recommendations')
    matches = [indexed[i] for i in data.application_ids]
    blueprint = generate_blueprint(opportunity, matches)
    plan = SaaSBuildPlan(user_id=user.id, opportunity_id=opportunity.id,
        title=blueprint.title, summary=blueprint.summary, business_idea=opportunity.business_idea,
        preferences=deepcopy(opportunity.preferences), selected_projects=deepcopy(matches),
        roadmap=blueprint.model_dump(exclude={'title', 'summary'}))
    for milestone in plan.roadmap['milestones']:
        milestone.pop('tasks')
    db.add(plan)
    db.flush()
    for milestone in blueprint.milestones:
        for position, task in enumerate(milestone.tasks):
            plan.tasks.append(BuildPlanTask(milestone_key=milestone.key, position=position, **task.model_dump()))
    db.commit()
    return serialize(plan)

@router.get('')
def history(limit: int = Query(12, ge=1, le=100), offset: int = Query(0, ge=0),
            user: User = Depends(current_user), db: Session = Depends(get_db)):
    statement = select(SaaSBuildPlan).where(SaaSBuildPlan.user_id == user.id)
    total = db.scalar(select(func.count()).select_from(statement.subquery()))
    plans = db.scalars(statement.options(selectinload(SaaSBuildPlan.tasks)).order_by(
        SaaSBuildPlan.updated_at.desc(), SaaSBuildPlan.id.desc()).offset(offset).limit(limit))
    return {'items': [serialize(plan, detail=False) for plan in plans], 'total': total, 'limit': limit, 'offset': offset}

@router.get('/{plan_id}', response_model=BuildPlanResponse)
def retrieve(plan_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return serialize(owned_plan(db, plan_id, user.id))

@router.patch('/{plan_id}', response_model=BuildPlanResponse)
def edit(plan_id: int, data: BuildPlanUpdate, user: User = Depends(current_user), db: Session = Depends(get_db)):
    plan = owned_plan(db, plan_id, user.id)
    changes = data.model_dump(exclude_unset=True, exclude={'expected_revision'})
    if not changes:
        raise HTTPException(422, 'Provide at least one roadmap field to update')
    reserve_revision(db, plan, data.expected_revision)
    milestone_edit = changes.pop('milestone', None)
    for key, value in changes.items():
        setattr(plan, key, value)
    if milestone_edit:
        content = deepcopy(plan.roadmap)
        for milestone in content['milestones']:
            if milestone['key'] == milestone_edit['key']:
                milestone.update(milestone_edit)
                break
        else:
            db.rollback()
            raise HTTPException(422, 'Milestone not found in this roadmap')
        plan.roadmap = content
    return refreshed(db, plan.id, user.id)

@router.patch('/{plan_id}/tasks/{task_id}', response_model=BuildPlanResponse)
def edit_task(plan_id: int, task_id: int, data: TaskUpdate, user: User = Depends(current_user), db: Session = Depends(get_db)):
    plan = owned_plan(db, plan_id, user.id)
    task = next((t for t in plan.tasks if t.id == task_id), None)
    if task is None:
        raise HTTPException(404, 'Task not found in this build plan')
    changes = data.model_dump(exclude_unset=True, exclude={'expected_revision'})
    if not changes:
        raise HTTPException(422, 'Provide at least one task field to update')
    reserve_revision(db, plan, data.expected_revision)
    for key, value in changes.items():
        setattr(task, key, value)
    return refreshed(db, plan.id, user.id)
