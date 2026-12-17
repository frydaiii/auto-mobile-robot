# Unit Test Instructions — `u2-web-control-gateway`

## Unit-Scoped Test & Coverage Commands

Run from `/home/manh/Desktop/Code/auto-mobile-robot/ros2_ws` after sourcing ROS 2 and adding `src/amr_bringup` to `PYTHONPATH` (or sourcing the built colcon overlay):

```bash
source /opt/ros/lyrical/setup.bash
PYTHONPATH="src/amr_bringup:${PYTHONPATH:-}" python3 -m pytest \
    src/amr_bringup/test/test_u2_web_control_ipc.py \
    src/amr_bringup/test/test_u2_web_control_projector.py \
    src/amr_bringup/test/test_u2_web_control_coordinator.py \
    src/amr_bringup/test/test_u2_web_control_server.py
```

Full coverage verification:

```bash
bash scripts/amr_release_checks.sh quick
```

## Coverage Expectations

- `ros2_ws/.coveragerc` (`branch = True`, `fail_under = 90`) must pass with `>= 90%` branch coverage across `amr_bringup` and each new module in `ros2_ws/src/amr_bringup/amr_bringup/web_control/`.
- Zero external network calls; all HTTP/WS and Unix IPC tests run on loopback (`127.0.0.1` ephemeral port) and `tmp_path` (`0700` Unix sockets).
