"""Serializers for employer profiles."""
from urllib.parse import urlparse

from rest_framework import serializers

from .models import EmployerProfile


class MyEmployerSerializer(serializers.ModelSerializer):
    """The employer's own view. The status can be read but not changed."""

    is_verified = serializers.BooleanField(read_only=True)

    class Meta:
        model = EmployerProfile
        fields = ["id", "company_name", "website", "contact_phone", "description", "status", "rejection_reason", "is_verified"]
        read_only_fields = ["id", "status", "rejection_reason", "is_verified"]

    def validate_website(self, value):
        if value and urlparse(value).scheme not in ("http", "https"):
            raise serializers.ValidationError("Enter a web link that starts with http:// or https://")
        return value


class AdminEmployerSerializer(serializers.ModelSerializer):
    """The admin's view. The admin checks the company details, then changes the status.

    Rejecting needs a reason, which the employer can read.
    """

    email = serializers.EmailField(source="user.email", read_only=True)

    class Meta:
        model = EmployerProfile
        fields = ["id", "email", "company_name", "website", "contact_phone", "description", "status", "rejection_reason", "created_at"]
        read_only_fields = ["id", "email", "company_name", "website", "contact_phone", "description", "created_at"]

    def validate(self, attrs):
        status = attrs.get("status", self.instance.status if self.instance else None)
        reason = attrs.get("rejection_reason", self.instance.rejection_reason if self.instance else "").strip()
        if status == EmployerProfile.Status.REJECTED and not reason:
            raise serializers.ValidationError({"rejection_reason": "Give a reason when rejecting an employer."})
        if status != EmployerProfile.Status.REJECTED:
            attrs["rejection_reason"] = ""
        else:
            attrs["rejection_reason"] = reason
        return attrs
