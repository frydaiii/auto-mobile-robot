"""Build a verified release from one qualified candidate, or verify a download."""

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tarfile
import tempfile

from scripts.release_archive import VERSION, verify_archive, write_archive
from scripts.release_evidence import FIRMWARE_FILES, fetch_qualification, validate_release_inputs

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = "release-evidence.json"
RELEASE_INPUT_PATHS = (
    ".github/workflows/amr-release.yml",
    "scripts",
    "tests",
    "docs/release-packaging.md",
    "README.md",
    "firmware/esp32_robot_controller",
    "ros2_ws/src",
    "ros2_ws/.coveragerc",
    "web-control-ui",
)


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def _load_records(path):
    with path.open(encoding="utf-8") as stream:
        value = json.load(stream, object_pairs_hook=_unique_object)
    if not isinstance(value, dict):
        raise ValueError(f"{path.name} must contain a JSON object")
    return value


def _require_clean_checkout(revision):
    checked_out = subprocess.check_output(
        ["git", "rev-parse", "HEAD"],
        cwd=ROOT,
        text=True,
    ).strip()
    if revision != checked_out:
        raise ValueError("release source must be the exact checked-out revision")
    dirty = subprocess.check_output(
        ["git", "status", "--porcelain", "--untracked-files=all", "--", *RELEASE_INPUT_PATHS],
        cwd=ROOT,
        text=True,
    )
    if dirty:
        raise ValueError("release source contains uncommitted production inputs")


def smoke_installed_ros(extraction):
    """Check the relocated install without the builder's overlay or Python path."""
    environment = {"PATH": "/usr/bin:/bin", "HOME": str(extraction), "LC_ALL": "C.UTF-8"}
    subprocess.run(
        [
            "/bin/bash",
            "-ec",
            '''
source /opt/ros/lyrical/setup.bash
prefix="$1"
source "$prefix/local_setup.bash"
for package in amr_bringup amr_description amr_simulation; do
    [[ "$(ros2 pkg prefix "$package")" == "$prefix" ]]
done
python3 -c "
from pathlib import Path
import sys
from amr_bringup import laptop_mapping_node

assert Path(laptop_mapping_node.__file__).resolve().is_relative_to(Path(sys.argv[1]))
laptop_mapping_node.load_laptop_mapping_config()
" "$prefix"
ros2 launch amr_bringup mapping.launch.py --show-args
ros2 launch amr_bringup web_control_simulation.launch.py --show-args
ros2 launch amr_bringup laptop_mapping.launch.py --show-args
ros2 launch amr_bringup simulation_profiles.launch.py --show-args
ros2 launch amr_bringup physical_mapping.launch.py --show-args
python3 -c "
import json, os, socket, subprocess, tempfile, time, urllib.request
from pathlib import Path

prefix = Path(os.sys.argv[1])
static_dir = prefix / 'share/amr_bringup/web_static'
assert (static_dir / 'index.html').is_file()
assert (static_dir / 'asset-manifest.json').is_file()
with socket.socket() as probe:
    probe.bind(('127.0.0.1', 0))
    port = probe.getsockname()[1]
with tempfile.TemporaryDirectory() as rt:
    os.chmod(rt, 0o700)
    proc = subprocess.Popen(
        [str(prefix / 'lib/amr_bringup/amr_web_gateway'),
         '--host', '127.0.0.1', '--port', str(port), '--profile', 'simulation',
         '--runtime-dir', rt, '--static-dir', str(static_dir)],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
    )
    try:
        deadline = time.monotonic() + 5.0
        while True:
            try:
                with urllib.request.urlopen(f'http://127.0.0.1:{port}/', timeout=1.0) as r:
                    assert r.status == 200
                    assert r.headers.get('Content-Security-Policy') == \"default-src 'self'\"
                with urllib.request.urlopen(f'http://127.0.0.1:{port}/api/v1/health', timeout=1.0) as r:
                    assert r.status == 200
                    data = json.loads(r.read().decode())
                    assert data['apiVersion'] == '1.0.0' and data['staticAssetsReady'] is True
                break
            except OSError:
                if time.monotonic() >= deadline:
                    raise
                time.sleep(0.05)
    finally:
        proc.terminate()
        proc.wait(timeout=5)
" "$prefix"
''',
            "amr-smoke",
            str(extraction / "ros"),
        ],
        cwd=extraction,
        env=environment,
        timeout=90,
        check=True,
    )


def _stage_qualified_checkout(private, firmware):
    outputs = private / "qualified-firmware"
    outputs.mkdir()
    for name, data in firmware.items():
        (outputs / name).write_bytes(data)
    (outputs / "firmware.sha256").write_text(
        "".join(f"{sha256(data).hexdigest()}  {name}\n" for name, data in firmware.items()),
        encoding="utf-8",
    )
    environment = dict(os.environ)
    environment.pop("GH_TOKEN", None)
    environment["AMR_BUILD_DIR"] = str(private / "build")
    subprocess.run(
        ["/bin/bash", "scripts/amr_release_checks.sh", "stage", str(outputs)],
        cwd=ROOT,
        env=environment,
        timeout=1800,
        check=True,
    )
    return private / "build/staging"


def _verify_qualified_firmware(manifest, hashes):
    if not isinstance(hashes, dict) or set(hashes) != set(FIRMWARE_FILES):
        raise ValueError("missing qualified C6 firmware digests")
    for name in FIRMWARE_FILES:
        payload = manifest["payloads"].get(f"firmware/{name}", {})
        if not re.fullmatch(r"[0-9a-f]{64}", str(hashes[name])) or payload.get("sha256") != hashes[name]:
            raise ValueError(f"archive does not contain the qualified C6 firmware: {name}")


def _build(args, smoke_test):
    if not re.fullmatch(VERSION, args.version):
        raise ValueError("release version must contain major, minor, and patch numbers")
    if not args.fixture and args.version.endswith("-fixture"):
        raise ValueError("release versions ending in -fixture are reserved for fixtures")
    version = args.version + "-fixture" if args.fixture else args.version
    identity = {"id": args.run_id, "attempt": args.run_attempt}
    if args.fixture:
        if args.input is None or args.staging is None:
            raise ValueError("fixture build requires --input and --staging")
        records = _load_records(args.input)
    else:
        _require_clean_checkout(args.revision)
        if args.input is not None or args.staging is not None:
            raise ValueError("--input and --staging are fixture only")
        records, firmware_hashes, qualification, firmware = fetch_qualification(args.revision, identity)
    providers = validate_release_inputs(records, args.revision, identity)
    args.output.mkdir(parents=True, exist_ok=True)
    name = f"amr-{version}"
    final = args.output / name
    if final.exists() or final.is_symlink():
        raise ValueError(f"release directory already exists: {final}")

    with tempfile.TemporaryDirectory(prefix=".candidate-", dir=args.output) as temporary:
        private = Path(temporary).resolve()
        candidate = private / "release"
        candidate.mkdir()
        archive = candidate / f"{name}.tar.gz"
        staging = args.staging if args.fixture else _stage_qualified_checkout(private, firmware)
        evidence = {
            **write_archive(staging, archive, providers),
            "version": version,
            "sourceRevision": args.revision,
            "runIdentity": identity,
            "fixture": args.fixture,
        }
        extracted = private / "extracted"
        manifest = verify_archive(archive, evidence, destination=extracted)
        if not args.fixture:
            _verify_qualified_firmware(manifest, firmware_hashes)
            evidence["qualification"] = {**qualification, "firmware": firmware_hashes}
        try:
            smoke_test(extracted)
        except (OSError, subprocess.SubprocessError) as error:
            raise ValueError(f"clean ROS smoke check failed: {error}") from error
        if not args.fixture:
            _require_clean_checkout(args.revision)
        (candidate / EVIDENCE).write_text(json.dumps(evidence, sort_keys=True, indent=2) + "\n", encoding="utf-8")
        # The same filesystem rename exposes the archive and evidence together.
        # A competing successful build leaves a nonempty directory and cannot be replaced.
        candidate.rename(final)
    return final


def _verify(args):
    evidence = _load_records(args.evidence)
    manifest = verify_archive(args.archive, evidence)
    if (
        evidence.get("version") != manifest["version"]
        or evidence.get("sourceRevision") != manifest.get("sourceRevision")
        or evidence.get("fixture") is not manifest["version"].endswith("-fixture")
    ):
        raise ValueError("release evidence identity differs from the internal manifest")
    validate_release_inputs(manifest.get("providers"), manifest.get("sourceRevision"), evidence.get("runIdentity"))
    if not evidence["fixture"]:
        qualification = evidence.get("qualification")
        required_keys = {"run", "providers", "reports", "testFirst"}
        if not isinstance(qualification, dict) or not required_keys <= qualification.keys():
            raise ValueError("production release qualification references are missing")
        _verify_qualified_firmware(manifest, qualification.get("firmware"))
    return manifest["sourceRevision"]


def main(argv=None, *, smoke_test=smoke_installed_ros):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    build = commands.add_parser("build", help="verify and assemble one candidate")
    build.add_argument("--output", required=True, type=Path)
    for option in ("input", "staging"):
        build.add_argument(f"--{option}", type=Path, help="fixture only")
    build.add_argument("--version", required=True)
    build.add_argument("--revision", default=os.environ.get("GITHUB_SHA"))
    build.add_argument("--run-id", default=os.environ.get("GITHUB_RUN_ID"))
    build.add_argument("--run-attempt", default=os.environ.get("GITHUB_RUN_ATTEMPT"))
    build.add_argument("--fixture", action="store_true", help="label a simulated candidate")
    verify = commands.add_parser("verify", help="check a download against its release evidence")
    verify.add_argument("archive", type=Path)
    verify.add_argument("evidence", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "build":
            print(_build(args, smoke_test))
        else:
            print(f"Verified source revision {_verify(args)}")
    except (ValueError, OSError, tarfile.TarError, subprocess.SubprocessError) as error:
        print(f"AMR release: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
