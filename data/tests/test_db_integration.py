import pytest
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from pymongo.errors import DuplicateKeyError

import data.db_connect as dbc
import neighborhoods.query as nqry
import properties.query as pqry
import regions.query as rqry
import states.query as sqry

NEW_NEIGHBORHOOD_ID = 'aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee'
SEEDED_NEIGHBORHOOD_ID = '73a1b2c3-d4e5-6f7a-8b9c-0123456789ab'
NEW_PROPERTY_ID = 'prop-integration-test'
SEEDED_PROPERTY_ID = 'prop-001'


def _create_test_property():
    pqry.create(NEW_PROPERTY_ID, '1 Test Street, New York, NY',
                SEEDED_NEIGHBORHOOD_ID, 500000, 1, 1, 40.7, -74.0)


def _stored(collection, code):
    return dbc.read_one(collection, {'id': code})


def test_state_create_is_stored():
    sqry.create('TS', 1000000, 'Test Capital', 50000, 'Test State', 'NE')
    stored = _stored(sqry.STATES_COLLECTION, 'TS')
    assert stored['name'] == 'Test State'
    assert stored['capital'] == 'Test Capital'
    assert stored['population'] == 1000000
    assert stored['region_id'] == 'NE'


def test_state_create_unknown_region_is_not_stored():
    with pytest.raises(ValueError):
        sqry.create('TS', 1000000, 'Test Capital', 50000, 'Test State', 'ZZ')
    assert _stored(sqry.STATES_COLLECTION, 'TS') is None


def test_state_update_is_stored():
    sqry.update('AL', {'capital': 'Birmingham', 'region_id': 'NE'})
    stored = _stored(sqry.STATES_COLLECTION, 'AL')
    assert stored['capital'] == 'Birmingham'
    assert stored['region_id'] == 'NE'


def test_state_delete_removes_document():
    sqry.create('TS', 1000000, 'Test Capital', 50000, 'Test State', 'NE')
    assert sqry.delete('TS') is True
    assert _stored(sqry.STATES_COLLECTION, 'TS') is None


def test_region_create_is_stored():
    rqry.create('TR', 'Test Region', 500000, 'A test region')
    stored = _stored(rqry.REGIONS_COLLECTION, 'TR')
    assert stored['name'] == 'Test Region'
    assert stored['population'] == 500000
    assert stored['description'] == 'A test region'


def test_region_update_is_stored():
    rqry.update('NE', {'name': 'New Northeast', 'population': 1})
    stored = _stored(rqry.REGIONS_COLLECTION, 'NE')
    assert stored['name'] == 'New Northeast'
    assert stored['population'] == 1


def test_region_delete_removes_document():
    assert rqry.delete('NE') is True
    assert _stored(rqry.REGIONS_COLLECTION, 'NE') is None


def test_region_with_states_is_not_deleted():
    with pytest.raises(rqry.RegionHasStatesError):
        rqry.delete('SE')
    assert _stored(rqry.REGIONS_COLLECTION, 'SE') is not None
    assert _stored(sqry.STATES_COLLECTION, 'AL')['region_id'] == 'SE'


def test_region_unique_index_rejects_direct_duplicate_insert():
    # The fixture seeds regions, which must install the index first.
    with pytest.raises(DuplicateKeyError):
        dbc.create(rqry.REGIONS_COLLECTION, {
            'id': 'NE', 'name': 'Duplicate', 'population': 0,
            'description': 'Duplicate region'})
    stored = dbc.read(rqry.REGIONS_COLLECTION)
    assert sum(region['id'] == 'NE' for region in stored) == 1


def test_concurrent_region_creates_store_only_one_record():
    barrier = Barrier(2)

    def create_region():
        barrier.wait(timeout=10)
        try:
            rqry.create('TR', 'Test Region', 0, 'Concurrent creation')
            return 'created'
        except rqry.RegionAlreadyExistsError:
            return 'duplicate'

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(lambda _: create_region(), range(2)))
    assert sorted(results) == ['created', 'duplicate']
    stored = dbc.read(rqry.REGIONS_COLLECTION)
    assert sum(region['id'] == 'TR' for region in stored) == 1


def test_state_with_neighborhoods_is_not_deleted():
    nqry.create(NEW_NEIGHBORHOOD_ID, 'Test Neighborhood', 'AL')
    with pytest.raises(sqry.StateHasNeighborhoodsError):
        sqry.delete('AL')
    assert _stored(sqry.STATES_COLLECTION, 'AL') is not None


def test_neighborhood_create_is_stored():
    nqry.create(NEW_NEIGHBORHOOD_ID, 'Test Neighborhood', 'AL')
    stored = _stored(nqry.NEIGHBORHOODS_COLLECTION, NEW_NEIGHBORHOOD_ID)
    assert stored['name'] == 'Test Neighborhood'
    assert stored['state_id'] == 'AL'


def test_neighborhood_create_unknown_state_is_not_stored():
    with pytest.raises(ValueError):
        nqry.create(NEW_NEIGHBORHOOD_ID, 'Test Neighborhood', 'ZZ')
    assert _stored(nqry.NEIGHBORHOODS_COLLECTION, NEW_NEIGHBORHOOD_ID) is None


def test_neighborhood_update_is_stored():
    nqry.update(SEEDED_NEIGHBORHOOD_ID,
                {'name': 'New Village', 'state_id': 'AZ'})
    stored = _stored(nqry.NEIGHBORHOODS_COLLECTION, SEEDED_NEIGHBORHOOD_ID)
    assert stored['name'] == 'New Village'
    assert stored['state_id'] == 'AZ'


def test_neighborhood_update_unknown_state_is_not_stored():
    with pytest.raises(ValueError):
        nqry.update(SEEDED_NEIGHBORHOOD_ID, {'state_id': 'ZZ'})
    stored = _stored(nqry.NEIGHBORHOODS_COLLECTION, SEEDED_NEIGHBORHOOD_ID)
    assert stored['state_id'] == 'TN'


def test_neighborhood_delete_removes_document():
    nqry.create(NEW_NEIGHBORHOOD_ID, 'Test Neighborhood', 'AL')
    assert nqry.delete(NEW_NEIGHBORHOOD_ID) is True
    assert _stored(nqry.NEIGHBORHOODS_COLLECTION, NEW_NEIGHBORHOOD_ID) is None


def test_property_create_is_stored():
    _create_test_property()
    stored = _stored(pqry.PROPERTIES_COLLECTION, NEW_PROPERTY_ID)
    assert stored['address'] == '1 Test Street, New York, NY'
    assert stored['neighborhood_id'] == SEEDED_NEIGHBORHOOD_ID
    assert stored['price'] == 500000
    assert stored['bedrooms'] == 1


def test_property_create_unknown_neighborhood_is_not_stored():
    with pytest.raises(ValueError):
        pqry.create(NEW_PROPERTY_ID, '1 Test Street, New York, NY',
                    NEW_NEIGHBORHOOD_ID, 500000, 1, 1, 40.7, -74.0)
    assert _stored(pqry.PROPERTIES_COLLECTION, NEW_PROPERTY_ID) is None


def test_property_update_is_stored():
    pqry.update(SEEDED_PROPERTY_ID, {'price': 1, 'bedrooms': 4})
    stored = _stored(pqry.PROPERTIES_COLLECTION, SEEDED_PROPERTY_ID)
    assert stored['price'] == 1
    assert stored['bedrooms'] == 4


def test_property_update_invalid_price_is_not_stored():
    with pytest.raises(ValueError):
        pqry.update(SEEDED_PROPERTY_ID, {'price': -1})
    stored = _stored(pqry.PROPERTIES_COLLECTION, SEEDED_PROPERTY_ID)
    assert stored['price'] == 1850000


def test_property_delete_removes_document():
    _create_test_property()
    assert pqry.delete(NEW_PROPERTY_ID) is True
    assert _stored(pqry.PROPERTIES_COLLECTION, NEW_PROPERTY_ID) is None
