from django.contrib import admin

from .models import Application


@admin.register(Application)
class ApplicationAdmin(admin.ModelAdmin):
    list_display = ("candidate", "opening", "status", "submitted_at")
    list_filter = ("status",)
    readonly_fields = ("snapshot",)
