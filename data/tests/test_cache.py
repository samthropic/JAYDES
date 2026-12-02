import pytest

import data.cache as cache

TEST_KEY = 'cache-unit-test'


@pytest.fixture(autouse=True)
def clean_key():
    cache.invalidate(TEST_KEY)
    yield
    cache.invalidate(TEST_KEY)


def test_get_missing_key_returns_none():
    assert cache.get(TEST_KEY) is None


def test_put_then_get_returns_value():
    value = [{'id': 'AL', 'name': 'Alabama'}]
    cache.put(TEST_KEY, value)
    assert cache.get(TEST_KEY) == value


def test_put_overwrites_existing_value():
    cache.put(TEST_KEY, [1])
    cache.put(TEST_KEY, [2])
    assert cache.get(TEST_KEY) == [2]


def test_put_stores_a_copy():
    value = [{'id': 'AL', 'name': 'Alabama'}]
    cache.put(TEST_KEY, value)
    value[0]['name'] = 'Changed'
    value.append({'id': 'AK'})
    assert cache.get(TEST_KEY) == [{'id': 'AL', 'name': 'Alabama'}]


def test_get_returns_a_copy():
    cache.put(TEST_KEY, [{'id': 'AL', 'name': 'Alabama'}])
    fetched = cache.get(TEST_KEY)
    fetched[0]['name'] = 'Changed'
    assert cache.get(TEST_KEY)[0]['name'] == 'Alabama'


def test_falsy_value_is_cached():
    cache.put(TEST_KEY, [])
    assert cache.get(TEST_KEY) == []


def test_invalidate_removes_key():
    cache.put(TEST_KEY, [1])
    cache.invalidate(TEST_KEY)
    assert cache.get(TEST_KEY) is None


def test_invalidate_missing_key_does_not_raise():
    cache.invalidate(TEST_KEY)
    assert cache.get(TEST_KEY) is None


def test_invalidate_leaves_other_keys():
    other_key = TEST_KEY + '-other'
    cache.put(TEST_KEY, [1])
    cache.put(other_key, [2])
    cache.invalidate(TEST_KEY)
    assert cache.get(other_key) == [2]
    cache.invalidate(other_key)
