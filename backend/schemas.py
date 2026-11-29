import re
from typing import Literal
from pydantic import BaseModel, Field, field_validator

Theme = Literal['blue','purple','black','white','pink','gold','green','teal','indigo','rose','amber','slate']

class Login(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=10, max_length=128)

    @field_validator('email')
    @classmethod
    def valid_email(cls, value):
        value = value.strip().lower()
        if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', value):
            raise ValueError('Enter a valid email address')
        return value

class Register(Login):
    name: str = Field(min_length=1, max_length=80)

    @field_validator('name')
    @classmethod
    def valid_name(cls, value):
        if not value.strip(): raise ValueError('Enter your name')
        return value.strip()

class Preferences(BaseModel):
    theme: Theme

class Progress(BaseModel):
    status: Literal['started', 'completed']
