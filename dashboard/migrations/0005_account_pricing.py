from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('dashboard', '0004_live_training_packages')]

    operations = [
        migrations.CreateModel(
            name='AccountPricing',
            fields=[
                ('id', models.PositiveSmallIntegerField(default=1, editable=False, primary_key=True, serialize=False)),
                ('primary', models.DecimalField(decimal_places=2, default=159, max_digits=10)),
                ('other', models.DecimalField(decimal_places=2, default=39, max_digits=10)),
                ('custom_app', models.DecimalField(decimal_places=2, default=59, max_digits=10)),
                ('annual_discount', models.DecimalField(decimal_places=2, default=18, max_digits=5)),
            ],
        ),
    ]
