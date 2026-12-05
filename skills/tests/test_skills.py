"""Tests for the skills models, helper and every skills endpoint."""
import pytest
from django.core.management import call_command
from django.urls import reverse
from rest_framework.test import APIClient

from accounts.models import User
from skills.models import Skill, SkillAlias, find_skill
from skills.utils import normalize

pytestmark = pytest.mark.django_db


@pytest.fixture
def anon():
    return APIClient()


@pytest.fixture
def admin_client():
    client = APIClient()
    client.force_authenticate(User.objects.create_superuser("admin@example.com", "Str0ng-Pass-123"))
    return client


@pytest.fixture
def candidate_client():
    client = APIClient()
    client.force_authenticate(User.objects.create_user("cand@example.com", "Str0ng-Pass-123"))
    return client


@pytest.fixture
def react():
    skill = Skill.objects.create(name="React", category="Frontend")
    SkillAlias.objects.create(skill=skill, alias="ReactJS")
    return skill


class TestHelpers:
    def test_normalize(self):
        assert normalize("  ReactJS  ") == "reactjs"
        assert normalize("Machine   Learning") == "machine learning"
        assert normalize(None) == ""

    def test_find_skill_by_name_and_alias(self, react):
        assert find_skill("react") == react
        assert find_skill("  ReactJS ") == react
        assert find_skill("Vue") is None
        assert find_skill("") is None

    def test_find_skill_ignores_inactive_by_default(self, react):
        react.is_active = False
        react.save()
        assert find_skill("React") is None
        assert find_skill("React", include_inactive=True) == react

    def test_alias_saved_in_lowercase(self, react):
        assert react.aliases.get().alias == "reactjs"


class TestList:
    def test_anyone_can_list(self, anon, react):
        res = anon.get(reverse("skill-list"))
        assert res.status_code == 200
        assert res.data[0]["name"] == "React"
        assert res.data[0]["aliases"][0]["alias"] == "reactjs"

    def test_search_finds_skill_by_alias(self, anon, react):
        Skill.objects.create(name="Django")
        res = anon.get(reverse("skill-list"), {"search": "ReactJS"})
        assert [s["name"] for s in res.data] == ["React"]

    def test_search_with_no_match(self, anon, react):
        assert anon.get(reverse("skill-list"), {"search": "zzz"}).data == []

    def test_inactive_hidden_from_public_but_visible_to_admin(self, anon, admin_client, react):
        Skill.objects.create(name="Old Skill", is_active=False)
        assert [s["name"] for s in anon.get(reverse("skill-list")).data] == ["React"]
        assert len(admin_client.get(reverse("skill-list")).data) == 2

    def test_detail(self, anon, react):
        res = anon.get(reverse("skill-detail", args=[react.id]))
        assert res.status_code == 200 and res.data["name"] == "React"

    def test_detail_not_found(self, anon):
        assert anon.get(reverse("skill-detail", args=[999])).status_code == 404


class TestCreate:
    def test_admin_can_create(self, admin_client):
        res = admin_client.post(reverse("skill-list"), {"name": "Docker", "category": "Tools"}, format="json")
        assert res.status_code == 201
        assert Skill.objects.filter(name="Docker").exists()

    def test_anonymous_cannot_create(self, anon):
        assert anon.post(reverse("skill-list"), {"name": "Docker"}, format="json").status_code == 401

    def test_candidate_cannot_create(self, candidate_client):
        assert candidate_client.post(reverse("skill-list"), {"name": "Docker"}, format="json").status_code == 403

    def test_duplicate_name_rejected_ignoring_case(self, admin_client, react):
        res = admin_client.post(reverse("skill-list"), {"name": " react "}, format="json")
        assert res.status_code == 400

    def test_name_that_is_an_alias_rejected(self, admin_client, react):
        assert admin_client.post(reverse("skill-list"), {"name": "ReactJS"}, format="json").status_code == 400

    def test_blank_name_rejected(self, admin_client):
        assert admin_client.post(reverse("skill-list"), {"name": "  "}, format="json").status_code == 400


class TestUpdate:
    def test_admin_can_edit_and_deactivate(self, admin_client, react):
        res = admin_client.patch(reverse("skill-detail", args=[react.id]), {"category": "UI", "is_active": False}, format="json")
        assert res.status_code == 200
        react.refresh_from_db()
        assert react.category == "UI" and react.is_active is False

    def test_rename_to_existing_name_rejected(self, admin_client, react):
        other = Skill.objects.create(name="Vue")
        assert admin_client.patch(reverse("skill-detail", args=[other.id]), {"name": "react"}, format="json").status_code == 400

    def test_keeping_own_name_is_allowed(self, admin_client, react):
        assert admin_client.patch(reverse("skill-detail", args=[react.id]), {"name": "React"}, format="json").status_code == 200

    def test_candidate_cannot_edit(self, candidate_client, react):
        assert candidate_client.patch(reverse("skill-detail", args=[react.id]), {"category": "x"}, format="json").status_code == 403

    def test_put_not_allowed(self, admin_client, react):
        assert admin_client.put(reverse("skill-detail", args=[react.id]), {"name": "X"}, format="json").status_code == 405


class TestAliases:
    def test_admin_adds_alias(self, admin_client, react):
        res = admin_client.post(reverse("skill-alias-create", args=[react.id]), {"alias": "React.js"}, format="json")
        assert res.status_code == 201
        assert find_skill("react.js") == react

    def test_duplicate_alias_rejected(self, admin_client, react):
        assert admin_client.post(reverse("skill-alias-create", args=[react.id]), {"alias": "REACTJS"}, format="json").status_code == 400

    def test_alias_equal_to_skill_name_rejected(self, admin_client, react):
        assert admin_client.post(reverse("skill-alias-create", args=[react.id]), {"alias": "react"}, format="json").status_code == 400

    def test_alias_for_missing_skill(self, admin_client):
        assert admin_client.post(reverse("skill-alias-create", args=[999]), {"alias": "x"}, format="json").status_code == 404

    def test_candidate_cannot_add_alias(self, candidate_client, react):
        assert candidate_client.post(reverse("skill-alias-create", args=[react.id]), {"alias": "r"}, format="json").status_code == 403

    def test_admin_deletes_alias(self, admin_client, react):
        alias = react.aliases.get()
        assert admin_client.delete(reverse("skill-alias-delete", args=[alias.id])).status_code == 204
        assert find_skill("reactjs") is None

    def test_candidate_cannot_delete_alias(self, candidate_client, react):
        alias = react.aliases.get()
        assert candidate_client.delete(reverse("skill-alias-delete", args=[alias.id])).status_code == 403

    def test_anonymous_cannot_delete_alias(self, anon, react):
        assert anon.delete(reverse("skill-alias-delete", args=[react.aliases.get().id])).status_code == 401


class TestSeed:
    def test_seed_command_is_repeatable(self):
        call_command("seed_skills")
        count = Skill.objects.count()
        call_command("seed_skills")
        assert Skill.objects.count() == count
        assert find_skill("ReactJS").name == "React"
