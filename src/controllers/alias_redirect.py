"""The 308 an `AliasHit` turns into, and the OpenAPI declaration of it for routers that resolve Refs."""

from typing import Any
from urllib.parse import quote

from fastapi import Request
from fastapi.responses import JSONResponse

from src.domain.aliases import AliasHit
from src.domain.types.aliases import AliasRedirect

ALIAS_REDIRECT_RESPONSES: dict[int | str, dict[str, Any]] = {
    308: {
        "model": AliasRedirect,
        "description": "A Ref in the path is an Alias. Nothing was executed; retry at `Location`.",
        "headers": {
            "Location": {"description": "The request path with Alias segments replaced", "schema": {"type": "string"}}
        },
    }
}


def _location(request: Request, exc: AliasHit) -> str:
    """Return the requested path with the Alias segments swapped, keeping the other segments and the query."""
    template = request.scope["route"].path.split("/")
    path = request.scope.get("raw_path", request.url.path.encode()).decode().split("/")
    # count from the end: a `root_path` or proxy prefix adds segments in front of the route, never behind it
    for swap in exc.swaps:
        path[template.index(f"{{{swap.kind.singular}_id}}") - len(template)] = quote(swap.ref, safe="")
    query = request.url.query
    return "/".join(path) + (f"?{query}" if query else "")


def alias_hit_handler(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, AliasHit)  # noqa: S101
    body = AliasRedirect(detail="Permanent Redirect", id=exc.target_id, location=_location(request, exc))
    return JSONResponse(status_code=308, content=body.model_dump(mode="json"), headers={"Location": body.location})
