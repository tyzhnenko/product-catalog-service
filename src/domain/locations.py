# from uuid import uuid7

from typing import overload

import pendulum
from pymongo.errors import DuplicateKeyError

from src.core.fields import FieldSelection, projection_model, to_partial
from src.core.pagination import PaginationParams
from src.core.types import PaginatedResponse
from src.core.utils import paginate, raise_for_duplicate_key
from src.domain.aliases import LOCATIONS, STORES
from src.domain.types.locations import Location, NewLocation, PartialLocation, UpdateLocation
from src.models.locations import LocationModel


class LocationsService:
    async def create_location(self, store_id: str, new_location: NewLocation) -> Location | None:
        store = await STORES.resolve(store_id)
        if store is None:
            return None

        location = LocationModel(
            # id=uuid7(),
            name=new_location.name,
            store_id=store.id,
            attributes=new_location.attributes,
            seo=new_location.seo,
        )
        try:
            location = await location.create()
        except DuplicateKeyError as exc:
            raise_for_duplicate_key(exc)

        return Location.model_validate(location)

    @overload
    async def list_locations(
        self,
        store_id: str,
        pagination: PaginationParams,
        filters: dict | None = None,
        fields: None = None,
    ) -> PaginatedResponse[Location] | None: ...

    @overload
    async def list_locations(
        self,
        store_id: str,
        pagination: PaginationParams,
        filters: dict | None = None,
        fields: FieldSelection = ...,
    ) -> PaginatedResponse[PartialLocation] | None: ...

    async def list_locations(
        self,
        store_id: str,
        pagination: PaginationParams,
        filters: dict | None = None,
        fields: FieldSelection | None = None,
    ) -> PaginatedResponse[Location] | PaginatedResponse[PartialLocation] | None:
        store = await STORES.resolve(store_id)
        if store is None:
            return None

        query_filter = {**(filters or {}), "store_id": store.id, "deleted_at": None}
        if fields:
            return await paginate(
                LocationModel.find(query_filter).project(
                    projection_model(Location, fields.fetch_names(Location, pagination.sort.fields))
                ),
                pagination.after,
                pagination.before,
                pagination.limit,
                transform=lambda doc: to_partial(PartialLocation, doc, fields),
                sort=pagination.sort,
            )

        return await paginate(
            LocationModel.find(query_filter),
            pagination.after,
            pagination.before,
            pagination.limit,
            transform=Location.model_validate,
            sort=pagination.sort,
        )

    @overload
    async def get_location(self, store_id: str, location_id: str, fields: None = None) -> Location | None: ...

    @overload
    async def get_location(
        self, store_id: str, location_id: str, fields: FieldSelection = ...
    ) -> PartialLocation | None: ...

    async def get_location(
        self, store_id: str, location_id: str, fields: FieldSelection | None = None
    ) -> Location | PartialLocation | None:
        if fields:
            partial = await LOCATIONS.resolve(store_id, location_id, fetch=fields.fetch_names(Location))
            return None if partial is None else to_partial(PartialLocation, partial, fields)

        location = await LOCATIONS.resolve(store_id, location_id)
        return None if location is None else Location.model_validate(location)

    async def update_location(
        self,
        store_id: str,
        location_id: str,
        update_data: UpdateLocation,
        alias_old_slug: bool = False,
    ) -> Location | None:
        location = await LOCATIONS.resolve(store_id, location_id)
        if location is None:
            return None

        if update_data.name is not None:
            location.name = update_data.name

        if update_data.attributes is not None:
            location.attributes = update_data.attributes

        if update_data.seo is not None:
            location.seo = update_data.seo

        location.keep_old_slug_as_alias(alias_old_slug)
        try:
            await location.save()
        except DuplicateKeyError as exc:
            raise_for_duplicate_key(exc)
        return Location.model_validate(location)

    async def delete_location(self, store_id: str, location_id: str) -> bool:
        location = await LOCATIONS.resolve(store_id, location_id)
        if location is None:
            return False

        location.deleted_at = pendulum.now()
        await location.save()
        return True
