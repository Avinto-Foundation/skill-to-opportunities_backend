"""Serializers for employer profiles."""
from urllib.parse import urlparse

from rest_framework import serializers

from .models import EmployerProfile


class MyEmployerSerializer(serializers.ModelSerializer):
    """The employer's own view. The status can be read but not changed."""

    is_verified = serializers.BooleanField(read_only=True)

    class Meta:
        model = EmployerProfile
        fields = ["id", "company_name", "website", "description", "status", "is_verified"]
        read_only_fields = ["id", "status", "is_verified"]

    def validate_website(self, value):
        if value and urlparse(value).scheme not in ("http", "https"):
            raise serializers.ValidationError("Enter a web link that starts with http:// or https://")
        return value


class AdminEmployerSerializer(serializers.ModelSerializer):
    """The admin's view. Only the status can be changed."""

    email = serializers.EmailField(source="user.email", read_only=True)

    class Meta:
        model = EmployerProfile
        fields = ["id", "email", "company_name", "website", "description", "status", "created_at"]
        read_only_fields = ["id", "email", "company_name", "website", "description", "created_at"]
