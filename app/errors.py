"""One error shape for the whole API (PRD 12.1)."""
from contextvars import ContextVar

# Set once per request, so an error and its audit row carry the same id.
request_id: ContextVar[str] = ContextVar("request_id", default="-")


def error_body(code, message, fields=()):
    return {"error": {"code": code, "message": message, "fields": list(fields),
                      "request_id": request_id.get()}}


class ApiError(Exception):
    def __init__(self, status, code, message, **extra):
        super().__init__(message)
        self.status, self.body = status, {**error_body(code, message), **extra}
