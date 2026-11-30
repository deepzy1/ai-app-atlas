"""Bounded roadmap contracts, shared by generation and authenticated mutations."""
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, StrictInt, field_validator, model_validator
from .lead_schemas import CleanInput

TaskStatus = Literal['todo', 'in_progress', 'blocked', 'done']
Priority = Literal['low', 'medium', 'high', 'critical']
MilestoneKey = Literal['architecture', 'database', 'backend', 'frontend', 'ai', 'security', 'testing', 'deployment']

class GenerateBuildPlan(CleanInput):
    opportunity_token: str = Field(min_length=40, max_length=64, pattern=r'^[A-Za-z0-9_-]+$')
    application_ids: list[StrictInt] = Field(min_length=1, max_length=6)

    @field_validator('application_ids')
    @classmethod
    def valid_projects(cls, value):
        if any(i <= 0 for i in value) or len(set(value)) != len(value):
            raise ValueError('Choose distinct, positive project IDs')
        return value

class TaskDraft(BaseModel):
    model_config = ConfigDict(extra='forbid')
    title: str = Field(min_length=1, max_length=240)
    description: str = Field(min_length=1, max_length=10000)
    priority: Priority = 'high'
    estimated_hours: float = Field(ge=.5, le=160, allow_inf_nan=False)
    status: TaskStatus = 'todo'
    application_id: int | None = None

class MilestoneDraft(BaseModel):
    key: MilestoneKey
    title: str = Field(min_length=1, max_length=180)
    description: str = Field(min_length=1, max_length=3000)
    depends_on: list[MilestoneKey]
    acceptance_criteria: list[str] = Field(min_length=1)
    tasks: list[TaskDraft] = Field(min_length=1, max_length=30)

class Blueprint(BaseModel):
    schema_version: Literal[1] = 1
    title: str = Field(min_length=1, max_length=180)
    summary: str = Field(min_length=1, max_length=3000)
    notice: str
    milestones: list[MilestoneDraft] = Field(min_length=8, max_length=8)

    @model_validator(mode='after')
    def ordered_milestones(self):
        seen = set()
        for milestone in self.milestones:
            if milestone.key in seen or not set(milestone.depends_on) <= seen:
                raise ValueError('Milestones must be unique and depend only on earlier milestones')
            seen.add(milestone.key)
        return self

class RevisionInput(CleanInput):
    expected_revision: StrictInt = Field(ge=1)

    @field_validator('*')
    @classmethod
    def no_explicit_nulls(cls, value):
        if value is None:
            raise ValueError('Fields cannot be null')
        return value

class MilestoneEdit(CleanInput):
    key: MilestoneKey
    title: str = Field(min_length=1, max_length=180)
    description: str = Field(min_length=1, max_length=3000)

class BuildPlanUpdate(RevisionInput):
    title: str | None = Field(default=None, min_length=1, max_length=180)
    summary: str | None = Field(default=None, min_length=1, max_length=3000)
    milestone: MilestoneEdit | None = None

class TaskUpdate(RevisionInput):
    title: str | None = Field(default=None, min_length=1, max_length=240)
    description: str | None = Field(default=None, min_length=1, max_length=10000)
    priority: Priority | None = None
    estimated_hours: float | None = Field(default=None, ge=.5, le=160, allow_inf_nan=False, strict=True)
    status: TaskStatus | None = None

class TaskResponse(TaskDraft):
    id: int
    milestone_key: MilestoneKey
    position: int
    updated_at: str

class ProgressResponse(BaseModel):
    total: int
    done: int
    in_progress: int
    blocked: int
    percent: float
    estimated_hours: float
    remaining_hours: float
    status: Literal['todo', 'in_progress', 'blocked', 'done']

class MilestoneResponse(BaseModel):
    key: MilestoneKey
    title: str
    description: str
    depends_on: list[MilestoneKey]
    acceptance_criteria: list[str]
    tasks: list[TaskResponse]
    progress: ProgressResponse

class BuildPlanResponse(BaseModel):
    id: int
    title: str
    summary: str
    business_idea: str
    preferences: dict
    selected_projects: list[dict]
    schema_version: Literal[1]
    notice: str
    milestones: list[MilestoneResponse]
    progress: ProgressResponse
    revision: int
    created_at: str
    updated_at: str
