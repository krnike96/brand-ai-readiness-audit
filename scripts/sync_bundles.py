"""Syncs canonical shared/ and detection modules into each skill's self-contained _vendor/ dir.

Run from the repository root whenever files in shared/ or skills/*/scripts/ change:
    python3 scripts/sync_bundles.py
    python3 scripts/sync_bundles.py --check   # verify bundles match canonical sources
"""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SHARED_DIR = REPO_ROOT / "shared"
SKILLS_DIR = REPO_ROOT / "skills"

SHARED_MODULES = (
    "confidence.py",
    "http_client.py",
    "page_classifier.py",
    "render_capability.py",
)

DETECTION_SOURCES: dict[str, str] = {
    "robots_sitemap.py": "crawl-render-audit",
    "render_diff.py": "crawl-render-audit",
    "extract_schema.py": "crawl-render-audit",
    "legacy_url_discovery.py": "freshness-corroboration",
    "entity_corroborator.py": "freshness-corroboration",
    "fact_consistency.py": "freshness-corroboration",
    "orientation_signals.py": "engagement-audit",
    "mobile_perf_check.py": "engagement-audit",
    "entity_disambiguation.py": "identity-clarity-audit",
}

SKILL_EXTRA_MODULES: dict[str, tuple[str, ...]] = {
    "audit-orchestrator": tuple(DETECTION_SOURCES.keys()),
    "freshness-corroboration": ("robots_sitemap.py",),
    "crawl-render-audit": (),
    "engagement-audit": (),
    "identity-clarity-audit": (),
}

RUNTIME_REQUIREMENTS = (
    "beautifulsoup4>=4.12\n"
    "extruct>=0.16\n"
    "lxml>=5.0\n"
    "pydantic>=2.6\n"
    "requests>=2.31\n"
)


def _desired_files(skill_name: str) -> list[tuple[Path, Path]]:
    vendor_dir = SKILLS_DIR / skill_name / "scripts" / "_vendor"
    pairs: list[tuple[Path, Path]] = []

    for fname in SHARED_MODULES:
        pairs.append((SHARED_DIR / fname, vendor_dir / "shared" / fname))

    for mod_name in SKILL_EXTRA_MODULES[skill_name]:
        src_skill = DETECTION_SOURCES[mod_name]
        pairs.append((SKILLS_DIR / src_skill / "scripts" / mod_name, vendor_dir / mod_name))

    return pairs


def sync(*, check_only: bool = False) -> list[str]:
    drift: list[str] = []

    for skill_name in SKILL_EXTRA_MODULES:
        skill_dir = SKILLS_DIR / skill_name
        vendor_shared = skill_dir / "scripts" / "_vendor" / "shared"
        init_path = vendor_shared / "__init__.py"
        expected_init = b'"""Bundled shared runtime helpers for standalone skill portability."""\n'

        if check_only:
            if not init_path.is_file() or init_path.read_bytes() != expected_init:
                drift.append(str(init_path.relative_to(REPO_ROOT)))
        else:
            vendor_shared.mkdir(parents=True, exist_ok=True)
            init_path.write_bytes(expected_init)

        req_path = skill_dir / "requirements.txt"
        if check_only:
            if not req_path.is_file() or req_path.read_text(encoding="utf-8") != RUNTIME_REQUIREMENTS:
                drift.append(str(req_path.relative_to(REPO_ROOT)))
        else:
            req_path.write_text(RUNTIME_REQUIREMENTS, encoding="utf-8")

        for src, dst in _desired_files(skill_name):
            if check_only:
                if not dst.is_file() or dst.read_bytes() != src.read_bytes():
                    drift.append(str(dst.relative_to(REPO_ROOT)))
            else:
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(src, dst)

    return drift


def main() -> int:
    parser = argparse.ArgumentParser(description="Sync standalone _vendor bundles for all skills.")
    parser.add_argument("--check", action="store_true", help="Fail if any vendored copy is out of sync.")
    args = parser.parse_args()

    drift = sync(check_only=args.check)
    if args.check:
        if drift:
            print("Vendored bundles out of sync:", file=sys.stderr)
            for path in drift:
                print(f"  - {path}", file=sys.stderr)
            return 1
        print("All skill bundles are in sync.")
        return 0

    print(f"Synced standalone _vendor bundles across {len(SKILL_EXTRA_MODULES)} skills.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
