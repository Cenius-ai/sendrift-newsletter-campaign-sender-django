"""Deliver every queue job whose scheduled time has passed.

`python manage.py process_queue` is the cron-shaped twin of the queue page button.
"""
from django.core.management.base import BaseCommand

from core.services.delivery import process_due_jobs


class Command(BaseCommand):
    help = "Process due queue jobs, materialising recipients and marking campaigns sent."

    def add_arguments(self, parser):
        parser.add_argument(
            "--email",
            default=None,
            help="Only process jobs belonging to this operator email.",
        )

    def handle(self, *args, **options):
        owner = None
        if options["email"]:
            from django.contrib.auth import get_user_model

            owner = get_user_model().objects.filter(email__iexact=options["email"]).first()
            if owner is None:
                self.stderr.write(f"no operator with email {options['email']}")
                return

        report = process_due_jobs(owner=owner)
        for item in report["sent"]:
            self.stdout.write(
                self.style.SUCCESS(
                    f"sent {item['campaign'].name} to {item['recipients']} recipient(s)"
                )
            )
        for item in report["failed"]:
            self.stderr.write(f"skipped {item['campaign'].name}: {item['reason']}")
        self.stdout.write(
            f"due jobs processed: {len(report['sent'])} sent, {len(report['failed'])} failed, "
            f"{report['waiting']} still waiting"
        )
