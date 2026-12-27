"""Errors from the Dellivery TMS sandbox.

Ambiguous means the server may have applied the write. Callers must reconcile
and must not mint a new idempotency key.
"""


class TmsError(Exception):
    pass


class TmsRejected(TmsError):
    """A definite 4xx. The write was not accepted."""

    def __init__(self, status_code: int, code: str, message: str):
        super().__init__(f"{code}: {message}")
        self.status_code = status_code
        self.code = code
        self.safe_message = message


class AmbiguousTmsError(TmsError):
    """Timeout or repeated 5xx. Do not assume the write failed."""


class RateLimitError(TmsError):
    pass
