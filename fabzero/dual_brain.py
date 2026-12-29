"""Dual-Brain Orchestrator: ESP32-S3 <-> Raspberry Pi UART & safe shutdown state machine.

Models the RoboESP-S3 v5.0 Pi-Hybrid protocol (921,600 baud JSON UART, PI_SHUTDOWN handshake,
PI_ALIVE heartbeat watchdog, and +5V_PI power supervision) purely in Python stdlib.
"""

from __future__ import annotations

import json
import time
from dataclasses import asdict, dataclass, field
from typing import Dict, List


@dataclass
class DualBrainState:
    baud: int = 921600
    pi_power_ok: bool = True
    pi_v5: float = 5.078
    pi_state: str = "OFF"          # OFF | BOOTING | RUNNING | SHUTTING_DOWN | HALTED
    pi_alive_pin: bool = False     # Pi GPIO19 -> ESP32 IO7
    pi_shutdown_pin: bool = False  # ESP32 IO6 -> Pi GPIO26
    boot_progress: int = 0         # 0..100
    shutdown_progress: int = 0     # 0..100
    unsafe_cuts: int = 0
    uptime_s: float = 0.0
    rx_frames: int = 0
    tx_frames: int = 0
    uart_log: List[Dict[str, str]] = field(default_factory=list)

    def _log(self, direction: str, msg: str) -> None:
        self.uart_log.append({
            "t": f"{self.uptime_s:6.1f}s",
            "dir": direction,
            "msg": msg,
        })
        if len(self.uart_log) > 60:
            self.uart_log = self.uart_log[-60:]

    def power_on(self, v5: float = 5.078) -> None:
        self.pi_v5 = round(v5, 3)
        self.pi_power_ok = v5 >= 4.50
        if self.pi_power_ok and self.pi_state in ("OFF", "HALTED"):
            self.pi_state = "BOOTING"
            self.boot_progress = 15
            self.shutdown_progress = 0
            self.pi_alive_pin = False
            self.pi_shutdown_pin = False
            self._log("SYS", f"+5V_PI={self.pi_v5:.2f}V OK -> Raspberry Pi booting Linux kernel")
        elif not self.pi_power_ok:
            self.power_off(v5)

    def power_off(self, v5: float = 0.0) -> None:
        self.pi_v5 = round(v5, 3)
        self.pi_power_ok = False
        if self.pi_state in ("RUNNING", "BOOTING", "SHUTTING_DOWN"):
            if self.pi_state != "SHUTTING_DOWN" or self.shutdown_progress < 100:
                self.unsafe_cuts += 1
                self._log("WARN", f"UNSAFE HARD POWER CUT while Pi was {self.pi_state} (risk of SD corruption!)")
        else:
            self._log("SYS", "+5V_PI rail removed cleanly after HALT")
        self.pi_state = "OFF"
        self.pi_alive_pin = False
        self.pi_shutdown_pin = False
        self.boot_progress = 0
        self.shutdown_progress = 0

    def tick(self, dt_s: float = 1.0) -> None:
        self.uptime_s += max(0.0, dt_s)
        if not self.pi_power_ok:
            return
        if self.pi_state == "BOOTING":
            self.boot_progress = min(100, self.boot_progress + int(max(1, dt_s * 45)))
            if self.boot_progress >= 100:
                self.pi_state = "RUNNING"
                self.pi_alive_pin = True
                self._log("PI->S3", json.dumps({"event": "ready", "host": "fabzero-pi", "baud": self.baud}))
                self.rx_frames += 1
        elif self.pi_state == "SHUTTING_DOWN":
            self.shutdown_progress = min(100, self.shutdown_progress + int(max(1, dt_s * 50)))
            if self.shutdown_progress >= 100:
                self.pi_state = "HALTED"
                self.pi_alive_pin = False
                self.pi_shutdown_pin = False
                self._log("PI->S3", json.dumps({"event": "halted", "safe_to_cut_power": True}))
                self.rx_frames += 1

    def request_shutdown(self) -> None:
        if self.pi_state not in ("RUNNING", "BOOTING"):
            self._log("SYS", f"Shutdown ignored (Pi is {self.pi_state})")
            return
        self.pi_shutdown_pin = True
        self.pi_state = "SHUTTING_DOWN"
        self.shutdown_progress = 20
        self.tx_frames += 1
        self._log("S3->PI", json.dumps({"cmd": "shutdown"}))
        self._log("PI->S3", json.dumps({"ack": "shutdown", "msg": "syncing rootfs..."}))
        self.rx_frames += 1

    def send_json(self, payload: dict) -> dict:
        raw = json.dumps(payload)
        self.tx_frames += 1
        self._log("S3->PI", raw)
        if self.pi_state != "RUNNING":
            reply = {"error": f"pi_not_ready:{self.pi_state}"}
            self._log("SYS", f"UART drop ({self.pi_state})")
            return reply
        cmd = str(payload.get("cmd", "")).lower()
        if cmd == "shutdown":
            self.request_shutdown()
            return {"ack": "shutdown", "state": self.pi_state}
        if cmd == "reboot":
            self.pi_state = "BOOTING"
            self.pi_alive_pin = False
            self.boot_progress = 10
            reply = {"ack": "reboot", "state": self.pi_state}
        elif cmd == "ping":
            reply = {"ack": "pong", "uptime_s": round(self.uptime_s, 1), "v5_pi": self.pi_v5}
        elif cmd == "motors":
            reply = {"ack": "motors_ok", "m1": payload.get("m1", 0), "m2": payload.get("m2", 0)}
        else:
            reply = {"ack": "telemetry_rx", "alive": int(self.pi_alive_pin), "v5_pi": self.pi_v5}
        self._log("PI->S3", json.dumps(reply))
        self.rx_frames += 1
        return reply

    def to_dict(self) -> dict:
        return asdict(self)


def run_dual_brain_demo() -> dict:
    """Execute a scripted RoboESP-S3 v5 dual-brain lifecycle demo."""
    db = DualBrainState()
    db.power_on(5.078)
    for _ in range(3):
        db.tick(1.0)
    db.send_json({"cmd": "ping"})
    db.send_json({"v5": 1, "alive": 1, "ms": 3000})
    db.request_shutdown()
    for _ in range(3):
        db.tick(1.0)
    db.power_off(0.0)
    return db.to_dict()


def ts_epoch_ms() -> int:
    return int(time.time() * 1000)
