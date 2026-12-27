"""Robots.txt-aware, rate-limited, WAF-detecting HTTP client module."""

from dataclasses import dataclass
import threading
import time
from typing import Dict, Optional
import urllib.parse
import urllib.robotparser
import requests


@dataclass
class FetchResult:
    status: str  # "ok" | "skipped_robots" | "blocked" | "budget_exhausted" | "error"
    url: str
    status_code: Optional[int] = None
    text: Optional[str] = None
    headers: Optional[Dict[str, str]] = None
    reason: Optional[str] = None


CHALLENGE_MARKERS = [
    "attention required",
    "checking your browser",
    "captcha",
    "access denied",
    "pardon our interruption",
    "just a moment...",
    "verify you are a human",
    "enable javascript and cookies",
    "cloudflare ray id",
]
CHALLENGE_PAGE_HEAD_CHARS: int = 2000
MIN_CHALLENGE_MARKERS_FOR_200_OK: int = 2


def is_waf_blocked(
    status_code: Optional[int] = None,
    headers: Optional[Dict[str, str]] = None,
    text: Optional[str] = None,
) -> bool:
    """Inspect status code, headers, and body for WAF/anti-bot challenge signatures."""
    if status_code in (403, 429):
        return True

    if headers:
        headers_lower = {k.lower(): v for k, v in headers.items()}
        if "cf-ray" in headers_lower or "cf-mitigation" in headers_lower:
            if status_code != 200 or status_code is None or text is None or any(m in text.lower() for m in CHALLENGE_MARKERS):
                return True
        if "x-datadome" in headers_lower:
            return True

    if text and status_code != 200:
        text_lower = text.lower()
        for marker in CHALLENGE_MARKERS:
            if marker in text_lower:
                return True

    if text and status_code == 200:
        text_lower = text.lower()
        body_head = text_lower[:CHALLENGE_PAGE_HEAD_CHARS]
        marker_hits = sum(1 for marker in CHALLENGE_MARKERS if marker in body_head)
        if marker_hits >= MIN_CHALLENGE_MARKERS_FOR_200_OK:
            return True

    return False


class HttpClient:
    """Robots.txt-compliant, rate-limited HTTP client with budget tracking and WAF detection."""

    def __init__(
        self,
        user_agent: str = "BrandAIReadinessAudit/1.0 (read-only audit; respects robots.txt)",
        timeout: float = 8.0,
        request_budget: int = 40,
        min_delay_seconds: float = 0.3,
        max_concurrent_per_domain: int = 2,
    ):
        self.user_agent = user_agent
        self.timeout = timeout
        self.request_budget = request_budget
        self._budget_remaining = request_budget
        self.min_delay_seconds = min_delay_seconds
        self.max_concurrent_per_domain = max_concurrent_per_domain

        self._global_lock = threading.Lock()
        self._robots_cache: Dict[str, urllib.robotparser.RobotFileParser] = {}
        self._robots_unreachable: Dict[str, bool] = {}
        self._robots_unreachable_reason: Dict[str, str] = {}
        self._domain_locks: Dict[str, threading.Lock] = {}
        self._domain_semaphores: Dict[str, threading.Semaphore] = {}
        self._domain_last_request: Dict[str, float] = {}

    def requests_remaining(self) -> int:
        with self._global_lock:
            return self._budget_remaining

    def _get_domain_sync(self, domain: str):
        with self._global_lock:
            if domain not in self._domain_semaphores:
                self._domain_semaphores[domain] = threading.Semaphore(self.max_concurrent_per_domain)
            if domain not in self._domain_last_request:
                self._domain_last_request[domain] = 0.0
            if domain not in self._domain_locks:
                self._domain_locks[domain] = threading.Lock()
            return self._domain_semaphores[domain], self._domain_locks[domain]

    def _ensure_robots_checked(self, scheme: str, domain: str) -> None:
        """Ensures robots.txt for domain is fetched and cached.

        Counts against _budget_remaining. If budget is exhausted or fetch fails
        (non-200, non-404, non-410), marks domain as unreachable (fail closed).
        """
        with self._global_lock:
            if domain in self._robots_cache or domain in self._robots_unreachable:
                return

            if self._budget_remaining <= 0:
                self._robots_unreachable[domain] = True
                self._robots_unreachable_reason[domain] = "robots.txt fetch skipped — request budget exhausted"
                return

            self._budget_remaining -= 1

        robots_url = f"{scheme}://{domain}/robots.txt"
        rp = urllib.robotparser.RobotFileParser()

        try:
            resp = requests.get(
                robots_url,
                headers={"User-Agent": self.user_agent},
                timeout=min(self.timeout, 5.0),
            )
            if resp.status_code == 200:
                rp.parse(resp.text.splitlines())
                with self._global_lock:
                    self._robots_cache[domain] = rp
            elif resp.status_code in (404, 410):
                rp.parse([])
                with self._global_lock:
                    self._robots_cache[domain] = rp
            elif is_waf_blocked(
                status_code=resp.status_code,
                headers=dict(resp.headers),
                text=resp.text,
            ):
                with self._global_lock:
                    self._robots_unreachable[domain] = True
                    self._robots_unreachable_reason[domain] = (
                        f"robots.txt unreachable (blocked by WAF/anti-bot challenge, HTTP {resp.status_code})"
                    )
            else:
                with self._global_lock:
                    self._robots_unreachable[domain] = True
                    self._robots_unreachable_reason[domain] = (
                        f"robots.txt unreachable (HTTP {resp.status_code})"
                    )
        except requests.Timeout:
            with self._global_lock:
                self._robots_unreachable[domain] = True
                self._robots_unreachable_reason[domain] = (
                    "robots.txt unreachable (request timed out)"
                )
        except requests.RequestException as exc:
            with self._global_lock:
                self._robots_unreachable[domain] = True
                self._robots_unreachable_reason[domain] = (
                    f"robots.txt unreachable (network/TLS error: {exc})"
                )
        except Exception as exc:
            with self._global_lock:
                self._robots_unreachable[domain] = True
                self._robots_unreachable_reason[domain] = (
                    f"robots.txt unreachable ({exc})"
                )

    def fetch(self, url: str) -> FetchResult:
        parsed = urllib.parse.urlparse(url)
        if not parsed.scheme:
            url = "https://" + url
            parsed = urllib.parse.urlparse(url)
        scheme = parsed.scheme or "https"
        domain = parsed.netloc.lower()

        # Ensure robots.txt for domain is checked (counts against budget)
        self._ensure_robots_checked(scheme, domain)

        with self._global_lock:
            if domain in self._robots_unreachable:
                detail = self._robots_unreachable_reason.get(domain, "robots.txt unreachable")
                return FetchResult(
                    status="skipped_robots",
                    url=url,
                    reason=f"{detail} — treated as disallowed (fail-safe)",
                )

            rp = self._robots_cache.get(domain)
            if rp and not rp.can_fetch(self.user_agent, url):
                return FetchResult(
                    status="skipped_robots",
                    url=url,
                    reason=f"Disallowed by robots.txt for User-Agent '{self.user_agent}'",
                )

            if self._budget_remaining <= 0:
                return FetchResult(
                    status="budget_exhausted",
                    url=url,
                    reason="Request budget exhausted",
                )
            self._budget_remaining -= 1

        sem, lock = self._get_domain_sync(domain)
        sem.acquire()
        try:
            with lock:
                now = time.time()
                elapsed = now - self._domain_last_request.get(domain, 0.0)
                if elapsed < self.min_delay_seconds:
                    time.sleep(self.min_delay_seconds - elapsed)
                self._domain_last_request[domain] = time.time()

            resp = requests.get(
                url,
                headers={"User-Agent": self.user_agent},
                timeout=self.timeout,
                allow_redirects=True,
            )

            resp_headers = dict(resp.headers)
            if is_waf_blocked(
                status_code=resp.status_code,
                headers=resp_headers,
                text=resp.text,
            ):
                return FetchResult(
                    status="blocked",
                    url=url,
                    status_code=resp.status_code,
                    text=resp.text,
                    headers=resp_headers,
                    reason="WAF or anti-bot challenge detected",
                )

            if resp.status_code >= 400:
                return FetchResult(
                    status="error",
                    url=url,
                    status_code=resp.status_code,
                    text=resp.text,
                    headers=resp_headers,
                    reason=f"HTTP {resp.status_code}",
                )

            return FetchResult(
                status="ok",
                url=url,
                status_code=resp.status_code,
                text=resp.text,
                headers=resp_headers,
            )

        except requests.RequestException as e:
            return FetchResult(
                status="error",
                url=url,
                reason=f"Request failed: {str(e)}",
            )
        except Exception as e:
            return FetchResult(
                status="error",
                url=url,
                reason=f"Unexpected error: {str(e)}",
            )
        finally:
            sem.release()
