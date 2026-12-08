"""Active PII & sensitive-data redaction pipeline for logs, traces, and memory.

Supports two layers of defense:
1. Optional Google Cloud Sensitive Data Protection (Cloud DLP) API via
   `google.cloud.dlp_v2.DlpServiceClient.deidentify_content` when
   `ENABLE_CLOUD_DLP=true` and `GOOGLE_CLOUD_PROJECT` is configured.
2. Deterministic local pattern redactor (always active locally and as a
   fail-safe fallback) scrubbing emails, phone numbers, SSNs, credit cards
   (Luhn-checked), brokerage/IBAN account numbers, IPv4 addresses, and API keys.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class RedactionResult:
    """Outcome of scrubbing a text payload."""

    redacted_text: str
    redacted_types: tuple[str, ...]
    used_cloud_dlp: bool

    @property
    def had_pii(self) -> bool:
        return len(self.redacted_types) > 0


_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "API_KEY",
        re.compile(r"\b(?:AIza[0-9A-Za-z\-_]{20,}|sk-[0-9A-Za-z]{20,}|ghp_[0-9A-Za-z]{20,})\b"),
    ),
    (
        "EMAIL_ADDRESS",
        re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b"),
    ),
    (
        "US_SSN",
        re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
    ),
    (
        "IBAN",
        re.compile(r"\b[A-Z]{2}\d{2}[A-Z0-9]{11,30}\b"),
    ),
    (
        "BROKERAGE_ACCOUNT_ID",
        re.compile(r"\b(?:ACCT|ACCOUNT|PORTFOLIO)[-#:\s]?\d{6,14}\b", re.IGNORECASE),
    ),
    (
        "PHONE_NUMBER",
        re.compile(r"(?<!\w)(?:\+?\d{1,3}[\s.\-]?)?(?:\(\d{3}\)|\d{3})[\s.\-]\d{3}[\s.\-]\d{4}(?!\w)"),
    ),
    (
        "IPV4_ADDRESS",
        re.compile(r"\b(?:(?:25[0-5]|2[0-4]\d|[01]?\d\d?)\.){3}(?:25[0-5]|2[0-4]\d|[01]?\d\d?)\b"),
    ),
)

_CREDIT_CARD_CANDIDATE = re.compile(r"\b(?:\d[ \-]*?){13,19}\b")


def _passes_luhn(digits: str) -> bool:
    """Validate candidate credit card numbers using the Luhn checksum."""
    if not (13 <= len(digits) <= 19) or not digits.isdigit():
        return False
    total = 0
    reverse_digits = digits[::-1]
    for idx, ch in enumerate(reverse_digits):
        n = int(ch)
        if idx % 2 == 1:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return total % 10 == 0


class PIIRedactor:
    """Scrubs sensitive data before anything is logged, traced, or stored in memory."""

    CLOUD_DLP_INFO_TYPES: tuple[str, ...] = (
        "EMAIL_ADDRESS",
        "PHONE_NUMBER",
        "US_SOCIAL_SECURITY_NUMBER",
        "CREDIT_CARD_NUMBER",
        "IBAN_CODE",
        "PERSON_NAME",
        "IP_ADDRESS",
    )

    def __init__(
        self,
        *,
        enable_cloud_dlp: bool | None = None,
        project_id: str | None = None,
        dlp_client: Any | None = None,
    ) -> None:
        self.project_id = project_id or os.getenv("GOOGLE_CLOUD_PROJECT", "").strip()
        if enable_cloud_dlp is None:
            self.enable_cloud_dlp = (
                os.getenv("ENABLE_CLOUD_DLP", "false").lower() == "true"
            )
        else:
            self.enable_cloud_dlp = enable_cloud_dlp
        self._dlp_client = dlp_client

    def _deidentify_with_cloud_dlp(self, text: str) -> str | None:
        """Attempt de-identification via Google Cloud Sensitive Data Protection (DLP)."""
        if not (self.enable_cloud_dlp and self.project_id):
            return None
        try:
            client = self._dlp_client
            if client is None:
                from google.cloud import dlp_v2  # type: ignore[import-untyped]

                client = dlp_v2.DlpServiceClient()
                self._dlp_client = client

            parent = f"projects/{self.project_id}/locations/global"
            inspect_config = {
                "info_types": [{"name": name} for name in self.CLOUD_DLP_INFO_TYPES]
            }
            deidentify_config = {
                "info_type_transformations": {
                    "transformations": [
                        {
                            "primitive_transformation": {
                                "replace_with_info_type_config": {}
                            }
                        }
                    ]
                }
            }
            response = client.deidentify_content(
                request={
                    "parent": parent,
                    "deidentify_config": deidentify_config,
                    "inspect_config": inspect_config,
                    "item": {"value": text},
                }
            )
            return str(response.item.value)
        except Exception:  # noqa: BLE001
            # Fail safe: fall back immediately to deterministic local scrubbing.
            return None

    def redact_text(self, text: str) -> RedactionResult:
        """Scrub PII and credentials from a raw string."""
        if not text:
            return RedactionResult(redacted_text=text, redacted_types=(), used_cloud_dlp=False)

        found_types: list[str] = []
        working = text
        used_dlp = False

        dlp_output = self._deidentify_with_cloud_dlp(working)
        if dlp_output is not None and dlp_output != working:
            working = dlp_output
            used_dlp = True
            found_types.append("CLOUD_DLP_TRANSFORMED")

        # Always apply deterministic local scrubbers as defense-in-depth.
        def _replace_cc(match: re.Match[str]) -> str:
            raw = match.group(0)
            digits = re.sub(r"[^0-9]", "", raw)
            if _passes_luhn(digits):
                if "CREDIT_CARD_NUMBER" not in found_types:
                    found_types.append("CREDIT_CARD_NUMBER")
                return "[REDACTED_CREDIT_CARD]"
            return raw

        working = _CREDIT_CARD_CANDIDATE.sub(_replace_cc, working)

        for label, pattern in _PATTERNS:
            if pattern.search(working):
                working = pattern.sub(f"[REDACTED_{label}]", working)
                if label not in found_types:
                    found_types.append(label)

        return RedactionResult(
            redacted_text=working,
            redacted_types=tuple(found_types),
            used_cloud_dlp=used_dlp,
        )

    def redact_value(self, value: Any) -> Any:
        """Recursively scrub strings inside dicts, lists, and tuples."""
        if isinstance(value, str):
            return self.redact_text(value).redacted_text
        if isinstance(value, dict):
            return {k: self.redact_value(v) for k, v in value.items()}
        if isinstance(value, list):
            return [self.redact_value(item) for item in value]
        if isinstance(value, tuple):
            return tuple(self.redact_value(item) for item in value)
        return value


_DEFAULT_REDACTOR = PIIRedactor()


def get_pii_redactor() -> PIIRedactor:
    """Return the shared default PIIRedactor instance."""
    return _DEFAULT_REDACTOR
