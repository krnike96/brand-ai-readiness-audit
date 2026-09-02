"""Headless-render capability probe module."""

from dataclasses import dataclass
import shutil
import subprocess
import threading
from typing import Optional


@dataclass
class RenderCapability:
    available: bool
    binary_path: Optional[str] = None
    binary_name: Optional[str] = None
    reason: Optional[str] = None  # populated when unavailable, explains why


_CACHE_LOCK = threading.Lock()
_CACHED_CAPABILITY: Optional[RenderCapability] = None


def _do_probe() -> RenderCapability:
    candidates = [
        "chromium",
        "chromium-browser",
        "google-chrome",
        "google-chrome-stable",
    ]
    tested_reasons = []

    for candidate in candidates:
        binary_path = shutil.which(candidate)
        if not binary_path:
            continue

        try:
            proc = subprocess.run(
                [binary_path, "--headless", "--dump-dom", "about:blank"],
                timeout=5,
                capture_output=True,
                text=True,
            )
            if proc.returncode == 0:
                return RenderCapability(
                    available=True,
                    binary_path=binary_path,
                    binary_name=candidate,
                )
            else:
                tested_reasons.append(
                    f"Binary '{candidate}' at '{binary_path}' exited with status {proc.returncode}"
                )
        except subprocess.TimeoutExpired:
            tested_reasons.append(
                f"Binary '{candidate}' at '{binary_path}' timed out during execution"
            )
        except Exception as e:
            tested_reasons.append(
                f"Binary '{candidate}' at '{binary_path}' failed to execute: {str(e)}"
            )

    if tested_reasons:
        reason = "Headless browser binaries found but not runnable: " + "; ".join(tested_reasons)
    else:
        reason = (
            "No Chromium/Chrome binary found on PATH (searched: "
            + ", ".join(candidates)
            + ")"
        )

    return RenderCapability(available=False, reason=reason)


def probe_render_capability(force_recheck: bool = False) -> RenderCapability:
    """Returns cached result after first call unless force_recheck=True."""
    global _CACHED_CAPABILITY
    with _CACHE_LOCK:
        if _CACHED_CAPABILITY is not None and not force_recheck:
            return _CACHED_CAPABILITY

    res = _do_probe()

    with _CACHE_LOCK:
        _CACHED_CAPABILITY = res
        return _CACHED_CAPABILITY
