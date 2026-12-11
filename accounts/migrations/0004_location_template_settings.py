from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("accounts", "0003_account_partner_terms")]

    operations = [
        migrations.CreateModel(
            name="LocationTemplateSettings",
            fields=[
                ("location_id", models.PositiveBigIntegerField(primary_key=True, serialize=False)),
                ("brand_name", models.CharField(blank=True, max_length=150)),
                ("brand_description", models.TextField(blank=True)),
                ("primary", models.CharField(default="#0A1F3A", max_length=7)),
                ("accent", models.CharField(default="#C6A15B", max_length=7)),
                ("background", models.CharField(default="#FAF7F1", max_length=7)),
                ("font", models.CharField(default="fraunces", max_length=10)),
                ("logo", models.FileField(blank=True, max_length=255)),
                ("intro_video", models.FileField(blank=True, max_length=255)),
                ("outro_video", models.FileField(blank=True, max_length=255)),
                ("updated_by", models.PositiveBigIntegerField(null=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={"db_table": "location_template_settings"},
        ),
    ]
