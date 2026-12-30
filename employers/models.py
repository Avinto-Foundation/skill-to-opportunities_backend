"""Employer company profile. An admin must verify it before candidate access/openings."""
from django.conf import settings
from django.db import models


class EmployerProfile(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending verification"
        VERIFIED = "verified", "Verified"
        REJECTED = "rejected", "Rejected"

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="employer_profile")
    company_name = models.CharField(max_length=150, blank=True)
    website = models.URLField(max_length=300, blank=True)
    description = models.TextField(blank=True)
    contact_phone = models.CharField(max_length=30, blank=True)
    hiring_contact_name = models.CharField(max_length=150, blank=True)
    hiring_contact_title = models.CharField(max_length=120, blank=True)
    hiring_contact_description = models.TextField(blank=True)
    hiring_contact_email = models.EmailField(blank=True)
    rejection_reason = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    @property
    def is_verified(self) -> bool:
        return self.status == self.Status.VERIFIED

    def __str__(self):
        return self.company_name or self.user.email
