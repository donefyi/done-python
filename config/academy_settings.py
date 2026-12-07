"""Production settings for the DONE academy service."""

from .settings import *  # noqa: F403


DEBUG = False
ALLOWED_HOSTS = ["app.done.fyi"]
ROOT_URLCONF = "config.academy_urls"
WSGI_APPLICATION = None

SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = True
CSRF_TRUSTED_ORIGINS = ["https://app.done.fyi"]
CSRF_COOKIE_NAME = "done_academy_csrf"
CSRF_COOKIE_SECURE = True
SESSION_COOKIE_NAME = "done_academy_session"
SESSION_COOKIE_SECURE = True
