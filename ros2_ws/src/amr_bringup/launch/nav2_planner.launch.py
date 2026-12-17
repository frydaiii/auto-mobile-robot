"""Launch Nav2 planner_server with nav2_navfn_planner::NavfnPlanner and lifecycle manager."""

from pathlib import Path

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, OpaqueFunction
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def launch_setup(context):
    use_sim_time = LaunchConfiguration('use_sim_time').perform(context).lower() == 'true'
    params_file = LaunchConfiguration('nav2_params_file').perform(context)
    autostart = LaunchConfiguration('autostart').perform(context).lower() == 'true'
    return [
        Node(
            package='nav2_planner',
            executable='planner_server',
            name='planner_server',
            output='screen',
            parameters=[params_file, {'use_sim_time': use_sim_time}],
        ),
        Node(
            package='nav2_lifecycle_manager',
            executable='lifecycle_manager',
            name='lifecycle_manager_planner',
            output='screen',
            parameters=[
                params_file,
                {
                    'use_sim_time': use_sim_time,
                    'autostart': autostart,
                    'node_names': ['planner_server'],
                },
            ],
        ),
    ]


def generate_launch_description() -> LaunchDescription:
    default_params = str(Path(get_package_share_directory('amr_bringup')) / 'config' / 'nav2_planner.yaml')
    return LaunchDescription(
        [
            DeclareLaunchArgument(
                'use_sim_time',
                default_value='true',
                choices=['true', 'false'],
                description='Use simulation clock when running with Gazebo',
            ),
            DeclareLaunchArgument(
                'nav2_params_file',
                default_value=default_params,
                description='Full path to the Nav2 planner_server and global_costmap YAML file',
            ),
            DeclareLaunchArgument(
                'autostart',
                default_value='true',
                choices=['true', 'false'],
                description='Automatically transition planner_server to active state',
            ),
            OpaqueFunction(function=launch_setup),
        ]
    )
