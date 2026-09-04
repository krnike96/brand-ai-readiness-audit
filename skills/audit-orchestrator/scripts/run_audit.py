"""Entrypoint for the brand AI-readiness audit marketplace.

Callable two ways, so the invoking agent can use whichever its
environment supports:

1. As a subprocess: ``python3 run_audit.py <url>`` — prints the final
   JSON report to stdout, and ONLY the JSON report (no other output on
   stdout; diagnostics go to stderr) so a calling agent can safely
   capture and parse stdout directly.
2. As an importable function: ``from run_audit import run_audit;
   report = run_audit("https://example.com")`` — returns the report as
   a Python dict (already JSON-serializable), for an agent that
   executes Python directly rather than shelling out.
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlparse

DEFAULT_SCHEME = "https"


def validate_url(url: str) -> str:
    """Validates and normalizes the input URL.

    Raises ValueError with a clear, agent-readable message on invalid
    input (missing scheme, empty string, etc.) rather than letting a
    downstream component fail confusingly.

    A bare domain (e.g. ``example.com``) is automatically normalized to
    ``https://example.com``.
    """
    if not url or not isinstance(url, str) or not url.strip():
        msg = "URL must be a non-empty string."
        raise ValueError(msg)

    cleaned = url.strip()

    # Normalize bare domains (no scheme)
    if "://" not in cleaned:
        cleaned = f"{DEFAULT_SCHEME}://{cleaned}"

    parsed = urlparse(cleaned)

    if parsed.scheme not in ("http", "https"):
        msg = f"URL scheme must be http or https, got '{parsed.scheme}'."
        raise ValueError(msg)

    if not parsed.netloc:
        msg = f"URL must have a valid domain/netloc, got '{cleaned}'."
        raise ValueError(msg)

    return cleaned


def _current_utc_iso() -> str:
    """Returns the current UTC time as an ISO 8601 string."""
    return datetime.now(tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def run_audit(url: str) -> dict[str, Any]:
    """Runs a full brand AI-readiness audit against the given URL.

    Returns a dict matching the fixed report schema (see
    ``references/report_schema.json``). This is currently a placeholder
    implementation — full crawl orchestration, per-skill invocation,
    and finding aggregation are implemented in subsequent steps
    (tracked in ``references/procedure_notes.md``). This placeholder
    still returns a schema-valid, honest report: zero findings, and a
    status field explicitly stating orchestration is incomplete,
    rather than fabricating results or crashing.
    """
    validated_url = validate_url(url)

    # PLACEHOLDER: real crawl + per-skill invocation + aggregation
    # land in Steps 18-20. This intentionally returns a minimal,
    # honest, schema-valid report so the entrypoint contract itself
    # (subprocess + import calling conventions, stdout discipline,
    # exit codes) is fully working and testable now.
    return {
        "site": validated_url,
        "audited_at": _current_utc_iso(),
        "summary": {"total_findings": 0, "critical": 0, "high": 0, "medium": 0},
        "findings": [],
        "audit_confidence": "low",
        "skills_run": [],
        "_placeholder_notice": (
            "Orchestration not yet implemented — see references/"
            "procedure_notes.md. This is a scaffolding response, not "
            "a real audit result."
        ),
    }


def main() -> int:
    """CLI entrypoint. Prints ONLY the JSON report to stdout.

    Exit code 0 on success (even a placeholder result is a success at
    this stage), 1 on invalid input or an unhandled error, with the
    error message on stderr, never stdout.
    """
    if len(sys.argv) < 2:
        print("Error: missing required URL argument.", file=sys.stderr)
        print("Usage: python3 run_audit.py <url>", file=sys.stderr)
        return 1

    url = sys.argv[1]

    try:
        report = run_audit(url)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    except Exception as exc:  # noqa: BLE001
        print(f"Unexpected error: {exc}", file=sys.stderr)
        return 1

    # Stdout contains ONLY the JSON report — no other text.
    json.dump(report, sys.stdout, indent=2)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
