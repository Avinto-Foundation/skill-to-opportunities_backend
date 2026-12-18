"""Tests for the profile and project endpoints, including privacy rules."""
import pytest
from django.urls import reverse
from rest_framework.test import APIClient

from accounts.models import Role, User
from profiles.models import CandidateProfile, Project
from skills.models import Skill

pytestmark = pytest.mark.django_db
PASSWORD = "Str0ng-Pass-123"


def client_for(user=None):
    client = APIClient()
    if user:
        client.force_authenticate(user)
    return client


@pytest.fixture
def anon():
    return client_for()


@pytest.fixture
def neha():
    return User.objects.create_user("neha@example.com", PASSWORD, full_name="Neha Jha")


@pytest.fixture
def other():
    return User.objects.create_user("other@example.com", PASSWORD, full_name="Other Person")


@pytest.fixture
def employer():
    return User.objects.create_user("hr@example.com", PASSWORD, role=Role.EMPLOYER)


@pytest.fixture
def react():
    return Skill.objects.create(name="React")


@pytest.fixture
def django_skill():
    return Skill.objects.create(name="Django")


class TestAutoCreate:
    def test_candidate_gets_a_private_profile(self, neha):
        profile = CandidateProfile.objects.get(user=neha)
        assert profile.is_public is False

    def test_employer_gets_no_profile(self, employer):
        assert not CandidateProfile.objects.filter(user=employer).exists()

    def test_registering_through_the_api_creates_a_profile(self, anon):
        res = anon.post(reverse("register"), {"email": "new@example.com", "full_name": "New", "role": "candidate", "password": PASSWORD}, format="json")
        assert res.status_code == 201
        assert CandidateProfile.objects.filter(user__email="new@example.com").exists()


class TestMyProfile:
    def test_get_own_profile(self, neha):
        res = client_for(neha).get(reverse("profile-me"))
        assert res.status_code == 200
        assert res.data["is_public"] is False and res.data["skills"] == [] and res.data["projects"] == []

    def test_update_headline_visibility_and_skills(self, neha, react):
        res = client_for(neha).patch(reverse("profile-me"), {"headline": "Backend student", "bio": "Hi", "is_public": True, "skill_ids": [react.id]}, format="json")
        assert res.status_code == 200
        assert res.data["headline"] == "Backend student" and res.data["is_public"] is True
        assert [s["name"] for s in res.data["skills"]] == ["React"]

    def test_unknown_skill_id_rejected(self, neha):
        assert client_for(neha).patch(reverse("profile-me"), {"skill_ids": [999]}, format="json").status_code == 400

    def test_inactive_skill_rejected(self, neha):
        old = Skill.objects.create(name="Old", is_active=False)
        assert client_for(neha).patch(reverse("profile-me"), {"skill_ids": [old.id]}, format="json").status_code == 400

    def test_skills_can_be_cleared(self, neha, react):
        client = client_for(neha)
        client.patch(reverse("profile-me"), {"skill_ids": [react.id]}, format="json")
        res = client.patch(reverse("profile-me"), {"skill_ids": []}, format="json")
        assert res.data["skills"] == []

    def test_anonymous_cannot_access(self, anon):
        assert anon.get(reverse("profile-me")).status_code == 401

    def test_employer_cannot_access(self, employer):
        assert client_for(employer).get(reverse("profile-me")).status_code == 403

    def test_put_not_allowed(self, neha):
        assert client_for(neha).put(reverse("profile-me"), {}, format="json").status_code == 405


class TestPublicProfiles:
    def test_list_shows_only_public_profiles(self, anon, neha, other):
        client_for(neha).patch(reverse("profile-me"), {"is_public": True}, format="json")
        res = anon.get(reverse("profile-list"))
        assert res.status_code == 200
        assert [p["full_name"] for p in res.data] == ["Neha Jha"]

    def test_public_detail_visible_to_anyone_without_private_fields(self, anon, neha):
        client_for(neha).patch(reverse("profile-me"), {"is_public": True, "headline": "Dev"}, format="json")
        profile = CandidateProfile.objects.get(user=neha)
        res = anon.get(reverse("profile-detail", args=[profile.id]))
        assert res.status_code == 200
        assert res.data["headline"] == "Dev"
        assert "email" not in res.data and "is_public" not in res.data

    def test_private_profile_hidden_from_visitor(self, anon, neha):
        profile = CandidateProfile.objects.get(user=neha)
        assert anon.get(reverse("profile-detail", args=[profile.id])).status_code == 404

    def test_private_profile_hidden_from_other_candidate_and_employer(self, neha, other, employer):
        profile = CandidateProfile.objects.get(user=neha)
        assert client_for(other).get(reverse("profile-detail", args=[profile.id])).status_code == 404
        assert client_for(employer).get(reverse("profile-detail", args=[profile.id])).status_code == 404

    def test_owner_can_view_own_private_profile(self, neha):
        profile = CandidateProfile.objects.get(user=neha)
        assert client_for(neha).get(reverse("profile-detail", args=[profile.id])).status_code == 200

    def test_public_profile_shows_projects_and_skills(self, anon, neha, react):
        client = client_for(neha)
        client.patch(reverse("profile-me"), {"is_public": True}, format="json")
        client.post(reverse("project-list"), {"title": "Portfolio", "url": "https://github.com/neha/portfolio", "skill_ids": [react.id]}, format="json")
        profile = CandidateProfile.objects.get(user=neha)
        res = anon.get(reverse("profile-detail", args=[profile.id]))
        assert res.data["projects"][0]["title"] == "Portfolio"
        assert res.data["projects"][0]["skills"][0]["name"] == "React"


class TestProjects:
    def payload(self, **extra):
        data = {"title": "Library System", "description": "CSV storage", "link_type": "github", "url": "https://github.com/neha/library"}
        data.update(extra)
        return data

    def test_create_with_skill_evidence(self, neha, react, django_skill):
        res = client_for(neha).post(reverse("project-list"), self.payload(skill_ids=[react.id, django_skill.id]), format="json")
        assert res.status_code == 201
        assert sorted(s["name"] for s in res.data["skills"]) == ["Django", "React"]

    def test_list_returns_only_my_projects(self, neha, other):
        client_for(neha).post(reverse("project-list"), self.payload(), format="json")
        client_for(other).post(reverse("project-list"), self.payload(title="Other"), format="json")
        res = client_for(neha).get(reverse("project-list"))
        assert [p["title"] for p in res.data] == ["Library System"]

    def test_url_must_be_http_or_https(self, neha):
        assert client_for(neha).post(reverse("project-list"), self.payload(url="javascript:alert(1)"), format="json").status_code == 400
        assert client_for(neha).post(reverse("project-list"), self.payload(url="not a url"), format="json").status_code == 400

    def test_title_required(self, neha):
        assert client_for(neha).post(reverse("project-list"), self.payload(title="  "), format="json").status_code == 400

    def test_inactive_or_unknown_skill_rejected(self, neha):
        old = Skill.objects.create(name="Old", is_active=False)
        assert client_for(neha).post(reverse("project-list"), self.payload(skill_ids=[old.id]), format="json").status_code == 400
        assert client_for(neha).post(reverse("project-list"), self.payload(skill_ids=[999]), format="json").status_code == 400

    def test_get_update_and_delete_own_project(self, neha, react):
        client = client_for(neha)
        pid = client.post(reverse("project-list"), self.payload(), format="json").data["id"]
        assert client.get(reverse("project-detail", args=[pid])).status_code == 200
        res = client.patch(reverse("project-detail", args=[pid]), {"title": "Renamed", "skill_ids": [react.id]}, format="json")
        assert res.status_code == 200 and res.data["title"] == "Renamed" and res.data["skills"][0]["name"] == "React"
        assert client.delete(reverse("project-detail", args=[pid])).status_code == 204
        assert not Project.objects.filter(pk=pid).exists()

    def test_other_candidate_cannot_see_edit_or_delete(self, neha, other):
        pid = client_for(neha).post(reverse("project-list"), self.payload(), format="json").data["id"]
        client = client_for(other)
        assert client.get(reverse("project-detail", args=[pid])).status_code == 404
        assert client.patch(reverse("project-detail", args=[pid]), {"title": "Hacked"}, format="json").status_code == 404
        assert client.delete(reverse("project-detail", args=[pid])).status_code == 404
        assert Project.objects.get(pk=pid).title == "Library System"

    def test_anonymous_and_employer_blocked(self, anon, employer):
        assert anon.get(reverse("project-list")).status_code == 401
        assert anon.post(reverse("project-list"), self.payload(), format="json").status_code == 401
        assert client_for(employer).get(reverse("project-list")).status_code == 403
        assert client_for(employer).post(reverse("project-list"), self.payload(), format="json").status_code == 403

    def test_put_not_allowed(self, neha):
        client = client_for(neha)
        pid = client.post(reverse("project-list"), self.payload(), format="json").data["id"]
        assert client.put(reverse("project-detail", args=[pid]), self.payload(), format="json").status_code == 405

    def test_deleting_skill_link_does_not_delete_project(self, neha, react):
        client = client_for(neha)
        pid = client.post(reverse("project-list"), self.payload(skill_ids=[react.id]), format="json").data["id"]
        react.delete()
        assert Project.objects.filter(pk=pid).exists()


class TestPortfolioSearch:
    def make_public(self, user, skills=(), project_skills=(), headline=""):
        profile = CandidateProfile.objects.get(user=user)
        profile.is_public = True
        profile.headline = headline
        profile.save()
        profile.skills.set(skills)
        if project_skills:
            project = profile.projects.create(title="P", url="https://github.com/x/y")
            project.skills.set(project_skills)

    def test_filter_by_skill_listed_or_proven_by_a_project(self, anon, neha, other, react, django_skill):
        self.make_public(neha, skills=[react])
        self.make_public(other, project_skills=[react])
        names = sorted(p["full_name"] for p in anon.get(reverse("profile-list"), {"skill": react.id}).data)
        assert names == ["Neha Jha", "Other Person"]
        assert anon.get(reverse("profile-list"), {"skill": django_skill.id}).data == []

    def test_private_profiles_are_never_found(self, anon, neha, react):
        profile = CandidateProfile.objects.get(user=neha)
        profile.skills.set([react])
        assert anon.get(reverse("profile-list"), {"skill": react.id}).data == []

    def test_search_by_text_and_skill_name(self, anon, neha, other, react):
        self.make_public(neha, skills=[react], headline="Backend student")
        self.make_public(other, headline="Designer")
        assert [p["full_name"] for p in anon.get(reverse("profile-list"), {"search": "backend"}).data] == ["Neha Jha"]
        assert [p["full_name"] for p in anon.get(reverse("profile-list"), {"search": "react"}).data] == ["Neha Jha"]

    def test_no_duplicates_when_several_things_match(self, anon, neha, react):
        self.make_public(neha, skills=[react], project_skills=[react])
        assert len(anon.get(reverse("profile-list"), {"skill": react.id}).data) == 1
