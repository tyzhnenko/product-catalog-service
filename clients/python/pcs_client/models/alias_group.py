from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.alias_target import AliasTarget


T = TypeVar("T", bound="AliasGroup")


@_attrs_define
class AliasGroup:
    """An entity together with the Aliases that lead to it.

    Attributes:
        target (AliasTarget):
        aliases (list[str]):
    """

    target: AliasTarget
    aliases: list[str]
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        target = self.target.to_dict()

        aliases = self.aliases

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "target": target,
                "aliases": aliases,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.alias_target import AliasTarget  # noqa: PLC0415

        d = dict(src_dict)
        target = AliasTarget.from_dict(d.pop("target"))

        aliases = cast(list[str], d.pop("aliases"))

        alias_group = cls(
            target=target,
            aliases=aliases,
        )

        alias_group.additional_properties = d
        return alias_group

    @property
    def additional_keys(self) -> list[str]:
        return list(self.additional_properties.keys())

    def __getitem__(self, key: str) -> Any:
        return self.additional_properties[key]

    def __setitem__(self, key: str, value: Any) -> None:
        self.additional_properties[key] = value

    def __delitem__(self, key: str) -> None:
        del self.additional_properties[key]

    def __contains__(self, key: str) -> bool:
        return key in self.additional_properties
