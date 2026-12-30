# Generated for candidate education, profile photo and private CV storage.
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("profiles", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="candidateprofile",
            name="current_qualification",
            field=models.CharField(blank=True, max_length=150),
        ),
        migrations.AddField(
            model_name="candidateprofile",
            name="institution",
            field=models.CharField(blank=True, max_length=180),
        ),
        migrations.AddField(
            model_name="candidateprofile",
            name="field_of_study",
            field=models.CharField(blank=True, max_length=150),
        ),
        migrations.AddField(
            model_name="candidateprofile",
            name="graduation_year",
            field=models.PositiveSmallIntegerField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="candidateprofile",
            name="profile_picture",
            field=models.ImageField(blank=True, null=True, upload_to="profiles/pictures/"),
        ),
        migrations.AddField(
            model_name="candidateprofile",
            name="cv",
            field=models.FileField(blank=True, null=True, upload_to="profiles/cvs/"),
        ),
    ]
