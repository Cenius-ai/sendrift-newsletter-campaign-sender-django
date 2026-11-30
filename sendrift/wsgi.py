"""WSGI entry point for Sendrift."""
import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "sendrift.settings")

application = get_wsgi_application()
