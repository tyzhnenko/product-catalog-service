"""Alias management, generic over the six entity types.

Parent segments resolve through `EntityKind.resolve_scope`, so an Alias there raises `AliasHit` (a 308). The last
segment is found with `find_ref`, which accepts any Ref and never redirects.
"""

from typing import Any
from uuid import uuid4

from beanie import PydanticObjectId
from fastapi import HTTPException
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

from src.core.pagination import PaginationParams
from src.core.types import PaginatedResponse
from src.core.utils import paginate
from src.domain.aliases import AnyKind
from src.domain.types.aliases import AliasGroup, AliasTarget
from src.models.base import SLUG_PREFIX, BaseAppDocument

# Entities with at least one Alias: `refs` holds something besides `s-{seo.slug}`
# Keep in step with `BaseAppDocument.aliases` in src/models/base.py, which states the same rule in Python.
HAS_ALIASES = {
    "$expr": {
        "$gt": [
            {
                "$size": {
                    "$setDifference": [
                        {"$ifNull": ["$refs", []]},
                        {"$cond": [{"$gt": ["$seo.slug", None]}, [{"$concat": [SLUG_PREFIX, "$seo.slug"]}], []]},
                    ]
                }
            },
            0,
        ]
    }
}


def normalize_alias(alias: str) -> str:
    """ObjectId aliases are stored in lowercase, the form `str(ObjectId)` has."""
    return alias if alias.startswith(SLUG_PREFIX) else alias.lower()


def _literal(value: str) -> dict[str, str]:
    """Wrap `value` in `$literal`: a pipeline would read a string starting with `$` as a field path or variable."""
    return {"$literal": value}


def add_ref(alias: str) -> list[dict[str, Any]]:
    """Atomic update that appends `alias` to `refs` (once), bumps `updated_at` and sets a new `revision_id`."""
    refs = {"$ifNull": ["$refs", []]}
    new = {"$cond": [{"$in": [_literal(alias), refs]}, [], [_literal(alias)]]}
    return [{"$set": {"refs": {"$concatArrays": [refs, new]}, "updated_at": "$$NOW", "revision_id": uuid4()}}]


def remove_ref(alias: str) -> list[dict[str, Any]]:
    """Atomic update that drops `alias` from `refs`, bumps `updated_at` and sets a new `revision_id`.

    `refs` is unset, never `[]`, when empty: a unique multikey index treats `[]` as one shared key.
    """
    kept = {"$filter": {"input": {"$ifNull": ["$refs", []]}, "cond": {"$ne": ["$$this", _literal(alias)]}}}
    return [
        {"$set": {"refs": kept, "updated_at": "$$NOW", "revision_id": uuid4()}},
        {"$set": {"refs": {"$cond": [{"$eq": [{"$size": "$refs"}, 0]}, "$$REMOVE", "$refs"]}}},
    ]


def conflict(what: str) -> HTTPException:
    return HTTPException(status_code=409, detail=f"Alias is {what}")


class AliasService:
    """Every method takes the kind served and its parent segments (none for stores).

    Reads return None (writes False) when a parent or the entity is not found.
    """

    @staticmethod
    def _to_group(doc: BaseAppDocument) -> AliasGroup:
        assert doc.id is not None  # noqa: S101
        return AliasGroup(target=AliasTarget(id=doc.id, ref=doc.canonical_ref), aliases=doc.aliases)

    async def get_group(self, kind: AnyKind, segments: list[str], ref: str) -> AliasGroup | None:
        scope = await kind.resolve_scope(*segments)
        if scope is None:
            return None
        match = await kind.find_ref(ref, scope)
        return self._to_group(match.doc) if match else None

    async def list_groups(
        self, kind: AnyKind, segments: list[str], pagination: PaginationParams
    ) -> PaginatedResponse[AliasGroup] | None:
        scope = await kind.resolve_scope(*segments)
        if scope is None:
            return None
        query = kind.model.find({**scope, "deleted_at": None, **HAS_ALIASES})
        return await paginate(
            query, pagination.after, pagination.before, pagination.limit, self._to_group, pagination.sort
        )

    async def add(self, kind: AnyKind, segments: list[str], alias: str, target_ref: str) -> AliasGroup | None:
        """Add `alias` to the entity `target_ref` names. 409 if the value is already taken."""
        scope = await kind.resolve_scope(*segments)
        if scope is None:
            return None
        match = await kind.find_ref(target_ref, scope)
        if match is None:
            return None
        target = match.doc
        alias = normalize_alias(alias)

        if alias in (target.refs or []):
            if alias in target.aliases:
                return self._to_group(target)
            raise conflict("the target's own slug")
        if not alias.startswith(SLUG_PREFIX) and await kind.model.find_one(
            {**scope, "_id": PydanticObjectId(alias), "deleted_at": None}
        ):
            raise conflict("a live id")

        try:
            updated = await kind.model.get_pymongo_collection().find_one_and_update(
                {"_id": target.id, "deleted_at": None}, add_ref(alias), return_document=ReturnDocument.AFTER
            )
        except DuplicateKeyError as exc:
            raise conflict("already in use as a slug or alias of another entity") from exc
        return self._to_group(kind.model.model_validate(updated)) if updated else None  # None: deleted meanwhile

    async def remove(self, kind: AnyKind, segments: list[str], alias: str) -> bool:
        """Remove an Alias; False if `alias` is not one (a current Slug is not an Alias)."""
        scope = await kind.resolve_scope(*segments)
        if scope is None:
            return False
        alias = normalize_alias(alias)
        doc = await kind.model.find_one({**scope, "deleted_at": None, "refs": alias})
        if doc is None or alias not in doc.aliases:
            return False
        result = await kind.model.get_pymongo_collection().update_one(
            {"_id": doc.id, "deleted_at": None}, remove_ref(alias)
        )
        return result.matched_count > 0  # 0: deleted meanwhile
