# Unit Test Instructions — `u4-launch-and-packaging`

## Authoritative Full Verification Command

Run from repository root `/home/manh/Desktop/Code/auto-mobile-robot`:

```bash
bash scripts/amr_release_checks.sh quick
```

## Component-Scoped Verification Commands

1. **Root Python `scripts/` (`>= 90%` branch coverage)**:
   ```bash
   python3 -m coverage run --branch --source=scripts -m unittest discover -s tests -v
   python3 -m coverage report --fail-under=90 -m
   ```
2. **Frontend `web-control-ui/` (`>= 90%` line, branch, and function coverage)**:
   ```bash
   node web-control-ui/scripts/build.mjs
   node web-control-ui/scripts/lint.mjs
   node web-control-ui/scripts/test.mjs
   ```
3. **ROS 2 Launch & `amr_bringup` Suite (`>= 90%` branch coverage)**:
   ```bash
   source /opt/ros/lyrical/setup.bash
   cd ros2_ws
   PYTHONPATH="src/amr_bringup:${PYTHONPATH:-}" python3 -m pytest src/amr_bringup/test/test_u4_web_control_launches.py -v
   ```
4. **C++17 Firmware Core & `amr_simulation` Host Coverage (`>= 90%` line coverage)**:
   - Executed automatically by `bash scripts/amr_release_checks.sh quick` via GCC `--coverage` + `ctest` + `gcov -t --json-format`.
5. **Offline Web Gateway HTTP Smoke Check**:
   - Executed automatically by `bash scripts/amr_release_checks.sh quick` (using `unshare --user --map-root-user --net` when kernel userns permits; mandatory with `AMR_REQUIRE_UNSHARE=1`).
