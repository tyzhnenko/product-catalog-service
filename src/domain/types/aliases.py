from typing import Annotated

from beanie import PydanticObjectId
from fastapi import Query
from pydantic import BaseModel, Field

from src.domain.types.refs import ObjectIdRef, SlugRef

type AnyRef = Annotated[ObjectIdRef | SlugRef, Field(title="Ref")]

# An alias has the shape of a Ref: a slug Ref (`SlugRef`) or a 24-character hex ObjectId
type AliasValue = Annotated[
    ObjectIdRef | SlugRef,
    Field(title="Alias", description="Alias: a slug Ref (`s-` plus a slug) or a 24-character hex ObjectId"),
]


# The update routes' `alias_old_slug` query parameter. `Query`, not `Field`: FastAPI only puts a `Query`
# description on the OpenAPI parameter itself, which Swagger and the generated client read.
AliasOldSlug = Annotated[
    bool,
    Query(description="Keep the slug this update replaces (`null` included) as an alias of the entity."),
]


class AliasTarget(BaseModel):
    id: PydanticObjectId
    ref: str = Field(description="Canonical ref: `s-{slug}`, or the id if the entity has no slug")


class AliasGroup(BaseModel):
    """An entity together with the Aliases that lead to it."""

    target: AliasTarget
    aliases: list[str]


class AliasRedirect(BaseModel):
    """Body of the 308 an Alias in a path answers with. Nothing was executed."""

    detail: str
    id: PydanticObjectId = Field(description="The entity the last Alias segment resolved to")
    location: str = Field(description="The requested path with every Alias segment replaced by its Canonical ref")


class NewAlias(BaseModel):
    target: AnyRef = Field(description="Any Ref of the entity the Alias should lead to, an Alias included")
