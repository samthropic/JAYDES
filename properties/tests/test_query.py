from unittest.mock import patch

import pytest

import data.db_connect as dbc
from data.db_fixture import PROPERTY_TEST_DATA, clear_properties
import properties.query as qry


def test_check_valid_property(test_property):
    with patch("properties.query.nqry.exists", return_value=True):
        assert qry.check_valid_property(**test_property)


def test_create_property(test_property):
    with patch("properties.query.nqry.exists", return_value=True):
        created = qry.create(**test_property)

    assert created == {
        "id": test_property["property_id"],
        **{key: value for key, value in test_property.items()
           if key != "property_id"},
    }
    assert qry.read(test_property["property_id"]) == created


def test_create_property_requires_existing_neighborhood(test_property):
    with patch("properties.query.nqry.exists", return_value=False):
        with pytest.raises(ValueError, match="does not exist"):
            qry.create(**test_property)


def test_update_property(test_property):
    with patch("properties.query.nqry.exists", return_value=True):
        qry.create(**test_property)
        updated = qry.update("prop-test", {"price": 300000})

    assert updated["id"] == "prop-test"
    assert updated["price"] == 300000
    assert updated["address"] == test_property["address"]


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"price": -1}, "Price"),
        ({"neighborhood_id": "missing-neighborhood"}, "does not exist"),
        ({"id": "changed-id"}, "Cannot update fields"),
    ],
)
def test_update_property_rejects_invalid_changes(test_property, changes,
                                                 message):
    with patch("properties.query.nqry.exists", return_value=True):
        qry.create(**test_property)
    neighborhood_exists = (
        changes.get("neighborhood_id", test_property["neighborhood_id"])
        == test_property["neighborhood_id"]
    )
    with patch("properties.query.nqry.exists",
               return_value=neighborhood_exists):
        with pytest.raises(ValueError, match=message):
            qry.update("prop-test", changes)


def test_update_missing_property_returns_none():
    assert qry.update("missing-property", {"price": 100}) is None


def test_delete_property():
    assert qry.delete("prop-001") is True
    assert "prop-001" not in {prop["id"] for prop in qry.read()}
    assert qry.delete("prop-001") is False


def test_read_and_exists_use_cached_properties():
    qry.read()
    with patch("properties.query.dbc.read") as read, patch(
        "properties.query.dbc.read_one"
    ) as read_one:
        assert qry.read() is not None
        assert qry.read("prop-001")["id"] == "prop-001"
        assert qry.exists("prop-001")

    read.assert_not_called()
    read_one.assert_not_called()


@patch("properties.query.is_db_up", return_value=False)
def test_update_and_delete_database_unavailable(mock_is_db_up):
    assert qry.update("prop-test", {"price": 100}) is None
    assert qry.delete("prop-test") is None


def test_each_property_has_required_fields():
    required_fields = {
        "address",
        "neighborhood_id",
        "price",
        "bedrooms",
        "bathrooms",
        "latitude",
        "longitude",
    }

    for property_id, property_data in PROPERTY_TEST_DATA.items():
        assert isinstance(property_id, str)
        assert property_id
        assert required_fields <= property_data.keys()
        assert isinstance(property_data["neighborhood_id"], str)
        assert property_data["neighborhood_id"]


def test_property_exists_and_read_returns_record():
    assert qry.exists("prop-001")
    prop = qry.read("prop-001")
    assert prop["id"] == "prop-001"
    assert prop["address"]


def test_read_returns_seeded_properties():
    properties = qry.read()
    assert len(properties) == len(PROPERTY_TEST_DATA)
    assert {prop["id"] for prop in properties} == set(PROPERTY_TEST_DATA)
    assert all(dbc.MONGO_ID not in prop for prop in properties)


def test_list_properties_defaults_to_id_sorted_first_page():
    properties = qry.list_properties()

    assert [prop["id"] for prop in properties] == [
        "prop-001", "prop-002", "prop-003", "prop-004", "prop-005"
    ]


def test_list_properties_sorts_and_paginates():
    properties = qry.list_properties(
        limit=2,
        offset=1,
        sort_by="price",
        sort_order="desc",
    )

    assert [prop["id"] for prop in properties] == ["prop-004", "prop-001"]


def test_list_properties_uses_id_as_stable_tie_breaker():
    properties = qry.list_properties(
        limit=3,
        sort_by="bedrooms",
        sort_order="asc",
    )

    assert [prop["id"] for prop in properties] == [
        "prop-001", "prop-003", "prop-005"
    ]


@pytest.mark.parametrize(
    ("limit", "offset", "sort_by", "sort_order"),
    [
        (0, 0, "id", "asc"),
        (101, 0, "id", "asc"),
        (1.5, 0, "id", "asc"),
        (1, -1, "id", "asc"),
        (1, 0.5, "id", "asc"),
        (1, 0, "unknown", "asc"),
        (1, 0, "id", "sideways"),
    ],
)
def test_list_properties_rejects_invalid_pagination(
    limit, offset, sort_by, sort_order
):
    with pytest.raises(ValueError):
        qry.list_properties(limit, offset, sort_by, sort_order)


def test_list_properties_returns_empty_page_at_end():
    assert qry.list_properties(limit=2, offset=5) == []


@pytest.mark.parametrize(
    ("min_price", "max_price", "expected_ids"),
    [
        (1350000, 1850000, {"prop-001", "prop-003"}),
        (2000000, None, {"prop-002"}),
        (None, 1000000, {"prop-005"}),
    ],
)
def test_search_by_price(min_price, max_price, expected_ids):
    properties = qry.search_by_price(min_price, max_price)
    assert {prop["id"] for prop in properties} == expected_ids


@pytest.mark.parametrize(
    ("min_bedrooms", "max_bedrooms", "expected_ids"),
    [
        (2, 2, {"prop-001", "prop-003", "prop-005"}),
        (3, 3, {"prop-002", "prop-004"}),
    ],
)
def test_search_by_bedrooms(min_bedrooms, max_bedrooms, expected_ids):
    properties = qry.search_by_bedrooms(min_bedrooms, max_bedrooms)
    assert {prop["id"] for prop in properties} == expected_ids


@pytest.mark.parametrize(
    ("min_bathrooms", "max_bathrooms", "expected_ids"),
    [
        (2, 2, {"prop-001", "prop-002", "prop-003", "prop-004"}),
        (1, 1, {"prop-005"}),
    ],
)
def test_search_by_bathrooms(min_bathrooms, max_bathrooms, expected_ids):
    properties = qry.search_by_bathrooms(min_bathrooms, max_bathrooms)
    assert {prop["id"] for prop in properties} == expected_ids


def test_search_combines_filters_in_one_database_read():
    with patch("properties.query.dbc.read", wraps=dbc.read) as read:
        properties = qry.search(
            min_price=1350000,
            max_price=2000000,
            min_bedrooms=3,
            max_bathrooms=2,
        )

    assert {prop["id"] for prop in properties} == {"prop-004"}
    read.assert_called_once_with(
        qry.PROPERTIES_COLLECTION,
        filt={
            "price": {"$gte": 1350000, "$lte": 2000000},
            "bedrooms": {"$gte": 3},
            "bathrooms": {"$lte": 2},
        },
        sort=[("id", 1)],
        skip=0,
        limit=qry.DEFAULT_PAGE_SIZE,
    )


def test_search_by_distance_returns_properties_within_radius():
    properties = qry.search_by_distance(40.7358, -74.0068, 5)

    assert {prop["id"] for prop in properties} == {"prop-001", "prop-003"}


def test_search_by_distance_includes_property_at_zero_distance():
    properties = qry.search_by_distance(40.7358, -74.0068, 0)

    assert {prop["id"] for prop in properties} == {"prop-001"}


def test_search_combines_distance_and_numeric_filters():
    properties = qry.search(
        min_price=1400000,
        latitude=40.7358,
        longitude=-74.0068,
        max_distance_km=5,
    )

    assert {prop["id"] for prop in properties} == {"prop-001"}


@pytest.mark.parametrize(
    ("latitude", "longitude", "max_distance_km"),
    [
        (None, -74.0068, 5),
        (40.7358, None, 5),
        (40.7358, -74.0068, None),
        (91, -74.0068, 5),
        (40.7358, 181, 5),
        (40.7358, -74.0068, -1),
        (float("nan"), -74.0068, 5),
        (40.7358, float("inf"), 5),
        (40.7358, -74.0068, float("inf")),
    ],
)
def test_search_by_distance_rejects_invalid_filters(
    latitude, longitude, max_distance_km
):
    with pytest.raises(ValueError):
        qry.search_by_distance(latitude, longitude, max_distance_km)


@pytest.mark.parametrize("operation", ["read", "search", "update", "delete"])
def test_empty_collection_stays_empty_after_query_operations(operation):
    clear_properties()

    if operation == "read":
        assert qry.read() == []
    elif operation == "search":
        assert qry.search_by_price(min_price=0) == []
    elif operation == "update":
        assert qry.update("prop-001", {"price": 100}) is None
    else:
        assert qry.delete("prop-001") is False

    assert dbc.read(qry.PROPERTIES_COLLECTION) == []


@pytest.mark.parametrize(
    ("min_price", "max_price"),
    [
        (None, None),
        (-1, None),
        (None, float("nan")),
        (200, 100),
        (True, None),
    ],
)
def test_search_by_price_rejects_invalid_ranges(min_price, max_price):
    with pytest.raises(ValueError):
        qry.search_by_price(min_price, max_price)


def test_read_missing_property_returns_none():
    assert qry.read("missing-prop") is None


@pytest.mark.parametrize(
    "property_id",
    [pytest.param("", id="empty")],
)
def test_check_valid_property_invalid_id(property_id, test_property):
    with pytest.raises(ValueError):
        qry.check_valid_property(
            **{**test_property, "property_id": property_id}
        )


def test_check_valid_property_duplicate_id(test_property):
    test_property["property_id"] = "prop-001"
    with pytest.raises(ValueError):
        qry.check_valid_property(**test_property)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        pytest.param("address", "", id="address"),
        pytest.param("neighborhood_id", "", id="neighborhood-id"),
    ],
)
def test_check_valid_property_empty_required_text(field, value, test_property):
    with pytest.raises(ValueError):
        qry.check_valid_property(**{**test_property, field: value})


@pytest.mark.parametrize(
    ("field", "value"),
    [
        pytest.param("price", -1, id="negative-price"),
        pytest.param("price", "250000", id="text-price"),
        pytest.param("price", float("inf"), id="infinite-price"),
        pytest.param("bedrooms", -1, id="negative-bedrooms"),
        pytest.param("bedrooms", 2.5, id="fractional-bedrooms"),
        pytest.param("bedrooms", True, id="boolean-bedrooms"),
        pytest.param("bathrooms", -1, id="negative-bathrooms"),
        pytest.param("bathrooms", "2", id="text-bathrooms"),
        pytest.param("bathrooms", float("inf"), id="infinite-bathrooms"),
    ],
)
def test_check_valid_property_bad_numeric_fields(field, value, test_property):
    with pytest.raises(ValueError):
        qry.check_valid_property(**{**test_property, field: value})


@pytest.mark.parametrize(
    ("field", "value"),
    [
        pytest.param("latitude", 91, id="latitude-too-high"),
        pytest.param("latitude", "40.7", id="text-latitude"),
        pytest.param("longitude", -181, id="longitude-too-low"),
        pytest.param("longitude", float("inf"), id="infinite-longitude"),
    ],
)
def test_check_valid_property_bad_coordinates(field, value, test_property):
    with pytest.raises(ValueError):
        qry.check_valid_property(**{**test_property, field: value})
