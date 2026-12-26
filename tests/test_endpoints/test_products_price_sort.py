# ruff: noqa: S101, D100, D101, D102, D103
from datetime import UTC, datetime

import pytest
from beanie import PydanticObjectId


@pytest.fixture
def store(api_client):
    return api_client.post("/api/v1/stores/", json={"name": "Price Sort Store", "url": "https://price.example/"}).json()


def decimal_price(value, key="retail"):
    """Build a price map holding one `decimal` price."""
    return {key: {"type": "decimal", "name": key, "value": value}}


def create_product(api_client, store_id, name, *variants, **product_fields):
    """Create a product with one variant per payload in `variants` (e.g. `{"price": decimal_price("5")}`)."""
    payload = {"name": name, "tags": [], "attributes": {}, **product_fields}
    response = api_client.post(f"/api/v1/products/{store_id}", json=payload)
    assert response.status_code == 200, response.text
    product = response.json()
    product["variants"] = [create_variant(api_client, store_id, product["id"], **variant) for variant in variants]
    return product


def create_variant(api_client, store_id, product_id, **variant_fields):
    title = f"v-{PydanticObjectId()}"
    payload = {"title": title, "options": [{"name": "Size", "value": title}], **variant_fields}
    response = api_client.post(f"/api/v1/variants/{store_id}/{product_id}", json=payload)
    assert response.status_code == 200, response.text
    return response.json()


def list_products(api_client, store_id, **params):
    response = api_client.get(f"/api/v1/products/{store_id}", params=params)
    assert response.status_code == 200, response.text
    return response.json()


def names(body):
    return [item["name"] for item in body["items"]]


@pytest.fixture
def priced_products(api_client, store):
    """Retail prices chosen so string order differs from numeric order, with a tie at 10.

    Lowest retail price per product: b=2.5, a=10, tie=10, c=30; `unpriced` and `no-variants` have none.
    """
    store_id = store["id"]
    return [
        create_product(
            api_client, store_id, "a", {"price": decimal_price("40")}, {"price": decimal_price("10")}, {"price": None}
        ),
        create_product(api_client, store_id, "b", {"price": decimal_price("2.5")}),
        create_product(api_client, store_id, "unpriced", {}, {"price": decimal_price("1", key="wholesale")}),
        create_product(api_client, store_id, "tie", {"price": decimal_price("10.00")}),
        create_product(api_client, store_id, "c", {"price": decimal_price("30")}),
        create_product(api_client, store_id, "no-variants"),
    ]


class TestSortProductsByPrice:
    def test_ascending_by_lowest_price_ties_by_id(self, api_client, store, priced_products):
        body = list_products(api_client, store["id"], sort="price:retail")

        assert names(body) == ["b", "a", "tie", "c"]
        assert body["total"] == 4

    def test_descending_by_lowest_price_ties_by_id_descending(self, api_client, store, priced_products):
        body = list_products(api_client, store["id"], sort="-price:retail")

        assert names(body) == ["c", "tie", "a", "b"]
        assert body["total"] == 4

    def test_returns_full_products(self, api_client, store, priced_products):
        item = list_products(api_client, store["id"], sort="price:retail", limit=1)["items"][0]

        expected = {key: value for key, value in priced_products[1].items() if key != "variants"}
        assert item.keys() >= expected.keys()
        assert item["id"] == expected["id"]
        assert "variants" not in item

    def test_soft_deleted_variants_do_not_count(self, api_client, store, priced_products):
        a, b = priced_products[0], priced_products[1]
        cheapest_of_a = a["variants"][1]
        api_client.delete(f"/api/v1/variants/{store['id']}/{a['id']}/{cheapest_of_a['id']}")
        api_client.delete(f"/api/v1/variants/{store['id']}/{b['id']}/{b['variants'][0]['id']}")

        body = list_products(api_client, store["id"], sort="price:retail")

        assert names(body) == ["tie", "c", "a"]
        assert body["total"] == 3

    def test_other_stores_are_not_listed(self, api_client, store, priced_products):
        other = api_client.post("/api/v1/stores/", json={"name": "Other", "url": "https://other.example/"}).json()
        create_product(api_client, other["id"], "elsewhere", {"price": decimal_price("1")})

        assert names(list_products(api_client, store["id"], sort="price:retail")) == ["b", "a", "tie", "c"]
        assert names(list_products(api_client, other["id"], sort="price:retail")) == ["elsewhere"]

    def test_no_priced_products_gives_empty_page(self, api_client, store, priced_products):
        body = list_products(api_client, store["id"], sort="price:unknown")

        assert body == {
            "items": [],
            "start_cursor": None,
            "end_cursor": None,
            "has_next": False,
            "has_prev": False,
            "total": 0,
        }


class TestPriceSortPagination:
    @pytest.mark.parametrize(
        ("sort", "expected"),
        [("price:retail", ["b", "a", "tie", "c"]), ("-price:retail", ["c", "tie", "a", "b"])],
    )
    @pytest.mark.parametrize("limit", [1, 2, 3])
    def test_walks_both_ways_without_gaps_or_repeats(self, api_client, store, priced_products, sort, expected, limit):
        params = {"sort": sort, "limit": limit}
        pages = [list_products(api_client, store["id"], **params)]
        while pages[-1]["has_next"]:
            pages.append(list_products(api_client, store["id"], **params, after=pages[-1]["end_cursor"]))

        assert [name for page in pages for name in names(page)] == expected
        assert [page["total"] for page in pages] == [4] * len(pages)
        assert [page["has_prev"] for page in pages] == [False] + [True] * (len(pages) - 1)
        assert [page["has_next"] for page in pages] == [True] * (len(pages) - 1) + [False]

        back = [pages[-1]]
        while back[0]["has_prev"]:
            back.insert(0, list_products(api_client, store["id"], **params, before=back[0]["start_cursor"]))

        assert [name for page in back for name in names(page)] == expected
        assert [page["has_prev"] for page in back] == [False] + [True] * (len(back) - 1)
        assert all(page["has_next"] for page in back[:-1])

    @pytest.mark.parametrize("other_sort", [None, "name", "-price:retail", "price:wholesale"])
    def test_cursor_from_another_sort_returns_400(self, api_client, store, priced_products, other_sort):
        other = {"sort": other_sort} if other_sort else {}
        cursor = list_products(api_client, store["id"], **other, limit=1)["end_cursor"]

        response = api_client.get(f"/api/v1/products/{store['id']}", params={"sort": "price:retail", "after": cursor})

        assert response.status_code == 400


class TestPriceSortValidation:
    @pytest.mark.parametrize("sort", ["price:retail,name", "name,-price:retail", "price:retail,price:wholesale"])
    def test_price_key_must_be_the_only_key(self, api_client, store, sort):
        response = api_client.get(f"/api/v1/products/{store['id']}", params={"sort": sort})

        assert response.status_code == 422

    def test_unknown_store_returns_404(self, api_client):
        response = api_client.get(f"/api/v1/products/{PydanticObjectId()}", params={"sort": "price:retail"})

        assert response.status_code == 404


def walk(api_client, store_id, **params):
    """Follow `end_cursor` from the first page to the last; return every page."""
    pages = [list_products(api_client, store_id, **params)]
    while pages[-1]["has_next"]:
        pages.append(list_products(api_client, store_id, **params, after=pages[-1]["end_cursor"]))
    return pages


class TestPriceSortFields:
    def test_returns_only_requested_fields_in_sort_order(self, api_client, store, priced_products):
        body = list_products(api_client, store["id"], sort="price:retail", fields="name")

        assert body["items"] == [
            {"id": priced_products[i]["id"], "name": priced_products[i]["name"]} for i in (1, 0, 3, 4)
        ]

    def test_excluded_fields_are_left_out_as_on_the_unsorted_listing(self, api_client, store, priced_products):
        unsorted = list_products(api_client, store["id"], fields="-name,-tags")["items"]

        items = list_products(api_client, store["id"], sort="price:retail", fields="-name,-tags")["items"]

        by_id = {item["id"]: item for item in unsorted}
        assert items == [by_id[priced_products[i]["id"]] for i in (1, 0, 3, 4)]

    def test_cursors_page_both_ways(self, api_client, store, priced_products):
        params = {"sort": "-price:retail", "fields": "brand", "limit": 3}
        first, second = walk(api_client, store["id"], **params)
        back = list_products(api_client, store["id"], **params, before=second["start_cursor"])

        ids = [priced_products[i]["id"] for i in (4, 3, 0, 1)]
        assert [item["id"] for item in first["items"] + second["items"]] == ids
        assert back["items"] == first["items"]


class TestPriceSortIncludeVariants:
    def test_embeds_every_live_variant(self, api_client, store, priced_products):
        items = list_products(api_client, store["id"], sort="price:retail", include="variants")["items"]

        # `a` also has an unpriced variant, which doesn't match the sort but is still embedded
        expected = [{v["id"] for v in priced_products[i]["variants"]} for i in (1, 0, 3, 4)]
        assert [{v["id"] for v in item["variants"]} for item in items] == expected

    def test_composes_with_fields(self, api_client, store, priced_products):
        items = list_products(api_client, store["id"], sort="price:retail", include="variants", fields="name")["items"]

        assert [item["name"] for item in items] == ["b", "a", "tie", "c"]
        assert [set(item) for item in items] == [{"id", "name", "variants"}] * 4
        assert len(items[1]["variants"]) == 3


class TestPriceSortMissingProducts:
    """Live variants whose product the fetch doesn't return, as data written outside the API can leave them."""

    @staticmethod
    def delete_behind_the_api(raw_db, *products):
        ids = [PydanticObjectId(product["id"]) for product in products]
        raw_db["products"].update_many({"_id": {"$in": ids}}, {"$set": {"deleted_at": datetime.now(UTC)}})

    def test_skipped_with_a_warning(self, api_client, store, priced_products, raw_db, caplog):
        a = priced_products[0]
        self.delete_behind_the_api(raw_db, a)

        body = list_products(api_client, store["id"], sort="price:retail")

        assert names(body) == ["b", "tie", "c"]
        warnings = [record.getMessage() for record in caplog.records if record.levelname == "WARNING"]
        assert any(a["id"] in message for message in warnings)

    @pytest.mark.parametrize("fields", [None, "name"])
    def test_next_page_continues_after_a_wholly_missing_page(self, api_client, store, priced_products, raw_db, fields):
        self.delete_behind_the_api(raw_db, priced_products[1], priced_products[0])
        params = {"sort": "price:retail", "limit": 2, "include": "variants"}
        if fields:
            params["fields"] = fields

        first, second = walk(api_client, store["id"], **params)
        back = list_products(api_client, store["id"], **params, before=second["start_cursor"])

        assert first["items"] == []
        assert first["has_next"]
        assert names(second) == ["tie", "c"]
        assert back["items"] == []
