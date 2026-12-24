
"""Explainable match score. This module has no database code.

The score is an aid only. It never rejects anyone.
"""
from dataclasses import dataclass
from typing import Iterable

from . import config


@dataclass(frozen=True)
class SkillRef:
    id: int
    name: str


def _status(
    skill: SkillRef,
    proven_ids: set[int],
    listed_ids: set[int],
) -> tuple[str, float]:
    if skill.id in proven_ids:
        return "proven", config.EVIDENCE_VALUE
    if skill.id in listed_ids:
        return "listed", config.LISTED_VALUE
    return "missing", 0.0


def _label(score: int | None) -> str:
    if score is None:
        return "Not enough information"
    if score >= config.STRONG_FROM:
        return "Strong match"
    if score >= config.PARTIAL_FROM:
        return "Partial match"
    return "Low match"


def _group(
    skills: Iterable[SkillRef],
    proven_ids: set[int],
    listed_ids: set[int],
):
    rows = []

    for skill in sorted(skills, key=lambda s: s.name.lower()):
        status, points = _status(skill, proven_ids, listed_ids)
        rows.append({
            "id": skill.id,
            "name": skill.name,
            "status": status,
            "points": points,
        })

    ratio = sum(r["points"] for r in rows) / len(rows) if rows else None
    return rows, ratio


def _round_score(value: float) -> int:
    """Round non-negative scores using conventional half-up rounding."""
    import math
    return math.floor(value + 0.500000001)


def compute_match(
    required: Iterable[SkillRef],
    preferred: Iterable[SkillRef],
    proven_ids: set[int],
    listed_ids: set[int],
) -> dict:
    """Return score, label, skill statuses and explanations.

    proven_ids: skills linked to at least one candidate project.
    listed_ids: skills listed on the candidate profile.
    """
    required_rows, required_ratio = _group(
        required, proven_ids, listed_ids
    )
    preferred_rows, preferred_ratio = _group(
        preferred, proven_ids, listed_ids
    )

    if required_ratio is None and preferred_ratio is None:
        score = None
    elif preferred_ratio is None:
        score = _round_score(100 * required_ratio)
    elif required_ratio is None:
        score = _round_score(100 * preferred_ratio)
    else:
        weighted_score = 100 * (
            config.REQUIRED_SHARE * required_ratio
            + config.PREFERRED_SHARE * preferred_ratio
        )
        score = _round_score(weighted_score)

    everything = required_rows + preferred_rows
    explanation = []

    for row in everything:
        kind = "required" if row in required_rows else "preferred"

        text = {
            "proven": (
                f"{row['name']} ({kind}): proven by a project, "
                f"counts {row['points']:g}"
            ),
            "listed": (
                f"{row['name']} ({kind}): listed on your profile "
                f"without a project, counts {row['points']:g}"
            ),
            "missing": (
                f"{row['name']} ({kind}): missing, counts 0"
            ),
        }[row["status"]]

        explanation.append(text)

    return {
        "score": score,
        "label": _label(score),
        "required": required_rows,
        "preferred": preferred_rows,
        "proven": [
            r["name"] for r in everything if r["status"] == "proven"
        ],
        "listed_only": [
            r["name"] for r in everything if r["status"] == "listed"
        ],
        "missing": [
            r["name"] for r in everything if r["status"] == "missing"
        ],
        "explanation": explanation,
    }
