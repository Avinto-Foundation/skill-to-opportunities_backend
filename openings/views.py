"""Opening endpoints: public browsing and employer management."""
from django.db.models import Q
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics, permissions
from rest_framework.exceptions import NotFound
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import Role
from accounts.permissions import IsCandidate, IsEmployer
from employers.models import EmployerProfile
from employers.views import own_employer_profile
from matching.scoring import SkillRef, compute_match
from profiles.models import Project
from profiles.views import own_profile

from .models import Opening, OpeningSkill
from .serializers import OpeningSerializer, PublicOpeningSerializer


def base_queryset():
    return Opening.objects.select_related("employer").prefetch_related("opening_skills__skill")


def public_queryset():
    """Published openings of verified employers only."""
    return base_queryset().filter(is_published=True, employer__status=EmployerProfile.Status.VERIFIED)


@extend_schema(tags=["openings"])
class OpeningListView(generics.ListAPIView):
    serializer_class = PublicOpeningSerializer
    permission_classes = [permissions.AllowAny]
    pagination_class = None

    def get_queryset(self):
        openings = public_queryset()
        params = self.request.query_params
        search = params.get("search", "").strip()
        if search:
            openings = openings.filter(Q(title__icontains=search) | Q(description__icontains=search) | Q(employer__company_name__icontains=search))
        skill = params.get("skill", "")
        if skill.isdigit():
            openings = openings.filter(opening_skills__skill_id=int(skill)).distinct()
        if params.get("open") == "true":
            openings = openings.filter(deadline__gt=timezone.now())
        return openings

    @extend_schema(
        summary="Browse published openings (public)",
        parameters=[
            OpenApiParameter("search", str, description="Text in the title, description or company name"),
            OpenApiParameter("skill", int, description="Only openings that ask for this skill id"),
            OpenApiParameter("open", bool, description="true hides openings whose deadline has passed"),
        ],
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


@extend_schema(tags=["openings"], summary="Get one opening. Drafts are only visible to their employer.")
class OpeningDetailView(generics.RetrieveAPIView):
    serializer_class = PublicOpeningSerializer
    permission_classes = [permissions.AllowAny]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Opening.objects.none()
        user = self.request.user
        if user.is_authenticated and user.role == Role.EMPLOYER:
            return base_queryset().filter(Q(is_published=True, employer__status=EmployerProfile.Status.VERIFIED) | Q(employer__user=user))
        return public_queryset()


class MyOpeningsMixin:
    serializer_class = OpeningSerializer
    permission_classes = [IsEmployer]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Opening.objects.none()
        return base_queryset().filter(employer__user=self.request.user)

    def get_serializer_context(self):
        context = super().get_serializer_context()
        if self.request.user.is_authenticated and self.request.user.role == Role.EMPLOYER:
            context["employer"] = own_employer_profile(self.request.user)
        return context


@extend_schema(tags=["openings"])
class MyOpeningListCreateView(MyOpeningsMixin, generics.ListCreateAPIView):
    pagination_class = None

    @extend_schema(summary="List my openings, including drafts (employers only)")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    @extend_schema(summary="Create an opening with required and preferred skills and a deadline")
    def post(self, request, *args, **kwargs):
        return super().post(request, *args, **kwargs)

    def perform_create(self, serializer):
        serializer.save(employer=own_employer_profile(self.request.user))


@extend_schema(tags=["openings"])
class MyOpeningDetailView(MyOpeningsMixin, generics.RetrieveUpdateDestroyAPIView):
    http_method_names = ["get", "patch", "delete", "head", "options"]

    @extend_schema(summary="Get one of my openings")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    @extend_schema(summary="Edit or publish one of my openings")
    def patch(self, request, *args, **kwargs):
        return super().patch(request, *args, **kwargs)

    @extend_schema(summary="Delete one of my openings")
    def delete(self, request, *args, **kwargs):
        return super().delete(request, *args, **kwargs)


@extend_schema(
    tags=["openings"],
    summary="My match score for a published opening (candidates only)",
    description="Compares the candidate's skills and project evidence with the opening's required and preferred skills. "
    "The score is only a guide and never rejects anyone.",
    responses={200: dict},
)
class OpeningMatchView(APIView):
    permission_classes = [IsCandidate]

    def get(self, request, pk):
        opening = public_queryset().filter(pk=pk).first()
        if opening is None:
            raise NotFound("Opening not found.")
        profile = own_profile(request.user)
        listed_ids = set(profile.skills.values_list("id", flat=True))
        proven_ids = set(Project.objects.filter(profile=profile).values_list("skills__id", flat=True)) - {None}
        rows = opening.opening_skills.select_related("skill")
        required = [SkillRef(r.skill_id, r.skill.name) for r in rows if r.kind == OpeningSkill.Kind.REQUIRED]
        preferred = [SkillRef(r.skill_id, r.skill.name) for r in rows if r.kind == OpeningSkill.Kind.PREFERRED]
        result = compute_match(required, preferred, proven_ids, listed_ids)
        result["opening_id"] = opening.id
        return Response(result)
