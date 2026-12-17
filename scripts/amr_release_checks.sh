#!/usr/bin/env bash
set -eo pipefail

repo="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
default_work="$repo/ros2_ws/build/amr-release"
if [[ -n "${RUNNER_TEMP:-}" ]]; then
    default_work="$RUNNER_TEMP/amr-$GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT-$GITHUB_JOB"
fi
work="$(realpath -m -- "${AMR_BUILD_DIR:-$default_work}")"
reports="$work/reports"
firmware="$repo/firmware/esp32_robot_controller"
ros_tests="$repo/ros2_ws/src/amr_bringup/test"
cd "$repo"
export ROS_DOMAIN_ID="${ROS_DOMAIN_ID:-87}"
export ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST

fail() {
    printf 'AMR release checks: %s\n' "$*" >&2
    exit 1
}

base_ros() {
    unset AMENT_PREFIX_PATH CMAKE_PREFIX_PATH COLCON_PREFIX_PATH PYTHONPATH
    # shellcheck source=/dev/null
    source /opt/ros/lyrical/setup.bash
}

build_ros() {
    local install="$1"
    local base_dir="${ros_work_base:-$work}"
    shift
    base_ros
    colcon --log-base "$base_dir/log" build --base-paths "${source_root:-ros2_ws/src}" \
        --build-base "$base_dir/build" --install-base "$install" --merge-install "$@"
    # shellcheck source=/dev/null
    source "$install/local_setup.bash"
}

build_release_ros() (
    local_install="$1"
    source_checkout="$(mktemp -d "$work/.source-XXXXXXXX")"
    trap 'rm -rf -- "$source_checkout"' EXIT
    git archive HEAD ros2_ws/src web-control-ui | tar -xf - -C "$source_checkout"
    if [[ -f "$source_checkout/web-control-ui/scripts/build.mjs" ]]; then
        command -v node >/dev/null || fail "node is required to build web-control-ui release assets"
        node "$source_checkout/web-control-ui/scripts/build.mjs"
        mkdir -p "$source_checkout/ros2_ws/src/amr_bringup/web_static"
        cp -f "$source_checkout/web-control-ui/dist/"{index.html,styles.css,app.js,asset-manifest.json} \
            "$source_checkout/ros2_ws/src/amr_bringup/web_static/"
    fi
    source_root="$source_checkout/ros2_ws/src"
    ros_work_base="$source_checkout"
    build_ros "$local_install"

    # A regular colcon install moves the Python module away from this
    # repository-relative default config path. Keep the lookup relocatable.
    python_version="$(python3 -c 'import sys; print(f"python{sys.version_info.major}.{sys.version_info.minor}")')"
    config="$local_install/lib/$python_version/site-packages/config"
    shared="$local_install/share/amr_bringup/config/laptop_mapping.yaml"
    [[ -f "$shared" ]] || fail "the packaged laptop mapping configuration is missing"
    mkdir -p "$config"
    ln -s -- "$(realpath --relative-to="$config" "$shared")" "$config/laptop_mapping.yaml"
)

build_host() {
    cmake -S "$firmware/host" -B "$firmware/build/host"
    cmake --build "$firmware/build/host"
    ctest --test-dir "$firmware/build/host" --output-on-failure \
        --output-junit "$reports/firmware-host.xml" \
        --no-tests=error -R '^u3_(codec|controller|acquisition|endpoint)$'
}

web_ui_tests() {
    command -v node >/dev/null || fail "node is required to build, lint, and test web-control-ui"
    node "$repo/web-control-ui/scripts/build.mjs"
    node "$repo/web-control-ui/scripts/lint.mjs"
    node "$repo/web-control-ui/scripts/test.mjs"
    mkdir -p "$repo/ros2_ws/src/amr_bringup/web_static"
    cp -f "$repo/web-control-ui/dist/"{index.html,styles.css,app.js,asset-manifest.json} \
        "$repo/ros2_ws/src/amr_bringup/web_static/"
}

cpp_coverage() {
    local fw_cov="$work/cpp-cov/firmware"
    local sim_cov="$work/cpp-cov/amr_simulation"
    rm -rf -- "$fw_cov" "$sim_cov"
    cmake -S "$firmware/host" -B "$fw_cov" -DCMAKE_CXX_FLAGS="--coverage -O0"
    cmake --build "$fw_cov"
    ctest --test-dir "$fw_cov" --output-on-failure --no-tests=error \
        -R '^u3_(codec|controller|acquisition|endpoint)$'
    cmake -S "$repo/ros2_ws/src/amr_simulation/test" -B "$sim_cov" -DCMAKE_CXX_FLAGS="--coverage -O0"
    cmake --build "$sim_cov"
    ctest --test-dir "$sim_cov" --output-on-failure --no-tests=error -R '^u4_amr_simulation$'
    python3 -c '
import glob, json, os, subprocess, sys
from pathlib import Path

fw_dir, sim_dir, report_path = sys.argv[1:]

def measure(build_dir, needle, label):
    by_file = {}
    for gcno in sorted(glob.glob(f"{build_dir}/CMakeFiles/*.dir/*.gcno")):
        if "robot_fixture" in gcno:
            continue
        out = subprocess.check_output(["gcov", "-t", "--json-format", gcno], text=True, cwd=build_dir)
        for line in out.splitlines():
            if not line.strip().startswith("{"):
                continue
            data = json.loads(line)
            for item in data.get("files", []):
                if needle not in item["file"]:
                    continue
                slot = by_file.setdefault(item["file"], {})
                for ln in item.get("lines", []):
                    num = ln["line_number"]
                    slot[num] = slot.get(num, 0) + ln["count"]
    files = {}
    tot = cov = 0
    for name, lines in sorted(by_file.items()):
        c = sum(1 for v in lines.values() if v > 0)
        t = len(lines)
        tot += t
        cov += c
        files[os.path.basename(name)] = {"covered": c, "total": t, "percent": round(100.0 * c / t, 2) if t else 0.0}
        print(f"[{label}] {os.path.basename(name):22s} {c:3d}/{t:3d} ({100.0 * c / t:5.1f}%)")
    pct = round(100.0 * cov / tot, 2) if tot else 0.0
    print(f"[{label}] TOTAL                  {cov:3d}/{tot:3d} ({pct:5.2f}%)")
    return {"covered": cov, "total": tot, "percent": pct, "files": files}

summary = {
    "firmware": measure(fw_dir, "firmware/esp32_robot_controller/core/", "firmware"),
    "amr_simulation": measure(sim_dir, "amr_simulation/include/amr_simulation/", "amr_simulation"),
}
Path(report_path).write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
for key, item in summary.items():
    pct_val = item["percent"]
    if item["total"] == 0 or pct_val < 90.0:
        sys.exit(f"C++ {key} coverage {pct_val}% is below 90.0%")
' "$fw_cov" "$sim_cov" "$reports/cpp-coverage.json"
}

web_offline_smoke() {
    local install="$1"
    local smoke_script
    smoke_script='
import json, os, socket, subprocess, sys, tempfile, time, urllib.request
from pathlib import Path

prefix, report_path, isolated = sys.argv[1:]
static_dir = Path(prefix) / "share/amr_bringup/web_static"
assert (static_dir / "index.html").is_file(), "missing staged index.html"
assert (static_dir / "asset-manifest.json").is_file(), "missing staged asset-manifest.json"
with socket.socket() as probe:
    probe.bind(("127.0.0.1", 0))
    port = probe.getsockname()[1]
with tempfile.TemporaryDirectory() as rt:
    os.chmod(rt, 0o700)
    proc = subprocess.Popen(
        [str(Path(prefix) / "lib/amr_bringup/amr_web_gateway"),
         "--host", "127.0.0.1", "--port", str(port), "--profile", "simulation",
         "--runtime-dir", rt, "--static-dir", str(static_dir)],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
    )
    try:
        deadline = time.monotonic() + 5.0
        while True:
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=1.0) as resp:
                    assert resp.status == 200
                    assert resp.headers.get("Content-Security-Policy") == "default-src '\''self'\''"
                    assert resp.headers.get("X-Content-Type-Options") == "nosniff"
                    body = resp.read().decode("utf-8")
                    assert "AMR" in body
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/v1/health", timeout=1.0) as resp:
                    assert resp.status == 200
                    assert resp.headers.get("Cache-Control") == "no-store"
                    health = json.loads(resp.read().decode("utf-8"))
                    assert health["apiVersion"] == "1.0.0" and health["staticAssetsReady"] is True
                break
            except OSError:
                if time.monotonic() >= deadline:
                    raise
                time.sleep(0.05)
    finally:
        proc.terminate()
        stdout_text, _ = proc.communicate(timeout=5)
        assert proc.returncode == 0, f"gateway exited with {proc.returncode}"
        assert f"http://localhost:{port}/" in stdout_text
Path(report_path).write_text(
    json.dumps({"passed": True, "networkNamespaceIsolated": isolated == "true", "port": port}, indent=2) + "\n",
    encoding="utf-8",
)
print(f"Offline web gateway smoke OK (unshare_net={isolated}, port={port})")
'
    if unshare --user --map-root-user --net true 2>/dev/null; then
        unshare --user --map-root-user --net bash -ec 'ip link set lo up; exec "$@"' \
            amr-web-smoke python3 -c "$smoke_script" "$install" "$reports/web-smoke.json" "true"
    elif [[ "${AMR_REQUIRE_UNSHARE:-0}" == "1" ]]; then
        fail "AMR_REQUIRE_UNSHARE=1 but unprivileged network namespaces are unavailable"
    else
        printf 'AMR release checks: unshare --net unavailable on this host; running loopback-only offline smoke\n'
        python3 -c "$smoke_script" "$install" "$reports/web-smoke.json" "false"
    fi
}

coverage() (
    cd "$repo/ros2_ws"
    export COVERAGE_FILE="$work/.coverage"
    test_status=0
    python3 -m coverage run -m pytest --junitxml="$reports/coverage-pytest.xml" \
        src/amr_bringup/test || test_status=$?
    python3 -m coverage json -o "$reports/coverage.json"
    python3 -m coverage report
    return "$test_status"
)

repo_tests() {
    local cov_file="$work/.coverage-scripts"
    rm -f -- "$cov_file"
    python3 -c '
import json, sys, unittest
from pathlib import Path
import coverage

report_path, cov_file = sys.argv[1:]
cov = coverage.Coverage(data_file=cov_file, branch=True, source=["scripts"])
cov.start()
result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.discover("tests"))
cov.stop()
cov.save()
summary = {
    "tests": result.testsRun, "failures": len(result.failures), "errors": len(result.errors),
    "skipped": len(result.skipped), "passed": result.wasSuccessful(),
}
Path(report_path).write_text(json.dumps(summary) + "\n", encoding="utf-8")
sys.exit(not result.wasSuccessful())
' "$reports/repository-tests.json" "$cov_file"
    python3 -m coverage json --data-file="$cov_file" -o "$reports/scripts-coverage.json"
    python3 -m coverage report --data-file="$cov_file" --fail-under=90
}

write_status() {
    local status="$1"
    python3 -c '
import json, os, subprocess, sys
from pathlib import Path

status, mode, report = sys.argv[1:]
identity = {"id": os.environ.get("GITHUB_RUN_ID"), "attempt": os.environ.get("GITHUB_RUN_ATTEMPT")}
outcome = {
    "check": mode, "exitCode": int(status), "outcome": "passed" if status == "0" else "failed",
    "sourceRevision": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
    "runIdentity": identity,
}
Path(report).write_text(json.dumps(outcome) + "\n", encoding="utf-8")
' "$status" "$mode" "$reports/status.json" || printf 'Could not record check status\n' >&2
    exit "$status"
}

verify_required_result() {
    python3 -c '
import sys
from xml.etree import ElementTree
cases = list(ElementTree.parse(sys.argv[1]).getroot().iter("testcase"))
if not cases or any(item.find(flag) is not None
                    for item in cases for flag in ("error", "failure", "skipped")):
    sys.exit("A required release check did not run successfully")
' "$1"
}

required_tests() {
    local result="$1"
    shift
    python3 -m pytest --junitxml="$result" "$@"
    verify_required_result "$result"
}

provider_record() {
    if [[ "${GITHUB_ACTIONS:-}" != true ]]; then
        printf '%s diagnostics passed. Release evidence is issued by the qualification workflow.\n' "$1"
        return
    fi
    # shellcheck disable=SC2016
    python3 -c '
import json, os, platform, subprocess, sys
from pathlib import Path
from scripts.release_evidence import PHYSICAL_CHECKS, PROVIDERS

name, directory = sys.argv[1:]
unit, profile, interfaces, checks, outputs = PROVIDERS[name]
versions = dict.fromkeys(interfaces, "1.0.0")
revision = os.environ["GITHUB_SHA"]
identity = {"id": os.environ["GITHUB_RUN_ID"], "attempt": os.environ["GITHUB_RUN_ATTEMPT"]}
environment = f"{platform.platform()} / {platform.machine()}"
versions_installed = subprocess.check_output(
    ["dpkg-query", "-W", "-f=${binary:Package}=${Version}\n",
     "ros-lyrical-ros-base", "python3-colcon-core"], text=True,
).splitlines()
toolchain = ", ".join([environment, f"Python {platform.python_version()}", *versions_installed])
if name == "C6":
    toolchain += ", CMake C++17, ESP-IDF v6.1.1"

def result(check, where, outcome):
    return {
        "check": check, "profile": profile, "environment": where,
        "sourceRevision": revision, "interfaceVersions": versions, "outcome": outcome,
    }

records = [dict(result(check, environment, "passed"), runIdentity=identity) for check in checks]
if name == "C6":
    records.extend(result(check, "physical-robot", "pending-physical-check")
                   for check in PHYSICAL_CHECKS)
source = {
    "version": "1.0", "unit": unit, "profile": profile, "sourceRevision": revision,
    "toolchain": toolchain,
    "interfaceVersions": versions, "buildEntry": f"bash scripts/amr_release_checks.sh {name.lower()}",
    "verificationEntries": checks, "outputs": outputs, "evidence": records,
}
Path(directory, name + ".json").write_text(json.dumps(source, indent=2) + "\n", encoding="utf-8")
' "$1" "$work"
}

activate_idf() {
    if [[ -n "${AMR_ESP_IDF_EXPORT:-}" ]]; then
        # shellcheck source=/dev/null
        source "$AMR_ESP_IDF_EXPORT"
    fi
    command -v idf.py >/dev/null || fail "activate ESP-IDF v6.1.1 before C6"
    [[ "$(idf.py --version)" == "ESP-IDF v6.1.1" ]] || fail "C6 requires ESP-IDF v6.1.1"
}

install_ros() {
    local package="$work/ros2-apt-source.deb"
    curl --fail --silent --show-error --location --retry 2 \
        --output "$package" \
        https://github.com/ros-infrastructure/ros-apt-source/releases/download/1.3.0/ros2-apt-source_1.3.0.resolute_all.deb
    printf '%s  %s\n' \
        e70bc980395f4a3b366b9c5e7f8f9b4d63a4064fb115f6ff3bc52f7faa02ef69 "$package" \
        | sha256sum --check --strict
    sudo dpkg -i "$package"
    sudo apt-get update
    sudo apt-get install -y \
        ros-lyrical-desktop ros-lyrical-ros-gz ros-lyrical-slam-toolbox \
        ros-lyrical-teleop-twist-keyboard ros-lyrical-nav2-map-server ros-lyrical-xacro \
        python3-colcon-common-extensions python3-pytest python3-coverage \
        cmake g++ libssl-dev libegl-mesa0 mesa-vulkan-drivers nodejs
}

case "${1:-}" in
    install-ros|quick|c4|c5|c6|stage) ;;
    *) fail "usage: bash scripts/amr_release_checks.sh {install-ros|quick|c4|c5|c6|stage [C6 outputs directory]}" ;;
esac
mkdir -p -- "$work"
mode="$1"
case "$mode" in
    quick|c4|c5|c6)
        mkdir -p -- "$reports"
        trap 'write_status "$?"' EXIT
        ;;
esac

case "$1" in
    install-ros)
        install_ros
        ;;
    quick)
        repo_tests
        web_ui_tests
        build_host
        cpp_coverage
        build_ros "$work/ros" --symlink-install
        test_status=0
        colcon --log-base "$work/log" test --base-paths ros2_ws/src \
            --build-base "$work/build" --install-base "$work/ros" --merge-install \
            --python-testing pytest --return-code-on-test-failure || test_status=$?
        if [[ -f "$work/build/amr_bringup/pytest.xml" ]]; then
            cp -- "$work/build/amr_bringup/pytest.xml" "$reports/colcon-pytest.xml"
        fi
        if (( test_status != 0 )); then
            exit "$test_status"
        fi
        colcon test-result --test-result-base "$work/build" --verbose
        coverage
        web_offline_smoke "$work/ros"
        ;;
    c4)
        build_ros "$work/ros" --symlink-install
        export AMR_U1_LIVE=1 LIBGL_ALWAYS_SOFTWARE=1
        required_tests "$reports/conformance.xml" \
            "$ros_tests/test_simulation_adapter.py" "$ros_tests/test_simulation_mode_gate.py"
        required_tests "$reports/manual.xml" "$ros_tests/test_mapping_launch.py" \
            "$ros_tests/test_simulation_profile.py::test_simulation_profile_launches_and_switches_with_live_feedback"
        required_tests "$reports/bumper.xml" \
            "$ros_tests/test_simulation_profile.py::test_simulation_profile_publishes_observations_and_honors_bumper" \
            "$ros_tests/test_simulation_profile.py::test_simulation_profile_applies_receiver_stop_after_gate_loss"
        provider_record C4
        ;;
    c5)
        acceptance="$ros_tests/test_u2_laptop_mapping_live_acceptance.py"
        [[ -f "$acceptance" ]] || fail "C5 integrated live mapping and two-hour acceptance entry is unavailable"
        build_host
        build_ros "$work/ros" --symlink-install
        coverage
        started=$SECONDS
        unshare --user --map-root-user --net bash -ec 'ip link set lo up; exec "$@"' \
            amr-offline python3 -m pytest --junitxml="$reports/integrated-mapping.xml" "$acceptance"
        verify_required_result "$reports/integrated-mapping.xml"
        (( SECONDS - started >= 7200 )) || fail "C5 qualification must exercise the full two-hour mapping workload"
        provider_record C5
        ;;
    c6)
        build_host
        build_ros "$work/ros" --symlink-install
        activate_idf
        idf.py -C "$firmware" -B "$work/esp32" -D "SDKCONFIG=$work/esp32-sdkconfig" build
        cp -- "$work/esp32/amr_robot_controller.bin" "$work/"
        cp -- "$work/esp32/bootloader/bootloader.bin" "$work/"
        cp -- "$work/esp32/partition_table/partition-table.bin" "$work/"
        (cd "$work" && sha256sum amr_robot_controller.bin bootloader.bin partition-table.bin > "$reports/firmware.sha256")
        required_tests "$reports/physical-profile.xml" "$ros_tests/test_u3_physical_profile.py"
        export AMR_RUN_ENDURANCE=1
        required_tests "$reports/physical-link.xml" "$ros_tests/test_u3_physical_link.py" \
            "$ros_tests/test_u3_physical_integration.py"
        provider_record C6
        ;;
    stage)
        [[ $# == 2 ]] || fail "stage requires the C6 outputs directory"
        outputs="$(realpath -- "$2")"
        # Rebuild the overlay without symlinks into the source tree.
        staging="$work/staging"
        [[ ! -e "$staging" ]] || fail "use a fresh build directory for release staging"
        build_release_ros "$staging/ros"
        mkdir -p "$staging/firmware" "$staging/docs"
        (cd "$outputs" && sha256sum --strict --check firmware.sha256)
        cp -- "$outputs/"{amr_robot_controller.bin,bootloader.bin,partition-table.bin} "$staging/firmware/"
        cp -- "$firmware/COMMISSIONING.md" docs/release-packaging.md "$staging/docs/"
        cp -- README.md "$staging/"
        ;;
esac
