"""Form helpers shared by the accounts and core apps."""


class AriaInvalidMixin:
    """Mirror field errors into aria-invalid / aria-describedby on the widget."""

    def add_error(self, field, error):
        super().add_error(field, error)
        if field and field in self.fields:
            widget = self.fields[field].widget
            widget.attrs["aria-invalid"] = "true"
            error_id = f"{self[field].auto_id}_error"
            described = [token for token in widget.attrs.get("aria-describedby", "").split() if token]
            if error_id not in described:
                described.append(error_id)
            widget.attrs["aria-describedby"] = " ".join(described)
