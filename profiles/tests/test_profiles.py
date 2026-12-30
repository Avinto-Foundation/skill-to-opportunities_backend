"""Tests for the profile and project endpoints, including privacy rules."""
import io
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image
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

    def test_update_headline_education_and_skills(self, neha, react):
        payload = {
            "headline": "Backend student",
            "bio": "Hi",
            "current_qualification": "Bachelor's degree",
            "institution": "Example University",
            "field_of_study": "Computer Science",
            "graduation_year": 2027,
            "skill_ids": [react.id],
        }
        res = client_for(neha).patch(reverse("profile-me"), payload, format="json")
        assert res.status_code == 200
        assert res.data["headline"] == "Backend student"
        assert res.data["institution"] == "Example University"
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


class TestCandidatePrivacy:
    def test_directory_is_available_only_to_verified_employers(self, anon, neha, other, employer):
        profile = CandidateProfile.objects.get(user=neha)
        profile.is_public = True
        profile.save()
        assert anon.get(reverse("profile-list")).status_code == 401
        assert client_for(employer).get(reverse("profile-list")).status_code == 403

        employer.employer_profile.status = "verified"
        employer.employer_profile.save()
        res = client_for(employer).get(reverse("profile-list"))
        assert res.status_code == 200
        assert {row["full_name"] for row in res.data} == {"Neha Jha", "Other Person"}

    def test_verified_employer_can_view_any_candidate_profile(self, neha, other, employer):
        profile = CandidateProfile.objects.get(user=neha)
        profile.is_public = False
        profile.headline = "Backend student"
        profile.save()
        employer.employer_profile.status = "verified"
        employer.employer_profile.save()
        res = client_for(employer).get(reverse("profile-detail", args=[profile.id]))
        assert res.status_code == 200
        assert res.data["headline"] == "Backend student"
        assert "email" not in res.data

    def test_other_candidates_and_unverified_employers_cannot_view_profiles(self, neha, other, employer):
        profile = CandidateProfile.objects.get(user=neha)
        assert client_for(other).get(reverse("profile-detail", args=[profile.id])).status_code == 404
        assert client_for(employer).get(reverse("profile-detail", args=[profile.id])).status_code == 404

    def test_owner_can_view_own_private_profile(self, neha):
        profile = CandidateProfile.objects.get(user=neha)
        assert client_for(neha).get(reverse("profile-detail", args=[profile.id])).status_code == 200

    def test_public_setting_never_exposes_profiles_to_visitors(self, anon, neha):
        profile = CandidateProfile.objects.get(user=neha)
        profile.is_public = True
        profile.save()
        assert anon.get(reverse("profile-list")).status_code == 401
        assert anon.get(reverse("profile-detail", args=[profile.id])).status_code == 401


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
    def make_candidate(self, user, skills=(), project_skills=(), headline=""):
        profile = CandidateProfile.objects.get(user=user)
        profile.headline = headline
        profile.save()
        profile.skills.set(skills)
        if project_skills:
            project = profile.projects.create(title="P", url="https://github.com/x/y")
            project.skills.set(project_skills)

    def verified_employer(self, employer):
        employer.employer_profile.status = "verified"
        employer.employer_profile.save()
        return client_for(employer)

    def test_filter_by_skill_listed_or_proven_by_a_project(self, employer, neha, other, react, django_skill):
        self.make_candidate(neha, skills=[react])
        self.make_candidate(other, project_skills=[react])
        client = self.verified_employer(employer)
        names = sorted(p["full_name"] for p in client.get(reverse("profile-list"), {"skill": react.id}).data)
        assert names == ["Neha Jha", "Other Person"]
        assert client.get(reverse("profile-list"), {"skill": django_skill.id}).data == []

    def test_search_by_text_and_skill_name(self, employer, neha, other, react):
        self.make_candidate(neha, skills=[react], headline="Backend student")
        self.make_candidate(other, headline="Designer")
        client = self.verified_employer(employer)
        assert [p["full_name"] for p in client.get(reverse("profile-list"), {"search": "backend"}).data] == ["Neha Jha"]
        assert [p["full_name"] for p in client.get(reverse("profile-list"), {"search": "react"}).data] == ["Neha Jha"]

    def test_no_duplicates_when_several_things_match(self, employer, neha, react):
        self.make_candidate(neha, skills=[react], project_skills=[react])
        assert len(self.verified_employer(employer).get(reverse("profile-list"), {"skill": react.id}).data) == 1




class TestCandidateFiles:
    def image_upload(self):
        buffer = io.BytesIO()
        Image.new("RGB", (2, 2), "white").save(buffer, format="PNG")
        return SimpleUploadedFile(
            "candidate.png",
            buffer.getvalue(),
            content_type="image/png",
        )

    def cv_upload(self):
        return SimpleUploadedFile(
            "candidate-cv.pdf",
            b"%PDF-1.4\n1 0 obj<</Type/Catalog>>endobj\n%%EOF",
            content_type="application/pdf",
        )

    def test_candidate_can_upload_and_delete_profile_picture(self, neha):
        client = client_for(neha)

        uploaded = client.post(
            reverse("profile-photo-upload"),
            {"photo": self.image_upload()},
            format="multipart",
        )
        assert uploaded.status_code == 200
        assert uploaded.data["profile_picture_url"]

        profile = CandidateProfile.objects.get(user=neha)
        photo_response = client.get(
            reverse("candidate-photo", args=[profile.id])
        )

        assert photo_response.status_code == 200

        for closer in photo_response._resource_closers:
            closer()

        assert client.delete(
            reverse("profile-photo-upload")
        ).status_code == 204

        profile.refresh_from_db()
        assert not profile.profile_picture

    def test_candidate_can_upload_and_delete_cv(self, neha):
        client = client_for(neha)

        uploaded = client.post(
            reverse("profile-cv-upload"),
            {"cv": self.cv_upload()},
            format="multipart",
        )
        assert uploaded.status_code == 200
        assert uploaded.data["cv_url"]

        profile = CandidateProfile.objects.get(user=neha)
        response = client.get(
            reverse("candidate-cv", args=[profile.id])
        )

        assert response.status_code == 200
        assert response["Content-Type"] == "application/pdf"

        for closer in response._resource_closers:
            closer()

        assert client.delete(
            reverse("profile-cv-upload")
        ).status_code == 204

        profile.refresh_from_db()
        assert not profile.cv

    def test_cv_must_be_a_pdf(self, neha):
        invalid = SimpleUploadedFile(
            "notes.txt",
            b"not a pdf",
            content_type="text/plain",
        )
        response = client_for(neha).post(
            reverse("profile-cv-upload"),
            {"cv": invalid},
            format="multipart",
        )
        assert response.status_code == 400

    def test_only_verified_employers_can_view_candidate_files(self, neha, employer):
        profile = CandidateProfile.objects.get(user=neha)

        client_for(neha).post(
            reverse("profile-cv-upload"),
            {"cv": self.cv_upload()},
            format="multipart",
        )

        assert client_for(employer).get(
            reverse("candidate-cv", args=[profile.id])
        ).status_code == 404

        employer.employer_profile.status = "verified"
        employer.employer_profile.save()

        response = client_for(employer).get(
            reverse("candidate-cv", args=[profile.id])
        )
        assert response.status_code == 200
        response.close()

    def test_other_candidates_cannot_view_candidate_files(self, neha, other):
        profile = CandidateProfile.objects.get(user=neha)

        client_for(neha).post(
            reverse("profile-cv-upload"),
            {"cv": self.cv_upload()},
            format="multipart",
        )

        assert client_for(other).get(
            reverse("candidate-cv", args=[profile.id])
        ).status_code == 404
