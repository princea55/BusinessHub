"""Shared URL and query-string helpers for BusinessHub views."""

from urllib.parse import urlencode


def encode_query_params(params: dict[str, str]) -> str:
    """Encode non-empty query parameters into a stable URL query string."""
    filtered = {key: value for key, value in params.items() if value}
    return urlencode(filtered)
