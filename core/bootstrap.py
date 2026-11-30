"""Idempotent boot bootstrap.

`python manage.py runserver` on a fresh clone must land on a populated app without a
manual migrate/seed step, so the runserver path calls :func:`ensure_ready` first:
it creates the schema when missing and seeds the demo workspace when the demo user
is absent. It is safe to call repeatedly and it never starts a server.
"""
import logging
import os

from django.core.management import call_command
from django.db import connection

logger = logging.getLogger(__name__)

DEMO_EMAIL = "cenius@cenius.ai"
_GUARD_ENV = "SENDRIFT_BOOTSTRAP_DONE"


def ensure_ready():
    if os.environ.get(_GUARD_ENV) == "1":
        return
    os.environ[_GUARD_ENV] = "1"

    try:
        tables = set(connection.introspection.table_names())
        if "core_subscriberlist" not in tables:
            logger.info("Sendrift: creating database schema")
            call_command("migrate", "--noinput", verbosity=0, interactive=False)

        from django.contrib.auth import get_user_model

        User = get_user_model()
        if not User.objects.filter(email=DEMO_EMAIL).exists():
            logger.info("Sendrift: seeding demo workspace")
            call_command("seed_demo", verbosity=0)
    except Exception:  # noqa: BLE001 - boot must continue and surface the real error
        logger.exception("Sendrift: bootstrap did not complete")
