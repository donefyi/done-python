import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("accounts", "0006_location_notification_settings")]
    operations = [
        migrations.CreateModel(
            name="LocationBirthdayCard",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("location_id", models.PositiveBigIntegerField()),
                ("brand_id", models.PositiveBigIntegerField()),
                ("message", models.TextField(default="Happy Birthday, {name}! Thank you for everything you bring to the team.")),
                ("media", models.CharField(blank=True, max_length=2000)),
                ("background", models.CharField(default="#0A1F3A", max_length=7)),
                ("text_color", models.CharField(default="#FFFFFF", max_length=7)),
                ("font", models.CharField(default="fraunces", max_length=16)),
                ("enabled", models.BooleanField(default=False)),
                ("schedule", models.CharField(default="day_0800", max_length=12)),
                ("updated_by", models.PositiveBigIntegerField(null=True)),
            ],
            options={"constraints": [models.UniqueConstraint(fields=("location_id", "brand_id"), name="birthday_card_location_brand")]},
        ),
        migrations.CreateModel(
            name="BirthdayCardDelivery",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("user_id", models.PositiveBigIntegerField()),
                ("birthday", models.DateField()),
                ("card", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to="accounts.locationbirthdaycard")),
            ],
            options={"constraints": [models.UniqueConstraint(fields=("card", "user_id", "birthday"), name="birthday_card_delivery_unique")]},
        ),
    ]
