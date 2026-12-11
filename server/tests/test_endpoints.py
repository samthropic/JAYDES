from http.client import (
    BAD_REQUEST,
    CONFLICT,
    CREATED,
    FORBIDDEN,
    NO_CONTENT,
    NOT_ACCEPTABLE,
    NOT_FOUND,
    OK,
    SERVICE_UNAVAILABLE,
)

from unittest.mock import patch

import pytest

from server import endpoints as ep
import data.db_connect as dbc
import data.db_fixture as dbf #PROPERTY_TEST_DATA, NEIGHBORHOOD_TEST_DATA, clear_properties
import neighborhoods.query as nqry
import properties.query as pqry
import regions.query as rqry
import states.query as sqry

TEST_CLIENT = ep.app.test_client()


def test_hello():
    resp = TEST_CLIENT.get(ep.HELLO_EP)
    resp_json = resp.get_json()
    assert ep.HELLO_RESP in resp_json


def test_health():
    resp = TEST_CLIENT.get(ep.HEALTH_EP)
    assert resp.status_code == OK
    resp_json = resp.get_json()
    assert resp_json[ep.HEALTH_API] == 'up'
    assert resp_json[ep.HEALTH_DATABASE] == 'up'


def test_health_in_swagger():
    resp = TEST_CLIENT.get('/swagger.json')
    assert resp.status_code == OK
    assert 'Health' in resp.get_json()['definitions']


@patch('data.db_connect.is_db_up', return_value=False, autospec=True)
def test_health_db_unavailable(mock_is_db_up):
    resp = TEST_CLIENT.get(ep.HEALTH_EP)
    assert resp.status_code == SERVICE_UNAVAILABLE
    resp_json = resp.get_json()
    assert resp_json[ep.HEALTH_API] == 'up'
    assert resp_json[ep.HEALTH_DATABASE] == 'down'


def test_stats():
    resp = TEST_CLIENT.get(ep.STATS_EP)
    assert resp.status_code == OK
    stats = resp.get_json()[ep.STATS_RESP]
    assert stats['states'] == len(sqry.STATE_TEST_DATA)
    assert stats['regions'] == len(dbf.REGION_TEST_DATA)
    assert stats['neighborhoods'] == len(dbf.NEIGHBORHOOD_TEST_DATA)
    assert stats['properties'] == len(dbf.PROPERTY_TEST_DATA)


def test_stats_in_swagger():
    resp = TEST_CLIENT.get('/swagger.json')
    assert resp.status_code == OK
    assert 'Stats' in resp.get_json()['definitions']


@patch('data.db_connect.is_db_up', return_value=False, autospec=True)
def test_stats_db_unavailable(mock_is_db_up):
    resp = TEST_CLIENT.get(ep.STATS_EP)
    assert resp.status_code == SERVICE_UNAVAILABLE


def test_get_states():
    resp = TEST_CLIENT.get(ep.STATES_EP)
    assert resp.status_code == OK
    resp_json = resp.get_json()
    assert ep.STATES_RESP in resp_json
    states = resp_json[ep.STATES_RESP]
    assert isinstance(states, list)
    assert len(states) > 0
    for state in states:
        assert 'id' in state
        assert 'name' in state


def test_states_in_swagger():
    resp = TEST_CLIENT.get('/swagger.json')
    assert resp.status_code == OK
    assert 'State' in resp.get_json()['definitions']


@patch('states.query.is_db_up', return_value=False, autospec=True)
def test_get_states_db_unavailable(mock_is_db_up):
    resp = TEST_CLIENT.get(ep.STATES_EP)
    assert resp.status_code == SERVICE_UNAVAILABLE


def test_get_state_by_id():
    resp = TEST_CLIENT.get(f'{ep.STATES_EP}/AL')
    assert resp.status_code == OK
    state = resp.get_json()[ep.STATE_RESP]
    assert state['id'] == 'AL'
    assert state['name'] == 'Alabama'


def test_get_missing_state_by_id():
    resp = TEST_CLIENT.get(f'{ep.STATES_EP}/ZZ')
    assert resp.status_code == NOT_FOUND


@patch('states.query.is_db_up', return_value=False, autospec=True)
def test_get_state_by_id_db_unavailable(mock_is_db_up):
    resp = TEST_CLIENT.get(f'{ep.STATES_EP}/AL')
    assert resp.status_code == SERVICE_UNAVAILABLE


def test_patch_state():
    resp = TEST_CLIENT.patch(f'{ep.STATES_EP}/AL',
                             json={'capital': 'Birmingham'})
    assert resp.status_code == OK
    assert resp.get_json()[ep.STATE_RESP]['capital'] == 'Birmingham'
    resp = TEST_CLIENT.get(f'{ep.STATES_EP}/AL')
    assert resp.get_json()[ep.STATE_RESP]['capital'] == 'Birmingham'


def test_patch_missing_state():
    resp = TEST_CLIENT.patch(f'{ep.STATES_EP}/ZZ', json={'capital': 'X'})
    assert resp.status_code == NOT_FOUND


def test_patch_state_empty_body():
    resp = TEST_CLIENT.patch(f'{ep.STATES_EP}/AL', json={})
    assert resp.status_code == BAD_REQUEST


def test_patch_state_unknown_field():
    resp = TEST_CLIENT.patch(f'{ep.STATES_EP}/AL', json={'flag': 'red'})
    assert resp.status_code == BAD_REQUEST


def test_patch_state_unknown_region():
    resp = TEST_CLIENT.patch(f'{ep.STATES_EP}/AL', json={'region_id': 'ZZ'})
    assert resp.status_code == BAD_REQUEST


@patch('states.query.is_db_up', return_value=False, autospec=True)
def test_patch_state_db_unavailable(mock_is_db_up):
    resp = TEST_CLIENT.patch(f'{ep.STATES_EP}/AL', json={'capital': 'X'})
    assert resp.status_code == SERVICE_UNAVAILABLE


@pytest.fixture
def neighborhood_in_al():
    """A neighborhood that references state AL, removed after the test."""
    doc = {'id': 'test-neighborhood', 'name': 'Test', 'state_id': 'AL'}
    nqry.dbc.create(nqry.NEIGHBORHOODS_COLLECTION, dict(doc))
    yield doc
    nqry.dbc.delete(nqry.NEIGHBORHOODS_COLLECTION, {'id': doc['id']})


def test_delete_state(new_state):
    resp = TEST_CLIENT.post(ep.STATES_EP, json=new_state)
    assert resp.status_code == CREATED
    resp = TEST_CLIENT.delete(f'{ep.STATES_EP}/{new_state["id"]}')
    assert resp.status_code == NO_CONTENT
    resp = TEST_CLIENT.get(f'{ep.STATES_EP}/{new_state["id"]}')
    assert resp.status_code == NOT_FOUND


def test_delete_state_with_neighborhoods(neighborhood_in_al):
    resp = TEST_CLIENT.delete(f'{ep.STATES_EP}/AL')
    assert resp.status_code == CONFLICT
    assert 'still has neighborhoods' in resp.get_json()['message']
    resp = TEST_CLIENT.get(f'{ep.STATES_EP}/AL')
    assert resp.status_code == OK


def test_delete_missing_state():
    resp = TEST_CLIENT.delete(f'{ep.STATES_EP}/ZZ')
    assert resp.status_code == NOT_FOUND


@patch('states.query.is_db_up', return_value=False, autospec=True)
def test_delete_state_db_unavailable(mock_is_db_up):
    resp = TEST_CLIENT.delete(f'{ep.STATES_EP}/AL')
    assert resp.status_code == SERVICE_UNAVAILABLE


@pytest.fixture
def new_state():
    """A valid state that is not in the sample data."""
    return {
        'id': 'TS',
        'name': 'Test State',
        'capital': 'Test Capital',
        'population': 1000000,
        'area_sq_miles': 50000,
        'region_id': 'NE',
    }


def test_post_state(new_state):
    with patch.dict(sqry.STATE_TEST_DATA):
        resp = TEST_CLIENT.post(ep.STATES_EP, json=new_state)
    assert resp.status_code == CREATED
    state = resp.get_json()[ep.STATE_RESP]
    assert state['id'] == new_state['id']
    assert state['name'] == new_state['name']


def test_post_state_already_exists(new_state):
    new_state['id'] = 'AL'
    resp = TEST_CLIENT.post(ep.STATES_EP, json=new_state)
    assert resp.status_code == CONFLICT


def test_post_state_bad_code(new_state):
    new_state['id'] = 'TOO'
    resp = TEST_CLIENT.post(ep.STATES_EP, json=new_state)
    assert resp.status_code == BAD_REQUEST


def test_post_state_unknown_region(new_state):
    new_state['region_id'] = 'ZZ'
    resp = TEST_CLIENT.post(ep.STATES_EP, json=new_state)
    assert resp.status_code == BAD_REQUEST


def test_post_state_missing_field(new_state):
    del new_state['name']
    resp = TEST_CLIENT.post(ep.STATES_EP, json=new_state)
    assert resp.status_code == BAD_REQUEST


@patch('states.query.is_db_up', return_value=False, autospec=True)
def test_post_state_db_unavailable(mock_is_db_up, new_state):
    resp = TEST_CLIENT.post(ep.STATES_EP, json=new_state)
    assert resp.status_code == SERVICE_UNAVAILABLE


def test_delete_region_with_states():
    resp = TEST_CLIENT.delete(f'{ep.REGIONS_EP}/SE')
    assert resp.status_code == CONFLICT
    assert 'still has states' in resp.get_json()['message']
    assert TEST_CLIENT.get(f'{ep.REGIONS_EP}/SE').status_code == OK
    assert sqry.read_one('AL')['region_id'] == 'SE'


def test_delete_region_without_states():
    resp = TEST_CLIENT.delete(f'{ep.REGIONS_EP}/NE')
    assert resp.status_code == NO_CONTENT
    assert TEST_CLIENT.get(f'{ep.REGIONS_EP}/NE').status_code == NOT_FOUND


def test_delete_missing_region():
    resp = TEST_CLIENT.delete(f'{ep.REGIONS_EP}/ZZ')
    assert resp.status_code == NOT_FOUND


def test_region_delete_conflict_in_swagger():
    schema = TEST_CLIENT.get('/swagger.json').get_json()
    assert '409' in schema['paths']['/regions/{region_id}']['delete']['responses']


def test_region_states_includes_created_state(new_state):
    response = TEST_CLIENT.post(ep.STATES_EP, json=new_state)
    assert response.status_code == CREATED
    response = TEST_CLIENT.get(f'{ep.REGIONS_EP}/NE/states')
    assert response.status_code == OK
    assert [state['id'] for state in response.get_json()[ep.STATES_RESP]] == ['TS']


def test_region_states_reflects_reassignment():
    TEST_CLIENT.get(f'{ep.REGIONS_EP}/SE/states')
    sqry.update('AL', {'region_id': 'NE'})
    old_region = TEST_CLIENT.get(f'{ep.REGIONS_EP}/SE/states')
    new_region = TEST_CLIENT.get(f'{ep.REGIONS_EP}/NE/states')
    assert old_region.get_json()[ep.STATES_RESP] == []
    assert [state['id'] for state in new_region.get_json()[ep.STATES_RESP]] == ['AL']


def test_get_regions():
    resp = TEST_CLIENT.get(ep.REGIONS_EP)
    assert resp.status_code == OK
    resp_json = resp.get_json()
    assert ep.REGIONS_RESP in resp_json
    assert isinstance(resp_json[ep.REGIONS_RESP], list)


@pytest.fixture
def new_neighborhood():
    """Provides a fresh dictionary for POST testing to avoid cross-test mutation."""
    return {
        'id': '11112222-3333-4444-5555-666677778888',
        'name': 'Test POST Neighborhood',
        'state_id': 'AL'
    }


@pytest.fixture
def existing_neighborhood():
    """A neighborhood that actually exists in the seeded DB."""
    resp = TEST_CLIENT.get(ep.NEIGHBORHOODS_EP)
    assert resp.status_code == OK
    neighborhoods = resp.get_json()[ep.NEIGHBORHOODS_RESP]
    assert neighborhoods, 'seed data has no neighborhoods'
    return neighborhoods[0]


@pytest.fixture
def other_state_id(existing_neighborhood):
    """A real state id different from the existing neighborhood's state."""
    resp = TEST_CLIENT.get(ep.STATES_EP)
    states = resp.get_json()[ep.STATES_RESP]
    return next(s['id'] for s in states
                if s['id'] != existing_neighborhood['state_id'])


@pytest.fixture
def mock_neighborhood_db():
    """Simulates the MongoDB database using an in-memory dictionary."""
    mock_db = {
        "73a1b2c3-d4e5-6f7a-8b9c-0123456789ab": {
            "name": "Greenwich Village",
            "state_id": "AL"
        },
        "550e8400-e29b-41d4-a716-446655440000": {
            "name": "Test Neighborhood",
            "state_id": "AL"
        }
    }

    def mock_read(collection):
        return [{"id": k, **v} for k, v in mock_db.items()]
        
    def mock_read_one(collection, filt):
        n_id = filt.get('id')
        if n_id in mock_db:
            return {"id": n_id, **mock_db[n_id]}
        return None
        
    def mock_create(collection, doc):
        n_id = doc.get('id')
        mock_db[n_id] = {k: v for k, v in doc.items() if k != 'id'}
        return doc
        
    def mock_update(collection, filters, update_dict):
        n_id = filters.get('id')
        if n_id in mock_db:
            mock_db[n_id].update(update_dict)
            
    def mock_delete(collection, filt):
        n_id = filt.get('id')
        if n_id in mock_db:
            del mock_db[n_id]
            return 1
        return 0

    with patch('neighborhoods.query.dbc.read', side_effect=mock_read), \
         patch('neighborhoods.query.dbc.read_one', side_effect=mock_read_one), \
         patch('neighborhoods.query.dbc.create', side_effect=mock_create), \
         patch('neighborhoods.query.dbc.update', side_effect=mock_update), \
         patch('neighborhoods.query.dbc.delete', side_effect=mock_delete), \
         patch('neighborhoods.query.dbc.is_db_up', return_value=True):
         yield mock_db


@pytest.fixture
def mock_states_db():
    """Mocks state_qry.exists to simulate database validation for specific states."""
    valid_states = {"AL", "CA", "AZ", "AK"}
    
    with patch('neighborhoods.query.state_qry.exists', side_effect=lambda s: s in valid_states), \
         patch('server.endpoints.sqry.exists', side_effect=lambda s: s in valid_states):
        yield

def test_get_neighborhoods():
    resp = TEST_CLIENT.get(ep.NEIGHBORHOODS_EP)
    assert resp.status_code == OK
    neighborhoods = resp.get_json()[ep.NEIGHBORHOODS_RESP]
    assert len(neighborhoods) == len(dbf.NEIGHBORHOOD_TEST_DATA)
    for neighborhood in neighborhoods:
        assert 'id' in neighborhood
        assert 'name' in neighborhood
        assert 'state_id' in neighborhood


def test_get_neighborhood_by_id(existing_neighborhood):
    n_id = existing_neighborhood['id']
    resp = TEST_CLIENT.get(f'{ep.NEIGHBORHOODS_EP}/{n_id}')
    assert resp.status_code == OK
    resp_json = resp.get_json()
    assert resp_json['id'] == n_id
    assert resp_json['name'] == existing_neighborhood['name']
    assert resp_json['state_id'] == existing_neighborhood['state_id']


def test_get_missing_neighborhood_by_id():
    resp = TEST_CLIENT.get(f'{ep.NEIGHBORHOODS_EP}/missing-neighborhood')
    assert resp.status_code == NOT_FOUND


def test_post_neighborhood(new_neighborhood):
    resp = TEST_CLIENT.post(ep.NEIGHBORHOODS_EP, json=new_neighborhood)
    assert resp.status_code == CREATED
    data = resp.get_json()['Neighborhood']
    assert data['id'] == new_neighborhood['id']

    resp = TEST_CLIENT.get(f'{ep.NEIGHBORHOODS_EP}/{new_neighborhood["id"]}')
    assert resp.status_code == OK
    assert resp.get_json()['name'] == new_neighborhood['name']


def test_post_neighborhood_missing_optional_name(new_neighborhood):
    del new_neighborhood['name']
    resp = TEST_CLIENT.post(ep.NEIGHBORHOODS_EP, json=new_neighborhood)
    assert resp.status_code == CREATED

    resp = TEST_CLIENT.get(f'{ep.NEIGHBORHOODS_EP}/{new_neighborhood["id"]}')
    assert resp.get_json()['name'] == 'Unnamed Neighborhood'


def test_post_neighborhood_already_exists(new_neighborhood,
                                          existing_neighborhood):
    new_neighborhood['id'] = existing_neighborhood['id']
    count_before = len(
        TEST_CLIENT.get(ep.NEIGHBORHOODS_EP).get_json()[ep.NEIGHBORHOODS_RESP])

    resp = TEST_CLIENT.post(ep.NEIGHBORHOODS_EP, json=new_neighborhood)
    assert resp.status_code == CONFLICT

    count_after = len(
        TEST_CLIENT.get(ep.NEIGHBORHOODS_EP).get_json()[ep.NEIGHBORHOODS_RESP])
    assert count_after == count_before


def _get_neighborhood(n_id):
    resp = TEST_CLIENT.get(f'{ep.NEIGHBORHOODS_EP}/{n_id}')
    assert resp.status_code == OK
    return resp.get_json()


def test_patch_neighborhood_name(existing_neighborhood):
    n_id = existing_neighborhood['id']
    resp = TEST_CLIENT.patch(f'{ep.NEIGHBORHOODS_EP}/{n_id}',
                             json={'name': 'Updated Village'})
    assert resp.status_code == OK
    data = resp.get_json()['Neighborhood']
    assert data['name'] == 'Updated Village'
    assert data['state_id'] == existing_neighborhood['state_id']

    persisted = _get_neighborhood(n_id)
    assert persisted['name'] == 'Updated Village'
    assert persisted['state_id'] == existing_neighborhood['state_id']


def test_patch_neighborhood_state(existing_neighborhood, other_state_id):
    n_id = existing_neighborhood['id']
    resp = TEST_CLIENT.patch(f'{ep.NEIGHBORHOODS_EP}/{n_id}',
                             json={'state_id': other_state_id})
    assert resp.status_code == OK
    assert resp.get_json()['Neighborhood']['state_id'] == other_state_id

    persisted = _get_neighborhood(n_id)
    assert persisted['state_id'] == other_state_id
    assert persisted['name'] == existing_neighborhood['name']


def test_patch_neighborhood_name_and_state(existing_neighborhood,
                                           other_state_id):
    n_id = existing_neighborhood['id']
    changes = {'name': 'Phoenix', 'state_id': other_state_id}
    resp = TEST_CLIENT.patch(f'{ep.NEIGHBORHOODS_EP}/{n_id}', json=changes)
    assert resp.status_code == OK

    persisted = _get_neighborhood(n_id)
    assert persisted['name'] == 'Phoenix'
    assert persisted['state_id'] == other_state_id


@pytest.mark.parametrize('changes', [
    {'state_id': 'BAD_FORMAT'},
    {'state_id': 'ZZ'},  # valid format, nonexistent state
])
def test_patch_neighborhood_invalid_data(changes, existing_neighborhood):
    n_id = existing_neighborhood['id']
    resp = TEST_CLIENT.patch(f'{ep.NEIGHBORHOODS_EP}/{n_id}', json=changes)
    assert resp.status_code == BAD_REQUEST
    assert _get_neighborhood(n_id) == existing_neighborhood


def test_patch_neighborhood_not_found():
    resp = TEST_CLIENT.patch(f'{ep.NEIGHBORHOODS_EP}/missing-neighborhood-id-1234',
                             json={'name': 'Ghost Town'})
    assert resp.status_code == NOT_FOUND


def test_patch_neighborhood_empty_payload(existing_neighborhood, mock_neighborhood_db):
    original_state = mock_neighborhood_db[existing_neighborhood['id']].copy()

    resp = TEST_CLIENT.patch(f"{ep.NEIGHBORHOODS_EP}/{existing_neighborhood['id']}", json={})
    assert resp.status_code == BAD_REQUEST
    assert mock_neighborhood_db[existing_neighborhood['id']] == original_state


def test_delete_neighborhood_success(existing_neighborhood):
    n_id = existing_neighborhood['id']
    resp = TEST_CLIENT.delete(f'{ep.NEIGHBORHOODS_EP}/{n_id}')
    assert resp.status_code == NO_CONTENT

    resp = TEST_CLIENT.get(f'{ep.NEIGHBORHOODS_EP}/{n_id}')
    assert resp.status_code == NOT_FOUND


def test_delete_neighborhood_not_found(existing_neighborhood):
    count_before = len(
        TEST_CLIENT.get(ep.NEIGHBORHOODS_EP).get_json()[ep.NEIGHBORHOODS_RESP])

    resp = TEST_CLIENT.delete(f'{ep.NEIGHBORHOODS_EP}/missing-neighborhood-id-1234')
    assert resp.status_code == NOT_FOUND

    count_after = len(
        TEST_CLIENT.get(ep.NEIGHBORHOODS_EP).get_json()[ep.NEIGHBORHOODS_RESP])
    assert count_after == count_before


def test_get_neighborhood_properties(existing_neighborhood):
    n_id = existing_neighborhood['id']
    prop = {**NEW_PROPERTY, 'neighborhood_id': n_id}
    resp = TEST_CLIENT.post(ep.PROPERTIES_EP, json=prop)
    assert resp.status_code == CREATED

    resp = TEST_CLIENT.get(f'{ep.NEIGHBORHOODS_EP}/{n_id}/properties')
    assert resp.status_code == OK
    properties = resp.get_json()[ep.PROPERTIES_RESP]
    assert prop['id'] in [p['id'] for p in properties]
    assert all(p['neighborhood_id'] == n_id for p in properties)


def test_get_neighborhood_properties_missing_neighborhood():
    resp = TEST_CLIENT.get(f'{ep.NEIGHBORHOODS_EP}/missing-id/properties')
    assert resp.status_code == NOT_FOUND


def test_get_neighborhood_properties_empty(new_neighborhood):
    resp = TEST_CLIENT.post(ep.NEIGHBORHOODS_EP, json=new_neighborhood)
    assert resp.status_code == CREATED

    resp = TEST_CLIENT.get(
        f'{ep.NEIGHBORHOODS_EP}/{new_neighborhood["id"]}/properties')
    assert resp.status_code == OK
    assert resp.get_json()[ep.PROPERTIES_RESP] == []


def test_get_properties():
    resp = TEST_CLIENT.get(ep.PROPERTIES_EP)
    assert resp.status_code == OK
    resp_json = resp.get_json()
    assert ep.PROPERTIES_RESP in resp_json
    properties = resp_json[ep.PROPERTIES_RESP]
    assert isinstance(properties, list)
    assert len(properties) > 0
    assert [prop['id'] for prop in properties] == sorted(
        prop['id'] for prop in properties
    )
    for prop in properties:
        assert 'id' in prop
        assert 'address' in prop
        assert 'neighborhood_id' in prop


def test_get_properties_supports_sorting_and_pagination():
    resp = TEST_CLIENT.get(
        f'{ep.PROPERTIES_EP}?limit=2&offset=1&sort_by=price&sort_order=desc'
    )

    assert resp.status_code == OK
    properties = resp.get_json()[ep.PROPERTIES_RESP]
    assert [prop['id'] for prop in properties] == ['prop-004', 'prop-001']


@pytest.mark.parametrize(
    'query_string',
    [
        'limit=0',
        'limit=101',
        'limit=1.5',
        'offset=-1',
        'offset=1.5',
        'sort_by=unknown',
        'sort_order=sideways',
    ],
)
def test_get_properties_rejects_invalid_pagination(query_string):
    resp = TEST_CLIENT.get(f'{ep.PROPERTIES_EP}?{query_string}')
    assert resp.status_code == BAD_REQUEST


def test_empty_properties_stay_empty_through_api_operations():
    dbf.clear_properties()

    assert TEST_CLIENT.get(ep.PROPERTIES_EP).status_code == OK
    assert TEST_CLIENT.get(
        f'{ep.PROPERTIES_EP}/search?min_price=0'
    ).status_code == OK
    assert TEST_CLIENT.get(
        f'{ep.PROPERTIES_EP}/prop-001'
    ).status_code == NOT_FOUND
    assert TEST_CLIENT.patch(
        f'{ep.PROPERTIES_EP}/prop-001', json={'price': 100}
    ).status_code == NOT_FOUND
    assert TEST_CLIENT.delete(
        f'{ep.PROPERTIES_EP}/prop-001'
    ).status_code == NOT_FOUND

    assert dbc.read(pqry.PROPERTIES_COLLECTION) == []


def test_search_properties_by_price():
    resp = TEST_CLIENT.get(
        f"{ep.PROPERTIES_EP}/search?min_price=1350000&max_price=1850000"
    )
    assert resp.status_code == OK
    properties = resp.get_json()[ep.PROPERTIES_RESP]
    assert {prop['id'] for prop in properties} == {'prop-001', 'prop-003'}


def test_search_properties_by_bedrooms():
    resp = TEST_CLIENT.get(
        f"{ep.PROPERTIES_EP}/search?min_bedrooms=3&max_bedrooms=3"
    )
    assert resp.status_code == OK
    properties = resp.get_json()[ep.PROPERTIES_RESP]
    assert {prop['id'] for prop in properties} == {'prop-002', 'prop-004'}


def test_search_properties_by_bathrooms():
    resp = TEST_CLIENT.get(
        f"{ep.PROPERTIES_EP}/search?min_bathrooms=2&max_bathrooms=2"
    )
    assert resp.status_code == OK
    properties = resp.get_json()[ep.PROPERTIES_RESP]
    assert {prop['id'] for prop in properties} == {
        'prop-001', 'prop-002', 'prop-003', 'prop-004'
    }


def test_search_properties_combines_filters():
    resp = TEST_CLIENT.get(
        f"{ep.PROPERTIES_EP}/search?min_price=1350000&max_price=2000000"
        "&min_bedrooms=3&max_bathrooms=2"
    )

    assert resp.status_code == OK
    properties = resp.get_json()[ep.PROPERTIES_RESP]
    assert {prop['id'] for prop in properties} == {'prop-004'}


def test_search_properties_combines_filters_with_pagination():
    resp = TEST_CLIENT.get(
        f'{ep.PROPERTIES_EP}/search?min_bedrooms=2&limit=1&offset=1'
        '&sort_by=price&sort_order=asc'
    )

    assert resp.status_code == OK
    properties = resp.get_json()[ep.PROPERTIES_RESP]
    assert [prop['id'] for prop in properties] == ['prop-003']


def test_search_properties_by_geographic_distance():
    resp = TEST_CLIENT.get(
        f"{ep.PROPERTIES_EP}/search?latitude=40.7358&longitude=-74.0068"
        "&max_distance_km=5"
    )

    assert resp.status_code == OK
    properties = resp.get_json()[ep.PROPERTIES_RESP]
    assert {prop['id'] for prop in properties} == {'prop-001', 'prop-003'}


def test_search_properties_paginates_after_geographic_filtering():
    resp = TEST_CLIENT.get(
        f'{ep.PROPERTIES_EP}/search?latitude=40.7358&longitude=-74.0068'
        '&max_distance_km=5&limit=1&offset=1&sort_by=price'
        '&sort_order=asc'
    )

    assert resp.status_code == OK
    properties = resp.get_json()[ep.PROPERTIES_RESP]
    assert [prop['id'] for prop in properties] == ['prop-001']


@pytest.mark.parametrize(
    "query_string",
    [
        "",
        "min_price=invalid",
        "min_price=nan",
        "max_price=inf",
        "max_price=-1",
        "min_price=2000000&max_price=1000000",
    ],
)
def test_search_properties_rejects_invalid_price_ranges(query_string):
    resp = TEST_CLIENT.get(f"{ep.PROPERTIES_EP}/search?{query_string}")
    assert resp.status_code == BAD_REQUEST


@pytest.mark.parametrize(
    "query_string",
    [
        "latitude=40.7",
        "latitude=91&longitude=-74&max_distance_km=5",
        "latitude=40.7&longitude=181&max_distance_km=5",
        "latitude=40.7&longitude=-74&max_distance_km=-1",
        "latitude=nan&longitude=-74&max_distance_km=5",
        "latitude=40.7&longitude=-74&max_distance_km=inf",
    ],
)
def test_search_properties_rejects_invalid_distance_filters(query_string):
    resp = TEST_CLIENT.get(f"{ep.PROPERTIES_EP}/search?{query_string}")
    assert resp.status_code == BAD_REQUEST


@pytest.mark.parametrize(
    'query_string',
    [
        'min_price=1&limit=0',
        'min_price=1&offset=-1',
        'min_price=1&sort_by=unknown',
        'min_price=1&sort_order=sideways',
    ],
)
def test_search_properties_rejects_invalid_pagination(query_string):
    resp = TEST_CLIENT.get(f'{ep.PROPERTIES_EP}/search?{query_string}')
    assert resp.status_code == BAD_REQUEST


NEW_PROPERTY = {
    'id': 'prop-api-test',
    'address': '1 Test Street, Test City, NY',
    'neighborhood_id': '73a1b2c3-d4e5-6f7a-8b9c-0123456789ab',
    'price': 250000,
    'bedrooms': 3,
    'bathrooms': 2,
    'latitude': 40.7128,
    'longitude': -74.0060,
}


def test_post_property():
    resp = TEST_CLIENT.post(ep.PROPERTIES_EP, json=NEW_PROPERTY)

    assert resp.status_code == CREATED
    property_record = resp.get_json()[ep.PROPERTY_RESP]
    assert property_record['id'] == NEW_PROPERTY['id']
    assert property_record['address'] == NEW_PROPERTY['address']
    assert property_record['neighborhood_id'] == NEW_PROPERTY['neighborhood_id']


def test_post_property_already_exists():
    resp = TEST_CLIENT.post(ep.PROPERTIES_EP,
                            json={**NEW_PROPERTY, 'id': 'prop-001'})
    assert resp.status_code == CONFLICT


def test_post_property_unknown_neighborhood():
    resp = TEST_CLIENT.post(
        ep.PROPERTIES_EP,
        json={**NEW_PROPERTY, 'neighborhood_id': 'missing-neighborhood'},
    )
    assert resp.status_code == BAD_REQUEST


def test_post_property_missing_field():
    incomplete_property = {
        key: value for key, value in NEW_PROPERTY.items() if key != 'price'
    }
    resp = TEST_CLIENT.post(ep.PROPERTIES_EP, json=incomplete_property)
    assert resp.status_code == BAD_REQUEST


def test_post_property_unknown_field():
    resp = TEST_CLIENT.post(
        ep.PROPERTIES_EP, json={**NEW_PROPERTY, 'unexpected': 'value'}
    )
    assert resp.status_code == BAD_REQUEST


def test_post_property_invalid_field_type():
    resp = TEST_CLIENT.post(
        ep.PROPERTIES_EP, json={**NEW_PROPERTY, 'price': 'not-a-number'}
    )
    assert resp.status_code == BAD_REQUEST


def test_property_swagger_uses_separate_schemas():
    swagger = TEST_CLIENT.get('/swagger.json').get_json()
    definitions = swagger['definitions']
    properties = swagger['paths'][ep.PROPERTIES_EP]
    property_by_id = swagger['paths'][f'{ep.PROPERTIES_EP}/{{property_id}}']
    property_search = swagger['paths'][f'{ep.PROPERTIES_EP}/search']
    neighborhood_properties = swagger['paths'][
        f'{ep.NEIGHBORHOODS_EP}/{{neighborhood_id}}/properties'
    ]

    assert properties['post']['parameters'][0]['schema']['$ref'] == (
        '#/definitions/PropertyInput'
    )
    assert properties['get']['responses']['200']['schema']['$ref'] == (
        '#/definitions/Properties'
    )
    assert properties['post']['responses']['201']['schema']['$ref'] == (
        '#/definitions/PropertyResponse'
    )
    assert property_search['get']['responses']['200']['schema']['$ref'] == (
        '#/definitions/Properties'
    )
    assert neighborhood_properties['get']['responses']['200']['schema'][
        '$ref'
    ] == '#/definitions/Properties'
    assert property_by_id['get']['responses']['200']['schema']['$ref'] == (
        '#/definitions/PropertyResponse'
    )
    assert property_by_id['patch']['parameters'][0]['schema']['$ref'] == (
        '#/definitions/PropertyUpdate'
    )
    assert property_by_id['patch']['responses']['200']['schema']['$ref'] == (
        '#/definitions/PropertyResponse'
    )
    assert 'id' not in definitions['PropertyUpdate']['properties']
    assert definitions['PropertyUpdate']['additionalProperties'] is False
    assert definitions['PropertyInput']['additionalProperties'] is False

    list_params = {
        parameter['name']: parameter
        for parameter in properties['get']['parameters']
        if parameter['in'] == 'query'
    }
    search_params = {
        parameter['name']: parameter
        for parameter in property_search['get']['parameters']
        if parameter['in'] == 'query'
    }
    assert {'limit', 'offset', 'sort_by', 'sort_order'} <= list_params.keys()
    assert {'limit', 'offset', 'sort_by', 'sort_order'} <= search_params.keys()
    assert properties['get']['responses']['400']['description']
    assert list_params['limit']['default'] == 20
    assert list_params['offset']['default'] == 0
    assert list_params['sort_by']['default'] == 'id'
    assert list_params['sort_order']['default'] == 'asc'


def test_property_swagger_responses_match_real_envelopes():
    swagger = TEST_CLIENT.get('/swagger.json').get_json()
    definitions = swagger['definitions']
    responses = [
        ('/properties', 'get', TEST_CLIENT.get('/properties')),
        ('/properties', 'post', TEST_CLIENT.post(
            '/properties', json=NEW_PROPERTY
        )),
        ('/properties/search', 'get', TEST_CLIENT.get(
            '/properties/search?min_price=0'
        )),
        ('/properties/{property_id}', 'get', TEST_CLIENT.get(
            '/properties/prop-001'
        )),
        ('/properties/{property_id}', 'patch', TEST_CLIENT.patch(
            '/properties/prop-001', json={'price': 1900000}
        )),
        ('/neighborhoods/{neighborhood_id}/properties', 'get',
         TEST_CLIENT.get(
             '/neighborhoods/73a1b2c3-d4e5-6f7a-8b9c-0123456789ab/'
             'properties'
         )),
    ]

    for path, method, response in responses:
        assert response.status_code in (OK, CREATED)
        operation = swagger['paths'][path][method]
        status = str(response.status_code)
        schema = operation['responses'][status]['schema']
        model_name = schema['$ref'].rsplit('/', 1)[-1]
        model = definitions[model_name]
        body = response.get_json()

        assert set(body) == set(model['properties'])
        for key, value in body.items():
            field_schema = model['properties'][key]
            if isinstance(value, list):
                item_model = definitions[
                    field_schema['items']['$ref'].rsplit('/', 1)[-1]
                ]
                assert all(
                    set(item) == set(item_model['properties'])
                    for item in value
                )
            else:
                item_model = definitions[
                    field_schema['$ref'].rsplit('/', 1)[-1]
                ]
                assert set(value) == set(item_model['properties'])


@patch('properties.query.is_db_up', return_value=False, autospec=True)
def test_post_property_db_unavailable(mock_is_db_up):
    resp = TEST_CLIENT.post(ep.PROPERTIES_EP, json=NEW_PROPERTY)
    assert resp.status_code == SERVICE_UNAVAILABLE


def test_get_property_by_id():
    resp = TEST_CLIENT.get(f"{ep.PROPERTIES_EP}/prop-001")
    assert resp.status_code == OK
    resp_json = resp.get_json()[ep.PROPERTY_RESP]
    assert resp_json['id'] == 'prop-001'
    assert 'address' in resp_json


def test_get_missing_property_by_id():
    resp = TEST_CLIENT.get(f"{ep.PROPERTIES_EP}/missing-prop")
    assert resp.status_code == NOT_FOUND


def test_patch_property():
    resp = TEST_CLIENT.patch(
        f"{ep.PROPERTIES_EP}/prop-001", json={"price": 1900000}
    )

    assert resp.status_code == OK
    property_record = resp.get_json()[ep.PROPERTY_RESP]
    assert property_record['id'] == 'prop-001'
    assert property_record['price'] == 1900000
    assert property_record['address'] == '125 Perry Street, New York, NY'


def test_patch_property_invalid_data():
    resp = TEST_CLIENT.patch(
        f"{ep.PROPERTIES_EP}/prop-001", json={"price": -1}
    )
    assert resp.status_code == BAD_REQUEST


def test_patch_property_unknown_neighborhood():
    resp = TEST_CLIENT.patch(
        f"{ep.PROPERTIES_EP}/prop-001",
        json={"neighborhood_id": "missing-neighborhood"},
    )
    assert resp.status_code == BAD_REQUEST


def test_patch_property_empty_changes():
    resp = TEST_CLIENT.patch(f"{ep.PROPERTIES_EP}/prop-001", json={})
    assert resp.status_code == BAD_REQUEST


def test_patch_property_unknown_field():
    resp = TEST_CLIENT.patch(
        f"{ep.PROPERTIES_EP}/prop-001", json={"id": "changed-id"}
    )
    assert resp.status_code == BAD_REQUEST


def test_patch_missing_property():
    resp = TEST_CLIENT.patch(
        f"{ep.PROPERTIES_EP}/missing-property", json={"price": 100}
    )
    assert resp.status_code == NOT_FOUND


@patch('properties.query.is_db_up', return_value=False, autospec=True)
def test_patch_property_db_unavailable(mock_is_db_up):
    resp = TEST_CLIENT.patch(
        f"{ep.PROPERTIES_EP}/prop-001", json={"price": 100}
    )
    assert resp.status_code == SERVICE_UNAVAILABLE


def test_delete_property():
    resp = TEST_CLIENT.delete(f"{ep.PROPERTIES_EP}/prop-001")

    assert resp.status_code == NO_CONTENT


def test_delete_missing_property():
    resp = TEST_CLIENT.delete(f"{ep.PROPERTIES_EP}/missing-property")
    assert resp.status_code == NOT_FOUND


@patch('properties.query.is_db_up', return_value=False, autospec=True)
def test_delete_property_db_unavailable(mock_is_db_up):
    resp = TEST_CLIENT.delete(f"{ep.PROPERTIES_EP}/prop-001")
    assert resp.status_code == SERVICE_UNAVAILABLE


@patch('regions.query.is_db_up', return_value=False, autospec=True)
def test_get_regions_db_unavailable(mock_is_db_up):
    resp = TEST_CLIENT.get(ep.REGIONS_EP)
    assert resp.status_code == SERVICE_UNAVAILABLE


@patch('properties.query.is_db_up', return_value=False, autospec=True)
def test_get_properties_db_unavailable(mock_is_db_up):
    resp = TEST_CLIENT.get(ep.PROPERTIES_EP)
    assert resp.status_code == SERVICE_UNAVAILABLE


@patch('properties.query.is_db_up', return_value=False, autospec=True)
def test_search_properties_db_unavailable(mock_is_db_up):
    resp = TEST_CLIENT.get(f"{ep.PROPERTIES_EP}/search?min_price=100")
    assert resp.status_code == SERVICE_UNAVAILABLE


@patch('properties.query.is_db_up', return_value=False, autospec=True)
def test_get_property_by_id_db_unavailable(mock_is_db_up):
    resp = TEST_CLIENT.get(f"{ep.PROPERTIES_EP}/prop-001")
    assert resp.status_code == SERVICE_UNAVAILABLE


@patch('neighborhoods.query.dbc.is_db_up', return_value=False, autospec=True)
def test_get_neighborhoods_db_unavailable(mock_is_db_up):
    resp = TEST_CLIENT.get(ep.NEIGHBORHOODS_EP)
    assert resp.status_code == SERVICE_UNAVAILABLE


@patch('neighborhoods.query.dbc.is_db_up', return_value=False, autospec=True)
def test_get_neighborhood_by_id_db_unavailable(mock_is_db_up):
    dummy_id = "11111111-1111-1111-1111-111111111111"
    resp = TEST_CLIENT.get(f"{ep.NEIGHBORHOODS_EP}/{dummy_id}")
    assert resp.status_code == SERVICE_UNAVAILABLE


@patch('neighborhoods.query.dbc.is_db_up', return_value=False, autospec=True)
def test_post_neighborhood_db_unavailable(mock_is_db_up, new_neighborhood):
    resp = TEST_CLIENT.post(ep.NEIGHBORHOODS_EP, json=new_neighborhood)
    assert resp.status_code == SERVICE_UNAVAILABLE


@patch('neighborhoods.query.dbc.is_db_up', return_value=False, autospec=True)
def test_patch_neighborhood_db_unavailable(mock_is_db_up, existing_neighborhood):
    changes = {"name": "Doesn't Matter"}
    resp = TEST_CLIENT.patch(f"{ep.NEIGHBORHOODS_EP}/{existing_neighborhood['id']}", json=changes)
    assert resp.status_code == SERVICE_UNAVAILABLE


@patch('neighborhoods.query.dbc.is_db_up', return_value=False, autospec=True)
def test_delete_neighborhood_db_unavailable(mock_is_db_up, existing_neighborhood):
    resp = TEST_CLIENT.delete(f"{ep.NEIGHBORHOODS_EP}/{existing_neighborhood['id']}")  
    assert resp.status_code == SERVICE_UNAVAILABLE


@patch('neighborhoods.query.dbc.is_db_up', return_value=False, autospec=True)
def test_get_neighborhood_properties_db_unavailable(mock_is_db_up, existing_neighborhood):
    resp = TEST_CLIENT.get(f'{ep.NEIGHBORHOODS_EP}/{existing_neighborhood["id"]}/properties')
    assert resp.status_code == SERVICE_UNAVAILABLE


def test_get_state_neighborhoods(mock_neighborhood_db, mock_states_db):
    resp = TEST_CLIENT.get(f'{ep.STATES_EP}/AL/neighborhoods')
    assert resp.status_code == OK
    neighborhoods = resp.get_json()[ep.NEIGHBORHOODS_RESP]
    assert len(neighborhoods) == 2
    for neighborhood in neighborhoods:
        assert neighborhood['state_id'] == 'AL'


def test_get_state_neighborhoods_missing_state(mock_neighborhood_db, mock_states_db):
    resp = TEST_CLIENT.get(f'{ep.STATES_EP}/ZZ/neighborhoods')
    assert resp.status_code == NOT_FOUND


def test_get_state_neighborhoods_empty(mock_neighborhood_db, mock_states_db):
    resp = TEST_CLIENT.get(f'{ep.STATES_EP}/AK/neighborhoods')
    assert resp.status_code == OK
    assert resp.get_json()[ep.NEIGHBORHOODS_RESP] == []


def test_get_state_neighborhoods_only_that_state(mock_neighborhood_db, mock_states_db):
    mock_neighborhood_db['99999999-aaaa-bbbb-cccc-dddddddddddd'] = {
        'name': 'Other State Neighborhood',
        'state_id': 'AK',
    }
    resp = TEST_CLIENT.get(f'{ep.STATES_EP}/AL/neighborhoods')
    names = [n['name'] for n in resp.get_json()[ep.NEIGHBORHOODS_RESP]]
    assert sorted(names) == ['Greenwich Village', 'Test Neighborhood']


def test_get_state_neighborhoods_includes_new_neighborhood(
        new_neighborhood, mock_neighborhood_db, mock_states_db):
    resp = TEST_CLIENT.post(ep.NEIGHBORHOODS_EP, json=new_neighborhood)
    assert resp.status_code == CREATED
    resp = TEST_CLIENT.get(f'{ep.STATES_EP}/AL/neighborhoods')
    ids = [n['id'] for n in resp.get_json()[ep.NEIGHBORHOODS_RESP]]
    assert new_neighborhood['id'] in ids


@patch('states.query.is_db_up', return_value=False, autospec=True)
def test_get_state_neighborhoods_db_unavailable(mock_is_db_up):
    resp = TEST_CLIENT.get(f'{ep.STATES_EP}/AL/neighborhoods')
    assert resp.status_code == SERVICE_UNAVAILABLE


STATE_SWAGGER_RESPONSES = [
    ('/states', 'get', '200', 'States', ep.STATES_RESP),
    ('/states', 'post', '201', 'StateResponse', ep.STATE_RESP),
    ('/states/{state_id}', 'get', '200', 'StateResponse', ep.STATE_RESP),
    ('/states/{state_id}', 'patch', '200', 'StateResponse', ep.STATE_RESP),
    ('/states/{state_id}/neighborhoods', 'get', '200', 'StateNeighborhoods',
     ep.NEIGHBORHOODS_RESP),
]


@pytest.mark.parametrize('path, method, status, model, key',
                         STATE_SWAGGER_RESPONSES)
def test_state_swagger_response_is_wrapped(path, method, status, model, key):
    swagger = TEST_CLIENT.get('/swagger.json').get_json()
    response = swagger['paths'][path][method]['responses'][status]
    assert response['schema']['$ref'] == f'#/definitions/{model}'
    assert key in swagger['definitions'][model]['properties']


def test_state_swagger_matches_real_responses():
    swagger = TEST_CLIENT.get('/swagger.json').get_json()
    definitions = swagger['definitions']
    one = TEST_CLIENT.get(f'{ep.STATES_EP}/AL').get_json()
    assert set(one) == set(definitions['StateResponse']['properties'])
    many = TEST_CLIENT.get(ep.STATES_EP).get_json()
    assert set(many) == set(definitions['States']['properties'])


def test_post_state_with_coordinates(new_state):
    new_state.update({'latitude': 40.7128, 'longitude': -74.006})
    resp = TEST_CLIENT.post(ep.STATES_EP, json=new_state)
    assert resp.status_code == CREATED
    state = resp.get_json()[ep.STATE_RESP]
    assert state['latitude'] == 40.7128
    assert state['longitude'] == -74.006
    resp = TEST_CLIENT.get(f'{ep.STATES_EP}/{new_state["id"]}')
    assert resp.get_json()[ep.STATE_RESP]['latitude'] == 40.7128


@pytest.mark.parametrize('coordinates', [
    {'latitude': 40.0},
    {'longitude': -74.0},
    {'latitude': 91, 'longitude': -74.0},
    {'latitude': 40.0, 'longitude': -181},
])
def test_post_state_bad_coordinates(new_state, coordinates):
    new_state.update(coordinates)
    resp = TEST_CLIENT.post(ep.STATES_EP, json=new_state)
    assert resp.status_code == BAD_REQUEST


def test_patch_state_coordinates():
    resp = TEST_CLIENT.patch(f'{ep.STATES_EP}/AL',
                             json={'latitude': 33.5, 'longitude': -86.8})
    assert resp.status_code == OK
    state = resp.get_json()[ep.STATE_RESP]
    assert state['latitude'] == 33.5
    assert state['longitude'] == -86.8
    resp = TEST_CLIENT.get(f'{ep.STATES_EP}/AL')
    assert resp.get_json()[ep.STATE_RESP]['longitude'] == -86.8


@pytest.mark.parametrize('changes', [
    {'latitude': 100},
    {'longitude': 200},
    {'latitude': 'north'},
])
def test_patch_state_bad_coordinates(changes):
    resp = TEST_CLIENT.patch(f'{ep.STATES_EP}/AL', json=changes)
    assert resp.status_code == BAD_REQUEST
    resp = TEST_CLIENT.get(f'{ep.STATES_EP}/AL')
    assert resp.get_json()[ep.STATE_RESP]['latitude'] == 32.318231


@pytest.mark.parametrize('field', ['name', 'capital'])
def test_post_state_empty_text(new_state, field):
    new_state[field] = ''
    resp = TEST_CLIENT.post(ep.STATES_EP, json=new_state)
    assert resp.status_code == BAD_REQUEST


@pytest.mark.parametrize('field', ['name', 'capital'])
def test_patch_state_empty_text(field):
    resp = TEST_CLIENT.patch(f'{ep.STATES_EP}/AL', json={field: '   '})
    assert resp.status_code == BAD_REQUEST


@pytest.mark.parametrize('area', [0, -5])
def test_post_state_bad_area(new_state, area):
    new_state['area_sq_miles'] = area
    resp = TEST_CLIENT.post(ep.STATES_EP, json=new_state)
    assert resp.status_code == BAD_REQUEST


@pytest.mark.parametrize('area', [0, -5])
def test_patch_state_bad_area(area):
    resp = TEST_CLIENT.patch(f'{ep.STATES_EP}/AL',
                             json={'area_sq_miles': area})
    assert resp.status_code == BAD_REQUEST
