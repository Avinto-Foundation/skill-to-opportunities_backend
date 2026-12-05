from django.contrib import admin

from .models import Opening, OpeningSkill


class OpeningSkillInline(admin.TabularInline):
    model = OpeningSkill
    extra = 0


@admin.register(Opening)
class OpeningAdmin(admin.ModelAdmin):
    list_display = ("title", "employer", "deadline", "is_published")
    inlines = [OpeningSkillInline]
