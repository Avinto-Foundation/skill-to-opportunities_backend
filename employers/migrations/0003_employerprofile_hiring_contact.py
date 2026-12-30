# Generated for employer hiring-contact details.
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("employers", "0002_employerprofile_contact_phone_and_more"),
    ]

    operations = [
        migrations.AddField(
            model_name="employerprofile",
            name="hiring_contact_name",
            field=models.CharField(blank=True, max_length=150),
        ),
        migrations.AddField(
            model_name="employerprofile",
            name="hiring_contact_title",
            field=models.CharField(blank=True, max_length=120),
        ),
        migrations.AddField(
            model_name="employerprofile",
            name="hiring_contact_description",
            field=models.TextField(blank=True),
        ),
        migrations.AddField(
            model_name="employerprofile",
            name="hiring_contact_email",
            field=models.EmailField(blank=True, max_length=254),
        ),
    ]
