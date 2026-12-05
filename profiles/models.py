"""Candidate profile and the projects that act as evidence for skills."""
from django.conf import settings
from django.db import models

from skills.models import Skill


class CandidateProfile(models.Model):
    """One profile per candidate. Private by default."""

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="candidate_profile")
    headline = models.CharField(max_length=120, blank=True)
    bio = models.TextField(blank=True)
    is_public = models.BooleanField(default=False)
    skills = models.ManyToManyField(Skill, blank=True, related_name="candidate_profiles")

    def __str__(self):
        return f"Profile of {self.user.email}"


class Project(models.Model):
    """A piece of work (repository, live demo, design file) that backs up skills."""

    class LinkType(models.TextChoices):
        GITHUB = "github", "GitHub repository"
        DEMO = "demo", "Live demo"
        FIGMA = "figma", "Figma file"
        OTHER = "other", "Other"

    profile = models.ForeignKey(CandidateProfile, on_delete=models.CASCADE, related_name="projects")
    title = models.CharField(max_length=120)
    description = models.TextField(blank=True)
    link_type = models.CharField(max_length=20, choices=LinkType.choices, default=LinkType.GITHUB)
    url = models.URLField(max_length=500)
    skills = models.ManyToManyField(Skill, blank=True, related_name="projects")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return self.title
