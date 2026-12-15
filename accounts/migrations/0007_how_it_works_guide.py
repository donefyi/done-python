from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("accounts", "0006_location_notification_settings")]
    operations = [
        migrations.CreateModel(
            name="HowItWorksGuide",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("location_id", models.PositiveBigIntegerField(db_index=True)),
                ("title", models.CharField(max_length=250)),
                ("department", models.CharField(blank=True, max_length=250)),
                ("kind", models.CharField(max_length=12)),
                ("video", models.FileField(blank=True, max_length=250, upload_to="how-it-works/")),
                ("sections", models.JSONField(default=list)),
                ("ppe", models.CharField(blank=True, max_length=500)),
                ("materials", models.CharField(blank=True, max_length=500)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
        ),
    ]
