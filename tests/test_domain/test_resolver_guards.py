# ruff: noqa: S101, D100, D101, D102, D103
"""The resolver's guards: they answer or raise before any query, so these need no database.

Route validation keeps malformed Refs and wrong segment counts from ever reaching the resolver over HTTP.
"""

import pytest

from src.domain.aliases import CATEGORIES, STORES, _scope


async def test_find_ref_treats_a_malformed_ref_as_naming_nothing():
    assert await STORES.find_ref("not-a-ref", {}) is None


async def test_resolve_rejects_a_wrong_number_of_segments():
    with pytest.raises(ValueError, match="expected 1 path segments, got 2"):
        await STORES.resolve("s-a", "s-b")


def test_scope_rejects_a_parent_kind_without_a_ref_field():
    with pytest.raises(ValueError, match="categories is a parent kind but has no ref_field"):
        _scope([CATEGORIES], [object()])  # type: ignore[list-item]
