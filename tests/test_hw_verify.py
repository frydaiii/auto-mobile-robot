"""Unit tests covering scripts/hw_verify.py (>= 90% branch coverage, zero live hardware required)."""

from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from scripts import hw_verify


class FakeClient:
    def __init__(self, responses):
        self.responses = responses
        self.sent = []

    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass

    def command(self, text, expected_cmd, timeout=5.0):
        self.sent.append(text)
        return self.responses[text] if text in self.responses else self.responses[expected_cmd]


def _healthy():
    return {
        "PING": {
            "cmd": "PING",
            "ok": True,
            "fw": "bench_diag_v1",
            "encoders_ok": True,
            "pins": dict(hw_verify.EXPECTED_PINS),
        },
        "I2C": {"cmd": "I2C", "addrs": [0x40, 0x68], "motor_found": True, "imu_found": True, "ok": True},
        "IMU": {"cmd": "IMU", "ok": True, "accel_norm": 9.8, "az": 9.7, "gx": 0.01, "gy": -0.01, "gz": 0.01},
        "LIDAR": {
            "cmd": "LIDAR",
            "ok": True,
            "raw_bytes": 10000,
            "packets": 200,
            "crc_errors": 0,
            "pkt_per_sec": 180.0,
            "hz": 3.5,
            "valid_points": 500,
            "min_mm": 160,
            "max_mm": 3000,
        },
        "MOTOR 0 80 500": {
            "cmd": "MOTOR",
            "ok": True,
            "i2c_ok": True,
            "stop_ok": True,
            "delta_left": -900,
            "delta_right": 0,
            "post_stop_drift_left": 0,
            "post_stop_drift_right": 0,
        },
        "MOTOR 0 -80 500": {
            "cmd": "MOTOR",
            "ok": True,
            "i2c_ok": True,
            "stop_ok": True,
            "delta_left": 900,
            "delta_right": 0,
            "post_stop_drift_left": 0,
            "post_stop_drift_right": 0,
        },
        "MOTOR 1 -80 500": {
            "cmd": "MOTOR",
            "ok": True,
            "i2c_ok": True,
            "stop_ok": True,
            "delta_left": 0,
            "delta_right": 900,
            "post_stop_drift_left": 0,
            "post_stop_drift_right": 0,
        },
        "MOTOR 1 80 500": {
            "cmd": "MOTOR",
            "ok": True,
            "i2c_ok": True,
            "stop_ok": True,
            "delta_left": 0,
            "delta_right": -900,
            "post_stop_drift_left": 0,
            "post_stop_drift_right": 0,
        },
    }


class HwVerifyTest(unittest.TestCase):
    def test_serial_diagnostic_client_open_drain_command_timeout_and_close(self):
        reads = iter(
            [
                b"boot noise\n",
                BlockingIOError(),
                b"not-json\n{bad json}\n{\"cmd\":\"OTHER\"}\n{\"cmd\":\"PING\",\"ok\":true}\n",
            ]
        )

        def fake_read(_fd, _n):
            item = next(reads)
            if isinstance(item, Exception):
                raise item
            return item

        written = []
        now_drain = iter([0.0, 0.1, 0.2, 0.5, 1.0, 1.1, 1.2, 1.3, 1.4])
        with (
            patch("scripts.hw_verify.os.open", return_value=77),
            patch("scripts.hw_verify.termios.tcgetattr", return_value=[0, 0, 0, 0, 0, 0]),
            patch("scripts.hw_verify.termios.tcsetattr"),
            patch("scripts.hw_verify.os.close") as close_mock,
            patch("scripts.hw_verify.time.monotonic", side_effect=lambda: next(now_drain, 10.0)),
            patch(
                "scripts.hw_verify.select.select",
                side_effect=[([77], [], []), ([77], [], []), ([77], [], []), ([77], [], [])],
            ),
            patch("scripts.hw_verify.os.read", side_effect=fake_read),
            patch("scripts.hw_verify.os.write", side_effect=lambda _fd, data: written.append(data) or len(data)),
        ):
            with hw_verify.SerialDiagnosticClient(port="/dev/ttyTEST") as client:
                client.open()  # idempotent when already open
                reply = client.command("PING", "PING", timeout=1.0)
                self.assertEqual(reply, {"cmd": "PING", "ok": True})
            close_mock.assert_called_once_with(77)
            self.assertEqual(written, [b"PING\n"])

        # Timeout path and empty/BlockingIOError reads
        c = hw_verify.SerialDiagnosticClient(port="/dev/ttyTEST")
        c._fd = 88
        now_to = iter([0.0, 0.01, 0.02, 0.03, 0.04, 0.045, 0.049, 0.1])
        with (
            patch("scripts.hw_verify.os.write", return_value=5),
            patch("scripts.hw_verify.time.monotonic", side_effect=lambda: next(now_to, 1.0)),
            patch("scripts.hw_verify.select.select", side_effect=[([], [], []), ([88], [], []), ([88], [], [])]),
            patch("scripts.hw_verify.os.read", side_effect=[b"", BlockingIOError()]),
        ):
            with self.assertRaises(TimeoutError):
                c.command("PING", "PING", timeout=0.05)

    def test_ping_i2c_imu_lidar_all_pass_and_fail_branches(self):
        # PING pass & fail
        self.assertTrue(hw_verify.check_ping(FakeClient(_healthy())).passed)
        bad = _healthy()
        bad["PING"]["encoders_ok"] = False
        self.assertFalse(hw_verify.check_ping(FakeClient(bad)).passed)

        # I2C: both ok, neither found, motor missing, imu missing
        self.assertTrue(hw_verify.check_i2c(FakeClient(_healthy())).passed)
        for motor, imu, token in ((False, False, "No I2C"), (False, True, "MKE-M18"), (True, False, "MPU-6050")):
            r = _healthy()
            r["I2C"] = {"cmd": "I2C", "addrs": [], "motor_found": motor, "imu_found": imu, "ok": False}
            res = hw_verify.check_i2c(FakeClient(r))
            self.assertFalse(res.passed)
            self.assertIn(token, res.hint)

        # IMU: pass with bias note, init fail, out-of-range all 4 checks
        r = _healthy()
        r["IMU"]["gx"] = 0.5
        res = hw_verify.check_imu(FakeClient(r))
        self.assertTrue(res.passed and "bias" in res.summary)

        r = _healthy()
        r["IMU"] = {"cmd": "IMU", "ok": False, "error": "nack"}
        self.assertFalse(hw_verify.check_imu(FakeClient(r)).passed)

        r = _healthy()
        r["IMU"] = {"cmd": "IMU", "ok": True, "accel_norm": 2.0, "az": 1.0, "gx": 5.0, "gy": 0.0, "gz": 0.9}
        res = hw_verify.check_imu(FakeClient(r))
        self.assertFalse(res.passed)
        self.assertIn("accel_norm", res.summary)
        self.assertIn("saturated", res.summary)

        # LIDAR: pass, 0 bytes, CRC error, degraded
        self.assertTrue(hw_verify.check_lidar(FakeClient(_healthy())).passed)
        for overrides, token in (
            ({"raw_bytes": 0, "packets": 0}, "No UART"),
            ({"crc_errors": 2}, "CRC"),
            ({"hz": 1.0}, "degraded"),
        ):
            r = _healthy()
            r["LIDAR"].update(overrides)
            res = hw_verify.check_lidar(FakeClient(r))
            self.assertFalse(res.passed)
            self.assertIn(token, res.summary)

    def test_motor_diagnostics_flash_run_suite_and_main_cli(self):
        # All motor failure reasons + happy path + unsupported side
        self.assertTrue(hw_verify.check_motor_and_encoder(FakeClient(_healthy()), "left").passed)
        self.assertTrue(hw_verify.check_motor_and_encoder(FakeClient(_healthy()), "right").passed)
        with self.assertRaises(ValueError):
            hw_verify.check_motor_and_encoder(FakeClient(_healthy()), "middle")

        cases = [
            ({"i2c_ok": False}, "I2C write failed"),
            ({"stop_ok": False}, "stop command failed"),
            ({"delta_left": 0, "delta_right": 500}, "wrong wheel"),
            ({"delta_left": 2}, "no encoder motion"),
            ({"delta_left": -50}, "weak/oscillating"),
            ({"delta_left": 500}, "unexpected direction"),
            ({"delta_left": -500, "delta_right": 100}, "crosstalk"),
            ({"delta_left": -500, "post_stop_drift_left": 80}, "did not stop cleanly"),
        ]
        for overrides, expected in cases:
            r = _healthy()
            r["MOTOR 0 80 500"].update(overrides)
            res = hw_verify.check_motor_and_encoder(FakeClient(r), "left")
            self.assertFalse(res.passed)
            self.assertIn(expected, res.summary)

        # flash_bench_sketch success & missing dir
        with patch("scripts.hw_verify.subprocess.run") as run_mock, patch("scripts.hw_verify.time.sleep"):
            hw_verify.flash_bench_sketch("/dev/ttyTEST", "fqbn:test")
            self.assertEqual(run_mock.call_count, 2)
        with patch.object(hw_verify, "BENCH_SKETCH", Path("/nonexistent/bench_diag")):
            with self.assertRaises(FileNotFoundError):
                hw_verify.flash_bench_sketch()

        # main() text pass, JSON pass, text fail with --flash and --skip-lidar and --with-motors
        with (
            patch("scripts.hw_verify.SerialDiagnosticClient", return_value=FakeClient(_healthy())),
            patch("scripts.hw_verify.flash_bench_sketch") as flash_mock,
        ):
            out = io.StringIO()
            with redirect_stdout(out):
                rc = hw_verify.main(["--flash", "--with-motors"])
            self.assertEqual(rc, 0)
            flash_mock.assert_called_once()
            self.assertIn("6/6 passed", out.getvalue())

            out_json = io.StringIO()
            with redirect_stdout(out_json):
                rc = hw_verify.main(["--skip-lidar", "--json"])
            self.assertEqual(rc, 0)
            parsed = json.loads(out_json.getvalue())
            self.assertTrue(parsed["passed"] and len(parsed["results"]) == 3)

        bad = _healthy()
        bad["PING"]["ok"] = False
        with patch("scripts.hw_verify.SerialDiagnosticClient", return_value=FakeClient(bad)):
            out_fail = io.StringIO()
            with redirect_stdout(out_fail):
                rc = hw_verify.main(["--skip-lidar"])
            self.assertEqual(rc, 1)
            self.assertIn("[FAIL]", out_fail.getvalue())
            self.assertIn("Hint:", out_fail.getvalue())


if __name__ == "__main__":
    unittest.main()
