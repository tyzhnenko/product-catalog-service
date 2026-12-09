"""Contains all the data models used in inputs/outputs"""

from .alias_group import AliasGroup
from .alias_redirect import AliasRedirect
from .alias_target import AliasTarget
from .attributes_map import AttributesMap
from .bool_attribute import BoolAttribute
from .bundle import Bundle
from .category import Category
from .category_status_enum import CategoryStatusEnum
from .date_attribute import DateAttribute
from .date_time_attribute import DateTimeAttribute
from .decimal_attribute import DecimalAttribute
from .decimal_price import DecimalPrice
from .decimal_quantity_price import DecimalQuantityPrice
from .decimal_range_attribute import DecimalRangeAttribute
from .decimal_range_price import DecimalRangePrice
from .float_attribute import FloatAttribute
from .float_range_attribute import FloatRangeAttribute
from .http_validation_error import HTTPValidationError
from .image import Image
from .integer_attribute import IntegerAttribute
from .integer_range_attribute import IntegerRangeAttribute
from .list_of_date_times_attribute import ListOfDateTimesAttribute
from .list_of_dates_attribute import ListOfDatesAttribute
from .list_of_decimals_attribute import ListOfDecimalsAttribute
from .list_of_floats_attribute import ListOfFloatsAttribute
from .list_of_integers_attribute import ListOfIntegersAttribute
from .list_of_object_ids_attribute import ListOfObjectIdsAttribute
from .list_of_strings_attribute import ListOfStringsAttribute
from .list_of_ur_ls_attribute import ListOfURLsAttribute
from .list_of_uui_ds_attribute import ListOfUUIDsAttribute
from .location import Location
from .location_price_map import LocationPriceMap
from .map_of_date_times_attribute import MapOfDateTimesAttribute
from .map_of_date_times_attribute_values import MapOfDateTimesAttributeValues
from .map_of_dates_attribute import MapOfDatesAttribute
from .map_of_dates_attribute_values import MapOfDatesAttributeValues
from .map_of_decimals_attribute import MapOfDecimalsAttribute
from .map_of_decimals_attribute_values import MapOfDecimalsAttributeValues
from .map_of_floats_attribute import MapOfFloatsAttribute
from .map_of_floats_attribute_values import MapOfFloatsAttributeValues
from .map_of_integers_attribute import MapOfIntegersAttribute
from .map_of_integers_attribute_values import MapOfIntegersAttributeValues
from .map_of_object_ids_attribute import MapOfObjectIdsAttribute
from .map_of_object_ids_attribute_values import MapOfObjectIdsAttributeValues
from .map_of_strings_attribute import MapOfStringsAttribute
from .map_of_strings_attribute_values import MapOfStringsAttributeValues
from .map_of_ur_ls_attribute import MapOfURLsAttribute
from .map_of_ur_ls_attribute_values import MapOfURLsAttributeValues
from .map_of_uui_ds_attribute import MapOfUUIDsAttribute
from .map_of_uui_ds_attribute_values import MapOfUUIDsAttributeValues
from .new_alias import NewAlias
from .new_bundle import NewBundle
from .new_category import NewCategory
from .new_location import NewLocation
from .new_product import NewProduct
from .new_product_variant import NewProductVariant
from .new_store import NewStore
from .object_id_attribute import ObjectIdAttribute
from .paginated_response_alias_group import PaginatedResponseAliasGroup
from .paginated_response_bundle import PaginatedResponseBundle
from .paginated_response_category import PaginatedResponseCategory
from .paginated_response_location import PaginatedResponseLocation
from .paginated_response_partial_bundle import PaginatedResponsePartialBundle
from .paginated_response_partial_category import PaginatedResponsePartialCategory
from .paginated_response_partial_location import PaginatedResponsePartialLocation
from .paginated_response_partial_product import PaginatedResponsePartialProduct
from .paginated_response_partial_product_variant import PaginatedResponsePartialProductVariant
from .paginated_response_partial_product_with_variants import PaginatedResponsePartialProductWithVariants
from .paginated_response_partial_store import PaginatedResponsePartialStore
from .paginated_response_product import PaginatedResponseProduct
from .paginated_response_product_variant import PaginatedResponseProductVariant
from .paginated_response_product_with_variants import PaginatedResponseProductWithVariants
from .paginated_response_store import PaginatedResponseStore
from .partial_bundle import PartialBundle
from .partial_category import PartialCategory
from .partial_location import PartialLocation
from .partial_product import PartialProduct
from .partial_product_variant import PartialProductVariant
from .partial_product_with_variants import PartialProductWithVariants
from .partial_store import PartialStore
from .price_map import PriceMap
from .product import Product
from .product_status_enum import ProductStatusEnum
from .product_variant import ProductVariant
from .product_with_variants import ProductWithVariants
from .region_price_map import RegionPriceMap
from .seo import SEO
from .store import Store
from .string_attribute import StringAttribute
from .text_attribute import TextAttribute
from .update_bundle import UpdateBundle
from .update_category import UpdateCategory
from .update_location import UpdateLocation
from .update_product import UpdateProduct
from .update_product_variant import UpdateProductVariant
from .update_store import UpdateStore
from .url_attribute import URLAttribute
from .uuid_attribute import UUIDAttribute
from .validation_error import ValidationError
from .validation_error_context import ValidationErrorContext
from .variant_option import VariantOption

__all__ = (
    "AliasGroup",
    "AliasRedirect",
    "AliasTarget",
    "AttributesMap",
    "BoolAttribute",
    "Bundle",
    "Category",
    "CategoryStatusEnum",
    "DateAttribute",
    "DateTimeAttribute",
    "DecimalAttribute",
    "DecimalPrice",
    "DecimalQuantityPrice",
    "DecimalRangeAttribute",
    "DecimalRangePrice",
    "FloatAttribute",
    "FloatRangeAttribute",
    "HTTPValidationError",
    "Image",
    "IntegerAttribute",
    "IntegerRangeAttribute",
    "ListOfDatesAttribute",
    "ListOfDateTimesAttribute",
    "ListOfDecimalsAttribute",
    "ListOfFloatsAttribute",
    "ListOfIntegersAttribute",
    "ListOfObjectIdsAttribute",
    "ListOfStringsAttribute",
    "ListOfURLsAttribute",
    "ListOfUUIDsAttribute",
    "Location",
    "LocationPriceMap",
    "MapOfDatesAttribute",
    "MapOfDatesAttributeValues",
    "MapOfDateTimesAttribute",
    "MapOfDateTimesAttributeValues",
    "MapOfDecimalsAttribute",
    "MapOfDecimalsAttributeValues",
    "MapOfFloatsAttribute",
    "MapOfFloatsAttributeValues",
    "MapOfIntegersAttribute",
    "MapOfIntegersAttributeValues",
    "MapOfObjectIdsAttribute",
    "MapOfObjectIdsAttributeValues",
    "MapOfStringsAttribute",
    "MapOfStringsAttributeValues",
    "MapOfURLsAttribute",
    "MapOfURLsAttributeValues",
    "MapOfUUIDsAttribute",
    "MapOfUUIDsAttributeValues",
    "NewAlias",
    "NewBundle",
    "NewCategory",
    "NewLocation",
    "NewProduct",
    "NewProductVariant",
    "NewStore",
    "ObjectIdAttribute",
    "PaginatedResponseAliasGroup",
    "PaginatedResponseBundle",
    "PaginatedResponseCategory",
    "PaginatedResponseLocation",
    "PaginatedResponsePartialBundle",
    "PaginatedResponsePartialCategory",
    "PaginatedResponsePartialLocation",
    "PaginatedResponsePartialProduct",
    "PaginatedResponsePartialProductVariant",
    "PaginatedResponsePartialProductWithVariants",
    "PaginatedResponsePartialStore",
    "PaginatedResponseProduct",
    "PaginatedResponseProductVariant",
    "PaginatedResponseProductWithVariants",
    "PaginatedResponseStore",
    "PartialBundle",
    "PartialCategory",
    "PartialLocation",
    "PartialProduct",
    "PartialProductVariant",
    "PartialProductWithVariants",
    "PartialStore",
    "PriceMap",
    "Product",
    "ProductStatusEnum",
    "ProductVariant",
    "ProductWithVariants",
    "RegionPriceMap",
    "SEO",
    "Store",
    "StringAttribute",
    "TextAttribute",
    "UpdateBundle",
    "UpdateCategory",
    "UpdateLocation",
    "UpdateProduct",
    "UpdateProductVariant",
    "UpdateStore",
    "URLAttribute",
    "UUIDAttribute",
    "ValidationError",
    "ValidationErrorContext",
    "VariantOption",
)
