"""Creates an employer profile whenever an employer account is created."""
from django.conf import settings
from django.db.models.signals import post_save
from django.dispatch import receiver

from accounts.models import Role

from .models import EmployerProfile


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def create_employer_profile(sender, instance, created, **kwargs):
    if created and instance.role == Role.EMPLOYER:
        EmployerProfile.objects.get_or_create(user=instance, defaults={"company_name": instance.full_name})
