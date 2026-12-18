"""Profile and project endpoints."""
from django.db.models import Q
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics, permissions

from accounts.models import Role
from accounts.permissions import IsCandidate

from .models import CandidateProfile, Project
from .serializers import MyProfileSerializer, ProjectSerializer, PublicProfileSerializer


def own_profile(user):
    profile, _ = CandidateProfile.objects.get_or_create(user=user)
    return profile


@extend_schema(tags=["profiles"])
class MyProfileView(generics.RetrieveUpdateAPIView):
    serializer_class = MyProfileSerializer
    permission_classes = [IsCandidate]
    http_method_names = ["get", "patch", "head", "options"]

    def get_object(self):
        return own_profile(self.request.user)

    @extend_schema(summary="Get my profile (candidates only)")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    @extend_schema(summary="Edit my profile, visibility and skills")
    def patch(self, request, *args, **kwargs):
        return super().patch(request, *args, **kwargs)


@extend_schema(
    tags=["profiles"],
    summary="Search public candidate portfolios. Private profiles are never listed.",
    parameters=[
        OpenApiParameter("skill", int, description="Only candidates who list this skill or prove it with a project"),
        OpenApiParameter("search", str, description="Text in the name, headline, bio or a skill name"),
    ],
)
class PublicProfileListView(generics.ListAPIView):
    serializer_class = PublicProfileSerializer
    permission_classes = [permissions.AllowAny]
    pagination_class = None

    def get_queryset(self):
        profiles = CandidateProfile.objects.filter(is_public=True).select_related("user").prefetch_related("skills", "projects__skills")
        params = self.request.query_params
        skill = params.get("skill", "")
        if skill.isdigit():
            profiles = profiles.filter(Q(skills__id=int(skill)) | Q(projects__skills__id=int(skill)))
        search = params.get("search", "").strip()
        if search:
            profiles = profiles.filter(
                Q(user__full_name__icontains=search) | Q(headline__icontains=search) | Q(bio__icontains=search) | Q(skills__name__icontains=search)
            )
        return profiles.distinct()


@extend_schema(tags=["profiles"], summary="Get one profile. Private profiles are only visible to their owner.")
class PublicProfileDetailView(generics.RetrieveAPIView):
    serializer_class = PublicProfileSerializer
    permission_classes = [permissions.AllowAny]

    def get_queryset(self):
        profiles = CandidateProfile.objects.select_related("user").prefetch_related("skills", "projects__skills")
        if getattr(self, "swagger_fake_view", False):
            return profiles.none()
        user = self.request.user
        if user.is_authenticated and user.role == Role.CANDIDATE:
            return profiles.filter(Q(is_public=True) | Q(user=user))
        return profiles.filter(is_public=True)


class MyProjectsMixin:
    serializer_class = ProjectSerializer
    permission_classes = [IsCandidate]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Project.objects.none()
        return Project.objects.filter(profile__user=self.request.user).prefetch_related("skills")


@extend_schema(tags=["profiles"])
class MyProjectListCreateView(MyProjectsMixin, generics.ListCreateAPIView):
    pagination_class = None

    @extend_schema(summary="List my projects")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    @extend_schema(summary="Add a project and link skills to it as evidence")
    def post(self, request, *args, **kwargs):
        return super().post(request, *args, **kwargs)

    def perform_create(self, serializer):
        serializer.save(profile=own_profile(self.request.user))


@extend_schema(tags=["profiles"])
class MyProjectDetailView(MyProjectsMixin, generics.RetrieveUpdateDestroyAPIView):
    http_method_names = ["get", "patch", "delete", "head", "options"]

    @extend_schema(summary="Get one of my projects")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    @extend_schema(summary="Edit one of my projects")
    def patch(self, request, *args, **kwargs):
        return super().patch(request, *args, **kwargs)

    @extend_schema(summary="Delete one of my projects")
    def delete(self, request, *args, **kwargs):
        return super().delete(request, *args, **kwargs)
