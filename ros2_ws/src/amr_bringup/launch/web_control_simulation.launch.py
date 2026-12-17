"""Unified primary simulation launch with Gazebo Sim, SimulationProfile, LaptopMapping, SLAM, and Web Control UI."""

import os
from pathlib import Path
import tempfile

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription, OpaqueFunction
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def _ensure_private_dir(raw_path: str, prefix: str) -> Path:
    if not raw_path:
        created = Path(tempfile.mkdtemp(prefix=prefix))
        os.chmod(created, 0o700)
        return created
    target = Path(raw_path)
    if (
        not target.is_absolute()
        or not target.is_dir()
        or target.is_symlink()
        or target.stat().st_uid != os.getuid()
        or target.stat().st_mode & 0o077
    ):
        raise ValueError(f'{prefix} directory must be an absolute, owner-only directory (0700)')
    return target


def launch_setup(context):
    bringup_share = Path(get_package_share_directory('amr_bringup'))
    runtime = _ensure_private_dir(LaunchConfiguration('runtime_dir').perform(context), 'amr-web-rt-')
    map_root = _ensure_private_dir(LaunchConfiguration('map_root').perform(context), 'amr-web-maps-')
    gui = LaunchConfiguration('gui').perform(context)
    rviz = LaunchConfiguration('rviz').perform(context)
    hardware_config = LaunchConfiguration('hardware_config').perform(context)
    web_host = LaunchConfiguration('web_host').perform(context)
    web_port = LaunchConfiguration('web_port').perform(context)
    web_static_dir = LaunchConfiguration('web_static_dir').perform(context)
    if not web_static_dir:
        web_static_dir = str(bringup_share / 'web_static')

    return [
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(str(bringup_share / 'launch' / 'simulation_profiles.launch.py')),
            launch_arguments={
                'runtime_dir': str(runtime),
                'gui': gui,
                'hardware_config': hardware_config,
                'startup_mode': 'autonomous',
            }.items(),
        ),
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(str(bringup_share / 'launch' / 'laptop_mapping.launch.py')),
            launch_arguments={
                'runtime_dir': str(runtime),
                'map_root': str(map_root),
                'profile_id': 'simulation',
                'with_sim': 'false',
                'with_slam': 'true',
                'with_web_gateway': 'false',
                'rviz': rviz,
                'gui': gui,
            }.items(),
        ),
        Node(
            package='amr_bringup',
            executable='amr_web_gateway',
            name='amr_web_gateway',
            arguments=[
                '--host',
                web_host,
                '--port',
                web_port,
                '--profile',
                'simulation',
                '--runtime-dir',
                str(runtime),
                '--static-dir',
                web_static_dir,
                '--startup-mode',
                'autonomous',
            ],
            additional_env={'ROS_AUTOMATIC_DISCOVERY_RANGE': 'LOCALHOST'},
            output='screen',
        ),
    ]


def generate_launch_description() -> LaunchDescription:
    bringup_root = Path(__file__).resolve().parents[1]
    default_hw = str(bringup_root / 'config' / 'hardware.yaml')
    default_static = str(bringup_root / 'web_static')
    return LaunchDescription(
        [
            DeclareLaunchArgument('gui', default_value='true', choices=['true', 'false']),
            DeclareLaunchArgument('rviz', default_value='false', choices=['true', 'false']),
            DeclareLaunchArgument('runtime_dir', default_value='', description='Owner-only 0700 IPC directory'),
            DeclareLaunchArgument('map_root', default_value='', description='Owner-only 0700 map store directory'),
            DeclareLaunchArgument('hardware_config', default_value=default_hw),
            DeclareLaunchArgument('web_host', default_value='0.0.0.0'),
            DeclareLaunchArgument('web_port', default_value='8080'),
            DeclareLaunchArgument('web_static_dir', default_value=default_static),
            OpaqueFunction(function=launch_setup),
        ]
    )
