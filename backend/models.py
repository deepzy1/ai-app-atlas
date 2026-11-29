from sqlalchemy import JSON, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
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
