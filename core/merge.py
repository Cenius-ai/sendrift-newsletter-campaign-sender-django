"""Merge-tag substitution for templates and campaigns.

Merge tags are the only dynamic part of a message; unknown braces are left untouched
so a typo is visible to the operator instead of silently disappearing.
"""
import re

# (token, human label, sample value used in previews)
MERGE_TAGS = [
    ("first_name", "Recipient first name", "Marta"),
    ("email", "Recipient email", "marta@fernwoodstudio.com"),
    ("list_name", "Subscriber list name", "Field Notes Weekly"),
    ("unsubscribe_url", "Unsubscribe link", "https://sendrift.local/u/3f1c9a2e/"),
]

MERGE_TAG_TOKENS = [token for token, _label, _sample in MERGE_TAGS]

# A fixed, literal pattern: no part of it is assembled from runtime input.
_TAG_RE = re.compile(r"\{\{\s*(first_name|email|list_name|unsubscribe_url)\s*\}\}")

SAMPLE_VALUES = {token: sample for token, _label, sample in MERGE_TAGS}


def render_merge_tags(text, values):
    """Replace known `{{tag}}` tokens with the supplied values."""
    if not text:
        return ""

    def replace(match):
        token = match.group(1)
        value = values.get(token)
        return str(value) if value is not None else match.group(0)

    return _TAG_RE.sub(replace, text)


def recipient_values(recipient, list_name, base_url):
    """Merge values for a materialised campaign recipient."""
    return {
        "first_name": recipient.display_name,
        "email": recipient.email_snapshot,
        "list_name": list_name,
        "unsubscribe_url": f"{base_url}/u/{recipient.token}/",
    }


def subscriber_values(subscriber, list_name, base_url):
    """Merge values for a subscriber that has not been materialised yet (previews)."""
    return {
        "first_name": subscriber.display_name,
        "email": subscriber.email,
        "list_name": list_name,
        "unsubscribe_url": f"{base_url}/u/{subscriber.confirm_token}/",
    }


def sample_values():
    return dict(SAMPLE_VALUES)


def merge_tag_options():
    """Template-friendly view of the tag list (snippet already braced)."""
    return [
        {"token": token, "label": label, "sample": sample, "snippet": "{{" + token + "}}"}
        for token, label, sample in MERGE_TAGS
    ]
