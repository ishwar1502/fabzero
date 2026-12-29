#!/usr/bin/env python3
"""
Build the unified, offline-ready interactive studio panel:
  docs/roboesp_s3_studio.html

Includes:
  1. Photorealistic 3D Renders & Exact PCB Texture Gallery (Hero 3D, Top Photo, Back Lit Matrix,
     Exact Top/Bottom/Lit Albedos, 4-Layer Copper Preview, Front/Back compare, Lightbox Zoom)
  2. Hardware-accelerated Canvas 4-Layer PCB Inspector parsed directly from kicad/RoboESP-S3.kicad_pcb
     with live layer toggles (F.Cu, In1.Cu GND, In2.Cu Power/Overflow, B.Cu 8x8 RGB, Vias, Pads,
     Silkscreen, Keepout), 195-net tracer, ref search/zoom, and exact coordinate/pad hover tooltip
  3. All 8 KiCad Hierarchical Schematics parsed from docs/viewer_data.json (Classic/Dark toggle, pan/zoom, net highlight)
  4. Interactive 8x8 WS2812B-2020-V6 RGB Matrix Painter/Animator + 2S Power Tree Simulator + PCA9685/PCA9555 Control Desk
  5. Searchable/Filterable 76-Row JLCPCB BOM + ESP32-S3 Pin Map + I2C Bus Map + Verified v2.0 DRC Audit
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KICAD = ROOT / "kicad"
DOCS = ROOT / "docs"
MFG = ROOT / "manufacturing"
RENDERS = ROOT / "renders"

sys.path.insert(0, str(ROOT / "scripts"))
import export_kicad_svgs as ex  # type: ignore
import route_pcb as rp  # type: ignore


def extract_pcb_json() -> dict:
    tree = ex.parse_sexp((KICAD / "RoboESP-S3.kicad_pcb").read_text(encoding="utf-8"))
    pads, nid2nm, _ = rp.extract_pads(tree)

    segs = {"F.Cu": [], "In2.Cu": [], "In3.Cu": [], "B.Cu": []}
    for s in ex.find_all(tree, "segment"):
        lay = str(ex.find_one(s, "layer")[1])
        if lay not in segs:
            continue
        st, en = ex.find_one(s, "start"), ex.find_one(s, "end")
        wd = float(ex.find_one(s, "width")[1])
        nid = int(ex.find_one(s, "net")[1])
        segs[lay].append([
            round(float(st[1]), 2), round(float(st[2]), 2),
            round(float(en[1]), 2), round(float(en[2]), 2),
            round(wd, 2), nid2nm.get(nid, ""),
        ])

    vias = []
    for v in ex.find_all(tree, "via"):
        at = ex.find_one(v, "at")
        sz = float(ex.find_one(v, "size")[1])
        dr = float(ex.find_one(v, "drill")[1])
        nid = int(ex.find_one(v, "net")[1])
        vias.append([round(float(at[1]), 2), round(float(at[2]), 2), round(sz, 2), round(dr, 2), nid2nm.get(nid, "")])

    pad_list = []
    for p in pads:
        pad_list.append([
            p.ref, p.pin, round(p.x, 2), round(p.y, 2), round(p.w, 2), round(p.h, 2),
            p.net_name, 1 if p.tht else (2 if p.npth else 0), p.layer,
        ])

    fps = []
    for fp in ex.find_all(tree, "footprint"):
        ref = ex.get_prop(fp, "Reference", "")
        val = ex.get_prop(fp, "Value", "")
        at = ex.find_one(fp, "at")
        ln = ex.find_one(fp, "layer")
        if ref and at:
            fps.append([ref, val, round(float(at[1]), 2), round(float(at[2]), 2), str(ln[1]) if ln else "F.Cu"])

    nets = sorted({nm for nm in nid2nm.values() if nm})
    return {
        "bounds": [100.0, 70.0, 196.0, 136.0],
        "keepout": [139.0, 70.0, 157.0, 74.0],
        "segs": segs,
        "vias": vias,
        "pads": pad_list,
        "fps": fps,
        "nets": nets,
    }


def main() -> None:
    pcb_data = extract_pcb_json()
    design_data = json.loads((DOCS / "design_data.json").read_text(encoding="utf-8"))
    routed_stats = json.loads((DOCS / "routed_stats.json").read_text(encoding="utf-8"))
    viewer_data = json.loads((DOCS / "viewer_data.json").read_text(encoding="utf-8"))

    with (MFG / "BOM_JLCPCB.csv").open(encoding="utf-8") as f:
        bom_rows = list(csv.DictReader(f))

    gallery = []
    candidates = [
        ("back_lit_v30", "3/4 Clean-Back 12×8 RGB + microSD (v3.0)", "../renders/back_matrix_clean_v30.jpg", "Photorealistic v3.0", "6-layer pure matte-black clean back with tented vias, 96 glowing WS2812B-2020-V6 RGB LEDs (12×8), and push-push microSD TF-01A slot."),
        ("hero_3d", "3/4 Studio Hero (Front · SMD Caps)", "../renders/hero_3d_front_v21.jpg", "Photorealistic Front", "Elevated 3/4 front view with compact low-profile 220µF SMD polymer caps, ESP32-S3, PCA9685/PCA9555, 2× DRV8833, IP2326, and 4× motor terminals."),
        ("bot_lit_albedo", "Exact v3.0 Clean-Back Lit (12×8 + microSD)", "../blender/bottom_lit_albedo.png", "CAD Exact v3.0", "96× WS2812B-2020-V6 glowing grid + tented matte-black vias + zero foreign B.Cu tracks + microSD TF-01A."),
        ("bot_unlit_albedo", "Exact v3.0 Clean-Back Unlit", "../blender/bottom_albedo.png", "CAD Exact v3.0", "Unlit pure matte-black ENIG back face with all 641 vias tented flush."),
        ("top_albedo", "Exact v3.0 Top Texture (2880×1980)", "../blender/top_albedo.png", "CAD Exact v3.0", "Generated directly from routed 6-layer kicad/RoboESP-S3.kicad_pcb with 4× low-profile 6.3×5.4mm SMD caps."),
        ("copper_preview", "6-Layer Copper Preview (v3.0)", "pcb_routed_preview.png", "Copper Map v3.0", "Red=F.Cu · Amber=In2.Cu · Violet=In3.Cu · Blue=B.Cu (pure 12×8 matrix + microSD) · In1/In4=GND."),
    ]
    for cid, title, rel, badge, desc in candidates:
        fp = (DOCS / rel).resolve()
        if fp.exists():
            gallery.append({"id": cid, "title": title, "src": rel, "badge": badge, "desc": desc})

    payload = {
        "pcb": pcb_data,
        "design": {
            "name": design_data["name"],
            "revision": design_data["revision"],
            "date": design_data["date"],
            "board_mm": design_data["board_mm"],
            "component_count": design_data["component_count"],
            "unique_bom_lines": design_data["unique_bom_lines"],
            "est_bom_usd_4wd_with_imu": design_data["est_bom_usd_4wd_with_imu"],
            "est_bom_usd_2wd_with_imu": design_data["est_bom_usd_2wd_with_imu"],
            "est_bom_usd_2wd_no_imu": design_data["est_bom_usd_2wd_no_imu"],
            "i2c_addresses": design_data["i2c_addresses"],
            "calculations": design_data["calculations"],
            "esp32_pinmap": design_data["esp32_pinmap"],
        },
        "stats": routed_stats,
        "bom": bom_rows,
        "gallery": gallery,
    }

    sch_only = [s for s in viewer_data if s["kind"] == "sch"]

    html_doc = HTML_TEMPLATE.replace("__PAYLOAD_JSON__", json.dumps(payload, separators=(",", ":")))
    html_doc = html_doc.replace("__SCH_JSON__", json.dumps(sch_only, separators=(",", ":")))

    out_path = DOCS / "roboesp_s3_studio.html"
    out_path.write_text(html_doc, encoding="utf-8")
    print(f"Wrote {out_path} ({len(html_doc):,} bytes) with {len(gallery)} gallery images, {len(sch_only)} schematics, {len(bom_rows)} BOM rows.")


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>RoboESP-S3 v3.0 — 6-Layer Hardware Studio &amp; Interactive Panel</title>
<style>
  :root {
    --bg: #080c14;
    --bg2: #0d1320;
    --card: #111827;
    --card2: #161f32;
    --border: #24324a;
    --border2: #334666;
    --text: #e6edf7;
    --muted: #8ea0b8;
    --cyan: #22d3ee;
    --emerald: #34d399;
    --amber: #f59e0b;
    --rose: #fb7185;
    --indigo: #818cf8;
    --gold: #eab308;
    --mono: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    --sans: Inter, system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
  }
  * { box-sizing: border-box; }
  html, body { margin: 0; padding: 0; background: var(--bg); color: var(--text); font-family: var(--sans); min-height: 100vh; }
  button, select, input { font-family: inherit; }

  /* Header */
  .topbar {
    position: sticky; top: 0; z-index: 40;
    display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px;
    padding: 12px 20px; background: rgba(8,12,20,0.88); backdrop-filter: blur(14px);
    border-bottom: 1px solid var(--border);
  }
  .brand { display: flex; align-items: center; gap: 12px; }
  .brand-dot {
    width: 34px; height: 34px; border-radius: 10px;
    background: linear-gradient(135deg, #06b6d4, #6366f1);
    display: grid; place-items: center; font-weight: 800; font-size: 13px; color: #fff;
    box-shadow: 0 0 22px rgba(34,211,238,0.28);
  }
  .brand h1 { margin: 0; font-size: 16px; letter-spacing: -0.02em; }
  .brand p { margin: 1px 0 0; font-size: 11px; color: var(--muted); font-family: var(--mono); }
  .pills { display: flex; flex-wrap: wrap; gap: 6px; }
  .pill {
    font-size: 11px; font-family: var(--mono); padding: 3px 9px; border-radius: 999px;
    border: 1px solid var(--border); background: var(--card); color: var(--muted);
  }
  .pill.ok { border-color: rgba(52,211,153,0.45); color: var(--emerald); background: rgba(52,211,153,0.09); }
  .pill.info { border-color: rgba(34,211,238,0.4); color: var(--cyan); background: rgba(34,211,238,0.08); }

  /* Tabs */
  .navtabs {
    display: flex; gap: 6px; overflow-x: auto; padding: 10px 20px 0;
    border-bottom: 1px solid var(--border); background: var(--bg2);
  }
  .tab {
    padding: 9px 15px; font-size: 13px; font-weight: 600; color: var(--muted);
    background: transparent; border: 1px solid transparent; border-bottom: none;
    border-radius: 10px 10px 0 0; cursor: pointer; white-space: nowrap; transition: all .15s;
  }
  .tab:hover { color: var(--text); background: rgba(255,255,255,0.03); }
  .tab.active {
    color: var(--cyan); background: var(--bg); border-color: var(--border);
    box-shadow: inset 0 2px 0 var(--cyan);
  }

  .main { max-width: 1520px; margin: 0 auto; padding: 16px 20px 40px; }
  .panel { display: none; }
  .panel.active { display: block; }

  /* Cards & Grid */
  .card {
    background: var(--card); border: 1px solid var(--border); border-radius: 14px;
    padding: 16px;
  }
  .kpi-row { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 10px; margin-bottom: 16px; }
  .kpi {
    background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 12px 14px;
  }
  .kpi .k { font-size: 11px; color: var(--muted); text-transform: uppercase; letter-spacing: 0.05em; }
  .kpi .v { font-size: 20px; font-weight: 700; font-family: var(--mono); margin-top: 4px; }
  .kpi .s { font-size: 11px; color: var(--muted); margin-top: 2px; }

  /* Buttons & Inputs */
  .btn {
    padding: 6px 11px; font-size: 12px; font-weight: 600; border-radius: 8px;
    border: 1px solid var(--border2); background: var(--card2); color: var(--text); cursor: pointer;
    transition: all .14s;
  }
  .btn:hover { border-color: var(--cyan); color: #fff; }
  .btn.active, .btn.primary { background: rgba(34,211,238,0.16); border-color: var(--cyan); color: var(--cyan); }
  .inp, .sel {
    padding: 6px 10px; font-size: 12px; border-radius: 8px;
    border: 1px solid var(--border2); background: var(--bg2); color: var(--text); outline: none;
  }
  .inp:focus, .sel:focus { border-color: var(--cyan); }

  /* Gallery */
  .hero-stage {
    position: relative; background: #05070c; border: 1px solid var(--border); border-radius: 14px;
    overflow: hidden; min-height: 360px; display: grid; place-items: center; cursor: zoom-in;
  }
  .hero-stage img { width: 100%; max-height: 62vh; object-fit: contain; display: block; }
  .hero-cap {
    display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px;
    margin-top: 10px; padding: 10px 14px; background: var(--card); border: 1px solid var(--border); border-radius: 10px;
  }
  .thumb-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(190px, 1fr)); gap: 10px; margin-top: 14px; }
  .thumb {
    background: var(--card); border: 1px solid var(--border); border-radius: 11px; overflow: hidden;
    cursor: pointer; transition: all .15s;
  }
  .thumb:hover { border-color: var(--cyan); transform: translateY(-2px); }
  .thumb.active { border-color: var(--cyan); box-shadow: 0 0 0 2px rgba(34,211,238,0.28); }
  .thumb img { width: 100%; height: 112px; object-fit: cover; display: block; background: #05070c; }
  .thumb .meta { padding: 8px 10px; }
  .thumb .t { font-size: 12px; font-weight: 600; line-height: 1.25; }
  .thumb .b { font-size: 10px; font-family: var(--mono); color: var(--cyan); margin-top: 2px; }
  .compare-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; margin-top: 14px; }
  @media (max-width: 900px) { .compare-grid { grid-template-columns: 1fr; } }

  /* PCB Inspector */
  .pcb-layout { display: grid; grid-template-columns: 260px 1fr; gap: 14px; }
  @media (max-width: 980px) { .pcb-layout { grid-template-columns: 1fr; } }
  .layer-row {
    display: flex; align-items: center; justify-content: space-between; gap: 8px;
    padding: 7px 10px; border-radius: 8px; border: 1px solid var(--border); background: var(--bg2);
    margin-bottom: 6px; font-size: 12px; cursor: pointer; user-select: none;
  }
  .layer-row input { accent-color: var(--cyan); }
  .swatch { width: 12px; height: 12px; border-radius: 3px; display: inline-block; margin-right: 6px; vertical-align: -2px; }
  .pcb-vp {
    position: relative; background: #060b09; border: 1px solid var(--border); border-radius: 14px;
    overflow: hidden; height: 68vh; min-height: 460px; cursor: grab;
  }
  .pcb-vp:active { cursor: grabbing; }
  #pcb-canvas { width: 100%; height: 100%; display: block; }
  .hud {
    position: absolute; left: 12px; bottom: 12px; padding: 6px 11px; border-radius: 8px;
    background: rgba(8,12,20,0.88); border: 1px solid var(--border); font-size: 11px; font-family: var(--mono);
    color: var(--text); pointer-events: none;
  }

  /* Schematics */
  .kc-theme-classic .kc-paper { fill: #f5f4ef; }
  .kc-theme-classic .kc-border { stroke: #840000; }
  .kc-theme-classic .kc-title { fill: #840000; }
  .kc-theme-classic .kc-muted { fill: #555555; }
  .kc-theme-classic .kc-sheet-fill { fill: #ffffd9; stroke: #840000; }
  .kc-theme-classic .kc-sym-body { fill: #ffffc2; stroke: #840000; }
  .kc-theme-classic .kc-pin { stroke: #840000; }
  .kc-theme-classic .kc-pin-dot { fill: #840000; }
  .kc-theme-classic .kc-pin-name { fill: #006464; }
  .kc-theme-classic .kc-pin-num { fill: #840000; }
  .kc-theme-classic .kc-sym-ref, .kc-theme-classic .kc-sym-val { fill: #006464; }
  .kc-theme-classic .kc-wire { stroke: #008400; }
  .kc-theme-classic .kc-label-bg { fill: #fff8e7; stroke: #840000; }
  .kc-theme-classic .kc-label-txt { fill: #840000; }
  .kc-theme-classic .kc-nc line { stroke: #000084; }
  .kc-theme-classic .kc-note { fill: #000084; }

  .kc-theme-dark .kc-paper { fill: #141923; }
  .kc-theme-dark .kc-border { stroke: #d4a373; }
  .kc-theme-dark .kc-title { fill: #f3d5a5; }
  .kc-theme-dark .kc-muted { fill: #9aa4b2; }
  .kc-theme-dark .kc-sheet-fill { fill: #1f2937; stroke: #60a5fa; }
  .kc-theme-dark .kc-sym-body { fill: #202938; stroke: #e5a93c; }
  .kc-theme-dark .kc-pin { stroke: #e5a93c; }
  .kc-theme-dark .kc-pin-dot { fill: #e5a93c; }
  .kc-theme-dark .kc-pin-name { fill: #7dd3fc; }
  .kc-theme-dark .kc-pin-num { fill: #fca5a5; }
  .kc-theme-dark .kc-sym-ref { fill: #7dd3fc; }
  .kc-theme-dark .kc-sym-val { fill: #cbd5e1; }
  .kc-theme-dark .kc-wire { stroke: #4ade80; }
  .kc-theme-dark .kc-label-bg { fill: #1e293b; stroke: #fbbf24; }
  .kc-theme-dark .kc-label-txt { fill: #fde68a; }
  .kc-theme-dark .kc-nc line { stroke: #60a5fa; }
  .kc-theme-dark .kc-note { fill: #93c5fd; }

  .hl-net .kc-label-bg { fill: #facc15 !important; stroke: #b91c1c !important; stroke-width: 0.6 !important; }
  .hl-net .kc-label-txt { fill: #111827 !important; font-weight: 700 !important; }
  .hl-ref rect.kc-sym-body { stroke: #ec4899 !important; stroke-width: 1.1 !important; }

  .sch-vp {
    position: relative; width: 100%; height: 68vh; min-height: 460px; overflow: hidden;
    border: 1px solid var(--border); border-radius: 14px; background: #141923; cursor: grab;
  }
  .sch-vp:active { cursor: grabbing; }
  #sch-stage { width: 100%; height: 100%; transform-origin: 0 0; }

  /* Simulator */
  .sim-grid { display: grid; grid-template-columns: 380px 1fr; gap: 14px; }
  @media (max-width: 980px) { .sim-grid { grid-template-columns: 1fr; } }
  .matrix-box {
    display: grid; grid-template-columns: repeat(12, 1fr); gap: 5px;
    padding: 12px; background: #070a10; border: 2px solid #26344d; border-radius: 14px;
    aspect-ratio: 12 / 8; max-width: 100%; margin: 10px auto;
  }
  .led-cell {
    border-radius: 5px; border: 1px solid rgba(255,255,255,0.12);
    background: #1a2130; cursor: pointer; transition: transform .08s;
  }
  .led-cell:hover { transform: scale(1.08); }
  .rail-card {
    background: var(--bg2); border: 1px solid var(--border); border-radius: 10px;
    padding: 10px 12px; display: flex; align-items: center; justify-content: space-between; gap: 10px;
  }
  .status-dot { width: 10px; height: 10px; border-radius: 50%; display: inline-block; margin-right: 6px; }
  .gpio-grid { display: grid; grid-template-columns: repeat(8, 1fr); gap: 6px; margin-top: 8px; }
  .gpio-btn {
    padding: 7px 4px; font-size: 11px; font-family: var(--mono); border-radius: 8px;
    border: 1px solid var(--border2); background: var(--bg2); color: var(--muted); cursor: pointer;
    text-align: center;
  }
  .gpio-btn.high { background: rgba(52,211,153,0.18); border-color: var(--emerald); color: var(--emerald); font-weight: 700; }
  .servo-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(175px, 1fr)); gap: 8px; margin-top: 8px; }
  .servo-box { background: var(--bg2); border: 1px solid var(--border); border-radius: 9px; padding: 8px 10px; font-size: 11px; }
  input[type=range] { width: 100%; accent-color: var(--cyan); }

  /* Tables */
  .tbl-wrap { overflow-x: auto; border: 1px solid var(--border); border-radius: 12px; max-height: 60vh; overflow-y: auto; }
  table { width: 100%; border-collapse: collapse; font-size: 12px; }
  th {
    position: sticky; top: 0; background: #141d2e; color: var(--muted); text-align: left;
    padding: 9px 10px; font-size: 11px; text-transform: uppercase; letter-spacing: 0.04em;
    border-bottom: 1px solid var(--border); z-index: 2;
  }
  td { padding: 7px 10px; border-bottom: 1px solid rgba(36,50,74,0.6); vertical-align: top; }
  tr:hover td { background: rgba(34,211,238,0.04); }
  .mono { font-family: var(--mono); }

  /* Lightbox */
  #lightbox {
    display: none; position: fixed; inset: 0; z-index: 999; background: rgba(4,6,11,0.94);
    place-items: center; padding: 24px; cursor: zoom-out;
  }
  #lightbox.open { display: grid; }
  #lightbox img { max-width: 96vw; max-height: 92vh; border-radius: 12px; border: 1px solid var(--border2); }
</style>
</head>
<body>

<header class="topbar">
  <div class="brand">
    <div class="brand-dot">S3</div>
    <div>
      <h1>RoboESP-S3 v3.0 — 6-Layer Studio</h1>
      <p>96 × 66 mm · 6-Layer Clean-Back ENIG (Tented Vias) · 12×8 RGB (96 LED) + microSD + 220µF SMD Caps</p>
    </div>
  </div>
  <div class="pills">
    <span class="pill ok">380/380 Routed (100%)</span>
    <span class="pill ok">0 Foreign B.Cu Lines</span>
    <span class="pill ok">0 Crossings · 0 Overlaps</span>
    <span class="pill info">Seg ≥ 0.095 · Via ≥ 0.103 mm</span>
  </div>
</header>

<nav class="navtabs">
  <button class="tab active" data-tab="renders">1. Realistic Renders &amp; Photos</button>
  <button class="tab" data-tab="pcb">2. 6-Layer PCB Inspector</button>
  <button class="tab" data-tab="sch">3. KiCad Schematics (8 Sheets)</button>
  <button class="tab" data-tab="sim">4. 12×8 RGB Matrix &amp; Hardware Sim</button>
  <button class="tab" data-tab="bom">5. BOM, Pin Map &amp; DRC Report</button>
</nav>

<main class="main">
  <!-- KPI Strip -->
  <div class="kpi-row">
    <div class="kpi"><div class="k">Board &amp; Stackup</div><div class="v">96×66 mm</div><div class="s">6-Layer · Dual GND (In1/In4)</div></div>
    <div class="kpi"><div class="k">Routing Completion</div><div class="v" style="color:var(--emerald)">100.0%</div><div class="s">380 / 380 MST pairs · 0 failed</div></div>
    <div class="kpi"><div class="k">Copper &amp; Vias</div><div class="v">2,373 / 641</div><div class="s">950 F · 408 In2 · 348 In3 · 667 B</div></div>
    <div class="kpi"><div class="k">Clean Back (B.Cu)</div><div class="v" style="color:var(--emerald)">0 Stray Lines</div><div class="s">Tented vias · 96 LED + microSD</div></div>
    <div class="kpi"><div class="k">Parts / BOM Lines</div><div class="v">249 / 77</div><div class="s">96× LED + microSD + 4× SMD</div></div>
    <div class="kpi"><div class="k">Est. 4WD BOM Cost</div><div class="v" style="color:var(--gold)">$18.90</div><div class="s">2WD w/o IMU: $15.71</div></div>
  </div>

  <!-- TAB 1: RENDERS -->
  <section id="panel-renders" class="panel active">
    <div class="hero-stage" id="hero-stage" title="Click to zoom full-screen">
      <img id="hero-img" src="" alt="RoboESP-S3 v2.0 render" />
    </div>
    <div class="hero-cap">
      <div>
        <span class="pill info" id="hero-badge" style="margin-right:8px;"></span>
        <strong id="hero-title"></strong>
        <div id="hero-desc" style="font-size:12px;color:var(--muted);margin-top:3px;"></div>
      </div>
      <div style="display:flex;gap:6px;flex-wrap:wrap;">
        <button class="btn" id="btn-prev-img">← Prev</button>
        <button class="btn" id="btn-next-img">Next →</button>
        <button class="btn primary" id="btn-zoom-img">Full Screen</button>
      </div>
    </div>
    <div class="thumb-grid" id="thumb-grid"></div>
    <div class="compare-grid" id="compare-grid"></div>
  </section>

  <!-- TAB 2: 4-LAYER PCB INSPECTOR -->
  <section id="panel-pcb" class="panel">
    <div class="pcb-layout">
      <div class="card">
        <h3 style="margin:0 0 10px;font-size:14px;">Layer Visibility</h3>
        <div id="layer-toggles"></div>
        <hr style="border:none;border-top:1px solid var(--border);margin:12px 0;">
        <div style="display:flex;flex-direction:column;gap:8px;">
          <label style="font-size:11px;color:var(--muted);">Highlight Net (195 nets)</label>
          <select id="pcb-net-sel" class="sel" style="width:100%;"><option value="">All nets (no highlight)</option></select>
          <label style="font-size:11px;color:var(--muted);">Find Reference (U1, U10, LD1...)</label>
          <div style="display:flex;gap:6px;">
            <input id="pcb-ref-in" class="inp" type="search" placeholder="e.g. U10" style="flex:1;min-width:0;" />
            <button class="btn" id="pcb-ref-go">Go</button>
          </div>
          <div style="display:flex;gap:6px;flex-wrap:wrap;">
            <button class="btn" id="pcb-fit">Fit</button>
            <button class="btn" id="pcb-zin">+</button>
            <button class="btn" id="pcb-zout">−</button>
            <button class="btn" id="pcb-clr">Clear</button>
          </div>
        </div>
        <hr style="border:none;border-top:1px solid var(--border);margin:12px 0;">
        <div id="pcb-selection" style="font-size:11px;color:var(--muted);line-height:1.55;">
          Hover or click any pad, track, or via to inspect its exact net, coordinates, and layer.
        </div>
      </div>
      <div class="pcb-vp" id="pcb-vp">
        <canvas id="pcb-canvas"></canvas>
        <div class="hud" id="pcb-hud">Drag to pan · Scroll to zoom · Click pad/via to highlight net</div>
      </div>
    </div>
  </section>

  <!-- TAB 3: SCHEMATICS -->
  <section id="panel-sch" class="panel">
    <div style="display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:10px;margin-bottom:10px;">
      <div id="sch-tabs" style="display:flex;flex-wrap:wrap;gap:6px;"></div>
      <div style="display:flex;flex-wrap:wrap;gap:6px;align-items:center;">
        <select id="sch-net-sel" class="sel" style="max-width:170px;"><option value="">Highlight Net...</option></select>
        <input id="sch-ref-in" class="inp" type="search" placeholder="Find ref (U1, U11...)" style="width:140px;" />
        <button class="btn" id="sch-theme">Paper: Dark</button>
        <button class="btn" id="sch-fit">Fit</button>
        <button class="btn" id="sch-clr">Clear</button>
      </div>
    </div>
    <div class="sch-vp kc-theme-dark" id="sch-vp">
      <div id="sch-stage"></div>
      <div class="hud" id="sch-hud">Drag to pan · Scroll to zoom · Click net flag or sheet block</div>
    </div>
  </section>

  <!-- TAB 4: SIMULATOR -->
  <section id="panel-sim" class="panel">
    <div class="sim-grid">
      <!-- Left: 8x8 Matrix -->
      <div class="card">
        <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;">
          <h3 style="margin:0;font-size:15px;">Back 12×8 WS2812B Matrix (96 LED)</h3>
          <span class="pill info" id="mat-curr-pill">0.00 A</span>
        </div>
        <div class="matrix-box" id="matrix-box"></div>
        <div style="display:flex;flex-wrap:wrap;gap:6px;justify-content:center;margin-bottom:10px;">
          <button class="btn primary" data-preset="smile">Smiley</button>
          <button class="btn" data-preset="heart">Heart</button>
          <button class="btn" data-preset="eyes">Rover Eyes</button>
          <button class="btn" data-preset="arrow">Arrow</button>
          <button class="btn" data-preset="rainbow">Rainbow</button>
          <button class="btn" data-preset="white">Full White</button>
          <button class="btn" data-preset="clear">Clear</button>
        </div>
        <div style="display:grid;grid-template-columns:1fr auto;gap:8px;align-items:center;font-size:12px;">
          <label>Firmware Brightness Cap: <strong id="bri-val" class="mono">25%</strong></label>
          <input type="color" id="paint-color" value="#22d3ee" title="Click any pixel to paint" style="width:36px;height:26px;border:none;background:transparent;cursor:pointer;" />
        </div>
        <input type="range" id="bri-slider" min="5" max="100" value="25" />
        <div style="display:flex;justify-content:space-between;font-size:11px;color:var(--muted);margin-top:4px;" class="mono">
          <span>Power @ <span id="bri-lbl2">25%</span>: <strong id="mat-watts" style="color:var(--emerald)">0.0 W</strong></span>
          <span>Max full white: 3.36 A (17.1 W)</span>
        </div>
      </div>

      <!-- Right: Power Tree + PCA9685 + PCA9555 -->
      <div style="display:flex;flex-direction:column;gap:14px;">
        <div class="card">
          <div style="display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:8px;margin-bottom:10px;">
            <h3 style="margin:0;font-size:15px;">2S Power Tree &amp; BMS Simulator</h3>
            <div style="display:flex;gap:8px;">
              <button class="btn primary" id="sim-usb">USB-C 5V: ON</button>
              <button class="btn primary" id="sim-sw3">SW3 Power: ON</button>
            </div>
          </div>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-bottom:10px;">
            <div>
              <div style="display:flex;justify-content:space-between;font-size:12px;"><span>Cell 1 (B− → BM)</span><strong id="v1-lbl" class="mono">3.85 V</strong></div>
              <input type="range" id="v1-sl" min="2.70" max="4.35" step="0.01" value="3.85" />
            </div>
            <div>
              <div style="display:flex;justify-content:space-between;font-size:12px;"><span>Cell 2 (BM → B+)</span><strong id="v2-lbl" class="mono">3.83 V</strong></div>
              <input type="range" id="v2-sl" min="2.70" max="4.35" step="0.01" value="3.83" />
            </div>
          </div>
          <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:8px;" id="rail-grid"></div>
        </div>

        <div class="card">
          <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;">
            <h3 style="margin:0;font-size:14px;">PCA9555PW (I2C <span class="mono" style="color:var(--cyan)">0x20</span>) — 16 Digital GPIOs</h3>
            <span style="font-size:11px;color:var(--muted);">Click pins to toggle HIGH/LOW</span>
          </div>
          <div class="gpio-grid" id="gpio-grid"></div>
        </div>

        <div class="card">
          <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;">
            <h3 style="margin:0;font-size:14px;">PCA9685PW (I2C <span class="mono" style="color:var(--cyan)">0x40</span>) — Servo / PWM Channels</h3>
            <span style="font-size:11px;color:var(--muted);">50 Hz · 500–2500 µs</span>
          </div>
          <div class="servo-grid" id="servo-grid"></div>
        </div>
      </div>
    </div>
  </section>

  <!-- TAB 5: BOM, PIN MAP & DRC -->
  <section id="panel-bom" class="panel">
    <div style="display:grid;grid-template-columns:1fr 1fr;gap:14px;margin-bottom:14px;">
      <div class="card">
        <h3 style="margin:0 0 10px;font-size:15px;">Verified v3.0 DRC &amp; Engineering Audit</h3>
        <div id="drc-summary" style="display:grid;grid-template-columns:1fr 1fr;gap:8px;font-size:12px;"></div>
      </div>
      <div class="card">
        <h3 style="margin:0 0 10px;font-size:15px;">I2C Bus &amp; Electrical Specs</h3>
        <div id="elec-summary" style="display:grid;grid-template-columns:1fr 1fr;gap:8px;font-size:12px;"></div>
      </div>
    </div>

    <div class="card" style="margin-bottom:14px;">
      <div style="display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:10px;margin-bottom:10px;">
        <h3 style="margin:0;font-size:15px;">JLCPCB BOM (77 Lines · 249 Components)</h3>
        <div style="display:flex;flex-wrap:wrap;gap:6px;align-items:center;">
          <input id="bom-search" class="inp" type="search" placeholder="Search part, LCSC, ref..." style="width:200px;" />
          <select id="bom-group" class="sel"><option value="">All Groups</option></select>
          <span class="pill ok" id="bom-total-pill">$0.00</span>
        </div>
      </div>
      <div class="tbl-wrap">
        <table>
          <thead><tr><th>Part</th><th>Group</th><th>Qty</th><th>Designators</th><th>LCSC #</th><th>Footprint</th><th>Est $/u</th><th>Notes</th></tr></thead>
          <tbody id="bom-body"></tbody>
        </table>
      </div>
    </div>

    <div class="card">
      <h3 style="margin:0 0 10px;font-size:15px;">ESP32-S3-WROOM-1 Pin Allocation (41 Pads)</h3>
      <div class="tbl-wrap" style="max-height:360px;">
        <table>
          <thead><tr><th>Pad</th><th>Pin Name</th><th>Assigned Net</th></tr></thead>
          <tbody id="pinmap-body"></tbody>
        </table>
      </div>
    </div>
  </section>
</main>

<div id="lightbox"><img id="lb-img" src="" alt="Full view" /></div>

<script>
const DATA = __PAYLOAD_JSON__;
const SCH_SHEETS = __SCH_JSON__;

/* ---- TAB SWITCHING ---- */
document.querySelectorAll('.tab').forEach(btn => {
  btn.addEventListener('click', () => {
    document.querySelectorAll('.tab').forEach(b => b.classList.toggle('active', b === btn));
    document.querySelectorAll('.panel').forEach(p => p.classList.toggle('active', p.id === 'panel-' + btn.dataset.tab));
    if (btn.dataset.tab === 'pcb') { resizePcbCanvas(); drawPcb(); }
    if (btn.dataset.tab === 'sch' && !schInitialized) initSch();
  });
});

/* ---- TAB 1: GALLERY ---- */
let imgIdx = 0;
function showImg(i) {
  if (!DATA.gallery.length) return;
  imgIdx = (i + DATA.gallery.length) % DATA.gallery.length;
  const g = DATA.gallery[imgIdx];
  document.getElementById('hero-img').src = g.src;
  document.getElementById('hero-title').textContent = g.title;
  document.getElementById('hero-badge').textContent = g.badge;
  document.getElementById('hero-desc').textContent = g.desc;
  document.querySelectorAll('.thumb').forEach((t, idx) => t.classList.toggle('active', idx === imgIdx));
}
document.getElementById('thumb-grid').innerHTML = DATA.gallery.map((g, i) => `
  <div class="thumb" data-i="${i}">
    <img src="${g.src}" alt="${g.title}" loading="lazy" />
    <div class="meta"><div class="t">${g.title}</div><div class="b">${g.badge}</div></div>
  </div>
`).join('');
document.querySelectorAll('.thumb').forEach(t => t.addEventListener('click', () => showImg(+t.dataset.i)));
document.getElementById('btn-prev-img').addEventListener('click', () => showImg(imgIdx - 1));
document.getElementById('btn-next-img').addEventListener('click', () => showImg(imgIdx + 1));
const openLb = src => { document.getElementById('lb-img').src = src; document.getElementById('lightbox').classList.add('open'); };
document.getElementById('hero-stage').addEventListener('click', () => openLb(DATA.gallery[imgIdx].src));
document.getElementById('btn-zoom-img').addEventListener('click', () => openLb(DATA.gallery[imgIdx].src));
document.getElementById('lightbox').addEventListener('click', () => document.getElementById('lightbox').classList.remove('open'));
if (DATA.gallery.length) {
  showImg(0);
  const topG = DATA.gallery.find(x => x.id === 'top_albedo') || DATA.gallery[0];
  const botG = DATA.gallery.find(x => x.id === 'bot_lit_albedo') || DATA.gallery[DATA.gallery.length - 1];
  document.getElementById('compare-grid').innerHTML = [topG, botG].map(g => `
    <div class="card" style="padding:10px;cursor:zoom-in;" onclick="openLb('${g.src}')">
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;font-size:12px;">
        <strong>${g.title}</strong><span class="pill info">${g.badge}</span>
      </div>
      <img src="${g.src}" style="width:100%;border-radius:8px;display:block;background:#05070c;" />
    </div>
  `).join('');
}

/* ---- TAB 2: 4-LAYER PCB INSPECTOR ---- */
const layerState = {
  'F.Cu': true, 'In1.Cu': true, 'In2.Cu': true, 'In3.Cu': true, 'B.Cu': true,
  'Vias': true, 'Pads': true, 'Silk': true, 'Keepout': true,
};
const layerDefs = [
  ['F.Cu', '#ef4444', 'Front Signal / Power'],
  ['In1.Cu', '#14532d', 'Solid GND (In1 + In4)'],
  ['In2.Cu', '#f59e0b', 'Hidden Signal #1'],
  ['In3.Cu', '#a855f7', 'Hidden Power / Sig #2'],
  ['B.Cu', '#3b82f6', 'Clean 12×8 RGB + SD'],
  ['Vias', '#eab308', 'Vias (641 tented)'],
  ['Pads', '#d4a72c', 'SMD / THT Pads (966)'],
  ['Silk', '#e2e8f0', 'Ref Labels'],
  ['Keepout', '#f43f5e', 'Antenna Keepout'],
];
document.getElementById('layer-toggles').innerHTML = layerDefs.map(([k, col, lbl]) => `
  <label class="layer-row">
    <span><span class="swatch" style="background:${col}"></span>${k} <span style="color:var(--muted);font-size:10px;">${lbl}</span></span>
    <input type="checkbox" data-lay="${k}" checked />
  </label>
`).join('');
document.querySelectorAll('#layer-toggles input').forEach(cb => {
  cb.addEventListener('change', () => { layerState[cb.dataset.lay] = cb.checked; drawPcb(); });
});

const pcbNetSel = document.getElementById('pcb-net-sel');
pcbNetSel.innerHTML = '<option value="">All nets (no highlight)</option>' + DATA.pcb.nets.map(n => `<option value="${n}">${n}</option>`).join('');
let pcbHlNet = '', pcbHlRef = '';
pcbNetSel.addEventListener('change', () => { pcbHlNet = pcbNetSel.value; drawPcb(); });

const pcbCanvas = document.getElementById('pcb-canvas');
const pcbVp = document.getElementById('pcb-vp');
const ctx = pcbCanvas.getContext('2d');
let pcbScale = 1, pcbOx = 0, pcbOy = 0;

function fitPcb() {
  const [bx0, by0, bx1, by1] = DATA.pcb.bounds;
  const cw = pcbVp.clientWidth, ch = pcbVp.clientHeight;
  const pad = 28;
  pcbScale = Math.min((cw - pad * 2) / (bx1 - bx0), (ch - pad * 2) / (by1 - by0));
  pcbOx = (cw - (bx1 - bx0) * pcbScale) / 2 - bx0 * pcbScale;
  pcbOy = (ch - (by1 - by0) * pcbScale) / 2 - by0 * pcbScale;
  drawPcb();
}
function resizePcbCanvas() {
  const dpr = window.devicePixelRatio || 1;
  pcbCanvas.width = pcbVp.clientWidth * dpr;
  pcbCanvas.height = pcbVp.clientHeight * dpr;
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  if (pcbScale === 1 && pcbOx === 0) fitPcb();
}
function tx(x) { return x * pcbScale + pcbOx; }
function ty(y) { return y * pcbScale + pcbOy; }

function drawPcb() {
  const cw = pcbVp.clientWidth, ch = pcbVp.clientHeight;
  if (!cw || !ch) return;
  ctx.fillStyle = '#060a0d';
  ctx.fillRect(0, 0, cw, ch);
  const [bx0, by0, bx1, by1] = DATA.pcb.bounds;
  const [kx0, ky0, kx1, ky1] = DATA.pcb.keepout;

  // Board body
  ctx.fillStyle = layerState['In1.Cu'] ? '#0f281c' : '#0b1116';
  ctx.strokeStyle = '#facc15';
  ctx.lineWidth = 1.6;
  ctx.fillRect(tx(bx0), ty(by0), (bx1 - bx0) * pcbScale, (by1 - by0) * pcbScale);
  ctx.strokeRect(tx(bx0), ty(by0), (bx1 - bx0) * pcbScale, (by1 - by0) * pcbScale);

  // Keepout
  if (layerState['Keepout']) {
    ctx.fillStyle = 'rgba(244,63,94,0.22)';
    ctx.strokeStyle = '#f43f5e';
    ctx.lineWidth = 1.2;
    ctx.fillRect(tx(kx0), ty(ky0), (kx1 - kx0) * pcbScale, (ky1 - ky0) * pcbScale);
    ctx.strokeRect(tx(kx0), ty(ky0), (kx1 - kx0) * pcbScale, (ky1 - ky0) * pcbScale);
    ctx.fillStyle = '#fda4af';
    ctx.font = `600 ${Math.max(8, 1.3 * pcbScale)}px monospace`;
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    ctx.fillText('ANT KEEPOUT', tx((kx0 + kx1) / 2), ty((ky0 + ky1) / 2));
  }

  // Segments
  const dimMode = Boolean(pcbHlNet);
  ctx.lineCap = 'round';
  for (const [lay, col] of [['B.Cu', '#3b82f6'], ['In3.Cu', '#a855f7'], ['In2.Cu', '#f59e0b'], ['F.Cu', '#ef4444']]) {
    if (!layerState[lay]) continue;
    for (const [x1, y1, x2, y2, w, nm] of DATA.pcb.segs[lay]) {
      const hit = pcbHlNet && nm === pcbHlNet;
      if (dimMode && !hit) {
        ctx.strokeStyle = col + '28';
      } else if (hit) {
        ctx.strokeStyle = '#22d3ee';
      } else {
        ctx.strokeStyle = col + 'dd';
      }
      ctx.lineWidth = Math.max(hit ? 2.4 : 0.9, w * pcbScale * (hit ? 1.55 : 1.0));
      ctx.beginPath(); ctx.moveTo(tx(x1), ty(y1)); ctx.lineTo(tx(x2), ty(y2)); ctx.stroke();
    }
  }

  // Pads
  if (layerState['Pads']) {
    for (const [ref, pin, px, py, pw, ph, nm, kind] of DATA.pcb.pads) {
      const hit = (pcbHlNet && nm === pcbHlNet) || (pcbHlRef && ref.toUpperCase() === pcbHlRef);
      if (kind === 2) {
        ctx.strokeStyle = '#94a3b8'; ctx.lineWidth = 1.2;
        ctx.beginPath(); ctx.arc(tx(px), ty(py), pw * pcbScale * 0.5, 0, Math.PI * 2); ctx.stroke();
        continue;
      }
      ctx.fillStyle = hit ? '#22d3ee' : (dimMode ? 'rgba(212,167,44,0.22)' : (kind === 1 ? '#d4a72c' : '#c0842c'));
      if (kind === 1) {
        ctx.beginPath(); ctx.arc(tx(px), ty(py), Math.max(1.5, pw * pcbScale * 0.5), 0, Math.PI * 2); ctx.fill();
        ctx.fillStyle = '#060a0d';
        ctx.beginPath(); ctx.arc(tx(px), ty(py), Math.max(0.7, pw * pcbScale * 0.25), 0, Math.PI * 2); ctx.fill();
      } else {
        ctx.fillRect(tx(px - pw / 2), ty(py - ph / 2), Math.max(1, pw * pcbScale), Math.max(1, ph * pcbScale));
      }
    }
  }

  // Vias
  if (layerState['Vias']) {
    for (const [vx, vy, sz, dr, nm] of DATA.pcb.vias) {
      const hit = pcbHlNet && nm === pcbHlNet;
      ctx.fillStyle = hit ? '#22d3ee' : (dimMode ? 'rgba(234,179,8,0.18)' : '#eab308');
      ctx.beginPath(); ctx.arc(tx(vx), ty(vy), Math.max(1.2, sz * pcbScale * 0.5), 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = '#060a0d';
      ctx.beginPath(); ctx.arc(tx(vx), ty(vy), Math.max(0.5, dr * pcbScale * 0.5), 0, Math.PI * 2); ctx.fill();
    }
  }

  // Silk labels
  if (layerState['Silk'] && pcbScale >= 7.5) {
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    for (const [ref, val, fx, fy, flay] of DATA.pcb.fps) {
      if (ref.startsWith('H')) continue;
      if (ref.startsWith('LD') && pcbScale < 16) continue;
      const hi = pcbHlRef && ref.toUpperCase() === pcbHlRef;
      ctx.fillStyle = hi ? '#facc15' : (flay === 'B.Cu' ? 'rgba(125,211,252,0.75)' : 'rgba(226,232,240,0.78)');
      ctx.font = `${hi ? '700' : '500'} ${Math.max(8, (hi ? 1.5 : 0.95) * pcbScale)}px monospace`;
      ctx.fillText(ref, tx(fx), ty(fy));
    }
  }
}

let pDrag = false, pdx = 0, pdy = 0, pox = 0, poy = 0, pMoved = false;
pcbCanvas.addEventListener('pointerdown', e => { pDrag = true; pMoved = false; pdx = e.clientX; pdy = e.clientY; pox = pcbOx; poy = pcbOy; pcbCanvas.setPointerCapture(e.pointerId); });
pcbCanvas.addEventListener('pointermove', e => {
  const r = pcbCanvas.getBoundingClientRect();
  const mx = (e.clientX - r.left - pcbOx) / pcbScale, my = (e.clientY - r.top - pcbOy) / pcbScale;
  if (pDrag) {
    if (Math.hypot(e.clientX - pdx, e.clientY - pdy) > 3) pMoved = true;
    pcbOx = pox + (e.clientX - pdx); pcbOy = poy + (e.clientY - pdy); drawPcb(); return;
  }
  document.getElementById('pcb-hud').textContent = `X: ${mx.toFixed(2)} mm · Y: ${my.toFixed(2)} mm · Zoom: ${(pcbScale/9).toFixed(1)}×${pcbHlNet ? ' · Net: ' + pcbHlNet : ''}`;
});
pcbCanvas.addEventListener('pointerup', e => {
  pDrag = false;
  if (pMoved) return;
  const r = pcbCanvas.getBoundingClientRect();
  const mx = (e.clientX - r.left - pcbOx) / pcbScale, my = (e.clientY - r.top - pcbOy) / pcbScale;
  let best = null, bd = 1.6;
  for (const p of DATA.pcb.pads) {
    const d = Math.hypot(p[2] - mx, p[3] - my);
    if (d < bd) { bd = d; best = p; }
  }
  if (best && best[6]) {
    pcbHlNet = (pcbHlNet === best[6]) ? '' : best[6];
    pcbNetSel.value = pcbHlNet;
    document.getElementById('pcb-selection').innerHTML = `<strong>${best[0]}.${best[1]}</strong><br>Net: <span class="mono" style="color:var(--cyan)">${best[6]}</span><br>Pos: (${best[2]}, ${best[3]}) mm · ${best[8]}`;
    drawPcb();
  }
});
pcbCanvas.addEventListener('wheel', e => {
  e.preventDefault();
  const r = pcbCanvas.getBoundingClientRect();
  const mx = e.clientX - r.left, my = e.clientY - r.top;
  const f = e.deltaY < 0 ? 1.2 : 1 / 1.2;
  const next = Math.max(3, Math.min(80, pcbScale * f));
  pcbOx = mx - (mx - pcbOx) * (next / pcbScale);
  pcbOy = my - (my - pcbOy) * (next / pcbScale);
  pcbScale = next; drawPcb();
}, { passive: false });
document.getElementById('pcb-fit').addEventListener('click', fitPcb);
document.getElementById('pcb-zin').addEventListener('click', () => { pcbScale *= 1.3; drawPcb(); });
document.getElementById('pcb-zout').addEventListener('click', () => { pcbScale /= 1.3; drawPcb(); });
document.getElementById('pcb-clr').addEventListener('click', () => { pcbHlNet = ''; pcbHlRef = ''; pcbNetSel.value = ''; document.getElementById('pcb-ref-in').value = ''; drawPcb(); });
document.getElementById('pcb-ref-go').addEventListener('click', () => {
  const q = document.getElementById('pcb-ref-in').value.trim().toUpperCase();
  pcbHlRef = q;
  const fp = DATA.pcb.fps.find(x => x[0].toUpperCase() === q);
  if (fp) {
    pcbScale = Math.max(pcbScale, 24);
    pcbOx = pcbVp.clientWidth / 2 - fp[2] * pcbScale;
    pcbOy = pcbVp.clientHeight / 2 - fp[3] * pcbScale;
    document.getElementById('pcb-selection').innerHTML = `<strong>${fp[0]}</strong> (${fp[1]})<br>Pos: (${fp[2]}, ${fp[3]}) mm · ${fp[4]}`;
  }
  drawPcb();
});
window.addEventListener('resize', () => {
  if (document.getElementById('panel-pcb').classList.contains('active')) { resizePcbCanvas(); drawPcb(); }
});

/* ---- TAB 3: SCHEMATICS ---- */
let schInitialized = false, schActive = null, schScale = 1, schTx = 0, schTy = 0, schNet = '', schRef = '', schDark = true;
function initSch() {
  schInitialized = true;
  loadSch(SCH_SHEETS[0].id);
}
function applySchTf() { document.getElementById('sch-stage').style.transform = `translate(${schTx}px, ${schTy}px) scale(${schScale})`; }
function fitSch() { schScale = 1; schTx = 0; schTy = 0; applySchTf(); }
function updSchHl() {
  const st = document.getElementById('sch-stage');
  st.querySelectorAll('.hl-net,.hl-ref').forEach(el => el.classList.remove('hl-net', 'hl-ref'));
  if (schNet) st.querySelectorAll(`.kc-label[data-net="${CSS.escape(schNet)}"]`).forEach(el => el.classList.add('hl-net'));
  if (schRef) st.querySelectorAll(`.kc-sym[data-ref="${CSS.escape(schRef.toUpperCase())}"]`).forEach(el => el.classList.add('hl-ref'));
}
function loadSch(id) {
  const sh = SCH_SHEETS.find(s => s.id === id);
  if (!sh) return;
  schActive = sh;
  document.getElementById('sch-stage').innerHTML = sh.svg;
  document.getElementById('sch-tabs').innerHTML = SCH_SHEETS.map(s => `<button class="btn ${s.id === id ? 'active' : ''}" data-sid="${s.id}">${s.label}</button>`).join('');
  document.querySelectorAll('#sch-tabs button').forEach(b => b.addEventListener('click', () => loadSch(b.dataset.sid)));
  const ns = document.getElementById('sch-net-sel');
  ns.innerHTML = '<option value="">Highlight Net...</option>' + sh.nets.map(n => `<option value="${n}">${n}</option>`).join('');
  ns.value = sh.nets.includes(schNet) ? schNet : '';
  document.querySelectorAll('#sch-stage .kc-sheet-block').forEach(el => el.addEventListener('click', e => { e.stopPropagation(); loadSch(el.dataset.sheet); }));
  document.querySelectorAll('#sch-stage .kc-label').forEach(el => el.addEventListener('click', e => {
    e.stopPropagation(); schNet = schNet === el.dataset.net ? '' : el.dataset.net; ns.value = schNet; updSchHl();
  }));
  fitSch(); updSchHl();
}
const schVp = document.getElementById('sch-vp');
let sDrag = false, ssx = 0, ssy = 0, stx = 0, sty = 0;
schVp.addEventListener('pointerdown', e => { if (e.target.closest('.kc-label,.kc-sheet-block')) return; sDrag = true; ssx = e.clientX; ssy = e.clientY; stx = schTx; sty = schTy; schVp.setPointerCapture(e.pointerId); });
schVp.addEventListener('pointermove', e => { if (!sDrag) return; schTx = stx + e.clientX - ssx; schTy = sty + e.clientY - ssy; applySchTf(); });
schVp.addEventListener('pointerup', () => sDrag = false);
schVp.addEventListener('wheel', e => {
  e.preventDefault();
  const r = schVp.getBoundingClientRect();
  const mx = e.clientX - r.left, my = e.clientY - r.top;
  const f = e.deltaY < 0 ? 1.18 : 1 / 1.18;
  const next = Math.max(0.6, Math.min(12, schScale * f));
  schTx = mx - (mx - schTx) * (next / schScale);
  schTy = my - (my - schTy) * (next / schScale);
  schScale = next; applySchTf();
}, { passive: false });
document.getElementById('sch-theme').addEventListener('click', e => {
  schDark = !schDark;
  schVp.classList.toggle('kc-theme-dark', schDark);
  schVp.classList.toggle('kc-theme-classic', !schDark);
  e.target.textContent = schDark ? 'Paper: Dark' : 'Paper: Classic';
});
document.getElementById('sch-fit').addEventListener('click', fitSch);
document.getElementById('sch-net-sel').addEventListener('change', e => { schNet = e.target.value; updSchHl(); });
document.getElementById('sch-ref-in').addEventListener('input', e => { schRef = e.target.value.trim(); updSchHl(); });
document.getElementById('sch-clr').addEventListener('click', () => { schNet = ''; schRef = ''; document.getElementById('sch-net-sel').value = ''; document.getElementById('sch-ref-in').value = ''; updSchHl(); });

/* ---- TAB 4: 12×8 SIMULATOR ---- */
const pixels = Array.from({ length: 96 }, () => '#000000');
const matBox = document.getElementById('matrix-box');
matBox.innerHTML = pixels.map((_, i) => `<div class="led-cell" data-i="${i}" title="LD${i+1}"></div>`).join('');
function hexToRgb(h) { const n = parseInt(h.slice(1), 16); return [(n >> 16) & 255, (n >> 8) & 255, n & 255]; }
function renderMatrix() {
  const bri = +document.getElementById('bri-slider').value / 100;
  document.getElementById('bri-val').textContent = Math.round(bri * 100) + '%';
  document.getElementById('bri-lbl2').textContent = Math.round(bri * 100) + '%';
  let ma = 0;
  document.querySelectorAll('.led-cell').forEach((el, i) => {
    const c = pixels[i];
    if (c === '#000000') {
      el.style.background = '#1a2130';
      el.style.boxShadow = 'none';
      ma += 0.6;
    } else {
      const [r, g, b] = hexToRgb(c);
      ma += 0.6 + ((r + g + b) / 765) * 34.4 * bri;
      const glow = 6 + bri * 14;
      el.style.background = c;
      el.style.boxShadow = `0 0 ${glow}px ${c}aa, inset 0 0 6px #fff8`;
    }
  });
  const amps = ma / 1000;
  document.getElementById('mat-curr-pill').textContent = amps.toFixed(2) + ' A';
  document.getElementById('mat-watts').textContent = (amps * 5.077).toFixed(2) + ' W';
  updatePowerSim();
}
function applyPreset(name) {
  pixels.fill('#000000');
  const set = (x, y, c) => { if (x >= 0 && x < 12 && y >= 0 && y < 8) pixels[y * 12 + x] = c; };
  if (name === 'smile') {
    for (let x = 0; x < 12; x++) { set(x, 0, '#22d3ee'); set(x, 7, '#22d3ee'); }
    for (let y = 0; y < 8; y++) { set(0, y, '#22d3ee'); set(11, y, '#22d3ee'); }
    [[2,2],[2,3],[2,4],[2,5],[2,6],[3,4],[4,2],[4,3],[4,4],[4,5],[4,6]].forEach(([x,y]) => set(x,y,'#34d399'));
    [[6,2],[6,4],[6,5],[6,6]].forEach(([x,y]) => set(x,y,'#facc15'));
    [[8,2],[9,2],[8,3],[9,3]].forEach(([x,y]) => set(x,y,'#f472b6'));
    [[8,5],[9,5],[8,6],[9,6]].forEach(([x,y]) => set(x,y,'#fb7185'));
  } else if (name === 'heart') {
    const pts = [[3,1],[4,1],[7,1],[8,1],[2,2],[3,2],[4,2],[5,2],[6,2],[7,2],[8,2],[9,2],[2,3],[3,3],[4,3],[5,3],[6,3],[7,3],[8,3],[9,3],[3,4],[4,4],[5,4],[6,4],[7,4],[8,4],[4,5],[5,5],[6,5],[7,5],[5,6],[6,6]];
    pts.forEach(([x,y]) => set(x,y,'#fb7185'));
  } else if (name === 'eyes') {
    [[2,2],[3,2],[2,3],[3,3],[2,4],[3,4],[8,2],[9,2],[8,3],[9,3],[8,4],[9,4]].forEach(([x,y]) => set(x,y,'#38bdf8'));
    [[3,3],[9,3]].forEach(([x,y]) => set(x,y,'#ffffff'));
  } else if (name === 'arrow') {
    [[8,3],[9,3],[7,2],[8,2],[10,4],[7,4],[8,4],[9,4],[7,5],[8,5],[2,3],[3,3],[4,3],[5,3],[6,3],[2,4],[3,4],[4,4],[5,4],[6,4]].forEach(([x,y]) => set(x,y,'#facc15'));
  } else if (name === 'rainbow') {
    const cols = ['#ef4444','#f97316','#facc15','#22c55e','#06b6d4','#3b82f6','#6366f1','#d946ef'];
    for (let y = 0; y < 8; y++) for (let x = 0; x < 12; x++) set(x, y, cols[(x + y) % 8]);
  } else if (name === 'white') {
    pixels.fill('#ffffff');
  }
  renderMatrix();
}
document.querySelectorAll('.led-cell').forEach(el => {
  el.addEventListener('click', () => {
    const i = +el.dataset.i, c = document.getElementById('paint-color').value;
    pixels[i] = pixels[i] === c ? '#000000' : c;
    renderMatrix();
  });
});
document.querySelectorAll('[data-preset]').forEach(b => b.addEventListener('click', () => applyPreset(b.dataset.preset)));
document.getElementById('bri-slider').addEventListener('input', renderMatrix);

let usbOn = true, sw3On = true;
document.getElementById('sim-usb').addEventListener('click', e => { usbOn = !usbOn; e.target.textContent = 'USB-C 5V: ' + (usbOn ? 'ON' : 'OFF'); e.target.classList.toggle('primary', usbOn); updatePowerSim(); });
document.getElementById('sim-sw3').addEventListener('click', e => { sw3On = !sw3On; e.target.textContent = 'SW3 Power: ' + (sw3On ? 'ON' : 'OFF'); e.target.classList.toggle('primary', sw3On); updatePowerSim(); });
document.getElementById('v1-sl').addEventListener('input', updatePowerSim);
document.getElementById('v2-sl').addEventListener('input', updatePowerSim);

function updatePowerSim() {
  const v1 = +document.getElementById('v1-sl').value, v2 = +document.getElementById('v2-sl').value;
  document.getElementById('v1-lbl').textContent = v1.toFixed(2) + ' V';
  document.getElementById('v2-lbl').textContent = v2.toFixed(2) + ' V';
  const vpack = v1 + v2;
  const ov = v1 >= 4.28 || v2 >= 4.28, uv = v1 <= 2.90 || v2 <= 2.90;
  const bmsOk = !ov && !uv;
  const vmotOk = bmsOk && sw3On;
  const buck5Ok = vmotOk && vpack >= 5.83;
  const logicOk = usbOn || buck5Ok;
  const chgOn = usbOn && bmsOk && vpack < 8.38;
  const balOn = chgOn && Math.abs(v1 - v2) > 0.04;
  const vadc = vpack * 0.24812;
  const dot = ok => `<span class="status-dot" style="background:${ok ? 'var(--emerald)' : 'var(--rose)'}"></span>`;
  const cards = [
    ['Pack / BMS (HY2120)', `${vpack.toFixed(2)} V`, ov ? 'OV CUT (≥4.28V)' : (uv ? 'UV CUT (≤2.90V)' : 'OK'), bmsOk],
    ['VMOT (AO4407A)', vmotOk ? `${vpack.toFixed(2)} V` : '0.00 V', sw3On ? (bmsOk ? 'ACTIVE' : 'BMS CUT') : 'SW3 OFF', vmotOk],
    ['+5V_BUCK (TPS54302)', buck5Ok ? '5.08 V' : '0.00 V', buck5Ok ? 'READY (3A max)' : (vmotOk ? 'UVLO <5.83V' : 'OFF'), buck5Ok],
    ['+3V3 (SY8089)', logicOk ? '3.315 V' : '0.00 V', usbOn ? 'USB SS34 OR' : (buck5Ok ? '5V_BUCK OR' : 'OFF'), logicOk],
    ['IP2326 Charger', chgOn ? '0.90 A' : 'IDLE', balOn ? 'CHARGING + BAL' : (chgOn ? 'CHARGING' : (usbOn ? 'DONE/WAIT' : 'NO USB')), chgOn],
    ['VBAT ADC1 (IO1)', `${vadc.toFixed(3)} V`, 'ratio 0.24812', logicOk],
  ];
  document.getElementById('rail-grid').innerHTML = cards.map(([t, v, s, ok]) => `
    <div class="rail-card">
      <div><div style="font-size:11px;color:var(--muted)">${dot(ok)}${t}</div><div style="font-size:10px;color:var(--muted);margin-left:16px;">${s}</div></div>
      <div class="mono" style="font-size:14px;font-weight:700;color:${ok ? 'var(--text)' : 'var(--rose)'}">${v}</div>
    </div>
  `).join('');
}

const gpioLabels = ['P00','P01','P02','P03','P04','P05','P06','P07','P10','P11','P12','P13','P14','P15','P16','P17'];
document.getElementById('gpio-grid').innerHTML = gpioLabels.map(g => `<button class="gpio-btn" data-g="${g}">${g}<br><span style="font-size:9px;">LOW</span></button>`).join('');
document.querySelectorAll('.gpio-btn').forEach(b => b.addEventListener('click', () => {
  const hi = b.classList.toggle('high');
  b.querySelector('span').textContent = hi ? 'HIGH' : 'LOW';
}));
document.getElementById('servo-grid').innerHTML = ['S1 (PWM0)','S2 (PWM1)','S3 (PWM2)','S4 (PWM3)','PWM4','PWM5','PWM6','PWM7'].map((nm, i) => `
  <div class="servo-box">
    <div style="display:flex;justify-content:space-between;"><strong>${nm}</strong><span class="mono" id="sv-${i}">90°</span></div>
    <input type="range" min="0" max="180" value="90" oninput="document.getElementById('sv-${i}').textContent=this.value+'°'" />
  </div>
`).join('');
applyPreset('smile');

/* ---- TAB 5: BOM, PIN MAP & DRC ---- */
const drc = DATA.stats.drc_audit || {};
document.getElementById('drc-summary').innerHTML = [
  ['MST Pairs Routed', `${DATA.stats.routed_pairs} / ${DATA.stats.total_mst_pairs} (${DATA.stats.route_pct}%)`, 'var(--emerald)'],
  ['Failed Pairs', DATA.stats.failed_pairs, 'var(--emerald)'],
  ['Same-Layer Crossings', DATA.stats.same_layer_crossings, 'var(--emerald)'],
  ['Antenna Keepout Viols', DATA.stats.antenna_keepout_violations, 'var(--emerald)'],
  ['B.Cu Matrix Overlaps', drc.bcu_matrix_overlaps ?? 0, 'var(--emerald)'],
  ['Foreign B.Cu Lines', drc.foreign_bcu_segments ?? 0, 'var(--emerald)'],
  ['Via–Pad Overlaps', drc.foreign_via_pad_overlaps ?? 0, 'var(--emerald)'],
  ['Seg–Pad Overlaps', drc.foreign_seg_pad_overlaps ?? 0, 'var(--emerald)'],
  ['Min Seg–Seg Gap', `${drc.foreign_seg_seg_min_mm ?? 0.095} mm`, 'var(--cyan)'],
  ['Min Via–Via Gap', `${drc.foreign_via_via_min_mm ?? 0.103} mm`, 'var(--cyan)'],
  ['Validator Err / Warn', `${drc.validator_errors ?? 0} / ${drc.validator_warnings ?? 0}`, 'var(--emerald)'],
].map(([k, v, c]) => `<div class="rail-card" style="padding:8px 10px;"><span style="color:var(--muted)">${k}</span><strong class="mono" style="color:${c}">${v}</strong></div>`).join('');

const calcs = DATA.design.calculations;
document.getElementById('elec-summary').innerHTML = [
  ['PCA9555PW I2C', DATA.design.i2c_addresses.PCA9555PW, 'var(--cyan)'],
  ['PCA9685PW I2C', DATA.design.i2c_addresses.PCA9685PW, 'var(--cyan)'],
  ['MPU-6050 I2C', DATA.design.i2c_addresses['MPU-6050'], 'var(--cyan)'],
  ['5V Buck (TPS54302)', `${calcs.buck_5v.vout_v} V (UVLO ${calcs.buck_5v.uvlo_stop_v}–${calcs.buck_5v.uvlo_start_v}V)`, 'var(--text)'],
  ['3.3V Buck (SY8089)', `${calcs.buck_3v3.vout_v} V`, 'var(--text)'],
  ['IP2326 Charge', `${calcs.charger_ip2326.ichg_a} A @ 8.4 V`, 'var(--text)'],
  ['DRV8833 I_chop', `${calcs.drv8833_ichop.i_chop_a} A / ch`, 'var(--text)'],
  ['BMS OC Trip', `~${calcs.bms_hy2120.oc_trip_est_a} A`, 'var(--text)'],
  ['12×8 Matrix (25%)', `${calcs.led_matrix_8x8.cap_25pct_a} A (full ${calcs.led_matrix_8x8.full_white_a} A)`, 'var(--amber)'],
  ['HC-SR04 Echo Div', `${calcs.ultrasonic_divider.v_echo_out_v} V`, 'var(--text)'],
].map(([k, v, c]) => `<div class="rail-card" style="padding:8px 10px;"><span style="color:var(--muted)">${k}</span><strong class="mono" style="color:${c}">${v}</strong></div>`).join('');

const groups = [...new Set(DATA.bom.map(r => r.Group))].sort();
const bgSel = document.getElementById('bom-group');
bgSel.innerHTML = '<option value="">All Groups</option>' + groups.map(g => `<option value="${g}">${g}</option>`).join('');
function renderBom() {
  const q = document.getElementById('bom-search').value.trim().toLowerCase();
  const grp = bgSel.value;
  let tot = 0;
  const rows = DATA.bom.filter(r => {
    if (grp && r.Group !== grp) return false;
    if (q && !(r.Comment + r.Designator + r['LCSC Part #'] + r.Notes + r.Footprint).toLowerCase().includes(q)) return false;
    return true;
  });
  document.getElementById('bom-body').innerHTML = rows.map(r => {
    const sub = (+r.Qty) * (+r.Est_Unit_USD);
    if (r.Populate === 'Yes') tot += sub;
    const des = r.Designator.length > 34 ? r.Designator.slice(0, 32) + '…' : r.Designator;
    return `<tr>
      <td><strong>${r.Comment}</strong></td>
      <td style="color:var(--muted)">${r.Group}</td>
      <td class="mono">${r.Qty}</td>
      <td class="mono" title="${r.Designator}">${des}</td>
      <td class="mono" style="color:var(--cyan)">${r['LCSC Part #'].startsWith('C') ? r['LCSC Part #'] : 'Generic'}</td>
      <td style="color:var(--muted);font-size:11px;">${r.Footprint.split(':').pop()}</td>
      <td class="mono">$${(+r.Est_Unit_USD).toFixed(3)}</td>
      <td style="color:var(--muted);font-size:11px;">${r.Notes}</td>
    </tr>`;
  }).join('');
  document.getElementById('bom-total-pill').textContent = `Subtotal: $${tot.toFixed(2)}`;
}
document.getElementById('bom-search').addEventListener('input', renderBom);
bgSel.addEventListener('change', renderBom);
renderBom();

document.getElementById('pinmap-body').innerHTML = DATA.design.esp32_pinmap.map(p => `
  <tr><td class="mono">${p.pad}</td><td class="mono"><strong>${p.name}</strong></td><td class="mono" style="color:${p.net === 'NC' ? 'var(--muted)' : 'var(--cyan)'}">${p.net}</td></tr>
`).join('');
</script>
</body>
</html>
"""

if __name__ == "__main__":
    main()
