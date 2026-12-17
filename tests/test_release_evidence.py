import copy
from hashlib import sha256
from io import BytesIO
import json
import unittest
from urllib.request import Request
from zipfile import ZipFile

from scripts.release_evidence import (
    FIRMWARE_FILES,
    REPOSITORY,
    WORKFLOW,
    _GitHubRedirect,
    fetch_qualification,
    validate_release_inputs,
)

REVISION = "a" * 40
RUN = {"id": "42", "attempt": "2"}
SUPERVISED = ("local-wifi", "sensor-timing", "motor-drive", "hardware-stopping")
CONTRACTS = {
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


def provider_records():
    records = {}
    for contract, (unit, profile, interfaces, checks, outputs) in CONTRACTS.items():
        versions = dict.fromkeys(interfaces, "1.0.0")
        records[contract] = {
            "version": "1.0",
            "unit": unit,
            "profile": profile,
            "sourceRevision": REVISION,
            "toolchain": "fixture-toolchain",
            "interfaceVersions": versions,
            "buildEntry": "fixture build",
            "verificationEntries": list(checks),
            "outputs": list(outputs),
            "evidence": [
                {
                    "check": check,
                    "profile": profile,
                    "environment": "software-fixture",
                    "sourceRevision": REVISION,
                    "interfaceVersions": versions.copy(),
                    "runIdentity": RUN.copy(),
                    "outcome": "passed",
                }
                for check in checks
            ],
        }
    records["C6"]["evidence"].extend(
        dict(records["C6"]["evidence"][0], check=check, environment="physical-robot", outcome="pending-physical-check")
        for check in SUPERVISED
    )
    return records


class ReleaseEvidenceTest(unittest.TestCase):
    def test_complete_compatible_records_are_preserved_without_aliasing(self):
        records = provider_records()
        valid = validate_release_inputs(records, REVISION, RUN)
        self.assertEqual(valid["C6"]["evidence"][-1]["outcome"], "pending-physical-check")
        records["C6"]["evidence"][0]["outcome"] = "failed"
        self.assertEqual(valid["C6"]["evidence"][0]["outcome"], "passed")

    def test_omitted_provider_fails_closed(self):
        for missing in ("C4", "C5", "C6"):
            with self.subTest(missing=missing):
                records = provider_records()
                del records[missing]
                with self.assertRaisesRegex(ValueError, "providers"):
                    validate_release_inputs(records, REVISION, RUN)

    def test_same_run_from_wrong_source_is_rejected(self):
        records = provider_records()
        records["C5"]["evidence"][0]["sourceRevision"] = "b" * 40
        with self.assertRaisesRegex(ValueError, "revision"):
            validate_release_inputs(records, REVISION, RUN)

    def test_reference_to_unsupported_interface_major_is_rejected(self):
        records = provider_records()
        records["C6"]["interfaceVersions"]["C3"] = "2.0.0"
        with self.assertRaisesRegex(ValueError, "interface"):
            validate_release_inputs(records, REVISION, RUN)

    def test_distinct_run_or_attempt_cannot_be_reused(self):
        for unrelated in ({"id": "41", "attempt": "2"}, {"id": "42", "attempt": "1"}):
            with self.subTest(unrelated=unrelated):
                records = provider_records()
                records["C5"]["evidence"][0]["runIdentity"] = unrelated
                with self.assertRaisesRegex(ValueError, "run identity"):
                    validate_release_inputs(records, REVISION, RUN)

    def test_required_software_needs_a_current_passing_result(self):
        for invalid in (None, "failed", "timed-out", "skipped", "pending-physical-check"):
            with self.subTest(invalid=invalid):
                records = provider_records()
                if invalid is None:
                    records["C6"]["evidence"].pop(1)
                else:
                    records["C6"]["evidence"][1]["outcome"] = invalid
                    if invalid == "pending-physical-check":
                        records["C6"]["evidence"][1]["environment"] = "physical-robot"
                with self.assertRaisesRegex(ValueError, "required software check"):
                    validate_release_inputs(records, REVISION, RUN)

    def test_software_cannot_claim_supervised_physical_success(self):
        records = provider_records()
        records["C6"]["evidence"][-1]["outcome"] = "passed"
        with self.assertRaisesRegex(ValueError, "supervised"):
            validate_release_inputs(records, REVISION, RUN)

    def test_every_physical_check_must_be_explicit(self):
        for check in SUPERVISED:
            with self.subTest(check=check):
                records = provider_records()
                records["C6"]["evidence"] = [entry for entry in records["C6"]["evidence"] if entry["check"] != check]
                with self.assertRaisesRegex(ValueError, f"missing supervised physical check: {check}"):
                    validate_release_inputs(records, REVISION, RUN)

    def test_conflicting_or_duplicate_evidence_is_rejected(self):
        records = provider_records()
        records["C4"]["evidence"].append(copy.deepcopy(records["C4"]["evidence"][0]))
        with self.assertRaisesRegex(ValueError, "duplicate"):
            validate_release_inputs(records, REVISION, RUN)


class GitHubQualificationTest(unittest.TestCase):
    def setUp(self):
        self.endpoint = f"/repos/{REPOSITORY}"
        self.run_endpoint = self.endpoint + "/actions/runs/42"
        self.attempt_endpoint = self.run_endpoint + "/attempts/2"
        self.jobs_path = self.attempt_endpoint + "/jobs?per_page=100"
        self.artifacts_path = self.run_endpoint + "/artifacts?per_page=100"
        self.binding = {
            "id": 42,
            "head_sha": REVISION,
            "head_branch": "main",
            "repository_id": 10,
            "head_repository_id": 10,
        }
        self.responses = {
            self.endpoint: {"full_name": REPOSITORY, "id": 10, "default_branch": "main"},
            self.attempt_endpoint: {
                "id": 42,
                "run_attempt": 2,
                "head_sha": REVISION,
                "head_branch": "main",
                "event": "workflow_dispatch",
                "path": WORKFLOW + "@main",
                "head_repository": {"id": 10},
            },
            self.jobs_path: {
                "jobs": [{"name": name, "conclusion": "success"} for name in ("quick", "authorize", "c4", "c5", "c6")]
            },
            self.artifacts_path: {"artifacts": []},
        }
        self.firmware = {name: f"{name} fixture".encode() for name in FIRMWARE_FILES}
        for contract, record in provider_records().items():
            members = {f"{contract}.json": json.dumps(record).encode()}
            if contract == "C6":
                members.update(self.firmware)
            self.add_artifact(contract.lower(), members)
        for name in ("quick", "c4", "c5", "c6"):
            self.add_artifact(f"reports-{name}", {"status.json": b"{}"})

    def add_artifact(self, name, members):
        artifacts = self.responses[self.artifacts_path]["artifacts"]
        artifact_id = len(artifacts) + 1
        data = BytesIO()
        with ZipFile(data, "w") as archive:
            for file_name, content in members.items():
                archive.writestr(file_name, content)
        body = data.getvalue()
        artifacts.append(
            {
                "id": artifact_id,
                "name": f"{name}-2",
                "expired": False,
                "workflow_run": dict(self.binding),
                "digest": f"sha256:{sha256(body).hexdigest()}",
            }
        )
        self.responses[f"{self.endpoint}/actions/artifacts/{artifact_id}/zip"] = body

    def get(self, path):
        response = self.responses[path]
        return response if isinstance(response, bytes) else json.dumps(response).encode()

    def fetch(self):
        return fetch_qualification(REVISION, RUN, get=self.get)

    def test_trusted_handoff_captures_artifact_references_and_firmware_digests(self):
        providers, digests, refs, firmware = self.fetch()
        self.assertEqual(providers, provider_records())
        self.assertEqual(firmware, self.firmware)
        self.assertEqual(digests, {name: sha256(data).hexdigest() for name, data in firmware.items()})
        self.assertEqual(refs["providers"]["C6"]["id"], 3)
        self.assertIn("/attempts/2", refs["run"])
        self.assertIn(f"/blob/{REVISION}/", refs["testFirst"])
        self.assertEqual(set(refs["reports"]), {"quick", "c4", "c5", "c6"})

    def test_rejects_other_event_revision_repository_attempt_and_workflow(self):
        for key, value in {
            "event": "pull_request",
            "head_sha": "b" * 40,
            "run_attempt": 1,
            "head_repository": {"id": 11},
            "path": ".github/workflows/other.yml",
        }.items():
            with self.subTest(key=key):
                run = self.responses[self.attempt_endpoint]
                original = run[key]
                run[key] = value
                with self.assertRaisesRegex(ValueError, "not the release workflow"):
                    self.fetch()
                run[key] = original

    def test_rejects_failed_provider_and_stale_artifact(self):
        job = self.responses[self.jobs_path]["jobs"][-2]
        job["conclusion"] = "failure"
        with self.assertRaisesRegex(ValueError, "job did not finish successfully: c5"):
            self.fetch()
        job["conclusion"] = "success"
        self.responses[self.artifacts_path]["artifacts"][1]["name"] = "c5-1"
        with self.assertRaisesRegex(ValueError, "artifact is missing or unrelated: c5"):
            self.fetch()

    def test_rejects_artifact_with_different_zip_digest(self):
        self.responses[f"{self.endpoint}/actions/artifacts/3/zip"] = b"different content"
        with self.assertRaisesRegex(ValueError, "artifact digest mismatch"):
            self.fetch()

    def test_storage_redirect_does_not_forward_api_bearer_token(self):
        request = Request("https://api.github.com/artifacts/1/zip")
        request.add_unredirected_header("Authorization", "Bearer fake")
        redirected = _GitHubRedirect().redirect_request(
            request,
            None,
            302,
            "",
            {},
            "https://artifact-storage.example/download",
        )
        self.assertFalse(redirected.has_header("Authorization"))
        with self.assertRaisesRegex(ValueError, "HTTPS"):
            _GitHubRedirect().redirect_request(request, None, 302, "", {}, "http://insecure.example/x")

    def test_evidence_and_github_error_branches(self):
        import os
        from unittest.mock import patch
        from urllib.error import URLError
        from scripts import release_evidence as re_mod

        # Invalid revision, run_identity, provider version/unit/profile/build/outputs/evidence types
        with self.assertRaisesRegex(ValueError, "object"):
            validate_release_inputs([], REVISION, RUN)
        with self.assertRaisesRegex(ValueError, "Git object ID"):
            validate_release_inputs(provider_records(), "bad-sha", RUN)
        with self.assertRaisesRegex(ValueError, "id and attempt"):
            validate_release_inputs(provider_records(), REVISION, {"id": "1"})
        with self.assertRaisesRegex(ValueError, "positive decimal"):
            validate_release_inputs(provider_records(), REVISION, {"id": "0", "attempt": "1"})

        for mutator, pattern in (
            (lambda r: r["C4"].__setitem__("version", "2.0"), "unsupported"),
            (lambda r: r["C4"].__setitem__("sourceRevision", "b" * 40), "does not match"),
            (lambda r: r["C4"].__setitem__("unit", "U9"), "unit or profile"),
            (lambda r: r["C4"].__setitem__("buildEntry", "   "), "nonblank"),
            (lambda r: r["C4"].__setitem__("outputs", []), "required entries"),
            (lambda r: r["C4"].__setitem__("evidence", {}), "must be a list"),
            (lambda r: r["C4"]["evidence"].append({**r["C4"]["evidence"][0], "check": "extra"}), "unrecognized"),
        ):
            rec = provider_records()
            mutator(rec)
            with self.assertRaisesRegex(ValueError, pattern):
                validate_release_inputs(rec, REVISION, RUN)

        with self.assertRaisesRegex(ValueError, "duplicate JSON key"):
            re_mod._unique_json([("a", 1), ("a", 2)])
        with self.assertRaisesRegex(ValueError, "Git object ID"):
            fetch_qualification("short", RUN, get=self.get)

        # _artifact_entries error branches
        with self.assertRaisesRegex(ValueError, "no SHA-256"):
            re_mod._artifact_entries(self.get, self.endpoint, {"id": 1, "digest": "bad"}, ("x",))
        bad_zip = b"not-a-zip"
        art = {"id": 99, "digest": f"sha256:{sha256(bad_zip).hexdigest()}"}
        with self.assertRaisesRegex(ValueError, "valid ZIP"):
            re_mod._artifact_entries(lambda _: bad_zip, self.endpoint, art, ("x",))

        buf = BytesIO()
        with ZipFile(buf, "w") as zf:
            zf.writestr("other.txt", b"hi")
        zbytes = buf.getvalue()
        art2 = {"id": 100, "digest": f"sha256:{sha256(zbytes).hexdigest()}"}
        with self.assertRaisesRegex(ValueError, "unexpected files"):
            re_mod._artifact_entries(lambda _: zbytes, self.endpoint, art2, ("expected.txt",))

        # _github_get branches (missing token, URLError, oversize, success)
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(ValueError, "GH_TOKEN|token"):
                re_mod._github_get("/test")

        class _Resp:
            def __init__(self, payload):
                self._p = payload

            def __enter__(self):
                return self

            def __exit__(self, *_):
                pass

            def read(self, limit):
                return self._p[:limit]

        class _Opener:
            def __init__(self, payload=None, err=None):
                self._p, self._e = payload, err

            def open(self, req, timeout=25):
                if self._e:
                    raise self._e
                return _Resp(self._p)

        with patch.dict(os.environ, {"GH_TOKEN": "tok"}):
            with patch("scripts.release_evidence.build_opener", return_value=_Opener(payload=b"ok")):
                self.assertEqual(re_mod._github_get("/test"), b"ok")
            with patch("scripts.release_evidence.build_opener", return_value=_Opener(err=URLError("down"))):
                with self.assertRaisesRegex(ValueError, "unavailable"):
                    re_mod._github_get("/test")
            oversize = b"x" * (re_mod._API_LIMIT + 1)
            with patch("scripts.release_evidence.build_opener", return_value=_Opener(payload=oversize)):
                with self.assertRaisesRegex(ValueError, "size limit"):
                    re_mod._github_get("/test")
