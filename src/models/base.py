"""Base model for all application models."""

from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from beanie import Document, Insert, Replace, Save, before_event
from pydantic import Field, PrivateAttr

from src.domain.types.seo import SEO


def utc_now() -> datetime:
    """Return current UTC datetime."""
    return datetime.now(timezone.utc)


def soft_delete_update(deleted_at: datetime) -> dict[str, Any]:
    """Mongo update for `update_many` soft deletes: they bypass `save()`, so they set a new `revision_id` themselves."""
    return {"$set": {"deleted_at": deleted_at, "revision_id": uuid4()}}


SLUG_PREFIX = "s-"  # what tells a slug Ref from an id Ref: no ObjectId can start with it


def slug_ref(slug: str) -> str:
    """Return the `refs` entry (URL form) for a slug."""
    return f"{SLUG_PREFIX}{slug}"


def canonical_ref_of(slug: str | None, doc_id: object) -> str:
    """Return the Ref an entity is addressed by: its Slug, else its id."""
    return slug_ref(slug) if slug else str(doc_id)


class BaseAppDocument(Document):
    """Base model for all application models."""

    updated_at: datetime = Field(default_factory=utc_now)
    created_at: datetime = Field(default_factory=utc_now)
    deleted_at: datetime | None = None
    seo: SEO | None = None
    # Internal, never part of an API schema: `s-{seo.slug}` plus any aliases. Kept unset (not `[]`) when empty,
    # because a unique multikey index treats `[]` and a missing field as one shared key.
    refs: list[str] | None = None

    # Slug that `refs` currently reflects, so a slug change can swap its entry
    _refs_slug: str | None = PrivateAttr(default=None)

    # Set by `keep_old_slug_as_alias`, consumed by the next save
    _keep_old_slug: bool = PrivateAttr(default=False)

    def keep_old_slug_as_alias(self, keep: bool = True) -> None:
        """Make the next save keep the replaced slug in `refs` as an alias instead of dropping it."""
        self._keep_old_slug = keep

    def model_post_init(self, context: Any, /) -> None:
        super().model_post_init(context)
        self._refs_slug = self.slug

    @property
    def slug(self) -> str | None:
        seo: Any = self.seo
        if isinstance(seo, dict):  # update services `setattr` plain dicts, which assignment doesn't validate
            return seo.get("slug")
        return seo.slug if seo else None

    @property
    def canonical_ref(self) -> str:
        """The Ref the entity is addressed by: its Slug, else its id."""
        return canonical_ref_of(self.slug, self.id)

    @property
    def aliases(self) -> list[str]:
        """The Aliases: `refs` minus the entity's own Slug."""
        # keep in step with `HAS_ALIASES` in src/domain/alias_service.py, which states the same rule as a Mongo query
        own = slug_ref(self.slug) if self.slug else None
        return [ref for ref in self.refs or [] if ref != own]

    @before_event(Save)
    def bump_updated_at(self) -> None:
        self.updated_at = utc_now()

    @before_event(Insert, Replace, Save)
    def sync_refs(self) -> None:
        """Derive the `s-{seo.slug}` entry of `refs` from `seo.slug`."""
        refs = list(self.refs or [])
        if self._refs_slug is not None and self._refs_slug != self.slug and not self._keep_old_slug:
            refs = [ref for ref in refs if ref != slug_ref(self._refs_slug)]
        self._keep_old_slug = False
        if self.slug is not None:
            refs.append(slug_ref(self.slug))
        self.refs = list(dict.fromkeys(refs)) or None
        self._refs_slug = self.slug
