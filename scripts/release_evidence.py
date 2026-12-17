"""Validate the C4–C6 inputs that qualify one release candidate."""

from hashlib import sha256
from io import BytesIO
import json
import os
import re
from urllib.error import URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from zipfile import BadZipFile, ZipFile

PROVIDERS = {
    "C4": (
        "U1",
        "simulation",
        ("C1", "C4"),
        ("shared-interface-conformance", "manual-simulation-regression", "simulated-bumper-regression"),
        ("simulation-adapter", "deterministic-test-adapter"),
    ),
    "C5": (
        "U2",
        "simulation",
        ("C1", "C2", "C5", "C7"),
        ("integrated-mapping", "application-python-coverage"),
        ("laptop-service", "simulation-entry-point", "operator-instructions"),
    ),
    "C6": (
        "U3",
        "physical",
        ("C1", "C2", "C3", "C6"),
        ("physical-profile-fixture", "physical-link-fixture"),
        ("physical-adapter", "physical-entry-point", "firmware", "commissioning-instructions"),
    ),
}
PHYSICAL_CHECKS = ("local-wifi", "sensor-timing", "motor-drive", "hardware-stopping")
SOURCE_REVISION = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})")
FIRMWARE_FILES = ("amr_robot_controller.bin", "bootloader.bin", "partition-table.bin")
REPOSITORY = "frydaiii/auto-mobile-robot"
WORKFLOW = ".github/workflows/amr-release.yml"
_API_ORIGIN = "https://api.github.com"
_API_LIMIT = 16 * 1024 * 1024


def _mapping(value, label):
    if not isinstance(value, dict):
        raise ValueError(f"{label} must be an object")
    return value


def _label(value, label):
    if not isinstance(value, str) or not value.strip() or any(ord(char) < 32 for char in value):
        raise ValueError(f"{label} must be a nonblank text value without control characters")
    return value


def _entries(value, required, label):
    if not isinstance(value, list) or len(value) != len(required) or any(item not in value for item in required):
        raise ValueError(f"{label} must list the required entries once")
    return list(required)


def _versions(value, expected, contract):
    versions = _mapping(value, f"{contract} interface versions")
    if set(versions) != set(expected) or any(
        not isinstance(version, str) or not re.fullmatch(r"1\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)", version)
        for version in versions.values()
    ):
        raise ValueError(f"{contract} has missing or incompatible interface versions")
    return {key: versions[key] for key in expected}


def _run_identity(value):
    identity = _mapping(value, "run identity")
    if set(identity) != {"id", "attempt"}:
        raise ValueError("run identity requires an id and attempt")
    for key in ("id", "attempt"):
        if not isinstance(identity[key], str) or not re.fullmatch(r"[1-9][0-9]*", identity[key]):
            raise ValueError("run identity id and attempt must be positive decimal strings")
    return dict(identity)


def _evidence(records, contract, provider, required, identity):
    if not isinstance(records, list):
        raise ValueError(f"{contract} evidence must be a list")
    by_check = {}
    for raw in records:
        record = _mapping(raw, f"{contract} evidence entry")
        check = _label(record.get("check"), f"{contract} evidence check")
        if check in by_check:
            raise ValueError(f"{contract} duplicate evidence check: {check}")
        for field in ("sourceRevision", "profile", "interfaceVersions"):
            if record.get(field) != provider[field]:
                raise ValueError(
                    f"{contract} {check} evidence has a mismatched {field} binding (revision/profile/interface)"
                )
        environment = _label(record.get("environment"), f"{contract} evidence environment")
        outcome = record.get("outcome")
        if check in required:
            if outcome != "passed" or environment == "physical-robot":
                raise ValueError(f"{contract} required software check has no passing result: {check}")
            if record.get("runIdentity") != identity:
                raise ValueError(f"{contract} {check} evidence has a mismatched run identity")
        elif contract == "C6" and check in PHYSICAL_CHECKS:
            if outcome != "pending-physical-check" or environment != "physical-robot":
                raise ValueError(f"{contract} {check} needs separate supervised physical evidence")
        else:
            raise ValueError(f"{contract} has an unrecognized evidence check: {check}")
        normalized = {
            "check": check,
            "environment": environment,
            "outcome": outcome,
            "profile": provider["profile"],
            "sourceRevision": provider["sourceRevision"],
            "interfaceVersions": dict(provider["interfaceVersions"]),
        }
        if check in required:
            normalized["runIdentity"] = dict(identity)
        by_check[check] = normalized
    missing = [check for check in required if check not in by_check]
    if missing:
        raise ValueError(f"{contract} missing required software check: {', '.join(missing)}")
    if contract == "C6":
        missing = [check for check in PHYSICAL_CHECKS if check not in by_check]
        if missing:
            raise ValueError(f"C6 missing supervised physical check: {', '.join(missing)}")
    return list(by_check.values())


def validate_release_inputs(inputs, revision, run_identity):
    """Return validated provider records for one exact source revision and run."""
    records = _mapping(inputs, "release input")
    if set(records) != set(PROVIDERS):
        raise ValueError("release input must contain exactly C4, C5, and C6 providers")
    if not isinstance(revision, str) or not SOURCE_REVISION.fullmatch(revision):
        raise ValueError("release source revision must be a full lowercase Git object ID")
    identity = _run_identity(run_identity)
    result = {}
    for contract, (unit, profile, interfaces, checks, outputs) in PROVIDERS.items():
        entry = _mapping(records[contract], f"{contract} provider record")
        if entry.get("version") != "1.0":
            raise ValueError(f"{contract} release input version is unsupported")
        if entry.get("sourceRevision") != revision:
            raise ValueError(f"{contract} source revision does not match the candidate")
        if entry.get("unit") != unit or entry.get("profile") != profile:
            raise ValueError(f"{contract} provider unit or profile is incorrect")
        provider = {
            "version": "1.0",
            "unit": unit,
            "profile": profile,
            "sourceRevision": revision,
            "interfaceVersions": _versions(entry.get("interfaceVersions"), interfaces, contract),
            "buildEntry": _label(entry.get("buildEntry"), f"{contract} build entry"),
            "toolchain": _label(entry.get("toolchain"), f"{contract} toolchain"),
            "verificationEntries": _entries(
                entry.get("verificationEntries"), checks, f"{contract} verification entries"
            ),
            "outputs": _entries(entry.get("outputs"), outputs, f"{contract} outputs"),
        }
        provider["evidence"] = _evidence(entry.get("evidence"), contract, provider, checks, identity)
        result[contract] = provider
    return result


class _GitHubRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, message, headers, url):
        destination = urlsplit(url)
        if destination.scheme != "https":
            raise ValueError("GitHub artifact redirect must use HTTPS")
        redirected = super().redirect_request(request, fp, code, message, headers, url)
        if redirected is not None and destination.netloc != "api.github.com":
            redirected.remove_header("Authorization")
        return redirected


def _github_get(path):
    token = os.environ.get("GH_TOKEN")
    if not token:
        raise ValueError("production qualification requires the read-only GitHub Actions token")
    request = Request(
        _API_ORIGIN + path,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "amr-release-verification",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    # Unredirected headers are scoped to the API request, including storage redirects.
    request.add_unredirected_header("Authorization", f"Bearer {token}")
    try:
        with build_opener(_GitHubRedirect()).open(request, timeout=25) as response:
            body = response.read(_API_LIMIT + 1)
    except (URLError, TimeoutError) as error:
        raise ValueError(f"GitHub qualification API unavailable for {path}") from error
    if len(body) > _API_LIMIT:
        raise ValueError("GitHub qualification response exceeds the expected size limit")
    return body


def _artifact_entries(get, endpoint, artifact, members):
    digest = artifact.get("digest")
    if not isinstance(digest, str) or not re.fullmatch(r"sha256:[0-9a-f]{64}", digest):
        raise ValueError("GitHub qualification artifact has no SHA-256 digest")
    body = get(f"{endpoint}/actions/artifacts/{artifact['id']}/zip")
    if digest != f"sha256:{sha256(body).hexdigest()}":
        raise ValueError("GitHub qualification artifact digest mismatch")
    try:
        with ZipFile(BytesIO(body)) as archive:
            if sorted(archive.namelist()) != sorted(members):
                raise ValueError("GitHub qualification artifact has unexpected files")
            if any(archive.getinfo(name).file_size > _API_LIMIT for name in members):
                raise ValueError("GitHub qualification artifact has an oversized file")
            return {name: archive.read(name) for name in members}
    except BadZipFile as error:
        raise ValueError("GitHub qualification artifact is not a valid ZIP file") from error


def fetch_qualification(revision, run_identity, *, get=_github_get):
    """Retrieve current-attempt provider records from the repository's Actions API."""
    identity = _run_identity(run_identity)
    if not isinstance(revision, str) or not SOURCE_REVISION.fullmatch(revision):
        raise ValueError("release source revision must be a full lowercase Git object ID")
    endpoint = f"/repos/{REPOSITORY}"
    run_id, attempt = identity["id"], identity["attempt"]
    run_endpoint = f"{endpoint}/actions/runs/{run_id}"
    attempt_endpoint = f"{run_endpoint}/attempts/{attempt}"
    repository = json.loads(get(endpoint))
    run = json.loads(get(attempt_endpoint))
    if (
        repository.get("full_name") != REPOSITORY
        or not repository.get("default_branch")
        or run.get("path") not in {WORKFLOW, f"{WORKFLOW}@{repository.get('default_branch')}"}
        or run.get("event") != "workflow_dispatch"
        or run.get("head_branch") != repository.get("default_branch")
        or run.get("head_sha") != revision
        or run.get("id") != int(run_id)
        or run.get("run_attempt") != int(attempt)
        or (run.get("head_repository") or {}).get("id") != repository.get("id")
        or not isinstance(repository.get("id"), int)
    ):
        raise ValueError("GitHub run is not the release workflow for this exact candidate and attempt")

    jobs = json.loads(get(f"{attempt_endpoint}/jobs?per_page=100"))
    required_jobs = ("quick", "authorize", "c4", "c5", "c6")
    for name in required_jobs:
        matching = [job for job in jobs.get("jobs", []) if job.get("name") == name]
        if len(matching) != 1 or matching[0].get("conclusion") != "success":
            raise ValueError(f"GitHub qualification job did not finish successfully: {name}")

    destination = f"https://github.com/{REPOSITORY}/actions/runs/{run_id}"
    artifacts = json.loads(get(f"{run_endpoint}/artifacts?per_page=100"))
    results = artifacts.get("artifacts", [])

    def current_artifact(name):
        matching = [artifact for artifact in results if artifact.get("name") == f"{name}-{attempt}"]
        if len(matching) == 1:
            artifact = matching[0]
            binding = artifact.get("workflow_run") or {}
            if (
                artifact.get("expired") is False
                and type(artifact.get("id")) is int
                and artifact["id"] > 0
                and binding.get("id") == int(run_id)
                and binding.get("repository_id") == repository["id"]
                and binding.get("head_repository_id") == repository["id"]
                and binding.get("head_sha") == revision
                and binding.get("head_branch") == repository["default_branch"]
            ):
                return artifact
        raise ValueError(f"GitHub qualification artifact is missing or unrelated: {name}")

    records = {}
    artifact_references = {}
    firmware = {}
    for contract in PROVIDERS:
        artifact = current_artifact(contract.lower())
        record_name = f"{contract}.json"
        names = (record_name, *FIRMWARE_FILES) if contract == "C6" else (record_name,)
        payload = _artifact_entries(get, endpoint, artifact, names)
        records[contract] = json.loads(payload[record_name], object_pairs_hook=_unique_json)
        if contract == "C6":
            firmware = {name: payload[name] for name in FIRMWARE_FILES}
        artifact_references[contract] = {
            "id": artifact["id"],
            "sha256": artifact["digest"].removeprefix("sha256:"),
            "url": f"{destination}/artifacts/{artifact['id']}",
        }
    reports = {
        job: f"{destination}/artifacts/{current_artifact(f'reports-{job}')['id']}"
        for job in ("quick", "c4", "c5", "c6")
    }
    references = {
        "run": f"{destination}/attempts/{attempt}",
        "providers": artifact_references,
        "reports": reports,
        "testFirst": f"https://github.com/{REPOSITORY}/blob/{revision}/docs/release-packaging.md#test-first-evidence",
    }
    return records, {name: sha256(data).hexdigest() for name, data in firmware.items()}, references, firmware


def _unique_json(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result
