from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [('dashboard', '0002_live_help_ai')]

    operations = [
        migrations.CreateModel(
            name='SupportImage',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('content', models.BinaryField()),
                ('message', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name='image', to='dashboard.supportmessage')),
            ],
        ),
    ]
