"""Check the connection to the shared MySQL database."""

import argparse
import os
import sys
from contextlib import closing
from pathlib import Path

import MySQLdb
from dotenv import load_dotenv


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--env-file",
        type=Path,
        default=Path(__file__).resolve().parents[1] / ".env",
        help="Path to the database settings file (defaults to the parent project's .env).",
    )
    args = parser.parse_args()
    load_dotenv(args.env_file, interpolate=False)

    required = ("DB_DATABASE", "DB_USERNAME", "DB_PASSWORD")
    missing = [name for name in required if name not in os.environ]
    if missing:
        parser.error(f"Missing database settings: {', '.join(missing)}")

    try:
        port = int(os.getenv("DB_PORT", "3306"))
    except ValueError:
        parser.error("DB_PORT must be an integer.")
    if not 1 <= port <= 65535:
        parser.error("DB_PORT must be between 1 and 65535.")

    try:
        with closing(MySQLdb.connect(
            host=os.getenv("DB_HOST", "127.0.0.1"),
            port=port,
            user=os.environ["DB_USERNAME"],
            password=os.environ["DB_PASSWORD"],
            database=os.environ["DB_DATABASE"],
            charset="utf8mb4",
            connect_timeout=5,
        )) as connection:
            with closing(connection.cursor()) as cursor:
                cursor.execute("SELECT DATABASE()")
                database, = cursor.fetchone()
    except MySQLdb.Error as error:
        print(f"MySQL connection check failed (error {error.args[0]}).", file=sys.stderr)
        return 1

    print(f"Connected to MySQL database {database}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
