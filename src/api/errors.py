"""Translation of service-layer errors into HTTP responses.

Services raise ``ValueError`` and know nothing about HTTP. The status code is
chosen from the message: "... not found" is a 404, anything else (an ownership
failure) is a 403.
"""

from collections.abc import Iterator
from contextlib import contextmanager

from fastapi import HTTPException, status


@contextmanager
def service_errors_as_http() -> Iterator[None]:
    """Converts a ``ValueError`` raised in the block into a 404 or 403."""
    try:
        yield
    except ValueError as exc:
        message = str(exc)
        if "not found" in message.lower():
            status_code = status.HTTP_404_NOT_FOUND
        else:
            status_code = status.HTTP_403_FORBIDDEN
        raise HTTPException(status_code=status_code, detail=message) from exc
