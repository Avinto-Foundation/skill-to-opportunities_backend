"""Private candidate profile, portfolio, photo and CV endpoints."""
from pathlib import Path
import mimetypes

from django.db.models import Q
from django.http import FileResponse
from django.utils.text import get_valid_filename
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics, permissions, serializers, status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.exceptions import NotFound

from accounts.models import Role
from accounts.permissions import IsCandidate, IsVerifiedEmployer

from .models import CandidateProfile, Project
from .serializers import (
    CandidateDirectorySerializer,
    MyProfileSerializer,
    ProjectSerializer,
    validate_cv,
    validate_profile_photo,
)


def own_profile(user):
    profile, _ = CandidateProfile.objects.get_or_create(user=user)
    return profile


class PhotoUploadSerializer(serializers.Serializer):
    photo = serializers.ImageField(validators=[validate_profile_photo])


class CVUploadSerializer(serializers.Serializer):
    cv = serializers.FileField(validators=[validate_cv])


@extend_schema(tags=["profiles"])
class MyProfileView(generics.RetrieveUpdateAPIView):
    serializer_class = MyProfileSerializer
    permission_classes = [IsCandidate]
    http_method_names = ["get", "patch", "head", "options"]

    def get_object(self):
        return own_profile(self.request.user)

    @extend_schema(summary="Get my candidate profile")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    @extend_schema(summary="Edit my introduction, education and skills")
    def patch(self, request, *args, **kwargs):
        return super().patch(request, *args, **kwargs)


@extend_schema(tags=["profiles"], summary="Upload or replace my profile picture")
class MyProfilePhotoView(APIView):
    permission_classes = [IsCandidate]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        data = PhotoUploadSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        profile = own_profile(request.user)
        old_name = profile.profile_picture.name if profile.profile_picture else None
        profile.profile_picture = data.validated_data["photo"]
        profile.save(update_fields=["profile_picture"])
        if old_name and old_name != profile.profile_picture.name:
            profile.profile_picture.storage.delete(old_name)
        return Response(MyProfileSerializer(profile, context={"request": request}).data)

    def delete(self, request):
        profile = own_profile(request.user)
        if profile.profile_picture:
            profile.profile_picture.delete(save=False)
            profile.profile_picture = None
            profile.save(update_fields=["profile_picture"])
        return Response(status=status.HTTP_204_NO_CONTENT)


@extend_schema(tags=["profiles"], summary="Upload or replace my CV (PDF)")
class MyProfileCVView(APIView):
    permission_classes = [IsCandidate]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        data = CVUploadSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        profile = own_profile(request.user)
        old_name = profile.cv.name if profile.cv else None
        profile.cv = data.validated_data["cv"]
        profile.save(update_fields=["cv"])
        if old_name and old_name != profile.cv.name:
            profile.cv.storage.delete(old_name)
        return Response(MyProfileSerializer(profile, context={"request": request}).data)

    def delete(self, request):
        profile = own_profile(request.user)
        if profile.cv:
            profile.cv.delete(save=False)
            profile.cv = None
            profile.save(update_fields=["cv"])
        return Response(status=status.HTTP_204_NO_CONTENT)


class CandidatePrivateFileView(APIView):
    """Streams a candidate's uploaded file only to that candidate or a verified employer."""

    permission_classes = [permissions.IsAuthenticated]
    file_field = ""
    content_type = "application/octet-stream"
    as_attachment = False

    def get(self, request, pk):
        profile = CandidateProfile.objects.select_related("user").filter(pk=pk).first()
        if profile is None:
            raise NotFound("Candidate profile not found.")

        is_owner = profile.user_id == request.user.id and request.user.role == Role.CANDIDATE
        is_verified_employer = (
            request.user.role == Role.EMPLOYER
            and hasattr(request.user, "employer_profile")
            and request.user.employer_profile.is_verified
        )
        if not (is_owner or is_verified_employer):
            raise NotFound("Candidate file not found.")

        uploaded_file = getattr(profile, self.file_field)
        if not uploaded_file:
            raise NotFound("This file has not been uploaded.")

        try:
            uploaded_file.open("rb")
        except (FileNotFoundError, OSError):
            raise NotFound("The stored file could not be found.")
        filename = get_valid_filename(Path(uploaded_file.name).name)
        content_type = self.content_type
        if self.file_field == "profile_picture":
            content_type = mimetypes.guess_type(filename)[0] or "application/octet-stream"
        response = FileResponse(
            uploaded_file,
            as_attachment=self.as_attachment,
            filename=filename,
            content_type=content_type,
        )
        response["Cache-Control"] = "private, no-store"
        response["X-Content-Type-Options"] = "nosniff"
        return response


class CandidatePhotoView(CandidatePrivateFileView):
    file_field = "profile_picture"
    content_type = "image/jpeg"


class CandidateCVView(CandidatePrivateFileView):
    file_field = "cv"
    content_type = "application/pdf"
    as_attachment = True


@extend_schema(
    tags=["profiles"],
    summary="Browse candidate profiles (verified employers only)",
    parameters=[
        OpenApiParameter("skill", int, description="Filter by a listed or project-backed skill id"),
        OpenApiParameter("search", str, description="Search candidate name, introduction, education or skills"),
    ],
)
class CandidateDirectoryListView(generics.ListAPIView):
    serializer_class = CandidateDirectorySerializer
    permission_classes = [IsVerifiedEmployer]
    pagination_class = None

    def get_queryset(self):
        profiles = CandidateProfile.objects.select_related("user").prefetch_related(
            "skills", "projects__skills"
        ).order_by("user__full_name", "id")
        params = self.request.query_params
        skill = params.get("skill", "")
        if skill.isdigit():
            profiles = profiles.filter(
                Q(skills__id=int(skill)) | Q(projects__skills__id=int(skill))
            )
        search = params.get("search", "").strip()
        if search:
            profiles = profiles.filter(
                Q(user__full_name__icontains=search)
                | Q(headline__icontains=search)
                | Q(bio__icontains=search)
                | Q(current_qualification__icontains=search)
                | Q(institution__icontains=search)
                | Q(field_of_study__icontains=search)
                | Q(skills__name__icontains=search)
                | Q(projects__title__icontains=search)
            )
        return profiles.distinct()


@extend_schema(
    tags=["profiles"],
    summary="View a candidate profile (owner or verified employer only)",
)
class CandidateDirectoryDetailView(generics.RetrieveAPIView):
    serializer_class = CandidateDirectorySerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        profiles = CandidateProfile.objects.select_related("user").prefetch_related(
            "skills", "projects__skills"
        )
        if getattr(self, "swagger_fake_view", False):
            return profiles.none()
        user = self.request.user
        if user.role == Role.CANDIDATE:
            return profiles.filter(user=user)
        if user.role == Role.EMPLOYER and hasattr(user, "employer_profile") and user.employer_profile.is_verified:
            return profiles
        return profiles.none()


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
