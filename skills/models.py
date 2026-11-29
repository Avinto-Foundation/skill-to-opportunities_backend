"""Shared skill list. Every skill has one canonical name and any number of aliases."""
from django.db import models

from .utils import normalize


class Skill(models.Model):
    """A skill such as React. Aliases like "ReactJS" point to it."""

    name = models.CharField(max_length=80)
    normalized_name = models.CharField(max_length=80, unique=True, editable=False)
    category = models.CharField(max_length=60, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def save(self, *args, **kwargs):
        self.name = " ".join(self.name.split())
        self.normalized_name = normalize(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class SkillAlias(models.Model):
    """Another spelling of a skill. Stored normalised, so it is unique ignoring case."""

    skill = models.ForeignKey(Skill, on_delete=models.CASCADE, related_name="aliases")
    alias = models.CharField(max_length=80, unique=True)

    class Meta:
        ordering = ["alias"]

    def save(self, *args, **kwargs):
        self.alias = normalize(self.alias)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.alias} -> {self.skill.name}"


def find_skill(text: str, include_inactive: bool = False):
    """Returns the Skill that matches a name or alias, or None.

    Example: find_skill("  ReactJS ") returns the React skill if "reactjs" is an alias.
    """
    key = normalize(text)
    if not key:
        return None
    skills = Skill.objects.all() if include_inactive else Skill.objects.filter(is_active=True)
    skill = skills.filter(normalized_name=key).first()
    if skill:
        return skill
    return skills.filter(aliases__alias=key).first()
