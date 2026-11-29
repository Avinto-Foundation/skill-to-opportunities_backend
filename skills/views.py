"""Skill endpoints. Anyone can read the list; only admins can change it."""
from django.db.models import Q
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics, permissions
from rest_framework.exceptions import NotFound
from rest_framework.response import Response

from accounts.models import Role
from accounts.permissions import IsAdminRole

from .models import Skill, SkillAlias
from .permissions import IsAdminOrReadOnly
from .serializers import SkillAliasSerializer, SkillSerializer
from .utils import normalize


def visible_skills(user):
    """Admins see every skill; everyone else sees only active ones."""
    skills = Skill.objects.prefetch_related("aliases")
    if user.is_authenticated and user.role == Role.ADMIN:
        return skills
    return skills.filter(is_active=True)


@extend_schema(tags=["skills"])
class SkillListCreateView(generics.ListCreateAPIView):
    serializer_class = SkillSerializer
    permission_classes = [IsAdminOrReadOnly]
    pagination_class = None

    def get_queryset(self):
        skills = visible_skills(self.request.user)
        search = normalize(self.request.query_params.get("search", ""))
        if search:
            skills = skills.filter(Q(normalized_name__contains=search) | Q(aliases__alias__contains=search)).distinct()
        return skills

    @extend_schema(
        summary="List skills (with aliases). Search matches names and aliases.",
        parameters=[OpenApiParameter("search", str, description="Text to look for, for example reactjs")],
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    @extend_schema(summary="Create a skill (admin only)")
    def post(self, request, *args, **kwargs):
        return super().post(request, *args, **kwargs)


@extend_schema(tags=["skills"])
class SkillDetailView(generics.RetrieveUpdateAPIView):
    serializer_class = SkillSerializer
    permission_classes = [IsAdminOrReadOnly]
    http_method_names = ["get", "patch", "head", "options"]

    def get_queryset(self):
        return visible_skills(self.request.user)

    @extend_schema(summary="Get one skill")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    @extend_schema(summary="Edit a skill or deactivate it (admin only)")
    def patch(self, request, *args, **kwargs):
        return super().patch(request, *args, **kwargs)


@extend_schema(tags=["skills"], summary="Add an alias to a skill (admin only)")
class SkillAliasCreateView(generics.CreateAPIView):
    serializer_class = SkillAliasSerializer
    permission_classes = [IsAdminRole]

    def perform_create(self, serializer):
        try:
            skill = Skill.objects.get(pk=self.kwargs["skill_id"])
        except Skill.DoesNotExist:
            raise NotFound("Skill not found.")
        serializer.save(skill=skill)


@extend_schema(tags=["skills"], summary="Delete an alias (admin only)")
class SkillAliasDeleteView(generics.DestroyAPIView):
    queryset = SkillAlias.objects.all()
    serializer_class = SkillAliasSerializer
    permission_classes = [IsAdminRole]
