from rest_framework.permissions import SAFE_METHODS, BasePermission

from accounts.models import Role


class IsAdminOrReadOnly(BasePermission):
    """Anyone can read. Only users with the admin role can change anything."""

    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return True
        user = request.user
        return bool(user and user.is_authenticated and user.role == Role.ADMIN)
