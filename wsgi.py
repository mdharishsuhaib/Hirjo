"""PythonAnywhere WSGI entry for the public Hirjo checker."""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
os.chdir(ROOT)
os.environ.setdefault("HIRJO_BEHIND_PROXY", "1")

from recruitshield.web import app as application
