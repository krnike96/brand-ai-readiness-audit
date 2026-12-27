"""Shared confidence calculation utility."""

from __future__ import annotations

DEFAULT_LOW_CONFIDENCE_RATIO_THRESHOLD: float = 0.5


def compute_completion_confidence(
    total_slots: int,
    partial_or_none_count: int,
    *,
    low_threshold: float = DEFAULT_LOW_CONFIDENCE_RATIO_THRESHOLD,
) -> str:
    """Computes worst-status-wins confidence ('high' | 'medium' | 'low') from completion counts."""
    if total_slots <= 0:
        return "low"
    if partial_or_none_count <= 0:
        return "high"
    ratio = partial_or_none_count / total_slots
    if ratio >= low_threshold:
        return "low"
    return "medium"
