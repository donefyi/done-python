from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('accounts', '0001_account_contact')]

    operations = [
        migrations.CreateModel(
            name='AccountRegionDefaults',
            fields=[
                ('region_id', models.PositiveIntegerField(primary_key=True, serialize=False)),
                ('license_share', models.PositiveSmallIntegerField()),
            ],
        ),
    ]
