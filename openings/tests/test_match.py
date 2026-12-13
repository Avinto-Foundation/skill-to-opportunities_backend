"""Tests for the match endpoint."""
from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import Role, User
from openings.models import Opening, OpeningSkill
from skills.models import Skill

pytestmark = pytest.mark.django_db
PASSWORD = "Str0ng-Pass-123"


def client_for(user=None):
    client = APIClient()
    if user:
        client.force_authenticate(user)
    return client


@pytest.fixture
def skills():
    return {name: Skill.objects.create(name=name) for name in ["React", "TypeScript", "Git", "Testing"]}


@pytest.fixture
def employer():
    user = User.objects.create_user("hr@example.com", PASSWORD, role=Role.EMPLOYER, full_name="Sample Tech")
    user.employer_profile.status = "verified"
    user.employer_profile.save()
    return user


@pytest.fixture
def opening(employer, skills):
    opening = Opening.objects.create(employer=employer.employer_profile, title="Junior React", deadline=timezone.now() + timedelta(days=5), is_published=True)
    for name in ["React", "TypeScript", "Git"]:
        OpeningSkill.objects.create(opening=opening, skill=skills[name], kind="required")
    OpeningSkill.objects.create(opening=opening, skill=skills["Testing"], kind="preferred")
    return opening


@pytest.fixture
def candidate(skills):
    user = User.objects.create_user("neha@example.com", PASSWORD)
    profile = user.candidate_profile
    profile.skills.set([skills["TypeScript"]])
    project = profile.projects.create(title="Portfolio", url="https://github.com/neha/portfolio")
    project.skills.set([skills["React"]])
    return user


def test_candidate_gets_an_explainable_score(candidate, opening):
    res = client_for(candidate).get(reverse("opening-match", args=[opening.id]))
    assert res.status_code == 200
    assert res.data["score"] == 35 and res.data["label"] == "Low match"
    assert res.data["proven"] == ["React"] and res.data["listed_only"] == ["TypeScript"]
    assert res.data["missing"] == ["Git", "Testing"]
    assert res.data["opening_id"] == opening.id and len(res.data["explanation"]) == 4


def test_score_rises_when_a_project_proves_more_skills(candidate, opening, skills):
    client = client_for(candidate)
    before = client.get(reverse("opening-match", args=[opening.id])).data["score"]
    candidate.candidate_profile.projects.first().skills.add(skills["TypeScript"], skills["Git"])
    after = client.get(reverse("opening-match", args=[opening.id])).data["score"]
    assert after > before and after == 70


def test_each_candidate_only_gets_their_own_score(candidate, opening):
    newcomer = User.objects.create_user("new@example.com", PASSWORD)
    assert client_for(newcomer).get(reverse("opening-match", args=[opening.id])).data["score"] == 0


def test_visitors_and_employers_cannot_see_scores(employer, opening):
    assert client_for().get(reverse("opening-match", args=[opening.id])).status_code == 401
    assert client_for(employer).get(reverse("opening-match", args=[opening.id])).status_code == 403


def test_draft_or_unverified_openings_have_no_score(candidate, opening, employer):
    opening.is_published = False
    opening.save()
    assert client_for(candidate).get(reverse("opening-match", args=[opening.id])).status_code == 404
    opening.is_published = True
    opening.save()
    employer.employer_profile.status = "pending"
    employer.employer_profile.save()
    assert client_for(candidate).get(reverse("opening-match", args=[opening.id])).status_code == 404


def test_unknown_opening_is_404(candidate):
    assert client_for(candidate).get(reverse("opening-match", args=[999])).status_code == 404


def test_opening_without_skills_returns_no_score(candidate, employer):
    bare = Opening.objects.create(employer=employer.employer_profile, title="Bare", deadline=timezone.now() + timedelta(days=2), is_published=True)
    res = client_for(candidate).get(reverse("opening-match", args=[bare.id]))
    assert res.status_code == 200 and res.data["score"] is None


def test_closed_opening_still_shows_a_score(candidate, opening):
    opening.deadline = timezone.now() - timedelta(days=1)
    opening.save()
    assert client_for(candidate).get(reverse("opening-match", args=[opening.id])).status_code == 200
