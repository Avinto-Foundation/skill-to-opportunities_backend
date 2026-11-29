"""Adds a starter list of skills and aliases. Safe to run more than once."""
from django.core.management.base import BaseCommand

from skills.models import Skill, SkillAlias, find_skill

STARTER = {
    "Frontend": {"React": ["ReactJS", "React.js"], "TypeScript": ["TS"], "JavaScript": ["JS"], "HTML": ["HTML5"], "CSS": ["CSS3"], "Tailwind CSS": ["Tailwind"], "Figma": []},
    "Backend": {"Python": [], "Django": [], "Node.js": ["NodeJS", "Node"], "REST API": ["REST", "RESTful API"], "PostgreSQL": ["Postgres"], "MySQL": [], "SQL": []},
    "Tools": {"Git": [], "GitHub": [], "Docker": [], "Linux": [], "Testing": ["Unit Testing"], "pytest": [], "Agile": ["Scrum"]},
    "Data": {"Pandas": [], "NumPy": [], "Machine Learning": ["ML"], "Data Analysis": []},
}


class Command(BaseCommand):
    help = "Create a starter list of skills with aliases."

    def handle(self, *args, **options):
        created = 0
        for category, skills in STARTER.items():
            for name, aliases in skills.items():
                skill = find_skill(name, include_inactive=True)
                if skill is None:
                    skill = Skill.objects.create(name=name, category=category)
                    created += 1
                for alias in aliases:
                    if find_skill(alias, include_inactive=True) is None:
                        SkillAlias.objects.create(skill=skill, alias=alias)
        self.stdout.write(self.style.SUCCESS(f"Done. {created} new skills added."))
