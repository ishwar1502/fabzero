"""Automated smoke, universality, and regression tests for FabZero v0.2.0."""

from __future__ import annotations

import json
import sys
import tempfile
import threading
import unittest
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fabzero.catalog import validate_catalog
from fabzero.dual_brain import DualBrainState, run_dual_brain_demo
from fabzero.exporter import build_html_report, build_velxio_board, build_wokwi_diagram
from fabzero.importer import load_kicad_project
from fabzero.power_sim import PowerInputs, run_default_scenarios, step_power_sim
from fabzero.safety_lint import run_safety_lint
from fabzero.server import create_server
from fabzero.velxio_export import build_velxio_vlx, dump_velxio_vlx

CAT = ROOT / "catalog" / "parts.json"
V5_KICAD = ROOT / "examples" / "roboesp_s3_v5" / "kicad"

MINIMAL_SYNTHETIC_PCB = """(kicad_pcb (version 20221018) (generator fabzero_test)
  (layers
    (0 "F.Cu" signal)
    (31 "B.Cu" signal)
    (44 "Edge.Cuts" user)
  )
  (net 0 "")
  (net 1 "GND")
  (net 2 "+3V3")
  (net 3 "+5V")
  (net 4 "I2C_SDA")
  (net 5 "I2C_SCL")
  (net 6 "U2_A0")
  (net 7 "U3_A0")
  (gr_line (start 10 10) (end 60 10) (layer "Edge.Cuts"))
  (gr_line (start 60 10) (end 60 40) (layer "Edge.Cuts"))
  (gr_line (start 60 40) (end 10 40) (layer "Edge.Cuts"))
  (gr_line (start 10 40) (end 10 10) (layer "Edge.Cuts"))
  (footprint "RF_Module:ESP32-S3-WROOM-1" (layer "F.Cu") (at 20 25)
    (property "Reference" "U1")
    (property "Value" "ESP32-S3-WROOM-1")
    (pad "1" smd rect (at 0 0) (size 1 1) (layers "F.Cu") (net 1 "GND"))
    (pad "2" smd rect (at 2 0) (size 1 1) (layers "F.Cu") (net 2 "+3V3"))
    (pad "4" smd rect (at 4 0) (size 1 1) (layers "F.Cu") (net 3 "+5V"))
    (pad "12" smd rect (at 6 0) (size 1 1) (layers "F.Cu") (net 4 "I2C_SDA"))
    (pad "17" smd rect (at 8 0) (size 1 1) (layers "F.Cu") (net 5 "I2C_SCL"))
  )
  (footprint "Package_SO:TSSOP-28" (layer "F.Cu") (at 35 20)
    (property "Reference" "U2")
    (property "Value" "PCA9685PW")
    (pad "1" smd rect (at 0 0) (size 0.6 0.6) (layers "F.Cu") (net 6 "U2_A0"))
    (pad "2" smd rect (at 1 0) (size 0.6 0.6) (layers "F.Cu") (net 1 "GND"))
    (pad "3" smd rect (at 2 0) (size 0.6 0.6) (layers "F.Cu") (net 1 "GND"))
    (pad "4" smd rect (at 3 0) (size 0.6 0.6) (layers "F.Cu") (net 1 "GND"))
    (pad "5" smd rect (at 4 0) (size 0.6 0.6) (layers "F.Cu") (net 1 "GND"))
    (pad "24" smd rect (at 5 0) (size 0.6 0.6) (layers "F.Cu") (net 1 "GND"))
  )
  (footprint "Resistor_SMD:R_0402" (layer "F.Cu") (at 35 24)
    (property "Reference" "R1")
    (property "Value" "10k")
    (pad "1" smd rect (at 0 0) (size 0.5 0.5) (layers "F.Cu") (net 6 "U2_A0"))
    (pad "2" smd rect (at 1 0) (size 0.5 0.5) (layers "F.Cu") (net 2 "+3V3"))
  )
  (footprint "Sensor:BME280" (layer "F.Cu") (at 48 20)
    (property "Reference" "U3")
    (property "Value" "BME280")
    (pad "5" smd rect (at 0 0) (size 0.6 0.6) (layers "F.Cu") (net 7 "U3_A0"))
  )
  (footprint "Sensor:BME280" (layer "F.Cu") (at 48 30)
    (attr smd dnp)
    (property "Reference" "U4")
    (property "Value" "BME280")
    (pad "5" smd rect (at 0 0) (size 0.6 0.6) (layers "F.Cu") (net 7 "U3_A0"))
  )
  (footprint "Connector:OLED" (layer "F.Cu") (at 20 35)
    (property "Reference" "J1")
    (property "Value" "SSD1306")
    (pad "1" thru_hole circle (at 0 0) (size 1.5 1.5) (drill 0.8) (layers "*.Cu") (net 1 "GND"))
    (pad "2" thru_hole circle (at 2.54 0) (size 1.5 1.5) (drill 0.8) (layers "*.Cu") (net 2 "+3V3"))
    (pad "3" thru_hole circle (at 5.08 0) (size 1.5 1.5) (drill 0.8) (layers "*.Cu") (net 5 "I2C_SCL"))
    (pad "4" thru_hole circle (at 7.62 0) (size 1.5 1.5) (drill 0.8) (layers "*.Cu") (net 4 "I2C_SDA"))
  )
  (footprint "Resistor_SMD:R_0402" (layer "B.Cu") (at 48 24)
    (property "Reference" "R1")
    (property "Value" "10k")
    (pad "1" smd rect (at 0 0) (size 0.5 0.5) (layers "B.Cu") (net 7 "U3_A0"))
    (pad "2" smd rect (at 1 0) (size 0.5 0.5) (layers "B.Cu") (net 2 "+3V3"))
  )
  (segment (start 26 25) (end 27.62 35) (width 0.25) (layer "F.Cu") (net 4))
  (via (at 27 30) (size 0.45) (drill 0.2) (layers "F.Cu" "B.Cu") (net 4))
)
"""


class TestFabZero(unittest.TestCase):
    def test_catalog_valid(self) -> None:
        ok, errors = validate_catalog(CAT)
        self.assertTrue(ok, f"Catalog validation failed: {errors}")

    def test_roboesp_s3_v5_benchmark(self) -> None:
        board = load_kicad_project(V5_KICAD, catalog_path=CAT)
        self.assertEqual(board["schema"], "fabzero/board@0.2")
        self.assertEqual(board["layer_count"], 6)
        self.assertEqual(board["dimensions_mm"]["width"], 100.0)
        self.assertEqual(board["dimensions_mm"]["height"], 100.0)
        self.assertGreaterEqual(board["component_count"], 200)
        self.assertEqual(board["routing_stats"]["segments_total"], 2293)
        self.assertEqual(len(board["tracks"]), 2293)
        self.assertGreater(len(board["vias"]), 0)

        safety = run_safety_lint(board, catalog_path=CAT)
        self.assertEqual(safety["summary"]["fail"], 0, safety["checks"])
        self.assertEqual(safety["summary"]["warn"], 0, safety["checks"])

        addrs = {d["address"] for d in safety["i2c_devices"]}
        expected = {"0x20", "0x29", "0x3C", "0x40", "0x41", "0x42", "0x51", "0x68", "0x76"}
        self.assertEqual(addrs, expected)

        vb = build_velxio_board(board, safety, catalog_path=CAT)
        self.assertEqual(vb["primary_mcu"]["velxio_target"], "esp32-s3")
        self.assertEqual(vb["companion_sbc"]["velxio_target"], "raspberry-pi-3")
        self.assertEqual(sorted(vb["companion_sbc"]["uart_link"]), ["PI_TX_TO_S3", "S3_TX_TO_PI"])
        self.assertEqual(sorted(vb["companion_sbc"]["control_lines"]), ["PI_ALIVE", "PI_SHUTDOWN"])
        self.assertGreaterEqual(len(vb["wasm_chips"]), 8)

        # Verify Wokwi diagram is dynamically derived from PCB netlist (including series resistors & 9-LED chain!)
        wk = build_wokwi_diagram(board, catalog_path=CAT)
        self.assertEqual(wk["version"], 1)
        part_types = {p["type"] for p in wk["parts"]}
        for t in ("board-esp32-s3-devkitc-1", "board-ssd1306", "wokwi-mpu6050", "wokwi-hc-sr04", "wokwi-microsd-card", "wokwi-neopixel-matrix"):
            self.assertIn(t, part_types)
        rgb = next(p for p in wk["parts"] if p["type"] == "wokwi-neopixel-matrix")
        self.assertEqual(rgb["attrs"]["cols"], "9")
        conn_pairs = {(c[0], c[1]) for c in wk["connections"]}
        self.assertIn(("j21:SDA", "mcu:8"), conn_pairs)
        self.assertIn(("j21:SCL", "mcu:9"), conn_pairs)
        self.assertIn(("u8:VCC", "mcu:3V3"), conn_pairs)
        self.assertIn(("u8:SDA", "mcu:8"), conn_pairs)
        self.assertIn(("u8:SCL", "mcu:9"), conn_pairs)
        self.assertIn(("j9:TRIG", "mcu:48"), conn_pairs)
        self.assertIn(("j9:ECHO", "mcu:47"), conn_pairs)  # traced through R36 voltage divider!
        self.assertIn(("j20:CS", "mcu:39"), conn_pairs)
        self.assertIn(("rgb_chain_1:DIN", "mcu:38"), conn_pairs)  # traced through R6!

        # Verify offline standalone HTML integrity (zero external URLs)
        html = build_html_report(board, safety, velxio=vb, wokwi=wk)
        self.assertIn("FabZero Pre-Fabrication", html)
        self.assertIn("pcbCanvas", html)
        self.assertIn("0x42", html)
        self.assertNotIn("https://", html)
        self.assertNotIn("http://", html)

    def test_i2c_collision_caught(self) -> None:
        board = load_kicad_project(V5_KICAD, catalog_path=CAT)
        u22 = next(c for c in board["components"] if c["ref"] == "U22")
        u22["pins"]["2"] = "GND"  # Force U22 from 0x42 -> 0x40 (collides with U10)
        safety = run_safety_lint(board, catalog_path=CAT)
        self.assertGreaterEqual(safety["summary"]["fail"], 1)
        self.assertTrue(any(ch["rule"] == "I2C_COLLISION" and ch["status"] == "FAIL" for ch in safety["checks"]))

    def test_universal_synthetic_board_features(self) -> None:
        """Proves FabZero parses non-RoboESP gr_line boards, 1-hop resistor straps, DNP skip, voltage & duplicate checks."""
        with tempfile.TemporaryDirectory() as tmp:
            pcb = Path(tmp) / "MiniBoard.kicad_pcb"
            pcb.write_text(MINIMAL_SYNTHETIC_PCB, encoding="utf-8")

            board = load_kicad_project(Path(tmp), catalog_path=CAT)
            self.assertEqual(board["project"], "MiniBoard")
            self.assertEqual(board["dimensions_mm"]["width"], 50.0)
            self.assertEqual(board["dimensions_mm"]["height"], 30.0)
            self.assertEqual(len(board["outline"]), 4)
            self.assertEqual(board["duplicate_refs"], ["R1"])
            self.assertEqual(board["dnp_count"], 1)

            safety = run_safety_lint(board, catalog_path=CAT)
            by_rule = {ch["rule"]: ch for ch in safety["checks"]}
            # U2 A0 pulled up through R1 -> +3V3 => 0x41!
            u2 = next(d for d in safety["i2c_devices"] if d["ref"] == "U2")
            self.assertEqual(u2["address"], "0x41")
            # U3 A0 pulled up through R1 -> +3V3 => 0x77!
            u3 = next(d for d in safety["i2c_devices"] if d["ref"] == "U3")
            self.assertEqual(u3["address"], "0x77")
            # U4 is DNP -> skipped from I2C collision even though it shares U3_A0!
            self.assertEqual(by_rule["I2C_COLLISION"]["status"], "PASS")
            # Duplicate R1 caught!
            self.assertEqual(by_rule["DUPLICATE_REFDES"]["status"], "FAIL")
            # Direct +5V on U1.4 (3.3V ESP32-S3 IO4) caught!
            self.assertEqual(by_rule["VOLTAGE_DOMAIN"]["status"], "FAIL")

            # Wokwi export works dynamically on this unrelated board too
            wk = build_wokwi_diagram(board, catalog_path=CAT)
            conn_pairs = {(c[0], c[1]) for c in wk["connections"]}
            self.assertIn(("j1:SDA", "mcu:8"), conn_pairs)
            self.assertIn(("j1:SCL", "mcu:9"), conn_pairs)

            # Embedded payload is valid JSON
            html = build_html_report(board, safety, wokwi=wk)
            marker = '<script id="fz-data" type="application/json">'
            sidx = html.index(marker) + len(marker)
            eidx = html.index("</script>", sidx)
            parsed = json.loads(html[sidx:eidx])
            self.assertEqual(parsed["meta"]["project"], "MiniBoard")

    def test_wave1_chip_pack_present(self) -> None:
        chips_dir = ROOT / "chips"
        expected = ("pca9685", "pca9555", "ina226", "bme280", "vl53l0x", "pcf8563", "drv8833")
        for name in expected:
            cdir = chips_dir / name
            self.assertTrue((cdir / f"{name}.chip.c").is_file(), f"Missing {name}.chip.c")
            manifest = json.loads((cdir / f"{name}.chip.json").read_text(encoding="utf-8"))
            self.assertIn("pins", manifest)
            self.assertIn("AGPL", manifest.get("license", ""))

    def test_power_sim_and_fault_injection(self) -> None:
        # Nominal 2S pack
        nom = step_power_sim(PowerInputs(cell1_v=3.85, cell2_v=3.85, motor_load_a=0.8, servo_load_a=0.5, pi_load_a=1.2))
        self.assertEqual(nom.bms_state, "OK")
        self.assertAlmostEqual(nom.v_bus, 7.70, places=2)
        self.assertAlmostEqual(nom.v_5v_pi, 5.078, places=2)
        self.assertAlmostEqual(nom.v_3v3, 3.315, places=2)
        self.assertFalse(nom.drv_fault)

        # UVLO trip below 2.90V/cell cuts VMOT & 3V3 without USB-C, keeps 3V3 with USB-C!
        uv = step_power_sim(PowerInputs(cell1_v=2.75, cell2_v=3.50, motor_load_a=1.0))
        self.assertEqual(uv.bms_state, "UVLO_CUT")
        self.assertEqual(uv.v_bus, 0.0)
        self.assertEqual(uv.i_total_a, 0.0)
        self.assertEqual(uv.v_3v3, 0.0)
        self.assertTrue(uv.bms_uv_latched)
        # Hysteresis holds UVLO at 2.98V, clears at 3.10V
        hold = step_power_sim(PowerInputs(cell1_v=2.98, cell2_v=3.50, bms_uv_latched=True))
        self.assertEqual(hold.bms_state, "UVLO_CUT")
        rec = step_power_sim(PowerInputs(cell1_v=3.10, cell2_v=3.50, bms_uv_latched=True))
        self.assertEqual(rec.bms_state, "OK")

        # UVLO with USB-C backup keeps +3V3 alive via diode-OR
        usb_bak = step_power_sim(PowerInputs(usb_c_connected=True, cell1_v=2.75, cell2_v=3.50))
        self.assertEqual(usb_bak.bms_state, "UVLO_CUT")
        self.assertAlmostEqual(usb_bak.v_3v3, 3.30, places=2)
        self.assertTrue(usb_bak.charging)

        # DRV8833 motor stall (>3.5A) asserts fault
        stall = step_power_sim(PowerInputs(cell1_v=3.85, cell2_v=3.85, motor_load_a=4.2))
        self.assertTrue(stall.drv_fault)

        # Default scenarios run cleanly
        scenarios = run_default_scenarios()
        self.assertEqual(len(scenarios), 6)

    def test_dual_brain_safe_and_unsafe_shutdown(self) -> None:
        # Clean scripted lifecycle has zero unsafe power cuts
        demo = run_dual_brain_demo()
        self.assertEqual(demo["pi_state"], "OFF")
        self.assertEqual(demo["unsafe_cuts"], 0)
        self.assertGreaterEqual(demo["rx_frames"], 3)

        # Hard cutting +5V_PI while RUNNING increments unsafe_cuts
        db = DualBrainState()
        db.power_on(5.08)
        for _ in range(3):
            db.tick(1.0)
        self.assertEqual(db.pi_state, "RUNNING")
        self.assertTrue(db.pi_alive_pin)
        reply = db.send_json({"cmd": "ping"})
        self.assertEqual(reply["ack"], "pong")
        db.power_off(0.0)
        self.assertEqual(db.unsafe_cuts, 1)
        self.assertFalse(db.pi_alive_pin)

    def test_server_api_end_to_end(self) -> None:
        srv, _ = create_server(host="127.0.0.1", port=0, catalog_path=CAT, demo_kicad_dir=V5_KICAD)
        port = srv.server_address[1]
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        try:
            base = f"http://127.0.0.1:{port}"
            health = json.loads(urllib.request.urlopen(f"{base}/api/health", timeout=5).read())
            self.assertEqual(health["status"], "ok")
            self.assertEqual(health["chips_wasm"], 7)

            chips = json.loads(urllib.request.urlopen(f"{base}/api/chips", timeout=5).read())
            self.assertEqual(len(chips["chips"]), 7)

            sim = json.loads(urllib.request.urlopen(f"{base}/api/sim", timeout=5).read())
            self.assertEqual(len(sim["scenarios"]), 6)

            tc = json.loads(urllib.request.urlopen(f"{base}/api/toolchains", timeout=5).read())
            self.assertIn("docker", tc)
            self.assertIn("qemu-xtensa", tc)

            wb_html = urllib.request.urlopen(f"{base}/workbench", timeout=5).read().decode("utf-8")
            self.assertIn("FabZero Circuits", wb_html)
            self.assertIn("btnSim", wb_html)
            self.assertIn("/static/wokwi_elements.js", wb_html)
            self.assertNotIn("https://", wb_html)

            # Static bundled assets (real @wokwi/elements + real CAD PCB artwork)
            js_bytes = urllib.request.urlopen(f"{base}/static/wokwi_elements.js", timeout=5).read()
            self.assertGreater(len(js_bytes), 30000)
            png_top = urllib.request.urlopen(f"{base}/static/roboesp_v5_top.png", timeout=5).read()
            self.assertTrue(png_top.startswith(b"\x89PNG"))
            png_bot = urllib.request.urlopen(f"{base}/static/roboesp_v5_bottom.png", timeout=5).read()
            self.assertTrue(png_bot.startswith(b"\x89PNG"))

            # Dual-brain REST cycle
            def post(path: str, data: dict) -> dict:
                req = urllib.request.Request(
                    f"{base}{path}",
                    data=json.dumps(data).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                return json.loads(urllib.request.urlopen(req, timeout=10).read())

            st = post("/api/dual-brain", {"action": "boot"})["state"]
            self.assertEqual(st["pi_state"], "RUNNING")
            self.assertTrue(st["pi_alive_pin"])
            st = post("/api/dual-brain", {"action": "shutdown"})["state"]
            self.assertEqual(st["pi_state"], "HALTED")

            # Upload real synthetic .kicad_pcb -> retrieve generated report HTML
            up = post("/api/inspect", {"files": [{"name": "UploadTest.kicad_pcb", "content": MINIMAL_SYNTHETIC_PCB}]})
            self.assertEqual(up["project"], "UploadTest")
            self.assertEqual(up["summary"]["fail"], 2)
            rep_html = urllib.request.urlopen(f"{base}{up['report_url']}", timeout=5).read().decode("utf-8")
            self.assertIn("FabZero Pre-Fabrication", rep_html)
            self.assertIn("UploadTest", rep_html)

            # Native Velxio .vlx download endpoint
            vlx_raw = urllib.request.urlopen(f"{base}/api/demo/vlx", timeout=5).read().decode("utf-8")
            vlx_obj = json.loads(vlx_raw)
            self.assertEqual(vlx_obj["format"], "velxio-project")
            self.assertEqual(vlx_obj["version"], 1)
        finally:
            srv.shutdown()
            srv.server_close()
            t.join(timeout=2)

    def test_velxio_vlx_and_sdk_adapters(self) -> None:
        board = load_kicad_project(V5_KICAD, catalog_path=CAT)
        safety = run_safety_lint(board, catalog_path=CAT)
        vb = build_velxio_board(board, safety, catalog_path=CAT)
        wk = build_wokwi_diagram(board, catalog_path=CAT)
        fw = ROOT / "examples" / "roboesp_s3_v5" / "firmware" / "main.cpp"
        vlx = build_velxio_vlx(board, safety, wk, vb, firmware_path=fw)
        raw = dump_velxio_vlx(vlx)

        self.assertEqual(vlx["format"], "velxio-project")
        self.assertEqual(vlx["activeBoardId"], "esp32-s3")
        self.assertIn("group-esp32-s3", vlx["fileGroups"])
        self.assertIn("RoboESP-S3 v5.0", vlx["fileGroups"]["group-esp32-s3"][0]["content"])
        # Confirm ssd1306 pin alias normalization (SDA->DATA, SCL->CLK, VCC->VIN)
        oled_pins = {
            w["start"]["pinName"]
            for w in vlx["wires"]
            if w["start"]["componentId"] == "j21"
        }
        self.assertEqual(oled_pins, {"DATA", "CLK", "VIN", "GND"})

        # All 6 real velxio-chip.h SDK adapters & manifests present
        vx_dir = ROOT / "chips" / "velxio_sdk"
        for name in ("pca9685_vx", "pca9555_vx", "ina226_vx", "bme280_vx", "vl53l0x_vx", "pcf8563_vx"):
            c_src = (vx_dir / f"{name}.c").read_text(encoding="utf-8")
            self.assertIn('#include "velxio-chip.h"', c_src)
            self.assertIn("void chip_setup(void)", c_src)
            man = json.loads((vx_dir / f"{name}.chip.json").read_text(encoding="utf-8"))
            self.assertEqual(man["schema"], "velxio-chip/v1")

        # When upstream Velxio is cloned locally, validate directly against Velxio's own parse_vlx()!
        upstream_backend = ROOT / "upstream" / "velxio" / "backend"
        if (upstream_backend / "app" / "mcp" / "vlx.py").is_file():
            sys.path.insert(0, str(upstream_backend))
            from app.mcp.vlx import parse_vlx
            parsed = parse_vlx(raw)
            self.assertEqual(parsed["circuit"]["board_fqbn"], "esp32:esp32:esp32s3")
            self.assertGreaterEqual(len(parsed["circuit"]["components"]), 6)


if __name__ == "__main__":
    unittest.main(verbosity=2)
