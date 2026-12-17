"""Opt-in U2 laptop mapping launch description with private runtime and map store validation."""

import os
from pathlib import Path

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription, OpaqueFunction
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def validate_runtime_dir(path: str | Path) -> Path:
    runtime = Path(path)
    if (
        not runtime.is_absolute()
        or not runtime.is_dir()
        or runtime.is_symlink()
        or runtime.stat().st_uid != os.getuid()
        or runtime.stat().st_mode & 0o077
    ):
        raise ValueError('runtime_dir must be an absolute, owner-only directory (0700)')
    return runtime


def launch_setup(context):
    runtime = validate_runtime_dir(LaunchConfiguration('runtime_dir').perform(context))
    map_root = LaunchConfiguration('map_root').perform(context)
    profile_id = LaunchConfiguration('profile_id').perform(context)
    config_file = LaunchConfiguration('config_file').perform(context)
    with_slam = context.launch_configurations.get('with_slam', 'false').lower() == 'true'
    with_sim = context.launch_configurations.get('with_sim', 'false').lower() == 'true'
    with_nav2_planner = context.launch_configurations.get('with_nav2_planner', 'false').lower() == 'true'
    nav2_params_file = context.launch_configurations.get(
        'nav2_params_file',
        str(Path(get_package_share_directory('amr_bringup')) / 'config' / 'nav2_planner.yaml'),
    )
    rviz = context.launch_configurations.get('rviz', 'false').lower() == 'true'
    gui = context.launch_configurations.get('gui', 'false').lower()
    with_web_gateway = context.launch_configurations.get('with_web_gateway', 'false').lower() == 'true'
    web_host = context.launch_configurations.get('web_host', '0.0.0.0')
    web_port = context.launch_configurations.get('web_port', '8080')
    bringup_share = Path(get_package_share_directory('amr_bringup'))
    web_static_dir = context.launch_configurations.get('web_static_dir', str(bringup_share / 'web_static'))
    actions = [
        Node(
            package='amr_bringup',
            executable='laptop_mapping',
            name='laptop_mapping',
            arguments=[
                '--runtime-dir',
                str(runtime),
                '--map-root',
                map_root,
                '--profile-id',
                profile_id,
                '--config',
                config_file,
                '--use-ros',
            ],
            output='screen',
        ),
    ]
    if with_sim:
        actions.append(
            IncludeLaunchDescription(
                PythonLaunchDescriptionSource(str(bringup_share / 'launch' / 'simulation_profiles.launch.py')),
                launch_arguments={
                    'runtime_dir': str(runtime),
                    'gui': gui,
                }.items(),
            )
        )
    if with_slam:
        slam_share = Path(get_package_share_directory('slam_toolbox'))
        actions.append(
            IncludeLaunchDescription(
                PythonLaunchDescriptionSource(str(slam_share / 'launch' / 'online_async_launch.py')),
                launch_arguments={
                    'use_sim_time': 'true',
                    'slam_params_file': str(bringup_share / 'config' / 'slam.yaml'),
                }.items(),
            )
        )
    if with_nav2_planner:
        actions.append(
            IncludeLaunchDescription(
                PythonLaunchDescriptionSource(str(bringup_share / 'launch' / 'nav2_planner.launch.py')),
                launch_arguments={
                    'use_sim_time': 'true' if profile_id == 'simulation' else 'false',
                    'nav2_params_file': nav2_params_file,
                }.items(),
            )
        )
    if rviz:
        actions.append(
            Node(
                package='rviz2',
                executable='rviz2',
                arguments=['-d', str(bringup_share / 'config' / 'mapping.rviz')],
                parameters=[{'use_sim_time': True}],
                additional_env={
                    'QT_QPA_PLATFORM': os.environ.get('QT_QPA_PLATFORM', 'xcb'),
                    'QT_ENABLE_HIGHDPI_SCALING': os.environ.get('QT_ENABLE_HIGHDPI_SCALING', '0'),
                    'LIBGL_ALWAYS_SOFTWARE': os.environ.get('LIBGL_ALWAYS_SOFTWARE', '1'),
                },
                output='screen',
            )
        )
    if with_web_gateway:
        actions.append(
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
                    profile_id,
                    '--runtime-dir',
                    str(runtime),
                    '--static-dir',
                    web_static_dir,
                    '--startup-mode',
                    'autonomous',
                ],
                additional_env={'ROS_AUTOMATIC_DISCOVERY_RANGE': 'LOCALHOST'},
                output='screen',
            )
        )
    return actions


def generate_launch_description() -> LaunchDescription:
    default_config = str(Path(__file__).resolve().parents[1] / 'config' / 'laptop_mapping.yaml')
    default_nav2_params = str(Path(__file__).resolve().parents[1] / 'config' / 'nav2_planner.yaml')
    default_web_static = str(Path(__file__).resolve().parents[1] / 'web_static')
    return LaunchDescription(
        [
            DeclareLaunchArgument('runtime_dir', description='Owner-only runtime IPC directory'),
            DeclareLaunchArgument('map_root', description='Owner-only durable map store directory'),
            DeclareLaunchArgument('profile_id', default_value='simulation', choices=['simulation', 'physical']),
            DeclareLaunchArgument('config_file', default_value=default_config),
            DeclareLaunchArgument('nav2_params_file', default_value=default_nav2_params),
            DeclareLaunchArgument('gui', default_value='false', choices=['true', 'false']),
            DeclareLaunchArgument('with_sim', default_value='false', choices=['true', 'false']),
            DeclareLaunchArgument('with_slam', default_value='false', choices=['true', 'false']),
            DeclareLaunchArgument('with_nav2_planner', default_value='false', choices=['true', 'false']),
            DeclareLaunchArgument('rviz', default_value='false', choices=['true', 'false']),
            DeclareLaunchArgument('with_web_gateway', default_value='false', choices=['true', 'false']),
            DeclareLaunchArgument('web_host', default_value='0.0.0.0'),
            DeclareLaunchArgument('web_port', default_value='8080'),
            DeclareLaunchArgument('web_static_dir', default_value=default_web_static),
            OpaqueFunction(function=launch_setup),
        ]
    )
