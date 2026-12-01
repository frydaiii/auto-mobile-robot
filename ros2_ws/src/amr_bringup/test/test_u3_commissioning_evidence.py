from dataclasses import asdict

import pytest

from amr_bringup.commissioning_evidence import CommissioningRecord, software_evidence

VERSIONS = {'C1': '1.0.0', 'C2': '1.0.0', 'C3': '1.0.0', 'C6': '1.0.0'}
REVISION = 'f' * 40


@pytest.mark.parametrize('profile_result,link_result', [('passed', 'passed'), ('failed', 'passed')])
def test_c6_software_outcomes_are_separate_from_hardware(profile_result, link_result):
    records = software_evidence(REVISION, VERSIONS, profile_result, link_result)
    rows = [asdict(record) for record in records]
    assert rows[0]['outcome'] == profile_result
    assert rows[1]['outcome'] == link_result
    assert rows[0]['environment'] == rows[1]['environment'] == 'software-fixture'
    assert all(r['environment'] == 'physical-robot' and r['outcome'] == 'pending-physical-check'
               for r in rows[2:])
    assert set(rows[0]) == {'recordId', 'check', 'profile', 'environment', 'sourceRevision',
                           'interfaceVersions', 'outcome'}
    assert len({row['recordId'] for row in rows}) == len(rows)
    assert all(row['sourceRevision'] == REVISION and row['interfaceVersions'] == VERSIONS
               for row in rows)


def test_rejects_pending_software_result():
    with pytest.raises(ValueError):
        software_evidence(REVISION, VERSIONS, 'pending-physical-check', 'passed')


def test_rejects_wrong_check_environment():
    with pytest.raises(ValueError):
        CommissioningRecord('a', 'physical-link-fixture', 'physical', 'physical-robot',
                            REVISION, VERSIONS, 'passed')


def test_rejects_missing_revision_or_interface():
    with pytest.raises(ValueError):
        software_evidence('', VERSIONS, 'passed', 'passed')
    with pytest.raises(ValueError):
        software_evidence(REVISION, {'C1': '1.0.0'}, 'passed', 'passed')
