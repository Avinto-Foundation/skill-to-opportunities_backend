"""Connects the pure scoring code to the database models."""
from matching.scoring import SkillRef, compute_match
from openings.models import Opening, OpeningSkill
from profiles.models import CandidateProfile, Project


def match_for(opening: Opening, profile: CandidateProfile) -> dict:
    """Match score of one candidate profile for one opening, as it stands right now."""
    listed_ids = set(profile.skills.values_list("id", flat=True))
    proven_ids = set(Project.objects.filter(profile=profile).values_list("skills__id", flat=True)) - {None}
    rows = opening.opening_skills.select_related("skill")
    required = [SkillRef(r.skill_id, r.skill.name) for r in rows if r.kind == OpeningSkill.Kind.REQUIRED]
    preferred = [SkillRef(r.skill_id, r.skill.name) for r in rows if r.kind == OpeningSkill.Kind.PREFERRED]
    return compute_match(required, preferred, proven_ids, listed_ids)
