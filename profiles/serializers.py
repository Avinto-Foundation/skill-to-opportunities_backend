"""Serializers for profiles and projects."""
from urllib.parse import urlparse

from rest_framework import serializers

from skills.models import Skill

from .models import CandidateProfile, Project


class SkillBriefSerializer(serializers.ModelSerializer):
    class Meta:
        model = Skill
        fields = ["id", "name"]


def active_skills():
    return Skill.objects.filter(is_active=True)


class ProjectSerializer(serializers.ModelSerializer):
    skills = SkillBriefSerializer(many=True, read_only=True)
    skill_ids = serializers.PrimaryKeyRelatedField(
        many=True, queryset=Skill.objects.none(), source="skills", write_only=True, required=False
    )

    class Meta:
        model = Project
        fields = ["id", "title", "description", "link_type", "url", "skills", "skill_ids", "created_at"]
        read_only_fields = ["id", "created_at"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["skill_ids"].child_relation.queryset = active_skills()

    def validate_url(self, value):
        if urlparse(value).scheme not in ("http", "https"):
            raise serializers.ValidationError("Enter a web link that starts with http:// or https://")
        return value

    def validate_title(self, value):
        if not value.strip():
            raise serializers.ValidationError("Enter a title.")
        return value.strip()


class MyProfileSerializer(serializers.ModelSerializer):
    skills = SkillBriefSerializer(many=True, read_only=True)
    skill_ids = serializers.PrimaryKeyRelatedField(
        many=True, queryset=Skill.objects.none(), source="skills", write_only=True, required=False
    )
    projects = ProjectSerializer(many=True, read_only=True)

    class Meta:
        model = CandidateProfile
        fields = ["id", "headline", "bio", "is_public", "skills", "skill_ids", "projects"]
        read_only_fields = ["id"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["skill_ids"].child_relation.queryset = active_skills()


class PublicProfileSerializer(serializers.ModelSerializer):
    """What visitors see. Only used for profiles marked public."""

    full_name = serializers.CharField(source="user.full_name", read_only=True)
    skills = SkillBriefSerializer(many=True, read_only=True)
    projects = ProjectSerializer(many=True, read_only=True)

    class Meta:
        model = CandidateProfile
        fields = ["id", "full_name", "headline", "bio", "skills", "projects"]
