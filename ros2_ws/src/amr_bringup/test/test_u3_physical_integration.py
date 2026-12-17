import math
import os
from pathlib import Path
import select
import socket
import subprocess
from time import monotonic, monotonic_ns, process_time, sleep, thread_time_ns

import pytest

from amr_bringup.physical_link import Kind, MAX_PACKET
from amr_bringup.physical_mapping_node import (
    compose,
    configure_local_ros,
    run_poll_timer,
    wait_for_link,
)
from amr_bringup.physical_robot_adapter import PhysicalMotionGate, PhysicalRobotAdapter
from amr_bringup.simulation_mode_gate import ModeDriveAdmission, ResumeRequest

FIRMWARE = Path(__file__).resolve().parents[4] / 'firmware/esp32_robot_controller'
PEER = FIRMWARE / 'build/host/u3_robot_fixture'
KEY = bytes(range(32))


class LoopbackTransport:
    def __init__(self):
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.socket.bind(('127.0.0.1', 0))
        self.socket.setblocking(False)
        self.allow_delivery = True
        self.delay_drive = False
        self.delayed = None
        self.telemetry = 0

    def recv(self):
        try:
            wire = self.socket.recv(MAX_PACKET + 1)
        except BlockingIOError:
            return None
        if self.allow_delivery:
            if wire[1:2] == bytes([Kind.OBSERVATION]):
                self.telemetry += 1
            return wire
        return None

    def send(self, wire):
        if wire[1] == Kind.DRIVE and self.delay_drive:
            self.delayed = wire
        else:
            self.socket.send(wire)

    def close(self):
        self.socket.close()


@pytest.fixture
def coupled():
    udp = LoopbackTransport()
    if not PEER.is_file():
        pytest.fail('Build the U3 host CMake targets before running C3 integration')
    with subprocess.Popen([PEER, str(udp.socket.getsockname()[1])], stdout=subprocess.PIPE) as process:
        if not select.select([process.stdout], [], [], 3)[0]:
            process.terminate()
            pytest.fail('Native C3 fixture did not report a loopback UDP port')
        ready, port, buffers = process.stdout.readline().split()
        assert ready == b'READY'
        udp.socket.connect(('127.0.0.1', int(port)))
        adapter = PhysicalRobotAdapter(KEY, 'laptop', udp)
        try:
            wait_for_link(adapter)
            assert spin_until(adapter, adapter.required_fresh)
            yield adapter, udp, int(buffers)
        finally:
            adapter.close()
            process.terminate()


def spin_until(adapter, predicate, wait=1.0):
    end = monotonic() + wait
    while monotonic() < end:
        adapter.poll()
        if predicate():
            return True
        sleep(0.002)
    return False


def authorize(gate, adapter, *, valid_until=None):
    initial = gate.snapshot()
    assert gate.acknowledge(initial.gate_epoch, initial.fault.fault_id)
    req = ResumeRequest(
        'r-integration',
        'mapping-session',
        initial.gate_epoch,
        initial.generation,
        initial.fault.fault_id,
        initial.fault.revision,
        'new-authorization',
        True,
        valid_until or monotonic_ns() + 10_000_000_000,
    )
    assert gate.resume(req) == 'accepted'
    assert spin_until(adapter, lambda: not adapter.waiting_for_permission)
    return initial


def propose(gate, auth, sequence=1, validity_ns=130_000_000):
    return gate.admit(
        ModeDriveAdmission(
            auth.gate_epoch,
            auth.generation,
            'autonomous',
            sequence,
            monotonic_ns() + validity_ns,
            0.2,
            0.0,
            'mapping-session',
            'new-authorization',
        ),
        'autonomous',
    )


def test_c3_native_fixture_rejects_delayed_and_duplicate_drive(coupled):
    adapter, udp, _ = coupled
    gate = PhysicalMotionGate(adapter)
    initial = authorize(gate, adapter)
    udp.delay_drive = True
    assert propose(gate, initial, validity_ns=25_000_000)
    sleep(0.045)
    udp.socket.send(udp.delayed)
    udp.socket.send(udp.delayed)
    # No watchdog fault means the delayed commands never refreshed the stopped controller.
    assert not spin_until(adapter, lambda: 'watchdog' in adapter.controller_fault, wait=0.5)
    udp.delay_drive = False
    # Keep the temporary laptop gate out of the way while observing the independent core.
    assert adapter.drive(
        ModeDriveAdmission(
            initial.gate_epoch, initial.generation, 'autonomous', 2, monotonic_ns() + 150_000_000, 0.2, 0.0
        ),
        monotonic_ns(),
    )
    assert spin_until(adapter, lambda: 'watchdog' in adapter.controller_fault, wait=0.6)


def test_c2_c3_compose_and_keep_inhibition_across_reconnect(coupled, tmp_path):
    adapter, udp, _ = coupled
    runtime = tmp_path / 'runtime'
    maps = tmp_path / 'maps'
    runtime.mkdir(mode=0o700)
    maps.mkdir(mode=0o700)
    with compose(adapter, runtime, maps) as service:
        gate = service.gate
        initial = authorize(gate, adapter)
        assert propose(gate, initial)
        udp.allow_delivery = False
        assert spin_until(adapter, lambda: not adapter.connected)
        lost = gate.snapshot()
        assert lost.state == 'inhibited' and lost.pending is not None
        udp.allow_delivery = True
        assert spin_until(adapter, adapter.required_fresh, wait=3)
        assert gate.snapshot().state == 'inhibited'
        assert not propose(gate, initial, sequence=2)


def test_c2_operator_explicit_resume_issues_new_authority_after_reconnect(coupled, tmp_path):
    adapter, udp, _ = coupled
    runtime = tmp_path / 'run'
    runtime.mkdir(mode=0o700)
    with compose(adapter, runtime, tmp_path / 'maps') as service:

        def command(request_id, action, **options):
            return service.handle_operator_payload(
                {
                    'requestId': request_id,
                    'command': action,
                    **options,
                }
            )

        gate = service.gate
        assert command('create', 'create-map', mapSelector='Lab')['disposition'] == 'accepted'
        assert command('start', 'start')['reason'] == 'running'
        assert spin_until(adapter, lambda: not adapter.waiting_for_permission)
        initial = gate._authorization
        old_drive = ModeDriveAdmission(
            initial.gate_epoch,
            initial.mode_generation,
            'autonomous',
            1,
            monotonic_ns() + 200_000_000,
            0.2,
            0.0,
            initial.session_id,
            initial.authorization_id,
        )
        assert gate.admit(old_drive, 'autonomous')

        udp.allow_delivery = False
        assert spin_until(adapter, lambda: not adapter.connected)
        service.step_once()
        assert service.status_snapshot()['resumeRequired']
        assert command('resume-stale', 'resume')['reason'] == 'required inputs not fresh'
        udp.allow_delivery = True
        assert spin_until(adapter, adapter.required_fresh, wait=3)
        assert command('start-after-loss', 'start')['reason'] == 'explicit resume required'
        assert gate.snapshot().pending is not None
        assert gate.output() == (0.0, 0.0)

        assert command('resume-explicit', 'resume')['reason'] == 'running'
        assert spin_until(adapter, lambda: not adapter.waiting_for_permission)
        assert gate.snapshot().fault is None
        assert not gate.admit(old_drive, 'autonomous')
        resumed = gate._authorization
        assert resumed.authorization_id != initial.authorization_id
        assert gate.admit(
            ModeDriveAdmission(
                resumed.gate_epoch,
                resumed.mode_generation,
                'autonomous',
                1,
                monotonic_ns() + 200_000_000,
                0.2,
                0.0,
                resumed.session_id,
                resumed.authorization_id,
            ),
            'autonomous',
        )
        assert gate.output() == (0.2, 0.0)


def test_u3_two_hour_endurance(request):
    explicit = any(str(arg).endswith('::test_u3_two_hour_endurance') for arg in request.config.args)
    if not explicit and os.environ.get('AMR_RUN_ENDURANCE') != '1':
        pytest.skip('Select the endurance test by node identifier to run for two hours')
    adapter, transport, buffers = request.getfixturevalue('coupled')
    import rclpy
    from rclpy.clock import Clock, ClockType
    from rclpy.node import Node

    duration_ns = 7_200_000_000_000
    gate = PhysicalMotionGate(adapter)
    initial = authorize(gate, adapter, valid_until=monotonic_ns() + duration_ns + 1_000_000_000)
    configure_local_ros()
    rclpy.init(args=[])
    node = Node('amr_u3_endurance', enable_rosout=False, start_parameter_services=False)
    counts = [0] * 1001
    start_ns = monotonic_ns()
    next_drive = start_ns
    last_sequence = 0
    samples_at_start = transport.telemetry
    cpu_start = process_time()
    successes = 0
    callback_cpu_ns = 0
    inhibition = None

    def poll():
        nonlocal next_drive, last_sequence, successes, callback_cpu_ns, inhibition
        started = monotonic_ns()
        callback_start = thread_time_ns()
        old_count = transport.telemetry
        adapter.poll()
        gate.advance()
        now = monotonic_ns()
        if now >= next_drive:
            last_sequence += 1
            if propose(gate, initial, last_sequence, 200_000_000):
                successes += 1
            else:
                state = gate.snapshot()
                if state.state == 'inhibited':
                    inhibition = state.fault.cause
            next_drive += 50_000_000
        if transport.telemetry != old_count:
            elapsed_us = (monotonic_ns() - started) // 1_000
            counts[min(len(counts) - 1, elapsed_us // 100)] += 1
        callback_cpu_ns += thread_time_ns() - callback_start

    try:
        timer = node.create_timer(0.002, None, clock=Clock(clock_type=ClockType.STEADY_TIME))
        run_poll_timer(timer, poll, lambda: inhibition is None and monotonic_ns() - start_ns < duration_ns)
    finally:
        elapsed = (monotonic_ns() - start_ns) / 1e9
        cpu_fraction = (process_time() - cpu_start) / elapsed
        rss_line = next(
            line for line in Path('/proc/self/status').read_text().splitlines() if line.startswith('VmHWM:')
        )
        node.destroy_node()
        rclpy.try_shutdown()
    adapter_cpu_fraction = callback_cpu_ns / (elapsed * 1e9)
    rss_mib = int(rss_line.split()[1]) / 1024
    remaining = math.ceil(sum(counts) * 0.95)
    p95_ms = 0.0
    for index, bucket in enumerate(counts):
        remaining -= bucket
        if remaining <= 0:
            p95_ms = (index + 1) / 10
            break
    samples = transport.telemetry - samples_at_start
    print(
        f'C6 endurance elapsed={elapsed:.3f}s datagrams={samples} p95={p95_ms:.1f}ms '
        f'process_cpu={cpu_fraction:.3%} adapter_cpu={adapter_cpu_fraction:.3%} '
        f'rss={rss_mib:.2f}MiB controller_buffers={buffers}B '
        f'drive_admissions={successes}/{last_sequence}'
    )
    assert inhibition is None, f'Continuous run ended at {elapsed:.3f}s: {inhibition}'
    assert samples >= 118 * elapsed
    assert successes >= 19.5 * elapsed
    assert p95_ms <= 10 and adapter_cpu_fraction <= 0.05 and rss_mib <= 128
    assert buffers <= 64 * 1024
