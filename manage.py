#!/usr/bin/env python3
"""Django command-line utility for Sendrift.

`runserver` performs a small, idempotent bootstrap first (schema + demo data) so a
fresh clone boots straight into a populated app without a manual migrate/seed step.
"""
import os
import sys


def main():
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "sendrift.settings")
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:  # pragma: no cover - only hit without Django installed
        raise ImportError(
            "Couldn't import Django. Are you sure it's installed and available on your "
            "PYTHONPATH? Did you forget to activate a virtual environment?"
        ) from exc

    if sys.argv[1:2] == ["runserver"]:
        import django

        django.setup()
        from core.bootstrap import ensure_ready

        ensure_ready()

    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
