
"""Tests for applying, the frozen snapshot, the deadline, duplicates, withdrawing and employer review."""

from datetime import timedelta
from unittest.mock import patch

import pytest
from django.core.files.base import ContentFile
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import Role, User
from applications.models import Application
from openings.models import Opening, OpeningSkill
from skills.models import Skill


pytestmark = pytest.mark.django_db
PASSWORD = "Str0ng-Pass-123"


def client_for(user=None):
    client = APIClient()
    if user:
        client.force_authenticate(user)
    return client


def make_employer(email="hr@example.com", verified=True):
    user = User.objects.create_user(
        email,
        PASSWORD,
        role=Role.EMPLOYER,
        full_name=email.split("@")[0],
    )
    if verified:
        user.employer_profile.status = "verified"
        user.employer_profile.save()
    return user


@pytest.fixture
def skills():
    return {
        name: Skill.objects.create(name=name)
        for name in ["React", "TypeScript", "Git", "Testing"]
    }


@pytest.fixture
def employer():
    return make_employer()


@pytest.fixture
def other_employer():
    return make_employer("other@example.com")


@pytest.fixture
def candidate(skills):
    user = User.objects.create_user(
        "neha@example.com",
        PASSWORD,
        full_name="Neha Jha",
    )

    profile = user.candidate_profile
    profile.headline = "Backend student"
    profile.current_qualification = "Bachelor's Degree"
    profile.institution = "Test University"
    profile.field_of_study = "Computer Science"

    profile.profile_picture.save(
        "profile.png",
        ContentFile(b"test image"),
        save=False,
    )
    profile.cv.save(
        "cv.pdf",
        ContentFile(b"%PDF-1.4 test document"),
        save=False,
    )
    profile.save()

    profile.skills.set([skills["TypeScript"]])

    project = profile.projects.create(
        title="Portfolio",
        description="My site",
        url="https://github.com/neha/portfolio",
    )
    project.skills.set([skills["React"]])

    return user


@pytest.fixture
def other_candidate():
    user = User.objects.create_user(
        "other@candidate.com",
        PASSWORD,
        full_name="Other Candidate",
    )

    profile = user.candidate_profile
    profile.current_qualification = "Bachelor's Degree"
    profile.institution = "Other University"
    profile.field_of_study = "Information Technology"

    profile.profile_picture.save(
        "other-profile.png",
        ContentFile(b"test image"),
        save=False,
    )
    profile.cv.save(
        "other-cv.pdf",
        ContentFile(b"%PDF-1.4 test document"),
        save=False,
    )
    profile.save()

    profile.projects.create(
        title="Other Portfolio",
        url="https://github.com/other/portfolio",
    )

    return user


def make_opening(employer, skills, title="Junior React", days=5, published=True):
    opening = Opening.objects.create(
        employer=employer.employer_profile,
        title=title,
        deadline=timezone.now() + timedelta(days=days),
        is_published=published,
    )

    for name in ["React", "TypeScript", "Git"]:
        OpeningSkill.objects.create(
            opening=opening,
            skill=skills[name],
            kind="required",
        )

    OpeningSkill.objects.create(
        opening=opening,
        skill=skills["Testing"],
        kind="preferred",
    )

    return opening


@pytest.fixture
def opening(employer, skills):
    return make_opening(employer, skills)


def apply(user, opening, project_ids=None):
    body = {"opening": opening.id}

    if project_ids is not None:
        body["project_ids"] = project_ids

    return client_for(user).post(
        reverse("apply"),
        body,
        format="json",
    )


def project_id(user):
    return user.candidate_profile.projects.first().id


class TestApply:
    def test_candidate_applies_with_a_project(self, candidate, opening):
        res = apply(candidate, opening, [project_id(candidate)])

        assert res.status_code == 201
        assert res.data["status"] == "submitted"
        assert res.data["score"] == 23
        assert res.data["label"] == "Low match"

        snap = res.data["snapshot"]

        assert snap["profile"]["full_name"] == "Neha Jha"
        assert snap["profile"]["email"] == "neha@example.com"
        assert snap["profile"]["current_qualification"] == "Bachelor's Degree"
        assert [p["title"] for p in snap["projects"]] == ["Portfolio"]
        assert snap["projects"][0]["skills"] == ["React"]
        assert snap["match"]["proven"] == ["React"]

    def test_can_apply_without_selecting_projects(self, candidate, opening):
        res = apply(candidate, opening)

        assert res.status_code == 201
        assert res.data["snapshot"]["projects"] == []

    def test_incomplete_candidate_cannot_apply(self, opening):
        user = User.objects.create_user(
            "incomplete@example.com",
            PASSWORD,
            full_name="Incomplete Candidate",
        )

        res = apply(user, opening)

        assert res.status_code == 400
        assert "missing_requirements" in res.data
        assert len(res.data["missing_requirements"]) > 0
        assert not Application.objects.exists()

    def test_only_own_projects_can_be_submitted(
        self, candidate, other_candidate, opening
    ):
        mine = project_id(candidate)

        theirs = other_candidate.candidate_profile.projects.create(
            title="X",
            url="https://github.com/x/y",
        ).id

        assert apply(candidate, opening, [mine, theirs]).status_code == 400
        assert apply(candidate, opening, [999]).status_code == 400
        assert not Application.objects.exists()

    def test_same_project_listed_twice_is_saved_once(self, candidate, opening):
        pid = project_id(candidate)

        res = apply(candidate, opening, [pid, pid])

        assert len(res.data["snapshot"]["projects"]) == 1

    def test_employers_and_visitors_cannot_apply(self, employer, opening):
        assert apply(employer, opening).status_code == 403

        assert client_for().post(
            reverse("apply"),
            {"opening": opening.id},
            format="json",
        ).status_code == 401

    def test_opening_must_be_given(self, candidate):
        assert client_for(candidate).post(
            reverse("apply"),
            {},
            format="json",
        ).status_code == 400

    def test_draft_unverified_or_unknown_openings_are_not_found(
        self, candidate, employer, skills
    ):
        draft = make_opening(
            employer,
            skills,
            "Draft",
            published=False,
        )

        assert apply(candidate, draft).status_code == 404

        pending = make_employer(
            "pending@example.com",
            verified=False,
        )

        hidden = make_opening(pending, skills, "Hidden")

        assert apply(candidate, hidden).status_code == 404

        assert client_for(candidate).post(
            reverse("apply"),
            {"opening": 999},
            format="json",
        ).status_code == 404


class TestDeadline:
    def test_closed_opening_does_not_take_applications(
        self, candidate, employer, skills
    ):
        closed = make_opening(
            employer,
            skills,
            "Closed",
            days=-1,
        )

        res = apply(candidate, closed)

        assert res.status_code == 400
        assert "closed" in str(res.data).lower()
        assert not Application.objects.exists()

    def test_closes_exactly_on_time(self, candidate, opening):
        with patch(
            "applications.views.timezone.now",
            return_value=opening.deadline - timedelta(seconds=1),
        ):
            assert apply(candidate, opening).status_code == 201

    def test_deadline_second_itself_is_closed(self, candidate, opening):
        with patch(
            "applications.views.timezone.now",
            return_value=opening.deadline,
        ):
            assert apply(candidate, opening).status_code == 400

        assert not Application.objects.exists()


class TestDuplicates:
    def test_cannot_apply_twice(self, candidate, opening):
        assert apply(candidate, opening).status_code == 201

        res = apply(candidate, opening)

        assert res.status_code == 409
        assert "already applied" in str(res.data)
        assert Application.objects.count() == 1

    def test_database_blocks_duplicates_too(self, candidate, opening):
        from django.db import IntegrityError, transaction

        apply(candidate, opening)

        with pytest.raises(IntegrityError), transaction.atomic():
            Application.objects.create(
                candidate=candidate.candidate_profile,
                opening=opening,
                snapshot={},
            )

    def test_different_candidates_can_apply_to_the_same_opening(
        self, candidate, other_candidate, opening
    ):
        assert apply(candidate, opening).status_code == 201
        assert apply(other_candidate, opening).status_code == 201


class TestSnapshotIsFrozen:
    def test_later_profile_edits_do_not_change_a_sent_application(
        self, candidate, opening, employer, skills
    ):
        app_id = apply(
            candidate,
            opening,
            [project_id(candidate)],
        ).data["id"]

        profile = candidate.candidate_profile
        profile.headline = "Totally different"
        profile.save()
        profile.skills.add(skills["Git"])

        profile.projects.first().skills.add(
            skills["Git"],
            skills["TypeScript"],
        )
        profile.projects.first().delete()

        mine = client_for(candidate).get(
            reverse("my-application-detail", args=[app_id])
        ).data

        assert mine["score"] == 23
        assert mine["snapshot"]["profile"]["headline"] == "Backend student"
        assert [p["title"] for p in mine["snapshot"]["projects"]] == [
            "Portfolio"
        ]

        theirs = client_for(employer).get(
            reverse("received-detail", args=[app_id])
        ).data

        assert theirs["snapshot"] == mine["snapshot"]

    def test_new_applications_use_the_updated_profile(
        self, candidate, opening, employer, skills
    ):
        apply(candidate, opening)

        candidate.candidate_profile.skills.add(skills["Git"])
        candidate.candidate_profile.projects.first().skills.add(
            skills["TypeScript"],
            skills["Git"],
        )

        second = make_opening(employer, skills, "Second role")
        res = apply(candidate, second)

        assert res.data["score"] > 35


class TestMyApplications:
    def test_list_and_detail_show_only_my_applications(
        self, candidate, other_candidate, opening, employer, skills
    ):
        mine = apply(candidate, opening).data["id"]

        apply(
            other_candidate,
            make_opening(employer, skills, "Other role"),
        )

        listed = client_for(candidate).get(
            reverse("my-application-list")
        )

        assert [a["opening_title"] for a in listed.data] == [
            "Junior React"
        ]
        assert "snapshot" not in listed.data[0]
        assert listed.data[0]["score"] == 23

        assert client_for(candidate).get(
            reverse("my-application-detail", args=[mine])
        ).status_code == 200

        assert client_for(other_candidate).get(
            reverse("my-application-detail", args=[mine])
        ).status_code == 404

    def test_visitors_and_employers_blocked(self, employer):
        assert client_for().get(
            reverse("my-application-list")
        ).status_code == 401

        assert client_for(employer).get(
            reverse("my-application-list")
        ).status_code == 403

    def test_closed_opening_application_still_listed(
        self, candidate, opening
    ):
        apply(candidate, opening)

        opening.deadline = timezone.now() - timedelta(days=1)
        opening.save()

        assert client_for(candidate).get(
            reverse("my-application-list")
        ).data[0]["opening_is_open"] is False


class TestWithdraw:
    def test_candidate_can_withdraw_and_cannot_apply_again(
        self, candidate, opening
    ):
        app_id = apply(candidate, opening).data["id"]

        res = client_for(candidate).post(
            reverse("my-application-withdraw", args=[app_id])
        )

        assert res.status_code == 200
        assert res.data["status"] == "withdrawn"

        again = apply(candidate, opening)

        assert again.status_code == 409
        assert "withdrew" in str(again.data)

    @pytest.mark.parametrize("status", ["under_review", "shortlisted"])
    def test_can_withdraw_while_the_employer_is_reviewing(
        self, candidate, opening, status
    ):
        app_id = apply(candidate, opening).data["id"]

        Application.objects.filter(pk=app_id).update(status=status)

        assert client_for(candidate).post(
            reverse("my-application-withdraw", args=[app_id])
        ).status_code == 200

    def test_cannot_withdraw_a_rejected_application(
        self, candidate, opening
    ):
        app_id = apply(candidate, opening).data["id"]

        Application.objects.filter(pk=app_id).update(status="rejected")

        assert client_for(candidate).post(
            reverse("my-application-withdraw", args=[app_id])
        ).status_code == 400

        assert Application.objects.get(pk=app_id).status == "rejected"

    def test_cannot_withdraw_twice(self, candidate, opening):
        app_id = apply(candidate, opening).data["id"]
        client = client_for(candidate)

        client.post(
            reverse("my-application-withdraw", args=[app_id])
        )

        assert client.post(
            reverse("my-application-withdraw", args=[app_id])
        ).status_code == 400

    def test_others_cannot_withdraw_my_application(
        self, candidate, other_candidate, employer, opening
    ):
        app_id = apply(candidate, opening).data["id"]

        assert client_for(other_candidate).post(
            reverse("my-application-withdraw", args=[app_id])
        ).status_code == 404

        assert client_for(employer).post(
            reverse("my-application-withdraw", args=[app_id])
        ).status_code == 403

        assert client_for().post(
            reverse("my-application-withdraw", args=[app_id])
        ).status_code == 401


class TestEmployerReview:
    def test_employer_sees_only_applications_to_own_openings(
        self, candidate, other_candidate, employer, other_employer,
        opening, skills
    ):
        apply(candidate, opening)

        apply(
            other_candidate,
            make_opening(other_employer, skills, "Not mine"),
        )

        res = client_for(employer).get(
            reverse("received-list")
        )

        assert [a["candidate_name"] for a in res.data] == ["Neha Jha"]
        assert res.data[0]["score"] == 23
        assert res.data[0]["label"] == "Low match"
        assert res.data[0]["candidate_profile_id"] == candidate.candidate_profile.id
        assert "snapshot" not in res.data[0]

    def test_filter_by_opening_and_status(
        self, candidate, other_candidate, employer, opening, skills
    ):
        second = make_opening(employer, skills, "Second")

        a1 = apply(candidate, opening).data["id"]
        apply(other_candidate, second)

        Application.objects.filter(pk=a1).update(
            status="shortlisted"
        )

        client = client_for(employer)

        assert len(
            client.get(
                reverse("received-list"),
                {"opening": second.id},
            ).data
        ) == 1

        assert [
            a["id"]
            for a in client.get(
                reverse("received-list"),
                {"status": "shortlisted"},
            ).data
        ] == [a1]

    def test_detail_has_the_snapshot_with_contact_email(
        self, candidate, employer, opening
    ):
        app_id = apply(
            candidate,
            opening,
            [project_id(candidate)],
        ).data["id"]

        res = client_for(employer).get(
            reverse("received-detail", args=[app_id])
        )

        assert res.data["snapshot"]["profile"]["email"] == "neha@example.com"
        assert res.data["snapshot"]["match"]["score"] == 23

    def test_other_employer_cannot_see_or_change_it(
        self, candidate, other_employer, opening
    ):
        app_id = apply(candidate, opening).data["id"]
        client = client_for(other_employer)

        assert client.get(
            reverse("received-detail", args=[app_id])
        ).status_code == 404

        assert client.patch(
            reverse("received-detail", args=[app_id]),
            {"status": "shortlisted"},
            format="json",
        ).status_code == 404

        assert client.get(
            reverse("received-list")
        ).data == []

    def test_candidates_and_visitors_cannot_use_employer_endpoints(
        self, candidate, other_candidate, opening
    ):
        app_id = apply(candidate, opening).data["id"]

        assert client_for(candidate).get(
            reverse("received-list")
        ).status_code == 403

        assert client_for(other_candidate).get(
            reverse("received-detail", args=[app_id])
        ).status_code == 403

        assert client_for().get(
            reverse("received-list")
        ).status_code == 401

    @pytest.mark.parametrize(
        "status",
        ["under_review", "shortlisted", "rejected"],
    )
    def test_employer_sets_review_statuses(
        self, candidate, employer, opening, status
    ):
        app_id = apply(candidate, opening).data["id"]
        body = {"status": status}

        if status == "rejected":
            body["rejection_reason"] = (
                "The candidate does not meet the required experience."
            )

        res = client_for(employer).patch(
            reverse("received-detail", args=[app_id]),
            body,
            format="json",
        )

        assert res.status_code == 200
        assert res.data["status"] == status

        saved = Application.objects.get(pk=app_id)

        assert saved.status_changed_at is not None

        if status == "rejected":
            assert saved.rejection_reason == body["rejection_reason"]
            assert res.data["rejection_reason"] == body["rejection_reason"]

        assert client_for(candidate).get(
            reverse("my-application-detail", args=[app_id])
        ).data["status"] == status

    def test_rejection_requires_a_reason(
        self, candidate, employer, opening
    ):
        app_id = apply(candidate, opening).data["id"]

        res = client_for(employer).patch(
            reverse("received-detail", args=[app_id]),
            {"status": "rejected"},
            format="json",
        )

        assert res.status_code == 400
        assert Application.objects.get(pk=app_id).status == "submitted"

    def test_rejection_reason_is_cleared_when_status_changes(
        self, candidate, employer, opening
    ):
        app_id = apply(candidate, opening).data["id"]
        client = client_for(employer)

        first_res = client.patch(
            reverse("received-detail", args=[app_id]),
            {
                "status": "rejected",
                "rejection_reason": "Insufficient experience.",
            },
            format="json",
        )

        assert first_res.status_code == 200

        res = client.patch(
            reverse("received-detail", args=[app_id]),
            {"status": "shortlisted"},
            format="json",
        )

        saved = Application.objects.get(pk=app_id)

        assert res.status_code == 200
        assert saved.status == "shortlisted"
        assert saved.rejection_reason == ""
        assert res.data["rejection_reason"] == ""

    @pytest.mark.parametrize(
        "status",
        ["submitted", "withdrawn", "nonsense"],
    )
    def test_employer_cannot_set_system_or_candidate_statuses(
        self, candidate, employer, opening, status
    ):
        app_id = apply(candidate, opening).data["id"]

        res = client_for(employer).patch(
            reverse("received-detail", args=[app_id]),
            {"status": status},
            format="json",
        )

        assert res.status_code == 400
        assert Application.objects.get(pk=app_id).status == "submitted"

    def test_employer_cannot_change_a_withdrawn_application(
        self, candidate, employer, opening
    ):
        app_id = apply(candidate, opening).data["id"]

        client_for(candidate).post(
            reverse("my-application-withdraw", args=[app_id])
        )

        res = client_for(employer).patch(
            reverse("received-detail", args=[app_id]),
            {"status": "shortlisted"},
            format="json",
        )

        assert res.status_code == 400
        assert Application.objects.get(pk=app_id).status == "withdrawn"

    def test_employer_cannot_edit_the_snapshot(
        self, candidate, employer, opening
    ):
        app_id = apply(candidate, opening).data["id"]

        client_for(employer).patch(
            reverse("received-detail", args=[app_id]),
            {
                "status": "shortlisted",
                "snapshot": {"hacked": True},
            },
            format="json",
        )

        assert "hacked" not in Application.objects.get(
            pk=app_id
        ).snapshot


class TestScoreVisibility:
    def test_other_users_never_see_the_score(
        self, candidate, other_candidate, employer,
        other_employer, opening
    ):
        app_id = apply(candidate, opening).data["id"]

        assert client_for(other_candidate).get(
            reverse("my-application-detail", args=[app_id])
        ).status_code == 404

        assert client_for(other_employer).get(
            reverse("received-detail", args=[app_id])
        ).status_code == 404

        assert client_for().get(
            reverse("my-application-detail", args=[app_id])
        ).status_code == 401


class TestOpeningDeletion:
    def test_opening_with_applications_cannot_be_deleted(
        self, candidate, employer, opening
    ):
        apply(candidate, opening)

        res = client_for(employer).delete(
            reverse("my-opening-detail", args=[opening.id])
        )

        assert res.status_code == 400
        assert Opening.objects.filter(pk=opening.id).exists()

    def test_opening_without_applications_can_be_deleted(
        self, employer, opening
    ):
        assert client_for(employer).delete(
            reverse("my-opening-detail", args=[opening.id])
        ).status_code == 204
