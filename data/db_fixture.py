"""
Load a known set of states, regions, and properties into seDB for tests.
"""
from pymongo.errors import DuplicateKeyError
import data.cache as cache
import data.db_connect as dbc
import neighborhoods.query as nqry
import properties.query as pqry
import regions.query as rqry
import states.query as sqry
from states.load import load_state_coordinates

REGION_TEST_DATA = {
    "NE": {
        "name": "Northeast",
        "population": 55000000,
        "description": "Northeastern United States",
    },
    "SE": {
        "name": "Southeast",
        "population": 40000000,
        "description": "Southeastern United States",
    },
    "MW": {
        "name": "Midwest",
        "population": 68000000,
        "description": "Midwestern United States",
    },
}


STATE_TEST_DATA = {
    "AL": {
        "population": 4903185,
        "capital": "Montgomery",
        "area_sq_miles": 52420,
        "name": "Alabama",
        "region_id": "SE",
    },
    "AK": {
        "population": 731545,
        "capital": "Juneau",
        "area_sq_miles": 665384,
        "name": "Alaska",
        "region_id": "MW",
    },
    "AZ": {
        "population": 7278717,
        "capital": "Phoenix",
        "area_sq_miles": 113990,
        "name": "Arizona",
        "region_id": "MW",
    },
}


def _apply_csv_coordinates(states):
    """Attach latitude/longitude from states.csv onto matching seed rows."""
    coords = load_state_coordinates(sqry.STATES_CSV)
    for code, data in states.items():
        if code in coords:
            data['latitude'] = coords[code]['latitude']
            data['longitude'] = coords[code]['longitude']
    return states


_apply_csv_coordinates(STATE_TEST_DATA)


NEIGHBORHOOD_TEST_DATA = {
    "73a1b2c3-d4e5-6f7a-8b9c-0123456789ab": {
        "name": "Greenwich Village",
        "state_id": "TN",
    },
    "84b2c3d4-e5f6-7a8b-9c0d-123456789abc": {
        "name": "Westlake",
        "state_id": "TN",
    },
    "d290f1ee-6c54-4b01-90e6-d701748f0851": {
        "name": "Old City",
        "state_id": "CA",
    },
    "5f8a3c2b-1e9d-4a7b-8c6d-2f3e4a5b6c7d": {
        "name": "SoHo",
        "state_id": "NY",
    },
    "9a8b7c6d-5e4f-3a2b-1c0d-9e8f7a6b5c4d": {
        "name": "Lincoln Park",
        "state_id": "IL",
    },
}


PROPERTY_TEST_DATA = {
    "prop-001": {
        "address": "125 Perry Street, New York, NY",
        "neighborhood_id": "73a1b2c3-d4e5-6f7a-8b9c-0123456789ab",
        "price": 1850000,
        "bedrooms": 2,
        "bathrooms": 2,
        "latitude": 40.7358,
        "longitude": -74.0068,
    },
    "prop-002": {
        "address": "210 West 89th Street, New York, NY",
        "neighborhood_id": "84b2c3d4-e5f6-7a8b-9c0d-123456789abc",
        "price": 2450000,
        "bedrooms": 3,
        "bathrooms": 2,
        "latitude": 40.7901,
        "longitude": -73.9745,
    },
    "prop-003": {
        "address": "184 Bedford Avenue, Brooklyn, NY",
        "neighborhood_id": "d290f1ee-6c54-4b01-90e6-d701748f0851",
        "price": 1350000,
        "bedrooms": 2,
        "bathrooms": 2,
        "latitude": 40.7163,
        "longitude": -73.9582,
    },
    "prop-004": {
        "address": "52 8th Avenue, Brooklyn, NY",
        "neighborhood_id": "5f8a3c2b-1e9d-4a7b-8c6d-2f3e4a5b6c7d",
        "price": 1950000,
        "bedrooms": 3,
        "bathrooms": 2,
        "latitude": 40.6761,
        "longitude": -73.9734,
    },
    "prop-005": {
        "address": "31-18 Broadway, Queens, NY",
        "neighborhood_id": "9a8b7c6d-5e4f-3a2b-1c0d-9e8f7a6b5c4d",
        "price": 875000,
        "bedrooms": 2,
        "bathrooms": 1,
        "latitude": 40.7601,
        "longitude": -73.9242,
    },
}


def clear_properties():
    """Remove every document from the properties collection."""
    dbc.delete_many(pqry.PROPERTIES_COLLECTION)
    cache.invalidate(pqry.PROPERTIES_CACHE)


def clear_neighborhoods():
    """Remove every document from the neighborhoods collection."""
    dbc.delete_many(nqry.NEIGHBORHOODS_COLLECTION)
    cache.invalidate(nqry.NEIGHBORHOODS_CACHE)


def clear_states():
    """Remove every document from the states collection."""
    dbc.delete_many(sqry.STATES_COLLECTION)
    cache.invalidate(sqry.STATES_CACHE)


def clear_regions():
    """Remove every document from the regions collection."""
    dbc.delete_many(rqry.REGIONS_COLLECTION)
    cache.invalidate(rqry.REGIONS_CACHE)


def seed_regions():
    dbc.ensure_unique_index(rqry.REGIONS_COLLECTION, rqry.ID)
    if dbc.read(rqry.REGIONS_COLLECTION):
        return
    for region_code, data in REGION_TEST_DATA.items():
        try:
            dbc.create(
                rqry.REGIONS_COLLECTION,
                {rqry.ID: region_code, **data},
            )
        except DuplicateKeyError:
            pass
    cache.invalidate(rqry.REGIONS_CACHE)


def seed_states():
    for state_code, data in STATE_TEST_DATA.items():
        dbc.create(
            sqry.STATES_COLLECTION,
            {sqry.ID: state_code, **data},
        )
    cache.invalidate(sqry.STATES_CACHE)


def seed_neighborhoods():
    for neighborhood_id, data in NEIGHBORHOOD_TEST_DATA.items():
        dbc.create(
            nqry.NEIGHBORHOODS_COLLECTION,
            {nqry.ID: neighborhood_id, **data},
        )
    cache.invalidate(nqry.NEIGHBORHOODS_CACHE)


def seed_properties():
    for property_id, data in PROPERTY_TEST_DATA.items():
        dbc.create(
            pqry.PROPERTIES_COLLECTION,
            {pqry.ID: property_id, **data},
        )
    cache.invalidate(pqry.PROPERTIES_CACHE)


def clear_all():
    """Clear children before parents."""
    clear_properties()
    clear_neighborhoods()
    clear_states()
    clear_regions()


def seed_all():
    """Seed parents before children."""
    seed_regions()
    seed_states()
    seed_neighborhoods()
    seed_properties()


def reset_all():
    clear_all()
    seed_all()
