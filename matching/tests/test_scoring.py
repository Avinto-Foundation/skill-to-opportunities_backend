
"""Tests for the explainable match score."""
from matching import config
from matching.scoring import SkillRef, compute_match

REACT = SkillRef(1, "React")
TS = SkillRef(2, "TypeScript")
GIT = SkillRef(3, "Git")
TESTING = SkillRef(4, "Testing")
PYTHON = SkillRef(5, "Python")


def test_example_from_requirements_scores_23():
    result = compute_match(
        [REACT, TS, GIT],
        [TESTING],
        proven_ids={1},
        listed_ids={2},
    )
    assert result["score"] == 23
    assert result["label"] == "Low match"
    assert result["proven"] == ["React"]
    assert result["listed_only"] == ["TypeScript"]
    assert result["missing"] == ["Git", "Testing"]


def test_supervisor_example_scores_53():
    result = compute_match(
        [REACT, TS, GIT, TESTING],
        [PYTHON],
        proven_ids={1, 2, 3},
        listed_ids=set(),
    )
    assert result["score"] == 53


def test_perfect_match_is_100_and_strong():
    result = compute_match(
        [REACT, TS],
        [TESTING],
        proven_ids={1, 2, 4},
        listed_ids=set(),
    )
    assert result["score"] == 100
    assert result["label"] == "Strong match"


def test_nothing_matched_is_0_and_low():
    result = compute_match(
        [REACT],
        [TESTING],
        proven_ids=set(),
        listed_ids=set(),
    )
    assert result["score"] == 0
    assert result["label"] == "Low match"


def test_listed_only_skill_counts_zero():
    result = compute_match(
        [REACT],
        [],
        proven_ids=set(),
        listed_ids={1},
    )
    assert result["score"] == 0
    assert result["required"][0]["status"] == "listed"
    assert result["required"][0]["points"] == 0


def test_project_evidence_beats_a_listed_skill():
    proven = compute_match([REACT], [], {1}, {1})
    listed = compute_match([REACT], [], set(), {1})
    assert proven["score"] == 100
    assert listed["score"] == 0


def test_a_skill_only_in_projects_still_counts_as_proven():
    result = compute_match(
        [REACT], [], proven_ids={1}, listed_ids=set()
    )
    assert result["required"][0]["status"] == "proven"


def test_required_skills_weigh_more_than_preferred():
    only_required = compute_match(
        [REACT], [TESTING], {1}, set()
    )
    only_preferred = compute_match(
        [REACT], [TESTING], {4}, set()
    )
    assert only_required["score"] == 70
    assert only_preferred["score"] == 30


def test_only_required_skills_uses_the_whole_scale():
    result = compute_match(
        [REACT, GIT], [], {1}, set()
    )
    assert result["score"] == 50


def test_only_preferred_skills_uses_the_whole_scale():
    result = compute_match(
        [], [TESTING, GIT], {4}, set()
    )
    assert result["score"] == 50


def test_opening_without_skills_has_no_score():
    result = compute_match([], [], {1}, {1})
    assert result["score"] is None
    assert result["label"] == "Not enough information"


def test_label_boundaries():
    assert compute_match([REACT], [], {1}, set())["label"] == "Strong match"

    assert compute_match(
        [REACT, TS, GIT], [], {1, 2}, set()
    )["label"] == "Partial match"

    assert compute_match(
        [REACT, TS, GIT], [], {1}, set()
    )["label"] == "Low match"


def test_skills_are_sorted_by_name_and_explained():
    result = compute_match(
        [TS, REACT], [], {1}, {2}
    )
    assert [r["name"] for r in result["required"]] == [
        "React", "TypeScript"
    ]
    assert (
        "React (required): proven by a project, counts 1"
        in result["explanation"]
    )
    assert (
        "TypeScript (required): listed on your profile "
        "without a project, counts 0"
        in result["explanation"]
    )


def test_changing_the_config_changes_the_score(monkeypatch):
    monkeypatch.setattr(config, "LISTED_VALUE", 0.0)
    assert compute_match([REACT], [], set(), {1})["score"] == 0

    monkeypatch.setattr(config, "REQUIRED_SHARE", 0.5)
    monkeypatch.setattr(config, "PREFERRED_SHARE", 0.5)

    assert compute_match(
        [REACT], [TESTING], {1}, set()
    )["score"] == 50


def test_score_is_rounded_to_a_whole_number():
    result = compute_match(
        [REACT, TS, GIT], [], {1}, set()
    )
    assert result["score"] == 33
    assert isinstance(result["score"], int)
