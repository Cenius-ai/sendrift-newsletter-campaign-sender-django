"""Rename the message-template model.

The model was originally named ``Template``; it is now ``MessageTemplate`` so the name
describes the domain object rather than the rendering concept it is confused with. Only
the model name changes: the table is renamed in place and the campaign foreign key keeps
its ``template_id`` column.
"""
from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0001_initial"),
    ]

    operations = [
        migrations.RenameModel(old_name="Template", new_name="MessageTemplate"),
    ]
