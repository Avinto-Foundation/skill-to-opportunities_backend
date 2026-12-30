"""Serializers for candidate profiles and projects."""
from pathlib import Path
from urllib.parse import urlparse

from PIL import Image
from rest_framework import serializers

from skills.models import Skill

from .models import CandidateProfile, Project


MAX_PHOTO_SIZE = 5 * 1024 * 1024
MAX_CV_SIZE = 10 * 1024 * 1024


def active_skills():
    return Skill.objects.filter(is_active=True)


def validate_profile_photo(upload):
    if upload.size > MAX_PHOTO_SIZE:
        raise serializers.ValidationError("Profile pictures must be 5 MB or smaller.")
    if Path(upload.name).suffix.lower() not in {".jpg", ".jpeg", ".png", ".webp"}:
        raise serializers.ValidationError("Upload a JPG, PNG or WEBP image.")
    try:
        upload.seek(0)
        image = Image.open(upload)
        image.verify()
    except Exception:
        raise serializers.ValidationError("The uploaded file is not a valid image.")
    finally:
        upload.seek(0)
    return upload


def validate_cv(upload):
    if upload.size > MAX_CV_SIZE:
        raise serializers.ValidationError("CV files must be 10 MB or smaller.")
    if Path(upload.name).suffix.lower() != ".pdf":
        raise serializers.ValidationError("Upload your CV as a PDF file.")
    signature = upload.read(5)
    upload.seek(0)
    if signature != b"%PDF-":
        raise serializers.ValidationError("The uploaded file is not a valid PDF.")
    return upload


class SkillBriefSerializer(serializers.ModelSerializer):
    class Meta:
        model = Skill
        fields = ["id", "name"]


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


class ProfileLinksMixin:
    def _file_url(self, obj, endpoint):
        field_name = "profile_picture" if endpoint == "photo" else "cv"
        if not getattr(obj, field_name, None):
            return None
        request = self.context.get("request")
        from django.urls import reverse
        url = reverse(f"candidate-{endpoint}", kwargs={"pk": obj.pk})
        return request.build_absolute_uri(url) if request else url

    def get_profile_picture_url(self, obj):
        return self._file_url(obj, "photo")

    def get_cv_url(self, obj):
        return self._file_url(obj, "cv")


class MyProfileSerializer(ProfileLinksMixin, serializers.ModelSerializer):
    skills = SkillBriefSerializer(many=True, read_only=True)
    skill_ids = serializers.PrimaryKeyRelatedField(
        many=True, queryset=Skill.objects.none(), source="skills", write_only=True, required=False
    )
    projects = ProjectSerializer(many=True, read_only=True)
    profile_picture_url = serializers.SerializerMethodField()
    cv_url = serializers.SerializerMethodField()

    class Meta:
        model = CandidateProfile
        fields = [
            "id", "headline", "bio", "is_public", "current_qualification",
            "institution", "field_of_study", "graduation_year",
            "profile_picture_url", "cv_url", "skills", "skill_ids", "projects",
        ]
        read_only_fields = ["id", "is_public", "profile_picture_url", "cv_url"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["skill_ids"].child_relation.queryset = active_skills()

    def validate_graduation_year(self, value):
        if value is not None and not 1950 <= value <= 2100:
            raise serializers.ValidationError("Enter a valid graduation year.")
        return value


class CandidateDirectorySerializer(ProfileLinksMixin, serializers.ModelSerializer):
    """Candidate information visible only to verified employers."""

    full_name = serializers.CharField(source="user.full_name", read_only=True)
    skills = SkillBriefSerializer(many=True, read_only=True)
    projects = ProjectSerializer(many=True, read_only=True)
    profile_picture_url = serializers.SerializerMethodField()
    cv_url = serializers.SerializerMethodField()

    class Meta:
        model = CandidateProfile
        fields = [
            "id", "full_name", "headline", "bio", "current_qualification",
            "institution", "field_of_study", "graduation_year",
            "profile_picture_url", "cv_url", "skills", "projects",
        ]
