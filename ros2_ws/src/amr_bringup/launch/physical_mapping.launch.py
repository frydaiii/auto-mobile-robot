"""Opt-in physical mapping profile with explicit adapter injection."""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    required = ('runtime_dir', 'map_root', 'physical_config')
    return LaunchDescription([
        *(DeclareLaunchArgument(name) for name in required),
        Node(
            package='amr_bringup', executable='physical_mapping',
            name='physical_mapping', output='screen',
            arguments=[
                '--runtime-dir', LaunchConfiguration('runtime_dir'),
                '--map-root', LaunchConfiguration('map_root'),
                '--physical-config', LaunchConfiguration('physical_config'),
            ],
            additional_env={'ROS_AUTOMATIC_DISCOVERY_RANGE': 'LOCALHOST', 'ROS_STATIC_PEERS': ''},
        ),
    ])
