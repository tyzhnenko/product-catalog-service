from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="AliasRedirect")


@_attrs_define
class AliasRedirect:
    """Body of the 308 an Alias in a path answers with. Nothing was executed.

    Attributes:
        detail (str):
        id (str):  Example: 5eb7cf5a86d9755df3a6c593.
        location (str): The requested path with every Alias segment replaced by its Canonical ref
    """

    detail: str
    id: str
    location: str
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        detail = self.detail

        id = self.id

        location = self.location

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "detail": detail,
                "id": id,
                "location": location,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        detail = d.pop("detail")

        id = d.pop("id")

        location = d.pop("location")

        alias_redirect = cls(
            detail=detail,
            id=id,
            location=location,
        )

        alias_redirect.additional_properties = d
        return alias_redirect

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
