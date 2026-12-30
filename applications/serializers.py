
"""Serializers for applications."""
from rest_framework import serializers

from .models import Application


class ApplyInputSerializer(serializers.Serializer):
    opening = serializers.IntegerField(
        help_text="Id of the opening to apply to"
    )
    project_ids = serializers.ListField(
        child=serializers.IntegerField(),
        required=False,
        default=list,
        help_text="Ids of the projects to submit",
    )


class ApplicationSummarySerializer(serializers.ModelSerializer):
    opening_id = serializers.IntegerField(read_only=True)
    opening_title = serializers.CharField(
        source="opening.title",
        read_only=True,
    )
    company_name = serializers.CharField(
        source="opening.employer.company_name",
        read_only=True,
    )
    opening_is_open = serializers.BooleanField(
        source="opening.is_open",
        read_only=True,
    )
    score = serializers.SerializerMethodField()
    label = serializers.SerializerMethodField()
    rejection_reason = serializers.CharField(read_only=True)

    class Meta:
        model = Application
        fields = [
            "id",
            "opening_id",
            "opening_title",
            "company_name",
            "opening_is_open",
            "status",
            "rejection_reason",
            "submitted_at",
            "status_changed_at",
            "score",
            "label",
        ]

    def get_score(self, obj) -> int | None:
        return obj.snapshot["match"]["score"]

    def get_label(self, obj) -> str:
        return obj.snapshot["match"]["label"]


class ApplicationDetailSerializer(ApplicationSummarySerializer):
    """Adds the frozen snapshot of what was submitted."""

    class Meta(ApplicationSummarySerializer.Meta):
        fields = ApplicationSummarySerializer.Meta.fields + ["snapshot"]


class EmployerApplicationSummarySerializer(ApplicationSummarySerializer):
    candidate_name = serializers.SerializerMethodField()
    candidate_profile_id = serializers.IntegerField(source="candidate.id", read_only=True)

    class Meta(ApplicationSummarySerializer.Meta):
        fields = ApplicationSummarySerializer.Meta.fields + ["candidate_name", "candidate_profile_id"]

    def get_candidate_name(self, obj) -> str:
        return obj.snapshot["profile"]["full_name"]


class EmployerApplicationDetailSerializer(EmployerApplicationSummarySerializer):
    class Meta(EmployerApplicationSummarySerializer.Meta):
        fields = EmployerApplicationSummarySerializer.Meta.fields + ["snapshot"]


class EmployerStatusSerializer(serializers.Serializer):
    """The employer can update an application's status and rejection reason."""

    status = serializers.ChoiceField(
        choices=[
            Application.Status.UNDER_REVIEW,
            Application.Status.SHORTLISTED,
            Application.Status.REJECTED,
        ]
    )
    rejection_reason = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
    )

    def validate(self, attrs):
        if attrs["status"] == Application.Status.REJECTED:
            if not attrs.get("rejection_reason", "").strip():
                raise serializers.ValidationError({
                    "rejection_reason": (
                        "A reason is required when rejecting an application."
                    )
                })
        else:
            attrs["rejection_reason"] = ""

        return attrs
