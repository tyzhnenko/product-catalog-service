"""The 409 a `RevisionIdWasChanged` turns into: a save of an entity that was changed since it was loaded."""

from fastapi import Request
from fastapi.responses import JSONResponse

REVISION_CONFLICT_DETAIL = "The entity was changed concurrently; retry the request"


def revision_conflict_handler(request: Request, exc: Exception) -> JSONResponse:
    return JSONResponse(status_code=409, content={"detail": REVISION_CONFLICT_DETAIL})
