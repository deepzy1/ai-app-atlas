"""Strict, bounded inputs for enquiries and opportunity matching."""
import re
from datetime import datetime, timezone
from decimal import Decimal
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, StrictInt, field_validator
from .schemas import Login

LeadStatus = Literal['new', 'contacted', 'requirements_gathered', 'quotation_sent', 'won', 'lost']
QualificationStatus = Literal['needs_review', 'qualified', 'not_fit']
CONSENT_VERSION = '2026-11-30'
CONSENT_TEXT = 'I agree to be contacted about this project and understand the privacy notice. My details are used to handle this enquiry.'

class CleanInput(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)

    @field_validator('*', mode='before')
    @classmethod
    def clean_text(cls, value):
        if isinstance(value, str):
            # Keep human text; reject HTML and control characters. Renderers also escape output.
            if re.search(r'<[^>]*>|[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]', value):
                raise ValueError('Use plain text without HTML or control characters')
            return value.strip()
        return value

class LeadFields(CleanInput):
    name: str = Field(min_length=1, max_length=80)
    email: str = Field(min_length=3, max_length=254)
    phone: str = Field(default='', max_length=40)
    company: str = Field(default='', max_length=180)
    business_idea: str = Field(min_length=15, max_length=3000)
    required_customizations: str = Field(default='', max_length=3000)
    required_features: str = Field(default='', max_length=3000)
    budget_range: str = Field(min_length=1, max_length=100)
    expected_timeline: str = Field(min_length=1, max_length=100)
    additional_notes: str = Field(default='', max_length=3000)
    project_scope: str = Field(default='', max_length=3000)
    technology_preferences: str = Field(default='', max_length=500)

    @field_validator('email')
    @classmethod
    def valid_email(cls, value):
        return Login.valid_email(value)

    @field_validator('phone')
    @classmethod
    def valid_phone(cls, value):
        if value and (not re.fullmatch(r'\+?[\d\s().-]+', value) or not 7 <= len(re.sub(r'\D', '', value)) <= 15):
            raise ValueError('Enter a valid phone number including country code')
        return value

class LeadSubmission(LeadFields):
    build_plan_id: StrictInt | None = Field(default=None, gt=0)
    application_id: int | None = Field(default=None, gt=0)
    opportunity_token: str | None = Field(default=None, min_length=40, max_length=64)
    consent: Literal[True]
    website: str = Field(default='', max_length=200)  # Honeypot

    @field_validator('consent', mode='before')
    @classmethod
    def explicit_consent(cls, value):
        if value is not True:
            raise ValueError('Explicit contact consent is required')
        return value

class LeadUpdate(CleanInput):
    expected_revision: StrictInt | None = Field(default=None, ge=1)
    name: str | None = Field(default=None, min_length=1, max_length=80)
    email: str | None = Field(default=None, min_length=3, max_length=254)
    phone: str | None = Field(default=None, max_length=40)
    company: str | None = Field(default=None, max_length=180)
    business_idea: str | None = Field(default=None, min_length=15, max_length=3000)
    required_customizations: str | None = Field(default=None, max_length=3000)
    required_features: str | None = Field(default=None, max_length=3000)
    budget_range: str | None = Field(default=None, min_length=1, max_length=100)
    expected_timeline: str | None = Field(default=None, min_length=1, max_length=100)
    additional_notes: str | None = Field(default=None, max_length=3000)
    project_scope: str | None = Field(default=None, max_length=3000)
    technology_preferences: str | None = Field(default=None, max_length=500)
    qualification_status: QualificationStatus | None = None
    qualification_notes: str | None = Field(default=None, max_length=3000)
    status: LeadStatus | None = None
    private_notes: str | None = Field(default=None, max_length=10000)
    quoted_amount: Decimal | None = Field(default=None, ge=0, le=999999999999, max_digits=14, decimal_places=2)
    quote_currency: Literal['INR', 'USD', 'EUR', 'GBP'] | None = None
    quote_status: Literal['draft', 'sent', 'accepted', 'declined'] | None = None
    quote_description: str | None = Field(default=None, max_length=5000)

    @field_validator('*')
    @classmethod
    def no_nulls(cls, value, info):
        if value is None and info.field_name != 'quoted_amount':
            raise ValueError('Only the quoted amount can be cleared with null')
        if info.field_name == 'email':
            return LeadFields.valid_email(value)
        if info.field_name == 'phone':
            return LeadFields.valid_phone(value)
        return value

class OpportunityRequest(CleanInput):
    business_idea: str = Field(min_length=15, max_length=500)
    industry: str = Field(default='', max_length=80)
    target_audience: str = Field(default='', max_length=80)
    difficulty: Literal['', 'Beginner', 'Intermediate', 'Advanced'] = ''
    budget_range: str = Field(default='Not sure yet', max_length=100)
    technology: str = Field(default='', max_length=80)

class PrivacyDeletion(CleanInput):
    deletion_token: str = Field(min_length=40, max_length=64)

class CommunicationInput(CleanInput):
    channel: Literal['email', 'whatsapp', 'phone', 'meeting', 'internal']
    outcome: Literal['compose_opened', 'sent', 'received', 'note']
    summary: str = Field(min_length=1, max_length=3000)

class FollowUpInput(CleanInput):
    summary: str = Field(min_length=1, max_length=500)
    due_at: datetime

    @field_validator('due_at')
    @classmethod
    def aware_date(cls, value):
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError('Include a timezone for the follow-up time')
        return value.astimezone(timezone.utc)

class FollowUpUpdate(CleanInput):
    completed: bool = Field(strict=True)
