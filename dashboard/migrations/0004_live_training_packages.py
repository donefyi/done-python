from django.db import migrations


PACKAGES = (
    ('Train the Trainer', '4950'),
    ('Management Development Program', '9750'),
    ('Future Leaders Program', '6790'),
)


def add_live_training_packages(apps, schema_editor):
    connection = schema_editor.connection
    if 'company_extra_feature' not in connection.introspection.table_names():
        return

    with connection.cursor() as cursor:
        for title, price in PACKAGES:
            cursor.execute(
                'SELECT id FROM company_extra_feature WHERE LOWER(title) = LOWER(%s)',
                [title],
            )
            if cursor.fetchone() is None:
                cursor.execute(
                    'INSERT INTO company_extra_feature (title, price) VALUES (%s, %s)',
                    [title, price],
                )


class Migration(migrations.Migration):
    dependencies = [('dashboard', '0003_support_image')]
    operations = [migrations.RunPython(add_live_training_packages, migrations.RunPython.noop)]
