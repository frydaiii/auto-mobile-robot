"""Typed C6 verification records with separate software and physical outcomes."""

from dataclasses import dataclass
from re import fullmatch
from uuid import NAMESPACE_URL, uuid5

SOFTWARE_CHECKS = ('physical-profile-fixture', 'physical-link-fixture')
PHYSICAL_CHECKS = ('local-wifi', 'sensor-timing', 'motor-drive', 'hardware-stopping')
CONTRACTS = {'C1', 'C2', 'C3', 'C6'}


@dataclass(frozen=True)
class CommissioningRecord:
    recordId: str
    check: str
    profile: str
    environment: str
    sourceRevision: str
    interfaceVersions: dict[str, str]
    outcome: str

    def __post_init__(self):
        checks = {'software-fixture': SOFTWARE_CHECKS, 'physical-robot': PHYSICAL_CHECKS}
        versions = self.interfaceVersions
        if (not self.recordId or self.profile != 'physical' or
                self.check not in checks.get(self.environment, ()) or
                not fullmatch('[0-9a-f]{40}|[0-9a-f]{64}', self.sourceRevision) or
                set(versions) != CONTRACTS or
                any(not fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+', version) for version in versions.values())):
            raise ValueError('invalid C6 check, version or source binding')
        allowed = ('passed', 'failed')
        if self.environment == 'physical-robot':
            allowed += ('pending-physical-check',)
        if self.outcome not in allowed:
            raise ValueError('outcome does not match the C6 evidence environment')
        object.__setattr__(self, 'interfaceVersions', dict(versions))


def software_evidence(revision, versions, profile_outcome, link_outcome):
    def record(check, environment, outcome):
        record_id = str(uuid5(NAMESPACE_URL, f'amr/c6/{environment}/{revision}/{check}'))
        return CommissioningRecord(record_id, check, 'physical', environment,
                                   revision, versions, outcome)

    return tuple(
        record(check, 'software-fixture', outcome)
        for check, outcome in zip(SOFTWARE_CHECKS, (profile_outcome, link_outcome), strict=True)
    ) + tuple(
        record(check, 'physical-robot', 'pending-physical-check') for check in PHYSICAL_CHECKS
    )
