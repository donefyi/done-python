
import os
import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from django.db import connection
from django.apps import apps

# Map database table names to Django models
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
    db_primary_keys = cursor.fetchall()

matched = 0
not_found = []
type_mismatches = []

print("\nDATABASE PRIMARY KEY AUDIT")
print("=" * 110)

for table_name, column_name, column_type, extra in db_primary_keys:
    model = models_by_table.get(table_name)

    if model is None:
        not_found.append(table_name)
        continue

    matched += 1
    django_pk = model._meta.pk

    print(
        f"Table: {table_name:40} | "
        f"DB: {column_type:25} | "
        f"Django: {type(django_pk).__name__:15} | "
        f"PK: {django_pk.name}"
    )

print("\n" + "=" * 110)
print("TOTAL DATABASE PRIMARY KEYS:", len(db_primary_keys))
print("DJANGO MODELS MATCHED:", matched)
print("DJANGO MODELS NOT FOUND:", len(not_found))

if not_found:
    print("\nTABLES WITHOUT DJANGO MODEL:")
    for table in not_found:
        print(table)
