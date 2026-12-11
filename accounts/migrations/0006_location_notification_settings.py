from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("accounts", "0005_move_location_videos")]

    operations = [
        migrations.CreateModel(
            name="LocationNotificationSetting",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("location_id", models.PositiveBigIntegerField()),
                ("event", models.CharField(max_length=48)),
                ("enabled", models.BooleanField(default=True)),
                ("updated_by", models.PositiveBigIntegerField()),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={
                "db_table": "location_notification_settings",
                "constraints": [
                    models.UniqueConstraint(fields=["location_id", "event"], name="location_notification_event_unique"),
                ],
            },
        ),
    ]
