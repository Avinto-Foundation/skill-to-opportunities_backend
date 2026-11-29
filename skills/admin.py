from django.contrib import admin

from .models import Skill, SkillAlias


class AliasInline(admin.TabularInline):
    model = SkillAlias
    extra = 1


@admin.register(Skill)
class SkillAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "is_active")
    search_fields = ("name", "aliases__alias")
    inlines = [AliasInline]
