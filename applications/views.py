
"""Application endpoints for candidates and employers."""
from django.db import IntegrityError, transaction
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics, status
from rest_framework.exceptions import APIException, NotFound, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsCandidate, IsVerifiedEmployer
from matching.service import match_for
from openings.views import public_queryset
from profiles.models import Project
from profiles.views import own_profile

from .models import Application
from .serializers import (
    ApplicationDetailSerializer,
    ApplicationSummarySerializer,
    ApplyInputSerializer,
    EmployerApplicationDetailSerializer,
    EmployerApplicationSummarySerializer,
    EmployerStatusSerializer,
)


class Conflict(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "You cannot apply to this opening again."
    default_code = "conflict"


def get_profile_completion_errors(profile):
    """Return the requirements a candidate must complete before applying."""
    missing = []

    if not profile.profile_picture:
        missing.append("Profile picture")

    if not profile.cv:
        missing.append("CV")

    if not profile.current_qualification or not profile.current_qualification.strip():
        missing.append("Educational qualification")

    if not profile.institution or not profile.institution.strip():
        missing.append("Educational institution")

    if not profile.field_of_study or not profile.field_of_study.strip():
        missing.append("Field of study")

    if not profile.projects.filter(url__startswith="http").exists():
        missing.append("At least one project with a valid link")

    return missing


def build_snapshot(user, profile, projects, match):
    return {
        "profile": {
            "full_name": user.full_name,
            "email": user.email,
            "headline": profile.headline,
            "bio": profile.bio,
            "current_qualification": profile.current_qualification,
            "institution": profile.institution,
            "field_of_study": profile.field_of_study,
            "graduation_year": profile.graduation_year,
            "skills": sorted(profile.skills.values_list("name", flat=True)),
        },
        "projects": [
            {
                "id": p.id,
                "title": p.title,
                "description": p.description,
                "link_type": p.link_type,
                "url": p.url,
                "skills": sorted(p.skills.values_list("name", flat=True)),
            }
            for p in projects
        ],
        "match": match,
    }


@extend_schema(tags=["applications"])
class ApplyView(APIView):
    permission_classes = [IsCandidate]

    @extend_schema(
        summary="Apply to an opening with chosen projects (candidates only)",
        description=(
            "Candidates must complete their profile before applying. "
            "The server checks the deadline. What you submit, and your match score, "
            "are saved as a frozen snapshot. You can apply to an opening only once, "
            "and never again after withdrawing."
        ),
        request=ApplyInputSerializer,
        responses={201: ApplicationDetailSerializer},
    )
    def post(self, request):
        data = ApplyInputSerializer(data=request.data)
        data.is_valid(raise_exception=True)

        profile = own_profile(request.user)

        missing = get_profile_completion_errors(profile)
        if missing:
            raise ValidationError({
                "detail": "Complete your candidate profile before applying.",
                "missing_requirements": missing,
            })

        with transaction.atomic():
            opening = public_queryset().filter(
                pk=data.validated_data["opening"]
            ).first()

            if opening is None:
                raise NotFound("Opening not found.")

            if opening.deadline <= timezone.now():
                raise ValidationError({
                    "detail": "This opening is closed. The deadline has passed."
                })

            previous = Application.objects.filter(
                candidate=profile,
                opening=opening,
            ).first()

            if previous:
                if previous.status == Application.Status.WITHDRAWN:
                    raise Conflict(
                        "You withdrew your application, so you cannot apply "
                        "to this opening again."
                    )
                raise Conflict("You have already applied to this opening.")

            ids = list(dict.fromkeys(data.validated_data["project_ids"]))

            projects = list(
                Project.objects.filter(
                    profile=profile,
                    id__in=ids,
                ).prefetch_related("skills")
            )

            if len(projects) != len(ids):
                raise ValidationError({
                    "project_ids": "You can only submit your own projects."
                })

            snapshot = build_snapshot(
                request.user,
                profile,
                projects,
                match_for(opening, profile),
            )

            try:
                with transaction.atomic():
                    application = Application.objects.create(
                        candidate=profile,
                        opening=opening,
                        snapshot=snapshot,
                    )
            except IntegrityError:
                raise Conflict("You have already applied to this opening.")

        return Response(
            ApplicationDetailSerializer(application).data,
            status=status.HTTP_201_CREATED,
        )


class MyApplicationsMixin:
    permission_classes = [IsCandidate]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Application.objects.none()

        return Application.objects.filter(
            candidate__user=self.request.user
        ).select_related("opening__employer")


@extend_schema(tags=["applications"], summary="List my applications (candidates only)")
class MyApplicationListView(MyApplicationsMixin, generics.ListAPIView):
    serializer_class = ApplicationSummarySerializer
    pagination_class = None


@extend_schema(tags=["applications"], summary="Get one of my applications with its frozen snapshot")
class MyApplicationDetailView(MyApplicationsMixin, generics.RetrieveAPIView):
    serializer_class = ApplicationDetailSerializer


@extend_schema(tags=["applications"])
class WithdrawView(MyApplicationsMixin, APIView):
    @extend_schema(
        summary="Withdraw my application",
        description=(
            "Not possible once the application is rejected. Withdrawing is final: "
            "you cannot apply to the same opening again."
        ),
        request=None,
        responses={200: ApplicationDetailSerializer},
    )
    def post(self, request, pk):
        application = self.get_queryset().filter(pk=pk).first()

        if application is None:
            raise NotFound("Application not found.")

        if application.status == Application.Status.REJECTED:
            raise ValidationError({
                "detail": "A rejected application cannot be withdrawn."
            })

        if application.status == Application.Status.WITHDRAWN:
            raise ValidationError({
                "detail": "This application is already withdrawn."
            })

        application.status = Application.Status.WITHDRAWN
        application.status_changed_at = timezone.now()
        application.save(update_fields=["status", "status_changed_at"])

        return Response(ApplicationDetailSerializer(application).data)


class ReceivedMixin:
    permission_classes = [IsVerifiedEmployer]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Application.objects.none()

        return Application.objects.filter(
            opening__employer__user=self.request.user
        ).select_related("opening__employer")


@extend_schema(
    tags=["applications"],
    summary="Applications to my openings (employers only)",
    parameters=[
        OpenApiParameter("opening", int, description="Only applications to this opening"),
        OpenApiParameter(
            "status",
            str,
            enum=[s for s in Application.Status.values],
            description="Only this status",
        ),
    ],
)
class ReceivedApplicationListView(ReceivedMixin, generics.ListAPIView):
    serializer_class = EmployerApplicationSummarySerializer
    pagination_class = None

    def get_queryset(self):
        applications = super().get_queryset()
        params = self.request.query_params

        if params.get("opening", "").isdigit():
            applications = applications.filter(
                opening_id=int(params["opening"])
            )

        if params.get("status") in Application.Status.values:
            applications = applications.filter(status=params["status"])

        return applications


@extend_schema(tags=["applications"])
class ReceivedApplicationDetailView(ReceivedMixin, generics.RetrieveAPIView):
    serializer_class = EmployerApplicationDetailSerializer

    @extend_schema(summary="Get one application to my opening, with its frozen snapshot")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    @extend_schema(
        summary="Set the status: under_review, shortlisted or rejected (employers only)",
        description="A withdrawn application cannot be changed.",
        request=EmployerStatusSerializer,
        responses={200: EmployerApplicationDetailSerializer},
    )
    def patch(self, request, *args, **kwargs):
        application = self.get_object()
        data = EmployerStatusSerializer(data=request.data)
        data.is_valid(raise_exception=True)

        if application.status == Application.Status.WITHDRAWN:
            raise ValidationError({
                "detail": (
                    "The candidate withdrew this application, "
                    "so it cannot be changed."
                )
            })

        application.status = data.validated_data["status"]
        application.rejection_reason = data.validated_data["rejection_reason"]
        application.status_changed_at = timezone.now()

        application.save(update_fields=[
            "status",
            "rejection_reason",
            "status_changed_at",
        ])

        return Response(EmployerApplicationDetailSerializer(application).data)
