"""Opt-in switchable simulation using the leased actuator receiver."""

from pathlib import Path
import os

from ament_index_python.packages import get_package_prefix, get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription, OpaqueFunction
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
import xacro
import yaml


def load_hardware(path=None):
    if path is None:
        path = Path(get_package_share_directory('amr_bringup')) / 'config/hardware.yaml'
    return yaml.safe_load(Path(path).read_text())


def robot_description(hardware, runtime):
    simulation = Path(get_package_prefix('amr_simulation')) / 'lib'
    model = Path(get_package_share_directory('amr_description')) / 'urdf/amr.urdf.xacro'
    return xacro.process_file(
        str(model),
        mappings={
            **{name: str(value) for name, value in hardware['robot'].items()},
            'bumper_plugin_path': str(simulation / 'libamr_bumper_state.so'),
            'mode_profile': 'true',
            'mode_profile_plugin_path': str(simulation / 'libamr_mode_profile.so'),
            'actuator_socket': str(runtime / 'actuator.sock'),
        },
    ).toxml()


def launch_setup(context):
    runtime = Path(LaunchConfiguration('runtime_dir').perform(context))
    if (
        not runtime.is_absolute()
        or not runtime.is_dir()
        or runtime.is_symlink()
        or runtime.stat().st_uid != os.getuid()
        or runtime.stat().st_mode & 0o077
        or len(os.fsencode(runtime / 'actuator.sock')) >= 108
    ):
        raise ValueError('runtime_dir must be a short, absolute, owner-only directory')
    hardware = load_hardware(LaunchConfiguration('hardware_config').perform(context))
    description = robot_description(hardware, runtime)
    simulation = Path(get_package_share_directory('amr_simulation'))
    sim = Path(get_package_share_directory('ros_gz_sim'))
    headless = LaunchConfiguration('gui').perform(context) == 'false'
    startup_mode = context.launch_configurations.get('startup_mode', 'manual')
    args = f'-r {"-s --headless-rendering " if headless else ""}{simulation / "worlds/indoor.sdf"}'
    limits = {key: float(hardware['robot'][key]) for key in ('wheel_radius', 'wheel_separation', 'max_wheel_rpm')}
    return [
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(str(sim / 'launch/gz_sim.launch.py')),
            launch_arguments={'gz_args': args}.items(),
        ),
        Node(
            package='robot_state_publisher',
            executable='robot_state_publisher',
            parameters=[{'robot_description': description, 'use_sim_time': True}],
        ),
        Node(
            package='ros_gz_sim',
            executable='create',
            arguments=[
                '-world',
                'indoor',
                '-name',
                'amr',
                '-topic',
                'robot_description',
                '-x',
                '-2.0',
                '-y',
                '-2.0',
                '-z',
                '0.01',
            ],
            output='screen',
        ),
        Node(
            package='ros_gz_bridge',
            executable='parameter_bridge',
            parameters=[{'config_file': str(simulation / 'config/bridge.yaml'), 'use_sim_time': True}],
            remappings=[('/cmd_vel_safe', '/simulation_unused_drive')],
            output='screen',
        ),
        Node(
            package='amr_bringup',
            executable='hardware_feedback',
            parameters=[hardware['hardware_feedback']['ros__parameters'], {'use_sim_time': True}],
            output='screen',
        ),
        Node(
            package='amr_bringup',
            executable='simulation_profile',
            parameters=[
                hardware['command_gate']['ros__parameters'],
                limits,
                {'runtime_dir': str(runtime), 'startup_mode': startup_mode},
            ],
            output='screen',
        ),
    ]


def generate_launch_description():
    config = Path(get_package_share_directory('amr_bringup')) / 'config/hardware.yaml'
    return LaunchDescription(
        [
            DeclareLaunchArgument('runtime_dir'),
            DeclareLaunchArgument('gui', default_value='false', choices=['true', 'false']),
            DeclareLaunchArgument('hardware_config', default_value=str(config)),
            DeclareLaunchArgument('startup_mode', default_value='manual', choices=['manual', 'autonomous']),
            OpaqueFunction(function=launch_setup),
        ]
    )
