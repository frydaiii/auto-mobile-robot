"""Opt-in physical mapping profile with explicit adapter injection and optional web gateway/SLAM."""

from pathlib import Path

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.conditions import IfCondition, UnlessCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    required = ('runtime_dir', 'map_root', 'physical_config')
    bringup_share = Path(__file__).resolve().parents[1]
    default_web_static = str(bringup_share / 'web_static')
    default_slam_params = str(bringup_share / 'config' / 'slam_physical.yaml')
    slam_launch = str(Path(get_package_share_directory('slam_toolbox')) / 'launch' / 'online_async_launch.py')
    local_env = {'ROS_AUTOMATIC_DISCOVERY_RANGE': 'LOCALHOST', 'ROS_STATIC_PEERS': ''}
    return LaunchDescription(
        [
            *(DeclareLaunchArgument(name) for name in required),
            DeclareLaunchArgument('with_web_gateway', default_value='false', choices=['true', 'false']),
            DeclareLaunchArgument('with_slam', default_value='false', choices=['true', 'false']),
            DeclareLaunchArgument('slam_params_file', default_value=default_slam_params),
            DeclareLaunchArgument('web_host', default_value='0.0.0.0'),
            DeclareLaunchArgument('web_port', default_value='8080'),
            DeclareLaunchArgument('web_static_dir', default_value=default_web_static),
            IncludeLaunchDescription(
                PythonLaunchDescriptionSource(slam_launch),
                launch_arguments={
                    'use_sim_time': 'false',
                    'slam_params_file': LaunchConfiguration('slam_params_file'),
                }.items(),
                condition=IfCondition(LaunchConfiguration('with_slam')),
            ),
            Node(
                package='amr_bringup',
                executable='amr_web_gateway',
                name='amr_web_gateway',
                output='screen',
                arguments=[
                    '--host',
                    LaunchConfiguration('web_host'),
                    '--port',
                    LaunchConfiguration('web_port'),
                    '--profile',
                    'physical',
                    '--runtime-dir',
                    LaunchConfiguration('runtime_dir'),
                    '--static-dir',
                    LaunchConfiguration('web_static_dir'),
                    '--startup-mode',
                    'autonomous',
                ],
                additional_env=local_env,
                condition=IfCondition(LaunchConfiguration('with_web_gateway')),
            ),
            Node(
                package='amr_bringup',
                executable='physical_mapping',
                name='physical_mapping',
                output='screen',
                arguments=[
                    '--runtime-dir',
                    LaunchConfiguration('runtime_dir'),
                    '--map-root',
                    LaunchConfiguration('map_root'),
                    '--physical-config',
                    LaunchConfiguration('physical_config'),
                ],
                additional_env=local_env,
                condition=UnlessCondition(LaunchConfiguration('with_slam')),
            ),
            Node(
                package='amr_bringup',
                executable='physical_mapping',
                name='physical_mapping',
                output='screen',
                arguments=[
                    '--runtime-dir',
                    LaunchConfiguration('runtime_dir'),
                    '--map-root',
                    LaunchConfiguration('map_root'),
                    '--physical-config',
                    LaunchConfiguration('physical_config'),
                    '--use-ros',
                ],
                additional_env=local_env,
                condition=IfCondition(LaunchConfiguration('with_slam')),
            ),
        ]
    )
