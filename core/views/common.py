"""Shared view helpers."""
from django.shortcuts import get_object_or_404


def owned_or_404(model, user, **filters):
    """Fetch a row that belongs to the signed-in operator, or 404.

    Every read and write in Sendrift goes through this so an id belonging to another
    operator is indistinguishable from an id that does not exist.
    """
    return get_object_or_404(model, owner=user, **filters)


def base_url(request):
    """Absolute origin for links embedded in rendered message previews."""
    return request.build_absolute_uri("/").rstrip("/")
