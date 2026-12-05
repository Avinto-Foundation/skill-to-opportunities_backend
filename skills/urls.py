from django.urls import path

from .views import SkillAliasCreateView, SkillAliasDeleteView, SkillDetailView, SkillListCreateView

urlpatterns = [
    path("", SkillListCreateView.as_view(), name="skill-list"),
    path("<int:pk>/", SkillDetailView.as_view(), name="skill-detail"),
    path("<int:skill_id>/aliases/", SkillAliasCreateView.as_view(), name="skill-alias-create"),
    path("aliases/<int:pk>/", SkillAliasDeleteView.as_view(), name="skill-alias-delete"),
]
