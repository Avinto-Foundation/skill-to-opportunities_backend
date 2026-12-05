"""Tests for openings: skills, publishing rules, deadlines, privacy between employers."""
from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import Role, User
from employers.models import EmployerProfile
from openings.models import Opening, OpeningSkill
from skills.models import Skill

pytestmark = pytest.mark.django_db
PASSWORD = "Str0ng-Pass-123"


def client_for(user=None):
    client = APIClient()
    if user:
        client.force_authenticate(user)
    return client


def make_employer(email, verified=True):
    user = User.objects.create_user(email, PASSWORD, role=Role.EMPLOYER, full_name=email.split("@")[0])
    if verified:
        EmployerProfile.objects.filter(user=user).update(status="verified")
    return user


@pytest.fixture
def anon():
    return client_for()


@pytest.fixture
def employer():
    return make_employer("hr@example.com")


@pytest.fixture
def pending_employer():
    return make_employer("pending@example.com", verified=False)


@pytest.fixture
def other_employer():
    return make_employer("other@example.com")


@pytest.fixture
def candidate():
    return User.objects.create_user("cand@example.com", PASSWORD)


@pytest.fixture
def react():
    return Skill.objects.create(name="React")


@pytest.fixture
def git():
    return Skill.objects.create(name="Git")


@pytest.fixture
def testing():
    return Skill.objects.create(name="Testing")


def future(days=5):
    return (timezone.now() + timedelta(days=days)).isoformat()


def payload(**extra):
    data = {"title": "Junior React Developer", "description": "Build UIs", "opening_type": "internship", "deadline": future()}
    data.update(extra)
    return data


class TestCreate:
    def test_employer_creates_draft_with_skills(self, employer, react, git, testing):
        res = client_for(employer).post(reverse("my-opening-list"), payload(required_skill_ids=[react.id, git.id], preferred_skill_ids=[testing.id]), format="json")
        assert res.status_code == 201
        assert [s["name"] for s in res.data["required_skills"]] == ["Git", "React"]
        assert [s["name"] for s in res.data["preferred_skills"]] == ["Testing"]
        assert res.data["is_published"] is False and res.data["is_open"] is True

    def test_deadline_must_be_in_the_future(self, employer):
        past = (timezone.now() - timedelta(days=1)).isoformat()
        assert client_for(employer).post(reverse("my-opening-list"), payload(deadline=past), format="json").status_code == 400

    def test_title_and_deadline_required(self, employer):
        assert client_for(employer).post(reverse("my-opening-list"), {"title": "  "}, format="json").status_code == 400

    def test_skill_cannot_be_required_and_preferred(self, employer, react):
        res = client_for(employer).post(reverse("my-opening-list"), payload(required_skill_ids=[react.id], preferred_skill_ids=[react.id]), format="json")
        assert res.status_code == 400

    def test_duplicate_skill_in_one_list_rejected(self, employer, react):
        assert client_for(employer).post(reverse("my-opening-list"), payload(required_skill_ids=[react.id, react.id]), format="json").status_code == 400

    def test_unknown_or_inactive_skill_rejected(self, employer):
        old = Skill.objects.create(name="Old", is_active=False)
        assert client_for(employer).post(reverse("my-opening-list"), payload(required_skill_ids=[old.id]), format="json").status_code == 400
        assert client_for(employer).post(reverse("my-opening-list"), payload(required_skill_ids=[999]), format="json").status_code == 400

    def test_candidate_and_anonymous_cannot_create(self, candidate, anon):
        assert client_for(candidate).post(reverse("my-opening-list"), payload(), format="json").status_code == 403
        assert anon.post(reverse("my-opening-list"), payload(), format="json").status_code == 401

    def test_unverified_employer_can_save_a_draft(self, pending_employer):
        assert client_for(pending_employer).post(reverse("my-opening-list"), payload(), format="json").status_code == 201


class TestPublishing:
    def test_verified_employer_can_publish(self, employer):
        client = client_for(employer)
        oid = client.post(reverse("my-opening-list"), payload(), format="json").data["id"]
        res = client.patch(reverse("my-opening-detail", args=[oid]), {"is_published": True}, format="json")
        assert res.status_code == 200 and res.data["is_published"] is True

    def test_unverified_employer_cannot_publish(self, pending_employer):
        client = client_for(pending_employer)
        assert client.post(reverse("my-opening-list"), payload(is_published=True), format="json").status_code == 400
        oid = client.post(reverse("my-opening-list"), payload(), format="json").data["id"]
        assert client.patch(reverse("my-opening-detail", args=[oid]), {"is_published": True}, format="json").status_code == 400

    def test_unverified_employer_openings_stay_hidden_even_if_flag_is_set(self, anon, pending_employer):
        Opening.objects.create(employer=pending_employer.employer_profile, title="Sneaky", deadline=timezone.now() + timedelta(days=3), is_published=True)
        assert anon.get(reverse("opening-list")).data == []


class TestMyOpenings:
    def test_list_only_own_openings(self, employer, other_employer):
        client_for(employer).post(reverse("my-opening-list"), payload(title="Mine"), format="json")
        client_for(other_employer).post(reverse("my-opening-list"), payload(title="Theirs"), format="json")
        res = client_for(employer).get(reverse("my-opening-list"))
        assert [o["title"] for o in res.data] == ["Mine"]

    def test_other_employer_cannot_see_edit_or_delete(self, employer, other_employer):
        oid = client_for(employer).post(reverse("my-opening-list"), payload(), format="json").data["id"]
        client = client_for(other_employer)
        assert client.get(reverse("my-opening-detail", args=[oid])).status_code == 404
        assert client.patch(reverse("my-opening-detail", args=[oid]), {"title": "Hacked"}, format="json").status_code == 404
        assert client.delete(reverse("my-opening-detail", args=[oid])).status_code == 404
        assert Opening.objects.get(pk=oid).title == "Junior React Developer"

    def test_edit_replaces_only_the_lists_that_are_sent(self, employer, react, git, testing):
        client = client_for(employer)
        oid = client.post(reverse("my-opening-list"), payload(required_skill_ids=[react.id], preferred_skill_ids=[testing.id]), format="json").data["id"]
        res = client.patch(reverse("my-opening-detail", args=[oid]), {"required_skill_ids": [git.id]}, format="json")
        assert [s["name"] for s in res.data["required_skills"]] == ["Git"]
        assert [s["name"] for s in res.data["preferred_skills"]] == ["Testing"]

    def test_moving_a_skill_to_the_other_list_that_already_has_it_is_rejected(self, employer, react, testing):
        client = client_for(employer)
        oid = client.post(reverse("my-opening-list"), payload(required_skill_ids=[react.id], preferred_skill_ids=[testing.id]), format="json").data["id"]
        assert client.patch(reverse("my-opening-detail", args=[oid]), {"preferred_skill_ids": [react.id]}, format="json").status_code == 400

    def test_clear_skills(self, employer, react):
        client = client_for(employer)
        oid = client.post(reverse("my-opening-list"), payload(required_skill_ids=[react.id]), format="json").data["id"]
        res = client.patch(reverse("my-opening-detail", args=[oid]), {"required_skill_ids": []}, format="json")
        assert res.data["required_skills"] == [] and OpeningSkill.objects.count() == 0

    def test_delete(self, employer):
        client = client_for(employer)
        oid = client.post(reverse("my-opening-list"), payload(), format="json").data["id"]
        assert client.delete(reverse("my-opening-detail", args=[oid])).status_code == 204
        assert not Opening.objects.filter(pk=oid).exists()

    def test_put_not_allowed(self, employer):
        client = client_for(employer)
        oid = client.post(reverse("my-opening-list"), payload(), format="json").data["id"]
        assert client.put(reverse("my-opening-detail", args=[oid]), payload(), format="json").status_code == 405

    def test_editing_an_opening_whose_deadline_passed_is_allowed_if_deadline_not_sent(self, employer):
        opening = Opening.objects.create(employer=employer.employer_profile, title="Old", deadline=timezone.now() - timedelta(days=1))
        res = client_for(employer).patch(reverse("my-opening-detail", args=[opening.id]), {"title": "Old (closed)"}, format="json")
        assert res.status_code == 200 and res.data["is_open"] is False


class TestPublicBrowsing:
    def make_published(self, employer, title="Open role", days=5, skills=()):
        opening = Opening.objects.create(employer=employer.employer_profile, title=title, description="desc", deadline=timezone.now() + timedelta(days=days), is_published=True)
        for skill in skills:
            OpeningSkill.objects.create(opening=opening, skill=skill, kind="required")
        return opening

    def test_anyone_can_list_published_openings(self, anon, employer):
        self.make_published(employer)
        res = anon.get(reverse("opening-list"))
        assert res.status_code == 200 and res.data[0]["title"] == "Open role"
        assert "is_published" not in res.data[0]

    def test_drafts_are_not_listed(self, anon, employer):
        Opening.objects.create(employer=employer.employer_profile, title="Draft", deadline=timezone.now() + timedelta(days=3))
        assert anon.get(reverse("opening-list")).data == []

    def test_search_by_text_and_by_skill(self, anon, employer, react, git):
        self.make_published(employer, "React intern", skills=[react])
        self.make_published(employer, "Git helper", skills=[git])
        assert [o["title"] for o in anon.get(reverse("opening-list"), {"search": "react"}).data] == ["React intern"]
        assert [o["title"] for o in anon.get(reverse("opening-list"), {"skill": git.id}).data] == ["Git helper"]

    def test_open_filter_hides_closed_openings(self, anon, employer):
        self.make_published(employer, "Open", days=3)
        self.make_published(employer, "Closed", days=-1)
        assert len(anon.get(reverse("opening-list")).data) == 2
        titles = [o["title"] for o in anon.get(reverse("opening-list"), {"open": "true"}).data]
        assert titles == ["Open"]

    def test_closed_opening_is_marked_not_open(self, anon, employer):
        opening = self.make_published(employer, "Closed", days=-1)
        assert anon.get(reverse("opening-detail", args=[opening.id])).data["is_open"] is False

    def test_detail_shows_skills_and_company(self, anon, employer, react):
        opening = self.make_published(employer, skills=[react])
        res = anon.get(reverse("opening-detail", args=[opening.id]))
        assert res.data["company_name"] == "hr" and res.data["required_skills"][0]["name"] == "React"

    def test_draft_detail_hidden_from_visitors_and_other_employers_but_visible_to_owner(self, anon, employer, other_employer):
        draft = Opening.objects.create(employer=employer.employer_profile, title="Draft", deadline=timezone.now() + timedelta(days=3))
        assert anon.get(reverse("opening-detail", args=[draft.id])).status_code == 404
        assert client_for(other_employer).get(reverse("opening-detail", args=[draft.id])).status_code == 404
        assert client_for(employer).get(reverse("opening-detail", args=[draft.id])).status_code == 200

    def test_openings_of_unverified_employers_hidden_in_detail(self, anon, pending_employer):
        opening = Opening.objects.create(employer=pending_employer.employer_profile, title="X", deadline=timezone.now() + timedelta(days=3), is_published=True)
        assert anon.get(reverse("opening-detail", args=[opening.id])).status_code == 404
