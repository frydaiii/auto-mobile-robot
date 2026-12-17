
import hashlib
import io
import json
from pathlib import Path
import tarfile
import tempfile
import unittest

from scripts.release_archive import verify_archive, write_archive
from test_release_evidence import provider_records


def release_stage(root):
    payloads = {
        "ros/setup.bash": b"echo fixture overlay\n",
        "ros/lib/amr_bringup/simulation_profile": b"#!/bin/sh\nexit 0\n",
        "ros/lib/amr_bringup/physical_mapping": b"#!/bin/sh\nexit 0\n",
        "ros/lib/amr_bringup/amr_web_gateway": b"#!/bin/sh\nexit 0\n",
        "ros/share/amr_bringup/web_static/index.html": b"<!doctype html><title>AMR</title>\n",
        "ros/share/amr_bringup/web_static/asset-manifest.json": (
            b'{"schemaVersion":"1.0.0","entrypoint":"index.html","files":[]}\n'
        ),
        "firmware/amr_robot_controller.bin": b"fixture ESP32 image",
        "docs/COMMISSIONING.md": b"fixture commissioning",
        "docs/release-packaging.md": b"fixture release instructions",
    }
    for name, contents in payloads.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(contents)
        if name.startswith("ros/lib/"):
            path.chmod(0o755)
    return payloads


class ReleaseArchiveTest(unittest.TestCase):
    def setUp(self):
        work = self.enterContext(tempfile.TemporaryDirectory(dir=Path.cwd()))
        self.root = Path(work)
        self.staging = self.root / "stage"
        self.archive = self.root / "amr-1.2.3.tar.gz"
        self.files = release_stage(self.staging)

    def test_round_trip_checks_manifest_and_extracts_relocatable_executable(self):
        evidence = write_archive(self.staging, self.archive, provider_records())
        destination = self.root / "install"
        manifest = verify_archive(self.archive, evidence, destination=destination)
        self.assertEqual(manifest["version"], "1.2.3")
        self.assertEqual(manifest["sourceRevision"], "a" * 40)
        self.assertEqual(set(manifest["providers"]), {"C4", "C5", "C6"})
        for name, content in self.files.items():
            self.assertEqual((destination / name).read_bytes(), content)
        self.assertEqual(
            (destination / "ros/lib/amr_bringup/simulation_profile").stat().st_mode & 0o111, 0o111
        )
        self.assertEqual(
            evidence["manifestSha256"],
            hashlib.sha256((destination / "release-manifest.json").read_bytes()).hexdigest(),
        )

    def test_outer_and_internal_digest_tampering_is_rejected(self):
        evidence = write_archive(self.staging, self.archive, provider_records())
        wrong_manifest = dict(evidence, manifestSha256="0" * 64)
        with self.assertRaisesRegex(ValueError, "manifest digest"):
            verify_archive(self.archive, wrong_manifest)
        with self.archive.open("ab") as archive:
            archive.write(b"changed")
        with self.assertRaisesRegex(ValueError, "archive digest"):
            verify_archive(self.archive, evidence)

    def test_archive_ignores_private_data_outside_explicit_payload_paths(self):
        (self.staging / "robot.psk").write_bytes(b"private fixture")
        (self.staging / "ros" / "lib" / "amr_bringup" / "robot.psk").write_bytes(b"private fixture")
        write_archive(self.staging, self.archive, provider_records())
        with tarfile.open(self.archive) as archive:
            self.assertEqual(set(archive.getnames()), set(self.files) | {"release-manifest.json"})

    def test_packaged_symlink_is_relative_and_targets_an_included_file(self):
        link = self.staging / "ros/lib/amr_bringup/simulation_operator"
        link.symlink_to("simulation_profile")
        evidence = write_archive(self.staging, self.archive, provider_records())
        destination = self.root / "extract"
        verify_archive(self.archive, evidence, destination=destination)
        result = destination / "ros/lib/amr_bringup/simulation_operator"
        self.assertTrue(result.is_symlink())
        self.assertEqual(result.readlink(), Path("simulation_profile"))
        self.assertEqual(result.read_bytes(), self.files["ros/lib/amr_bringup/simulation_profile"])

    def test_installed_mapping_config_resolves_inside_extracted_ros_prefix(self):
        config = self.staging / "ros/share/amr_bringup/config/laptop_mapping.yaml"
        config.parent.mkdir(parents=True)
        config.write_text("laptop_mapping: {}\n", encoding="utf-8")
        fallback = self.staging / "ros/lib/python3.14/site-packages/config/laptop_mapping.yaml"
        fallback.parent.mkdir(parents=True)
        fallback.symlink_to("../../../../share/amr_bringup/config/laptop_mapping.yaml")
        evidence = write_archive(self.staging, self.archive, provider_records())
        destination = self.root / "extract"
        verify_archive(self.archive, evidence, destination=destination)
        installed = destination / fallback.relative_to(self.staging)
        self.assertEqual(installed.read_text(), "laptop_mapping: {}\n")

    def test_archive_rejects_contained_link_without_a_packaged_target(self):
        link = self.staging / "ros/lib/amr_bringup/simulation_operator"
        link.symlink_to("unavailable")
        with self.assertRaisesRegex(ValueError, "included target"):
            write_archive(self.staging, self.archive, provider_records())
        self.assertFalse(self.archive.exists())

    def test_archive_rejects_links_leaving_the_bundle(self):
        link = self.staging / "ros/lib/amr_bringup/simulation_operator"
        link.symlink_to(self.root / "outside")
        with self.assertRaisesRegex(ValueError, "unsafe link"):
            write_archive(self.staging, self.archive, provider_records())

    def test_verifier_rejects_noncanonical_or_duplicate_members(self):
        manifest = json.dumps({}).encode()
        for names in (("ros/../outside",), ("ros/setup.bash", "ros/setup.bash")):
            with self.subTest(names=names):
                with tarfile.open(self.archive, "w:gz") as output:
                    for name in (*names, "release-manifest.json"):
                        member = tarfile.TarInfo(name)
                        member.size = len(manifest)
                        output.addfile(member, io.BytesIO(manifest))
                evidence = {
                    "archiveSha256": hashlib.sha256(self.archive.read_bytes()).hexdigest(),
                    "manifestSha256": hashlib.sha256(manifest).hexdigest(),
                }
                with self.assertRaisesRegex(ValueError, "unsafe member|duplicate member"):
                    verify_archive(self.archive, evidence)

    def test_web_control_modules_static_assets_and_edge_validation_errors(self):
        from scripts.release_archive import _allowed, _validate_layout

        # Allowlist covers web_control/*.py, web_static/*, cmake, hooks, ament index, egg-info, launch
        for ok in (
            "ros/lib/python3.14/site-packages/amr_bringup/web_control/server.py",
            "ros/share/amr_bringup/web_static/app.js",
            "ros/share/amr_bringup/launch/web_control_simulation.launch.py",
            "ros/lib/libamr_mode_profile.so",
            "ros/lib/python3.14/site-packages/amr_bringup-0.1.0.egg-info/PKG-INFO",
            "ros/share/ament_index/resource_index/packages/amr_bringup",
            "ros/share/amr_bringup/package.xml",
            "ros/share/amr_bringup/environment/ament_prefix_path.sh",
            "ros/share/amr_simulation/cmake/amr_simulationConfig.cmake",
        ):
            self.assertTrue(_allowed(ok), ok)
        for bad in (
            "ros/share/other_pkg/package.xml",
            "ros/share/amr_bringup/web_static/sub/nested.js",
            "ros/share/amr_simulation/web_static/index.html",
            "ros/other/file.txt",
        ):
            self.assertFalse(_allowed(bad), bad)

        # Bad archive filename
        with self.assertRaisesRegex(ValueError, "archive name"):
            write_archive(self.staging, self.root / "bad-name.tar.gz", provider_records())

        # Missing required payload
        (self.staging / "ros/share/amr_bringup/web_static/index.html").unlink()
        with self.assertRaisesRegex(ValueError, "missing required"):
            write_archive(self.staging, self.archive, provider_records())
        (self.staging / "ros/share/amr_bringup/web_static/index.html").write_bytes(b"ok")

        # Non-directory parent & unsafe relative link traversal & missing target
        base = {k: {"sha256": "0" * 64, "executable": False} for k in self.files}
        with self.assertRaisesRegex(ValueError, "non-directory parent"):
            _validate_layout({**base, "ros/setup.bash/child": {"sha256": "0" * 64, "executable": False}})
        with self.assertRaisesRegex(ValueError, "unsafe link"):
            _validate_layout(
                {**base, "ros/lib/amr_bringup/simulation_operator": {"linkTarget": "../../../../etc/passwd"}}
            )
        with self.assertRaisesRegex(ValueError, "unsafe link traversal"):
            _validate_layout(
                {
                    **base,
                    "ros/lib/amr_bringup/simulation_operator": {
                        "linkTarget": "missing_dir/../simulation_profile"
                    },
                }
            )

        # Unsupported mode/type and missing manifest and manifest payload mismatch
        bad_tar = self.root / "amr-1.2.3.tar.gz"
        with tarfile.open(bad_tar, "w:gz") as out:
            m = tarfile.TarInfo("ros/setup.bash")
            m.mode = 0o777
            m.size = 1
            out.addfile(m, io.BytesIO(b"x"))
        ev = {"archiveSha256": hashlib.sha256(bad_tar.read_bytes()).hexdigest(), "manifestSha256": "0" * 64}
        with self.assertRaisesRegex(ValueError, "unsupported archive member"):
            verify_archive(bad_tar, ev)

        no_manifest = self.root / "amr-1.2.4.tar.gz"
        with tarfile.open(no_manifest, "w:gz") as out:
            for name, content in self.files.items():
                m = tarfile.TarInfo(name)
                m.mode = 0o755 if name.startswith("ros/lib/") else 0o644
                m.size = len(content)
                out.addfile(m, io.BytesIO(content))
        ev2 = {"archiveSha256": hashlib.sha256(no_manifest.read_bytes()).hexdigest(), "manifestSha256": "0" * 64}
        with self.assertRaisesRegex(ValueError, "manifest is missing"):
            verify_archive(no_manifest, ev2)

        mismatch = self.root / "amr-1.2.5.tar.gz"
        bad_manifest = json.dumps({"version": "1.2.5", "payloads": {}}).encode()
        with tarfile.open(mismatch, "w:gz") as out:
            for name, content in self.files.items():
                m = tarfile.TarInfo(name)
                m.mode = 0o755 if name.startswith("ros/lib/") else 0o644
                m.size = len(content)
                out.addfile(m, io.BytesIO(content))
            mm = tarfile.TarInfo("release-manifest.json")
            mm.mode = 0o644
            mm.size = len(bad_manifest)
            out.addfile(mm, io.BytesIO(bad_manifest))
        ev3 = {
            "archiveSha256": hashlib.sha256(mismatch.read_bytes()).hexdigest(),
            "manifestSha256": hashlib.sha256(bad_manifest).hexdigest(),
        }
        with self.assertRaisesRegex(ValueError, "does not describe"):
            verify_archive(mismatch, ev3)

