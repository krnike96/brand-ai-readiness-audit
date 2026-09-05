"""Tests for skills/audit-orchestrator/scripts/report_aggregation.py."""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

import pytest
from pydantic import ValidationError

AO_SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(AO_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(AO_SCRIPTS_DIR))

from report_aggregation import (
    assemble_final_report,
    compute_audit_confidence,
    deduplicate_findings,
)
from report_builder import Finding, SuggestedAction
from skill_invocation import PageSkillResults, SiteSkillResults


@dataclass
class DummyRawResult:
    """Mock raw result with a status field."""

    status: str = "ok"


def _make_finding(
    id_val: str = "F-001",
    title: str = "Sample Title",
    severity: str = "medium",
    source_skill: str = "crawl-render-audit",
) -> Finding:
    return Finding(
        id=id_val,
        title=title,
        severity=severity,  # type: ignore[arg-type]
        evidence="Sample evidence text.",
        suggested_action=SuggestedAction(
            summary="Sample action summary.",
            priority=severity,  # type: ignore[arg-type]
        ),
        source_skill=source_skill,
        confidence="high",
    )


def test_deduplicate_findings_exact_duplicates():
    """Exact duplicate findings (same title + source_skill) -> merged to one (first occurrence kept)."""
    f1 = _make_finding(id_val="F-001", title="Title A", source_skill="skill-1")
    f2 = _make_finding(id_val="F-002", title="Title A", source_skill="skill-1")
    f3 = _make_finding(id_val="F-003", title="Title B", source_skill="skill-1")

    res = deduplicate_findings([f1, f2, f3])
    assert len(res) == 2
    assert res[0].id == "F-001"
    assert res[1].id == "F-003"


test_deduplicate_findings_distinct_findings_data = [
    # Same title, different source_skill
    ("Title A", "skill-1", "Title A", "skill-2"),
    # Different title, same source_skill
    ("Title A", "skill-1", "Title B", "skill-1"),
]


@pytest.mark.parametrize(
    ("t1", "s1", "t2", "s2"),
    test_deduplicate_findings_distinct_findings_data,
)
def test_deduplicate_findings_distinct_findings(t1: str, s1: str, t2: str, s2: str):
    """Similar/distinct findings (different title or different source_skill) -> NOT merged."""
    f1 = _make_finding(id_val="F-001", title=t1, source_skill=s1)
    f2 = _make_finding(id_val="F-002", title=t2, source_skill=s2)

    res = deduplicate_findings([f1, f2])
    assert len(res) == 2


def test_compute_audit_confidence_high():
    """All raw results status='ok' -> audit_confidence = 'high'."""
    page_res = PageSkillResults(
        page_url="https://example.com",
        render_diff=DummyRawResult(status="ok"),  # type: ignore[arg-type]
        schema_extraction=DummyRawResult(status="ok"),  # type: ignore[arg-type]
        entity_corroboration=DummyRawResult(status="ok"),  # type: ignore[arg-type]
        fact_consistency=DummyRawResult(status="ok"),  # type: ignore[arg-type]
        orientation=DummyRawResult(status="ok"),  # type: ignore[arg-type]
        mobile_perf=DummyRawResult(status="ok"),  # type: ignore[arg-type]
        entity_disambiguation=DummyRawResult(status="ok"),  # type: ignore[arg-type]
    )
    site_res = SiteSkillResults(
        per_page=[page_res],
        legacy_url_discovery=DummyRawResult(status="ok"),  # type: ignore[arg-type]
    )

    conf = compute_audit_confidence(site_res)
    assert conf == "high"


def test_compute_audit_confidence_medium():
    """~25% partial/None raw results -> audit_confidence = 'medium'."""
    # 8 total slots (7 page slots + 1 site slot); 2 partial = 25% partial
    page_res = PageSkillResults(
        page_url="https://example.com",
        render_diff=DummyRawResult(status="partial"),  # type: ignore[arg-type]
        schema_extraction=DummyRawResult(status="partial"),  # type: ignore[arg-type]
        entity_corroboration=DummyRawResult(status="ok"),  # type: ignore[arg-type]
        fact_consistency=DummyRawResult(status="ok"),  # type: ignore[arg-type]
        orientation=DummyRawResult(status="ok"),  # type: ignore[arg-type]
        mobile_perf=DummyRawResult(status="ok"),  # type: ignore[arg-type]
        entity_disambiguation=DummyRawResult(status="ok"),  # type: ignore[arg-type]
    )
    site_res = SiteSkillResults(
        per_page=[page_res],
        legacy_url_discovery=DummyRawResult(status="ok"),  # type: ignore[arg-type]
    )

    conf = compute_audit_confidence(site_res)
    assert conf == "medium"


def test_compute_audit_confidence_low():
    """~60% partial/None raw results -> audit_confidence = 'low'."""
    # 8 total slots; 5 partial = 62.5% partial (>= 50%)
    page_res = PageSkillResults(
        page_url="https://example.com",
        render_diff=DummyRawResult(status="partial"),  # type: ignore[arg-type]
        schema_extraction=DummyRawResult(status="partial"),  # type: ignore[arg-type]
        entity_corroboration=DummyRawResult(status="partial"),  # type: ignore[arg-type]
        fact_consistency=DummyRawResult(status="partial"),  # type: ignore[arg-type]
        orientation=DummyRawResult(status="partial"),  # type: ignore[arg-type]
        mobile_perf=DummyRawResult(status="ok"),  # type: ignore[arg-type]
        entity_disambiguation=DummyRawResult(status="ok"),  # type: ignore[arg-type]
    )
    site_res = SiteSkillResults(
        per_page=[page_res],
        legacy_url_discovery=DummyRawResult(status="ok"),  # type: ignore[arg-type]
    )

    conf = compute_audit_confidence(site_res)
    assert conf == "low"


def test_compute_audit_confidence_low_with_none_entries():
    """None entries count as partial/error -> audit_confidence = 'low'."""
    # 8 slots, all None
    page_res = PageSkillResults(page_url="https://example.com")
    site_res = SiteSkillResults(per_page=[page_res], legacy_url_discovery=None)

    conf = compute_audit_confidence(site_res)
    assert conf == "low"


def test_assemble_final_report_valid():
    """assemble_final_report produces a Pydantic-valid report for normal findings."""
    f1 = _make_finding(id_val="F-001", severity="high")
    f2 = _make_finding(id_val="F-002", severity="medium")
    skills_run = [{"skill": "crawl-render-audit", "status": "ok"}]

    report = assemble_final_report(
        site_url="https://example.com",
        findings=[f1, f2],
        audit_confidence="high",
        skills_run=skills_run,
    )

    assert isinstance(report, dict)
    assert report["site"] == "https://example.com"
    assert report["audit_confidence"] == "high"
    assert report["summary"]["total_findings"] == 2
    assert report["summary"]["high"] == 1
    assert report["summary"]["medium"] == 1
    assert report["summary"]["critical"] == 0
    assert len(report["findings"]) == 2
    assert report["skills_run"] == skills_run


def test_assemble_final_report_invalid_finding():
    """assemble_final_report raises ValidationError on an invalid finding severity."""
    with pytest.raises(ValidationError):
        # Invalid severity not in ["critical", "high", "medium"]
        bad_finding = _make_finding(id_val="F-001", severity="invalid_sev")
        assemble_final_report(
            site_url="https://example.com",
            findings=[bad_finding],
            audit_confidence="high",
            skills_run=[],
        )
