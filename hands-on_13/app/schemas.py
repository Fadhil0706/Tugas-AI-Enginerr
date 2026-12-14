"""Skema request/response. Ganti dengan skema Hands-on 12 milikmu bila berbeda."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator


class ReviewIn(BaseModel):
    id: str = Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_\-]+$")
    text: str = Field(min_length=1, max_length=2000)

    @field_validator("text")
    @classmethod
    def _not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("text tidak boleh kosong")
        return v


class ReviewInsightsRequest(BaseModel):
    product_id: str = Field(min_length=1, max_length=64)
    reviews: list[ReviewIn] = Field(min_length=1, max_length=50)

    @model_validator(mode="after")
    def _unique_ids(self):
        ids = [r.id for r in self.reviews]
        if len(ids) != len(set(ids)):
            raise ValueError("id ulasan harus unik")
        return self


class Theme(BaseModel):
    theme: str = Field(min_length=1, max_length=120)
    sentiment: Literal["positive", "negative", "mixed", "neutral"]
    summary: str = Field(min_length=1, max_length=500)
    evidence_ids: list[str] = Field(min_length=1)


class ProviderThemes(BaseModel):
    themes: list[Theme] = Field(min_length=1, max_length=10)


class InsightsResponse(BaseModel):
    request_id: str
    themes: list[Theme]
