from django.contrib import admin

from .models import CandidateProfile, Project


class ProjectInline(admin.TabularInline):
    model = Project
    extra = 0


@admin.register(CandidateProfile)
class CandidateProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "headline", "is_public")
    inlines = [ProjectInline]
