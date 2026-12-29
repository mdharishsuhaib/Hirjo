"""Local PII detection, masking, and non-identifying forensic signal extraction."""

from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import urlparse

FREE_WEBMAIL_DOMAINS = frozenset({
    "gmail.com", "yahoo.com", "yahoo.co.in", "outlook.com", "hotmail.com",
    "live.com", "proton.me", "protonmail.com", "rediffmail.com", "icloud.com",
    "ymail.com", "aol.com", "zoho.com",
})

MESSAGING_HOSTS = frozenset({
    "t.me", "telegram.me", "telegram.dog", "wa.me", "chat.whatsapp.com",
    "api.whatsapp.com", "discord.gg", "discord.com",
})

SHORTENER_HOSTS = frozenset({
    "bit.ly", "tinyurl.com", "t.co", "rb.gy", "is.gd", "cutt.ly", "shorturl.at",
})

LOOKALIKE_DOMAIN_RE = re.compile(
    r"(?:^|[.-])(?:careers|jobs|recruit(?:ment)?|hiring|talent)(?:[.-]|$)"
    r"|(?:careers|jobs|recruit|hiring)-|-(?:careers|jobs|recruit|hiring)",
    re.IGNORECASE,
)

UPI_HANDLES = (
    "okaxis", "okhdfcbank", "okicici", "oksbi", "ybl", "ibl", "axl",
    "paytm", "ptyes", "ptaxis", "pthdfc", "ptsbi", "apl", "upi",
    "fbl", "barodampay", "sbi", "icici", "hdfcbank", "kotak",
)

EMAIL_RE = re.compile(r"(?<![\w.+-])([\w.+-]+@([\w.-]+\.[a-zA-Z]{2,}))(?![\w.-])")
UPI_RE = re.compile(
    rf"(?<![\w.+-])[\w.+-]+@(?:{'|'.join(UPI_HANDLES)})\b",
    re.IGNORECASE,
)
URL_RE = re.compile(r"\b(?:https?://|www\.)[^\s<>\"']+", re.IGNORECASE)
SECRET_VALUE_RE = re.compile(
    r"(\b(?:otp|one[- ]time\s+(?:password|code)|upi\s+pin|cvv|passcode|password)\b"
    r"(?:\s*(?:is|:|=|-)\s*|\s+))([0-9]{4,8}|(?=[A-Za-z0-9@#$%!_-]*\d)[A-Za-z0-9@#$%!_-]{5,18})\b",
    re.IGNORECASE,
)
PAN_RE = re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b")
AADHAAR_RE = re.compile(r"(?<!\d)\d{4}[\s-]\d{4}[\s-]\d{4}(?!\d)|(?<!\d)\d{12}(?!\d)")
ACCOUNT_RE = re.compile(
    r"(\b(?:a/c|acct|account(?:\s+no\.?|\s+number)?|ifsc)\b\s*(?:is|:|#|-)?\s*)([A-Z0-9-]{6,20})\b",
    re.IGNORECASE,
)
PHONE_RE = re.compile(r"(?<!\d)(?:\+?\d[ -]?){9,14}\d(?!\d)")


@dataclass(frozen=True)
class RedactionResult:
    """Sanitized offer text alongside non-identifying counts and domain tags."""

    redacted_text: str
    counts: dict[str, int]
    forensic_tags: tuple[str, ...]

    @property
    def total_masked(self) -> int:
        return sum(self.counts.values())

    def to_dict(self) -> dict:
        return {
            "counts": dict(self.counts),
            "total_masked": self.total_masked,
            "forensic_tags": list(self.forensic_tags),
        }


def _classify_url(raw_url: str, tags: set[str]) -> str:
    candidate = raw_url if raw_url.lower().startswith(("http://", "https://")) else f"https://{raw_url}"
    host = (urlparse(candidate).hostname or "").lower().lstrip("www.")
    if host in MESSAGING_HOSTS or any(host.endswith(f".{m}") for m in MESSAGING_HOSTS):
        tags.add("off_platform_messaging_link")
    elif host in SHORTENER_HOSTS:
        tags.add("url_shortener_link")
    elif host:
        tags.add("external_web_link")
    if host and LOOKALIKE_DOMAIN_RE.search(host):
        tags.add("lookalike_recruitment_domain")
    return "[URL]"


def redact_text(text: str) -> RedactionResult:
    """Mask sensitive personal and financial identifiers while preserving line structure."""
    counts = {
        "email": 0,
        "upi_id": 0,
        "url": 0,
        "phone": 0,
        "secret_value": 0,
        "government_id": 0,
        "account_number": 0,
    }
    tags: set[str] = set()

    def replace_url(match: re.Match[str]) -> str:
        counts["url"] += 1
        raw = match.group(0)
        suffix = ""
        while raw and raw[-1] in ".,);:!?":
            suffix = raw[-1] + suffix
            raw = raw[:-1]
        return _classify_url(raw, tags) + suffix

    def replace_upi(match: re.Match[str]) -> str:
        counts["upi_id"] += 1
        tags.add("upi_handle_present")
        return "[UPI_ID]"

    def replace_email(match: re.Match[str]) -> str:
        counts["email"] += 1
        domain = match.group(2).lower()
        if domain in FREE_WEBMAIL_DOMAINS:
            tags.add("free_webmail_contact")
        else:
            tags.add("custom_domain_email")
        if LOOKALIKE_DOMAIN_RE.search(domain):
            tags.add("lookalike_recruitment_domain")
        return "[EMAIL]"

    def replace_secret(match: re.Match[str]) -> str:
        counts["secret_value"] += 1
        return f"{match.group(1)}[SECRET]"

    def replace_account(match: re.Match[str]) -> str:
        counts["account_number"] += 1
        return f"{match.group(1)}[ACCOUNT_NO]"

    def replace_pan(match: re.Match[str]) -> str:
        counts["government_id"] += 1
        return "[PAN_ID]"

    def replace_aadhaar(match: re.Match[str]) -> str:
        counts["government_id"] += 1
        return "[AADHAAR_ID]"

    def replace_phone(match: re.Match[str]) -> str:
        counts["phone"] += 1
        return "[PHONE]"

    sanitized = URL_RE.sub(replace_url, text)
    sanitized = UPI_RE.sub(replace_upi, sanitized)
    sanitized = EMAIL_RE.sub(replace_email, sanitized)
    sanitized = SECRET_VALUE_RE.sub(replace_secret, sanitized)
    sanitized = ACCOUNT_RE.sub(replace_account, sanitized)
    sanitized = PAN_RE.sub(replace_pan, sanitized)
    sanitized = AADHAAR_RE.sub(replace_aadhaar, sanitized)
    sanitized = PHONE_RE.sub(replace_phone, sanitized)

    return RedactionResult(
        redacted_text=sanitized,
        counts=counts,
        forensic_tags=tuple(sorted(tags)),
    )


AMOUNT_RE = re.compile(
    r"(?:₹|rs\.?|inr)\s*([0-9][0-9,]*(?:\.[0-9]+)?)",
    re.IGNORECASE,
)
CREDENTIAL_RE = re.compile(
    r"\b(?:otp|one[- ]time (?:password|code)|upi pin|password|passcode|cvv)\b",
    re.IGNORECASE,
)
PAYMENT_ACTION_RE = re.compile(
    r"\b(?:pay|transfer|deposit|remit)\b"
    r"|\b(?:send|submit)\b.{0,30}\b(?:fee|fees|deposit|payment|amount|upi|rs\.?|inr|₹)\b",
    re.IGNORECASE,
)
DISCLAIMER_RE = re.compile(
    r"\b(?:no|never|not|without|neither|avoid|beware|warning|scam|fraud|"
    r"don['’]t|doesn['’]t|won['’]t|shouldn['’]t|mustn['’]t)\b",
    re.IGNORECASE,
)


def extract_safe_features(text: str) -> dict:
    """Keep non-identifying investigation features. Do not return raw identifiers."""
    redaction = redact_text(text)
    email_domains = []
    url_hosts = []
    for match in EMAIL_RE.finditer(text):
        domain = match.group(2).lower()
        if domain not in email_domains:
            email_domains.append(domain)
    for match in URL_RE.finditer(text):
        raw = match.group(0)
        while raw and raw[-1] in ".,);:!?":
            raw = raw[:-1]
        candidate = raw if raw.lower().startswith(("http://", "https://")) else f"https://{raw}"
        host = (urlparse(candidate).hostname or "").lower().lstrip("www.")
        if host and host not in url_hosts:
            url_hosts.append(host)

    amounts = []
    credential_request_present = False
    payment_request_present = "upi_handle_present" in redaction.forensic_tags
    for line in text.splitlines() or [text]:
        for clause in re.split(r"(?<!\d)\.|\.(?!\d)|[!?;。]+", line):
            if DISCLAIMER_RE.search(clause):
                continue
            if CREDENTIAL_RE.search(clause):
                credential_request_present = True
            if PAYMENT_ACTION_RE.search(clause):
                payment_request_present = True
            for amount in AMOUNT_RE.findall(clause):
                cleaned = amount.replace(",", "")
                if cleaned not in amounts:
                    amounts.append(cleaned)

    requested_actions = []
    if payment_request_present:
        requested_actions.append("PAYMENT_REQUEST_PRESENT")
    if credential_request_present:
        requested_actions.append("CREDENTIAL_REQUEST_PRESENT")
    if "upi_handle_present" in redaction.forensic_tags:
        requested_actions.append("PAYMENT_HANDLE_PRESENT")

    return {
        "email_domains": email_domains,
        "url_hosts": url_hosts,
        "payment_handle_present": "upi_handle_present" in redaction.forensic_tags,
        "payment_request_present": payment_request_present,
        "credential_request_present": credential_request_present,
        "amounts_requested": amounts,
        "requested_actions": requested_actions,
        "forensic_tags": list(redaction.forensic_tags),
    }


def strip_identifiers_for_model(text: str) -> str:
    """Redact PII before passing text to local statistical classifiers."""
    return redact_text(text).redacted_text
