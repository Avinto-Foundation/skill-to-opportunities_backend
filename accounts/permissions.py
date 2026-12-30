"""Role-based permissions used by API endpoints."""
from rest_framework.permissions import BasePermission

from employers.models import EmployerProfile

from .models import Role


class _HasRole(BasePermission):
    role: str = ""

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.role == self.role)


class IsCandidate(_HasRole):
    role = Role.CANDIDATE


class IsEmployer(_HasRole):
    role = Role.EMPLOYER


class IsVerifiedEmployer(BasePermission):
    """Only an employer whose company has been verified may access candidate data."""

    message = "Your employer account must be verified to access candidate profiles."

    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated or user.role != Role.EMPLOYER:
            return False
        return EmployerProfile.objects.filter(
            user=user,
            status=EmployerProfile.Status.VERIFIED,
        ).exists()


class IsAdminRole(_HasRole):
    role = Role.ADMIN
