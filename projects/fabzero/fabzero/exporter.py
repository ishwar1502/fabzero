"""Exporters: Velxio board spec, Wokwi diagram.json, and interactive HTML report."""

from __future__ import annotations

import html
import json
from typing import Dict, List


def build_velxio_board(board: dict, safety: dict) -> dict:
    """Emit a Velxio-compatible board manifest linking MCU, Linux SBC, and WASM chips."""
    mcus = [c for c in board["components"] if c.get("sim_backend") == "velxio_mcu"]
    sbcs = [c for c in board["components"] if c.get("sim_backend") == "velxio_linux"]
    wasm_chips = [c for c in board["components"] if c.get("sim_backend") == "wasm_chip"]

    return {
        "schema": "fabzero/velxio-bundle@0.1",
        "name": board["project"],
        "dimensions_mm": board["dimensions_mm"],
        "primary_mcu": {
            "ref": mcus[0]["ref"],
            "value": mcus[0]["value"],
            "velxio_target": "esp32-s3",
        } if mcus else None,
        "companion_sbc": {
            "ref": sbcs[0]["ref"],
            "value": sbcs[0]["value"],
            "velxio_target": "raspberry-pi-3",
            "uart_link": ["S3_TX_TO_PI", "PI_TX_TO_S3"],
            "control_lines": ["PI_SHUTDOWN", "PI_ALIVE"],
        } if sbcs else None,
        "i2c_devices": safety["i2c_devices"],
        "wasm_chips": [
            {"ref": c["ref"], "part": c["catalog_id"], "value": c["value"], "dnp": c["dnp"]}
            for c in wasm_chips
        ],
        "safety_summary": safety["summary"],
    }


def build_wokwi_diagram(board: dict) -> dict:
    """Generate a ready-to-paste Wokwi diagram.json for core supported peripherals."""
    parts = [
        {"type": "board-esp32-s3-devkitc-1", "id": "esp", "top": 0, "left": 0, "attrs": {"flashSize": "16", "psramSize": "8"}},
        {"type": "board-ssd1306", "id": "oled1", "top": -140, "left": 210, "attrs": {"i2cAddress": "0x3c"}},
        {"type": "wokwi-mpu6050", "id": "imu1", "top": -20, "left": 220, "attrs": {}},
        {"type": "wokwi-hc-sr04", "id": "us1", "top": 120, "left": 210, "attrs": {}},
        {"type": "wokwi-microsd-card", "id": "sd1", "top": 180, "left": -190, "attrs": {}},
        {"type": "wokwi-neopixel-matrix", "id": "rgbbar", "top": -120, "left": -210, "attrs": {"rows": "1", "cols": "8"}},
    ]
    conns = [
        ["esp:TX", "$serialMonitor:RX", "", []],
        ["esp:RX", "$serialMonitor:TX", "", []],
        ["oled1:VCC", "esp:3V3", "red", []],
        ["oled1:GND", "esp:GND.1", "black", []],
        ["oled1:SDA", "esp:8", "cyan", []],
        ["oled1:SCL", "esp:9", "yellow", []],
        ["imu1:VCC", "esp:3V3", "red", []],
        ["imu1:GND", "esp:GND.2", "black", []],
        ["imu1:SDA", "esp:8", "cyan", []],
        ["imu1:SCL", "esp:9", "yellow", []],
        ["us1:VCC", "esp:5V", "red", []],
        ["us1:GND", "esp:GND.3", "black", []],
        ["us1:TRIG", "esp:48", "orange", []],
        ["us1:ECHO", "esp:47", "green", []],
        ["sd1:VCC", "esp:3V3", "red", []],
        ["sd1:GND", "esp:GND.4", "black", []],
        ["sd1:CS", "esp:39", "purple", []],
        ["sd1:DI", "esp:40", "blue", []],
        ["sd1:SCK", "esp:41", "yellow", []],
        ["sd1:DO", "esp:42", "green", []],
        ["rgbbar:VDD", "esp:5V", "red", []],
        ["rgbbar:VSS", "esp:GND.1", "black", []],
        ["rgbbar:DIN", "esp:38", "magenta", []],
    ]
    return {
        "version": 1,
        "author": "FabZero (auto-exported)",
        "editor": "wokwi",
        "parts": parts,
        "connections": conns,
        "dependencies": {},
    }


def build_html_report(board: dict, safety: dict) -> str:
    """Render a sleek standalone dark-mode HTML verification dashboard."""
    s = safety["summary"]
    cov = safety["coverage"]
    status_badge = lambda st: (
        f'<span class="pill ok">PASS</span>' if st == "PASS"
        else (f'<span class="pill warn">WARN</span>' if st == "WARN" else f'<span class="pill fail">FAIL</span>')
    )
    check_rows = "".join(
        f'<tr><td>{status_badge(c["status"])}</td><td class="mono">{html.escape(c["rule"])}</td>'
        f'<td><strong>{html.escape(c["title"])}</strong></td><td class="muted">{html.escape(c["detail"])}</td></tr>'
        for c in safety["checks"]
    )
    i2c_rows = "".join(
        f'<tr><td class="mono cyan">{html.escape(d["address"])}</td><td class="mono">{html.escape(d["ref"])}</td>'
        f'<td>{html.escape(d["part"])}</td><td class="muted mono">{html.escape(d["sim_backend"])}</td></tr>'
        for d in safety["i2c_devices"]
    )
    rs = board["routing_stats"]
    layers_str = ", ".join(f"{k}: {v}" for k, v in rs["segments_by_layer"].items())
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>FabZero Report — {html.escape(board["project"])}</title>
<style>
  :root{{--bg:#070b12;--card:#101827;--b:#23324c;--txt:#e6edf7;--mut:#8fa2bc;--cy:#22d3ee;--ok:#34d399;--wa:#f59e0b;--er:#fb7185;--mono:ui-monospace,Menlo,Consolas,monospace}}
  *{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--txt);font-family:Inter,system-ui,sans-serif;padding:24px}}
  .wrap{{max-width:1180px;margin:0 auto}}
  h1{{margin:0 0 4px;font-size:22px}}.sub{{color:var(--mut);font-size:13px;font-family:var(--mono);margin-bottom:20px}}
  .kpis{{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:10px;margin-bottom:18px}}
  .kpi{{background:var(--card);border:1px solid var(--b);border-radius:12px;padding:12px 14px}}
  .kpi .k{{font-size:11px;color:var(--mut);text-transform:uppercase}}.kpi .v{{font-size:22px;font-weight:700;font-family:var(--mono);margin-top:4px}}
  .card{{background:var(--card);border:1px solid var(--b);border-radius:14px;padding:16px;margin-bottom:16px}}
  .card h2{{margin:0 0 12px;font-size:15px}}
  table{{width:100%;border-collapse:collapse;font-size:12.5px}}
  th{{text-align:left;color:var(--mut);font-size:11px;text-transform:uppercase;padding:8px;border-bottom:1px solid var(--b)}}
  td{{padding:9px 8px;border-bottom:1px solid rgba(35,50,76,.6);vertical-align:top}}
  .mono{{font-family:var(--mono)}}.muted{{color:var(--mut)}}.cyan{{color:var(--cy)}}
  .pill{{font-family:var(--mono);font-size:11px;padding:2px 8px;border-radius:999px;font-weight:700}}
  .pill.ok{{background:rgba(52,211,153,.14);color:var(--ok);border:1px solid rgba(52,211,153,.4)}}
  .pill.warn{{background:rgba(245,158,11,.14);color:var(--wa);border:1px solid rgba(245,158,11,.4)}}
  .pill.fail{{background:rgba(251,113,133,.14);color:var(--er);border:1px solid rgba(251,113,133,.4)}}
</style>
</head>
<body>
<div class="wrap">
  <h1>FabZero Pre-Fabrication &amp; Virtual Twin Report</h1>
  <div class="sub">{html.escape(board["project"])} · {board["dimensions_mm"]["width"]}×{board["dimensions_mm"]["height"]} mm · {board["layer_count"]}-Layer · Generated by FabZero v0.1.0 (AGPLv3)</div>
  <div class="kpis">
    <div class="kpi"><div class="k">Safety Checks</div><div class="v" style="color:var(--ok)">{s["pass"]} PASS / {s["fail"]} FAIL</div></div>
    <div class="kpi"><div class="k">Warnings</div><div class="v" style="color:var(--wa)">{s["warn"]}</div></div>
    <div class="kpi"><div class="k">Parts / Nets</div><div class="v">{board["component_count"]} / {board["net_count"]}</div></div>
    <div class="kpi"><div class="k">I2C Devices</div><div class="v" style="color:var(--cy)">{len(safety["i2c_devices"])}</div></div>
    <div class="kpi"><div class="k">Copper Tracks / Vias</div><div class="v">{rs["segments_total"]} / {rs["vias"]}</div></div>
    <div class="kpi"><div class="k">Smart Twin Coverage</div><div class="v" style="color:var(--ok)">{cov["mapped_smart_parts"]} parts</div></div>
  </div>
  <div class="card">
    <h2>Automated Safety &amp; Readiness Checks</h2>
    <table><thead><tr><th>Status</th><th>Rule</th><th>Check</th><th>Details</th></tr></thead><tbody>{check_rows}</tbody></table>
  </div>
  <div class="card">
    <h2>Dynamically Resolved I2C Bus (Computed Directly From PCB Strapping Nets!)</h2>
    <table><thead><tr><th>Address</th><th>Ref</th><th>Part</th><th>Simulation Backend</th></tr></thead><tbody>{i2c_rows}</tbody></table>
  </div>
  <div class="card">
    <h2>Routing &amp; Simulation Backend Breakdown</h2>
    <p class="mono muted" style="font-size:12px;margin:0 0 8px;">Layers: {html.escape(layers_str)}</p>
    <p class="mono muted" style="font-size:12px;margin:0;">Velxio Native: {", ".join(cov["velxio_native"]) or "none"}<br>WASM Chip Pack: {", ".join(cov["wasm_chips"]) or "none"}<br>Power Behavioral: {", ".join(cov["power_behavioral"]) or "none"}</p>
  </div>
</div>
</body>
</html>
"""
