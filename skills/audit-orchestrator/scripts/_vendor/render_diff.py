"""Capability-aware render-gap detector script for crawl-render-audit skill."""

from dataclasses import dataclass
import subprocess
from typing import Optional
from bs4 import BeautifulSoup

from shared.http_client import HttpClient
from shared.render_capability import probe_render_capability


@dataclass
class RenderDiffResult:
    static_text_length: int
    rendered_text_length: Optional[int]  # None if rendering unavailable/failed
    render_gap_detected: bool
    confidence: str  # "high" | "low"
    method: str  # "real_render" | "static_heuristic" | "none"
    status: str  # "ok" | "partial" | "failed"
    reason: Optional[str] = None


def audit_render_gap(
    url: str,
    client: HttpClient,
    html: Optional[str] = None,
) -> RenderDiffResult:
    """Audits page for client-side rendering gaps.

    Branches on probe_render_capability(): uses real headless render diff if available,
    or static-heuristic fallback if unavailable/failed. Never raises unhandled exceptions.
    """
    try:
        # Step 1: Obtain static HTML content
        if html is None or not isinstance(html, str) or not html.strip():
            fetch_res = client.fetch(url)
            if fetch_res.status != "ok" or not fetch_res.text:
                return RenderDiffResult(
                    static_text_length=0,
                    rendered_text_length=None,
                    render_gap_detected=False,
                    confidence="low",
                    method="none",
                    status="failed",
                    reason=f"Initial page fetch failed: status='{fetch_res.status}', reason='{fetch_res.reason}'",
                )
            html = fetch_res.text

        # Extract static text length
        try:
            static_soup = BeautifulSoup(html, "lxml")
            static_text = static_soup.get_text().strip()
        except Exception:
            static_text = ""
        static_text_len = len(static_text)

        # Step 2: Check render capability
        cap = probe_render_capability()

        # Step 3: Attempt real render path if available
        if cap.available and cap.binary_path:
            try:
                proc = subprocess.run(
                    [cap.binary_path, "--headless", "--dump-dom", url],
                    timeout=10,
                    capture_output=True,
                    text=True,
                )
                if proc.returncode == 0 and proc.stdout:
                    rendered_soup = BeautifulSoup(proc.stdout, "lxml")
                    rendered_text = rendered_soup.get_text().strip()
                    rendered_text_len = len(rendered_text)

                    # Both signals required: rendered >= 3x static AND static < 200
                    render_gap = (rendered_text_len >= 3 * static_text_len) and (static_text_len < 200)

                    return RenderDiffResult(
                        static_text_length=static_text_len,
                        rendered_text_length=rendered_text_len,
                        render_gap_detected=render_gap,
                        confidence="high",
                        method="real_render",
                        status="ok",
                    )
            except Exception:
                # Degrade to static heuristic fallback if real render invocation fails
                pass

        # Step 4: Static-heuristic fallback path
        raw_len = max(len(html), 1)
        text_ratio = static_text_len / raw_len

        # Signal 1: Sparsity (static text < 200 AND text-to-markup ratio < 0.15)
        is_sparse = (static_text_len < 200) and (text_ratio < 0.15)

        # Signal 2: Large inline JS bundle or multiple external scripts with sparse text
        has_large_bundle = False
        try:
            static_soup = BeautifulSoup(html, "lxml")
            scripts = static_soup.find_all("script")
            external_scripts = 0
            for script in scripts:
                stype = (script.get("type") or "").lower()
                if "ld+json" in stype:
                    continue
                if script.get("src"):
                    external_scripts += 1
                else:
                    stext = script.string or script.get_text() or ""
                    if len(stext) >= 5000:
                        has_large_bundle = True
                        break
            if external_scripts >= 2 and static_text_len < 200:
                has_large_bundle = True
        except Exception:
            pass

        # Both signals required for static heuristic gap detection
        heuristic_gap = is_sparse and has_large_bundle

        return RenderDiffResult(
            static_text_length=static_text_len,
            rendered_text_length=None,
            render_gap_detected=heuristic_gap,
            confidence="low",
            method="static_heuristic",
            status="ok",
        )

    except Exception as e:
        return RenderDiffResult(
            static_text_length=0,
            rendered_text_length=None,
            render_gap_detected=False,
            confidence="low",
            method="static_heuristic",
            status="partial",
            reason=f"Error during render diff: {str(e)}",
        )
