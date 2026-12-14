#!/usr/bin/env python3
"""Physical robot hardware verification runner for the ESP32-S3 2WD AMR."""

import argparse
from dataclasses import asdict, dataclass
import json
import os
from pathlib import Path
import select
import subprocess
import sys
import termios
import time

REPO_ROOT = Path(__file__).resolve().parents[1]
BENCH_SKETCH = REPO_ROOT / "firmware" / "esp32_robot_controller" / "bench_diag"
DEFAULT_PORT = "/dev/ttyACM0"
DEFAULT_FQBN = "esp32:esp32:esp32s3"

EXPECTED_PINS = {
    "sda": 8,
    "scl": 9,
    "left_a": 4,
    "left_b": 5,
    "right_a": 6,
    "right_b": 7,
    "lidar_rx": 18,
    "lidar_pwm": 16,
}

MOTOR_ADDR = 0x40
IMU_ADDR = 0x68
MIN_ENCODER_DELTA = 250
MAX_CROSSTALK_DELTA = 40
MAX_POST_STOP_DRIFT = 50


@dataclass
class CheckResult:
    name: str
    passed: bool
    summary: str
    details: dict
    hint: str = ""


class SerialDiagnosticClient:
    """Zero-dependency POSIX serial JSON-line client for bench_diag.ino."""

    def __init__(self, port: str = DEFAULT_PORT, baud: int = termios.B115200):
        self.port = port
        self._baud = baud
        self._fd: int | None = None
        self._buf = bytearray()

    def __enter__(self) -> "SerialDiagnosticClient":
        self.open()
        return self

    def __exit__(self, *_exc) -> None:
        self.close()

    def open(self) -> None:
        if self._fd is not None:
            return
        fd = os.open(self.port, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
        attrs = termios.tcgetattr(fd)
        attrs[0] = 0
        attrs[1] = 0
        attrs[2] = termios.CS8 | termios.CREAD | termios.CLOCAL
        attrs[3] = 0
        attrs[4] = self._baud
        attrs[5] = self._baud
        termios.tcsetattr(fd, termios.TCSANOW, attrs)
        self._fd = fd
        self._drain(0.35)

    def close(self) -> None:
        if self._fd is not None:
            try:
                os.close(self._fd)
            finally:
                self._fd = None
                self._buf.clear()

    def _drain(self, seconds: float) -> None:
        assert self._fd is not None
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            ready, _, _ = select.select([self._fd], [], [], 0.05)
            if ready:
                try:
                    os.read(self._fd, 4096)
                except BlockingIOError:
                    pass
        self._buf.clear()

    def command(self, text: str, expected_cmd: str, timeout: float = 5.0) -> dict:
        assert self._fd is not None
        os.write(self._fd, (text.strip() + "\n").encode("ascii"))
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            remaining = max(0.02, deadline - time.monotonic())
            ready, _, _ = select.select([self._fd], [], [], min(0.1, remaining))
            if not ready:
                continue
            try:
                chunk = os.read(self._fd, 4096)
            except BlockingIOError:
                continue
            if not chunk:
                continue
            self._buf.extend(chunk)
            while b"\n" in self._buf:
                raw_line, _, rest = self._buf.partition(b"\n")
                self._buf = bytearray(rest)
                line = raw_line.decode("utf-8", errors="replace").strip()
                if not line.startswith("{"):
                    continue
                try:
                    payload = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if isinstance(payload, dict) and payload.get("cmd") == expected_cmd:
                    return payload
        raise TimeoutError(f"Timed out waiting for '{expected_cmd}' response on {self.port}")


def check_ping(client) -> CheckResult:
    reply = client.command("PING", "PING", timeout=3.0)
    pins = reply.get("pins", {})
    ok = (
        reply.get("ok") is True
        and reply.get("fw") == "bench_diag_v1"
        and reply.get("encoders_ok") is True
        and pins == EXPECTED_PINS
    )
    if ok:
        return CheckResult(
            name="esp32_ping",
            passed=True,
            summary=f"ESP32-S3 online ({reply.get('fw')}, PCNT encoders initialized)",
            details=reply,
        )
    return CheckResult(
        name="esp32_ping",
        passed=False,
        summary="ESP32-S3 diagnostic handshake failed or pinout mismatch",
        details=reply,
        hint="Reflash firmware/esp32_robot_controller/bench_diag/bench_diag.ino with --flash.",
    )


def check_i2c(client) -> CheckResult:
    reply = client.command("I2C", "I2C", timeout=3.0)
    addrs = reply.get("addrs", [])
    hex_addrs = [f"0x{a:02X}" for a in addrs]
    motor_ok = reply.get("motor_found") is True
    imu_ok = reply.get("imu_found") is True
    if motor_ok and imu_ok:
        return CheckResult(
            name="i2c_bus",
            passed=True,
            summary=f"I2C devices detected: {', '.join(hex_addrs)}",
            details=reply,
        )
    if not motor_ok and not imu_ok:
        hint = "No I2C devices found. Check shared SDA (GPIO 8), SCL (GPIO 9), GND hub, and logic power."
    elif not motor_ok:
        hint = "MKE-M18 (0x40) missing. Check driver 5V/GND/Yellow(SDA=GPIO8)/Green(SCL=GPIO9) cable and power LED."
    else:
        hint = "MPU-6050 (0x68) missing. Check GY-521 3V3, GND, SDA (GPIO 8), SCL (GPIO 9), and keep AD0 unconnected."
    return CheckResult(
        name="i2c_bus",
        passed=False,
        summary=f"Missing required I2C device(s); found: {hex_addrs or ['none']}",
        details=reply,
        hint=hint,
    )


def check_imu(client) -> CheckResult:
    reply = client.command("IMU", "IMU", timeout=4.0)
    if reply.get("ok") is not True:
        return CheckResult(
            name="mpu6050_imu",
            passed=False,
            summary=f"MPU-6050 init/read failed: {reply.get('error', 'unknown')}",
            details=reply,
            hint="Check GY-521 3V3, GND, SDA (GPIO 8), SCL (GPIO 9); WHO_AM_I (0x75) must return 0x68.",
        )
    norm = float(reply.get("accel_norm", 0.0))
    az = float(reply.get("az", 0.0))
    gx = abs(float(reply.get("gx", 0.0)))
    gy = abs(float(reply.get("gy", 0.0)))
    gz = abs(float(reply.get("gz", 0.0)))
    norm_ok = 7.5 <= norm <= 11.5
    upright_ok = az >= 7.0
    yaw_ok = gz <= 0.15
    axes_unsat = max(gx, gy) < 4.0
    if norm_ok and upright_ok and yaw_ok and axes_unsat:
        bias_note = ""
        if max(gx, gy) > 0.25:
            bias_note = f", note: static roll/pitch bias gx={reply.get('gx', 0.0):.2f} gy={reply.get('gy', 0.0):.2f}"
        return CheckResult(
            name="mpu6050_imu",
            passed=True,
            summary=(
                f"MPU-6050 OK (|a|={norm:.2f} m/s^2, az={az:.2f}, "
                f"gz={reply.get('gz', 0.0):.3f} rad/s{bias_note})"
            ),
            details=reply,
        )
    reasons = []
    if not norm_ok:
        reasons.append(f"accel_norm={norm:.2f} outside [7.5, 11.5]")
    if not upright_ok:
        reasons.append(f"az={az:.2f} < 7.0 (check IMU flat/upright mounting)")
    if not yaw_ok:
        reasons.append(f"yaw gyro |gz|={gz:.3f} > 0.15 rad/s (keep chassis still)")
    if not axes_unsat:
        reasons.append(f"roll/pitch gyro saturated (gx={gx:.2f}, gy={gy:.2f} rad/s)")
    return CheckResult(
        name="mpu6050_imu",
        passed=False,
        summary="MPU-6050 reading out of range: " + "; ".join(reasons),
        details=reply,
        hint="Keep the chassis flat and stationary during check; inspect GY-521 mounting and 3V3 rail.",
    )


def check_lidar(client, duration_ms: int = 1500) -> CheckResult:
    reply = client.command(f"LIDAR {duration_ms}", "LIDAR", timeout=(duration_ms / 1000.0) + 4.0)
    raw_bytes = int(reply.get("raw_bytes", 0))
    packets = int(reply.get("packets", 0))
    crc_errors = int(reply.get("crc_errors", 0))
    pkt_per_sec = float(reply.get("pkt_per_sec", 0.0))
    hz = float(reply.get("hz", 0.0))
    valid_points = int(reply.get("valid_points", 0))

    if raw_bytes == 0:
        return CheckResult(
            name="ld14_lidar",
            passed=False,
            summary="No UART bytes received from LD14 on GPIO 18",
            details=reply,
            hint=(
                "Check 12V battery & 5A fuse, verify LM2596S OUT reads 5.0V, confirm LD14 turret is spinning, "
                "and check Yellow (TX -> GPIO 18) and Black (GND1 -> LM2596S OUT-) wires."
            ),
        )
    if packets == 0 or crc_errors > 0:
        return CheckResult(
            name="ld14_lidar",
            passed=False,
            summary=f"LD14 framing/CRC failure (raw={raw_bytes}B, packets={packets}, crc_errors={crc_errors})",
            details=reply,
            hint="Check common GND jumper between LM2596S OUT- and ESP32 GND, and inspect Yellow TX wire on GPIO 18.",
        )
    rate_ok = pkt_per_sec >= 120.0
    hz_ok = hz >= 2.5
    points_ok = valid_points >= 50
    if rate_ok and hz_ok and points_ok:
        return CheckResult(
            name="ld14_lidar",
            passed=True,
            summary=(
                f"LD14 OK ({pkt_per_sec:.1f} pkt/s, {hz:.2f} Hz, "
                f"{valid_points} pts in [{reply.get('min_mm')}, {reply.get('max_mm')}] mm, 0 CRC errs)"
            ),
            details=reply,
        )
    return CheckResult(
        name="ld14_lidar",
        passed=False,
        summary=f"LD14 degraded (pkt/s={pkt_per_sec:.1f}, hz={hz:.2f}, valid_points={valid_points})",
        details=reply,
        hint="Check LM2596S OUT holds ~5.0V under load, turret spins freely, and optics are unobstructed.",
    )


def _diagnose_motor_pulse(
    side: str,
    direction: str,
    reply: dict,
    expected_sign: int,
) -> tuple[bool, str, str]:
    if reply.get("ok") is not True or reply.get("i2c_ok") is not True:
        return (
            False,
            f"{side} {direction}: MKE-M18 I2C write failed",
            "Check MKE-M18 I2C cable (GPIO 8/9), GND, and 12V power stability under load.",
        )
    if reply.get("stop_ok") is not True:
        return (
            False,
            f"{side} {direction}: MKE-M18 stop command failed",
            "Inspect MKE-M18 I2C lines and power rails; do not run on floor until stop is reliable.",
        )

    own = int(reply.get("delta_left" if side == "left" else "delta_right", 0))
    other = int(reply.get("delta_right" if side == "left" else "delta_left", 0))
    drift = abs(int(reply.get("post_stop_drift_left" if side == "left" else "post_stop_drift_right", 0)))
    enc_pins = "GPIO 4/5" if side == "left" else "GPIO 6/7"
    ch = 0 if side == "left" else 1

    if abs(other) >= MAX_CROSSTALK_DELTA and abs(own) < MIN_ENCODER_DELTA:
        return (
            False,
            f"{side} {direction}: wrong wheel encoder moved (own={own}, other={other})",
            f"Motor channels on MKE-M18 or encoder pins ({enc_pins}) are swapped between left and right.",
        )
    if abs(own) < 10:
        return (
            False,
            f"{side} {direction}: no encoder motion (delta={own})",
            (
                f"Check 12V battery, 5A orange fuse, XT60, {side} motor Red/White wires in MKE-M18 ch {ch}, "
                f"and {side} encoder Blue (3V3) / Black (GND) wires."
            ),
        )
    if abs(own) < MIN_ENCODER_DELTA:
        return (
            False,
            f"{side} {direction}: weak/oscillating encoder count (delta={own})",
            f"Likely one loose quadrature wire on {side} encoder ({enc_pins}) or stalled wheel.",
        )
    if (own > 0 and expected_sign < 0) or (own < 0 and expected_sign > 0):
        return (
            False,
            f"{side} {direction}: unexpected direction (delta={own}, expected sign {expected_sign:+d})",
            f"Motor Red/White wires on MKE-M18 ch {ch} or encoder Yellow/Green ({enc_pins}) are reversed.",
        )
    if abs(other) >= MAX_CROSSTALK_DELTA:
        return (
            False,
            f"{side} {direction}: unexpected crosstalk on opposite encoder (other={other})",
            "Check for shorted encoder wires or unintended chassis vibration/coupling.",
        )
    if drift >= MAX_POST_STOP_DRIFT:
        return (
            False,
            f"{side} {direction}: wheel did not stop cleanly after STOP (post_stop_drift={drift})",
            "Inspect MKE-M18 brake/stop behavior before driving on the floor.",
        )
    return True, f"{direction} delta={own:+d}", ""


def check_motor_and_encoder(client, side: str, duty: int = 80, duration_ms: int = 500) -> CheckResult:
    """Verify motor channel, bidirectional H-bridge, quadrature encoder, and stop for one side."""
    if side == "left":
        # Left motor forward is +duty; left encoder forward is negative (AMR_LEFT_REVERSED=y).
        channel = 0
        steps = (("forward", duty, -1), ("reverse", -duty, +1))
    elif side == "right":
        # Right motor forward is -duty (AMR_RIGHT_MOTOR_REVERSED=y); right encoder forward is positive.
        channel = 1
        steps = (("forward", -duty, +1), ("reverse", duty, -1))
    else:
        raise ValueError(f"Unsupported side: {side}")

    details: dict[str, dict] = {}
    summaries: list[str] = []
    for direction, cmd_duty, expected_sign in steps:
        reply = client.command(f"MOTOR {channel} {cmd_duty} {duration_ms}", "MOTOR", timeout=5.0)
        details[direction] = reply
        passed, msg, hint = _diagnose_motor_pulse(side, direction, reply, expected_sign)
        if not passed:
            return CheckResult(
                name=f"{side}_motor_encoder",
                passed=False,
                summary=msg,
                details=details,
                hint=hint,
            )
        summaries.append(msg)

    return CheckResult(
        name=f"{side}_motor_encoder",
        passed=True,
        summary=f"{side.capitalize()} motor + quadrature encoder OK ({', '.join(summaries)})",
        details=details,
    )


def flash_bench_sketch(port: str = DEFAULT_PORT, fqbn: str = DEFAULT_FQBN) -> None:
    if not BENCH_SKETCH.is_dir():
        raise FileNotFoundError(f"Bench diagnostic sketch not found: {BENCH_SKETCH}")
    subprocess.run(
        ["arduino-cli", "compile", "--fqbn", fqbn, str(BENCH_SKETCH)],
        check=True,
    )
    subprocess.run(
        ["arduino-cli", "upload", "-p", port, "--fqbn", fqbn, str(BENCH_SKETCH)],
        check=True,
    )
    time.sleep(1.5)


def run_suite(
    client,
    *,
    check_lidar_enabled: bool = True,
    with_motors: bool = False,
    motor_duty: int = 80,
    motor_ms: int = 500,
) -> list[CheckResult]:
    results = [
        check_ping(client),
        check_i2c(client),
        check_imu(client),
    ]
    if check_lidar_enabled:
        results.append(check_lidar(client))
    if with_motors:
        results.append(check_motor_and_encoder(client, "left", duty=motor_duty, duration_ms=motor_ms))
        results.append(check_motor_and_encoder(client, "right", duty=motor_duty, duration_ms=motor_ms))
    return results


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Verify physical ESP32-S3 2WD robot hardware wiring.")
    parser.add_argument("--port", default=DEFAULT_PORT, help=f"Serial port (default: {DEFAULT_PORT})")
    parser.add_argument("--fqbn", default=DEFAULT_FQBN, help=f"Arduino board FQBN (default: {DEFAULT_FQBN})")
    parser.add_argument("--flash", action="store_true", help="Compile and upload bench_diag.ino first")
    parser.add_argument("--skip-lidar", action="store_true", help="Skip LD14 LiDAR check (e.g. USB-only without 12V)")
    parser.add_argument(
        "--with-motors",
        action="store_true",
        help="Pulse left and right motors briefly (LIFT WHEELS OFF DESK first!)",
    )
    parser.add_argument("--duty", type=int, default=80, help="Motor test duty 1..120 (default: 80)")
    parser.add_argument("--duration-ms", type=int, default=500, help="Motor pulse duration ms (default: 500)")
    parser.add_argument("--json", action="store_true", dest="as_json", help="Print machine-readable JSON report")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.flash:
        flash_bench_sketch(port=args.port, fqbn=args.fqbn)

    with SerialDiagnosticClient(port=args.port) as client:
        results = run_suite(
            client,
            check_lidar_enabled=not args.skip_lidar,
            with_motors=args.with_motors,
            motor_duty=args.duty,
            motor_ms=args.duration_ms,
        )

    all_passed = all(r.passed for r in results)
    if args.as_json:
        print(json.dumps({"passed": all_passed, "results": [asdict(r) for r in results]}, indent=2))
    else:
        for result in results:
            tag = "PASS" if result.passed else "FAIL"
            print(f"[{tag}] {result.name}: {result.summary}")
            if not result.passed and result.hint:
                print(f"       Hint: {result.hint}")
        passed_count = sum(1 for r in results if r.passed)
        print(f"\nHardware verification: {passed_count}/{len(results)} passed.")
    return 0 if all_passed else 1


if __name__ == "__main__":
    sys.exit(main())
