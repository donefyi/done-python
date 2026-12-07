"""WSGI entry point for app.done.fyi. Run in a dedicated server process."""

import os
import sys
from pathlib import Path

from django.core.wsgi import get_wsgi_application


sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DJANGO_ENV", "production")
os.environ["DJANGO_SETTINGS_MODULE"] = "config.academy_settings"

application = get_wsgi_application()
