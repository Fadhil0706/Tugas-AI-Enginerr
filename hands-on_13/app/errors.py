"""Error domain. Semua membawa `attempts` agar telemetry tetap lengkap saat gagal."""
from __future__ import annotations


class ProviderError(Exception):
    def __init__(self, reason: str, attempts: list | None = None):
        super().__init__(reason)
        self.reason = reason
        self.attempts = attempts or []


class ProviderUnavailable(ProviderError):
    """Error sementara yang tetap gagal setelah retry berhenti -> 503 fallback."""


class ProviderIntegrationError(ProviderError):
    """Error yang tidak layak di-retry (401, 403, 400, body rusak) -> 502."""


class InvalidProviderOutput(ProviderError):
    """Provider 200 tetapi isinya ditolak validasi service -> 502."""
