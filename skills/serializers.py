"""Serializers for skills and aliases."""
from rest_framework import serializers

from .models import Skill, SkillAlias
from .utils import normalize


class SkillAliasSerializer(serializers.ModelSerializer):
    class Meta:
        model = SkillAlias
        fields = ["id", "alias"]
        read_only_fields = ["id"]

    def validate_alias(self, value):
        key = normalize(value)
        if not key:
            raise serializers.ValidationError("Enter an alias.")
        if SkillAlias.objects.filter(alias=key).exists():
            raise serializers.ValidationError("This alias already exists.")
        if Skill.objects.filter(normalized_name=key).exists():
            raise serializers.ValidationError("This is already the name of a skill.")
        return value


class SkillSerializer(serializers.ModelSerializer):
    aliases = SkillAliasSerializer(many=True, read_only=True)

    class Meta:
        model = Skill
        fields = ["id", "name", "category", "is_active", "aliases"]
        read_only_fields = ["id", "aliases"]

    def validate_name(self, value):
        key = normalize(value)
        if not key:
            raise serializers.ValidationError("Enter a skill name.")
        clash = Skill.objects.filter(normalized_name=key)
        if self.instance:
            clash = clash.exclude(pk=self.instance.pk)
        if clash.exists():
            raise serializers.ValidationError("A skill with this name already exists.")
        if SkillAlias.objects.filter(alias=key).exists():
            raise serializers.ValidationError("This name is already used as an alias of another skill.")
        return value
