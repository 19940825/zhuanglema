from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

Platform = Literal["windows", "macos", "linux"]


class InterpretIn(BaseModel):
    query: str = Field(min_length=1, max_length=200)


class GenerateIn(BaseModel):
    slug: str = Field(min_length=1, max_length=80)
    version: str = Field(min_length=1, max_length=80)
    platform: Platform
    force: bool = False


class FeedbackIn(BaseModel):
    rating: Literal["valid", "invalid"]
    comment: str = Field(default="", max_length=2000)


class LoginIn(BaseModel):
    password: str = Field(min_length=1, max_length=200)


class PlanUpdate(BaseModel):
    markdown: str = Field(min_length=1, max_length=100000)
