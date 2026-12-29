#!/bin/bash
# Prepare a PythonAnywhere Free account to serve Hirjo.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"

python3.13 -m pip install --user faiss-cpu==1.15.1
python3.13 - <<'PY'
from recruitshield.detector import inspect
from recruitshield.web import app

report = inspect(
    "Congratulations! Pay Rs 2500 refundable onboarding fee to start this remote job."
)
assert report["risk"] == "High Risk", report["risk"]
client = app.test_client()
health = client.get("/api/health", headers={"Host": "hirjo.pythonanywhere.com"})
assert health.status_code == 200, health.status_code
print("Hirjo live checker is ready.")
PY
