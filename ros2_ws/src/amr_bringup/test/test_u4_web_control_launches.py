"""Fail-first TDD tests for U4 web control ROS 2 launches and staged static assets."""

import importlib.util
import json
import os
from pathlib import Path

from launch import LaunchContext
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch_ros.actions import Node
import pytest

LAUNCH_DIR = Path(__file__).resolve().parents[1] / 'launch'
WEB_STATIC_DIR = Path(__file__).resolve().parents[1] / 'web_static'


def _load_launch(filename: str):
    path = LAUNCH_DIR / filename
    assert path.is_file(), f'missing launch file: {path}'
    spec = importlib.util.spec_from_file_location(filename.replace('.', '_'), path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_staged_web_static_matches_c_pkg_01_manifest():
    manifest_path = WEB_STATIC_DIR / 'asset-manifest.json'
    assert manifest_path.is_file()
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    assert manifest['schemaVersion'] == '1.0.0'
    assert manifest['entrypoint'] == 'index.html'
    assert (WEB_STATIC_DIR / 'index.html').is_file()
    total_bytes = 0
    for entry in manifest['files']:
        asset = WEB_STATIC_DIR / entry['path']
        assert asset.is_file()
        data = asset.read_bytes()
        assert len(data) == entry['bytes']
        total_bytes += len(data)
    assert total_bytes <= 150 * 1024


def test_web_control_simulation_launch_composes_full_stack_and_auto_provisions_dirs(tmp_path):
    mod = _load_launch('web_control_simulation.launch.py')
    desc = mod.generate_launch_description()
    arg_names = {e.name for e in desc.entities if isinstance(e, DeclareLaunchArgument)}
    assert {
        'gui',
        'rviz',
        'runtime_dir',
        'map_root',
        'hardware_config',
        'web_host',
        'web_port',
        'web_static_dir',
    } <= arg_names

    # Explicit owner-only runtime_dir and map_root
    rt = tmp_path / 'rt'
    maps = tmp_path / 'maps'
    rt.mkdir(mode=0o700)
    maps.mkdir(mode=0o700)
    ctx = LaunchContext()
    ctx.launch_configurations.update(
        {
            'gui': 'false',
            'rviz': 'false',
            'runtime_dir': str(rt),
            'map_root': str(maps),
            'hardware_config': str(Path(__file__).resolve().parents[1] / 'config/hardware.yaml'),
            'web_host': '127.0.0.1',
            'web_port': '8088',
            'web_static_dir': str(WEB_STATIC_DIR),
        }
    )
    actions = mod.launch_setup(ctx)
    includes = [a for a in actions if isinstance(a, IncludeLaunchDescription)]
    nodes = [a for a in actions if isinstance(a, Node)]
    assert len(includes) == 2
    sim_args = dict(includes[0].launch_arguments)
    assert sim_args['startup_mode'] == 'autonomous'
    assert sim_args['runtime_dir'] == str(rt)
    assert sim_args['gui'] == 'false'
    map_args = dict(includes[1].launch_arguments)
    assert map_args['with_slam'] == 'true'
    assert map_args['with_web_gateway'] == 'false'
    assert map_args['runtime_dir'] == str(rt)
    assert map_args['map_root'] == str(maps)

    gw = nodes[-1]
    performed = [''.join(s.perform(ctx) for s in part) for part in gw.cmd[1:-1]]
    assert '--profile' in performed and 'simulation' in performed
    assert '--startup-mode' in performed and 'autonomous' in performed
    assert '127.0.0.1' in performed and '8088' in performed

    # Auto-provisions 0700 runtime_dir & map_root and defaults web_static_dir when omitted
    ctx_auto = LaunchContext()
    ctx_auto.launch_configurations.update(
        {
            'gui': 'true',
            'rviz': 'false',
            'runtime_dir': '',
            'map_root': '',
            'hardware_config': str(Path(__file__).resolve().parents[1] / 'config/hardware.yaml'),
            'web_host': '0.0.0.0',
            'web_port': '8080',
            'web_static_dir': '',
        }
    )
    auto_actions = mod.launch_setup(ctx_auto)
    auto_inc = [a for a in auto_actions if isinstance(a, IncludeLaunchDescription)]
    auto_rt = Path(dict(auto_inc[0].launch_arguments)['runtime_dir'])
    auto_maps = Path(dict(auto_inc[1].launch_arguments)['map_root'])
    try:
        assert auto_rt.is_dir() and (auto_rt.stat().st_mode & 0o077) == 0
        assert auto_maps.is_dir() and (auto_maps.stat().st_mode & 0o077) == 0
    finally:
        auto_rt.rmdir()
        auto_maps.rmdir()

    # Insecure runtime_dir fails closed
    bad_rt = tmp_path / 'bad_rt'
    bad_rt.mkdir(mode=0o755)
    os.chmod(bad_rt, 0o755)
    ctx_bad = LaunchContext()
    ctx_bad.launch_configurations.update(
        {
            'gui': 'false',
            'rviz': 'false',
            'runtime_dir': str(bad_rt),
            'map_root': str(maps),
            'hardware_config': str(Path(__file__).resolve().parents[1] / 'config/hardware.yaml'),
            'web_host': '0.0.0.0',
            'web_port': '8080',
            'web_static_dir': str(WEB_STATIC_DIR),
        }
    )
    with pytest.raises(ValueError, match='0700'):
        mod.launch_setup(ctx_bad)


def test_simulation_profiles_launch_supports_startup_mode_and_validates_runtime_dir(tmp_path):
    mod = _load_launch('simulation_profiles.launch.py')
    desc = mod.generate_launch_description()
    arg_names = {e.name for e in desc.entities if isinstance(e, DeclareLaunchArgument)}
    assert {'runtime_dir', 'gui', 'hardware_config', 'startup_mode'} <= arg_names
    assert mod.load_hardware()['robot']['wheel_radius'] > 0

    rt = tmp_path / 'sim_rt'
    rt.mkdir(mode=0o700)
    ctx = LaunchContext()
    ctx.launch_configurations.update(
        {
            'runtime_dir': str(rt),
            'gui': 'false',
            'hardware_config': str(Path(__file__).resolve().parents[1] / 'config/hardware.yaml'),
            'startup_mode': 'autonomous',
        }
    )
    actions = mod.launch_setup(ctx)
    nodes = [a for a in actions if isinstance(a, Node)]
    assert any('simulation_profile' in str(n.cmd) for n in nodes)

    bad = tmp_path / 'world_readable'
    bad.mkdir(mode=0o755)
    os.chmod(bad, 0o755)
    ctx_bad = LaunchContext()
    ctx_bad.launch_configurations.update(
        {
            'runtime_dir': str(bad),
            'gui': 'false',
            'hardware_config': str(Path(__file__).resolve().parents[1] / 'config/hardware.yaml'),
            'startup_mode': 'manual',
        }
    )
    with pytest.raises(ValueError, match='owner-only'):
        mod.launch_setup(ctx_bad)


def test_laptop_mapping_and_physical_mapping_launches_wire_optional_web_gateway(tmp_path):
    laptop_mod = _load_launch('laptop_mapping.launch.py')
    laptop_desc = laptop_mod.generate_launch_description()
    laptop_args = {e.name for e in laptop_desc.entities if isinstance(e, DeclareLaunchArgument)}
    assert {'with_web_gateway', 'web_host', 'web_port', 'web_static_dir'} <= laptop_args

    rt = tmp_path / 'lap_rt'
    rt.mkdir(mode=0o700)
    ctx = LaunchContext()
    ctx.launch_configurations.update(
        {
            'runtime_dir': str(rt),
            'map_root': str(tmp_path / 'lap_maps'),
            'profile_id': 'simulation',
            'config_file': str(Path(__file__).resolve().parents[1] / 'config/laptop_mapping.yaml'),
            'with_sim': 'true',
            'with_web_gateway': 'true',
            'web_host': '0.0.0.0',
            'web_port': '8090',
            'web_static_dir': str(WEB_STATIC_DIR),
            'gui': 'false',
        }
    )
    actions = laptop_mod.launch_setup(ctx)
    includes = [a for a in actions if isinstance(a, IncludeLaunchDescription)]
    assert dict(includes[0].launch_arguments)['gui'] == 'false'
    nodes = [a for a in actions if isinstance(a, Node)]
    gw_nodes = [n for n in nodes if 'amr_web_gateway' in str(n.cmd)]
    assert len(gw_nodes) == 1

    phys_mod = _load_launch('physical_mapping.launch.py')
    phys_desc = phys_mod.generate_launch_description()
    assert [e.name for e in phys_desc.entities[:3]] == ['runtime_dir', 'map_root', 'physical_config']
    assert 'physical_mapping' in str(phys_desc.entities[-1].cmd)
    phys_nodes = [e for e in phys_desc.entities if isinstance(e, Node)]
    gw_phys = [n for n in phys_nodes if 'amr_web_gateway' in str(n.cmd)]
    assert len(gw_phys) == 1
    gw_cmd = str(gw_phys[0].cmd)
    assert 'physical_config' not in gw_cmd and 'robot.psk' not in gw_cmd
    ctx_on = LaunchContext()
    ctx_on.launch_configurations['with_web_gateway'] = 'true'
    assert gw_phys[0].condition.evaluate(ctx_on) is True
    ctx_off = LaunchContext()
    ctx_off.launch_configurations['with_web_gateway'] = 'false'
    assert gw_phys[0].condition.evaluate(ctx_off) is False
