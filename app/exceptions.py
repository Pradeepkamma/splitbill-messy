"""Domain errors, and the decorator that turns them into HTTP responses."""

from functools import wraps

from fastapi.responses import JSONResponse


class GroupNotFound(LookupError):
    """The requested group does not exist. Answered with 404."""


class InvalidInput(ValueError):
    """The request breaks a rule in SPEC.md: a bad amount, an unknown person, a blank name. Answered with 422."""


def swallow(fn):
    """Answer domain errors with 404 or 422.

    Any other exception is a genuine bug: it propagates, so FastAPI logs the traceback and answers 500.
    """

    @wraps(fn)
    def inner(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except GroupNotFound as exc:
            return JSONResponse(status_code=404, content={"detail": str(exc)})
        except InvalidInput as exc:
            return JSONResponse(status_code=422, content={"detail": str(exc)})

    return inner
