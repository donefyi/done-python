from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("accounts", "0007_location_birthday_card")]
    operations = [
        migrations.CreateModel(
            name="LocationCertificateSettings",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("location_id", models.PositiveBigIntegerField()),
                ("brand_id", models.PositiveBigIntegerField()),
                ("show_location", models.BooleanField(default=True)),
                ("show_department", models.BooleanField(default=True)),
                ("show_signatures", models.BooleanField(default=True)),
                ("signatories", models.JSONField(blank=True, default=list)),
                ("auto_learning", models.BooleanField(default=True)),
                ("auto_advanced", models.BooleanField(default=True)),
                ("auto_accreditation", models.BooleanField(default=True)),
                ("auto_live_training", models.BooleanField(default=True)),
                ("expiry_months", models.PositiveSmallIntegerField(default=0)),
                ("renewal_reminder", models.BooleanField(default=False)),
            ],
            options={"constraints": [models.UniqueConstraint(fields=("location_id", "brand_id"), name="certificate_location_brand_unique")]},
        ),
    ]
