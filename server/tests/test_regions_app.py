"""Verify the local Regions server through its HTTP entry points."""
from unittest.mock import patch

import mongomock
import pytest
from pymongo.errors import (
    ConfigurationError,
    OperationFailure,
    ServerSelectionTimeoutError,
)

import data.cache as cache
import data.db_connect as dbc
from server.regions_app import create_app


@pytest.fixture(autouse=True)
def seeded_db():
    """Override shared fixtures so local-app tests use isolated storage."""
    yield


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv('CLOUD_MONGO', '1')
    monkeypatch.delenv('MONGO_PASSWD', raising=False)
    mongo = mongomock.MongoClient()
    with patch.object(dbc, 'client', None), \
            patch.object(dbc.pm, 'MongoClient', return_value=mongo) \
            as connect, \
            patch.dict(cache._store, {}, clear=True):
        app = create_app()
        yield app.test_client(), mongo, connect


def test_local_regions_crud(client):
    http, mongo, connect = client
    region = {'id': 'TR', 'name': 'Test Region', 'population': 0,
              'description': 'Local test'}
    assert http.post('/regions', json=region).status_code == 201
    connect.assert_called_once_with(
        serverSelectionTimeoutMS=dbc.SERVER_SELECTION_TIMEOUT_MS)
    assert mongo.seDB.regions.find_one({'id': 'TR'})['name'] == 'Test Region'
    assert http.get('/regions/TR').get_json() == {'Region:': region}
    response = http.patch('/regions/TR', json={'population': 10})
    assert response.status_code == 200
    assert response.get_json()['Region:']['population'] == 10
    assert http.delete('/regions/TR').status_code == 204
    assert http.get('/regions/TR').status_code == 404


def test_local_relationships_and_deletion_guard(client):
    http, mongo, _ = client
    region = {'id': 'NE', 'name': 'Northeast', 'population': 55000000,
              'description': 'Northeastern United States'}
    assert http.post('/regions', json=region).status_code == 201
    mongo.seDB.states.insert_one({'id': 'TS', 'region_id': 'NE'})
    response = http.get('/regions/NE/states')
    assert response.status_code == 200
    assert response.get_json()['States:'][0]['id'] == 'TS'
    assert http.delete('/regions/NE').status_code == 409


def test_regions_and_health_routes_in_swagger(client):
    http, _, _ = client
    response = http.get('/swagger.json')
    assert response.status_code == 200
    assert set(response.get_json()['paths']) == {
        '/regions', '/regions/{region_id}', '/regions/{region_id}/states',
        '/health'}
    assert http.get('/states').status_code == 404
    assert http.get('/properties').status_code == 404


def test_local_database_unavailable(client):
    http, _, _ = client
    with patch('regions.query.is_db_up', return_value=False):
        assert http.get('/regions').status_code == 503


def test_local_health_connects_and_does_not_seed_data(client):
    http, mongo, connect = client
    response = http.get('/health')
    assert response.status_code == 200
    assert response.get_json() == {'api': 'up', 'database': 'up'}
    connect.assert_called_once_with(
        serverSelectionTimeoutMS=dbc.SERVER_SELECTION_TIMEOUT_MS)
    assert mongo.seDB.list_collection_names() == []


@pytest.mark.parametrize('error', [
    ServerSelectionTimeoutError('MongoDB is unavailable'),
    OperationFailure('Authentication failed', code=18),
    ConfigurationError('Invalid configuration'),
])
def test_local_health_reports_database_failure(client, error):
    http, _, _ = client
    with patch.object(dbc, 'connect_db', side_effect=error):
        response = http.get('/health')
    assert response.status_code == 503
    assert response.get_json() == {'api': 'up', 'database': 'down'}


def test_local_health_recovers_after_database_failure(client):
    http, _, _ = client
    with patch.object(dbc, 'connect_db',
                      side_effect=ServerSelectionTimeoutError('Unavailable')):
        assert http.get('/health').status_code == 503
    assert http.get('/health').status_code == 200


def test_local_health_swagger_documents_both_statuses(client):
    http, _, _ = client
    schema = http.get('/swagger.json').get_json()
    responses = schema['paths']['/health']['get']['responses']
    for status in ('200', '503'):
        assert responses[status]['schema'] == {'$ref': '#/definitions/Health'}
    assert set(schema['definitions']['Health']['properties']) == {
        'api', 'database'}
