
from contextlib import redirect_stderr, redirect_stdout
from hashlib import sha256
import io
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from scripts.amr_release import main
from scripts.release_evidence import FIRMWARE_FILES
from test_release_archive import release_stage
from test_release_evidence import REVISION, provider_records


class ReleaseCliTest(unittest.TestCase):
    def setUp(self):
        work = self.enterContext(tempfile.TemporaryDirectory(dir=Path.cwd()))
        self.root = Path(work)
        self.stage = self.root / "staging"
        release_stage(self.stage)
        self.inputs = self.root / "inputs.json"
        self.inputs.write_text(json.dumps(provider_records()), encoding="utf-8")
        self.output = self.root / "dist"
        self.final = self.output / "amr-1.2.3-fixture"

    def fixture_command(self, smoke_test=None, inputs=None):
        if inputs is None:
            inputs = self.inputs
        return self.invoke([
            "build", "--fixture", "--input", str(inputs), "--staging", str(self.stage),
            "--output", str(self.output), "--version", "1.2.3", "--revision", REVISION,
            "--run-id", "42", "--run-attempt", "2",
        ], smoke_test)

    def invoke(self, arguments, smoke_test=None):
        with redirect_stdout(io.StringIO()) as stdout, redirect_stderr(io.StringIO()) as stderr:
            if smoke_test is None:
                smoke_test = self.smoke
            result = main(arguments, smoke_test=smoke_test)
        return result, stdout.getvalue(), stderr.getvalue()

    def smoke(self, extraction):
        self.assertNotEqual(extraction, self.stage)
        entry = extraction / "ros/lib/amr_bringup/simulation_profile"
        subprocess.run([entry], cwd=extraction, check=True, timeout=5)
        self.assertTrue((extraction / "release-manifest.json").is_file())

    def test_integrated_candidate_creates_one_verified_archive_and_matching_evidence(self):
        status, _, error = self.fixture_command()
        self.assertEqual(status, 0, error)
        archive = self.final / "amr-1.2.3-fixture.tar.gz"
        evidence = self.final / "release-evidence.json"
        self.assertEqual({path.name for path in self.final.iterdir()}, {archive.name, evidence.name})
        self.assertIs(json.loads(evidence.read_text())["fixture"], True)
        status, _, error = self.invoke(["verify", str(archive), str(evidence)])
        self.assertEqual(status, 0, error)

    def test_bad_evidence_withholds_archive(self):
        records = provider_records()
        records["C5"]["evidence"].pop(0)
        self.inputs.write_text(json.dumps(records), encoding="utf-8")
        status, _, error = self.fixture_command()
        self.assertEqual(status, 1)
        self.assertIn("integrated-mapping", error)
        self.assertFalse(self.final.exists())

    def test_ambiguous_json_does_not_pass_input_validation(self):
        self.inputs.write_text('{"C5": {}, "C5": {}}', encoding="utf-8")
        status, _, error = self.fixture_command()
        self.assertEqual(status, 1)
        self.assertIn("duplicate JSON key", error)
        self.assertFalse(self.final.exists())

    def test_interrupted_staging_does_not_leave_partial_release(self):
        def stop(_):
            raise KeyboardInterrupt

        with self.assertRaises(KeyboardInterrupt):
            self.fixture_command(stop)
        self.assertFalse(self.final.exists())
        self.assertEqual(list(self.output.iterdir()), [])

    def test_smoke_failure_does_not_publish_or_replace_previous_release(self):
        previous = self.output / "amr-1.2.2"
        previous.mkdir(parents=True)
        existing = previous / "amr-1.2.2.tar.gz"
        existing.write_bytes(b"previous release")

        def fail(extraction):
            subprocess.run(["/bin/false"], cwd=extraction, check=True)

        status, _, error = self.fixture_command(fail)
        self.assertEqual(status, 1)
        self.assertIn("smoke check", error)
        self.assertFalse(self.final.exists())
        self.assertEqual(existing.read_bytes(), b"previous release")

    def test_same_version_keeps_previously_verified_archive(self):
        status, _, error = self.fixture_command()
        self.assertEqual(status, 0, error)
        archive = self.final / "amr-1.2.3-fixture.tar.gz"
        before = archive.read_bytes()
        (self.stage / "firmware/amr_robot_controller.bin").write_bytes(b"new fixture firmware")
        status, _, error = self.fixture_command()
        self.assertEqual(status, 1)
        self.assertIn("already exists", error)
        self.assertEqual(archive.read_bytes(), before)

    def test_production_candidate_cannot_bind_to_a_non_checkout_revision(self):
        args = [
            "build", "--input", str(self.inputs), "--staging", str(self.stage),
            "--output", str(self.output), "--version", "1.2.3", "--revision", REVISION,
            "--run-id", "42", "--run-attempt", "2",
        ]
        status, _, error = self.invoke(args)
        self.assertEqual(status, 1)
        self.assertIn("exact checked-out revision", error)
        self.assertFalse(self.output.exists())

    def test_production_rejects_caller_provider_json_even_when_checkout_matches(self):
        with patch("scripts.amr_release._require_clean_checkout"):
            status, _, error = self.invoke([
                "build", "--input", str(self.inputs), "--staging", str(self.stage),
                "--output", str(self.output), "--version", "1.2.3", "--revision", REVISION,
                "--run-id", "42", "--run-attempt", "2",
            ])
        self.assertEqual(status, 1)
        self.assertIn("fixture only", error)
        self.assertFalse(self.output.exists())

    def test_production_rejects_substituted_required_firmware(self):
        hashes = {name: sha256(b"verified").hexdigest() for name in FIRMWARE_FILES}
        with patch("scripts.amr_release._require_clean_checkout"), patch(
            "scripts.amr_release.fetch_qualification",
            return_value=(provider_records(), hashes, {"testFirst": "record"}, {}),
        ), patch(
            "scripts.amr_release._stage_qualified_checkout",
            return_value=self.stage,
        ):
            status, _, error = self.invoke([
                "build", "--output", str(self.output),
                "--version", "1.2.3", "--revision", REVISION, "--run-id", "42", "--run-attempt", "2",
            ])
        self.assertEqual(status, 1)
        self.assertIn("qualified C6 firmware", error)
        self.assertEqual(list(self.output.iterdir()), [])

    def test_production_retains_verified_firmware_digests_and_qualification_references(self):
        firmware = {name: f"verified {name}".encode() for name in FIRMWARE_FILES}
        for name, data in firmware.items():
            (self.stage / "firmware" / name).write_bytes(data)
        hashes = {name: sha256(data).hexdigest() for name, data in firmware.items()}
        references = {"run": "run-id", "providers": {}, "reports": {}, "testFirst": "record"}
        with patch("scripts.amr_release._require_clean_checkout"), patch(
            "scripts.amr_release.fetch_qualification",
            return_value=(provider_records(), hashes, references, firmware),
        ), patch(
            "scripts.amr_release._stage_qualified_checkout", return_value=self.stage,
        ) as stage:
            status, _, error = self.invoke([
                "build", "--output", str(self.output), "--version", "1.2.3",
                "--revision", REVISION, "--run-id", "42", "--run-attempt", "2",
            ])
        self.assertEqual(status, 0, error)
        self.assertEqual(stage.call_args.args[1], firmware)
        final = self.output / "amr-1.2.3"
        archive = final / "amr-1.2.3.tar.gz"
        evidence = final / "release-evidence.json"
        payload = json.loads(evidence.read_text())
        self.assertEqual(payload["qualification"], {**references, "firmware": hashes})
        status, _, error = self.invoke(["verify", str(archive), str(evidence)])
        self.assertEqual(status, 0, error)
        payload["qualification"]["firmware"]["bootloader.bin"] = "0" * 64
        evidence.write_text(json.dumps(payload), encoding="utf-8")
        status, _, error = self.invoke(["verify", str(archive), str(evidence)])
        self.assertEqual(status, 1)
        self.assertIn("qualified C6 firmware: bootloader.bin", error)
