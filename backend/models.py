from datetime import datetime, timezone
from decimal import Decimal
from sqlalchemy import JSON, Boolean, CheckConstraint, DateTime, Float, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .database import Base

class User(Base):
    __tablename__ = 'users'
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(512))
    token_version: Mapped[int] = mapped_column(Integer, default=0)

class Category(Base):
    __tablename__ = 'categories'
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    icon: Mapped[str] = mapped_column(String(40))

class Application(Base):
    __tablename__ = 'applications'
    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(250), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(180), index=True)
    synopsis: Mapped[str] = mapped_column(String(500))
    category_id: Mapped[int] = mapped_column(ForeignKey('categories.id'))
    difficulty: Mapped[str] = mapped_column(String(20))
    data: Mapped[dict] = mapped_column(JSON)

class SavedApp(Base):
    __tablename__ = 'saved_apps'
    __table_args__ = (UniqueConstraint('user_id', 'app_id'),)
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'))
    app_id: Mapped[int] = mapped_column(ForeignKey('applications.id', ondelete='CASCADE'))

class UserProgress(Base):
    __tablename__ = 'user_progress'
    __table_args__ = (UniqueConstraint('user_id', 'app_id'),)
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'))
    app_id: Mapped[int] = mapped_column(ForeignKey('applications.id', ondelete='CASCADE'))
    status: Mapped[str] = mapped_column(String(20), default='started')

class UserPreference(Base):
    __tablename__ = 'user_preferences'
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), primary_key=True)
    theme: Mapped[str] = mapped_column(String(20), default='blue')

def utcnow():
    return datetime.now(timezone.utc)

class Administrator(Base):
    """Granted only by the server CLI; registration never writes this table."""
    __tablename__ = 'administrators'
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), primary_key=True)

class Opportunity(Base):
    __tablename__ = 'opportunities'
    id: Mapped[int] = mapped_column(primary_key=True)
    token: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    business_idea: Mapped[str] = mapped_column(Text)
    preferences: Mapped[dict] = mapped_column(JSON)
    recommendations: Mapped[list] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)

class DeveloperLead(Base):
    __tablename__ = 'developer_leads'
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    email: Mapped[str] = mapped_column(String(254), index=True)
    phone: Mapped[str] = mapped_column(String(40), default='')
    company: Mapped[str] = mapped_column(String(180), default='')
    opportunity_id: Mapped[int | None] = mapped_column(ForeignKey('opportunities.id', ondelete='SET NULL'), index=True)
    application_id: Mapped[int | None] = mapped_column(ForeignKey('applications.id', ondelete='SET NULL'), index=True)
    project_name: Mapped[str] = mapped_column(String(180), default='')
    project_url: Mapped[str] = mapped_column(String(1000), default='')
    business_idea: Mapped[str] = mapped_column(Text)
    required_customizations: Mapped[str] = mapped_column(Text, default='')
    required_features: Mapped[str] = mapped_column(Text, default='')
    budget_range: Mapped[str] = mapped_column(String(100), default='Not sure yet')
    expected_timeline: Mapped[str] = mapped_column(String(100), default='Exploring')
    additional_notes: Mapped[str] = mapped_column(Text, default='')
    project_scope: Mapped[str] = mapped_column(Text, default='')
    technology_preferences: Mapped[str] = mapped_column(String(500), default='')
    build_plan_id: Mapped[int | None] = mapped_column(ForeignKey('saas_build_plans.id', ondelete='SET NULL'))
    build_plan_snapshot: Mapped[dict] = mapped_column(JSON, default=dict)
    selected_projects: Mapped[list] = mapped_column(JSON, default=list)
    consent: Mapped[bool] = mapped_column(Boolean)
    consent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    consent_version: Mapped[str] = mapped_column(String(40), default='phase21-legacy')
    consent_text: Mapped[str] = mapped_column(Text, default='')
    qualification_status: Mapped[str] = mapped_column(String(30), default='needs_review')
    qualification_notes: Mapped[str] = mapped_column(Text, default='')
    status: Mapped[str] = mapped_column(String(30), default='new', index=True)
    quoted_amount: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    quote_currency: Mapped[str] = mapped_column(String(3), default='INR')
    quote_status: Mapped[str] = mapped_column(String(20), default='draft')
    quote_description: Mapped[str] = mapped_column(Text, default='')
    quote_sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    quote_was_sent: Mapped[bool] = mapped_column(Boolean, default=False)
    revision: Mapped[int] = mapped_column(Integer, default=1)
    private_notes: Mapped[str] = mapped_column(Text, default='')
    deletion_token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
    application: Mapped[Application | None] = relationship()
    opportunity: Mapped[Opportunity | None] = relationship()

class LeadActivity(Base):
    __tablename__ = 'lead_activities'
    id: Mapped[int] = mapped_column(primary_key=True)
    lead_id: Mapped[int] = mapped_column(ForeignKey('developer_leads.id', ondelete='CASCADE'), index=True)
    actor_id: Mapped[int | None] = mapped_column(ForeignKey('users.id', ondelete='SET NULL'))
    kind: Mapped[str] = mapped_column(String(40))
    channel: Mapped[str] = mapped_column(String(20), default='internal')
    outcome: Mapped[str] = mapped_column(String(30), default='recorded')
    summary: Mapped[str] = mapped_column(Text)
    details: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

class LeadFollowUp(Base):
    __tablename__ = 'lead_follow_ups'
    id: Mapped[int] = mapped_column(primary_key=True)
    lead_id: Mapped[int] = mapped_column(ForeignKey('developer_leads.id', ondelete='CASCADE'), index=True)
    summary: Mapped[str] = mapped_column(String(500))
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

class SaaSBuildPlan(Base):
    __tablename__ = 'saas_build_plans'
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), index=True)
    opportunity_id: Mapped[int | None] = mapped_column(ForeignKey('opportunities.id', ondelete='SET NULL'), index=True)
    title: Mapped[str] = mapped_column(String(180))
    summary: Mapped[str] = mapped_column(Text)
    business_idea: Mapped[str] = mapped_column(Text)
    preferences: Mapped[dict] = mapped_column(JSON)
    selected_projects: Mapped[list] = mapped_column(JSON)
    roadmap: Mapped[dict] = mapped_column(JSON)
    revision: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, index=True)
    tasks: Mapped[list['BuildPlanTask']] = relationship(cascade='all, delete-orphan', passive_deletes=True,
                                                       order_by='BuildPlanTask.id')

class BuildPlanTask(Base):
    __tablename__ = 'build_plan_tasks'
    __table_args__ = (
        UniqueConstraint('plan_id', 'milestone_key', 'position'),
        CheckConstraint("status IN ('todo','in_progress','blocked','done')"),
        CheckConstraint("priority IN ('low','medium','high','critical')"),
        CheckConstraint('estimated_hours >= 0.5 AND estimated_hours <= 160'),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    plan_id: Mapped[int] = mapped_column(ForeignKey('saas_build_plans.id', ondelete='CASCADE'), index=True)
    milestone_key: Mapped[str] = mapped_column(String(30))
    position: Mapped[int] = mapped_column(Integer)
    title: Mapped[str] = mapped_column(String(240))
    description: Mapped[str] = mapped_column(Text)
    priority: Mapped[str] = mapped_column(String(20))
    estimated_hours: Mapped[float] = mapped_column(Float)
    status: Mapped[str] = mapped_column(String(20), default='todo')
    application_id: Mapped[int | None] = mapped_column(ForeignKey('applications.id', ondelete='SET NULL'))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
