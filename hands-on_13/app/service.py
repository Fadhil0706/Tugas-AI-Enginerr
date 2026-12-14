"""Service: menyusun prompt, memanggil adapter, memvalidasi tema dan ID bukti."""
from __future__ import annotations

import json
from dataclasses import dataclass

from pydantic import ValidationError

from .errors import InvalidProviderOutput
from .schemas import ProviderThemes, ReviewInsightsRequest, Theme

SYSTEM_PROMPT = (
    "Kamu analis ulasan produk. Kelompokkan ulasan menjadi tema. Balas HANYA JSON: "
    '{"themes":[{"theme":str,"sentiment":"positive|negative|mixed|neutral",'
    '"summary":str,"evidence_ids":[id ulasan]}]}. Gunakan hanya ID ulasan yang diberikan.'
)


@dataclass
class ServiceResult:
    themes: list[Theme]
    attempts: list


def build_messages(body: ReviewInsightsRequest) -> list[dict]:
    lines = "\n".join(f"[{r.id}] {r.text}" for r in body.reviews)
    return [{"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"Produk: {body.product_id}\nUlasan:\n{lines}"}]


def parse_and_validate(content: str, valid_ids: set[str]) -> list[Theme]:
    try:
        data = json.loads(content)
    except (TypeError, ValueError):
        raise InvalidProviderOutput("malformed_json")
    try:
        parsed = ProviderThemes.model_validate(data)
    except ValidationError:
        raise InvalidProviderOutput("schema_mismatch")
    for t in parsed.themes:
        if not set(t.evidence_ids) <= valid_ids:
            raise InvalidProviderOutput("foreign_evidence_id")
    return parsed.themes


class ReviewInsightsService:
    def __init__(self, adapter):
        self._adapter = adapter

    @property
    def model_id(self) -> str:
        return self._adapter.model_id

    def analyze(self, request_id: str, body: ReviewInsightsRequest) -> ServiceResult:
        result = self._adapter.chat(request_id, build_messages(body))
        try:
            themes = parse_and_validate(result.content, {r.id for r in body.reviews})
        except InvalidProviderOutput as exc:
            exc.attempts = result.attempts
            raise
        return ServiceResult(themes, result.attempts)
