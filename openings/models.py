"""Job and internship openings with required and preferred skills."""
from django.db import models
from django.utils import timezone

from employers.models import EmployerProfile
from skills.models import Skill


class Opening(models.Model):
    class OpeningType(models.TextChoices):
        JOB = "job", "Job"
        INTERNSHIP = "internship", "Internship"
        OTHER = "other", "Other"

    employer = models.ForeignKey(EmployerProfile, on_delete=models.CASCADE, related_name="openings")
    title = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    opening_type = models.CharField(max_length=20, choices=OpeningType.choices, default=OpeningType.INTERNSHIP)
    deadline = models.DateTimeField()
    is_published = models.BooleanField(default=False)
    skills = models.ManyToManyField(Skill, through="OpeningSkill", related_name="openings")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["deadline", "id"]

    @property
    def is_open(self) -> bool:
        """Applications are open until the deadline passes."""
        return self.deadline > timezone.now()

    def __str__(self):
        return self.title


class OpeningSkill(models.Model):
    class Kind(models.TextChoices):
        REQUIRED = "required", "Required"
        PREFERRED = "preferred", "Preferred"

    opening = models.ForeignKey(Opening, on_delete=models.CASCADE, related_name="opening_skills")
    skill = models.ForeignKey(Skill, on_delete=models.CASCADE)
    kind = models.CharField(max_length=20, choices=Kind.choices)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["opening", "skill"], name="unique_skill_per_opening")]
