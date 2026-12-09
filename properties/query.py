#!/usr/bin/env python3

import math

import data.cache as cache
import data.db_connect as dbc
from data.db_connect import is_db_up
from common.validation import is_finite_number, is_integer
import neighborhoods.query as nqry

ID = "id"
PROPERTIES_COLLECTION = "properties"
PROPERTIES_CACHE = "properties"
EARTH_RADIUS_KM = 6371.0088
DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 100
DEFAULT_SORT_BY = ID
DEFAULT_SORT_ORDER = "asc"
SORTABLE_FIELDS = frozenset((
    ID, "address", "neighborhood_id", "price", "bedrooms", "bathrooms",
    "latitude", "longitude",
))
UPDATABLE_FIELDS = (
    "address", "neighborhood_id", "price", "bedrooms", "bathrooms",
    "latitude", "longitude",
)


def read(property_id: str = None):
    """
    Return all properties or the property with the requested id from seDB.
    """
    if not is_db_up():
        print("Database is down.")
        return None
    cached = cache.get(PROPERTIES_CACHE)
    if cached is None:
        cache.put(PROPERTIES_CACHE, dbc.read(PROPERTIES_COLLECTION))
        cached = cache.get(PROPERTIES_CACHE)
    if property_id is None:
        return cached
    return next(
        (record for record in cached if record[ID] == property_id), None
    )


def _validate_pagination(limit, offset, sort_by, sort_order):
    if not is_integer(limit) or not 1 <= limit <= MAX_PAGE_SIZE:
        raise ValueError(
            f"Limit must be an integer between 1 and {MAX_PAGE_SIZE}."
        )
    if not is_integer(offset) or offset < 0:
        raise ValueError("Offset must be a non-negative integer.")
    if not isinstance(sort_by, str) or sort_by not in SORTABLE_FIELDS:
        raise ValueError(
            f"Sort field must be one of: {', '.join(sorted(SORTABLE_FIELDS))}."
        )
    if not isinstance(sort_order, str) or sort_order.lower() not in (
        "asc", "desc"
    ):
        raise ValueError("Sort order must be 'asc' or 'desc'.")

    sort_direction = 1 if sort_order.lower() == "asc" else -1
    sort = [(sort_by, sort_direction)]
    if sort_by != ID:
        sort.append((ID, 1))
    return sort, sort_direction


def list_properties(
    limit=DEFAULT_PAGE_SIZE,
    offset=0,
    sort_by=DEFAULT_SORT_BY,
    sort_order=DEFAULT_SORT_ORDER,
):
    """Return one sorted page of properties."""
    sort, _ = _validate_pagination(limit, offset, sort_by, sort_order)
    if not is_db_up():
        print("Database is down.")
        return None
    return dbc.read(
        PROPERTIES_COLLECTION,
        sort=sort,
        skip=offset,
        limit=limit,
    )


def _validate_numeric_range(
    min_value, max_value, field_label, allow_float=True
):
    """Validate inclusive numeric bounds for property search filters."""
    if min_value is None and max_value is None:
        raise ValueError(
            f"At least one {field_label.lower()} bound is required."
        )

    def _validate_bound(value, bound_name):
        if value is None:
            return None
        if not is_finite_number(value):
            raise ValueError(
                f"{bound_name} {field_label} must be a valid number."
            )

        if is_integer(value):
            numeric = value
        else:
            if not allow_float and not value.is_integer():
                raise ValueError(
                    f"{bound_name} {field_label} must be a "
                    "non-negative integer."
                )
            numeric = int(value) if not allow_float else value

        if numeric < 0:
            raise ValueError(
                f"{bound_name} {field_label} must be non-negative."
            )
        return numeric

    min_value = _validate_bound(min_value, "Minimum")
    max_value = _validate_bound(max_value, "Maximum")
    if (
        min_value is not None
        and max_value is not None
        and min_value > max_value
    ):
        raise ValueError(
            f"Minimum {field_label.lower()} cannot exceed "
            f"maximum {field_label.lower()}."
        )
    return min_value, max_value


def _validate_distance_filter(latitude, longitude, max_distance_km):
    values = (latitude, longitude, max_distance_km)
    if all(value is None for value in values):
        return False
    if any(value is None for value in values):
        raise ValueError(
            "Latitude, longitude, and maximum distance must be supplied "
            "together."
        )
    if not is_finite_number(latitude) or not -90 <= latitude <= 90:
        raise ValueError("Latitude must be between -90 and 90.")
    if not is_finite_number(longitude) or not -180 <= longitude <= 180:
        raise ValueError("Longitude must be between -180 and 180.")
    if not is_finite_number(max_distance_km) or max_distance_km < 0:
        raise ValueError("Maximum distance must be a non-negative number.")
    return True


def _distance_km(latitude, longitude, property_latitude, property_longitude):
    """Return the great-circle distance between two points in kilometers."""
    latitude = math.radians(latitude)
    property_latitude = math.radians(property_latitude)
    latitude_delta = property_latitude - latitude
    longitude_delta = math.radians(property_longitude - longitude)
    haversine = (
        math.sin(latitude_delta / 2) ** 2
        + math.cos(latitude)
        * math.cos(property_latitude)
        * math.sin(longitude_delta / 2) ** 2
    )
    return 2 * EARTH_RADIUS_KM * math.asin(
        math.sqrt(min(1.0, haversine))
    )


def search(
    min_price=None,
    max_price=None,
    min_bedrooms=None,
    max_bedrooms=None,
    min_bathrooms=None,
    max_bathrooms=None,
    latitude=None,
    longitude=None,
    max_distance_km=None,
    limit=DEFAULT_PAGE_SIZE,
    offset=0,
    sort_by=DEFAULT_SORT_BY,
    sort_order=DEFAULT_SORT_ORDER,
):
    """Return properties matching supplied numeric and distance filters."""
    ranges = (
        ("price", min_price, max_price, True),
        ("bedrooms", min_bedrooms, max_bedrooms, False),
        ("bathrooms", min_bathrooms, max_bathrooms, True),
    )
    filters = {}
    for field_name, minimum, maximum, allow_float in ranges:
        if minimum is None and maximum is None:
            continue
        minimum, maximum = _validate_numeric_range(
            minimum,
            maximum,
            field_name,
            allow_float=allow_float,
        )
        field_filter = {}
        if minimum is not None:
            field_filter["$gte"] = minimum
        if maximum is not None:
            field_filter["$lte"] = maximum
        filters[field_name] = field_filter

    has_distance_filter = _validate_distance_filter(
        latitude, longitude, max_distance_km
    )
    sort, sort_direction = _validate_pagination(
        limit, offset, sort_by, sort_order
    )
    if not filters and not has_distance_filter:
        raise ValueError("At least one property filter is required.")
    if not is_db_up():
        print("Database is down.")
        return None

    if not has_distance_filter:
        return dbc.read(
            PROPERTIES_COLLECTION,
            filt=filters,
            sort=sort,
            skip=offset,
            limit=limit,
        )

    properties = dbc.read(PROPERTIES_COLLECTION, filt=filters)
    properties = [
        property_record
        for property_record in properties
        if _distance_km(
            latitude,
            longitude,
            property_record["latitude"],
            property_record["longitude"],
        ) <= max_distance_km
    ]
    properties.sort(key=lambda property_record: property_record[ID])
    properties.sort(
        key=lambda property_record: property_record[sort_by],
        reverse=sort_direction < 0,
    )
    return properties[offset:offset + limit]


def search_by_price(min_price=None, max_price=None):
    """Return properties within an inclusive price range from seDB."""
    return search(min_price=min_price, max_price=max_price)


def search_by_bedrooms(min_bedrooms=None, max_bedrooms=None):
    """Return properties within an inclusive bedroom range from seDB."""
    return search(
        min_bedrooms=min_bedrooms,
        max_bedrooms=max_bedrooms,
    )


def search_by_bathrooms(min_bathrooms=None, max_bathrooms=None):
    """Return properties within an inclusive bathroom range from seDB."""
    return search(
        min_bathrooms=min_bathrooms,
        max_bathrooms=max_bathrooms,
    )


def search_by_distance(latitude, longitude, max_distance_km):
    """Return properties within an inclusive radius measured in kilometers."""
    return search(
        latitude=latitude,
        longitude=longitude,
        max_distance_km=max_distance_km,
    )


def exists(property_id: str):
    """
    Check if a property exists in seDB.
    """
    properties = read()
    if properties is None:
        return None
    return any(record[ID] == property_id for record in properties)


def _is_non_empty_string(value):
    return isinstance(value, str) and bool(value.strip())


def _check_neighborhood_exists(neighborhood_id: str):
    if not nqry.exists(neighborhood_id):
        raise ValueError(f"Neighborhood id {neighborhood_id} does not exist.")
    return True


def check_valid_property(property_id: str, address: str,
                         neighborhood_id: str, price: float,
                         bedrooms: int, bathrooms: float,
                         latitude: float, longitude: float):
    if not _is_non_empty_string(property_id):
        raise ValueError("Property id must be a non-empty string.")
    if exists(property_id):
        raise ValueError(f"Property id {property_id} already exists.")
    _check_property_fields(
        address, neighborhood_id, price, bedrooms, bathrooms, latitude,
        longitude,
    )
    _check_neighborhood_exists(neighborhood_id)
    return True


def _check_property_fields(address: str, neighborhood_id: str, price: float,
                           bedrooms: int, bathrooms: float, latitude: float,
                           longitude: float):
    if not _is_non_empty_string(address):
        raise ValueError("Property address must be a non-empty string.")
    if not _is_non_empty_string(neighborhood_id):
        raise ValueError("Neighborhood id must be a non-empty string.")
    if not is_finite_number(price) or price < 0:
        raise ValueError("Price must be a non-negative number.")
    if not is_integer(bedrooms) or bedrooms < 0:
        raise ValueError("Bedrooms must be a non-negative integer.")
    if not is_finite_number(bathrooms) or bathrooms < 0:
        raise ValueError("Bathrooms must be a non-negative number.")
    if not is_finite_number(latitude) or not -90 <= latitude <= 90:
        raise ValueError("Latitude must be between -90 and 90.")
    if not is_finite_number(longitude) or not -180 <= longitude <= 180:
        raise ValueError("Longitude must be between -180 and 180.")
    return True


def create(property_id: str, address: str, neighborhood_id: str,
           price: float, bedrooms: int, bathrooms: float,
           latitude: float, longitude: float):
    """Create a property record in seDB."""
    if not is_db_up():
        print("Database is down.")
        return None
    check_valid_property(
        property_id, address, neighborhood_id, price, bedrooms, bathrooms,
        latitude, longitude,
    )

    property_record = {
        ID: property_id,
        "address": address,
        "neighborhood_id": neighborhood_id,
        "price": price,
        "bedrooms": bedrooms,
        "bathrooms": bathrooms,
        "latitude": latitude,
        "longitude": longitude,
    }
    dbc.create(PROPERTIES_COLLECTION, property_record)
    cache.invalidate(PROPERTIES_CACHE)
    return read(property_id)


def update(property_id: str, changes: dict):
    """Update a property and return it, or None if it does not exist."""
    if not is_db_up():
        print("Database is down.")
        return None
    unknown = set(changes) - set(UPDATABLE_FIELDS)
    if unknown:
        raise ValueError(f"Cannot update fields: {sorted(unknown)}.")
    property_record = dbc.read_one(PROPERTIES_COLLECTION, {ID: property_id})
    if property_record is None:
        return None
    property_record.pop(dbc.MONGO_ID, None)

    updated = {**property_record, **changes}
    _check_property_fields(
        updated["address"], updated["neighborhood_id"], updated["price"],
        updated["bedrooms"], updated["bathrooms"], updated["latitude"],
        updated["longitude"],
    )
    if "neighborhood_id" in changes:
        _check_neighborhood_exists(updated["neighborhood_id"])
    if changes:
        dbc.update(PROPERTIES_COLLECTION, {ID: property_id}, changes)
        cache.invalidate(PROPERTIES_CACHE)
    return read(property_id)


def delete(property_id: str):
    """Delete a property; return False if missing and None if the database
    is down.
    """
    if not is_db_up():
        print("Database is down.")
        return None
    deleted = dbc.delete(PROPERTIES_COLLECTION, {ID: property_id}) > 0
    if deleted:
        cache.invalidate(PROPERTIES_CACHE)
    return deleted
