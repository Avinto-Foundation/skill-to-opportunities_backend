"""Tests for employer profiles and admin verification."""
import pytest
from django.urls import reverse
from rest_framework.test import APIClient

from accounts.models import Role, User
from employers.models import EmployerProfile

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
def employer():
    return User.objects.create_user("hr@example.com", PASSWORD, role=Role.EMPLOYER, full_name="Sample Tech")


@pytest.fixture
def candidate():
    return User.objects.create_user("cand@example.com", PASSWORD)


@pytest.fixture
def admin():
    return User.objects.create_superuser("admin@example.com", PASSWORD)


class TestAutoCreate:
    def test_employer_gets_a_pending_profile(self, employer):
        profile = EmployerProfile.objects.get(user=employer)
        assert profile.status == "pending" and profile.is_verified is False
        assert profile.company_name == "Sample Tech"

    def test_candidate_gets_no_employer_profile(self, candidate):
        assert not EmployerProfile.objects.filter(user=candidate).exists()

    def test_registering_through_the_api_creates_a_profile(self, anon):
        res = anon.post(reverse("register"), {"email": "new@example.com", "full_name": "New Co", "role": "employer", "password": PASSWORD}, format="json")
        assert res.status_code == 201
        assert EmployerProfile.objects.get(user__email="new@example.com").company_name == "New Co"


class TestMyProfile:
    def test_get(self, employer):
        res = client_for(employer).get(reverse("employer-me"))
        assert res.status_code == 200 and res.data["status"] == "pending" and res.data["is_verified"] is False

    def test_edit_company_details(self, employer):
        res = client_for(employer).patch(reverse("employer-me"), {"company_name": "Sample Tech Pvt. Ltd.", "website": "https://sample.example", "description": "We build apps"}, format="json")
        assert res.status_code == 200 and res.data["company_name"] == "Sample Tech Pvt. Ltd."

    def test_employer_cannot_verify_themselves(self, employer):
        res = client_for(employer).patch(reverse("employer-me"), {"status": "verified"}, format="json")
        assert res.status_code == 200
        assert EmployerProfile.objects.get(user=employer).status == "pending"

    def test_website_must_be_http_or_https(self, employer):
        assert client_for(employer).patch(reverse("employer-me"), {"website": "javascript:alert(1)"}, format="json").status_code == 400

    def test_candidate_and_anonymous_blocked(self, candidate, anon):
        assert client_for(candidate).get(reverse("employer-me")).status_code == 403
        assert anon.get(reverse("employer-me")).status_code == 401


class TestAdminVerification:
    def test_admin_lists_employers_and_filters_by_status(self, admin, employer):
        other = User.objects.create_user("hr2@example.com", PASSWORD, role=Role.EMPLOYER)
        EmployerProfile.objects.filter(user=other).update(status="verified")
        client = client_for(admin)
        assert len(client.get(reverse("employer-list")).data) == 2
        pending = client.get(reverse("employer-list"), {"status": "pending"}).data
        assert [e["email"] for e in pending] == ["hr@example.com"]

    def test_admin_verifies_and_rejects(self, admin, employer):
        profile = EmployerProfile.objects.get(user=employer)
        client = client_for(admin)
        assert client.patch(reverse("employer-detail", args=[profile.id]), {"status": "verified"}, format="json").status_code == 200
        profile.refresh_from_db()
        assert profile.is_verified
        res = client.patch(reverse("employer-detail", args=[profile.id]), {"status": "rejected", "rejection_reason": "Website does not exist"}, format="json")
        assert res.status_code == 200
        profile.refresh_from_db()
        assert profile.status == "rejected" and profile.rejection_reason == "Website does not exist"

    def test_admin_cannot_change_company_name_here(self, admin, employer):
        profile = EmployerProfile.objects.get(user=employer)
        client_for(admin).patch(reverse("employer-detail", args=[profile.id]), {"company_name": "Hacked"}, format="json")
        profile.refresh_from_db()
        assert profile.company_name == "Sample Tech"

    def test_invalid_status_rejected(self, admin, employer):
        profile = EmployerProfile.objects.get(user=employer)
        assert client_for(admin).patch(reverse("employer-detail", args=[profile.id]), {"status": "nonsense"}, format="json").status_code == 400

    def test_get_one_employer(self, admin, employer):
        profile = EmployerProfile.objects.get(user=employer)
        assert client_for(admin).get(reverse("employer-detail", args=[profile.id])).data["email"] == "hr@example.com"

    def test_only_admin_can_use_admin_endpoints(self, employer, candidate, anon):
        profile = EmployerProfile.objects.get(user=employer)
        for client, code in [(client_for(employer), 403), (client_for(candidate), 403), (anon, 401)]:
            assert client.get(reverse("employer-list")).status_code == code
            assert client.patch(reverse("employer-detail", args=[profile.id]), {"status": "verified"}, format="json").status_code == code


class TestRejectionReason:
    def test_rejecting_needs_a_reason(self, admin, employer):
        profile = EmployerProfile.objects.get(user=employer)
        client = client_for(admin)
        assert client.patch(reverse("employer-detail", args=[profile.id]), {"status": "rejected"}, format="json").status_code == 400
        assert client.patch(reverse("employer-detail", args=[profile.id]), {"status": "rejected", "rejection_reason": "   "}, format="json").status_code == 400
        profile.refresh_from_db()
        assert profile.status == "pending"

    def test_employer_can_read_the_reason_but_not_write_it(self, admin, employer):
        profile = EmployerProfile.objects.get(user=employer)
        client_for(admin).patch(reverse("employer-detail", args=[profile.id]), {"status": "rejected", "rejection_reason": "Could not confirm the company"}, format="json")
        mine = client_for(employer)
        assert mine.get(reverse("employer-me")).data["rejection_reason"] == "Could not confirm the company"
        mine.patch(reverse("employer-me"), {"rejection_reason": "x"}, format="json")
        profile.refresh_from_db()
        assert profile.rejection_reason == "Could not confirm the company"

    def test_verifying_later_clears_the_reason(self, admin, employer):
        profile = EmployerProfile.objects.get(user=employer)
        client = client_for(admin)
        client.patch(reverse("employer-detail", args=[profile.id]), {"status": "rejected", "rejection_reason": "No website"}, format="json")
        client.patch(reverse("employer-detail", args=[profile.id]), {"status": "verified"}, format="json")
        profile.refresh_from_db()
        assert profile.is_verified and profile.rejection_reason == ""

    def test_admin_sees_the_details_needed_to_check_the_company(self, admin, employer):
        client_for(employer).patch(reverse("employer-me"), {"website": "https://sample.example", "contact_phone": "9800000000"}, format="json")
        profile = EmployerProfile.objects.get(user=employer)
        data = client_for(admin).get(reverse("employer-detail", args=[profile.id])).data
        assert data["email"] == "hr@example.com" and data["website"] == "https://sample.example" and data["contact_phone"] == "9800000000"


class TestHiringContact:
    def test_employer_can_update_hiring_contact_details(self, employer):
        payload = {
            "hiring_contact_name": "Aarav Sharma",
            "hiring_contact_title": "HR Manager",
            "hiring_contact_description": "I manage recruitment and coordinate interviews.",
            "hiring_contact_email": "careers@sample.example",
            "contact_phone": "+977-9800000000",
        }
        response = client_for(employer).patch(reverse("employer-me"), payload, format="json")
        assert response.status_code == 200
        for key, value in payload.items():
            assert response.data[key] == value

    def test_admin_can_review_hiring_contact_details(self, employer, admin):
        client_for(employer).patch(
            reverse("employer-me"),
            {
                "hiring_contact_name": "Aarav Sharma",
                "hiring_contact_title": "Talent Lead",
                "hiring_contact_email": "jobs@sample.example",
            },
            format="json",
        )
        profile = EmployerProfile.objects.get(user=employer)
        data = client_for(admin).get(reverse("employer-detail", args=[profile.id])).data
        assert data["hiring_contact_name"] == "Aarav Sharma"
        assert data["hiring_contact_title"] == "Talent Lead"
        assert data["hiring_contact_email"] == "jobs@sample.example"

    def test_candidate_can_view_verified_employer_profile(self, employer, candidate):
        profile = EmployerProfile.objects.get(user=employer)
        profile.status = EmployerProfile.Status.VERIFIED
        profile.company_name = "Sample Tech"
        profile.hiring_contact_name = "Aarav Sharma"
        profile.hiring_contact_title = "HR Manager"
        profile.save()
        response = client_for(candidate).get(reverse("verified-employer-public", args=[profile.id]))
        assert response.status_code == 200
        assert response.data["company_name"] == "Sample Tech"
        assert response.data["hiring_contact_name"] == "Aarav Sharma"

    def test_candidate_cannot_view_unverified_employer_profile(self, employer, candidate):
        profile = EmployerProfile.objects.get(user=employer)
        assert client_for(candidate).get(reverse("verified-employer-public", args=[profile.id])).status_code == 404
