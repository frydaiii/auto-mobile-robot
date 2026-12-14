"""Unit tests and opt-in live hardware verification tests for the 2WD robot."""

import os

import pytest

from scripts import hw_verify


class FakeDiagnosticClient:
    def __init__(self, responses: dict[str, dict]):
        self.responses = responses
        self.sent: list[str] = []

    def command(self, text: str, expected_cmd: str, timeout: float = 5.0) -> dict:
        self.sent.append(text)
        if text in self.responses:
            return self.responses[text]
        return self.responses[expected_cmd]


def _healthy_responses() -> dict[str, dict]:
    return {
        "PING": {
            "cmd": "PING",
            "ok": True,
            "chip": "ESP32-S3",
            "fw": "bench_diag_v1",
            "encoders_ok": True,
            "pins": dict(hw_verify.EXPECTED_PINS),
        },
        "I2C": {"cmd": "I2C", "addrs": [0x40, 0x68], "motor_found": True, "imu_found": True, "ok": True},
        "IMU": {
            "cmd": "IMU",
            "ok": True,
            "who_am_i": 0x68,
            "samples": 20,
            "ax": 0.1,
            "ay": -0.1,
            "az": 9.1,
            "accel_norm": 9.11,
            "az_std": 0.02,
            "gx": 0.001,
            "gy": -0.002,
            "gz": 0.001,
        },
        "LIDAR": {
            "cmd": "LIDAR",
            "ok": True,
            "duration_ms": 1500,
            "raw_bytes": 13800,
            "packets": 294,
            "crc_errors": 0,
            "pkt_per_sec": 196.0,
            "hz": 3.8,
            "valid_points": 3200,
            "min_mm": 170,
            "max_mm": 4200,
        },
        "MOTOR 0 80 500": {
            "cmd": "MOTOR",
            "ok": True,
            "channel": 0,
            "duty": 80,
            "duration_ms": 500,
            "i2c_ok": True,
            "stop_ok": True,
            "delta_left": -1300,
            "delta_right": 0,
            "post_stop_drift_left": 0,
            "post_stop_drift_right": 0,
        },
        "MOTOR 0 -80 500": {
            "cmd": "MOTOR",
            "ok": True,
            "channel": 0,
            "duty": -80,
            "duration_ms": 500,
            "i2c_ok": True,
            "stop_ok": True,
            "delta_left": 1280,
            "delta_right": 0,
            "post_stop_drift_left": 0,
            "post_stop_drift_right": 0,
        },
        "MOTOR 1 -80 500": {
            "cmd": "MOTOR",
            "ok": True,
            "channel": 1,
            "duty": -80,
            "duration_ms": 500,
            "i2c_ok": True,
            "stop_ok": True,
            "delta_left": 0,
            "delta_right": 1240,
            "post_stop_drift_left": 0,
            "post_stop_drift_right": 0,
        },
        "MOTOR 1 80 500": {
            "cmd": "MOTOR",
            "ok": True,
            "channel": 1,
            "duty": 80,
            "duration_ms": 500,
            "i2c_ok": True,
            "stop_ok": True,
            "delta_left": 0,
            "delta_right": -1250,
            "post_stop_drift_left": 0,
            "post_stop_drift_right": 0,
        },
    }


def test_full_suite_passes_on_healthy_hardware():
    client = FakeDiagnosticClient(_healthy_responses())
    results = hw_verify.run_suite(client, check_lidar_enabled=True, with_motors=True)
    assert len(results) == 6
    assert all(r.passed for r in results)


def test_i2c_missing_mpu6050_points_to_gy521_wires():
    responses = _healthy_responses()
    responses["I2C"] = {"cmd": "I2C", "addrs": [0x40], "motor_found": True, "imu_found": False, "ok": False}
    result = hw_verify.check_i2c(FakeDiagnosticClient(responses))
    assert not result.passed
    assert "MPU-6050" in result.hint


def test_lidar_no_bytes_points_to_5v_and_gpio18():
    responses = _healthy_responses()
    responses["LIDAR"] = {
        "cmd": "LIDAR",
        "ok": True,
        "raw_bytes": 0,
        "packets": 0,
        "crc_errors": 0,
        "pkt_per_sec": 0.0,
        "hz": 0.0,
        "valid_points": 0,
        "min_mm": 0,
        "max_mm": 0,
    }
    result = hw_verify.check_lidar(FakeDiagnosticClient(responses))
    assert not result.passed
    assert "GPIO 18" in result.hint


def test_loose_single_encoder_wire_detected():
    responses = _healthy_responses()
    responses["MOTOR 0 80 500"]["delta_left"] = -12
    result = hw_verify.check_motor_and_encoder(FakeDiagnosticClient(responses), "left")
    assert not result.passed
    assert "GPIO 4/5" in result.hint


def test_swapped_motor_channel_detected():
    responses = _healthy_responses()
    responses["MOTOR 0 80 500"]["delta_left"] = 0
    responses["MOTOR 0 80 500"]["delta_right"] = -1100
    result = hw_verify.check_motor_and_encoder(FakeDiagnosticClient(responses), "left")
    assert not result.passed
    assert "swapped" in result.hint


def test_reversed_motor_polarity_detected():
    responses = _healthy_responses()
    responses["MOTOR 1 -80 500"]["delta_right"] = -1200
    result = hw_verify.check_motor_and_encoder(FakeDiagnosticClient(responses), "right")
    assert not result.passed
    assert "reversed" in result.hint


# --- Opt-in live hardware-in-the-loop checks (run with AMR_HW_TEST=1) ---

HW_ENABLED = os.environ.get("AMR_HW_TEST") == "1"
HW_MOTORS = os.environ.get("AMR_HW_MOTORS") == "1"
HW_SKIP_LIDAR = os.environ.get("AMR_HW_SKIP_LIDAR") == "1"
HW_PORT = os.environ.get("AMR_HW_PORT", hw_verify.DEFAULT_PORT)


@pytest.fixture(scope="module")
def live_client():
    if not HW_ENABLED:
        pytest.skip("Set AMR_HW_TEST=1 to run live physical hardware checks")
    with hw_verify.SerialDiagnosticClient(port=HW_PORT) as client:
        yield client


@pytest.mark.skipif(not HW_ENABLED, reason="Set AMR_HW_TEST=1 to run live physical hardware checks")
def test_hw_esp32_ping(live_client):
    result = hw_verify.check_ping(live_client)
    assert result.passed, f"{result.summary} | {result.hint}"


@pytest.mark.skipif(not HW_ENABLED, reason="Set AMR_HW_TEST=1 to run live physical hardware checks")
def test_hw_i2c_bus(live_client):
    result = hw_verify.check_i2c(live_client)
    assert result.passed, f"{result.summary} | {result.hint}"


@pytest.mark.skipif(not HW_ENABLED, reason="Set AMR_HW_TEST=1 to run live physical hardware checks")
def test_hw_mpu6050_imu(live_client):
    result = hw_verify.check_imu(live_client)
    assert result.passed, f"{result.summary} | {result.hint}"


@pytest.mark.skipif(
    not HW_ENABLED or HW_SKIP_LIDAR,
    reason="Set AMR_HW_TEST=1 (without AMR_HW_SKIP_LIDAR=1) for live LD14 LiDAR check",
)
def test_hw_ld14_lidar(live_client):
    result = hw_verify.check_lidar(live_client)
    assert result.passed, f"{result.summary} | {result.hint}"


@pytest.mark.skipif(
    not (HW_ENABLED and HW_MOTORS),
    reason="Set AMR_HW_TEST=1 AMR_HW_MOTORS=1 (with wheels lifted) for motor + encoder checks",
)
def test_hw_left_motor_and_encoder(live_client):
    result = hw_verify.check_motor_and_encoder(live_client, "left")
    assert result.passed, f"{result.summary} | {result.hint}"


@pytest.mark.skipif(
    not (HW_ENABLED and HW_MOTORS),
    reason="Set AMR_HW_TEST=1 AMR_HW_MOTORS=1 (with wheels lifted) for motor + encoder checks",
)
def test_hw_right_motor_and_encoder(live_client):
    result = hw_verify.check_motor_and_encoder(live_client, "right")
    assert result.passed, f"{result.summary} | {result.hint}"
