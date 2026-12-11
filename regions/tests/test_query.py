import pytest

import regions.query as qry
import states.query as sqry


def test_check_valid_region(test_region):
    ret = qry.check_valid_region(
        test_region['region_code'],
        test_region['name'],
        test_region['population'],
        test_region['description'],
    )
    assert ret


def test_check_valid_region_bad_pop(test_region):
    with pytest.raises(ValueError):
        qry.check_valid_region(
            test_region['region_code'],
            test_region['name'],
            -23423,
            test_region['description'],
        )


def test_check_valid_region_code_too_short(test_region):
    with pytest.raises(ValueError):
        qry.check_valid_region(
            '',
            test_region['name'],
            test_region['population'],
            test_region['description'],
        )


def test_check_valid_region_code_too_long(test_region):
    with pytest.raises(ValueError):
        qry.check_valid_region(
            'X' * qry.REGION_CODE_LEN * 2,
            test_region['name'],
            test_region['population'],
            test_region['description'],
        )


def test_check_valid_region_empty_name(test_region):
    with pytest.raises(ValueError):
        qry.check_valid_region(
            test_region['region_code'],
            '',
            test_region['population'],
            test_region['description'],
        )


def test_query():
    regions = qry.read()
    assert isinstance(regions, list)


def test_delete_region_with_states():
    states = sqry.read()
    assert any(state['region_id'] == 'SE' for state in states)
    with pytest.raises(qry.RegionHasStatesError, match='still has states'):
        qry.delete('SE')
    assert qry.exists('SE') is True
    assert sqry.read_one('AL')['region_id'] == 'SE'


def test_delete_region_without_states():
    assert qry.delete('NE') is True
    assert qry.exists('NE') is False


def test_delete_missing_region():
    assert qry.delete('ZZ') is False
