
# AMR release packaging and installation

The release workflow produces one versioned archive with the ROS software,
simulation assets, ESP32-S3 binaries, and commissioning instructions. The
download includes a matching release evidence file. Keep the two together for
verification and rollback.

## Build and qualify a candidate

Run the routine checks on Ubuntu 26.04 with ROS 2 Lyrical and the dependencies
in the [project prerequisites](../README.md). From the repository root:

```bash
AMR_BUILD_DIR=ros2_ws/build/release-quick bash scripts/amr_release_checks.sh quick
```

This builds the ROS overlay and native controller fixtures, runs the standard
regressions, and enforces the existing 90% application Python coverage
threshold with branch measurement. The routine suite reserves live simulation
and long-running qualification cases for the release workflow.

GitHub Actions runs the routine checks for pushes and pull requests. To qualify
a release, dispatch **AMR release verification** from the protected default
branch and enter a version such as `1.2.3`. The workflow uses that exact source
commit and requires all C4–C6 jobs to pass. It publishes the archive and
`release-evidence.json` together in the run's downloadable artifact.

Configure an isolated Ubuntu 26.04 x86-64 runner with the
`amr-qualification` label, ROS 2 Lyrical, ESP-IDF v6.1.1, the host build tools,
and working unprivileged network namespaces. Use a runner group restricted
to this workflow on the protected branch and restrict the
`amr-release-qualification` environment to that branch. For ESP-IDF, put
`idf.py` on PATH or set the runner service's `AMR_ESP_IDF_EXPORT` to the
SDK's `export.sh`. The runner needs no robot connection, NVS image, robot
key, or operator map storage. Do not register the commissioned robot host as
an untrusted PR runner.

C4 checks the shared interface and live simulated behavior. C5 verifies the
integrated mapping scenario with external networking unavailable, covering
the two-hour mapping workload and the agreed persistence and recovery
requirements. C6 builds the ESP32-S3 firmware and separately verifies the
two-hour transport workload with the software controller fixture. C5 and C6
have independent job timeouts. Each provider record carries its source
revision, run and attempt, toolchain, interface versions, and software outcomes.
Rerun all jobs together after a transient failure so the records belong to
the same attempt.

Production assembly retrieves the qualification records from the
`frydaiii/auto-mobile-robot` GitHub Actions API. It checks the dispatched
workflow, branch, source revision, current attempt, and successful provider
jobs. It checks each downloaded Actions artifact against GitHub's SHA-256
and binds all three firmware binaries in the archive to the C6 artifact.
The packaging job rebuilds the ROS install from the checked-out commit.
Caller-provided records and staging directories are reserved for
`--fixture` builds.
[GitHub Actions artifact API](https://docs.github.com/en/rest/actions/artifacts)

Each job uploads the reports it has produced when a check fails. Reports
include machine-readable check outcomes, available JUnit files, and the
branch-aware coverage result. Release evidence points to those run-scoped
reports and to the test-first record at the release commit.

The release requires the provider-owned
`ros2_ws/src/amr_bringup/test/test_u2_laptop_mapping_live_acceptance.py`
entry. It is currently absent, so the candidate job fails before publication.
The existing C5 fixture tests and the historical C6 transport result cover
different scenarios. Neither supplies current candidate C5 live-mapping
evidence. A current ESP32-S3 build and supervised hardware results also need
their own evidence. A failed or incomplete candidate leaves previous successful
artifacts available within their retention window.
[Workflow artifact retention](https://docs.github.com/en/actions/tutorials/store-and-share-data)

## Verify and install the download

Use the verifier from the reviewed source checkout. Replace the example
version and download directory with your own:

```bash
download="$HOME/Downloads/amr-1.2.3"
python3 -m scripts.amr_release verify \
  "$download/amr-1.2.3.tar.gz" "$download/release-evidence.json"
```

The offline verifier checks the archive and internal manifest SHA-256 values,
the payload hashes, the executable modes, the contained link targets, and
the released firmware digests. It relies on the GitHub Actions download for
provenance. Get both files from the successful run and compare the reported
source revision with that run. Matching hashes from a different channel
establish file integrity only. An archive marked `-fixture` represents a
packaging exercise.

After verification, extract into a new versioned directory:

```bash
mkdir -p "$HOME/amr"
mkdir "$HOME/amr/1.2.3"
tar -xzf "$download/amr-1.2.3.tar.gz" -C "$HOME/amr/1.2.3"
source /opt/ros/lyrical/setup.bash
source "$HOME/amr/1.2.3/ros/local_setup.bash"
ros2 pkg prefix amr_bringup
ros2 launch amr_bringup mapping.launch.py
```

The simulation starts when the operator runs the last command. Use the
[manual simulation and map export instructions](../README.md) for driving
and observing the map. For the other entry points, check arguments without
starting a node:

```bash
ros2 launch amr_bringup web_control_simulation.launch.py --show-args
ros2 launch amr_bringup laptop_mapping.launch.py --show-args
ros2 launch amr_bringup simulation_profiles.launch.py --show-args
ros2 launch amr_bringup physical_mapping.launch.py --show-args
```

## Prepare a physical commissioning session

Read `docs/COMMISSIONING.md` in the archive or the
[ESP32-S3 commissioning guide](../firmware/esp32_robot_controller/COMMISSIONING.md)
from the corresponding source revision. The packaged binaries use the
disabled-motion default. The operator verifies the pinout and board
configuration, provisions credentials locally, and chooses when to flash and
launch. Preserve existing NVS data when using compatible firmware updates.
Keep Wi-Fi credentials, the shared key, and personal map data outside the
installation.

The commissioning guide lists separate supervised checks for Wi-Fi, sensor
timing, wheel output, and stopping. Record those results against the actual
robot, source revision, and interface versions. Software fixtures leave
those physical checks pending.

Keep a local copy of each known-good archive and matching evidence before
the CI artifact expires. To roll back, stop the current installation,
verify the older archive, and source its versioned ROS overlay in a clean
terminal. Restore its compatible firmware only through the supervised
commissioning procedure.

## Test-first evidence

| Packaging check | Red | Green |
|---|---|---|
| Qualification intake | The release CLI accepted a caller-authored passing record when the checkout revision matched. | Production accepts provider results only from the GitHub qualification API. Fixture input remains available with an explicit fixture marker. |
| Firmware binding | The CLI had no production path to compare the staged firmware with authenticated C6 output. | The production smoke fixture rejects altered or missing required firmware before promotion. |
| Supervised outcomes | The evidence validator accepted C6 records that omitted any one of the four supervised checks. | Each omission now fails validation. The software producer records all four outcomes as pending. |

Run the focused regression set from the project root.

```bash
python3 -m unittest discover -s tests -p 'test_release_*.py' -v
```
