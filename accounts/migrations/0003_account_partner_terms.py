from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('accounts', '0002_account_region_defaults')]

    operations = [
        migrations.CreateModel(
            name='AccountPartnerTerms',
            fields=[
                ('partner_id', models.PositiveIntegerField(primary_key=True, serialize=False)),
                ('region_id', models.PositiveIntegerField(db_index=True, null=True)),
                ('entity_type', models.CharField(default='individual', max_length=12)),
                ('revenue_path', models.CharField(max_length=12)),
                ('license_year_one', models.PositiveSmallIntegerField(null=True)),
                ('license_year_two', models.PositiveSmallIntegerField(null=True)),
                ('license_year_three', models.PositiveSmallIntegerField(null=True)),
                ('integration_share', models.PositiveSmallIntegerField(null=True)),
                ('training_share', models.PositiveSmallIntegerField(null=True)),
                ('commission_share', models.PositiveSmallIntegerField(null=True)),
            ],
        ),
        migrations.CreateModel(
            name='AccountPartnerAgreement',
            fields=[
                ('partner_id', models.PositiveIntegerField(primary_key=True, serialize=False)),
                ('filename', models.CharField(max_length=250)),
                ('content', models.BinaryField()),
            ],
        ),
    ]
