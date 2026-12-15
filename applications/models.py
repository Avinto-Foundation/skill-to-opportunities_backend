"""Applications. What a candidate submitted is saved as a frozen snapshot."""
from django.db import models

from openings.models import Opening
from profiles.models import CandidateProfile


class Application(models.Model):
    class Status(models.TextChoices):
        SUBMITTED = "submitted", "Submitted"          # set by the system
        UNDER_REVIEW = "under_review", "Under review"  # set by the employer
        SHORTLISTED = "shortlisted", "Shortlisted"     # set by the employer
        REJECTED = "rejected", "Rejected"              # set by the employer
        WITHDRAWN = "withdrawn", "Withdrawn"           # set by the candidate

    candidate = models.ForeignKey(CandidateProfile, on_delete=models.CASCADE, related_name="applications")
    opening = models.ForeignKey(Opening, on_delete=models.CASCADE, related_name="applications")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.SUBMITTED)
    rejection_reason = models.TextField(blank=True, default="")
    submitted_at = models.DateTimeField(auto_now_add=True)
    status_changed_at = models.DateTimeField(null=True, blank=True)
    # Frozen copy of the profile, the submitted projects and the match score at the moment of applying.
    # No endpoint ever changes it, so later profile edits do not affect an application that was already sent.
    snapshot = models.JSONField(editable=False)

    class Meta:
        ordering = ["-submitted_at", "-id"]
        constraints = [
            # One application per candidate and opening. This also blocks re-applying after a withdrawal.
            models.UniqueConstraint(fields=["candidate", "opening"], name="one_application_per_candidate_and_opening"),
        ]

    def __str__(self):
        return f"{self.candidate} -> {self.opening}"
