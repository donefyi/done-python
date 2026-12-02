
import os
import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from django.db import connection
from django.apps import apps

models_by_table = {
    model._meta.db_table: model
    for model in apps.get_app_config("legacydb").get_models()
}

with connection.cursor() as cursor:
    cursor.execute("""
        SELECT table_name, column_name, column_type, extra
        FROM information_schema.columns
        WHERE table_schema = 'donefyi_db'
          AND column_key = 'PRI'
        ORDER BY table_name
    """)
    rows = cursor.fetchall()

print("\nUNUSUAL PRIMARY KEY DETAILS")
print("=" * 120)

for table, column, db_type, extra in rows:
    model = models_by_table.get(table)

    if not model:
        continue

    pk = model._meta.pk
    django_type = type(pk).__name__

    is_unsigned = "unsigned" in db_type.lower()
    is_small_integer = any(
        db_type.lower().startswith(t)
        for t in ("tinyint", "smallint", "mediumint")
    )
    is_string = db_type.lower().startswith(
        ("varchar", "char", "text")
    )
    is_non_auto = "auto_increment" not in extra.lower()

    if is_unsigned or is_small_integer or is_string or is_non_auto:
        print(
            f"Table: {table}\n"
            f"  DB column: {column}\n"
            f"  DB type: {db_type}\n"
            f"  Extra: {extra}\n"
            f"  Django field: {django_type}\n"
            f"  Django auto-created: {pk.auto_created}\n"
            f"  Django primary key: {pk.name}\n"
            + "-" * 100
        )
