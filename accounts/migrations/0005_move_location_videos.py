from django.db import migrations
from django.db.models import Q
from django.utils import timezone


def move_videos(apps, schema_editor):
    theme = apps.get_model("accounts", "LocationTemplateSettings")
    connection = schema_editor.connection
    rows = theme.objects.using(connection.alias).exclude(Q(intro_video="") & Q(outro_video="")).values_list(
        "location_id", "updated_by", "intro_video", "outro_video",
    )
    with connection.cursor() as cursor:
        for location_id, user_id, intro, outro in rows.iterator():
            cursor.execute(
                "SELECT id, intro_video, outro_video FROM intro_outro_video WHERE location_id = %s ORDER BY id LIMIT 1",
                [location_id],
            )
            existing = cursor.fetchone()
            if existing:
                row_id, current_intro, current_outro = existing
                if (intro and not current_intro) or (outro and not current_outro):
                    cursor.execute(
                        "UPDATE intro_outro_video SET intro_video = %s, outro_video = %s WHERE id = %s",
                        [current_intro or intro or None, current_outro or outro or None, row_id],
                    )
            else:
                cursor.execute(
                    "INSERT INTO intro_outro_video "
                    "(location_id, user_id, intro_video, outro_video, status, re_merge, is_segmented, created) "
                    "VALUES (%s, %s, %s, %s, 1, 0, 0, %s)",
                    [location_id, user_id or 0, intro or None, outro or None, timezone.now()],
                )


class Migration(migrations.Migration):
    dependencies = [("accounts", "0004_location_template_settings")]
    operations = [
        migrations.RunPython(move_videos, migrations.RunPython.noop),
        migrations.RemoveField(model_name="locationtemplatesettings", name="intro_video"),
        migrations.RemoveField(model_name="locationtemplatesettings", name="outro_video"),
    ]
