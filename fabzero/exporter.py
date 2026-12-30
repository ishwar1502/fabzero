"""Exporters: dynamic Velxio bundle, netlist-driven Wokwi diagram.json, and offline interactive PCB studio."""

from __future__ import annotations

import html
import json
import re
from collections import defaultdict, deque
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

from . import __version__
from .catalog import load_catalog
from .twin_ui import TWIN_CSS, TWIN_JS, load_wasm_base64_map

_RAIL_3V3_RE = re.compile(r"^(?:\+?3V3(?:_[A-Z0-9]+)?|\+?3\.3V(?:_[A-Z0-9]+)?|VDD(?:_3V3)?)$", re.IGNORECASE)
_RAIL_5V_RE = re.compile(r"^(?:\+?5V(?:_[A-Z0-9]+)?|V_LOGIC_5V|VBUS)$", re.IGNORECASE)
_RAIL_GND_NAMES = {"GND", "VSS", "PGND", "AGND", "DGND"}


def _build_resistor_graph(comps: List[dict]) -> Dict[str, List[str]]:
    """Build net-to-net adjacency across populated 2-pin series resistors."""
    adj: Dict[str, List[str]] = defaultdict(list)
    for c in comps:
        if c.get("dnp") or not c["ref"].startswith("R"):
            continue
        pins = [n for n in c["pins"].values() if n and n != "NC"]
        if len(pins) == 2 and pins[0] != pins[1]:
            adj[pins[0]].append(pins[1])
            adj[pins[1]].append(pins[0])
    return adj


def _trace_mcu_pin(
    start_net: str,
    net_to_mcu_pin: Dict[str, str],
    res_adj: Dict[str, List[str]],
    max_hops: int = 2,
) -> Optional[str]:
    """Trace a peripheral net directly or through series resistors back to an MCU pin name."""
    if not start_net or start_net == "NC":
        return None
    if start_net in net_to_mcu_pin:
        return net_to_mcu_pin[start_net]
    seen: Set[str] = {start_net}
    q: deque[Tuple[str, int]] = deque([(start_net, 0)])
    while q:
        net, depth = q.popleft()
        if depth >= max_hops:
            continue
        for nxt in res_adj.get(net, []):
            if nxt in seen or nxt.upper() in ("GND", "VSS", "PGND", "AGND"):
                continue
            if nxt in net_to_mcu_pin:
                return net_to_mcu_pin[nxt]
            seen.add(nxt)
            q.append((nxt, depth + 1))
    return None


def _shared_signal_nets(a: dict, b: dict) -> List[str]:
    skip = {"GND", "VSS", "PGND", "AGND", "NC"}
    a_nets = {n for n in a["pins"].values() if n and n not in skip}
    b_nets = {n for n in b["pins"].values() if n and n not in skip}
    shared = []
    for n in sorted(a_nets & b_nets):
        u = n.upper()
        if u.startswith("+") or u in ("VBUS", "VMOT", "VBAT", "VSYS", "VDD", "V_LOGIC_5V"):
            continue
        shared.append(n)
    return shared


def build_velxio_board(board: dict, safety: dict, catalog_path: Optional[Path] = None) -> dict:
    """Emit a Velxio-compatible board manifest derived dynamically from board.json and catalog."""
    catalog = load_catalog(catalog_path).get("parts", {})
    mcus = [c for c in board["components"] if c.get("sim_backend") == "velxio_mcu" and not c.get("dnp")]
    sbcs = [c for c in board["components"] if c.get("sim_backend") == "velxio_linux" and not c.get("dnp")]
    wasm_chips = [c for c in board["components"] if c.get("sim_backend") == "wasm_chip"]
    native_periphs = [c for c in board["components"] if c.get("sim_backend") == "velxio_builtin"]
    power_parts = [c for c in board["components"] if c.get("sim_backend") == "power_behavioral"]

    primary_mcu = None
    if mcus:
        m = mcus[0]
        entry = catalog.get(m.get("catalog_id") or "", {})
        primary_mcu = {
            "ref": m["ref"],
            "value": m["value"],
            "velxio_target": entry.get("velxio_board", "generic-mcu"),
        }

    companion_sbc = None
    if sbcs:
        s = sbcs[0]
        entry = catalog.get(s.get("catalog_id") or "", {})
        shared = _shared_signal_nets(mcus[0], s) if mcus else []
        uart_nets = [n for n in shared if any(k in n.upper() for k in ("TX", "RX", "UART"))]
        ctrl_nets = [n for n in shared if n not in uart_nets]
        companion_sbc = {
            "ref": s["ref"],
            "value": s["value"],
            "velxio_target": entry.get("velxio_board", "raspberry-pi-3"),
            "shared_nets": shared,
            "uart_link": uart_nets,
            "control_lines": ctrl_nets,
        }

    return {
        "schema": "fabzero/velxio-bundle@0.2",
        "name": board["project"],
        "dimensions_mm": board["dimensions_mm"],
        "layer_count": board["layer_count"],
        "primary_mcu": primary_mcu,
        "companion_sbc": companion_sbc,
        "i2c_devices": safety["i2c_devices"],
        "power_rails": safety.get("power_rails", []),
        "wasm_chips": [
            {"ref": c["ref"], "part": c["catalog_id"], "value": c["value"], "dnp": c["dnp"]}
            for c in wasm_chips
        ],
        "native_peripherals": [
            {"ref": c["ref"], "part": c["catalog_id"], "value": c["value"], "dnp": c["dnp"]}
            for c in native_periphs
        ],
        "power_components": [
            {"ref": c["ref"], "part": c["catalog_id"], "value": c["value"], "dnp": c["dnp"]}
            for c in power_parts
        ],
        "safety_summary": safety["summary"],
    }


def _find_led_chains(comps: List[dict], catalog: dict) -> List[List[dict]]:
    """Group daisy-chained WS2812B-style addressable LEDs via DOUT -> DIN net tracing."""
    leds = []
    for c in comps:
        if c.get("dnp"):
            continue
        entry = catalog.get(c.get("catalog_id") or "", {})
        if entry.get("wokwi_chain_pins"):
            leds.append(c)
    if not leds:
        return []

    by_din: Dict[str, List[dict]] = defaultdict(list)
    dout_nets: Set[str] = set()
    for c in leds:
        cp = catalog[c["catalog_id"]]["wokwi_chain_pins"]
        din = c["pins"].get(cp["din"], "NC")
        dout = c["pins"].get(cp["dout"], "NC")
        if din != "NC":
            by_din[din].append(c)
        if dout != "NC":
            dout_nets.add(dout)

    # Chain heads have DIN not driven by another LED's DOUT
    heads = [
        c for c in leds
        if c["pins"].get(catalog[c["catalog_id"]]["wokwi_chain_pins"]["din"], "NC") not in dout_nets
    ]
    if not heads:
        heads = [leds[0]]

    visited: Set[str] = set()
    chains: List[List[dict]] = []
    for h in heads:
        if h["ref"] in visited:
            continue
        chain: List[dict] = []
        cur: Optional[dict] = h
        while cur and cur["ref"] not in visited:
            visited.add(cur["ref"])
            chain.append(cur)
            cp = catalog[cur["catalog_id"]]["wokwi_chain_pins"]
            dout = cur["pins"].get(cp["dout"], "NC")
            nxt_list = [x for x in by_din.get(dout, []) if x["ref"] not in visited]
            cur = nxt_list[0] if nxt_list else None
        if chain:
            chains.append(chain)
    return chains


def _pin_wire_color(wokwi_pin: str) -> str:
    wp = wokwi_pin.upper()
    if wp in ("VCC", "VDD"):
        return "red"
    if wp in ("GND", "VSS"):
        return "black"
    if "SDA" in wp:
        return "cyan"
    if "SCL" in wp or "SCK" in wp:
        return "yellow"
    if "TRIG" in wp:
        return "orange"
    if "ECHO" in wp or "DO" in wp:
        return "green"
    if "DI" in wp:
        return "blue"
    if "CS" in wp:
        return "purple"
    if "DIN" in wp:
        return "magenta"
    return "gray"


def build_wokwi_diagram(board: dict, catalog_path: Optional[Path] = None) -> dict:
    """Dynamically synthesize a Wokwi diagram.json directly from board.json components and netlist."""
    catalog = load_catalog(catalog_path).get("parts", {})
    comps = board["components"]
    res_adj = _build_resistor_graph(comps)

    mcus = [
        c for c in comps
        if not c.get("dnp")
        and c.get("sim_backend") == "velxio_mcu"
        and catalog.get(c.get("catalog_id") or "", {}).get("wokwi_type")
    ]
    parts: List[dict] = []
    conns: List[list] = []
    net_to_mcu_pin: Dict[str, str] = {}

    if not mcus:
        return {
            "version": 1,
            "author": f"FabZero v{__version__} (auto-exported)",
            "editor": "wokwi",
            "parts": parts,
            "connections": conns,
            "dependencies": {},
            "notes": ["No Wokwi-compatible MCU found in catalog for this board."],
        }

    mcu = mcus[0]
    mcu_entry = catalog[mcu["catalog_id"]]
    pin_map: Dict[str, str] = mcu_entry.get("pin_map", {})
    mcu_id = "mcu"
    parts.append({
        "type": mcu_entry["wokwi_type"],
        "id": mcu_id,
        "top": 0,
        "left": 0,
        "attrs": dict(mcu_entry.get("wokwi_attrs", {})),
    })

    # Serial monitor wiring
    conns.append([f"{mcu_id}:TX", "$serialMonitor:RX", "", []])
    conns.append([f"{mcu_id}:RX", "$serialMonitor:TX", "", []])

    # Build net -> MCU GPIO name mapping directly from PCB footprint pads
    for pad_num, net in mcu["pins"].items():
        if not net or net == "NC":
            continue
        gpio = pin_map.get(str(pad_num), str(pad_num))
        if gpio in ("GND", "3V3", "EN", "TX", "RX"):
            continue
        net_to_mcu_pin[net] = gpio

    # Place non-chained supported peripherals around the MCU
    gnd_idx = 0
    def next_gnd() -> str:
        nonlocal gnd_idx
        gnd_idx += 1
        return f"{mcu_id}:GND.{(gnd_idx - 1) % 4 + 1}"

    slot_positions = [(-150, 220), (-20, 230), (120, 220), (200, -190), (-140, -210), (40, -220), (-250, 120), (250, 100)]
    slot_idx = 0

    for c in comps:
        if c["ref"] == mcu["ref"] or c.get("dnp"):
            continue
        cid = c.get("catalog_id")
        if not cid:
            continue
        entry = catalog.get(cid, {})
        wtype = entry.get("wokwi_type")
        wpins = entry.get("wokwi_pins")
        if not wtype or not wpins:
            continue

        top, left = slot_positions[slot_idx % len(slot_positions)]
        slot_idx += 1
        pid = c["ref"].lower()
        attrs: dict = {}
        if "i2c_base_addr" in entry and wtype == "board-ssd1306":
            attrs["i2cAddress"] = entry["i2c_base_addr"].lower()
        parts.append({"type": wtype, "id": pid, "top": top, "left": left, "attrs": attrs})

        for fp_pin, wpin in wpins.items():
            net = c["pins"].get(str(fp_pin), "NC")
            if not net or net == "NC":
                continue
            u = net.upper()
            color = _pin_wire_color(wpin)
            if u in _RAIL_GND_NAMES:
                conns.append([f"{pid}:{wpin}", next_gnd(), color, []])
            elif _RAIL_3V3_RE.match(net):
                conns.append([f"{pid}:{wpin}", f"{mcu_id}:3V3", color, []])
            elif _RAIL_5V_RE.match(net):
                conns.append([f"{pid}:{wpin}", f"{mcu_id}:5V", color, []])
            else:
                gpio = _trace_mcu_pin(net, net_to_mcu_pin, res_adj)
                if gpio:
                    conns.append([f"{pid}:{wpin}", f"{mcu_id}:{gpio}", color, []])

    # Auto-group daisy-chained addressable LEDs (WS2812B, etc.)
    for idx, chain in enumerate(_find_led_chains(comps, catalog), start=1):
        head = chain[0]
        entry = catalog[head["catalog_id"]]
        cp = entry["wokwi_chain_pins"]
        top, left = slot_positions[slot_idx % len(slot_positions)]
        slot_idx += 1
        pid = f"rgb_chain_{idx}"
        parts.append({
            "type": entry["wokwi_type"],
            "id": pid,
            "top": top,
            "left": left,
            "attrs": {"rows": "1", "cols": str(len(chain))},
        })
        vdd_net = head["pins"].get(cp["vdd"], "NC")
        conns.append([f"{pid}:VDD", f"{mcu_id}:5V" if _RAIL_5V_RE.match(vdd_net) else f"{mcu_id}:3V3", "red", []])
        conns.append([f"{pid}:VSS", next_gnd(), "black", []])
        din_net = head["pins"].get(cp["din"], "NC")
        din_gpio = _trace_mcu_pin(din_net, net_to_mcu_pin, res_adj)
        if din_gpio:
            conns.append([f"{pid}:DIN", f"{mcu_id}:{din_gpio}", "magenta", []])

    return {
        "version": 1,
        "author": f"FabZero v{__version__} (auto-exported)",
        "editor": "wokwi",
        "parts": parts,
        "connections": conns,
        "dependencies": {},
    }


def _safe_json_for_script(obj: dict) -> str:
    return json.dumps(obj, separators=(",", ":")).replace("</", "<\\/")


def build_html_report(
    board: dict,
    safety: dict,
    velxio: Optional[dict] = None,
    wokwi: Optional[dict] = None,
) -> str:
    """Render a standalone, 100% offline interactive dark-mode PCB & verification studio."""
    velxio_data = velxio or build_velxio_board(board, safety)
    wokwi_data = wokwi or build_wokwi_diagram(board)

    # Compact viewer payload (zero external URLs, super fast offline rendering)
    compact_comps = [
        {
            "r": c["ref"],
            "v": c["value"],
            "f": c["footprint"],
            "l": c["layer"],
            "x": c["x"],
            "y": c["y"],
            "rot": c["rot"],
            "cat": c.get("category", ""),
            "cid": c.get("catalog_id") or "",
            "b": c.get("sim_backend", ""),
            "dnp": bool(c.get("dnp", False)),
            "lcsc": c.get("lcsc", ""),
            "sh": c.get("sheet", ""),
            "pins": c["pins"],
            "pads": [
                [p["pin"], p["net"], p["x"], p["y"], p.get("w", 0.8), p.get("h", 0.8), p.get("shape", "rect"), p.get("drill", 0)]
                for p in c.get("pads", [])
            ],
        }
        for c in board["components"]
    ]

    chips_root = Path(__file__).resolve().parent.parent / "chips"
    chip_status: List[dict] = []
    if chips_root.is_dir():
        for d in sorted(p for p in chips_root.iterdir() if p.is_dir() and p.name not in ("common", "tests")):
            c_ok = (d / f"{d.name}.chip.c").exists()
            j_ok = (d / f"{d.name}.chip.json").exists()
            w_ok = (d / f"{d.name}.chip.wasm").exists()
            if c_ok or j_ok:
                chip_status.append({
                    "name": d.name,
                    "src": c_ok,
                    "manifest": j_ok,
                    "wasm": w_ok,
                    "status": "WASM READY" if w_ok else ("C99 READY" if c_ok else "MANIFEST"),
                })

    payload = {
        "meta": {
            "version": __version__,
            "project": board["project"],
            "source_pcb": board["source_pcb"],
            "dims": board["dimensions_mm"],
            "outline": board.get("outline", []),
            "layers": board["copper_layers"],
            "layer_count": board["layer_count"],
            "keepouts": board.get("keepouts", []),
            "routing": board["routing_stats"],
            "component_count": board["component_count"],
            "dnp_count": board.get("dnp_count", 0),
            "net_count": board["net_count"],
        },
        "components": compact_comps,
        "nets": board["nets"],
        "tracks": board.get("tracks", []),
        "vias": board.get("vias", []),
        "safety": safety,
        "velxio": velxio_data,
        "wokwi": wokwi_data,
        "chips": chip_status,
        "wasm": load_wasm_base64_map(),
    }
    embedded_json = _safe_json_for_script(payload)
    proj_esc = html.escape(board["project"])
    s = safety["summary"]

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>FabZero Studio — {proj_esc}</title>
<style>
  :root{{
    --bg:#eef2f6;--bg2:#f8fafc;--card:#ffffff;--card2:#f1f5f9;--b:#dbe2ea;--b2:#cbd5e1;
    --txt:#0f172a;--mut:#475569;--dim:#64748b;
    --cy:#0284c7;--ok:#15803d;--wa:#b45309;--er:#b91c1c;--pu:#6d28d9;
    --mono:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;
    --sans:"Segoe UI",Inter,-apple-system,BlinkMacSystemFont,Roboto,sans-serif;
  }}
  *{{box-sizing:border-box}}
  html,body{{margin:0;padding:0;background-color:var(--bg);background-image:radial-gradient(#cbd5e1 1.1px,transparent 1.1px);background-size:24px 24px;color:var(--txt);font-family:var(--sans);font-size:13px;line-height:1.45;min-height:100vh}}
  header.topbar{{position:sticky;top:0;min-height:52px;background:#ffffff;border-bottom:1px solid var(--b);display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:12px;padding:7px 16px;z-index:40;box-shadow:0 1px 3px rgba(15,23,42,.05)}}
  .wrap{{max-width:1440px;margin:0 auto;padding:16px 20px 36px}}
  .brand{{display:flex;align-items:center;gap:10px;min-width:0}}
  .logo{{width:32px;height:32px;flex-shrink:0;border-radius:8px;background:linear-gradient(135deg,#0284c7,#16a34a);display:grid;place-items:center;font-weight:800;font-family:var(--mono);font-size:12.5px;color:#fff;box-shadow:0 2px 6px rgba(2,132,199,.28)}}
  h1{{margin:0;font-size:15px;font-weight:700;letter-spacing:-.015em;color:var(--txt)}}
  .sub{{color:var(--dim);font-size:10.5px;font-family:var(--mono);margin-top:1px}}
  .nav-seg{{display:none;align-items:center;gap:2px;background:#f1f5f9;border:1px solid var(--b);border-radius:9px;padding:3px}}
  .nav-seg.live{{display:flex}}
  .nav-seg a{{padding:5px 11px;border-radius:6px;font-size:12px;font-weight:600;color:var(--mut);text-decoration:none;white-space:nowrap;transition:.12s}}
  .nav-seg a:hover{{color:var(--txt);background:rgba(255,255,255,.7)}}
  .nav-seg a.active{{background:#fff;color:#0369a1;box-shadow:0 1px 2px rgba(15,23,42,.09)}}
  .dl-bar{{display:flex;flex-wrap:wrap;gap:5px;align-items:center}}
  .btn{{background:#fff;border:1px solid var(--b2);color:var(--txt);padding:5px 10px;border-radius:7px;font-size:11.5px;font-family:var(--mono);font-weight:600;cursor:pointer;transition:.12s;display:inline-flex;align-items:center;gap:5px;text-decoration:none}}
  .btn:hover{{background:#f1f5f9;border-color:#94a3b8;color:#0369a1}}
  .btn.active{{background:#e0f2fe;border-color:#0284c7;color:#0369a1}}
  .kpis{{display:grid;grid-template-columns:repeat(auto-fit,minmax(145px,1fr));gap:10px;margin-bottom:14px}}
  .kpi{{background:var(--card);border:1px solid var(--b);border-radius:11px;padding:10px 13px;position:relative;overflow:hidden;box-shadow:0 1px 4px rgba(15,23,42,.04)}}
  .kpi .k{{font-size:10px;font-weight:700;color:var(--dim);text-transform:uppercase;letter-spacing:.05em}}
  .kpi .v{{font-size:19px;font-weight:700;font-family:var(--mono);margin-top:3px}}
  .kpi .h{{font-size:11px;color:var(--dim);font-family:var(--mono);margin-top:1px}}
  .workspace{{display:grid;grid-template-columns:minmax(360px,1.08fr) minmax(380px,1fr);gap:14px;align-items:start}}
  @media(max-width:1040px){{.workspace{{grid-template-columns:1fr}}}}
  .panel{{background:var(--card);border:1px solid var(--b);border-radius:12px;overflow:hidden;box-shadow:0 2px 10px rgba(15,23,42,.05)}}
  .panel-hd{{padding:9px 14px;background:var(--bg2);border-bottom:1px solid var(--b);display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:8px}}
  .panel-hd h2{{margin:0;font-size:13px;font-weight:700;display:flex;align-items:center;gap:8px;color:var(--txt)}}
  .pcb-wrap{{position:relative;height:520px;background-color:#f1f5f9;overflow:hidden;cursor:grab}}
  @media(max-width:640px){{.pcb-wrap{{height:360px}}}}
  .pcb-wrap:active{{cursor:grabbing}}
  canvas#pcbCanvas{{width:100%;height:100%;display:block}}
  .pcb-controls{{padding:8px 12px;border-top:1px solid var(--b);background:var(--bg2);display:flex;flex-wrap:wrap;gap:5px;align-items:center;font-size:11px;font-family:var(--mono)}}
  .layer-chip{{background:#fff;padding:3px 8px;border-radius:999px;border:1px solid var(--b2);color:var(--txt);font-weight:600;cursor:pointer;display:inline-flex;align-items:center;gap:5px;user-select:none;opacity:1;transition:.12s}}
  .layer-chip:hover{{border-color:var(--cy)}}
  .layer-chip.off{{opacity:.42;filter:grayscale(1);background:#f1f5f9}}
  .dot{{width:8px;height:8px;border-radius:50%}}
  #tooltip{{position:absolute;pointer-events:none;background:#0f172a;border:1px solid #334155;border-radius:8px;padding:6px 9px;font-family:var(--mono);font-size:11px;color:#f8fafc;display:none;z-index:20;box-shadow:0 8px 24px rgba(15,23,42,.25);max-width:260px;line-height:1.4}}
  .sel-banner{{padding:8px 12px;border-top:1px solid #bae6fd;background:#e0f2fe;color:#0f172a;font-family:var(--mono);font-size:11.5px;display:none;justify-content:space-between;align-items:center;gap:10px}}
  .tabs{{display:flex;gap:2px;padding:8px 10px 0;background:var(--bg2);border-bottom:1px solid var(--b);overflow-x:auto}}
  .tab{{padding:8px 11px;border:none;background:transparent;color:var(--mut);font-size:12px;font-weight:600;cursor:pointer;border-bottom:2px solid transparent;white-space:nowrap}}
  .tab:hover{{color:var(--txt)}}
  .tab.active{{color:#0284c7;border-bottom-color:#0284c7}}
  .tab-body{{padding:12px;max-height:580px;overflow:auto}}
  .toolbar{{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:10px;align-items:center}}
  input.search,select.filter{{background:#fff;border:1px solid var(--b2);color:var(--txt);border-radius:7px;padding:6px 10px;font-size:12px;font-family:var(--mono);outline:none}}
  input.search{{flex:1;min-width:150px}}
  input.search:focus,select.filter:focus{{border-color:var(--cy)}}
  table{{width:100%;border-collapse:collapse;font-size:12px}}
  th{{text-align:left;color:var(--dim);font-size:10.5px;text-transform:uppercase;letter-spacing:.04em;padding:6px 6px;border-bottom:1px solid var(--b);position:sticky;top:-12px;background:#fff;z-index:2}}
  td{{padding:5.5px 6px;border-bottom:1px solid #eef2f6;vertical-align:top}}
  tr.clickrow{{cursor:pointer}}
  tr.clickrow:hover td{{background:#e0f2fe}}
  .mono{{font-family:var(--mono)}}.muted{{color:var(--mut)}}.dim{{color:var(--dim)}}.cyan{{color:#0369a1}}
  .pill{{font-family:var(--mono);font-size:10px;padding:2px 7px;border-radius:999px;font-weight:700;display:inline-block}}
  .pill.ok{{background:#dcfce7;color:#15803d;border:1px solid #bbf7d0}}
  .pill.warn{{background:#fef3c7;color:#b45309;border:1px solid #fde68a}}
  .pill.fail{{background:#fee2e2;color:#b91c1c;border:1px solid #fecaca}}
  .pill.dnp{{background:#ede9fe;color:#6d28d9;border:1px solid #ddd6fe}}
  .cov-bar{{height:12px;border-radius:999px;overflow:hidden;display:flex;background:#f1f5f9;border:1px solid var(--b);margin:8px 0 14px}}
  .cov-grid{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}}
  .cov-box{{background:var(--bg2);border:1px solid var(--b);border-radius:10px;padding:10px}}
  .cov-box h3{{margin:0 0 6px;font-size:11px;color:var(--mut);text-transform:uppercase;font-family:var(--mono);font-weight:700}}
  .tags{{display:flex;flex-wrap:wrap;gap:4px}}
  .tag{{font-family:var(--mono);font-size:10.5px;background:#fff;border:1px solid var(--b2);color:var(--txt);padding:2px 6px;border-radius:6px;cursor:pointer}}
  .tag:hover{{border-color:var(--cy);color:#0369a1;background:#e0f2fe}}
  .empty{{padding:22px;text-align:center;color:var(--dim);font-family:var(--mono)}}
__TWIN_CSS__
</style>
</head>
<body>
<header class="topbar">
  <div class="brand">
    <div class="logo">FZ</div>
    <div>
      <h1>FabZero Pre-Fabrication &amp; Virtual Twin Studio</h1>
      <div class="sub">{proj_esc} · {board["dimensions_mm"]["width"]}×{board["dimensions_mm"]["height"]} mm · {board["layer_count"]}-Layer · v{__version__} (AGPL-3.0 · 100% Offline)</div>
    </div>
  </div>
  <nav class="nav-seg" id="studioNav" aria-label="FabZero views">
    <a href="/">Studio</a>
    <a class="active" href="/api/demo/report">Inspector &amp; 3D</a>
    <a href="/workbench">Circuits</a>
  </nav>
  <div class="dl-bar">
    <button class="btn" id="dlBoard">⬇ board.json</button>
    <button class="btn" id="dlSafety">⬇ safety_report.json</button>
    <button class="btn" id="dlVelxio">⬇ velxio_board.json</button>
    <button class="btn" id="dlWokwi">⬇ wokwi_diagram.json</button>
  </div>
</header>
<div class="wrap">

  <section class="kpis" id="kpiStrip"></section>

  <div class="workspace">
    <section class="panel">
      <div class="panel-hd">
        <h2>Interactive PCB Map <span class="dim mono" id="zoomLbl">100%</span></h2>
        <div style="display:flex;gap:6px">
          <button class="btn" id="btnFit">Fit Board</button>
          <button class="btn" id="btnClear">Clear Selection</button>
        </div>
      </div>
      <div class="pcb-wrap" id="pcbWrap">
        <canvas id="pcbCanvas"></canvas>
        <div id="tooltip"></div>
      </div>
      <div class="sel-banner" id="selBanner">
        <div id="selText"></div>
        <button class="btn" id="selDismiss">×</button>
      </div>
      <div class="pcb-controls" id="layerBar"></div>
    </section>

    <section class="panel">
      <div class="tabs" id="tabBar">
        <button class="tab active" data-tab="safety">Safety ({s["pass"]}/{s["warn"]}/{s["fail"]})</button>
        <button class="tab" data-tab="twin">3D Twin</button>
        <button class="tab" data-tab="power">Power &amp; Faults</button>
        <button class="tab" data-tab="i2c">I2C ({len(safety["i2c_devices"])})</button>
        <button class="tab" data-tab="components">Parts ({board["component_count"]})</button>
        <button class="tab" data-tab="nets">Nets ({board["net_count"]})</button>
        <button class="tab" data-tab="coverage">Twin Info</button>
      </div>
      <div class="tab-body" id="tabBody"></div>
    </section>
  </div>
</div>

<script id="fz-data" type="application/json">{embedded_json}</script>
<script>
(() => {{
  const DATA = JSON.parse(document.getElementById("fz-data").textContent);
  const M = DATA.meta, S = DATA.safety;
  const LAYER_COLORS = {{
    "F.Cu": "#f43f5e",
    "In1.Cu": "#38bdf8",
    "In2.Cu": "#f59e0b",
    "In3.Cu": "#34d399",
    "In4.Cu": "#a78bfa",
    "B.Cu": "#22d3ee"
  }};
  const FALLBACK_COLORS = ["#f43f5e","#f59e0b","#34d399","#22d3ee","#a78bfa","#fb923c"];
  const layerColor = (l, idx=0) => LAYER_COLORS[l] || FALLBACK_COLORS[idx % FALLBACK_COLORS.length];
  const esc = s => String(s ?? "").replace(/[&<>"']/g, m => ({{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}})[m]);

  // --- Downloads ---
  const dlJson = (name, obj) => {{
    const blob = new Blob([JSON.stringify(obj, null, 2) + "\\n"], {{type:"application/json"}});
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob); a.download = name; a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 500);
  }};
  const buildCanonicalBoard = () => ({{
    schema: "fabzero/board@0.2",
    project: M.project,
    source_pcb: M.source_pcb,
    dimensions_mm: M.dims,
    outline: M.outline,
    copper_layers: M.layers,
    layer_count: M.layer_count,
    keepouts: M.keepouts,
    routing_stats: M.routing,
    component_count: M.component_count,
    dnp_count: M.dnp_count,
    net_count: M.net_count,
    components: DATA.components.map(c => ({{
      ref: c.r, value: c.v, footprint: c.f, layer: c.l, x: c.x, y: c.y, rot: c.rot,
      sheet: c.sh, lcsc: c.lcsc, dnp: c.dnp, category: c.cat, catalog_id: c.cid || null,
      sim_backend: c.b, pins: c.pins,
      pads: c.pads.map(p => ({{pin:p[0], net:p[1], x:p[2], y:p[3], w:p[4], h:p[5], shape:p[6], drill:p[7]}}))
    }})),
    nets: DATA.nets,
    tracks: DATA.tracks,
    vias: DATA.vias
  }});
  document.getElementById("dlBoard").onclick = () => dlJson("board.json", buildCanonicalBoard());
  document.getElementById("dlSafety").onclick = () => dlJson("safety_report.json", DATA.safety);
  document.getElementById("dlVelxio").onclick = () => dlJson("velxio_board.json", DATA.velxio);
  document.getElementById("dlWokwi").onclick = () => dlJson("wokwi_diagram.json", DATA.wokwi);

  // --- KPIs ---
  const sum = S.summary, cov = S.coverage;
  const kpiHtml = [
    ["Safety Gate", sum.fail ? `${{sum.fail}} FAIL` : `${{sum.pass}} PASS`, sum.fail ? "var(--er)" : "var(--ok)", `${{sum.warn}} warn · ${{sum.fail}} fail`],
    ["Parts / DNP", `${{M.component_count}}`, "var(--txt)", `${{M.dnp_count}} DNP excluded`],
    ["Nets", `${{M.net_count}}`, "var(--txt)", `${{(S.power_rails||[]).filter(r=>r.kind==="power").length}} power rails`],
    ["I2C Bus", `${{S.i2c_devices.length}}`, "var(--cy)", `${{S.i2c_devices.filter(d=>!d.dnp).length}} active devices`],
    ["Tracks / Vias", `${{M.routing.segments_total}}`, "var(--txt)", `${{M.routing.vias}} vias · ${{M.layer_count}}L`],
    ["Twin Coverage", `${{cov.mapped_smart_parts}}`, "var(--ok)", `${{cov.unmapped_ics.length}} unmapped U-refs`],
  ].map(([k,v,col,h]) => `<div class="kpi"><div class="k">${{esc(k)}}</div><div class="v" style="color:${{col}}">${{esc(v)}}</div><div class="h">${{esc(h)}}</div></div>`).join("");
  document.getElementById("kpiStrip").innerHTML = kpiHtml;

  // --- Interactive PCB Canvas ---
  const canvas = document.getElementById("pcbCanvas");
  const ctx = canvas.getContext("2d");
  const wrap = document.getElementById("pcbWrap");
  const tooltip = document.getElementById("tooltip");
  const selBanner = document.getElementById("selBanner");
  const selText = document.getElementById("selText");

  const visibleLayers = new Set(M.layers);
  let showVias = true, showPads = true, showKeepouts = true, trackAlpha = 0.72;
  let selectedNet = null, selectedRef = null;

  const bounds = M.dims.bounds || [0,0,100,100];
  const bw = Math.max(1, bounds[2]-bounds[0]), bh = Math.max(1, bounds[3]-bounds[1]);
  let camX = (bounds[0]+bounds[2])/2, camY = (bounds[1]+bounds[3])/2, scale = 4, baseScale = 4;

  // Pre-build flat pad lookup for fast hit-testing
  const allPads = [];
  for (const c of DATA.components) {{
    for (const p of c.pads) {{
      allPads.push({{ref:c.r, val:c.v, layer:c.l, dnp:c.dnp, pin:p[0], net:p[1], x:p[2], y:p[3], w:p[4], h:p[5], shape:p[6], drill:p[7]}});
    }}
  }}

  function resizeCanvas() {{
    const dpr = window.devicePixelRatio || 1;
    const r = wrap.getBoundingClientRect();
    canvas.width = Math.max(1, Math.floor(r.width * dpr));
    canvas.height = Math.max(1, Math.floor(r.height * dpr));
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    draw();
  }}

  function fitBoard() {{
    const r = wrap.getBoundingClientRect();
    const pad = 28;
    scale = Math.min((r.width - pad*2)/bw, (r.height - pad*2)/bh);
    baseScale = scale;
    camX = (bounds[0]+bounds[2])/2;
    camY = (bounds[1]+bounds[3])/2;
    draw();
  }}

  const toScr = (wx, wy) => {{
    const r = wrap.getBoundingClientRect();
    return [(wx - camX)*scale + r.width/2, (wy - camY)*scale + r.height/2];
  }};
  const toWorld = (sx, sy) => {{
    const r = wrap.getBoundingClientRect();
    return [(sx - r.width/2)/scale + camX, (sy - r.height/2)/scale + camY];
  }};

  function draw() {{
    const r = wrap.getBoundingClientRect();
    ctx.clearRect(0, 0, r.width, r.height);
    document.getElementById("zoomLbl").textContent = Math.round((scale/baseScale)*100) + "%";

    // Subtle millimeter drafting grid on daylight canvas
    ctx.strokeStyle = "rgba(148,163,184,0.28)";
    ctx.lineWidth = 1;
    const step = scale > 10 ? 5 : 10;
    const w0 = toWorld(0,0), w1 = toWorld(r.width, r.height);
    for (let x = Math.floor(w0[0]/step)*step; x <= w1[0]; x += step) {{
      const [sx] = toScr(x, 0);
      ctx.beginPath(); ctx.moveTo(sx, 0); ctx.lineTo(sx, r.height); ctx.stroke();
    }}
    for (let y = Math.floor(w0[1]/step)*step; y <= w1[1]; y += step) {{
      const [, sy] = toScr(0, y);
      ctx.beginPath(); ctx.moveTo(0, sy); ctx.lineTo(r.width, sy); ctx.stroke();
    }}

    // Board outline & dark solder-mask slab with subtle daylight drop shadow
    const [bx0, by0] = toScr(bounds[0], bounds[1]);
    const [bx1, by1] = toScr(bounds[2], bounds[3]);
    ctx.save();
    ctx.shadowColor = "rgba(15,23,42,0.24)";
    ctx.shadowBlur = 18;
    ctx.shadowOffsetY = 6;
    ctx.fillStyle = "#0e1d26";
    ctx.fillRect(bx0, by0, bx1-bx0, by1-by0);
    ctx.restore();
    ctx.strokeStyle = "#38bdf8";
    ctx.lineWidth = 1.6;
    if (M.outline && M.outline.length) {{
      for (const sh of M.outline) {{
        ctx.beginPath();
        if (sh.type === "rect") {{
          const [x0,y0] = toScr(sh.x0,sh.y0), [x1,y1] = toScr(sh.x1,sh.y1);
          ctx.rect(x0,y0,x1-x0,y1-y0);
        }} else if (sh.type === "line") {{
          const [x0,y0] = toScr(sh.x0,sh.y0), [x1,y1] = toScr(sh.x1,sh.y1);
          ctx.moveTo(x0,y0); ctx.lineTo(x1,y1);
        }} else if (sh.type === "poly" && sh.pts.length) {{
          sh.pts.forEach((pt,i) => {{ const [px,py]=toScr(pt[0],pt[1]); i?ctx.lineTo(px,py):ctx.moveTo(px,py); }});
          ctx.closePath();
        }} else if (sh.type === "arc") {{
          const [x0,y0] = toScr(sh.x0,sh.y0), [xm,ym] = toScr(sh.xm,sh.ym), [x1,y1] = toScr(sh.x1,sh.y1);
          ctx.moveTo(x0,y0); ctx.quadraticCurveTo(xm,ym,x1,y1);
        }}
        ctx.stroke();
      }}
    }} else {{
      ctx.strokeRect(bx0, by0, bx1-bx0, by1-by0);
    }}

    // Keepout zones
    if (showKeepouts) {{
      for (const ko of M.keepouts) {{
        const [x0,y0] = toScr(ko.bbox[0], ko.bbox[1]), [x1,y1] = toScr(ko.bbox[2], ko.bbox[3]);
        ctx.fillStyle = "rgba(251,191,36,0.10)";
        ctx.fillRect(x0,y0,x1-x0,y1-y0);
        ctx.strokeStyle = "rgba(251,191,36,0.7)";
        ctx.setLineDash([4,3]); ctx.lineWidth = 1;
        ctx.strokeRect(x0,y0,x1-x0,y1-y0); ctx.setLineDash([]);
        ctx.fillStyle = "rgba(251,191,36,0.85)";
        ctx.font = "10px monospace";
        ctx.fillText(ko.name, x0+4, y0+12);
      }}
    }}

    const dimming = !!(selectedNet || selectedRef);

    // Copper tracks
    ctx.lineCap = "round";
    for (let pass = 0; pass < (dimming ? 2 : 1); pass++) {{
      for (const t of DATA.tracks) {{
        const lay = t[5], net = t[6];
        if (!visibleLayers.has(lay)) continue;
        const hi = selectedNet && net === selectedNet;
        if (dimming && ((pass === 0 && hi) || (pass === 1 && !hi))) continue;
        const [x0,y0] = toScr(t[0],t[1]), [x1,y1] = toScr(t[2],t[3]);
        ctx.strokeStyle = hi ? "#ffffff" : layerColor(lay);
        ctx.globalAlpha = hi ? 1.0 : (dimming ? 0.10 : trackAlpha);
        ctx.lineWidth = Math.max(hi ? 2.5 : 1, t[4] * scale * (hi ? 1.8 : 1));
        ctx.beginPath(); ctx.moveTo(x0,y0); ctx.lineTo(x1,y1); ctx.stroke();
      }}
    }}
    ctx.globalAlpha = 1;

    // Vias
    if (showVias) {{
      for (const v of DATA.vias) {{
        const [vx,vy] = toScr(v[0],v[1]);
        const hi = selectedNet && v[4] === selectedNet;
        const rad = Math.max(1.2, (v[2]*0.5)*scale);
        ctx.globalAlpha = hi ? 1 : (dimming ? 0.14 : 0.72);
        ctx.fillStyle = hi ? "#22d3ee" : "#cbd5e1";
        ctx.beginPath(); ctx.arc(vx,vy,rad,0,Math.PI*2); ctx.fill();
        if (rad > 2.2) {{
          ctx.fillStyle = "#050910";
          ctx.beginPath(); ctx.arc(vx,vy,Math.max(0.8,v[3]*0.5*scale),0,Math.PI*2); ctx.fill();
        }}
      }}
      ctx.globalAlpha = 1;
    }}

    // Pads
    if (showPads) {{
      for (const p of allPads) {{
        const hi = (selectedNet && p.net === selectedNet) || (selectedRef && p.ref === selectedRef);
        const [px,py] = toScr(p.x,p.y);
        const pw = Math.max(2, p.w*scale), ph = Math.max(2, p.h*scale);
        ctx.globalAlpha = hi ? 1 : (dimming ? 0.16 : 0.88);
        ctx.fillStyle = hi ? (selectedNet && p.net === selectedNet ? "#22d3ee" : "#34d399") : (p.dnp ? "#a78bfa" : (p.layer === "B.Cu" ? "#38bdf8" : "#f59e0b"));
        if (p.shape === "circle" || p.drill > 0) {{
          ctx.beginPath(); ctx.arc(px,py,Math.max(1.4,pw/2),0,Math.PI*2); ctx.fill();
          if (p.drill > 0 && pw > 3.5) {{
            ctx.fillStyle = "#050910";
            ctx.beginPath(); ctx.arc(px,py,Math.max(0.8,(p.drill/2)*scale),0,Math.PI*2); ctx.fill();
          }}
        }} else {{
          ctx.fillRect(px-pw/2, py-ph/2, pw, ph);
        }}
        if (hi) {{
          ctx.strokeStyle = "#fff"; ctx.lineWidth = 1.2;
          ctx.strokeRect(px-pw/2-1, py-ph/2-1, pw+2, ph+2);
        }}
      }}
      ctx.globalAlpha = 1;
    }}

    // Component ref labels when zoomed in or selected
    if (scale > 7 || selectedRef) {{
      ctx.font = "600 10px monospace";
      ctx.textAlign = "center";
      for (const c of DATA.components) {{
        if (selectedRef && c.r !== selectedRef && scale <= 10) continue;
        const [cx,cy] = toScr(c.x,c.y);
        ctx.fillStyle = c.r === selectedRef ? "#34d399" : "rgba(232,239,249,0.75)";
        ctx.fillText(c.r, cx, cy-4);
      }}
      ctx.textAlign = "left";
    }}
  }}

  // Layer chips
  const layerBar = document.getElementById("layerBar");
  M.layers.forEach((lay, i) => {{
    const chip = document.createElement("span");
    chip.className = "layer-chip";
    chip.innerHTML = `<span class="dot" style="background:${{layerColor(lay,i)}}"></span>${{esc(lay)}}`;
    chip.onclick = () => {{
      if (visibleLayers.has(lay)) {{ visibleLayers.delete(lay); chip.classList.add("off"); }}
      else {{ visibleLayers.add(lay); chip.classList.remove("off"); }}
      draw();
    }};
    layerBar.appendChild(chip);
  }});
  const addToggle = (label, get, set) => {{
    const chip = document.createElement("span");
    chip.className = "layer-chip";
    chip.textContent = label;
    chip.onclick = () => {{ set(!get()); chip.classList.toggle("off", !get()); draw(); }};
    layerBar.appendChild(chip);
  }};
  addToggle("Pads", () => showPads, v => showPads = v);
  addToggle("Vias", () => showVias, v => showVias = v);
  addToggle("Keepouts", () => showKeepouts, v => showKeepouts = v);

  function selectNet(net, autoFrame=false) {{
    selectedNet = net || null; selectedRef = null;
    if (selectedNet) {{
      const pins = DATA.nets[selectedNet] || [];
      if (autoFrame) {{
        let x0=Infinity,y0=Infinity,x1=-Infinity,y1=-Infinity;
        for (const p of allPads) if (p.net === selectedNet) {{ x0=Math.min(x0,p.x); y0=Math.min(y0,p.y); x1=Math.max(x1,p.x); y1=Math.max(y1,p.y); }}
        for (const t of DATA.tracks) if (t[6] === selectedNet) {{ x0=Math.min(x0,t[0],t[2]); y0=Math.min(y0,t[1],t[3]); x1=Math.max(x1,t[0],t[2]); y1=Math.max(y1,t[1],t[3]); }}
        if (isFinite(x0)) {{
          const r = wrap.getBoundingClientRect();
          camX = (x0+x1)/2; camY = (y0+y1)/2;
          const nw = Math.max(8, x1-x0+8), nh = Math.max(8, y1-y0+8);
          scale = Math.max(baseScale, Math.min(baseScale*6, Math.min((r.width-48)/nw, (r.height-48)/nh)));
        }}
      }}
      selText.innerHTML = `<strong class="cyan">NET: ${{esc(selectedNet)}}</strong> · ${{pins.length}} pin(s): <span class="muted">${{esc(pins.slice(0,12).join(", "))}}${{pins.length>12?" …":""}}</span>`;
      selBanner.style.display = "flex";
    }} else {{
      selBanner.style.display = "none";
    }}
    draw();
  }}

  function focusComponent(ref) {{
    const c = DATA.components.find(x => x.r === ref);
    if (!c) return;
    selectedRef = ref; selectedNet = null;
    camX = c.x; camY = c.y;
    scale = Math.max(scale, baseScale * 2.8);
    selText.innerHTML = `<strong style="color:var(--ok)">${{esc(c.r)}}</strong> · ${{esc(c.v)}} · <span class="muted">${{esc(c.f)}} (${{c.l}}${{c.dnp?", DNP":""}})</span>`;
    selBanner.style.display = "flex";
    draw();
  }}

  function clearSel() {{ selectedNet = null; selectedRef = null; selBanner.style.display = "none"; draw(); }}
  document.getElementById("btnFit").onclick = fitBoard;
  document.getElementById("btnClear").onclick = clearSel;
  document.getElementById("selDismiss").onclick = clearSel;

  // Pan/zoom/hover/click
  let dragging = false, moved = false, lx = 0, ly = 0;
  canvas.addEventListener("mousedown", e => {{ dragging = true; moved = false; lx = e.clientX; ly = e.clientY; }});
  window.addEventListener("mouseup", () => {{ dragging = false; }});
  canvas.addEventListener("mousemove", e => {{
    const rect = canvas.getBoundingClientRect();
    const sx = e.clientX - rect.left, sy = e.clientY - rect.top;
    if (dragging) {{
      const dx = e.clientX - lx, dy = e.clientY - ly;
      if (Math.abs(dx)+Math.abs(dy) > 2) moved = true;
      camX -= dx/scale; camY -= dy/scale; lx = e.clientX; ly = e.clientY; draw(); return;
    }}
    const [wx,wy] = toWorld(sx,sy);
    const tol = Math.max(0.8, 8/scale);
    let hit = null, best = tol;
    for (const p of allPads) {{
      const d = Math.hypot(p.x - wx, p.y - wy);
      if (d < best) {{ best = d; hit = p; }}
    }}
    // Tooltip text uses sky-blue highlight on dark slate popover
    if (hit) {{
      tooltip.style.display = "block";
      tooltip.style.left = Math.min(rect.width - 230, sx + 12) + "px";
      tooltip.style.top = Math.max(8, sy - 10) + "px";
      tooltip.innerHTML = `<strong style="color:#38bdf8">${{esc(hit.ref)}}.${{esc(hit.pin)}}</strong> · ${{esc(hit.val)}}<br>Net: <strong>${{esc(hit.net || "NC")}}</strong><br>${{esc(hit.layer)}} (${{hit.x}}, ${{hit.y}} mm)`;
    }} else {{
      tooltip.style.display = "none";
    }}
  }});
  canvas.addEventListener("mouseleave", () => {{ tooltip.style.display = "none"; }});
  canvas.addEventListener("click", e => {{
    if (moved) return;
    const rect = canvas.getBoundingClientRect();
    const [wx,wy] = toWorld(e.clientX-rect.left, e.clientY-rect.top);
    const tol = Math.max(0.9, 10/scale);
    let hit = null, best = tol;
    for (const p of allPads) {{
      const d = Math.hypot(p.x - wx, p.y - wy);
      if (d < best) {{ best = d; hit = p; }}
    }}
    if (hit && hit.net) selectNet(hit.net);
    else if (hit) focusComponent(hit.ref);
    else clearSel();
  }});
  canvas.addEventListener("wheel", e => {{
    e.preventDefault();
    const rect = canvas.getBoundingClientRect();
    const sx = e.clientX-rect.left, sy = e.clientY-rect.top;
    const [wx,wy] = toWorld(sx,sy);
    const f = e.deltaY < 0 ? 1.18 : 0.85;
    scale = Math.max(baseScale*0.5, Math.min(baseScale*25, scale*f));
    camX = wx - (sx - rect.width/2)/scale;
    camY = wy - (sy - rect.height/2)/scale;
    draw();
  }}, {{passive:false}});

  // --- Tabs ---
  const tabBody = document.getElementById("tabBody");
  let activeTab = "safety";
  const pill = st => st==="PASS" ? `<span class="pill ok">PASS</span>` : st==="WARN" ? `<span class="pill warn">WARN</span>` : `<span class="pill fail">FAIL</span>`;

  function renderSafety(filter="ALL") {{
    const rows = S.checks.filter(c => filter==="ALL" || c.status===filter).map(c =>
      `<tr><td>${{pill(c.status)}}</td><td class="mono">${{esc(c.rule)}}</td><td><strong>${{esc(c.title)}}</strong><div class="muted" style="font-size:11.5px;margin-top:2px">${{esc(c.detail)}}</div></td></tr>`
    ).join("");
    tabBody.innerHTML = `<div class="toolbar">
      <select class="filter" id="sfFilt"><option value="ALL">All checks</option><option value="PASS">PASS</option><option value="WARN">WARN</option><option value="FAIL">FAIL</option></select>
    </div><table><thead><tr><th>Status</th><th>Rule</th><th>Check &amp; Detail</th></tr></thead><tbody>${{rows || `<tr><td colspan="3" class="empty">No matching checks.</td></tr>`}}</tbody></table>`;
    const sel = document.getElementById("sfFilt"); sel.value = filter;
    sel.onchange = () => renderSafety(sel.value);
  }}

  function renderI2C() {{
    const rows = S.i2c_devices.map(d =>
      `<tr class="clickrow" data-ref="${{esc(d.ref)}}"><td class="mono cyan"><strong>${{esc(d.address)}}</strong></td><td class="mono">${{esc(d.ref)}} ${{d.dnp?'<span class="pill dnp">DNP</span>':''}}</td><td>${{esc(d.part)}}<div class="dim mono" style="font-size:10.5px">${{(d.straps||[]).map(s=>`P${{s.pin}}:${{s.level}}`).join(" · ") || "fixed addr"}}</div></td><td class="mono muted">${{esc(d.sim_backend)}}</td></tr>`
    ).join("");
    tabBody.innerHTML = `<div class="muted" style="font-size:11.5px;margin-bottom:8px">Click any device to zoom &amp; highlight it on the PCB. Addresses resolved dynamically from copper rails &amp; pull resistors.</div>
    <table><thead><tr><th>Addr</th><th>Ref</th><th>Part &amp; Straps</th><th>Backend</th></tr></thead><tbody>${{rows || `<tr><td colspan="4" class="empty">No I2C devices mapped.</td></tr>`}}</tbody></table>`;
    tabBody.querySelectorAll("tr.clickrow").forEach(tr => tr.onclick = () => focusComponent(tr.dataset.ref));
  }}

  function renderComponents(q="", lay="ALL", dnp="ALL") {{
    const ql = q.trim().toLowerCase();
    const list = DATA.components.filter(c =>
      (lay==="ALL" || c.l===lay) &&
      (dnp==="ALL" || (dnp==="DNP"?c.dnp:!c.dnp)) &&
      (!ql || c.r.toLowerCase().includes(ql) || c.v.toLowerCase().includes(ql) || c.cid.toLowerCase().includes(ql) || c.lcsc.toLowerCase().includes(ql))
    );
    const rows = list.slice(0,250).map(c =>
      `<tr class="clickrow" data-ref="${{esc(c.r)}}"><td class="mono"><strong>${{esc(c.r)}}</strong> ${{c.dnp?'<span class="pill dnp">DNP</span>':''}}</td><td>${{esc(c.v)}}<div class="dim mono" style="font-size:10.5px">${{esc(c.f)}}</div></td><td class="mono muted">${{esc(c.l)}}</td><td class="mono cyan">${{esc(c.b)}}</td></tr>`
    ).join("");
    tabBody.innerHTML = `<div class="toolbar">
      <input class="search" id="cSearch" placeholder="Search ref, value, LCSC…" value="${{esc(q)}}">
      <select class="filter" id="cLay"><option value="ALL">All layers</option><option value="F.Cu">F.Cu</option><option value="B.Cu">B.Cu</option></select>
      <select class="filter" id="cDnp"><option value="ALL">Pop + DNP</option><option value="POP">Populated</option><option value="DNP">DNP only</option></select>
    </div><div class="dim mono" style="font-size:11px;margin-bottom:6px">Showing ${{Math.min(250,list.length)}} of ${{list.length}} components · click row to locate</div>
    <table><thead><tr><th>Ref</th><th>Value / Footprint</th><th>Side</th><th>Backend</th></tr></thead><tbody>${{rows || `<tr><td colspan="4" class="empty">No matching components.</td></tr>`}}</tbody></table>`;
    document.getElementById("cLay").value = lay; document.getElementById("cDnp").value = dnp;
    const go = () => renderComponents(document.getElementById("cSearch").value, document.getElementById("cLay").value, document.getElementById("cDnp").value);
    document.getElementById("cSearch").oninput = go;
    document.getElementById("cLay").onchange = go;
    document.getElementById("cDnp").onchange = go;
    tabBody.querySelectorAll("tr.clickrow").forEach(tr => tr.onclick = () => focusComponent(tr.dataset.ref));
  }}

  function renderNets(q="", mode="ALL") {{
    const ql = q.trim().toLowerCase();
    const entries = Object.entries(DATA.nets).filter(([n, pins]) =>
      (mode==="ALL" || (mode==="SINGLE"?pins.length===1:pins.length>=4)) &&
      (!ql || n.toLowerCase().includes(ql) || pins.some(p => p.toLowerCase().includes(ql)))
    );
    const rows = entries.slice(0,250).map(([n, pins]) =>
      `<tr class="clickrow" data-net="${{esc(n)}}"><td class="mono cyan"><strong>${{esc(n)}}</strong></td><td class="mono">${{pins.length}}</td><td class="mono muted" style="font-size:11px">${{esc(pins.slice(0,8).join(", "))}}${{pins.length>8?" …":""}}</td></tr>`
    ).join("");
    tabBody.innerHTML = `<div class="toolbar">
      <input class="search" id="nSearch" placeholder="Search net or ref.pin…" value="${{esc(q)}}">
      <select class="filter" id="nMode"><option value="ALL">All nets</option><option value="BUS">4+ pins</option><option value="SINGLE">Single-pin</option></select>
    </div><div class="dim mono" style="font-size:11px;margin-bottom:6px">Showing ${{Math.min(250,entries.length)}} of ${{entries.length}} nets · click row to highlight on PCB</div>
    <table><thead><tr><th>Net</th><th>Pins</th><th>Connected Pads</th></tr></thead><tbody>${{rows || `<tr><td colspan="3" class="empty">No matching nets.</td></tr>`}}</tbody></table>`;
    document.getElementById("nMode").value = mode;
    const go = () => renderNets(document.getElementById("nSearch").value, document.getElementById("nMode").value);
    document.getElementById("nSearch").oninput = go;
    document.getElementById("nMode").onchange = go;
    tabBody.querySelectorAll("tr.clickrow").forEach(tr => tr.onclick = () => selectNet(tr.dataset.net, true));
  }}

  function renderCoverage() {{
    const vn = cov.velxio_native, wc = cov.wasm_chips, pb = cov.power_behavioral, um = cov.unmapped_ics;
    const tot = Math.max(1, vn.length + wc.length + pb.length + um.length);
    const tagList = arr => arr.length ? arr.map(r => `<span class="tag" data-ref="${{esc(r)}}">${{esc(r)}}</span>`).join("") : `<span class="dim mono">none</span>`;
    const vx = DATA.velxio;
    const dual = vx.companion_sbc ? `${{vx.primary_mcu?.ref || "?"}} ↔ ${{vx.companion_sbc.ref}} · UART: ${{(vx.companion_sbc.uart_link||[]).join(", ") || "none"}} · Ctrl: ${{(vx.companion_sbc.control_lines||[]).join(", ") || "none"}}` : "Single-MCU board";
    const layerStats = M.layers.filter(l => (M.routing.segments_by_layer||{{}})[l]).map(l => `${{l}}: ${{M.routing.segments_by_layer[l]}}`).join(" · ");
    tabBody.innerHTML = `
      <div class="mono muted" style="font-size:11.5px">Smart Twin Backend Distribution (click any ref to locate on PCB)</div>
      <div class="cov-bar">
        <div style="width:${{vn.length/tot*100}}%;background:var(--ok)" title="Velxio Native"></div>
        <div style="width:${{wc.length/tot*100}}%;background:var(--cy)" title="WASM Chips"></div>
        <div style="width:${{pb.length/tot*100}}%;background:var(--pu)" title="Behavioral Power"></div>
        <div style="width:${{um.length/tot*100}}%;background:var(--wa)" title="Unmapped ICs"></div>
      </div>
      <div class="cov-grid">
        <div class="cov-box"><h3>Velxio Native (${{vn.length}})</h3><div class="tags">${{tagList(vn)}}</div></div>
        <div class="cov-box"><h3>WASM Chip Pack (${{wc.length}})</h3><div class="tags">${{tagList(wc)}}</div></div>
        <div class="cov-box"><h3>Behavioral Power (${{pb.length}})</h3><div class="tags">${{tagList(pb)}}</div></div>
        <div class="cov-box"><h3>Unmapped U-refs (${{um.length}})</h3><div class="tags">${{tagList(um)}}</div></div>
      </div>
      <div class="cov-box" style="margin-top:10px"><h3>Wave-1 Virtual Chip Pack (${{(DATA.chips||[]).length}} models)</h3>
        <div class="tags">${{(DATA.chips||[]).map(ch => `<span class="pill ${{ch.wasm?'ok':'warn'}}" title="${{esc(ch.name)}}">${{esc(ch.name.toUpperCase())}}: ${{esc(ch.status)}}</span>`).join("") || `<span class="dim mono">none</span>`}}</div>
      </div>
      <div class="cov-box" style="margin-top:10px"><h3>Velxio &amp; Wokwi Auto-Export Summary</h3>
        <div class="mono" style="font-size:11.5px;color:var(--txt);margin-bottom:4px">Dual-Brain Link: ${{esc(dual)}}</div>
        <div class="mono muted" style="font-size:11.5px">Wokwi Export: ${{DATA.wokwi.parts.length}} parts · ${{DATA.wokwi.connections.length}} auto-traced wires</div>
        <div class="mono muted" style="font-size:11.5px;margin-top:4px">Copper Tracks: ${{esc(layerStats || "none")}}</div>
      </div>`;
    tabBody.querySelectorAll(".tag").forEach(el => el.onclick = () => focusComponent(el.dataset.ref));
  }}

  function showTab(name) {{
    activeTab = name;
    document.querySelectorAll(".tab").forEach(t => t.classList.toggle("active", t.dataset.tab === name));
    if (name === "safety") renderSafety();
    else if (name === "twin") renderTwinTab();
    else if (name === "power") renderPowerTab();
    else if (name === "i2c") renderI2C();
    else if (name === "components") renderComponents();
    else if (name === "nets") renderNets();
    else renderCoverage();
  }}
  document.querySelectorAll(".tab").forEach(t => t.onclick = () => showTab(t.dataset.tab));

__TWIN_JS__

  // Keyboard shortcuts: Esc = clear selection, F = fit board
  window.addEventListener("keydown", e => {{
    if (e.target && (e.target.tagName === "INPUT" || e.target.tagName === "SELECT")) return;
    if (e.key === "Escape") clearSel();
    else if (e.key === "f" || e.key === "F") fitBoard();
  }});

  // Show Studio / Inspector / Circuits switcher only when served over HTTP(S)
  if (location.protocol === "http:" || location.protocol === "https:") {{
    const nav = document.getElementById("studioNav");
    if (nav) nav.classList.add("live");
  }}

  // Boot
  window.addEventListener("resize", resizeCanvas);
  resizeCanvas();
  fitBoard();
  showTab("safety");
}})();
</script>
</body>
</html>
""".replace("__TWIN_CSS__", TWIN_CSS).replace("__TWIN_JS__", TWIN_JS)
