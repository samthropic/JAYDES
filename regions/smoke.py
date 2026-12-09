"""Run a Regions API smoke test against an already running HTTP server."""
import argparse
from functools import partial
import json
import sys
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from uuid import uuid4


def request(base_url, method, path, payload=None, timeout=10):
    """Return an HTTP status and decoded JSON, including error responses."""
    data = None if payload is None else json.dumps(payload).encode('utf-8')
    headers = {'Accept': 'application/json'}
    if data is not None:
        headers['Content-Type'] = 'application/json'
    req = Request(base_url.rstrip('/') + path, data=data,
                  headers=headers, method=method)
    try:
        response = urlopen(req, timeout=timeout)
    except HTTPError as err:
        response = err
    with response:
        body = response.read()
        return response.code, json.loads(body) if body else None


def expect(status, expected, body):
    """Fail with the server response when its status is unexpected."""
    if status != expected:
        raise RuntimeError(f'Expected HTTP {expected}, got {status}: {body}')


def run_smoke_test(send, region_id):
    """Check health and CRUD, cleaning up only this run's created region."""
    marker = f'Regions smoke test {uuid4()}'
    region = {'id': region_id, 'name': 'Smoke Test Region',
              'population': 1, 'description': marker}
    path = f'/regions/{region_id}'
    created = False
    status, body = send('GET', '/health')
    expect(status, 200, body)
    if body != {'api': 'up', 'database': 'up'}:
        raise RuntimeError(f'Unexpected health response: {body}')
    print('PASS health')

    try:
        status, body = send('POST', '/regions', region)
        created = status == 201
        expect(status, 201, body)
        if body != {'Region:': region}:
            raise RuntimeError(f'Unexpected create response: {body}')
        print(f'PASS create {region_id}')

        status, body = send('GET', path)
        expect(status, 200, body)
        if body != {'Region:': region}:
            raise RuntimeError(f'Unexpected read response: {body}')
        print('PASS read')

        updated = {**region, 'population': 2}
        status, body = send('PATCH', path, {'population': 2})
        expect(status, 200, body)
        if body != {'Region:': updated}:
            raise RuntimeError(f'Unexpected update response: {body}')
        status, body = send('GET', path)
        expect(status, 200, body)
        if body != {'Region:': updated}:
            raise RuntimeError(f'Update was not readable: {body}')
        print('PASS update and read back')

        status, body = send('DELETE', path)
        expect(status, 204, body)
        created = False
        status, body = send('GET', path)
        expect(status, 404, body)
        print('PASS delete and verify missing')
    finally:
        if created:
            try:
                status, body = send('GET', path)
                expect(status, 200, body)
                if body['Region:']['description'] != marker:
                    raise RuntimeError('Region ownership marker changed')
                status, body = send('DELETE', path)
                expect(status, 204, body)
                print(f'Cleaned up {region_id} after failure', file=sys.stderr)
            except (RuntimeError, URLError, ValueError, OSError,
                    KeyError, TypeError) as err:
                print(f'Cleanup failed for {region_id}: {err}',
                      file=sys.stderr)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base-url', default='http://127.0.0.1:8000')
    parser.add_argument('--region-id', default='ZT',
                        help='Unused two-letter region code (default: ZT)')
    args = parser.parse_args(argv)
    if (len(args.region_id) != 2 or not args.region_id.isascii()
            or not args.region_id.isalpha()):
        parser.error('--region-id must contain two ASCII letters')
    try:
        run_smoke_test(partial(request, args.base_url), args.region_id)
    except (RuntimeError, URLError, ValueError, OSError) as err:
        print(f'FAIL: {err}', file=sys.stderr)
        return 1
    print('Regions API smoke test passed')
    return 0


if __name__ == '__main__':
    sys.exit(main())
