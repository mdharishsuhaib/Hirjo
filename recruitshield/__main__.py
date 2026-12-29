"""Triage one offer from standard input. No URL fetching or submissions."""

import argparse
import json
import sys

from .detector import MAX_CHARS, inspect


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rules-only", action="store_true", help="skip trained model ranking")
    parser.add_argument("--detector", choices=("v1", "v2"), default="v1", help="detector version")
    args = parser.parse_args()
    if sys.stdin.isatty():
        eof = "Ctrl+Z then Enter" if sys.platform == "win32" else "Ctrl+D"
        print(f"Paste a redacted offer, then on a new line press {eof}.", file=sys.stderr)
    else:
        sys.stdin.reconfigure(encoding="utf-8")
    try:
        report = inspect(sys.stdin.read(MAX_CHARS + 1), rules_only=args.rules_only, version=args.detector)
    except (ValueError, FileNotFoundError) as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
