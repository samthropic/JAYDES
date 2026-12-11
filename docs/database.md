# Database schema and local setup

Application data belongs in MongoDB database `seDB`. All MongoDB access goes through `data/db_connect.py`. `states.query`, `regions.query`,`neighborhoods.query`, and `properties.query` read, create, update, and delete documents in their respective collections without auto-seeding. Sample records for tests live in `data/db_fixture.py`.

## Collections

One collection per resource. State and region ids are 2-letter codes. Neighborhood and property ids are non-empty strings. A parent field stores the parent's `id`.

### `states`

Stored in the `states` collection. State query operations do not insert sample records when the collection is empty. `STATE_TEST_DATA` in `data/db_fixture.py` provides sample records for tests (with coordinates attached from `states/raw_data/states.csv`).

| Field | Required | Notes |
|-------|----------|--------|
| `id` | yes | 2-letter code, such as `NY`. This is the abbreviation. There is no separate abbreviation field. |
| `name` | yes | State name |
| `capital` | yes | |
| `population` | yes | Non-negative integer |
| `area_sq_miles` | yes | Number |
| `region_id` | yes | Two-letter id of an existing region, such as `NE`. Required on creation; updates may omit it to keep the current parent, but cannot clear it. |
| `latitude` | no | From `states/raw_data/states.csv` for seeded states. Optional on create/update; both coordinates must be set together. |
| `longitude` | no | From `states/raw_data/states.csv` for seeded states. Optional on create/update; both coordinates must be set together. |

### `regions`

Stored in the `regions` collection. Region query operations do not insert sample records when the collection is empty. `REGION_TEST_DATA` in `data/db_fixture.py` provides sample records for tests. A region is a multi-state area (Northeast, Southeast, Midwest), not a city.

A unique MongoDB index on `regions.id` is ensured before seeding and before
creating a region, including when reads use cached data. Concurrent attempts
to create the same code produce one record; the losing request returns HTTP
409. Codes remain case-sensitive. If existing records contain duplicate ids,
index creation fails and requires those records to be reconciled before new
writes can proceed. Index creation does not remove existing records.

| Field | Required | Notes |
|-------|----------|--------|
| `id` | yes | Two ASCII letters, such as `NE`. Stored on the document and included in each API record. |
| `name` | yes | String containing at least one non-whitespace character |
| `population` | yes | Non-negative integer |
| `description` | yes | |

### `neighborhoods`

Stored in the `neighborhoods` collection. Neighborhood query operations do not insert sample records when the collection is empty. `NEIGHBORHOOD_TEST_DATA` in `data/db_fixture.py` provides sample records for tests.

| Field | Required | Notes |
|-------|----------|-------|
| `id` | yes | 36-character UUID string |
| `name` | yes | Non-empty string |
| `state_id` | yes | 2-letter `id` of an existing state |

### `properties`

Stored in the `properties` collection. Property query operations do not insert
sample records when the collection is empty. `PROPERTY_TEST_DATA` in
`data/db_fixture.py` provides sample records for tests that need them.

| Field | Required | Notes |
|-------|----------|--------|
| `id` | yes | Non-empty string |
| `address` | yes | |
| `neighborhood_id` | yes | `id` of an existing neighborhood |
| `price` | yes | Non-negative number |
| `bedrooms` | yes | Non-negative integer |
| `bathrooms` | yes | Non-negative number |
| `latitude` | yes | Between -90 and 90 |
| `longitude` | yes | Between -180 and 180 |

## Relationships

```
regions 1──* states 1──* neighborhoods 1──* properties
```

- A state's `region_id` must match an existing region `id`. The API uses
  this field to list a region's states at `GET /regions/{region_id}/states`.
- Region deletion is blocked while any state references its `id`. The API
  returns HTTP 409 until those states are reassigned or deleted.
- A neighborhood's `state_id` must match an existing state `id`.
- A property's `neighborhood_id` must match an existing neighborhood `id`.

Current sample ids are `AL`, `AK`, and `AZ` for states, and `NE`, `SE`, and `MW` for regions. New mock records should use those ids until more states are loaded.

## Local development

### Regions-only local server

Start MongoDB on `localhost:27017`, then run this command from the repository
root with the project's Python environment activated.

```powershell
python -m flask --app server.regions_app:create_app run --host 127.0.0.1 --port 8000
```

This entry point selects local MongoDB and stores data in `seDB`. It exposes
`/regions`, `/regions/{region_id}`, and `/regions/{region_id}/states`, with
Swagger UI at `http://127.0.0.1:8000/` and the schema at `/swagger.json`.
Run it in a separate process from the full API server. The full API continues
to use its existing `CLOUD_MONGO` setting.

The nested states endpoint and region deletion guard read the local `states`
collection. Cloud states are not copied to the local database. Region sample
data is not inserted automatically when the local `regions` collection is empty;
create regions via `POST /regions` or load sample data with `data.db_fixture.seed_regions()`.
The server returns HTTP 503 when local MongoDB cannot be reached.

`GET /health` pings local MongoDB without seeding or changing collections.
It returns HTTP 200 with `{"api": "up", "database": "up"}` when MongoDB
responds, or HTTP 503 with `{"api": "up", "database": "down"}` when the
connection fails. This route is included in the local server's Swagger UI.

From the repository root:

```bash
make dev_env
export PYTHONPATH="$(pwd)"
```

`make dev_env` installs `requirements-dev.txt`, including `pymongo`. `PYTHONPATH` must be the repository root so imports such as `data.db_connect` and `states.query` resolve.

MongoDB listens on `localhost:27017`. Leave `CLOUD_MONGO` unset, or set it to `0`. `common.mk` exports `CLOUD_MONGO=0` when tests run. `connect_db()` then uses a local client, and the database name is `seDB`.

`CLOUD_MONGO=1` connects to the team's Atlas cluster (`sf4095@test.3jsm0.mongodb.net`) and requires `MONGO_PASSWD` for that database user. Leave `CLOUD_MONGO` unset for local development and tests.

`is_db_up()` calls `connect_db()` and pings the server. A failed ping makes `states.query.read()` and `regions.query.read()` return `None`, and `GET /states` and `GET /regions` respond with HTTP 503.

`data/cache.py` keeps the latest state, region, neighborhood, and property lists in memory. `read()` uses that copy until `create()`, `update()`, or `delete()` clears it. The test fixture clears the cache when it resets the collections.

## Running tests

From the repository root, after the local setup above:

```bash
make dev_env
export PYTHONPATH="$(pwd)"
make all_tests
```

`make all_tests` lints and runs pytest for `server`, `states`, `neighborhoods`, `regions`, `data`, and `properties`. The `data` tests check that state and region create, update, and delete are stored in `seDB`, and that those writes clear the in-memory cache. `common.mk` sets `CLOUD_MONGO=0` for those runs. GitHub Actions runs the same `make all_tests` target on push and pull request to `main` (`.github/workflows/main.yml`). After tests pass on a push to `main`, the workflow connects to `ssh.pythonanywhere.com` as `samthropic` and runs `rebuild.sh` in `~/JAYDES`. That script pulls `main`, installs `requirements.txt` into the `jaydes` virtualenv, and reloads the web app through the PythonAnywhere API. The deploy needs three repository secrets: `PA_SSH_KEY` (private key whose public key is in `~/.ssh/authorized_keys` on PythonAnywhere), `PA_SSH_PASSPHRASE` (that key's passphrase), and `PA_API_TOKEN` (used for the reload). To redeploy by hand, run `cd ~/JAYDES && ./rebuild.sh` in a PythonAnywhere Bash console.

Test runs use `data/db_fixture.py` (via each package's `conftest.py`) to clear collections, seed the required sample data before a test, and clear them again afterward. Local MongoDB must be running.

## Seeding

Query modules (`states.query`, `regions.query`, `neighborhoods.query`, and
`properties.query`) do not insert sample records when a collection is empty.
All test sample data lives in `data/db_fixture.py` and is loaded explicitly via
`seed_regions()`, `seed_states()`, `seed_neighborhoods()`, `seed_properties()`,
or `seed_all()` / `reset_all()`. There is no separate seed script.

| Collection | Source | What to load |
|------------|--------|--------------|
| `regions` | `REGION_TEST_DATA` in `data/db_fixture.py` | `NE`, `SE`, `MW`, including `name`, `population`, and `description`. The dictionary key becomes `id`. Ensures a unique index on `id`. |
| `states` | `STATE_TEST_DATA` in `data/db_fixture.py` | `AL`, `AK`, `AZ`, including `name`, `capital`, `population`, `area_sq_miles`, and coordinates from `states.csv`. The dictionary key becomes `id`. |
| `states` (coordinates) | `states/raw_data/states.csv` | Columns `Abbrev`, `Latitude`, `Longitude`, `State`. `states.load.load_state_coordinates()` supplies lat/long for matching seed rows in `data/db_fixture.py`. |
| `neighborhoods` | `NEIGHBORHOOD_TEST_DATA` in `data/db_fixture.py` | Five sample neighborhoods; the UUID dictionary key becomes `id`. |
| `properties` | `PROPERTY_TEST_DATA` in `data/db_fixture.py` | Five sample properties; the dictionary key becomes `id`. The referenced `neighborhood_id` values match `NEIGHBORHOOD_TEST_DATA`. |

## PythonAnywhere

Point the web app at `server/wsgi.py`. It defaults `CLOUD_MONGO=1` and loads
the Flask app. Set `MONGO_PASSWD` (and optionally `MONGO_USER` / `MONGO_HOST`)
in the PythonAnywhere environment variables UI. On startup,
`log_mongo_config()` prints a WARNING if the password is missing.
`GET /health` returns `{"api":"up","database":"up|down"}` (503 when down).
