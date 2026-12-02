from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('dashboard', '0001_live_help')]

    operations = [
        migrations.AddField(
            model_name='supportconversation',
            name='awaiting_staff',
            field=models.BooleanField(default=True),
        ),
        migrations.AddField(
            model_name='supportmessage',
            name='from_ai',
            field=models.BooleanField(default=False),
        ),
    ]
