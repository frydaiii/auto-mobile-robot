#!/usr/bin/env bash
set -e
mode="${1:-launch}"
if [[ $# -gt 0 ]]; then shift; fi
case "$mode" in
  launch|web|keyboard) ;;
  *) echo 'Usage: bash run.sh [web|launch|keyboard] [ROS arguments...]' >&2; exit 2 ;;
esac
amr_repo_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../../../.." && pwd)"
amr_run_workspace="${AMR_WORKSPACE:-$amr_repo_root/ros2_ws}"
amr_ros_setup="${AMR_ROS_SETUP:-/opt/ros/lyrical/setup.bash}"
if [[ ! -f "$amr_ros_setup" ]]; then
  echo "ROS setup missing at $amr_ros_setup. Install ROS first (see README)." >&2
  exit 1
fi
source "$amr_ros_setup"
if [[ "$mode" == web && -f "$amr_repo_root/web-control-ui/scripts/build.mjs" ]] && command -v node >/dev/null 2>&1; then
  node "$amr_repo_root/web-control-ui/scripts/build.mjs"
  mkdir -p "$amr_run_workspace/src/amr_bringup/web_static"
  cp -f "$amr_repo_root/web-control-ui/dist/"{index.html,styles.css,app.js,asset-manifest.json} \
    "$amr_run_workspace/src/amr_bringup/web_static/"
fi
cd -- "$amr_run_workspace"
if [[ "$mode" == launch || "$mode" == web ]]; then
  colcon build --symlink-install
elif [[ ! -f install/setup.bash ]]; then
  echo "Workspace setup missing. Run run.sh launch or run.sh web first to build $amr_run_workspace." >&2
  exit 1
fi
source install/setup.bash
if [[ "$mode" == web ]]; then
  export QT_QPA_PLATFORM="${QT_QPA_PLATFORM:-xcb}"
  export ROS_AUTOMATIC_DISCOVERY_RANGE="${ROS_AUTOMATIC_DISCOVERY_RANGE:-LOCALHOST}"
  exec ros2 launch amr_bringup web_control_simulation.launch.py "$@"
elif [[ "$mode" == launch ]]; then
  # WSL RViz needs X11; allow an explicit platform override.
  export QT_QPA_PLATFORM="${QT_QPA_PLATFORM:-xcb}"
  exec ros2 launch amr_bringup mapping.launch.py "$@"
else
  printf '\033]0;AMR keyboard driving\007'
  exec ros2 run teleop_twist_keyboard teleop_twist_keyboard --ros-args \
    -p use_sim_time:=true -p stamped:=false -p speed:=0.15 -p turn:=0.6 \
    -p repeat_rate:=10.0 -p key_timeout:=0.2 "$@"
fi
