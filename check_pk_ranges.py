
import os
import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from django.db import connection

tables = [
    "checklist_instances",
    "groups",
    "users",
    "perm_data",
    "role_data",
    "role_perms",
    "user_perms",
    "msp_settings",
    "msp_imap_b8_filter",
    "users_programs_state_logs",
]

print("\nPRIMARY KEY VALUE AUDIT")
print("=" * 100)

with connection.cursor() as cursor:
    for table in tables:
        cursor.execute("""
            SELECT column_name, column_type, extra
            FROM information_schema.columns
            WHERE table_schema = 'donefyi_db'
              AND table_name = %s
              AND column_key = 'PRI'
        """, [table])

        column = cursor.fetchone()

        if not column:
            print(f"{table}: PRIMARY KEY NOT FOUND")
            continue

        column_name, column_type, extra = column

        cursor.execute(
            f"SELECT COUNT(*), MAX(`{column_name}`) "
            f"FROM `{table}`"
        )
        count, max_value = cursor.fetchone()

        print(f"\nTable: {table}")
        print(f"Database type: {column_type}")
        print(f"Auto increment: {extra}")
        print(f"Existing records: {count}")
        print(f"Maximum primary key: {max_value}")

print("\nAUDIT COMPLETED")
