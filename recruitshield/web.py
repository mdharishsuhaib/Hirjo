"""HTTP API for the Hirjo job offer checker."""

from __future__ import annotations

import json
import os
import time
from collections import defaultdict, deque
from datetime import datetime, timezone

from flask import Flask, Response, abort, jsonify, request, session
from werkzeug.middleware.proxy_fix import ProxyFix

from .benchmark import run_all
from .campaign_check import campaign_overlap_report
from .dataset import RESULTS
from .detector import MAX_CHARS, inspect
from .detector_v2 import attach_investigation_signals
from .source_verification import apply_source_verification
from .evidence_collection import (
    inbox_status,
    load_batch2,
    load_inbox,
    review_queue_cases,
    public_case,
    record_adjudication,
    record_review,
)
from .evidence_validation import RESULTS_PATH, load_corpus
from .privacy import redact_text
from .report import OFFICIAL_REPORTING_CHANNELS, export_dossier
from .store import backup_store, init_store, record_audit, register_or_login, session_secret

def _behind_proxy() -> bool:
    if os.environ.get("HIRJO_BEHIND_PROXY", "").strip() == "1":
        return True
    return bool(os.environ.get("PYTHONANYWHERE_DOMAIN", "").strip())


def trusted_hosts() -> list[str]:
    hosts = ["127.0.0.1", "localhost", ".pythonanywhere.com"]
    extra = os.environ.get("HIRJO_TRUSTED_HOSTS", "")
    hosts.extend(part.strip().lower() for part in extra.split(",") if part.strip())
    return hosts


app = Flask(__name__)
app.config.update(
    TRUSTED_HOSTS=trusted_hosts(),
    MAX_CONTENT_LENGTH=MAX_CHARS * 12 + 4096,
    SECRET_KEY=session_secret(),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Strict",
    SESSION_COOKIE_SECURE=_behind_proxy(),
    SESSION_COOKIE_NAME="hirjo_reviewer",
    PREFERRED_URL_SCHEME="https" if _behind_proxy() else "http",
)
if _behind_proxy():
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_port=1)

_INSPECT_WINDOW_SEC = 60
_INSPECT_LIMIT = 30
_LOGIN_WINDOW_SEC = 60
_LOGIN_LIMIT = 10
_inspect_hits: dict[str, deque[float]] = defaultdict(deque)
_login_hits: dict[str, deque[float]] = defaultdict(deque)
_started_at = time.time()
_monitor = {"requests": 0, "inspect_requests": 0, "error_responses": 0}


@app.after_request
def private_response(response):
    _monitor["requests"] += 1
    if response.status_code >= 400:
        _monitor["error_responses"] += 1
    response.headers.update({
        "Cache-Control": "no-store",
        "Referrer-Policy": "no-referrer",
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "Content-Security-Policy": (
            "default-src 'self'; object-src 'none'; base-uri 'none'; "
            "frame-ancestors 'none'; form-action 'none'"
        ),
    })
    return response


def _check_origin() -> None:
    expected = request.host_url.rstrip("/")
    origin = request.headers.get("Origin", expected)
    if origin != expected:
        abort(403)


def _rate_limit(bucket: dict[str, deque[float]], limit: int, window_sec: int) -> None:
    now = time.time()
    key = request.remote_addr or "local"
    hits = bucket[key]
    while hits and now - hits[0] > window_sec:
        hits.popleft()
    if len(hits) >= limit:
        abort(429)
    hits.append(now)


def _rate_limit_inspect() -> None:
    _rate_limit(_inspect_hits, _INSPECT_LIMIT, _INSPECT_WINDOW_SEC)


def _rate_limit_login() -> None:
    _rate_limit(_login_hits, _LOGIN_LIMIT, _LOGIN_WINDOW_SEC)


def _require_reviewer() -> str:
    reviewer_id = session.get("reviewer_id")
    if not reviewer_id:
        abort(401)
    return reviewer_id


def _run_inspection(text: str) -> dict:
    try:
        report = inspect(text)
    except FileNotFoundError:
        report = inspect(text, rules_only=True)
        report["ranking_skipped"] = "Local model unavailable. Only message rules were checked."
    attached = attach_investigation_signals(text, report)
    if app.testing:
        return apply_source_verification(
            text,
            attached,
            search=lambda _query: [],
            fetch=lambda _url: "",
        )
    return apply_source_verification(text, attached)


def _validation_status() -> dict:
    inbox = inbox_status()
    corpus = load_corpus()
    overlap = campaign_overlap_report()
    completed = 0
    for case in load_inbox().get("cases") or []:
        completed += min(len(case.get("reviews") or []), 2)
    corpus_cases = corpus.get("cases") or []
    if completed == 0 and corpus_cases:
        completed = sum(len(case.get("reviewer_labels") or []) for case in corpus_cases)
    scored = len(corpus_cases)
    performance = "Not measured"
    completion_note = (
        "Hirjo is not complete. Independent reviewer labels and a separate "
        "real-world report are still required."
    )
    if scored:
        performance = "Preliminary holdout measurement"
        completion_note = (
            "Hirjo is not complete. A preliminary reviewer-referenced real-world "
            "holdout measurement is available. It is not a general fraud-detection "
            "accuracy claim."
        )
        try:
            report = json.loads(RESULTS_PATH.read_text(encoding="utf-8"))
            if report.get("status") != "evaluated":
                performance = "Not measured"
        except (OSError, json.JSONDecodeError):
            performance = "Preliminary holdout measurement"
    return {
        "synthetic_cases": 1000,
        "collected_count": inbox["collected_count"],
        "reviewer_labels_completed": completed,
        "reviewer_labels_required": inbox["collected_count"] * 2,
        "scored_realworld_cases": scored,
        "realworld_performance": performance,
        "detector_rules": "Frozen",
        "live_detector": "v1",
        "detector_v2": "Non-live",
        "priority2_signals": "Live",
        "campaign_overlap_ready": overlap["ready_for_split_assignment"],
        "completion_note": completion_note,
    }


@app.errorhandler(400)
@app.errorhandler(401)
@app.errorhandler(403)
@app.errorhandler(404)
@app.errorhandler(413)
@app.errorhandler(429)
@app.errorhandler(500)
def json_error(error):
    code = getattr(error, "code", 500)
    messages = {
        400: "The request could not be processed.",
        401: "Sign in as a reviewer to continue.",
        403: "This request was refused.",
        404: "That page was not found.",
        413: "The submitted text is too large.",
        429: "Too many requests were made. Wait a minute and try again.",
        500: "The checker could not complete this request.",
    }
    if request.path.startswith("/api/"):
        return jsonify(error=messages.get(code, messages[500])), code
    return messages.get(code, messages[500]), code


@app.get("/")
def index():
    return app.send_static_file("index.html")


@app.get("/favicon.ico")
def favicon():
    return app.send_static_file("favicon.ico")


@app.get("/status")
def status_page():
    return app.send_static_file("status.html")


@app.get("/evidence-review")
def evidence_review_page():
    return app.send_static_file("evidence_review.html")


@app.get("/api/health")
def health():
    return jsonify(status="ok", service="hirjo", detector_rules="frozen", live_detector="v1", v2_promoted=False)


@app.get("/api/monitor")
def monitor():
    return jsonify({
        "status": "ok",
        "uptime_seconds": int(time.time() - _started_at),
        "requests": _monitor["requests"],
        "inspect_requests": _monitor["inspect_requests"],
        "error_responses": _monitor["error_responses"],
        "stores_offer_text": False,
        "detector_rules": "frozen",
        "live_detector": "v1",
    })


@app.get("/api/status")
def status():
    return jsonify(_validation_status())


@app.post("/api/evidence/login")
def evidence_login():
    _check_origin()
    _rate_limit_login()
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return jsonify(error="Enter a reviewer identifier and passphrase."), 400
    try:
        result = register_or_login(str(body.get("reviewer_id", "")), str(body.get("passphrase", "")))
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
    session["reviewer_id"] = result["reviewer_id"]
    return jsonify(result)


@app.post("/api/evidence/logout")
def evidence_logout():
    _check_origin()
    session.clear()
    return jsonify(status="signed_out")


@app.get("/api/evidence/inbox")
def evidence_inbox():
    reviewer_id = session.get("reviewer_id")
    inbox = load_inbox()
    batch = inbox_status(load_batch2())
    status = inbox_status(inbox)
    status["pending_batch_count"] = batch["collected_count"]
    status["pending_batch_review_count"] = batch["pending_review_count"]
    return jsonify({
        "status": status,
        "signed_in_as": reviewer_id,
        "cases": [public_case(case, reviewer_id) for case in review_queue_cases()],
    })


@app.post("/api/evidence/review")
def evidence_review():
    _check_origin()
    reviewer_id = _require_reviewer()
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return jsonify(error="Enter a case and label."), 400
    if str(body.get("reviewer_id", reviewer_id)).strip() not in ("", reviewer_id):
        return jsonify(error="Sign in as the reviewer who is submitting this label."), 403
    try:
        case = record_review(
            str(body.get("case_id", "")),
            reviewer_id,
            str(body.get("label", "")),
            str(body.get("reasoning", "")),
            str(body.get("supporting_evidence", "")),
        )
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
    record_audit("review_submitted", {"case_id": case["case_id"], "reviewer_id": reviewer_id})
    return jsonify(case)


@app.post("/api/evidence/adjudicate")
def evidence_adjudicate():
    _check_origin()
    adjudicator_id = _require_reviewer()
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return jsonify(error="Enter a case, label and reasoning."), 400
    try:
        case = record_adjudication(
            str(body.get("case_id", "")),
            adjudicator_id,
            str(body.get("label", "")),
            str(body.get("reasoning", "")),
        )
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
    record_audit("adjudication_submitted", {"case_id": case["case_id"], "adjudicator_id": adjudicator_id})
    return jsonify(case)


@app.post("/api/evidence/backup")
def evidence_backup():
    _check_origin()
    _require_reviewer()
    return jsonify(backup_store())


@app.post("/api/inspect")
def inspect_offer():
    _check_origin()
    _rate_limit_inspect()
    body = request.get_json(silent=True)
    if not isinstance(body, dict) or not isinstance(body.get("text"), str):
        return jsonify(error="Enter the offer as text."), 400
    text = body["text"]
    if not text.strip() or len(text) > MAX_CHARS:
        return jsonify(error="Enter between 1 and 30,000 characters."), 400
    report = _run_inspection(text)
    report["official_reporting_channels"] = OFFICIAL_REPORTING_CHANNELS
    _monitor["inspect_requests"] += 1
    return jsonify(report)


@app.post("/api/report/export")
def export_report():
    _check_origin()
    body = request.get_json(silent=True)
    if not isinstance(body, dict) or not isinstance(body.get("report"), dict):
        return jsonify(error="Missing investigation report payload."), 400
    fmt = str(body.get("format", "txt")).lower()
    if fmt not in ("txt", "md", "json", "pdf"):
        return jsonify(error="Unsupported export format."), 400
    checklist = body.get("checklist") if isinstance(body.get("checklist"), list) else None
    payload, mimetype, filename = export_dossier(body["report"], fmt=fmt, checklist=checklist)
    return Response(
        payload,
        mimetype=mimetype,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.get("/api/benchmark")
def get_benchmark():
    ablation_file = RESULTS / "ablation_study.json"
    if ablation_file.exists():
        data = json.loads(ablation_file.read_text(encoding="utf-8"))
    else:
        data = run_all()
    return jsonify(data)


@app.post("/api/pilot-feedback")
def record_pilot_feedback():
    """Validate and format an opt-in, PII-free user pilot feedback entry for download."""
    _check_origin()
    body = request.get_json(silent=True)
    if not isinstance(body, dict) or body.get("consent") is not True:
        return jsonify(error="Explicit participant consent is required."), 400
    try:
        clarity = int(body.get("clarity_rating", 0))
        usefulness = int(body.get("usefulness_rating", 0))
        trust = int(body.get("trust_rating", 0))
    except (TypeError, ValueError):
        return jsonify(error="Ratings must be integers from 1 to 5."), 400
    if not all(1 <= val <= 5 for val in (clarity, usefulness, trust)):
        return jsonify(error="All ratings must be between 1 and 5."), 400

    notes = redact_text(str(body.get("notes", ""))[:1000]).redacted_text.strip()
    scenario_type = str(body.get("scenario_type", "general"))[:60]
    entry = {
        "submitted_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "consent_confirmed": True,
        "scenario_type": scenario_type,
        "ratings": {
            "clarity": clarity,
            "usefulness": usefulness,
            "trust_calibration": trust,
        },
        "notes_redacted": notes,
    }
    return jsonify(entry)


init_store()


if __name__ == "__main__":
    host = os.environ.get("HIRJO_HOST", "127.0.0.1")
    port = int(os.environ.get("HIRJO_PORT", "8765"))
    app.run(host=host, port=port, debug=False, threaded=False)
