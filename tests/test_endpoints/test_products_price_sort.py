# ruff: noqa: S101, D100, D101, D102, D103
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


def string_attrs(**values):
    return {key: {"type": "string", "name": key, "value": value} for key, value in values.items()}


@pytest.fixture
def location_id(api_client, store):
    response = api_client.post(f"/api/v1/locations/{store['id']}", json={"name": "Shop", "attributes": {}})
    assert response.status_code == 200, response.text
    return response.json()["id"]


@pytest.fixture
def filtered_products(api_client, store, location_id):
    """Red variants are out of stock at the location, blue ones in stock.

    Cheapest retail price per product, any variant: a=1, c=5, b=20, d=40; blue only: b=20, a=30, d=40.
    """

    def variant(value, color):
        fields = {
            "price": decimal_price(value),
            "location_price": {location_id: decimal_price(value)},
            "attributes": string_attrs(color=color),
        }
        if color == "red":
            fields["attributes"]["locations_availability"] = {
                "type": "map_of_strings",
                "name": "locations_availability",
                "values": {location_id: "out_of_stock"},
            }
        return fields

    create_product(api_client, store["id"], "a", variant("1", "red"), variant("30", "blue"))
    create_product(api_client, store["id"], "b", variant("20", "blue"))
    create_product(api_client, store["id"], "c", variant("5", "red"))
    create_product(api_client, store["id"], "d", variant("40", "blue"))


class TestPriceSortVariantFilters:
    @pytest.mark.parametrize(
        ("filters", "expected"),
        [
            ({"variants_attrs": "color:blue"}, ["b", "a", "d"]),
            ({"variants_attrs": "color:red"}, ["a", "c"]),
            ({"variants_availability": "in_stock"}, ["b", "a", "d"]),
            ({"variants_availability": "out_of_stock"}, ["a", "c"]),
            ({"variants_availability": "loc:{loc}"}, ["b", "a", "d"]),
            ({"variants_availability": "loc:{loc}:out_of_stock"}, ["a", "c"]),
            # on the key being sorted by
            ({"price": "retail>=10"}, ["b", "a", "d"]),
            ({"price": "retail>=2 retail<=35"}, ["c", "b", "a"]),
            ({"price": "loc:{loc}:retail loc:{loc}:retail>=10"}, ["b", "a", "d"]),
        ],
    )
    def test_sorts_by_lowest_matching_price(self, api_client, store, location_id, filtered_products, filters, expected):
        filters = {key: value.format(loc=location_id) for key, value in filters.items()}

        body = list_products(api_client, store["id"], sort="price:retail", **filters)

        assert names(body) == expected
        assert body["total"] == len(expected)

    def test_one_variant_must_pass_all_filters(self, api_client, store, filtered_products):
        body = list_products(
            api_client, store["id"], sort="price:retail", variants_attrs="color:blue", price="retail<=25"
        )
        assert names(body) == ["b"]

        body = list_products(
            api_client, store["id"], sort="price:retail", variants_attrs="color:red", variants_availability="in_stock"
        )
        assert names(body) == []
        assert body["total"] == 0

    def test_matching_variant_without_the_price_is_not_listed(self, api_client, store):
        create_product(
            api_client,
            store["id"],
            "e",
            {"price": decimal_price("1", key="wholesale"), "attributes": string_attrs(color="blue")},
            {"price": decimal_price("2"), "attributes": string_attrs(color="red")},
        )

        body = list_products(api_client, store["id"], sort="price:retail", variants_attrs="color:blue")

        assert names(body) == []
        assert body["total"] == 0


class TestPriceSortProductFilters:
    @pytest.fixture
    def origin_products(self, api_client, store):
        """Prices 1..6 alternate between two origins, so a limit applied before the filter would leave gaps."""
        for number in range(1, 7):
            origin = "kenya" if number % 2 else "peru"
            create_product(
                api_client,
                store["id"],
                f"p{number}",
                {"price": decimal_price(str(number)), "attributes": string_attrs(color="blue")},
                attributes=string_attrs(origin=origin),
            )

    @pytest.mark.parametrize("variant_filters", [{}, {"variants_attrs": "color:blue"}])
    def test_pages_stay_full_both_ways(self, api_client, store, origin_products, variant_filters):
        params = {"sort": "price:retail", "attrs": "origin:kenya", "limit": 2, **variant_filters}

        first = list_products(api_client, store["id"], **params)
        second = list_products(api_client, store["id"], **params, after=first["end_cursor"])
        back = list_products(api_client, store["id"], **params, before=second["start_cursor"])

        assert [names(first), names(second), names(back)] == [["p1", "p3"], ["p5"], ["p1", "p3"]]
        assert [first["total"], second["total"], back["total"]] == [3, 3, 3]
        assert (first["has_next"], second["has_next"]) == (True, False)

    def test_no_matching_product_gives_empty_page(self, api_client, store, origin_products):
        body = list_products(api_client, store["id"], sort="price:retail", attrs="origin:brazil")

        assert names(body) == []
        assert body["total"] == 0
