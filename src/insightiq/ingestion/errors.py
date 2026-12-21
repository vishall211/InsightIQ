"""Safe, user-facing ingestion errors."""


class UploadError(ValueError):
    """Raised when an uploaded dataset cannot be safely accepted."""
