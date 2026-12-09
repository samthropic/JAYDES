"""Smoke-test behavior through the real Flask resources and query logic."""
from io import BytesIO
import json
from unittest.mock import patch
from urllib.error import HTTPError, URLError

import mongomock
import pytest

import data.cache as cache
import data.db_connect as dbc
from regions.smoke import main, request, run_smoke_test
from server.regions_app import create_app


@pytest.fixture(autouse=True)
def seeded_db(monkeypatch):
    """Keep these tests independent of local MongoDB and shared fixtures."""
    monkeypatch.setenv('CLOUD_MONGO', '0')
    with patch.object(dbc, 'client', mongomock.MongoClient()), \
            patch.dict(cache._store, {}, clear=True):
        yield


@pytest.fixture
def send():
    client = create_app().test_client()

    def send_request(method, path, payload=None):
        response = client.open(path, method=method, json=payload)
        body = response.get_json() if response.data else None
        return response.status_code, body

    return send_request


def test_smoke_is_repeatable_and_removes_its_record(send):
    run_smoke_test(send, 'ZT')
    run_smoke_test(send, 'ZT')
    assert dbc.client.seDB.regions.find_one({'id': 'ZT'}) is None


def test_existing_region_is_preserved(send):
    region = {'id': 'ZT', 'name': 'Existing', 'population': 100,
              'description': 'Keep this record'}
    assert send('POST', '/regions', region)[0] == 201
    with pytest.raises(RuntimeError, match='got 409'):
        run_smoke_test(send, 'ZT')
    assert send('GET', '/regions/ZT')[1] == {'Region:': region}


def test_failed_health_does_not_write():
    with patch('regions.smoke.request', return_value=(
            503, {'api': 'up', 'database': 'down'})) as send:
        assert main([]) == 1
    send.assert_called_once_with('http://127.0.0.1:8000', 'GET', '/health')


def test_failed_update_cleans_up_created_record(send):
    def fail_update(method, path, payload=None):
        if method == 'PATCH':
            return 503, {'message': 'Unavailable'}
        return send(method, path, payload)

    with pytest.raises(RuntimeError, match='got 503'):
        run_smoke_test(fail_update, 'ZT')
    assert dbc.client.seDB.regions.find_one({'id': 'ZT'}) is None


def test_cleanup_preserves_record_when_ownership_changes(send):
    def replace_on_update(method, path, payload=None):
        if method == 'PATCH':
            dbc.client.seDB.regions.update_one(
                {'id': 'ZT'},
                {'$set': {'description': 'Changed by another user'}})
            cache.invalidate('regions')
            return 503, {'message': 'Unavailable'}
        return send(method, path, payload)

    with pytest.raises(RuntimeError):
        run_smoke_test(replace_on_update, 'ZT')
    assert dbc.client.seDB.regions.find_one({'id': 'ZT'}) is not None


def test_cli_uses_selected_server_and_reports_success(send):
    with patch('regions.smoke.request',
               side_effect=lambda url, *args: send(*args)) as request:
        assert main(['--base-url', 'http://localhost:9000',
                     '--region-id', 'ZX']) == 0
    assert all(call.args[0] == 'http://localhost:9000'
               for call in request.call_args_list)


def test_http_transport_sends_json_and_reads_response():
    response = BytesIO(b'{"Region:": {"id": "ZT"}}')
    response.code = 201
    with patch('regions.smoke.urlopen', return_value=response) as open_url:
        status, body = request('http://localhost:8000/', 'POST', '/regions',
                               {'id': 'ZT'})
    assert status == 201
    assert body == {'Region:': {'id': 'ZT'}}
    sent = open_url.call_args.args[0]
    assert sent.full_url == 'http://localhost:8000/regions'
    assert sent.method == 'POST'
    assert json.loads(sent.data) == {'id': 'ZT'}
    assert sent.get_header('Content-type') == 'application/json'
    assert open_url.call_args.kwargs['timeout'] == 10


def test_http_transport_decodes_error_response():
    error = HTTPError('http://localhost/regions', 409, 'Conflict', {},
                      BytesIO(b'{"message": "Already exists"}'))
    with patch('regions.smoke.urlopen', side_effect=error):
        assert request('http://localhost', 'POST', '/regions') == (
            409, {'message': 'Already exists'})


def test_connection_failure_returns_nonzero_exit_code():
    with patch('regions.smoke.urlopen', side_effect=URLError('Refused')):
        assert main([]) == 1
