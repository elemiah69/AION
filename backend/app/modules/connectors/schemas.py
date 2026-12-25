"""Schémas des connexions et de l'agenda."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class GoogleConnectionOut(BaseModel):
    configured: bool  # la plateforme a des identifiants Google
    status: Literal["disconnected", "active", "expired"]
    email: str | None = None
    calendar: bool = False
    gmail: bool = False
    connected_at: datetime | None = None


class AuthorizationOut(BaseModel):
    authorization_url: str


class GoogleCallbackIn(BaseModel):
    state: str = Field(min_length=1, max_length=2000)
    code: str = Field(min_length=1, max_length=2000)


class EventOut(BaseModel):
    title: str
    start: datetime
    end: datetime
    all_day: bool
    calendar: str
    location: str
    link: str


class AgendaOut(BaseModel):
    timezone: str
    events: list[EventOut]
    truncated: bool
