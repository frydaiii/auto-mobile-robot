"""Opt-in physical mapping profile with explicit adapter injection and optional web gateway."""

from pathlib import Path

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    required = ('runtime_dir', 'map_root', 'physical_config')
    default_web_static = str(Path(__file__).resolve().parents[1] / 'web_static')
    return LaunchDescription(
        [
            *(DeclareLaunchArgument(name) for name in required),
            DeclareLaunchArgument('with_web_gateway', default_value='false', choices=['true', 'false']),
            DeclareLaunchArgument('web_host', default_value='0.0.0.0'),
            DeclareLaunchArgument('web_port', default_value='8080'),
            DeclareLaunchArgument('web_static_dir', default_value=default_web_static),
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
                additional_env={'ROS_AUTOMATIC_DISCOVERY_RANGE': 'LOCALHOST', 'ROS_STATIC_PEERS': ''},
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
                additional_env={'ROS_AUTOMATIC_DISCOVERY_RANGE': 'LOCALHOST', 'ROS_STATIC_PEERS': ''},
            ),
        ]
    )
