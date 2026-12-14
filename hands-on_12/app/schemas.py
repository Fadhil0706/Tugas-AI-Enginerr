"""Model Pydantic: kontrak request dan response untuk Product Review Insights."""
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints, model_validator

# String yang di-strip lalu tidak boleh kosong -> "   " ditolak sebagai kosong.
ReviewId = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)]
ReviewText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
ProductId = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)]
ThemeName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]

MAX_REVIEWS = 100  # asumsi: batas ukuran koleksi, perlu disetujui stakeholder
MAX_THEMES = 3


class ReviewInput(BaseModel):
    """Satu ulasan dari klien."""

    review_id: ReviewId
    text: ReviewText


class InsightRequest(BaseModel):
    """Body request POST /api/v1/review-insights."""

    product_id: ProductId
    reviews: list[ReviewInput] = Field(min_length=1, max_length=MAX_REVIEWS)

    @model_validator(mode="after")
    def review_ids_must_be_unique(self):
        ids = [r.review_id for r in self.reviews]
        duplicates = sorted({i for i in ids if ids.count(i) > 1})
        if duplicates:
            raise ValueError(
                "review_id harus unik dalam satu request; duplikat: " + ", ".join(duplicates)
            )
        return self


class Theme(BaseModel):
    """Satu tema beserta ID ulasan yang menjadi buktinya."""

    name: ThemeName
    supporting_review_ids: list[str] = Field(min_length=1)


class ThemeCandidates(BaseModel):
    """Bentuk yang diharapkan dari JSON kandidat model (belum tepercaya)."""

    themes: list[Theme] = Field(max_length=MAX_THEMES)


class InsightResponse(BaseModel):
    """Kontrak response 200."""

    product_id: str
    themes: list[Theme] = Field(max_length=MAX_THEMES)  # boleh kosong
    summary_status: Literal["completed"]


class ErrorResponse(BaseModel):
    """Bentuk body error 502/503 (ringkas dan aman)."""

    detail: str
    error_code: str
