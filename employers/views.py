"""Employer endpoints."""
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics

from accounts.permissions import IsAdminRole, IsCandidate, IsEmployer

from .models import EmployerProfile
from .serializers import AdminEmployerSerializer, MyEmployerSerializer, VerifiedEmployerPublicSerializer


def own_employer_profile(user):
    profile, _ = EmployerProfile.objects.get_or_create(user=user, defaults={"company_name": user.full_name})
    return profile


@extend_schema(tags=["employers"])
class MyEmployerProfileView(generics.RetrieveUpdateAPIView):
    serializer_class = MyEmployerSerializer
    permission_classes = [IsEmployer]
    http_method_names = ["get", "patch", "head", "options"]

    def get_object(self):
        return own_employer_profile(self.request.user)

    @extend_schema(summary="Get my company profile and verification status (employers only)")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    @extend_schema(summary="Edit my company name, website and description")
    def patch(self, request, *args, **kwargs):
        return super().patch(request, *args, **kwargs)


@extend_schema(tags=["employers"])
class EmployerListView(generics.ListAPIView):
    serializer_class = AdminEmployerSerializer
    permission_classes = [IsAdminRole]
    pagination_class = None

    def get_queryset(self):
        employers = EmployerProfile.objects.select_related("user")
        status = self.request.query_params.get("status")
        if status in EmployerProfile.Status.values:
            employers = employers.filter(status=status)
        return employers

    @extend_schema(
        summary="List employers for verification (admin only)",
        parameters=[OpenApiParameter("status", str, enum=["pending", "verified", "rejected"], description="Only show this status")],
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


@extend_schema(tags=["employers"])
class EmployerStatusView(generics.RetrieveUpdateAPIView):
    serializer_class = AdminEmployerSerializer
    permission_classes = [IsAdminRole]
    queryset = EmployerProfile.objects.select_related("user")
    http_method_names = ["get", "patch", "head", "options"]

    @extend_schema(summary="Get one employer (admin only)")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    @extend_schema(summary="Verify or reject an employer by changing its status (admin only)")
    def patch(self, request, *args, **kwargs):
        return super().patch(request, *args, **kwargs)


@extend_schema(tags=["employers"], summary="View a verified company profile (candidates only)")
class VerifiedEmployerPublicDetailView(generics.RetrieveAPIView):
    serializer_class = VerifiedEmployerPublicSerializer
    permission_classes = [IsCandidate]
    queryset = EmployerProfile.objects.filter(status=EmployerProfile.Status.VERIFIED)
