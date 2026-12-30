"""Serializers for openings."""
from django.db import transaction
from django.utils import timezone
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from skills.models import Skill

from .models import Opening, OpeningSkill


class OpeningSkillSummary(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()


class OpeningSerializer(serializers.ModelSerializer):
    """The employer's own view of an opening, and the base for the public view."""

    company_name = serializers.CharField(source="employer.company_name", read_only=True)
    company_profile_id = serializers.IntegerField(source="employer.id", read_only=True)
    is_open = serializers.BooleanField(read_only=True)
    required_skills = serializers.SerializerMethodField()
    preferred_skills = serializers.SerializerMethodField()
    required_skill_ids = serializers.ListField(child=serializers.IntegerField(), write_only=True, required=False)
    preferred_skill_ids = serializers.ListField(child=serializers.IntegerField(), write_only=True, required=False)

    class Meta:
        model = Opening
        fields = [
            "id", "company_name", "company_profile_id", "title", "description", "opening_type", "deadline", "is_open", "is_published",
            "required_skills", "preferred_skills", "required_skill_ids", "preferred_skill_ids", "created_at",
        ]
        read_only_fields = ["id", "created_at"]

    def _skills(self, obj, kind):
        rows = [row for row in obj.opening_skills.all() if row.kind == kind]
        return OpeningSkillSummary([row.skill for row in sorted(rows, key=lambda r: r.skill.name)], many=True).data

    @extend_schema_field(OpeningSkillSummary(many=True))
    def get_required_skills(self, obj):
        return self._skills(obj, OpeningSkill.Kind.REQUIRED)

    @extend_schema_field(OpeningSkillSummary(many=True))
    def get_preferred_skills(self, obj):
        return self._skills(obj, OpeningSkill.Kind.PREFERRED)

    def validate_title(self, value):
        if not value.strip():
            raise serializers.ValidationError("Enter a title.")
        return value.strip()

    def validate_deadline(self, value):
        if value <= timezone.now():
            raise serializers.ValidationError("The deadline must be in the future.")
        return value

    def _existing_ids(self, kind):
        if not self.instance:
            return []
        return [r.skill_id for r in self.instance.opening_skills.all() if r.kind == kind]

    def validate(self, attrs):
        required = attrs.get("required_skill_ids", self._existing_ids(OpeningSkill.Kind.REQUIRED))
        preferred = attrs.get("preferred_skill_ids", self._existing_ids(OpeningSkill.Kind.PREFERRED))
        if len(set(required)) != len(required) or len(set(preferred)) != len(preferred):
            raise serializers.ValidationError("A skill can be listed only once.")
        if set(required) & set(preferred):
            raise serializers.ValidationError("A skill cannot be both required and preferred.")
        wanted = set(required) | set(preferred)
        found = set(Skill.objects.filter(id__in=wanted, is_active=True).values_list("id", flat=True))
        if wanted - found:
            raise serializers.ValidationError("Some skills do not exist or are not active.")
        publishing = attrs.get("is_published", self.instance.is_published if self.instance else False)
        employer = self.context["employer"]
        if publishing and not employer.is_verified:
            raise serializers.ValidationError("Your company must be verified by an admin before you can publish.")
        return attrs

    def _save_skills(self, opening, required, preferred):
        if required is not None or preferred is not None:
            if required is not None:
                opening.opening_skills.filter(kind=OpeningSkill.Kind.REQUIRED).delete()
            if preferred is not None:
                opening.opening_skills.filter(kind=OpeningSkill.Kind.PREFERRED).delete()
            rows = [OpeningSkill(opening=opening, skill_id=i, kind=OpeningSkill.Kind.REQUIRED) for i in (required or [])]
            rows += [OpeningSkill(opening=opening, skill_id=i, kind=OpeningSkill.Kind.PREFERRED) for i in (preferred or [])]
            OpeningSkill.objects.bulk_create(rows)

    @transaction.atomic
    def create(self, validated_data):
        required = validated_data.pop("required_skill_ids", None)
        preferred = validated_data.pop("preferred_skill_ids", None)
        opening = Opening.objects.create(**validated_data)
        self._save_skills(opening, required, preferred)
        return opening

    @transaction.atomic
    def update(self, instance, validated_data):
        required = validated_data.pop("required_skill_ids", None)
        preferred = validated_data.pop("preferred_skill_ids", None)
        for field, value in validated_data.items():
            setattr(instance, field, value)
        instance.save()
        self._save_skills(instance, required, preferred)
        return instance


class PublicOpeningSerializer(OpeningSerializer):
    """What visitors see: no draft flag and no write-only fields."""

    class Meta(OpeningSerializer.Meta):
        fields = [
            "id", "company_name", "company_profile_id", "title", "description", "opening_type", "deadline", "is_open",
            "required_skills", "preferred_skills", "created_at",
        ]
