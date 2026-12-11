import pytest

from data.db_fixture import clear_all, reset_all


@pytest.fixture(autouse=True)
def seeded_db():
    """Reset all collections to the sample data around each test."""
    reset_all()
    yield
    clear_all()

@pytest.fixture
def test_state():
    return {
        "state_code": "TS",
        "population": 1000000,
        "capital": "Test Capital",
        "area_sq_miles": 50000,
        "name": "Test State",
        "region_id": "NE",
        "latitude": 40.0,
        "longitude": -74.0,
    }