# JAYDES

JAYDES is a real estate REST API for managing regions, states, neighborhoods,
and properties. It uses Python, Flask, Flask-RESTX, and MongoDB to store data,
validate relationships, and provide interactive Swagger documentation.

## Features

- Create, list, retrieve, update, and delete geographic resources and properties.
- Navigate the hierarchy `Region -> State -> Neighborhood -> Property` through
  nested endpoints.
- Search properties by price, bedroom count, and bathroom count.
- Validate parent IDs and protect regions and states that still have children
  from deletion.
- Enforce unique region IDs in MongoDB and invalidate cached lists after writes.
- Check database health with `/health` and collection counts with `/stats`.
- Run a separate local server for the Regions API.

## Local setup

Run commands from the repository root. Install Python and MongoDB Community
Server first, and start MongoDB on `localhost:27017`. GitHub Actions uses
Python 3.13. The application stores its collections in the `seDB` database.

### Windows PowerShell

Create a virtual environment and install development dependencies. These
commands use the environment's Python directly, so activation is optional.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

Start the full API with local MongoDB.

```powershell
$env:CLOUD_MONGO = "0"
.\.venv\Scripts\python.exe -m flask --app server.endpoints run --host 127.0.0.1 --port 8000
```

### Bash

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
export CLOUD_MONGO=0
python -m flask --app server.endpoints run --host 127.0.0.1 --port 8000
```

The database helper also selects local MongoDB when `CLOUD_MONGO` is unset.
It connects lazily on the first database request. Region, state, and neighborhood
sample records are inserted when their collections are empty. Property demo
data is loaded by test fixtures, while API operations use stored property data.

## Regions-only local server

Use this entry point to expose region CRUD, the region-to-states lookup, and
the database health check in a separate local process.

```powershell
.\.venv\Scripts\python.exe -m flask --app server.regions_app:create_app run --host 127.0.0.1 --port 8000
```

In an activated Bash environment, use `python` in place of
`.\.venv\Scripts\python.exe`. This entry point selects local MongoDB even if
`CLOUD_MONGO` was previously set to `1`. Region-state lookups and deletion
checks use the local `states` collection.

Run one server at a time on port 8000, or choose a different port for the second
process. Press Ctrl+C in its terminal to stop a server.

## API usage

With either server running, open the
[Swagger UI](http://127.0.0.1:8000/) to explore and try its available endpoints.
The generated schema is available at
[/swagger.json](http://127.0.0.1:8000/swagger.json).

The Regions API supports the following operations.

- `GET /regions` lists regions under `"Regions:"`.
- `POST /regions` creates a region and returns HTTP 201.
- `GET /regions/{region_id}` retrieves a region under `"Region:"`.
- `PATCH /regions/{region_id}` updates selected fields.
- `DELETE /regions/{region_id}` deletes a region and returns HTTP 204.
- `GET /regions/{region_id}/states` lists its states under `"States:"`.
- `GET /health` reports API and MongoDB availability.

Region IDs contain two ASCII letters and are case-sensitive. Names must contain
a non-whitespace character, and populations must be nonnegative integers.
Duplicate region IDs return HTTP 409. Deleting a region with linked states also
returns 409. An unknown region returns 404, and unavailable MongoDB returns 503.

To create a region from a second PowerShell terminal, run the following.

```powershell
$body = @{
    id = "TR"
    name = "Test Region"
    population = 1000
    description = "A region created through the API"
} | ConvertTo-Json

Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/regions" -ContentType "application/json" -Body $body
Invoke-RestMethod -Uri "http://127.0.0.1:8000/regions/TR"
```

The full server additionally exposes CRUD for `/states`, `/neighborhoods`,
and `/properties`, nested neighborhood and property lookups, `/stats`, and
`/endpoints`. For example, the full server accepts
`GET /properties/search?min_price=100000&max_price=500000&min_bedrooms=2`.
See the [API guide](docs/api-design.md) for endpoint and response details.

## Tests and lint

**Database-backed tests clear and reseed the collections in local `seDB`. Use a
disposable local database without data you need to keep.** Start MongoDB before
running the full suite.

In Bash with GNU Make and the virtual environment activated, run the same checks
as GitHub Actions.

```bash
export PYTHONPATH="$PWD"
make all_tests
```

This target runs Flake8 and pytest for `server`, `common`, `states`,
`neighborhoods`, `regions`, `data`, and `properties`.

To run all of those test directories directly in PowerShell, use the following.

```powershell
$env:CLOUD_MONGO = "0"
.\.venv\Scripts\python.exe -m pytest --import-mode=importlib server/tests common/tests states/tests neighborhoods/tests regions/tests data/tests properties/tests
```

For a focused Regions server check using mocked MongoDB, run the following.

```powershell
.\.venv\Scripts\python.exe -m pytest server/tests/test_regions_app.py -q
```

That focused test file uses `mongomock`, which is included in
`requirements-dev.txt`.

## Regions API smoke test

Start local MongoDB and either API server, then run this command from a second
terminal at the repository root.

```powershell
.\.venv\Scripts\python.exe -m regions.smoke
```

In an activated Python environment, use `python -m regions.smoke`. The script
checks `/health`, creates region `ZT`, reads it, updates its population, reads
the update back, deletes the region, and verifies HTTP 404 afterward. It prints
each successful check and exits with code 0 on success or 1 on failure.

The code must be unused. An existing `ZT` causes HTTP 409 and is preserved.
Choose another unused two-letter code or a different running server as follows.

```powershell
.\.venv\Scripts\python.exe -m regions.smoke --region-id ZX --base-url http://127.0.0.1:8000
```

The script attempts cleanup after a failed check only for a region it confirmed
creating, and checks its unique description marker before cleanup. If cleanup
fails, it prints the region code for investigation. An interrupted process or
lost create response may leave its test record behind. Requests time out after
10 seconds. Run against a development server where temporary writes are allowed.

## Project structure

- `server/` contains Flask resources, Swagger models, and server entry points.
- `regions/`, `states/`, `neighborhoods/`, and `properties/` contain query logic
  and resource tests.
- `data/` contains MongoDB helpers, caching, fixtures, and database tests.
- `common/` contains shared validation helpers.
- `docs/` contains the API guide, database setup, and team planning documents.

## CI and deployment

The [GitHub Actions workflow](.github/workflows/main.yml) runs tests and lint on
pushes and pull requests to `main`. After a successful build on a push to `main`,
it connects to PythonAnywhere over SSH and runs `rebuild.sh` on the server,
which pulls `main`, installs requirements, and reloads the web app. The deploy
uses the `PA_SSH_KEY`, `PA_SSH_PASSPHRASE`, and `PA_API_TOKEN` repository
secrets.
The hosted app loads `server/wsgi.py` and uses the configured Atlas connection.
See the [database guide](docs/database.md) for cloud configuration and deployment
details.
