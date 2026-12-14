"""Inisialisasi FastAPI, registrasi route, dan pemetaan kegagalan -> status HTTP."""
import logging

from dotenv import load_dotenv
from fastapi import APIRouter, FastAPI
from fastapi.responses import JSONResponse

from app.schemas import ErrorResponse, InsightRequest, InsightResponse
from app.services.insights import (
    UpstreamBadResponseError,
    UpstreamUnavailableError,
    build_insights,
)

load_dotenv()  # baca .env lokal (tidak di-commit) bila ada
logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

app = FastAPI(title="Product Review Insights API")
router = APIRouter(prefix="/api/v1", tags=["review-insights"])


@router.post(
    "/review-insights",
    response_model=InsightResponse,
    responses={
        502: {"model": ErrorResponse, "description": "Hasil layanan AI tidak dapat digunakan."},
        503: {"model": ErrorResponse, "description": "Layanan AI tidak tersedia."},
    },
)
def review_insights(payload: InsightRequest):
    # Route tipis: validasi request (422) dilakukan Pydantic sebelum fungsi ini jalan.
    return build_insights(payload)


app.include_router(router)


@app.exception_handler(UpstreamBadResponseError)
def handle_bad_response(_request, exc: UpstreamBadResponseError):
    return JSONResponse(
        status_code=502, content={"detail": str(exc), "error_code": "upstream_invalid_output"}
    )


@app.exception_handler(UpstreamUnavailableError)
def handle_unavailable(_request, exc: UpstreamUnavailableError):
    return JSONResponse(
        status_code=503, content={"detail": str(exc), "error_code": "upstream_unavailable"}
    )
