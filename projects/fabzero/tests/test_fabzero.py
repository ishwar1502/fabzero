"""Automated smoke & regression tests for FabZero v0.1.0."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from fabzero.importer import load_kicad_project
from fabzero.safety_lint import run_safety_lint
from fabzero.exporter import build_velxio_board, build_wokwi_diagram, build_html_report


def test_roboesp_s3_v5_benchmark() -> None:
    cat = ROOT / "catalog" / "parts.json"
    kicad_dir = ROOT / "examples" / "roboesp_s3_v5" / "kicad"
    board = load_kicad_project(kicad_dir, catalog_path=cat)

    assert board["layer_count"] == 6
    assert board["dimensions_mm"]["width"] == 100.0
    assert board["dimensions_mm"]["height"] == 100.0
    assert board["component_count"] >= 200
    assert board["routing_stats"]["segments_total"] == 2293

    safety = run_safety_lint(board, catalog_path=cat)
    assert safety["summary"]["fail"] == 0, safety["checks"]
    assert safety["summary"]["warn"] == 0, safety["checks"]

    addrs = {d["address"] for d in safety["i2c_devices"]}
    expected = {"0x20", "0x29", "0x3C", "0x40", "0x41", "0x42", "0x51", "0x68", "0x76"}
    assert addrs == expected, f"Expected {expected}, got {addrs}"

    vb = build_velxio_board(board, safety)
    assert vb["primary_mcu"]["velxio_target"] == "esp32-s3"
    assert vb["companion_sbc"]["velxio_target"] == "raspberry-pi-3"
    assert len(vb["wasm_chips"]) >= 8

    wk = build_wokwi_diagram(board)
    assert wk["version"] == 1 and len(wk["parts"]) >= 6

    html = build_html_report(board, safety)
    assert "FabZero Pre-Fabrication" in html and "0x42" in html


def test_i2c_collision_caught() -> None:
    """Confirm FabZero actually catches a real I2C collision if someone shorts A1 to GND!"""
    cat = ROOT / "catalog" / "parts.json"
    board = load_kicad_project(ROOT / "examples" / "roboesp_s3_v5" / "kicad", catalog_path=cat)
    u22 = next(c for c in board["components"] if c["ref"] == "U22")
    u22["pins"]["2"] = "GND"  # Force U22 from 0x42 -> 0x40 (collides with U10!)
    safety = run_safety_lint(board, catalog_path=cat)
    assert safety["summary"]["fail"] >= 1
    assert any(ch["rule"] == "I2C_COLLISION" and ch["status"] == "FAIL" for ch in safety["checks"])


if __name__ == "__main__":
    test_roboesp_s3_v5_benchmark()
    test_i2c_collision_caught()
    print("ALL FABZERO PHASE 1 TESTS PASSED!")
