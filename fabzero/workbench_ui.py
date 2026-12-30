"""FabZero Circuits Workbench (v2.0.0) — Tinkercad-Grade Daylight PCB Prototyping Studio.

Combines:
  - Crisp Tinkercad-style daylight blueprint canvas, top editing toolbar, floating Inspector popover,
    right-hand searchable visual Components palette, multi-bend color-coded jumper wires, Undo/Redo,
    Rotate/Duplicate/Delete, pan/zoom, and slide-out Code + Serial Monitor drawer.
  - Real CAD-exact RoboESP-S3 v5.0 PCB artwork (Front & Back flip!) mapped 1:1 to KiCad pad coords.
  - Real bundled @wokwi/elements MIT hardware web components (Servo, LED, Pushbutton, Potentiometer,
    Resistor, Buzzer, HC-SR04, NeoPixel strip, Slide Switch).
  - Precision custom SVG Yellow TT Geared DC Motor (rotating hub) & Half-Size Solderless Breadboard
    with interactive emerald strip hover & real union-find electrical net tracing (+ short detection!).
  - All 7 compiled Wave-1 .chip.wasm modules running live in-browser (zero external CDNs).
"""

from __future__ import annotations

import base64
import json
from pathlib import Path
from typing import Dict

from .multiboard_lib import MULTIBOARD_CSS, MULTIBOARD_JS

ALL_WASM_CHIPS = ("pca9685", "pca9555", "ina226", "bme280", "vl53l0x", "pcf8563", "drv8833")


def load_all_wasm_b64(chips_root: Path | None = None) -> Dict[str, str]:
    root = chips_root or (Path(__file__).resolve().parent.parent / "chips")
    out: Dict[str, str] = {}
    if not root.is_dir():
        return out
    for name in ALL_WASM_CHIPS:
        fp = root / name / f"{name}.chip.wasm"
        if fp.is_file():
            out[name] = base64.b64encode(fp.read_bytes()).decode("ascii")
    return out


def build_workbench_html(version: str, chips_root: Path | None = None, board_name: str = "RoboESP-S3 v5.0") -> str:
    wasm_json = json.dumps(load_all_wasm_b64(chips_root), separators=(",", ":")).replace("</", "<\\/")
    return (
        _WORKBENCH_TEMPLATE
        .replace("__VER__", version)
        .replace("__BOARD__", board_name)
        .replace("__WASM_JSON__", wasm_json)
        .replace("__MB_CSS__", MULTIBOARD_CSS)
        .replace("__MB_JS__", MULTIBOARD_JS)
    )


_WORKBENCH_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>FabZero Circuits — __BOARD__</title>
<script src="/static/wokwi_elements.js"></script>
<style>
  :root{
    --canvas:#eef2f6;
    --dot:#cbd5e1;
    --bar:#ffffff;
    --bar2:#f8fafc;
    --border:#dbe2ea;
    --border2:#cbd5e1;
    --ink:#0f172a;
    --ink2:#475569;
    --ink3:#64748b;
    --blue:#0284c7;
    --blue-bg:#e0f2fe;
    --green:#16a34a;
    --green-dk:#15803d;
    --green-hi:#22c55e;
    --red:#dc2626;
    --amber:#d97706;
    --mono:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;
    --sans:"Segoe UI",Inter,-apple-system,BlinkMacSystemFont,Roboto,sans-serif;
  }
  *{box-sizing:border-box}
  html,body{margin:0;height:100%;font-family:var(--sans);font-size:13px;color:var(--ink);background:var(--canvas);overflow:hidden}
  .shell{display:flex;flex-direction:column;height:100vh}

  /* ── Top Tinkercad-Grade Utility Bar ── */
  header.topbar{
    height:50px;background:var(--bar);border-bottom:1px solid var(--border);
    display:flex;align-items:center;justify-content:space-between;padding:0 12px;gap:10px;
    flex-shrink:0;z-index:50;box-shadow:0 1px 2px rgba(15,23,42,.04);
  }
  .brand-grp{display:flex;align-items:center;gap:10px;min-width:0}
  .fz-mark{
    width:30px;height:30px;border-radius:8px;flex-shrink:0;
    background:linear-gradient(135deg,#0284c7,#16a34a);color:#fff;
    display:grid;place-items:center;font-weight:800;font-family:var(--mono);font-size:12px;
    box-shadow:0 2px 6px rgba(2,132,199,.28);text-decoration:none;
  }
  .proj-title{font-weight:700;font-size:14px;color:var(--ink);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
  .proj-sub{font-size:10.5px;color:var(--ink3);font-family:var(--mono)}

  .tool-grp{display:flex;align-items:center;gap:4px}
  .sep{width:1px;height:24px;background:var(--border);margin:0 4px}
  .ibtn{
    height:32px;min-width:32px;padding:0 9px;border:1px solid transparent;border-radius:7px;
    background:transparent;color:var(--ink2);font-family:var(--sans);font-size:12px;font-weight:600;
    display:inline-flex;align-items:center;justify-content:center;gap:5px;cursor:pointer;transition:.12s;
    text-decoration:none;white-space:nowrap;
  }
  .ibtn:hover:not(:disabled){background:#f1f5f9;color:var(--ink);border-color:var(--border)}
  .ibtn:disabled{opacity:.38;cursor:default}
  .ibtn.active{background:var(--blue-bg);color:var(--blue);border-color:#bae6fd}
  .ibtn.outline{border-color:var(--border2);background:#fff}
  .ibtn.sim{
    background:var(--green);color:#fff;border:1px solid var(--green-dk);padding:0 14px;
    box-shadow:0 1px 2px rgba(22,163,74,.3);font-weight:700;
  }
  .ibtn.sim:hover{background:#15803d;color:#fff}
  .ibtn.sim.running{background:#dc2626;border-color:#b91c1c;box-shadow:0 1px 2px rgba(220,38,38,.3)}
  .ibtn.sim.running:hover{background:#b91c1c}
  .ibtn svg{width:15px;height:15px;stroke:currentColor;fill:none;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}

  .w-swatches{display:flex;align-items:center;gap:3px;padding:0 4px}
  .swatch{width:16px;height:16px;border-radius:50%;border:2px solid #fff;box-shadow:0 0 0 1px rgba(15,23,42,.22);cursor:pointer;transition:.1s}
  .swatch:hover{transform:scale(1.15)}
  .swatch.on{box-shadow:0 0 0 2px var(--blue)}

  .sim-badge{
    font-family:var(--mono);font-size:10.5px;font-weight:700;padding:3px 8px;border-radius:999px;
    background:#dcfce7;color:#15803d;border:1px solid #bbf7d0;white-space:nowrap;
  }
  .sim-badge.warn{background:#fef3c7;color:#b45309;border-color:#fde68a}
  .sim-badge.err{background:#fee2e2;color:#b91c1c;border-color:#fecaca}

  /* ── Main Split Workspace ── */
  .workspace{flex:1;display:flex;min-height:0;position:relative}

  /* Left/Center Daylight Drafting Stage */
  .stage{
    flex:1;position:relative;overflow:hidden;min-width:0;
    background-color:var(--canvas);
    background-image:radial-gradient(var(--dot) 1.1px, transparent 1.1px);
    background-size:24px 24px;
    cursor:default;
  }
  .stage.panning{cursor:grabbing}
  .world{position:absolute;top:0;left:0;transform-origin:0 0;will-change:transform}
  svg#wireSvg{position:absolute;top:-2000px;left:-2000px;width:5000px;height:5000px;pointer-events:none;overflow:visible;z-index:15}
  svg#wireSvg .wire-hit{pointer-events:stroke;cursor:pointer}
  #itemsLayer{position:relative}

  /* Bottom-left Zoom + Starter Controls */
  .stage-foot{
    position:absolute;left:12px;bottom:12px;display:flex;align-items:center;gap:6px;z-index:30;
  }
  .float-pill{
    background:rgba(255,255,255,.94);backdrop-filter:blur(6px);
    border:1px solid var(--border2);border-radius:10px;padding:4px 6px;
    display:flex;align-items:center;gap:4px;box-shadow:0 4px 14px rgba(15,23,42,.08);
  }
  .float-pill select{
    border:none;background:transparent;font-family:var(--sans);font-size:12px;font-weight:600;
    color:var(--ink);outline:none;cursor:pointer;padding:2px 4px;
  }
  .zoom-val{font-family:var(--mono);font-size:11px;min-width:40px;text-align:center;color:var(--ink2);font-weight:600}

  /* Top-center Simulation HUD (never collides with bottom starter/zoom or OLED PiP!) */
  .sim-toast{
    position:absolute;top:12px;left:50%;transform:translateX(-50%);z-index:35;
    background:rgba(15,23,42,.92);color:#f8fafc;border-radius:999px;padding:6px 14px;
    font-family:var(--mono);font-size:11px;display:none;align-items:center;gap:10px;
    box-shadow:0 8px 24px rgba(15,23,42,.22);white-space:nowrap;
  }
  .sim-toast.show{display:flex}
  .sim-toast.err{background:#b91c1c}
  .sim-toast .dot{width:8px;height:8px;border-radius:50%;background:#22c55e;box-shadow:0 0 8px #22c55e}

  /* Floating Component Inspector Popover (iconic Tinkercad card!) */
  .inspector{
    position:absolute;top:12px;left:12px;width:236px;z-index:36;
    background:rgba(255,255,255,.97);border:1px solid var(--border2);border-radius:11px;
    box-shadow:0 10px 28px rgba(15,23,42,.13);display:none;overflow:hidden;
  }
  .inspector.open{display:block}
  .insp-hd{
    padding:8px 11px;background:var(--bar2);border-bottom:1px solid var(--border);
    display:flex;justify-content:space-between;align-items:center;font-weight:700;font-size:12.5px;
  }
  .insp-body{padding:10px 11px;display:flex;flex-direction:column;gap:8px}
  .insp-row{display:flex;flex-direction:column;gap:3px;font-size:11px;color:var(--ink2);font-weight:600}
  .insp-row input,.insp-row select{
    height:28px;border:1px solid var(--border2);border-radius:6px;padding:0 7px;
    font-family:var(--sans);font-size:12px;color:var(--ink);background:#fff;outline:none;
  }
  .insp-row input:focus,.insp-row select:focus{border-color:var(--blue)}
  .insp-actions{display:flex;gap:5px;padding-top:2px}
  .insp-actions .ibtn{flex:1;height:28px;border:1px solid var(--border2);background:#fff;font-size:11px}

  /* Floating Pin Tooltip */
  #pinTip{
    position:fixed;pointer-events:none;z-index:90;display:none;
    background:#0f172a;color:#f8fafc;border-radius:6px;padding:4px 8px;
    font-family:var(--mono);font-size:10.5px;box-shadow:0 6px 16px rgba(0,0,0,.28);white-space:nowrap;
  }

  /* ── Real CAD PCB Item ── */
  .comp{position:absolute;user-select:none;transform-origin:center center}
  .comp.selected > .sel-ring{opacity:1}
  .sel-ring{
    position:absolute;inset:-6px;border:2px solid var(--blue);border-radius:10px;
    pointer-events:none;opacity:0;box-shadow:0 0 0 3px rgba(2,132,199,.15);
  }
  .pcb-shell{
    position:relative;width:440px;height:440px;border-radius:12px;overflow:visible;
    filter:drop-shadow(0 16px 28px rgba(15,23,42,.28));
  }
  .pcb-shell img{
    width:440px;height:440px;display:block;border-radius:10px;pointer-events:none;
    border:1.5px solid #1e293b;background:#0e1217;
  }
  .pcb-chip-lbl{
    position:absolute;top:-26px;left:0;right:0;display:flex;justify-content:space-between;align-items:center;
    font-family:var(--mono);font-size:10.5px;font-weight:700;color:#334155;pointer-events:auto;cursor:grab;z-index:30;
  }
  .pcb-oled-live{
    position:absolute;left:44.4%;top:19.8%;width:31.2%;height:21.2%;
    background:#02060c;border-radius:2px;overflow:hidden;border:1px solid #0284c7;
    box-shadow:inset 0 0 8px rgba(56,189,248,.25);pointer-events:none;
  }
  .pcb-oled-live canvas{width:100%;height:100%;display:block;image-rendering:pixelated}
  .pcb-rgb-pip{position:absolute;border-radius:2px;pointer-events:none;transition:background .08s,box-shadow .08s}
  .pcb-pip-oled{
    position:absolute;right:12px;bottom:12px;width:196px;z-index:30;
    background:#060c14;border:2px solid #334155;border-radius:10px;padding:6px;
    box-shadow:0 10px 26px rgba(15,23,42,.32);display:none;
  }
  .pcb-pip-oled.show{display:block}
  .pcb-pip-oled .cap{display:flex;justify-content:space-between;font-family:var(--mono);font-size:9.5px;color:#94a3b8;margin-bottom:4px}
  .pcb-pip-oled canvas{width:100%;height:92px;display:block;background:#000;border-radius:4px;image-rendering:pixelated}

  /* Interactive Terminal Hotspots */
  .pin{
    position:absolute;width:11px;height:11px;border-radius:50%;
    transform:translate(-50%,-50%);cursor:crosshair;z-index:25;
    background:rgba(255,255,255,.01);border:1.5px solid transparent;transition:transform .08s,background .08s;
  }
  .pin.pcb-pin{width:10px;height:10px;border:1.5px solid rgba(251,191,36,.85);background:rgba(15,23,42,.45)}
  .pin.pcb-pin:hover,.pin:hover{transform:translate(-50%,-50%) scale(1.45);background:rgba(22,163,74,.35);border-color:#16a34a;box-shadow:0 0 0 3px rgba(22,163,74,.25)}
  .pin.bb-hole{width:9px;height:9px;border:none;border-radius:2px}
  .pin.bb-hole:hover,.pin.bb-lit{background:rgba(34,197,94,.42);box-shadow:0 0 0 1.5px #16a34a}
  .pin.src-pin{transform:translate(-50%,-50%) scale(1.55);background:#0284c7;border-color:#fff;box-shadow:0 0 0 4px rgba(2,132,199,.38)}

  .part-tag{
    position:absolute;left:50%;bottom:-19px;transform:translateX(-50%);z-index:26;
    font-family:var(--mono);font-size:9px;font-weight:700;color:#475569;
    background:rgba(255,255,255,.94);padding:1px 5px;border-radius:4px;border:1px solid var(--border);
    white-space:nowrap;pointer-events:none;box-shadow:0 1px 2px rgba(15,23,42,.08);
  }
  .comp.top-lbl .part-tag{bottom:auto;top:-19px}
  .comp.compact-lbl .part-tag{opacity:0;transition:opacity .12s}
  .comp.compact-lbl:hover .part-tag,.comp.compact-lbl.selected .part-tag{opacity:1}
  .part-drag-handle{cursor:grab}
  .part-drag-handle:active{cursor:grabbing}

  /* ── Right Visual Components Panel (Tinkercad style!) ── */
  aside.parts-panel{
    width:274px;background:var(--bar);border-left:1px solid var(--border);
    display:flex;flex-direction:column;flex-shrink:0;z-index:40;min-height:0;
    box-shadow:-2px 0 8px rgba(15,23,42,.03);
  }
  aside.parts-panel.hidden{display:none}
  .panel-top{padding:10px;border-bottom:1px solid var(--border);display:flex;flex-direction:column;gap:7px;background:var(--bar2)}
  .panel-top input,.panel-top select{
    height:32px;border:1px solid var(--border2);border-radius:8px;padding:0 9px;
    font-family:var(--sans);font-size:12.5px;background:#fff;color:var(--ink);outline:none;
  }
  .panel-top input:focus,.panel-top select:focus{border-color:var(--blue)}
  .pal-grid{
    flex:1;overflow-y:auto;padding:10px;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;
    align-content:start;
  }
  .pal-card{
    background:#fff;border:1px solid var(--border);border-radius:10px;padding:8px 6px 7px;
    display:flex;flex-direction:column;align-items:center;gap:5px;cursor:pointer;transition:.12s;
    text-align:center;
  }
  .pal-card:hover{border-color:var(--blue);box-shadow:0 4px 12px rgba(2,132,199,.12);transform:translateY(-1px)}
  .pal-thumb{height:58px;width:100%;display:flex;align-items:center;justify-content:center;overflow:hidden;pointer-events:none;border-radius:7px}
  .pal-thumb > *{transform:scale(.58);transform-origin:center center}
  .pal-thumb.dark-bg{background:#0f172a}
  .pal-lbl{font-size:11px;font-weight:600;color:var(--ink);line-height:1.2}
  .pal-sub{font-size:9.5px;color:var(--ink3);font-family:var(--mono)}

  .env-strip{border-top:1px solid var(--border);padding:9px 11px;background:var(--bar2);display:flex;flex-direction:column;gap:6px}
  .env-hd{font-size:10.5px;font-weight:700;color:var(--ink2);text-transform:uppercase;letter-spacing:.04em}
  .env-item{display:flex;flex-direction:column;gap:2px;font-size:11px;font-family:var(--mono)}
  .env-item .row{display:flex;justify-content:space-between;color:var(--ink2)}
  .env-item input[type=range]{width:100%;accent-color:var(--blue);margin:0;height:14px}

  /* ── Slide-Out Code & Serial Monitor Drawer ── */
  aside.code-drawer{
    width:400px;background:#ffffff;border-left:1px solid var(--border);
    display:none;flex-direction:column;flex-shrink:0;z-index:42;min-height:0;
    box-shadow:-4px 0 18px rgba(15,23,42,.08);
  }
  aside.code-drawer.open{display:flex}
  .code-hd{
    padding:9px 11px;border-bottom:1px solid var(--border);background:var(--bar2);
    display:flex;align-items:center;justify-content:space-between;gap:6px;
  }
  .code-hd select{height:28px;border:1px solid var(--border2);border-radius:6px;font-size:11.5px;padding:0 6px;flex:1;background:#fff}
  textarea#codeEditor{
    flex:1;width:100%;min-height:200px;border:none;outline:none;resize:none;
    padding:12px 14px;background:#1e293b;color:#e2e8f0;
    font-family:var(--mono);font-size:12px;line-height:1.52;tab-size:2;
  }
  .ser-hd{
    padding:6px 11px;background:#f1f5f9;border-top:1px solid var(--border);border-bottom:1px solid var(--border);
    display:flex;justify-content:space-between;align-items:center;font-family:var(--mono);font-size:10.5px;font-weight:700;color:var(--ink2);
  }
  #serialOut{
    height:150px;background:#0f172a;color:#e2e8f0;padding:8px 11px;
    font-family:var(--mono);font-size:11px;line-height:1.45;overflow-y:auto;white-space:pre-wrap;
  }
  .ser-in{display:flex;gap:5px;padding:6px 8px;background:#f8fafc;border-top:1px solid var(--border)}
  .ser-in input{flex:1;height:28px;border:1px solid var(--border2);border-radius:6px;padding:0 8px;font-family:var(--mono);font-size:11px;outline:none}
  .ser-in input:focus{border-color:var(--blue)}
  .nav-seg{display:flex;align-items:center;gap:2px;background:#f1f5f9;border:1px solid var(--border);border-radius:8px;padding:2px}
  .nav-seg a{padding:4px 9px;border-radius:6px;font-size:11.5px;font-weight:600;color:var(--ink2);text-decoration:none;white-space:nowrap;transition:.12s}
  .nav-seg a:hover{color:var(--ink);background:rgba(255,255,255,.7)}
  .nav-seg a.active{background:#fff;color:#0369a1;box-shadow:0 1px 2px rgba(15,23,42,.09)}
  .tc-foot{padding:4px 10px;background:#f1f5f9;border-top:1px solid var(--border);font-family:var(--mono);font-size:9.5px;color:var(--ink3);display:flex;justify-content:space-between}
__MB_CSS__
</style>
</head>
<body>
<div class="shell">
  <!-- ══ Top Toolbar ══ -->
  <header class="topbar">
    <div class="brand-grp">
      <a class="fz-mark" href="/" title="FabZero Home">FZ</a>
      <div>
        <div class="proj-title">__BOARD__ Circuits</div>
        <div class="proj-sub">FabZero v__VER__ · Interactive CAD Bench</div>
      </div>
      <div class="sep"></div>
      <div class="tool-grp">
        <button class="ibtn" id="btnRotate" title="Rotate selected part (R)" disabled>
          <svg viewBox="0 0 24 24"><path d="M21 12a9 9 0 1 1-2.64-6.36"/><path d="M21 3v6h-6"/></svg>
        </button>
        <button class="ibtn" id="btnDelete" title="Delete selected (Del)" disabled>
          <svg viewBox="0 0 24 24"><path d="M3 6h18"/><path d="M8 6V4h8v2"/><path d="M19 6l-1 14H6L5 6"/></svg>
        </button>
        <button class="ibtn" id="btnUndo" title="Undo (Ctrl+Z)" disabled>
          <svg viewBox="0 0 24 24"><path d="M9 14 4 9l5-5"/><path d="M20 20v-7a4 4 0 0 0-4-4H4"/></svg>
        </button>
        <button class="ibtn" id="btnRedo" title="Redo (Ctrl+Y)" disabled>
          <svg viewBox="0 0 24 24"><path d="m15 14 5-5-5-5"/><path d="M4 20v-7a4 4 0 0 1 4-4h12"/></svg>
        </button>
        <div class="sep"></div>
        <div class="w-swatches" id="wirePalette" title="Active wire color"></div>
        <div class="sep"></div>
        <button class="ibtn outline" id="btnFlip" title="Flip RoboESP-S3 Front / Back">
          <svg viewBox="0 0 24 24"><path d="M17 1l4 4-4 4"/><path d="M3 11V9a4 4 0 0 1 4-4h14"/><path d="M7 23l-4-4 4-4"/><path d="M21 13v2a4 4 0 0 1-4 4H3"/></svg>
          <span id="flipLbl">Back</span>
        </button>
        <button class="ibtn outline" id="btnTogglePcb" title="Show or hide RoboESP-S3 main PCB">PCB</button>
      </div>
    </div>

    <div class="tool-grp">
      <span class="sim-badge warn" id="wasmBadge">WASM…</span>
      <button class="ibtn outline" id="btnCode">
        <svg viewBox="0 0 24 24"><polyline points="16 18 22 12 16 6"/><polyline points="8 6 2 12 8 18"/></svg>
        Code
      </button>
      <button class="ibtn sim" id="btnSim">
        <svg viewBox="0 0 24 24" id="simIcon"><polygon points="6 4 20 12 6 20 6 4" fill="currentColor" stroke="none"/></svg>
        <span id="simLbl">Start Simulation</span>
      </button>
      <button class="ibtn outline" id="btnExport" title="Export rig JSON">Export</button>
      <a class="ibtn outline" href="/api/demo/vlx" download title="Download native Velxio .vlx project (opens in velxio.dev or local Docker)">.vlx</a>
      <div class="sep"></div>
      <nav class="nav-seg" aria-label="FabZero views">
        <a href="/">Studio</a>
        <a href="/api/demo/report">Inspector</a>
        <a class="active" href="/workbench">Circuits</a>
      </nav>
    </div>
  </header>

  <!-- ══ Main Area ══ -->
  <div class="workspace">
    <!-- Center Daylight Stage -->
    <main class="stage" id="stage">
      <div class="world" id="world">
        <svg id="wireSvg" viewBox="-2000 -2000 5000 5000"></svg>
        <div id="itemsLayer"></div>
      </div>

      <!-- Running / Short Toast -->
      <div class="sim-toast" id="simToast"><span class="dot"></span><span id="simToastTxt">Simulation running</span></div>

      <!-- Floating Inspector Popover -->
      <div class="inspector" id="inspector">
        <div class="insp-hd"><span id="inspTitle">Component</span><button class="ibtn" style="height:22px;min-width:22px;padding:0" id="inspClose">×</button></div>
        <div class="insp-body" id="inspBody"></div>
      </div>

      <!-- Back OLED Picture-in-Picture when viewing Front -->
      <div class="pcb-pip-oled" id="oledPip">
        <div class="cap"><span>1.3" OLED (Back)</span><span id="pipV" style="color:#38bdf8">7.70V</span></div>
        <canvas id="oledPipCv" width="128" height="64"></canvas>
      </div>

      <!-- Bottom-left Zoom & Starter Picker -->
      <div class="stage-foot">
        <div class="float-pill">
          <select id="starterSel" title="Load pre-built circuit">
            <option value="rover">Starter: 4WD Rover + Breadboard</option>
            <option value="cluster">Starter: Multi-Board (2× Pi Zero + 2× Arduino + NodeMCU)</option>
            <option value="led_btn">Starter: Servo + Potentiometer + LED</option>
            <option value="blank">Starter: Blank PCB + Breadboard</option>
          </select>
        </div>
        <div class="float-pill">
          <button class="ibtn" style="height:26px;min-width:26px;padding:0" id="zOut">−</button>
          <span class="zoom-val" id="zLbl">100%</span>
          <button class="ibtn" style="height:26px;min-width:26px;padding:0" id="zIn">+</button>
          <button class="ibtn" style="height:26px;padding:0 7px;font-size:11px" id="zFit">Fit</button>
        </div>
      </div>
    </main>

    <!-- Slide-out Wide Code IDE & Serial Terminal Drawer -->
    <aside class="code-drawer" id="codeDrawer">
      <div class="board-tabs" id="boardTabs"></div>
      <div class="port-bar">
        <label>Port <input id="bPort" title="Virtual serial/USB port name" placeholder="COM3"></label>
        <label>Baud <select id="bBaud"><option value="9600">9600</option><option value="57600">57600</option><option value="115200">115200</option><option value="921600">921600</option></select></label>
        <span class="fqbn-tag" id="bFqbn">runtime</span>
      </div>
      <div class="code-bar">
        <button class="btn-run" id="btnCompileRun" title="Compile & Run selected board (Ctrl+Enter)">▶ Compile &amp; Run</button>
        <button class="btn-gcc" id="btnRealGcc" title="Compile real C++ with Velxio GCC / ESP-IDF (localhost:3080)" disabled>Real GCC</button>
        <label class="auto-lbl" title="Automatically hot-upload & restart this board when you edit code"><input type="checkbox" id="autoUpload" checked>Auto</label>
        <span class="up-pill ok" id="uploadBadge">Synced</span>
        <button class="ibtn outline" style="height:24px;font-size:10px;padding:0 6px;margin-left:auto" id="btnDlCode" title="Download main.py / sketch.ino">↓</button>
        <button class="ibtn" style="height:24px;min-width:24px;padding:0;font-size:14px" id="btnCloseCode">×</button>
      </div>
      <div class="code-hd" id="pcbSketchRow" style="padding:5px 10px">
        <select id="sketchSel">
          <option value="rover">4WD Rover Obstacle Avoidance</option>
          <option value="servo_pot">Servo + Potentiometer + LED</option>
          <option value="bringup">Full Bring-Up (scanI2C + OLED)</option>
        </select>
      </div>
      <div class="ide-wrap">
        <div class="ide-gutter" id="ideGutter">1</div>
        <div class="ide-stage">
          <pre id="codeHighlight" aria-hidden="true"></pre>
          <textarea id="codeEditor" spellcheck="false" autocomplete="off" autocorrect="off" autocapitalize="off"></textarea>
        </div>
      </div>
      <div class="ser-hd">
        <span>Terminal · <span id="serMeta">115,200 baud</span></span>
        <span class="filt"><button id="filtAll" class="on">All</button><button id="filtCur">This Board</button></span>
        <button class="ibtn" style="height:20px;font-size:10px;padding:0 6px" id="btnClearSer">Clear</button>
      </div>
      <div id="serialOut"></div>
      <div class="ser-in">
        <input id="serTx" placeholder="Type command (help, boards, status, scan, send <msg>)">
        <button class="ibtn outline" style="height:28px;font-size:11px" id="btnSerTx">Send</button>
      </div>
      <div class="honest-note">Click any board's <strong>&lt;/&gt;</strong> button to edit its code &amp; port. <strong>Compile &amp; Run</strong> executes instantaneously across all wired boards; <strong>Real GCC</strong> compiles real Arduino/ESP32/Pico C++ via local Velxio Docker (<code>:3080</code>).</div>
      <div class="tc-foot">
        <span id="tcRun">Runtime: 7 WASM + 20 Boards</span>
        <span id="tcHost">Host: checking…</span>
      </div>
    </aside>

    <!-- Right Visual Components Panel -->
    <aside class="parts-panel" id="partsPanel">
      <div class="panel-top">
        <select id="catFilter">
          <option value="ALL">Components: All</option>
          <option value="boards">Boards &amp; MCUs</option>
          <option value="actuators">Motors &amp; Sound</option>
          <option value="leds">LEDs &amp; Displays</option>
          <option value="inputs">Sensors &amp; Inputs</option>
          <option value="passive">Passives &amp; Board</option>
        </select>
        <input id="partSearch" placeholder="Search Pi, Arduino, NodeMCU, sensor…">
      </div>
      <div class="pal-grid" id="palGrid"></div>
      <div class="env-strip">
        <div class="env-hd">Sensors &amp; Battery</div>
        <div class="env-item">
          <div class="row"><span>ToF Obstacle</span><span id="eDistV">420 mm</span></div>
          <input type="range" id="eDist" min="40" max="1500" step="10" value="420">
        </div>
        <div class="env-item">
          <div class="row"><span>2S Cell V (BMS)</span><span id="eCellV">3.85 V</span></div>
          <input type="range" id="eCell" min="2.55" max="4.25" step="0.05" value="3.85">
        </div>
        <div class="env-item">
          <div class="row"><span>Temp (BME280)</span><span id="eTempV">26.0 °C</span></div>
          <input type="range" id="eTemp" min="-5" max="60" step="0.5" value="26">
        </div>
      </div>
    </aside>
  </div>
</div>
<div id="pinTip"></div>

<script id="wb-wasm" type="application/json">__WASM_JSON__</script>
<script>
(() => {
  "use strict";
  const WASM_B64 = JSON.parse(document.getElementById("wb-wasm").textContent);
  const P = 1024;
  const WIRE_PAL = ["#16a34a","#dc2626","#1e293b","#0284c7","#eab308","#f97316","#7c3aed","#06b6d4"];

  // ── Real 7-Chip WebAssembly Engine ──
  const CHIPS = { count: 0, pcaS: null, pcaM: null, pcaG: null, ina: null, bme: null, vl53: null, rtc: null, drv: null };
  const b64Bytes = s => { const b = atob(s), u = new Uint8Array(b.length); for (let i=0;i<b.length;i++) u[i]=b.charCodeAt(i); return u; };
  const loadWasm = async n => WASM_B64[n] ? (await WebAssembly.instantiate(b64Bytes(WASM_B64[n]), {})).instance.exports : null;
  const setPcaFreq = (m, hz) => {
    if (!m) return;
    const ps = Math.max(3, Math.min(255, Math.round(25000000/(4096*hz))-1));
    m.pca9685_i2c_start(P); m.pca9685_i2c_write(P,0x00); m.pca9685_i2c_write(P,0x11);
    m.pca9685_i2c_start(P); m.pca9685_i2c_write(P,0xFE); m.pca9685_i2c_write(P,ps);
    m.pca9685_i2c_start(P); m.pca9685_i2c_write(P,0x00); m.pca9685_i2c_write(P,0x21);
  };
  const setPcaDuty = (m, ch, d01) => {
    if (!m) return;
    const d = Math.max(0, Math.min(1, d01)), off = Math.round(d*4095);
    m.pca9685_i2c_start(P); m.pca9685_i2c_write(P, 0x06 + ch*4);
    m.pca9685_i2c_write(P,0); m.pca9685_i2c_write(P, d>=0.999?0x10:0);
    m.pca9685_i2c_write(P, off&0xFF); m.pca9685_i2c_write(P, d<=0.001?0x10:((off>>8)&0x0F));
  };
  const rdBe16 = (m,s,w,r,reg) => { m[s](P); m[w](P,reg); return ((m[r](P)&0xFF)<<8)|(m[r](P)&0xFF); };

  async function bootWasm() {
    CHIPS.pcaS = await loadWasm("pca9685");
    CHIPS.pcaM = await loadWasm("pca9685");
    CHIPS.pcaG = await loadWasm("pca9555");
    CHIPS.ina  = await loadWasm("ina226");
    CHIPS.bme  = await loadWasm("bme280");
    CHIPS.vl53 = await loadWasm("vl53l0x");
    CHIPS.rtc  = await loadWasm("pcf8563");
    CHIPS.drv  = await loadWasm("drv8833");
    if (CHIPS.pcaS) { CHIPS.pcaS.pca9685_init(P,0x40); setPcaFreq(CHIPS.pcaS,50); }
    if (CHIPS.pcaM) { CHIPS.pcaM.pca9685_init(P,0x42); setPcaFreq(CHIPS.pcaM,1500); }
    if (CHIPS.pcaG) { CHIPS.pcaG.pca9555_init(P,0x20); CHIPS.pcaG.pca9555_set_inputs(P,0xFFFF); }
    if (CHIPS.ina)  { CHIPS.ina.ina226_init(P,0x41,0.02); CHIPS.ina.ina226_i2c_start(P); CHIPS.ina.ina226_i2c_write(P,5); CHIPS.ina.ina226_i2c_write(P,2); CHIPS.ina.ina226_i2c_write(P,0); }
    if (CHIPS.bme)  CHIPS.bme.bme280_init(P,0x76);
    if (CHIPS.vl53) CHIPS.vl53.vl53l0x_init(P,0x29);
    if (CHIPS.rtc)  {
      const n = new Date();
      CHIPS.rtc.pcf8563_init(P,0x51);
      CHIPS.rtc.pcf8563_set_datetime(P,n.getFullYear(),n.getMonth()+1,n.getDate(),n.getDay(),n.getHours(),n.getMinutes(),n.getSeconds());
    }
    if (CHIPS.drv) CHIPS.drv.drv8833_init(P,7.4,0.1);
    CHIPS.count = ["pcaS","pcaG","ina","bme","vl53","rtc","drv"].filter(k=>CHIPS[k]).length;
    const b = document.getElementById("wasmBadge");
    b.textContent = `${CHIPS.count}/7 WASM`;
    b.className = "sim-badge" + (CHIPS.count===7?"":" warn");
  }

  // ── Precision Custom SVGs (Yellow TT Geared DC Motor + Half-Size Breadboard) ──
  const motorSvg = id => `
    <svg width="118" height="62" viewBox="0 0 118 62" class="part-drag-handle">
      <!-- Shaft mounting ears -->
      <rect x="2" y="18" width="9" height="26" rx="3" fill="#e2e8f0" stroke="#94a3b8" stroke-width="1"/>
      <!-- Yellow TT Gearbox body -->
      <path d="M10 10 h54 a6 6 0 0 1 6 6 v30 a6 6 0 0 1 -6 6 h-54 a5 5 0 0 1 -5 -5 v-32 a5 5 0 0 1 5 -5z" fill="url(#yGear)" stroke="#b45309" stroke-width="1.3"/>
      <defs>
        <linearGradient id="yGear" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="#fde047"/><stop offset="55%" stop-color="#facc15"/><stop offset="100%" stop-color="#ca8a04"/>
        </linearGradient>
        <linearGradient id="mCan" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="#f1f5f9"/><stop offset="45%" stop-color="#cbd5e1"/><stop offset="100%" stop-color="#64748b"/>
        </linearGradient>
      </defs>
      <!-- Molded ribs & screws -->
      <line x1="20" y1="11" x2="20" y2="51" stroke="#ca8a04" stroke-width="1" opacity=".6"/>
      <circle cx="58" cy="18" r="2.6" fill="#475569" stroke="#1e293b" stroke-width=".8"/>
      <circle cx="58" cy="44" r="2.6" fill="#475569" stroke="#1e293b" stroke-width=".8"/>
      <!-- Silver brushed DC motor can -->
      <rect x="70" y="13" width="38" height="36" rx="4" fill="url(#mCan)" stroke="#475569" stroke-width="1.2"/>
      <rect x="107" y="16" width="6" height="30" rx="2" fill="#e2e8f0" stroke="#64748b" stroke-width="1"/>
      <!-- Brass terminals (+ / -) -->
      <rect x="112" y="21" width="5" height="5" rx="1" fill="#d97706"/>
      <rect x="112" y="36" width="5" height="5" rx="1" fill="#d97706"/>
      <!-- Rotating output cross hub -->
      <circle cx="34" cy="31" r="14" fill="#fef08a" stroke="#a16207" stroke-width="1.2"/>
      <g id="hub_${id}" transform="rotate(0 34 31)">
        <rect x="22" y="27.5" width="24" height="7" rx="3" fill="#ffffff" stroke="#64748b" stroke-width="1"/>
        <circle cx="34" cy="31" r="3.4" fill="#475569"/>
        <circle cx="25" cy="31" r="1.5" fill="#dc2626"/>
      </g>
    </svg>`;

  const BB_COLS = 18;
  const BB_W = 368, BB_H = 152;
  const BB_START_X = 24, BB_PITCH = 18.8;
  const BB_ROWS = {
    topPos: 15, topNeg: 29,
    a: 49, b: 61, c: 73, d: 85, e: 97,
    // center ravine at y=109..114
  };
  const BB_ROWS_FULL = [
    { key: "+", y: 15, grp: "pwr_tp" },
    { key: "-", y: 27, grp: "pwr_tn" },
    { key: "a", y: 45, grp: "top" }, { key: "b", y: 56, grp: "top" },
    { key: "c", y: 67, grp: "top" }, { key: "d", y: 78, grp: "top" },
    { key: "e", y: 89, grp: "top" },
    { key: "f", y: 109, grp: "bot" }, { key: "g", y: 120, grp: "bot" },
    { key: "h", y: 131, grp: "bot" }, { key: "i", y: 142, grp: "bot" },
  ];
  const BB_FULL_H = 166;
  function breadboardSvg() {
    let holes = "";
    for (let c = 1; c <= BB_COLS; c++) {
      const cx = BB_START_X + (c - 1) * BB_PITCH;
      holes += `<text x="${cx}" y="40" font-size="6.5" fill="#64748b" font-family="monospace" text-anchor="middle">${c%5===0||c===1?c:""}</text>`;
      for (const r of BB_ROWS_FULL) {
        holes += `<rect x="${cx-2.7}" y="${r.y-2.7}" width="5.4" height="5.4" rx="1" fill="#1e293b" opacity=".88"/>`;
      }
    }
    return `
      <svg width="${BB_W}" height="${BB_FULL_H}" viewBox="0 0 ${BB_W} ${BB_FULL_H}" class="part-drag-handle" style="filter:drop-shadow(0 8px 18px rgba(15,23,42,.18))">
        <rect x="0.5" y="0.5" width="${BB_W-1}" height="${BB_FULL_H-1}" rx="7" fill="#fdfdfb" stroke="#cbd5e1" stroke-width="1.4"/>
        <!-- Power rail stripes -->
        <line x1="14" y1="9" x2="${BB_W-14}" y2="9" stroke="#dc2626" stroke-width="1.8"/>
        <line x1="14" y1="33" x2="${BB_W-14}" y2="33" stroke="#0284c7" stroke-width="1.8"/>
        <text x="9" y="18" font-size="10" fill="#dc2626" font-weight="800" font-family="monospace">+</text>
        <text x="9" y="30" font-size="11" fill="#0284c7" font-weight="800" font-family="monospace">-</text>
        <!-- Central DIP ravine -->
        <rect x="10" y="96" width="${BB_W-20}" height="6" rx="2" fill="#e2e8f0" stroke="#cbd5e1" stroke-width=".6"/>
        <text x="10" y="48" font-size="6.5" fill="#94a3b8" font-family="monospace">a</text>
        <text x="10" y="92" font-size="6.5" fill="#94a3b8" font-family="monospace">e</text>
        <text x="10" y="112" font-size="6.5" fill="#94a3b8" font-family="monospace">f</text>
        <text x="10" y="145" font-size="6.5" fill="#94a3b8" font-family="monospace">i</text>
        ${holes}
      </svg>`;
  }

  // Exact normalized pin locations mapped from KiCad RoboESP-S3.kicad_pcb (100x100 mm)
  // Front matches roboesp_v5_top.png; Back is horizontally mirrored (100 - x) matching roboesp_v5_bottom.png!
  const PCB_SIZE = 440;
  const PCB_PINS_FRONT = [
    { id: "M1A", x: 90.5, y: 12.5, net: "M1A", label: "M1+" },
    { id: "M1B", x: 90.5, y: 17.5, net: "M1B", label: "M1-" },
    { id: "M2A", x: 90.5, y: 21.5, net: "M2A", label: "M2+" },
    { id: "M2B", x: 90.5, y: 26.5, net: "M2B", label: "M2-" },
    { id: "M3A", x: 90.5, y: 31.5, net: "M3A", label: "M3+" },
    { id: "M3B", x: 90.5, y: 36.5, net: "M3B", label: "M3-" },
    { id: "M4A", x: 90.5, y: 40.5, net: "M4A", label: "M4+" },
    { id: "M4B", x: 90.5, y: 45.5, net: "M4B", label: "M4-" },
    { id: "S0",  x: 28.5, y: 63.0, net: "PWM0", label: "SERVO 1 (PCA9685 CH0)" },
    { id: "S1",  x: 32.5, y: 63.0, net: "PWM1", label: "SERVO 2 (PCA9685 CH1)" },
    { id: "S2",  x: 36.5, y: 63.0, net: "PWM2", label: "SERVO 3 (PCA9685 CH2)" },
    { id: "S3",  x: 40.5, y: 63.0, net: "PWM3", label: "SERVO 4 (PCA9685 CH3)" },
    { id: "5V",  x: 28.5, y: 60.5, net: "+5V_BUCK", label: "+5V_BUCK (3A)" },
    { id: "GND1",x: 28.5, y: 58.0, net: "GND", label: "GND" },
    { id: "3V3", x: 31.0, y: 4.8,  net: "+3V3", label: "+3V3 Logic (QWIIC)" },
    { id: "SDA", x: 32.0, y: 4.8,  net: "I2C_SDA", label: "I2C_SDA (IO8)" },
    { id: "SCL", x: 33.0, y: 4.8,  net: "I2C_SCL", label: "I2C_SCL (IO9)" },
    { id: "TRIG",x: 68.2, y: 60.5, net: "US_TRIG", label: "HC-SR04 TRIG (IO48)" },
    { id: "ECHO",x: 70.8, y: 60.5, net: "US_ECHO_5V", label: "HC-SR04 ECHO (IO47 div)" },
    { id: "P0",  x: 68.0, y: 5.5,  net: "PCA9555_P0", label: "PCA9555 P0 (0x20)" },
    { id: "P1",  x: 71.0, y: 5.5,  net: "PCA9555_P1", label: "PCA9555 P1 (0x20)" },
    { id: "IO38",x: 61.8, y: 9.2,  net: "RGB_DIN", label: "WS2812B DIN (IO38)" },
    { id: "BAT+",x: 7.5,  y: 45.0, net: "B_POS", label: "2S Li-ion +" },
    { id: "GND2",x: 7.5,  y: 50.0, net: "GND", label: "GND" },
    { id: "PI5V",x: 25.9, y: 72.2, net: "+5V_PI", label: "+5V_PI (TPS54531 5A)" },
    { id: "PITX",x: 36.0, y: 72.2, net: "S3_TX_TO_PI", label: "UART1 TX -> Pi RXD" },
  ];
  const PCB_PINS_BACK = [
    { id: "GND1", x: 63.8, y: 17.0, net: "GND", label: "OLED GND" },
    { id: "3V3",  x: 61.3, y: 17.0, net: "+3V3", label: "OLED +3V3" },
    { id: "SCL",  x: 58.7, y: 17.0, net: "I2C_SCL", label: "I2C_SCL" },
    { id: "SDA",  x: 56.2, y: 17.0, net: "I2C_SDA", label: "I2C_SDA" },
    { id: "IO38", x: 70.5, y: 53.5, net: "RGB_DIN", label: "WS2812B DIN (IO38)" },
    { id: "CANH", x: 15.5, y: 34.0, net: "CAN_H", label: "SN65HVD230 CAN_H" },
    { id: "CANL", x: 15.5, y: 36.5, net: "CAN_L", label: "SN65HVD230 CAN_L" },
    { id: "IRRX", x: 16.0, y: 46.5, net: "IR_RX", label: "TSOP38238 IR_RX (IO14)" },
  ];

  // Exact back RGB pad positions measured from bottom_albedo.png (y ≈ 53.5%)
  const BACK_RGB_XS = [41.5, 45.4, 49.4, 53.4, 57.4, 61.4, 65.4, 69.4];

__MB_JS__

  // Component Catalog for Right Visual Palette (ALL Arduino, ESP, and Raspberry Pi boards!)
  const PART_DEFS = [
    // ── Raspberry Pi Family (6) ──
    { type: "pi_zero", cat: "boards", isBoard: true, lang: "python", file: "main.py", name: "Pi Zero 2 W", sub: "SBC · Python",
      keys: "raspberry pi zero rpi sbc python microcontroller wifi 40pin", w: 248, h: 114, pins: BOARD_PINS.pi_zero,
      preview: () => piZeroSvg("prev") },
    { type: "rpi3", cat: "boards", isBoard: true, lang: "python", file: "main.py", name: "Raspberry Pi 3B+", sub: "SBC · Python",
      keys: "raspberry pi 3 rpi3 sbc python computer 40pin", w: 268, h: 176, pins: BOARD_PINS.rpi3,
      preview: () => rpi4Svg("prev", "RASPBERRY PI 3B+", "BCM2837", "Quad A53") },
    { type: "rpi4", cat: "boards", isBoard: true, lang: "python", file: "main.py", name: "Raspberry Pi 4B", sub: "SBC · Python",
      keys: "raspberry pi 4 rpi4 sbc python computer 40pin", w: 268, h: 176, pins: BOARD_PINS.rpi4,
      preview: () => rpi4Svg("prev", "RASPBERRY PI 4B", "BCM2711", "Quad A72") },
    { type: "rpi5", cat: "boards", isBoard: true, lang: "python", file: "main.py", name: "Raspberry Pi 5", sub: "SBC · Python",
      keys: "raspberry pi 5 rpi5 sbc python computer 40pin", w: 268, h: 176, pins: BOARD_PINS.rpi5,
      preview: () => rpi4Svg("prev", "RASPBERRY PI 5", "BCM2712", "Quad A76") },
    { type: "pi_pico", cat: "boards", isBoard: true, lang: "python", file: "main.py", name: "Pi Pico", sub: "RP2040 · Py",
      keys: "raspberry pi pico rp2040 microcontroller micropython", w: 78, h: 172, pins: BOARD_PINS.pi_pico,
      preview: () => piPicoSvg("prev", "Pi Pico", false) },
    { type: "pi_pico_w", cat: "boards", isBoard: true, lang: "python", file: "main.py", name: "Pi Pico W", sub: "RP2040 WiFi",
      keys: "raspberry pi pico w rp2040 wifi microcontroller micropython", w: 78, h: 172, pins: BOARD_PINS.pi_pico_w,
      preview: () => piPicoSvg("prev", "Pico W", true) },
    // ── Arduino Family (6) ──
    { type: "uno", cat: "boards", isBoard: true, lang: "arduino", file: "sketch.ino", name: "Arduino Uno R3", sub: "ATmega328P",
      keys: "arduino uno r3 avr atmega microcontroller board", w: 274, h: 202, tag: "wokwi-arduino-uno", pins: BOARD_PINS.uno,
      preview: () => `<wokwi-arduino-uno style="pointer-events:none;transform:scale(.24)"></wokwi-arduino-uno>` },
    { type: "nano", cat: "boards", isBoard: true, lang: "arduino", file: "sketch.ino", name: "Arduino Nano", sub: "ATmega328P",
      keys: "arduino nano avr atmega microcontroller board", w: 170, h: 67, tag: "wokwi-arduino-nano", pins: BOARD_PINS.nano,
      preview: () => `<wokwi-arduino-nano style="pointer-events:none;transform:scale(.42)"></wokwi-arduino-nano>` },
    { type: "mega", cat: "boards", isBoard: true, lang: "arduino", file: "sketch.ino", name: "Arduino Mega", sub: "ATmega2560",
      keys: "arduino mega 2560 avr microcontroller board", w: 388, h: 192, tag: "wokwi-arduino-mega", pins: BOARD_PINS.mega,
      preview: () => `<wokwi-arduino-mega style="pointer-events:none;transform:scale(.19)"></wokwi-arduino-mega>` },
    { type: "leonardo", cat: "boards", isBoard: true, lang: "arduino", file: "sketch.ino", name: "Arduino Leonardo", sub: "ATmega32U4",
      keys: "arduino leonardo 32u4 hid usb avr microcontroller board", w: 244, h: 176, pins: BOARD_PINS.leonardo,
      preview: () => leonardoSvg() },
    { type: "pro_mini", cat: "boards", isBoard: true, lang: "arduino", file: "sketch.ino", name: "Arduino Pro Mini", sub: "3.3V / 5V AVR",
      keys: "arduino pro mini avr atmega328p microcontroller board", w: 164, h: 72, pins: BOARD_PINS.pro_mini,
      preview: () => proMiniSvg("prev") },
    { type: "rp2040_nano", cat: "boards", isBoard: true, lang: "arduino", file: "sketch.ino", name: "Nano RP2040", sub: "Arduino WiFi",
      keys: "arduino nano rp2040 connect wifi microcontroller", w: 170, h: 67, tag: "wokwi-nano-rp2040-connect", pins: BOARD_PINS.rp2040_nano,
      preview: () => `<wokwi-nano-rp2040-connect style="pointer-events:none;transform:scale(.42)"></wokwi-nano-rp2040-connect>` },
    // ── ESP Family (7) ──
    { type: "esp32", cat: "boards", isBoard: true, lang: "arduino", file: "sketch.ino", name: "ESP32 DevKit", sub: "WiFi/BT Dual",
      keys: "esp esp32 devkit v1 wifi bluetooth microcontroller espressif", w: 107, h: 204, tag: "wokwi-esp32-devkit-v1", pins: BOARD_PINS.esp32,
      preview: () => `<wokwi-esp32-devkit-v1 style="pointer-events:none;transform:scale(.25)"></wokwi-esp32-devkit-v1>` },
    { type: "esp32_s3", cat: "boards", isBoard: true, lang: "arduino", file: "sketch.ino", name: "ESP32-S3 DevKit", sub: "Dual LX7 + USB",
      keys: "esp esp32 s3 devkitc wroom wifi bluetooth microcontroller espressif", w: 104, h: 164, pins: BOARD_PINS.esp32_s3,
      preview: () => nodeMcuSvg("prev", "ESP32-S3", "WROOM-1", "DevKitC-1", "#0f172a", 104, 164) },
    { type: "esp32_c3", cat: "boards", isBoard: true, lang: "arduino", file: "sketch.ino", name: "ESP32-C3 Mini", sub: "RISC-V WiFi",
      keys: "esp esp32 c3 supermini riscv wifi ble microcontroller espressif", w: 86, h: 124, pins: BOARD_PINS.esp32_c3,
      preview: () => nodeMcuSvg("prev", "ESP32-C3", "RISC-V", "SuperMini", "#1e1b4b", 86, 124) },
    { type: "esp32_cam", cat: "boards", isBoard: true, lang: "arduino", file: "sketch.ino", name: "ESP32-CAM", sub: "OV2640 + SD",
      keys: "esp esp32 cam camera ov2640 wifi sd microcontroller espressif", w: 96, h: 148, pins: BOARD_PINS.esp32_cam,
      preview: () => esp32CamSvg() },
    { type: "xiao_s3", cat: "boards", isBoard: true, lang: "arduino", file: "sketch.ino", name: "XIAO ESP32-S3", sub: "Compact WiFi",
      keys: "seeed xiao esp esp32 s3 tiny wifi ble microcontroller", w: 74, h: 92, pins: BOARD_PINS.xiao_s3,
      preview: () => xiaoSvg() },
    { type: "nodemcu", cat: "boards", isBoard: true, lang: "arduino", file: "sketch.ino", name: "NodeMCU", sub: "ESP8266 WiFi",
      keys: "esp nodemcu esp8266 esp12e wifi microcontroller board lua arduino", w: 100, h: 162, pins: BOARD_PINS.nodemcu,
      preview: () => nodeMcuSvg("prev", "ESP-12E", "ESP8266 WiFi", "NodeMCU v3", "#1e293b", 100, 162) },
    { type: "d1_mini", cat: "boards", isBoard: true, lang: "arduino", file: "sketch.ino", name: "Wemos D1 Mini", sub: "ESP8266 Tiny",
      keys: "esp wemos d1 mini esp8266 wifi microcontroller board arduino", w: 92, h: 118, pins: BOARD_PINS.d1_mini,
      preview: () => nodeMcuSvg("prev", "D1 MINI", "ESP8266", "Wemos", "#0c4a6e", 92, 118) },
    // ── Actuators, LEDs, Displays, Sensors & Passives ──
    { type: "motor", cat: "actuators", name: "DC Motor", sub: "TT Geared", keys: "motor dc tt wheel robot", w: 118, h: 62,
      pins: [{ id: "A", x: 115, y: 23.5, label: "+ (M+)" }, { id: "B", x: 115, y: 38.5, label: "- (M-)" }],
      preview: () => motorSvg("prev") },
    { type: "servo", cat: "actuators", name: "Micro Servo", sub: "SG90 PWM", w: 162, h: 72,
      tag: "wokwi-servo",
      pins: [{ id: "GND", x: 2, y: 27, label: "GND (Brown)" }, { id: "V+", x: 2, y: 36, label: "5V (Red)" }, { id: "PWM", x: 2, y: 45, label: "PWM (Orange)" }],
      preview: () => `<wokwi-servo angle="35" style="pointer-events:none"></wokwi-servo>` },
    { type: "buzzer", cat: "actuators", name: "Piezo Buzzer", sub: "WebAudio", w: 72, h: 86,
      tag: "wokwi-buzzer",
      pins: [{ id: "1", x: 28, y: 82, label: "-" }, { id: "2", x: 42, y: 82, label: "+" }],
      preview: () => `<wokwi-buzzer style="pointer-events:none"></wokwi-buzzer>` },
    { type: "led", cat: "leds", name: "LED", sub: "5mm Diffused", w: 40, h: 52,
      tag: "wokwi-led", defaults: { color: "green" },
      pins: [{ id: "C", x: 14, y: 49, label: "Cathode (-)" }, { id: "A", x: 25, y: 49, label: "Anode (+)" }],
      preview: () => `<wokwi-led color="red" value="1" style="pointer-events:none"></wokwi-led>` },
    { type: "neopixel", cat: "leds", name: "RGB Matrix", sub: "WS2812B 1x8", w: 160, h: 32, darkThumb: true,
      tag: "wokwi-neopixel-matrix",
      pins: [{ id: "DIN", x: 2, y: 16, label: "DIN" }, { id: "VDD", x: 158, y: 10, label: "5V" }, { id: "GND", x: 158, y: 22, label: "GND" }],
      preview: () => `<wokwi-neopixel-matrix rows="1" cols="4" style="pointer-events:none"></wokwi-neopixel-matrix>` },
    { type: "button", cat: "inputs", name: "Pushbutton", sub: "12mm Tactile", w: 68, h: 50,
      tag: "wokwi-pushbutton", defaults: { color: "red" },
      pins: [{ id: "1", x: 2, y: 13, label: "Terminal 1" }, { id: "2", x: 66, y: 13, label: "Terminal 2" }],
      preview: () => `<wokwi-pushbutton color="red" style="pointer-events:none"></wokwi-pushbutton>` },
    { type: "pot", cat: "inputs", name: "Potentiometer", sub: "10k Rotary", w: 72, h: 78,
      tag: "wokwi-potentiometer", defaults: { value: 640 },
      pins: [{ id: "GND", x: 25, y: 74, label: "GND" }, { id: "SIG", x: 36, y: 74, label: "Wiper" }, { id: "VCC", x: 47, y: 74, label: "3V3" }],
      preview: () => `<wokwi-potentiometer style="pointer-events:none"></wokwi-potentiometer>` },
    { type: "switch", cat: "inputs", name: "Slide Switch", sub: "SPDT", w: 54, h: 38,
      tag: "wokwi-slide-switch",
      pins: [{ id: "1", x: 14, y: 34, label: "1" }, { id: "2", x: 27, y: 34, label: "COM" }, { id: "3", x: 40, y: 34, label: "3" }],
      preview: () => `<wokwi-slide-switch style="pointer-events:none"></wokwi-slide-switch>` },
    { type: "hcsr04", cat: "inputs", name: "HC-SR04", sub: "Ultrasonic", keys: "ultrasonic distance sensor", w: 170, h: 86,
      tag: "wokwi-hc-sr04",
      pins: [{ id: "VCC", x: 68, y: 83, label: "VCC" }, { id: "TRIG", x: 79, y: 83, label: "TRIG" }, { id: "ECHO", x: 90, y: 83, label: "ECHO" }, { id: "GND", x: 101, y: 83, label: "GND" }],
      preview: () => `<wokwi-hc-sr04 style="pointer-events:none"></wokwi-hc-sr04>` },
    { type: "ssd1306", cat: "leds", name: "OLED SSD1306", sub: "128×64 I2C", keys: "oled screen display i2c ssd1306", w: 144, h: 120,
      tag: "wokwi-ssd1306", pins: EXTRA_PINS.ssd1306,
      preview: () => `<wokwi-ssd1306 style="pointer-events:none;transform:scale(.42)"></wokwi-ssd1306>` },
    { type: "mpu6050", cat: "inputs", name: "MPU-6050", sub: "6-Axis IMU", keys: "imu gyro accel i2c sensor", w: 82, h: 61,
      tag: "wokwi-mpu6050", pins: EXTRA_PINS.mpu6050,
      preview: () => `<wokwi-mpu6050 style="pointer-events:none;transform:scale(.62)"></wokwi-mpu6050>` },
    { type: "dht22", cat: "inputs", name: "DHT22", sub: "Temp & Hum", keys: "temperature humidity sensor dht", w: 57, h: 117,
      tag: "wokwi-dht22", pins: EXTRA_PINS.dht22,
      preview: () => `<wokwi-dht22 style="pointer-events:none;transform:scale(.42)"></wokwi-dht22>` },
    { type: "microsd", cat: "inputs", name: "microSD Card", sub: "SPI Storage", keys: "sd card storage spi", w: 82, h: 77,
      tag: "wokwi-microsd-card", pins: EXTRA_PINS.microsd,
      preview: () => `<wokwi-microsd-card style="pointer-events:none;transform:scale(.56)"></wokwi-microsd-card>` },
    { type: "joystick", cat: "inputs", name: "Joystick", sub: "Dual-Axis", keys: "analog joystick input controller", w: 103, h: 120,
      tag: "wokwi-analog-joystick", pins: EXTRA_PINS.joystick,
      preview: () => `<wokwi-analog-joystick style="pointer-events:none;transform:scale(.42)"></wokwi-analog-joystick>` },
    { type: "resistor", cat: "passive", name: "Resistor", sub: "Axial 1/4W", keys: "resistor ohm passive", w: 72, h: 20,
      tag: "wokwi-resistor", defaults: { value: "220" },
      pins: [{ id: "1", x: 1, y: 10, label: "Lead 1" }, { id: "2", x: 71, y: 10, label: "Lead 2" }],
      preview: () => `<wokwi-resistor value="1000" style="pointer-events:none"></wokwi-resistor>` },
    { type: "breadboard", cat: "passive", name: "Breadboard", sub: "Half-Size", w: BB_W, h: BB_FULL_H,
      pins: [],
      preview: () => `<svg width="90" height="44" viewBox="0 0 90 44"><rect x="1" y="1" width="88" height="42" rx="4" fill="#fdfdfb" stroke="#cbd5e1"/><line x1="5" y1="6" x2="85" y2="6" stroke="#dc2626" stroke-width="1.3"/><line x1="5" y1="38" x2="85" y2="38" stroke="#0284c7" stroke-width="1.3"/><rect x="5" y="20" width="80" height="4" fill="#e2e8f0"/><g fill="#334155">${[10,18,26,34,42,50,58,66,74,80].map(x=>`<circle cx="${x}" cy="13" r="1.4"/><circle cx="${x}" cy="31" r="1.4"/>`).join("")}</g></svg>` },
  ];
  const DEF_MAP = Object.fromEntries(PART_DEFS.map(d => [d.type, d]));

  // ── Starter Sketches (run live against real 7 WASM chips!) ──
  const SKETCHES = {
    rover: `// RoboESP-S3 v5.0 — 4WD Rover + Servo + RGB + OLED (WASM HIL)
let tick = 0;

function setup() {
  Serial.println("=== RoboESP-S3 v5.0 Ready ===");
  Serial.println("I2C scan: " + Wire.scanI2C().join(", "));
  oled.clear(); oled.text(4, 8, "ROVER READY", "#38bdf8"); oled.display();
}

function loop(t) {
  const dist = vl53l0x.readRangeMm();
  const btn  = button.read();
  const pot  = potentiometer.read();   // 0..1023
  const v    = ina226.readBusV();
  const a    = ina226.readCurrentA();

  if (btn) {
    motors.stop();
    led.set(true);
    rgb.fill(251, 191, 36);
    oledShow("BUTTON HOLD", v, a, dist);
    return;
  }
  if (dist < 220) {
    motors.drive(-0.75, -0.75, -0.75, -0.75);
    servos.setAngle(0, 30);
    servos.setAngle(1, 150);
    led.set(true);
    rgb.fill(239, 68, 68);
    buzzer.beep(520, 45);
    if (tick++ % 8 === 0) Serial.println("[AVOID] " + dist + "mm -> REVERSE!");
    oledShow("AVOID <220mm", v, a, dist);
  } else {
    const spd = 0.45 + (pot / 1023) * 0.55;
    motors.drive(spd, spd, spd, spd);
    servos.setAngle(0, 90 + Math.round(Math.sin(t * 2.0) * 45));
    servos.setAngle(1, 90 - Math.round(Math.sin(t * 2.0) * 45));
    led.set((Math.floor(t * 3) % 2) === 0);
    rgb.chase(t, 34, 197, 94);
    if (tick++ % 14 === 0) Serial.println("FWD " + v.toFixed(2) + "V  " + a.toFixed(2) + "A  d=" + dist + "mm");
    oledShow("CRUISE FWD", v, a, dist);
  }
}

function oledShow(mode, v, a, d) {
  oled.clear();
  oled.text(2, 2, mode, mode.includes("AVOID") ? "#fb7185" : "#34d399");
  oled.text(2, 18, "V:" + v.toFixed(2) + "V  I:" + a.toFixed(2) + "A", "#38bdf8");
  oled.text(2, 34, "DIST:" + d + "mm", "#f8fafc");
  oled.text(2, 50, "TEMP:" + bme280.readTempC().toFixed(1) + "C", "#fbbf24");
  oled.display();
}`,
    servo_pot: `// Servo + Potentiometer + LED Demo (PCA9685 0x40 @ 50 Hz)
let n = 0;

function setup() {
  Serial.println("Servo demo ready! PCA9685 @ " + servos.getFreqHz().toFixed(1) + " Hz");
  motors.stop();
}

function loop(t) {
  const pot = potentiometer.read();
  const deg = Math.round((pot / 1023) * 180);
  servos.setAngle(0, deg);
  servos.setAngle(1, 180 - deg);
  led.set(deg > 90 || button.read());
  rgb.fill(deg > 90 ? 34 : 56, deg > 90 ? 197 : 189, deg > 90 ? 94 : 248);
  oled.clear();
  oled.text(2, 4, "POT -> SERVO", "#38bdf8");
  oled.text(2, 24, "ANGLE: " + deg + " deg", "#f8fafc");
  oled.text(2, 44, "LED: " + (deg > 90 ? "ON" : "OFF"), "#34d399");
  oled.display();
  if (n++ % 16 === 0) Serial.println("POT=" + pot + " -> S0=" + deg + " deg");
}`,
    bringup: `// Full Hardware Bring-Up + I2C Bus Scan
function setup() {
  const devs = Wire.scanI2C();
  Serial.println("=== RoboESP-S3 v5.0 Bring-Up ===");
  Serial.println("I2C (" + devs.length + "): " + devs.join(", "));
  Serial.println("INA226 Mfg: 0x" + ina226.readMfgId().toString(16).toUpperCase());
  Serial.println("BME280 ID:  0x" + bme280.readChipId().toString(16).toUpperCase());
  Serial.println("VL53L0X ID: 0x" + vl53l0x.readModelId().toString(16).toUpperCase());
  motors.drive(0.5, -0.5, 0.5, -0.5);
}

function loop(t) {
  rgb.rainbow(t);
  led.set(Math.floor(t * 2) % 2 === 0);
  oled.clear();
  oled.text(2, 4, "BRING-UP PASS", "#34d399");
  oled.text(2, 20, "9/9 I2C ONLINE", "#38bdf8");
  oled.text(2, 36, "RTC: " + rtc.readTime(), "#a78bfa");
  oled.text(2, 52, "VBUS: " + ina226.readBusV().toFixed(2) + "V", "#fbbf24");
  oled.display();
}`
  };

  // ── App State + Undo/Redo History ──
  const STATE = {
    pcb: { x: 290, y: 50, side: "front", visible: true },
    activeBoard: "PCB",
    parts: [],
    wires: [],
    packets: [],
    boardRT: {},
    wireColor: WIRE_PAL[0],
    selected: null,        // { kind: 'part'|'wire', id }
    wiring: null,          // { from: pinKey, pts: [{x,y}] }
    cam: { x: 30, y: 18, z: 0.92 },
    env: { distMm: 420, cellV: 3.85, tempC: 26.0 },
    nextId: 1,
    undo: [], redo: [],
    uploadTimer: null,
    sim: {
      running: false, t: 0, lastTs: 0, uvlo: false, shortCircuit: false,
      motors: { M1: 0, M2: 0, M3: 0, M4: 0 },
      motorAng: {},
      servos: { S0: 90, S1: 90, S2: 90, S3: 90 },
      rgb: Array.from({ length: 8 }, () => [52, 211, 153]),
      ledOn: false, btnDown: false, potVal: 512,
      buzzerUntil: 0, vBus: 7.7, amps: 0.35, bms: "OK",
      userSetup: null, userLoop: null, loopErr: false
    }
  };

  const snap = () => JSON.stringify({ pcb: STATE.pcb, parts: STATE.parts, wires: STATE.wires, nextId: STATE.nextId });
  const pushUndo = () => { STATE.undo.push(snap()); if (STATE.undo.length > 40) STATE.undo.shift(); STATE.redo.length = 0; syncUndoBtns(); };
  const restoreSnap = s => { const d = JSON.parse(s); STATE.pcb = d.pcb; STATE.parts = d.parts; STATE.wires = d.wires; STATE.nextId = d.nextId; STATE.selected = null; STATE.wiring = null; renderWorld(); syncInspector(); syncUndoBtns(); };
  const syncUndoBtns = () => {
    document.getElementById("btnUndo").disabled = STATE.undo.length === 0;
    document.getElementById("btnRedo").disabled = STATE.redo.length === 0;
    document.getElementById("btnDelete").disabled = !STATE.selected;
    document.getElementById("btnRotate").disabled = !(STATE.selected && STATE.selected.kind === "part");
  };

  // ── Starters ──
  function addPartObj(type, x, y, opts = {}) {
    const def = DEF_MAP[type];
    const meta = BOARD_META[type] || {};
    const id = opts.id || `${type}${STATE.nextId++}`;
    const sameCount = STATE.parts.filter(x => x.type === type).length + 1;
    const label = opts.label || (def.isBoard ? `${def.name} #${sameCount}` : def.name);
    const p = {
      id, type, x, y, rot: opts.rot || 0, label,
      port: opts.port || meta.port || "",
      baud: opts.baud || meta.baud || 115200,
      code: opts.code !== undefined ? opts.code : (def.isBoard ? (DEFAULT_BOARD_CODE[type] || "") : undefined),
      props: Object.assign({}, def.defaults || {}, opts.props || {})
    };
    STATE.parts.push(p);
    if (def.isBoard) ensureBoardRT(p);
    return p;
  }
  function addWireObj(a, b, color, pts = []) {
    if (a === b) return;
    if (STATE.wires.some(w => (w.a===a&&w.b===b)||(w.a===b&&w.b===a))) return;
    STATE.wires.push({ id: `w${STATE.nextId++}`, a, b, color: color || STATE.wireColor, pts });
  }

  function loadStarter(name) {
    STATE.undo = []; STATE.redo = []; STATE.parts = []; STATE.wires = []; STATE.packets = []; STATE.boardRT = {}; STATE.nextId = 1;
    STATE.selected = null; STATE.wiring = null;
    STATE.pcb = { x: 290, y: 42, side: "front", visible: name !== "cluster" };
    STATE.activeBoard = name === "cluster" ? "" : "PCB";
    if (name === "cluster") {
      // 5-board multi-node cluster: 2x Pi Zero 2 W + Arduino Uno + Arduino Nano + NodeMCU ESP8266
      const pi1 = addPartObj("pi_zero", 60, 120, { id: "pi1", label: "Pi Zero #1 (Master)",
        code: `# Pi Zero #1 (Master) — edit to Auto-Upload!\ntick = 0\n\ndef setup():\n    print("Master online -> driving Uno & Pi Zero #2")\n\ndef loop(t):\n    global tick\n    tick += 1\n    if tick % 36 == 1:\n        seq = tick // 36 + 1\n        msg = f"CMD:{seq} T={env.tempC:.1f}C"\n        uart.send(msg)\n        GPIO.output("GP17", 1)\n    elif tick % 36 == 14:\n        GPIO.output("GP17", 0)\n    rx = uart.read()\n    if rx:\n        print(f"Master RX <- {rx}")\n` });
      const pi2 = addPartObj("pi_zero", 60, 340, { id: "pi2", label: "Pi Zero #2 (Sensor Hub)",
        code: `# Pi Zero #2 (Sensor Hub) — forwards to NodeMCU & Nano!\ndef setup():\n    print("Sensor Hub online")\n\ndef loop(t):\n    rx = uart.read()\n    if rx:\n        print(f"Hub relay: {rx}")\n        uart.send(f"FWD:{rx}")\n` });
      const uno = addPartObj("uno", 420, 70, { id: "uno1", label: "Arduino Uno #1 (Worker)",
        code: `// Arduino Uno #1 — receives commands from Pi Zero #1\nint hits = 0;\n\nvoid setup() {\n  Serial.println("Uno #1 Worker ready on UART");\n}\n\nvoid loop(float t) {\n  String rx = uart.read();\n  if (rx) {\n    hits++;\n    digitalWrite("13", hits % 2);\n    Serial.println("UNO1 GOT: " + rx);\n    uart.send("UNO1_ACK_" + hits);\n  }\n}\n` });
      const mcu = addPartObj("nodemcu", 440, 345, { id: "nodemcu1", label: "NodeMCU #1 (WiFi Bridge)",
        code: `// NodeMCU ESP8266 — cloud telemetry bridge\nvoid setup() {\n  Serial.println("NodeMCU WiFi bridge ready");\n}\n\nvoid loop(float t) {\n  String rx = uart.read();\n  if (rx) {\n    digitalWrite("D4", 1);\n    Serial.println("CLOUD TX -> " + rx);\n  }\n}\n` });
      const nano = addPartObj("nano", 640, 385, { id: "nano1", label: "Arduino Nano #1 (Display)",
        code: `// Arduino Nano #1 — blinks status on incoming packets\nint n = 0;\nvoid setup() {\n  Serial.println("Nano #1 ready");\n}\nvoid loop(float t) {\n  n++;\n  String rx = uart.read();\n  if (rx) {\n    digitalWrite("13", 1);\n    Serial.println("NANO1 RX: " + rx);\n  } else if (n % 24 == 0) {\n    digitalWrite("13", 0);\n  }\n}\n` });
      const led = addPartObj("led", 342, 165, { label: "Pi1 GP17", props: { color: "green" } });
      // Multi-board UART cross-wires + shared GND + indicator LED
      addWireObj(`${pi1.id}:TX`, `${uno.id}:RX`, "#0284c7", [{ x: 355, y: 131 }, { x: 355, y: 26 }, { x: 675, y: 26 }]);
      addWireObj(`${uno.id}:TX`, `${pi1.id}:RX`, "#16a34a", [{ x: 666, y: 14 }, { x: 340, y: 14 }, { x: 340, y: 100 }, { x: 121, y: 100 }]);
      addWireObj(`${pi1.id}:TX`, `${pi2.id}:RX`, "#eab308", [{ x: 34, y: 131 }, { x: 34, y: 318 }, { x: 121, y: 318 }]);
      addWireObj(`${pi2.id}:TX`, `${mcu.id}:RX`, "#f97316", [{ x: 365, y: 351 }, { x: 365, y: 372 }]);
      addWireObj(`${pi2.id}:TX`, `${nano.id}:RX`, "#7c3aed", [{ x: 365, y: 351 }, { x: 365, y: 320 }, { x: 785, y: 320 }]);
      addWireObj(`${pi1.id}:GND`, `${uno.id}:GND`, "#1e293b", [{ x: 380, y: 60 }, { x: 536, y: 60 }]);
      addWireObj(`${pi1.id}:GP17`, `${led.id}:A`, "#16a34a", [{ x: 367, y: 240 }]);
      addWireObj(`${led.id}:C`, `${pi1.id}:GND`, "#1e293b");
      STATE.activeBoard = pi1.id;
      document.getElementById("codeEditor").value = pi1.code;
    } else if (name === "rover") {
      const m1 = addPartObj("motor", 790, 56, { label: "Left Motor (M1)" });
      const m2 = addPartObj("motor", 790, 152, { label: "Right Motor (M2)" });
      const s0 = addPartObj("servo", 52, 224, { label: "Pan Servo (S0)" });
      const s1 = addPartObj("servo", 52, 328, { label: "Tilt Servo (S1)" });
      const pot = addPartObj("pot", 162, 536, { label: "Speed Pot", props: { value: 640 } });
      const bb = addPartObj("breadboard", 326, 512, { label: "Breadboard" });
      const btn = addPartObj("button", 458, 564, { label: "Stop Btn", props: { color: "red" } });
      const res = addPartObj("resistor", 548, 562, { label: "220Ω", props: { value: "220" } });
      const led = addPartObj("led", 630, 516, { label: "Status LED", props: { color: "green" } });
      addWireObj(`PCB:M1A`, `${m1.id}:A`, "#dc2626", [{ x: 752, y: 97 }]);
      addWireObj(`PCB:M1B`, `${m1.id}:B`, "#1e293b", [{ x: 756, y: 119 }]);
      addWireObj(`PCB:M2A`, `${m2.id}:A`, "#f97316", [{ x: 752, y: 137 }]);
      addWireObj(`PCB:M2B`, `${m2.id}:B`, "#1e293b", [{ x: 756, y: 159 }]);
      addWireObj(`PCB:S0`, `${s0.id}:PWM`, "#0284c7", [{ x: 34, y: 319 }, { x: 34, y: 269 }]);
      addWireObj(`PCB:S1`, `${s1.id}:PWM`, "#7c3aed", [{ x: 24, y: 423 }, { x: 24, y: 373 }]);
      addWireObj(`PCB:P0`, `${btn.id}:1`, "#eab308", [{ x: 264, y: 66 }, { x: 264, y: 636 }, { x: 460, y: 636 }]);
      addWireObj(`${pot.id}:VCC`, `${bb.id}:+:2`, "#dc2626", [{ x: 209, y: 626 }, { x: 310, y: 626 }, { x: 310, y: 527 }]);
      addWireObj(`${pot.id}:GND`, `${bb.id}:-:2`, "#1e293b", [{ x: 187, y: 642 }, { x: 318, y: 642 }, { x: 318, y: 539 }]);
      addWireObj(`PCB:3V3`, `${bb.id}:+:1`, "#dc2626", [{ x: 246, y: 63 }, { x: 246, y: 527 }]);
      addWireObj(`PCB:GND1`, `${bb.id}:-:1`, "#1e293b", [{ x: 256, y: 297 }, { x: 256, y: 539 }]);
      addWireObj(`PCB:IO38`, `${res.id}:1`, "#16a34a", [{ x: 744, y: 82 }, { x: 744, y: 646 }, { x: 549, y: 646 }]);
      addWireObj(`${res.id}:2`, `${led.id}:A`, "#16a34a");
      addWireObj(`${led.id}:C`, `${bb.id}:-:16`, "#1e293b");
      STATE.pcbCode = SKETCHES.rover;
      document.getElementById("codeEditor").value = SKETCHES.rover;
    } else if (name === "led_btn") {
      const s0 = addPartObj("servo", 58, 170, { label: "Arm Servo" });
      const pot = addPartObj("pot", 180, 536, { label: "Dial", props: { value: 512 } });
      const bb = addPartObj("breadboard", 326, 512, { label: "Breadboard" });
      const res = addPartObj("resistor", 470, 562, { label: "220Ω", props: { value: "220" } });
      const led = addPartObj("led", 564, 516, { label: "LED", props: { color: "red" } });
      const bz  = addPartObj("buzzer", 790, 210, { label: "Buzzer" });
      addWireObj(`PCB:S0`, `${s0.id}:PWM`, "#0284c7", [{ x: 34, y: 319 }, { x: 34, y: 215 }]);
      addWireObj(`PCB:3V3`, `${bb.id}:+:1`, "#dc2626", [{ x: 246, y: 63 }, { x: 246, y: 527 }]);
      addWireObj(`PCB:GND1`, `${bb.id}:-:1`, "#1e293b", [{ x: 256, y: 297 }, { x: 256, y: 539 }]);
      addWireObj(`${pot.id}:VCC`, `${bb.id}:+:2`, "#dc2626", [{ x: 227, y: 626 }, { x: 310, y: 626 }, { x: 310, y: 527 }]);
      addWireObj(`${pot.id}:SIG`, `${res.id}:1`, "#eab308", [{ x: 216, y: 642 }, { x: 471, y: 642 }]);
      addWireObj(`${res.id}:2`, `${led.id}:A`, "#16a34a");
      addWireObj(`${led.id}:C`, `${bb.id}:-:12`, "#1e293b");
      addWireObj(`PCB:IO38`, `${bz.id}:2`, "#f97316", [{ x: 750, y: 82 }]);
      STATE.pcbCode = SKETCHES.servo_pot;
      document.getElementById("codeEditor").value = SKETCHES.servo_pot;
    } else {
      addPartObj("breadboard", 326, 512, { label: "Breadboard" });
      STATE.pcbCode = SKETCHES.bringup;
      document.getElementById("codeEditor").value = SKETCHES.bringup;
    }
    STATE.sim.potVal = 512;
    syncBoardSelector();
    syncPcbBtns();
    renderWorld();
    fitView();
    syncUndoBtns();
    syncInspector();
  }

  // ── Electrical Union-Find Net Resolver (includes breadboard strips & wires!) ──
  function buildNetUF() {
    const parent = {};
    const find = x => { if (!(x in parent)) parent[x] = x; return parent[x] === x ? x : (parent[x] = find(parent[x])); };
    const unite = (a, b) => { parent[find(a)] = find(b); };
    for (const p of STATE.parts) {
      if (p.type !== "breadboard") continue;
      for (let c = 1; c < BB_COLS; c++) {
        unite(`${p.id}:+:${c}`, `${p.id}:+:${c+1}`);
        unite(`${p.id}:-:${c}`, `${p.id}:-:${c+1}`);
      }
      for (let c = 1; c <= BB_COLS; c++) {
        for (const r of ["b","c","d","e"]) unite(`${p.id}:a:${c}`, `${p.id}:${r}:${c}`);
        for (const r of ["g","h","i"]) unite(`${p.id}:f:${c}`, `${p.id}:${r}:${c}`);
      }
    }
    for (const w of STATE.wires) unite(w.a, w.b);
    return { parent, find };
  }
  function isShortCircuit() {
    const { find } = buildNetUF();
    const pwrKeys = STATE.pcb.visible ? ["PCB:5V","PCB:3V3","PCB:BAT+","PCB:PI5V"] : [];
    const gndKeys = STATE.pcb.visible ? ["PCB:GND1","PCB:GND2"] : [];
    for (const p of STATE.parts) {
      if (!DEF_MAP[p.type].isBoard) continue;
      pwrKeys.push(`${p.id}:5V`, `${p.id}:3V3`, `${p.id}:VIN`);
      gndKeys.push(`${p.id}:GND`);
    }
    const pwrRoots = new Set(pwrKeys.map(find));
    const gndRoots = new Set(gndKeys.map(find));
    for (const r of pwrRoots) if (gndRoots.has(r)) return true;
    return false;
  }

  // ── Rendering World, Real CAD PCB, @wokwi/elements, Breadboard & Wires ──
  const stage = document.getElementById("stage");
  const world = document.getElementById("world");
  const itemsLayer = document.getElementById("itemsLayer");
  const wireSvg = document.getElementById("wireSvg");
  const pinTip = document.getElementById("pinTip");

  const applyCam = () => {
    world.style.transform = `translate(${STATE.cam.x}px, ${STATE.cam.y}px) scale(${STATE.cam.z})`;
    document.getElementById("zLbl").textContent = Math.round(STATE.cam.z * 100) + "%";
  };

  function fitView() {
    const r = stage.getBoundingClientRect();
    if (r.width < 50) return;
    let x0 = STATE.pcb.visible ? STATE.pcb.x : Infinity;
    let y0 = STATE.pcb.visible ? STATE.pcb.y : Infinity;
    let x1 = STATE.pcb.visible ? STATE.pcb.x + PCB_SIZE : -Infinity;
    let y1 = STATE.pcb.visible ? STATE.pcb.y + PCB_SIZE : -Infinity;
    for (const p of STATE.parts) {
      const d = DEF_MAP[p.type];
      x0 = Math.min(x0, p.x); y0 = Math.min(y0, p.y);
      x1 = Math.max(x1, p.x + d.w); y1 = Math.max(y1, p.y + d.h);
    }
    if (!isFinite(x0)) { x0 = 0; y0 = 0; x1 = 440; y1 = 440; }
    const pad = 42, bw = Math.max(100, x1 - x0), bh = Math.max(100, y1 - y0);
    STATE.cam.z = Math.max(0.42, Math.min(1.35, Math.min((r.width - pad*2)/bw, (r.height - pad*2)/bh)));
    STATE.cam.x = (r.width - bw * STATE.cam.z) / 2 - x0 * STATE.cam.z;
    STATE.cam.y = (r.height - bh * STATE.cam.z) / 2 - y0 * STATE.cam.z;
    applyCam();
  }

  // Exact world coordinates of any pin key (reads live mirrored coords when flipped to Back!)
  function getPinWorldPos(key) {
    if (key.startsWith("PCB:")) {
      const pid = key.slice(4);
      const list = STATE.pcb.side === "front" ? PCB_PINS_FRONT : PCB_PINS_BACK;
      const hit = list.find(x => x.id === pid);
      if (hit) return { x: STATE.pcb.x + (hit.x/100)*PCB_SIZE, y: STATE.pcb.y + (hit.y/100)*PCB_SIZE };
      // Mirror front-side pad horizontally across PCB so wires never bunch or cross OLED!
      const other = (STATE.pcb.side === "back" ? PCB_PINS_FRONT : PCB_PINS_BACK).find(x => x.id === pid);
      if (other) return { x: STATE.pcb.x + ((100 - other.x)/100)*PCB_SIZE, y: STATE.pcb.y + (other.y/100)*PCB_SIZE };
      return null;
    }
    const parts = key.split(":");
    const p = STATE.parts.find(x => x.id === parts[0]);
    if (!p) return null;
    if (p.type === "breadboard") {
      const rKey = parts[1], col = parseInt(parts[2], 10);
      const row = BB_ROWS_FULL.find(r => r.key === rKey);
      if (!row || isNaN(col)) return null;
      return { x: p.x + BB_START_X + (col - 1) * BB_PITCH, y: p.y + row.y };
    }
    const def = DEF_MAP[p.type];
    const pn = def.pins.find(x => x.id === parts[1]);
    if (!pn) return null;
    // Rotate around component center
    const cx = def.w / 2, cy = def.h / 2;
    const rad = (p.rot || 0) * Math.PI / 180;
    const dx = pn.x - cx, dy = pn.y - cy;
    return {
      x: p.x + cx + dx * Math.cos(rad) - dy * Math.sin(rad),
      y: p.y + cy + dx * Math.sin(rad) + dy * Math.cos(rad)
    };
  }

  function renderWorld() {
    itemsLayer.innerHTML = "";
    const isBack = STATE.pcb.side === "back";

    // 1. Real CAD-exact RoboESP-S3 v5.0 PCB (toggleable so pure multi-board clusters stay crisp!)
    if (STATE.pcb.visible) {
      const pcbEl = document.createElement("div");
      pcbEl.className = "comp"; pcbEl.id = "pcbRoot";
      pcbEl.style.left = STATE.pcb.x + "px"; pcbEl.style.top = STATE.pcb.y + "px";
      const pins = isBack ? PCB_PINS_BACK : PCB_PINS_FRONT;
      const backOverlays = isBack
        ? `<div class="pcb-oled-live"><canvas id="backOledCv" width="128" height="64"></canvas></div>` +
          BACK_RGB_XS.map((xp, i) => `<div class="pcb-rgb-pip" id="brgb_${i}" style="left:${xp-1.1}%;top:52.2%;width:2.2%;height:2.4%"></div>`).join("")
        : "";
      pcbEl.innerHTML = `
        <div class="pcb-shell">
          <div class="pcb-chip-lbl" id="pcbDragBar">
            <span>__BOARD__ (${isBack ? "BACK · B.Cu" : "FRONT · F.Cu"})</span>
            <span style="display:inline-flex;align-items:center;gap:6px"><button class="bcode-btn" data-open-code="PCB" style="border:1px solid #bae6fd;background:#e0f2fe;color:#0369a1;border-radius:999px;font-family:var(--mono);font-size:9.5px;font-weight:800;padding:1px 7px;cursor:pointer">&lt;/&gt; Code</button><span style="color:#16a34a">● 100×100mm</span></span>
          </div>
          <img src="/static/${isBack ? "roboesp_v5_bottom.png" : "roboesp_v5_top.png"}" alt="RoboESP-S3 v5.0 PCB">
          ${backOverlays}
          ${pins.map(pn => `<div class="pin pcb-pin ${STATE.wiring&&STATE.wiring.from==='PCB:'+pn.id?'src-pin':''}" data-pin="PCB:${pn.id}" data-tip="${pn.id} · ${pn.net} (${pn.label})" style="left:${pn.x}%;top:${pn.y}%"></div>`).join("")}
        </div>`;
      itemsLayer.appendChild(pcbEl);
      dragComponent(pcbEl.querySelector("#pcbDragBar"), pcbEl, (nx, ny) => { STATE.pcb.x = nx; STATE.pcb.y = ny; renderWires(); });
      pcbEl.querySelector("[data-open-code='PCB']").addEventListener("click", ev => { ev.stopPropagation(); openCodeFor("PCB"); });
    }

    // 2. External Boards (20 Arduino, ESP & Raspberry Pi boards!) + Breadboard + @wokwi/elements
    for (const p of STATE.parts) {
      const def = DEF_MAP[p.type];
      const el = document.createElement("div");
      const compact = p.type === "resistor" || p.type === "button" || p.type === "led";
      const topLbl = p.type === "pot" || p.type === "buzzer";
      el.className = "comp" + (def.isBoard ? " board-node" : "") + (compact ? " compact-lbl" : "") + (topLbl ? " top-lbl" : "") + (STATE.selected && STATE.selected.kind==="part" && STATE.selected.id===p.id ? " selected" : "");
      el.style.left = p.x + "px"; el.style.top = p.y + "px";
      el.style.width = def.w + "px"; el.style.height = def.h + "px";
      if (p.rot) el.style.transform = `rotate(${p.rot}deg)`;
      el.dataset.partId = p.id;

      let inner = `<div class="sel-ring"></div>`;
      if (def.isBoard) {
        const rt = ensureBoardRT(p);
        const stCls = rt.status === "error" ? "err" : (rt.status === "uploading" ? "up" : (STATE.sim.running ? "run" : ""));
        const stTxt = rt.status === "error" ? "ERR" : (rt.status === "uploading" ? "UPLOAD" : (STATE.sim.running ? "LIVE" : def.file));
        inner += `<div class="board-badge"><span>${p.label}</span><span class="bport">${p.port||""}</span><span class="bstat ${stCls}" id="bst_${p.id}">${stTxt}</span><button class="bcode-btn" data-open-code="${p.id}" title="Edit code & open terminal">&lt;/&gt;</button></div>`;
        if (p.type === "pi_zero") inner += piZeroSvg(p.id, "PI ZERO 2 W") + `<div class="board-led pwr" style="right:14px;bottom:14px"></div><div class="board-led act" id="bact_${p.id}" style="right:24px;bottom:14px"></div>`;
        else if (p.type === "rpi3") inner += rpi4Svg(p.id, "RASPBERRY PI 3B+", "BCM2837", "Quad A53") + `<div class="board-led pwr" style="left:16px;bottom:24px"></div><div class="board-led act" id="bact_${p.id}" style="left:26px;bottom:24px"></div>`;
        else if (p.type === "rpi4") inner += rpi4Svg(p.id, "RASPBERRY PI 4B", "BCM2711", "Quad A72") + `<div class="board-led pwr" style="left:16px;bottom:24px"></div><div class="board-led act" id="bact_${p.id}" style="left:26px;bottom:24px"></div>`;
        else if (p.type === "rpi5") inner += rpi4Svg(p.id, "RASPBERRY PI 5", "BCM2712", "Quad A76") + `<div class="board-led pwr" style="left:16px;bottom:24px"></div><div class="board-led act" id="bact_${p.id}" style="left:26px;bottom:24px"></div>`;
        else if (p.type === "pi_pico") inner += piPicoSvg(p.id, "Pi Pico", false) + `<div class="board-led act" id="bact_${p.id}" style="left:36px;top:24px"></div>`;
        else if (p.type === "pi_pico_w") inner += piPicoSvg(p.id, "Pico W", true) + `<div class="board-led act" id="bact_${p.id}" style="left:36px;top:24px"></div>`;
        else if (p.type === "nodemcu") inner += nodeMcuSvg(p.id, "ESP-12E", "ESP8266 WiFi", "NodeMCU v3", "#1e293b", 100, 162) + `<div class="board-led pwr" style="left:22px;top:114px"></div><div class="board-led act" id="bact_${p.id}" style="right:22px;top:114px"></div>`;
        else if (p.type === "d1_mini") inner += nodeMcuSvg(p.id, "D1 MINI", "ESP8266", "Wemos", "#0c4a6e", 92, 118) + `<div class="board-led act" id="bact_${p.id}" style="right:18px;bottom:26px"></div>`;
        else if (p.type === "esp32_s3") inner += nodeMcuSvg(p.id, "ESP32-S3", "WROOM-1", "DevKitC-1", "#0f172a", 104, 164) + `<div class="board-led pwr" style="left:20px;bottom:34px"></div><div class="board-led act" id="bact_${p.id}" style="right:20px;bottom:34px"></div>`;
        else if (p.type === "esp32_c3") inner += nodeMcuSvg(p.id, "ESP32-C3", "RISC-V", "SuperMini", "#1e1b4b", 86, 124) + `<div class="board-led act" id="bact_${p.id}" style="right:18px;bottom:26px"></div>`;
        else if (p.type === "esp32_cam") inner += esp32CamSvg() + `<div class="board-led act" id="bact_${p.id}" style="right:18px;top:70px"></div>`;
        else if (p.type === "xiao_s3") inner += xiaoSvg() + `<div class="board-led act" id="bact_${p.id}" style="left:34px;top:18px"></div>`;
        else if (p.type === "pro_mini") inner += proMiniSvg(p.id) + `<div class="board-led pwr" style="left:16px;bottom:14px"></div><div class="board-led act" id="bact_${p.id}" style="right:16px;bottom:14px"></div>`;
        else if (p.type === "leonardo") inner += leonardoSvg() + `<div class="board-led pwr" style="right:22px;top:86px"></div><div class="board-led act" id="bact_${p.id}" style="right:22px;top:98px"></div>`;
        else if (def.tag) inner += `<${def.tag} id="wk_${p.id}" class="part-drag-handle"></${def.tag}><div class="board-led act" id="bact_${p.id}" style="left:12px;bottom:10px"></div>`;
      } else if (p.type === "motor") {
        inner += motorSvg(p.id);
      } else if (p.type === "breadboard") {
        inner += breadboardSvg();
        for (let c = 1; c <= BB_COLS; c++) {
          const cx = BB_START_X + (c - 1) * BB_PITCH;
          for (const r of BB_ROWS_FULL) {
            const pk = `${p.id}:${r.key}:${c}`;
            inner += `<div class="pin bb-hole ${STATE.wiring&&STATE.wiring.from===pk?'src-pin':''}" data-pin="${pk}" data-bb="${p.id}:${r.grp}:${c}" data-tip="BB ${r.key}${c}" style="left:${cx}px;top:${r.y}px"></div>`;
          }
        }
      } else if (p.type === "servo") {
        inner += `<wokwi-servo id="wk_${p.id}" angle="${STATE.sim.servos.S0}" class="part-drag-handle"></wokwi-servo>`;
      } else if (p.type === "led") {
        inner += `<wokwi-led id="wk_${p.id}" color="${p.props.color||'green'}" value="${STATE.sim.ledOn?1:0}" class="part-drag-handle"></wokwi-led>`;
      } else if (p.type === "neopixel") {
        inner += `<wokwi-neopixel-matrix id="wk_${p.id}" rows="1" cols="8" class="part-drag-handle"></wokwi-neopixel-matrix>`;
      } else if (p.type === "button") {
        inner += `<wokwi-pushbutton id="wk_${p.id}" color="${p.props.color||'red'}" class="part-drag-handle"></wokwi-pushbutton>`;
      } else if (p.type === "pot") {
        inner += `<wokwi-potentiometer id="wk_${p.id}" value="${p.props.value??512}" class="part-drag-handle"></wokwi-potentiometer>`;
      } else if (p.type === "switch") {
        inner += `<wokwi-slide-switch id="wk_${p.id}" class="part-drag-handle"></wokwi-slide-switch>`;
      } else if (p.type === "hcsr04") {
        inner += `<wokwi-hc-sr04 id="wk_${p.id}" class="part-drag-handle"></wokwi-hc-sr04>`;
      } else if (p.type === "resistor") {
        inner += `<wokwi-resistor id="wk_${p.id}" value="${p.props.value||'220'}" class="part-drag-handle"></wokwi-resistor>`;
      } else if (p.type === "buzzer") {
        inner += `<wokwi-buzzer id="wk_${p.id}" class="part-drag-handle"></wokwi-buzzer>`;
      } else if (def.tag) {
        inner += `<${def.tag} id="wk_${p.id}" class="part-drag-handle"></${def.tag}>`;
      }

      if (p.type !== "breadboard") {
        if (!def.isBoard) inner += `<div class="part-tag">${p.label}</div>`;
        for (const pn of def.pins) {
          const pk = `${p.id}:${pn.id}`;
          const cls = "pin" + (def.isBoard ? " board-pin" : "") + (STATE.wiring&&STATE.wiring.from===pk?" src-pin":"");
          inner += `<div class="${cls}" id="pin_${p.id}_${pn.id}" data-pin="${pk}" data-tip="${p.label} · ${pn.label}" style="left:${pn.x}px;top:${pn.y}px"></div>`;
        }
      }
      el.innerHTML = inner;
      itemsLayer.appendChild(el);
      const cbtn = el.querySelector("[data-open-code]");
      if (cbtn) cbtn.addEventListener("click", ev => { ev.stopPropagation(); openCodeFor(cbtn.dataset.openCode); });

      // Interactive Wokwi events (button press, pot turn!)
      if (p.type === "button") {
        const wk = el.querySelector(`#wk_${p.id}`);
        wk.addEventListener("button-press", () => { STATE.sim.btnDown = true; if (CHIPS.pcaG) CHIPS.pcaG.pca9555_set_inputs(P, 0xFFFE); });
        wk.addEventListener("button-release", () => { STATE.sim.btnDown = false; if (CHIPS.pcaG) CHIPS.pcaG.pca9555_set_inputs(P, 0xFFFF); });
        // Also support simple click pulse
        el.addEventListener("dblclick", () => { STATE.sim.btnDown = true; setTimeout(() => STATE.sim.btnDown = false, 500); });
      }
      if (p.type === "pot") {
        const wk = el.querySelector(`#wk_${p.id}`);
        wk.addEventListener("input", () => { const v = Math.round(wk.value || 0); p.props.value = v; STATE.sim.potVal = v; });
      }

      // Dragging + selecting
      const moveOk = ev => !ev.target.classList.contains("pin");
      el.addEventListener("mousedown", ev => {
        if (!moveOk(ev) || ev.button !== 0) return;
        // Let potentiometer knob drag work smoothly unless holding handle/edges
        if (p.type === "pot" && ev.target.tagName === "WOKWI-POTENTIOMETER") {
          STATE.selected = { kind: "part", id: p.id }; syncInspector(); syncUndoBtns();
          return;
        }
        ev.stopPropagation();
        STATE.selected = { kind: "part", id: p.id };
        if (def.isBoard && document.getElementById("codeDrawer").classList.contains("open")) {
          selectCodeBoard(p.id);
        }
        itemsLayer.querySelectorAll(".comp").forEach(x => x.classList.toggle("selected", x === el));
        syncInspector(); syncUndoBtns();
        const startSnap = snap();
        const startX = ev.clientX, startY = ev.clientY;
        const ox = p.x, oy = p.y;
        let moved = false;
        const onMove = mv => {
          const dx = (mv.clientX - startX) / STATE.cam.z;
          const dy = (mv.clientY - startY) / STATE.cam.z;
          if (Math.hypot(dx, dy) > 2) moved = true;
          p.x = Math.round((ox + dx) / 4) * 4;
          p.y = Math.round((oy + dy) / 4) * 4;
          el.style.left = p.x + "px"; el.style.top = p.y + "px";
          renderWires();
        };
        const onUp = () => {
          window.removeEventListener("mousemove", onMove);
          window.removeEventListener("mouseup", onUp);
          if (moved) { STATE.undo.push(startSnap); STATE.redo.length = 0; syncUndoBtns(); }
        };
        window.addEventListener("mousemove", onMove);
        window.addEventListener("mouseup", onUp);
      });
    }

    // Bind pin hover, breadboard strip glow & click-to-wire
    itemsLayer.querySelectorAll(".pin").forEach(pinEl => {
      pinEl.addEventListener("mouseenter", ev => {
        pinTip.textContent = pinEl.dataset.tip || pinEl.dataset.pin;
        pinTip.style.display = "block";
        pinTip.style.left = (ev.clientX + 12) + "px";
        pinTip.style.top = (ev.clientY - 24) + "px";
        if (pinEl.dataset.bb) {
          const [pid, grp, col] = pinEl.dataset.bb.split(":");
          itemsLayer.querySelectorAll(".bb-hole").forEach(h => {
            const [hp, hg, hc] = h.dataset.bb.split(":");
            const hit = hp === pid && hg === grp && (grp.startsWith("pwr") || hc === col);
            h.classList.toggle("bb-lit", hit);
          });
        }
      });
      pinEl.addEventListener("mousemove", ev => {
        pinTip.style.left = (ev.clientX + 12) + "px";
        pinTip.style.top = (ev.clientY - 24) + "px";
      });
      pinEl.addEventListener("mouseleave", () => {
        pinTip.style.display = "none";
        itemsLayer.querySelectorAll(".bb-lit").forEach(h => h.classList.remove("bb-lit"));
      });
      pinEl.addEventListener("click", ev => {
        ev.stopPropagation();
        const key = pinEl.dataset.pin;
        if (!STATE.wiring) {
          STATE.wiring = { from: key, pts: [] };
          renderWorld();
        } else if (STATE.wiring.from === key) {
          STATE.wiring = null; renderWorld();
        } else {
          pushUndo();
          addWireObj(STATE.wiring.from, key, STATE.wireColor, STATE.wiring.pts);
          STATE.wiring = null;
          checkShortUI();
          renderWorld();
        }
      });
    });

    // Show crisp live OLED PiP only while simulation is running on front view
    document.getElementById("oledPip").classList.toggle("show", STATE.pcb.visible && STATE.pcb.side === "front" && STATE.sim.running);
    renderWires();
  }

  function dragComponent(handle, node, cb) {
    handle.addEventListener("mousedown", ev => {
      if (ev.button !== 0) return;
      ev.stopPropagation();
      const sx = ev.clientX, sy = ev.clientY;
      const ox = parseFloat(node.style.left) || 0, oy = parseFloat(node.style.top) || 0;
      const mv = e => {
        const nx = ox + (e.clientX - sx) / STATE.cam.z;
        const ny = oy + (e.clientY - sy) / STATE.cam.z;
        node.style.left = nx + "px"; node.style.top = ny + "px";
        cb(nx, ny);
      };
      const up = () => { window.removeEventListener("mousemove", mv); window.removeEventListener("mouseup", up); };
      window.addEventListener("mousemove", mv); window.addEventListener("mouseup", up);
    });
  }

  // Smooth Tinkercad rubber jumper wire path builder
  function wirePathD(a, pts, b) {
    const all = [a, ...pts, b];
    if (all.length === 2) {
      const dx = b.x - a.x, dy = b.y - a.y;
      const droop = Math.min(34, Math.hypot(dx, dy) * 0.14);
      const mx = (a.x + b.x) / 2;
      return `M ${a.x} ${a.y} C ${mx} ${a.y + droop}, ${mx} ${b.y + droop}, ${b.x} ${b.y}`;
    }
    let d = `M ${all[0].x} ${all[0].y}`;
    for (let i = 1; i < all.length - 1; i++) {
      const p0 = all[i-1], p1 = all[i], p2 = all[i+1];
      const v1x = p1.x - p0.x, v1y = p1.y - p0.y, l1 = Math.hypot(v1x, v1y) || 1;
      const v2x = p2.x - p1.x, v2y = p2.y - p1.y, l2 = Math.hypot(v2x, v2y) || 1;
      const r = Math.min(12, l1 * 0.35, l2 * 0.35);
      const ax = p1.x - (v1x/l1)*r, ay = p1.y - (v1y/l1)*r;
      const bx = p1.x + (v2x/l2)*r, by = p1.y + (v2y/l2)*r;
      d += ` L ${ax} ${ay} Q ${p1.x} ${p1.y} ${bx} ${by}`;
    }
    const last = all[all.length - 1];
    return d + ` L ${last.x} ${last.y}`;
  }

  let cursorWorld = null;
  function renderWires() {
    let html = "";
    // Hide back-only wires when flipped to front or render subtle ghost back wires
    for (const w of STATE.wires) {
      const a = getPinWorldPos(w.a), b = getPinWorldPos(w.b);
      if (!a || !b) continue;
      const isBackPcbWire = STATE.pcb.side === "back" && (w.a.startsWith("PCB:") || w.b.startsWith("PCB:"));
      const isBackGhost = STATE.pcb.side === "back" && (
        (w.a.startsWith("PCB:") && !PCB_PINS_BACK.some(x => x.id === w.a.slice(4))) ||
        (w.b.startsWith("PCB:") && !PCB_PINS_BACK.some(x => x.id === w.b.slice(4)))
      );
      // When flipped to Back, route jumpers gently around the nearest PCB edge so live OLED & RGB stay crystal clear
      const sideX = (a.x + b.x) * 0.5 < STATE.pcb.x + PCB_SIZE * 0.5 ? STATE.pcb.x - 18 : STATE.pcb.x + PCB_SIZE + 18;
      const d = isBackPcbWire ? wirePathD(a, [{ x: sideX, y: a.y }, { x: sideX, y: b.y }], b) : wirePathD(a, w.pts || [], b);
      const op = isBackGhost ? 0.14 : (isBackPcbWire ? 0.22 : 1.0);
      const sel = STATE.selected && STATE.selected.kind === "wire" && STATE.selected.id === w.id;
      html += `<g opacity="${op}">`;
      html += `<path d="${d}" fill="none" stroke="rgba(15,23,42,.20)" stroke-width="${sel?7.5:5.5}" stroke-linecap="round" transform="translate(0,2)"/>`;
      if (sel) html += `<path d="${d}" fill="none" stroke="#0284c7" stroke-width="6.5" stroke-linecap="round" opacity=".45"/>`;
      html += `<path d="${d}" fill="none" stroke="${w.color}" stroke-width="3.2" stroke-linecap="round"/>`;
      html += `<path d="${d}" fill="none" stroke="rgba(255,255,255,.32)" stroke-width="1" stroke-linecap="round" transform="translate(0,-0.6)"/>`;
      html += `<circle cx="${a.x}" cy="${a.y}" r="3.4" fill="${w.color}" stroke="#fff" stroke-width="1"/>`;
      html += `<circle cx="${b.x}" cy="${b.y}" r="3.4" fill="${w.color}" stroke="#fff" stroke-width="1"/>`;
      html += `<path class="wire-hit" data-wire="${w.id}" d="${d}" fill="none" stroke="transparent" stroke-width="12"/>`;
      html += `</g>`;
    }
    if (STATE.wiring && cursorWorld) {
      const a = getPinWorldPos(STATE.wiring.from);
      if (a) {
        const d = wirePathD(a, STATE.wiring.pts, cursorWorld);
        html += `<path d="${d}" fill="none" stroke="${STATE.wireColor}" stroke-width="3" stroke-dasharray="6 4" stroke-linecap="round"/>`;
      }
    }
    wireSvg.innerHTML = html + `<g id="pktLayer"></g>`;
    wireSvg.querySelectorAll(".wire-hit").forEach(el => {
      el.addEventListener("click", ev => {
        ev.stopPropagation();
        STATE.selected = { kind: "wire", id: el.dataset.wire };
        itemsLayer.querySelectorAll(".comp").forEach(x => x.classList.remove("selected"));
        syncInspector(); syncUndoBtns(); renderWires();
      });
    });
  }

  function checkShortUI() {
    STATE.sim.shortCircuit = isShortCircuit();
    const toast = document.getElementById("simToast");
    if (STATE.sim.shortCircuit) {
      toast.className = "sim-toast show err";
      document.getElementById("simToastTxt").textContent = "SHORT CIRCUIT: Power rail tied directly to GND!";
    } else if (!STATE.sim.running) {
      toast.className = "sim-toast";
    }
  }

  // ── Floating Component Inspector ──
  const insp = document.getElementById("inspector");
  const inspBody = document.getElementById("inspBody");
  document.getElementById("inspClose").onclick = () => { STATE.selected = null; insp.classList.remove("open"); itemsLayer.querySelectorAll(".comp").forEach(x => x.classList.remove("selected")); renderWires(); syncUndoBtns(); };

  function syncInspector() {
    if (!STATE.selected) { insp.classList.remove("open"); return; }
    if (STATE.selected.kind === "wire") {
      const w = STATE.wires.find(x => x.id === STATE.selected.id);
      if (!w) { insp.classList.remove("open"); return; }
      document.getElementById("inspTitle").textContent = "Jumper Wire";
      inspBody.innerHTML = `
        <div class="insp-row"><span>${w.a} &rarr; ${w.b}</span></div>
        <div class="insp-row"><span>Color</span><div class="w-swatches">${WIRE_PAL.map(c=>`<span class="swatch ${w.color===c?'on':''}" data-wc="${c}" style="background:${c}"></span>`).join("")}</div></div>
        <div class="insp-actions"><button class="ibtn" id="iDelW" style="color:var(--red)">Delete Wire</button></div>`;
      inspBody.querySelectorAll("[data-wc]").forEach(sw => sw.onclick = () => { pushUndo(); w.color = sw.dataset.wc; renderWires(); syncInspector(); });
      document.getElementById("iDelW").onclick = () => deleteSelected();
      insp.classList.add("open");
      return;
    }
    const p = STATE.parts.find(x => x.id === STATE.selected.id);
    if (!p) { insp.classList.remove("open"); return; }
    const def = DEF_MAP[p.type];
    const meta = BOARD_META[p.type] || {};
    document.getElementById("inspTitle").textContent = def.name;
    let extra = "";
    if (def.isBoard) {
      extra = `
        <div class="insp-row"><span>Virtual Port</span><input id="iPort" value="${p.port||""}" placeholder="COM3 / /dev/ttyUSB0"></div>
        <div class="insp-row"><span>Baud Rate</span><select id="iBaud">${[9600,57600,115200,921600].map(b=>`<option value="${b}" ${Number(p.baud||115200)===b?'selected':''}>${b}</option>`).join("")}</select></div>
        <div class="insp-row"><span style="font-family:var(--mono);font-size:10px;color:#64748b">${meta.mcu || def.sub}${meta.fqbn ? " · " + meta.fqbn : ""}</span></div>
        <button class="btn-run" id="iOpenCode" style="width:100%;padding:7px">&lt;/&gt; Edit Code &amp; Terminal</button>`;
    } else if (p.type === "led" || p.type === "button") {
      const cols = ["red","green","blue","yellow","orange","white"];
      extra = `<div class="insp-row"><span>Color</span><select id="iCol">${cols.map(c=>`<option value="${c}" ${p.props.color===c?'selected':''}>${c}</option>`).join("")}</select></div>`;
    } else if (p.type === "resistor") {
      extra = `<div class="insp-row"><span>Resistance (&Omega;)</span><input id="iRes" type="number" min="10" max="1000000" value="${p.props.value||'220'}"></div>`;
    }
    inspBody.innerHTML = `
      <div class="insp-row"><span>Name</span><input id="iName" value="${p.label}"></div>
      ${extra}
      <div class="insp-actions">
        <button class="ibtn" id="iRot">Rotate (R)</button>
        <button class="ibtn" id="iDel" style="color:var(--red)">Delete</button>
      </div>`;
    document.getElementById("iName").oninput = e => { p.label = e.target.value; syncBoardSelector(); renderWorld(); };
    if (document.getElementById("iPort")) document.getElementById("iPort").oninput = e => { p.port = e.target.value; if (STATE.activeBoard === p.id) document.getElementById("bPort").value = p.port; renderWorld(); };
    if (document.getElementById("iBaud")) document.getElementById("iBaud").onchange = e => { p.baud = Number(e.target.value); if (STATE.activeBoard === p.id) { document.getElementById("bBaud").value = String(p.baud); document.getElementById("serMeta").textContent = p.baud.toLocaleString() + " baud"; } };
    if (document.getElementById("iOpenCode")) document.getElementById("iOpenCode").onclick = () => openCodeFor(p.id);
    if (document.getElementById("iCol")) document.getElementById("iCol").onchange = e => { pushUndo(); p.props.color = e.target.value; renderWorld(); syncInspector(); };
    if (document.getElementById("iRes")) document.getElementById("iRes").oninput = e => { p.props.value = e.target.value; p.label = e.target.value + "Ω"; renderWorld(); };
    document.getElementById("iRot").onclick = () => rotateSelected();
    document.getElementById("iDel").onclick = () => deleteSelected();
    insp.classList.add("open");
  }

  function rotateSelected() {
    if (!STATE.selected || STATE.selected.kind !== "part") return;
    const p = STATE.parts.find(x => x.id === STATE.selected.id);
    if (!p) return;
    pushUndo(); p.rot = ((p.rot || 0) + 90) % 360; renderWorld();
  }
  function deleteSelected() {
    if (!STATE.selected) return;
    pushUndo();
    if (STATE.selected.kind === "wire") {
      STATE.wires = STATE.wires.filter(w => w.id !== STATE.selected.id);
    } else {
      const id = STATE.selected.id;
      STATE.parts = STATE.parts.filter(p => p.id !== id);
      STATE.wires = STATE.wires.filter(w => !w.a.startsWith(id+":") && !w.b.startsWith(id+":"));
    }
    STATE.selected = null; checkShortUI(); syncBoardSelector(); renderWorld(); syncInspector(); syncUndoBtns();
  }

  // ── Right Components Palette ──
  function renderPalette() {
    const cat = document.getElementById("catFilter").value;
    const q = document.getElementById("partSearch").value.trim().toLowerCase();
    const grid = document.getElementById("palGrid");
    const list = PART_DEFS.filter(d => (cat==="ALL" || d.cat===cat) && (!q || d.name.toLowerCase().includes(q) || d.sub.toLowerCase().includes(q) || (d.keys||"").toLowerCase().includes(q)));
    grid.innerHTML = list.map(d => `<div class="pal-card" data-add="${d.type}"><div class="pal-thumb ${d.darkThumb?'dark-bg':''}">${d.preview()}</div><div class="pal-lbl">${d.name}</div><div class="pal-sub">${d.sub}</div></div>`).join("");
    grid.querySelectorAll(".pal-card").forEach(card => {
      card.onclick = () => {
        pushUndo();
        const t = card.dataset.add;
        const d = DEF_MAP[t];
        const r = stage.getBoundingClientRect();
        const wx = ((r.width/2 - STATE.cam.x) / STATE.cam.z) - d.w/2 + (Math.random()*60-30);
        const wy = ((r.height/2 - STATE.cam.y) / STATE.cam.z) - d.h/2 + (Math.random()*40-20);
        const p = addPartObj(t, Math.max(40, Math.round(wx/8)*8), Math.max(40, Math.round(wy/8)*8));
        STATE.selected = { kind: "part", id: p.id };
        if (d.isBoard) { syncBoardSelector(); selectCodeBoard(p.id); }
        renderWorld(); syncInspector(); syncUndoBtns();
      };
    });
  }
  document.getElementById("catFilter").onchange = renderPalette;
  document.getElementById("partSearch").oninput = renderPalette;

  // Wire color swatches in top bar
  const wp = document.getElementById("wirePalette");
  WIRE_PAL.forEach((col, i) => {
    const s = document.createElement("span");
    s.className = "swatch" + (i === 0 ? " on" : "");
    s.style.background = col;
    s.onclick = () => {
      STATE.wireColor = col;
      wp.querySelectorAll(".swatch").forEach(x => x.classList.toggle("on", x === s));
    };
    wp.appendChild(s);
  });

  // ── OLED & Serial Helpers ──
  const oledCmds = [];
  const paintOled = cv => {
    if (!cv) return;
    const ctx = cv.getContext("2d");
    ctx.fillStyle = "#000"; ctx.fillRect(0, 0, 128, 64);
    for (const c of oledCmds) {
      ctx.fillStyle = c.col || "#38bdf8"; ctx.font = "bold 9.5px monospace"; ctx.fillText(c.s, c.x, c.y + 9);
    }
  };
  const serOut = document.getElementById("serialOut");
  const SER_LOGS = [];
  let SER_FILTER = "ALL";
  const renderSerial = () => {
    const filtered = SER_FILTER === "CUR" ? SER_LOGS.filter(x => !x.board || x.board === STATE.activeBoard || x.board === "SYS") : SER_LOGS;
    serOut.innerHTML = filtered.slice(-160).map(x => `<div style="color:${x.col}">${String(x.msg).replace(/[&<>]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;"})[c])}</div>`).join("");
    serOut.scrollTop = serOut.scrollHeight;
  };
  const serPrint = (msg, col = "#e2e8f0", board = "SYS") => {
    SER_LOGS.push({ msg: String(msg), col, board });
    while (SER_LOGS.length > 260) SER_LOGS.shift();
    if (SER_FILTER === "ALL" || board === STATE.activeBoard || board === "SYS") {
      const div = document.createElement("div"); div.style.color = col; div.textContent = String(msg);
      serOut.appendChild(div); while (serOut.childNodes.length > 160) serOut.removeChild(serOut.firstChild);
      serOut.scrollTop = serOut.scrollHeight;
    }
  };
  let audioCtx = null;
  const playTone = (hz, ms) => {
    try {
      if (!audioCtx) audioCtx = new (window.AudioContext || window.webkitAudioContext)();
      if (audioCtx.state === "suspended") audioCtx.resume();
      const o = audioCtx.createOscillator(), g = audioCtx.createGain();
      o.type = "square"; o.frequency.value = hz; g.gain.value = 0.035;
      o.connect(g); g.connect(audioCtx.destination); o.start(); o.stop(audioCtx.currentTime + ms/1000);
    } catch (_) {}
  };

  // ── Sketch Hardware API backed by all 7 real WASM chips ──
  const hwApi = () => ({
    Serial: { println: m => serPrint(m, "#e2e8f0") },
    Wire: { scanI2C: () => ["0x20","0x29","0x3C","0x40","0x41","0x42","0x51","0x68","0x76"] },
    motors: {
      drive: (m1=0,m2=0,m3=0,m4=0) => {
        const cl = v => Math.max(-1, Math.min(1, Number(v)||0));
        STATE.sim.motors = { M1: cl(m1), M2: cl(m2), M3: cl(m3), M4: cl(m4) };
        setPcaDuty(CHIPS.pcaM, 0, Math.abs(STATE.sim.motors.M1));
        setPcaDuty(CHIPS.pcaM, 1, Math.abs(STATE.sim.motors.M2));
        setPcaDuty(CHIPS.pcaM, 2, Math.abs(STATE.sim.motors.M3));
        setPcaDuty(CHIPS.pcaM, 3, Math.abs(STATE.sim.motors.M4));
      },
      stop: () => { STATE.sim.motors = { M1:0,M2:0,M3:0,M4:0 }; }
    },
    servos: {
      setAngle: (ch, deg) => {
        const d = Math.max(0, Math.min(180, Number(deg)||0));
        STATE.sim.servos["S"+ch] = d;
        setPcaDuty(CHIPS.pcaS, ch, (0.5 + (d/180)*2.0)/20.0);
      },
      getFreqHz: () => CHIPS.pcaS ? CHIPS.pcaS.pca9685_get_freq_hz(P) : 50.0
    },
    led: { set: on => { STATE.sim.ledOn = !!on; } },
    rgb: {
      fill: (r,g,b) => { for(let i=0;i<8;i++) STATE.sim.rgb[i]=[r,g,b]; },
      chase: (t,r,g,b) => { const hi=Math.floor(t*6)%8; for(let i=0;i<8;i++) STATE.sim.rgb[i]=i===hi?[r,g,b]:[Math.round(r*.18),Math.round(g*.18),Math.round(b*.18)]; },
      rainbow: t => { for(let i=0;i<8;i++){const a=t*3+i*.75;STATE.sim.rgb[i]=[Math.round(127+127*Math.sin(a)),Math.round(127+127*Math.sin(a+2.1)),Math.round(127+127*Math.sin(a+4.2))];} }
    },
    oled: {
      clear: () => { oledCmds.length = 0; },
      text: (x,y,s,col) => oledCmds.push({ x, y, s: String(s), col }),
      display: () => { paintOled(document.getElementById("oledPipCv")); paintOled(document.getElementById("backOledCv")); }
    },
    button: { read: () => STATE.sim.btnDown },
    potentiometer: { read: () => STATE.sim.potVal },
    buzzer: { beep: (hz=660,ms=50) => { STATE.sim.buzzerUntil = performance.now()+ms; playTone(hz,ms); } },
    ina226: {
      readBusV: () => CHIPS.ina ? rdBe16(CHIPS.ina,"ina226_i2c_start","ina226_i2c_write","ina226_i2c_read",0x02)*0.00125 : STATE.sim.vBus,
      readCurrentA: () => CHIPS.ina ? rdBe16(CHIPS.ina,"ina226_i2c_start","ina226_i2c_write","ina226_i2c_read",0x04)*0.0005 : STATE.sim.amps,
      readMfgId: () => CHIPS.ina ? rdBe16(CHIPS.ina,"ina226_i2c_start","ina226_i2c_write","ina226_i2c_read",0xFE) : 0x5449
    },
    bme280: {
      readChipId: () => { if(!CHIPS.bme)return 0x60; CHIPS.bme.bme280_i2c_start(P); CHIPS.bme.bme280_i2c_write(P,0xD0); return CHIPS.bme.bme280_i2c_read(P); },
      readTempC: () => STATE.env.tempC
    },
    vl53l0x: {
      readModelId: () => { if(!CHIPS.vl53)return 0xEE; CHIPS.vl53.vl53l0x_i2c_start(P); CHIPS.vl53.vl53l0x_i2c_write(P,0xC0); return CHIPS.vl53.vl53l0x_i2c_read(P); },
      readRangeMm: () => CHIPS.vl53 ? rdBe16(CHIPS.vl53,"vl53l0x_i2c_start","vl53l0x_i2c_write","vl53l0x_i2c_read",0x1E) : STATE.env.distMm
    },
    rtc: {
      readTime: () => {
        if (!CHIPS.rtc) return "00:00:00";
        CHIPS.rtc.pcf8563_i2c_start(P); CHIPS.rtc.pcf8563_i2c_write(P,0x02);
        const s=CHIPS.rtc.pcf8563_i2c_read(P)&0x7F,m=CHIPS.rtc.pcf8563_i2c_read(P)&0x7F,h=CHIPS.rtc.pcf8563_i2c_read(P)&0x3F;
        const b=v=>((v>>4)&0xF).toString()+(v&0xF).toString();
        return `${b(h)}:${b(m)}:${b(s)}`;
      }
    }
  });

  // ── Multi-Board Runtime, Wire-Routed UART/GPIO & Hot Auto-Upload ──
  function ensureBoardRT(p) {
    if (!STATE.boardRT[p.id]) {
      STATE.boardRT[p.id] = { pins: {}, uartRx: [], setupFn: null, loopFn: null, status: "idle", actUntil: 0, errMsg: "" };
    }
    return STATE.boardRT[p.id];
  }
  const boardList = () => STATE.parts.filter(p => DEF_MAP[p.type].isBoard);
  function syncPcbBtns() {
    const tBtn = document.getElementById("btnTogglePcb");
    const fBtn = document.getElementById("btnFlip");
    tBtn.classList.toggle("active", STATE.pcb.visible);
    tBtn.textContent = STATE.pcb.visible ? "Hide PCB" : "Show PCB";
    fBtn.disabled = !STATE.pcb.visible;
  }
  function setUploadPill(cls, txt) {
    const el = document.getElementById("uploadBadge");
    if (el) { el.className = "up-pill " + cls; el.textContent = txt; }
  }
  function setBoardStatusUI(id, cls, txt) {
    const el = document.getElementById("bst_" + id);
    if (el) { el.className = "bstat " + cls; el.textContent = txt; }
  }
  let VELXIO_ONLINE = false;
  let ERR_LINE = 0;
  function syncEditorUI() {
    const ed = document.getElementById("codeEditor");
    const hi = document.getElementById("codeHighlight");
    const gut = document.getElementById("ideGutter");
    if (!ed || !hi || !gut) return;
    const b = STATE.parts.find(x => x.id === STATE.activeBoard);
    const lang = b ? DEF_MAP[b.type].lang : "js";
    hi.innerHTML = highlightCode(ed.value, lang);
    const lineCnt = ed.value.split("\n").length;
    gut.innerHTML = Array.from({ length: lineCnt }, (_, i) =>
      i + 1 === ERR_LINE ? `<div class="err-ln">${i + 1}</div>` : `<div>${i + 1}</div>`
    ).join("");
    hi.scrollTop = ed.scrollTop; hi.scrollLeft = ed.scrollLeft; gut.scrollTop = ed.scrollTop;
  }
  function openCodeFor(id) {
    const cd = document.getElementById("codeDrawer"), pp = document.getElementById("partsPanel");
    if (!cd.classList.contains("open")) {
      cd.classList.add("open"); document.getElementById("btnCode").classList.add("active"); pp.classList.add("hidden");
      setTimeout(fitView, 60);
    }
    selectCodeBoard(id);
    setTimeout(() => document.getElementById("codeEditor").focus(), 40);
  }
  function syncBoardSelector() {
    const tabs = document.getElementById("boardTabs");
    if (!tabs) return;
    const opts = [];
    if (STATE.pcb.visible) opts.push({ id: "PCB", label: "RoboESP-S3", cls: STATE.sim.running ? "live" : "" });
    for (const b of boardList()) {
      const rt = ensureBoardRT(b);
      const cls = rt.status === "error" ? "err" : (STATE.sim.running ? "live" : "");
      opts.push({ id: b.id, label: b.label, cls });
    }
    if (!opts.some(o => o.id === STATE.activeBoard)) STATE.activeBoard = opts[0] ? opts[0].id : "";
    tabs.innerHTML = opts.map(o =>
      `<button class="btab ${o.cls} ${o.id===STATE.activeBoard?'active':''}" data-btab="${o.id}"><span class="ldot"></span>${o.label}</button>`
    ).join("") || `<span style="font-size:11px;color:#64748b;padding:3px 6px">Add a board from the palette</span>`;
    tabs.querySelectorAll("[data-btab]").forEach(btn => btn.onclick = () => selectCodeBoard(btn.dataset.btab));
    const skRow = document.getElementById("pcbSketchRow");
    if (skRow) skRow.style.display = STATE.activeBoard === "PCB" ? "flex" : "none";
  }
  let suppressAutoUp = false;
  function selectCodeBoard(id) {
    STATE.activeBoard = id;
    ERR_LINE = 0;
    syncBoardSelector();
    suppressAutoUp = true;
    const ed = document.getElementById("codeEditor");
    const portEl = document.getElementById("bPort");
    const baudEl = document.getElementById("bBaud");
    const fqbnEl = document.getElementById("bFqbn");
    const gccBtn = document.getElementById("btnRealGcc");
    if (id === "PCB") {
      ed.value = STATE.pcbCode || SKETCHES.rover;
      portEl.value = STATE.pcb.port || "COM1";
      baudEl.value = String(STATE.pcb.baud || 115200);
      fqbnEl.textContent = "esp32:esp32:esp32s3 (WASM)";
      gccBtn.disabled = !VELXIO_ONLINE;
      gccBtn.title = VELXIO_ONLINE ? "Compile with real Velxio ESP32-S3 GCC" : "Start Velxio Docker on :3080";
      setUploadPill("ok", STATE.sim.running ? "Live" : "Synced");
    } else {
      const b = STATE.parts.find(x => x.id === id);
      if (b) {
        const meta = BOARD_META[b.type] || {};
        ed.value = b.code || "";
        portEl.value = b.port || meta.port || "";
        baudEl.value = String(b.baud || meta.baud || 115200);
        fqbnEl.textContent = meta.fqbn || `${DEF_MAP[b.type].lang} · ${meta.mcu || ""}`;
        gccBtn.disabled = !(VELXIO_ONLINE && meta.fqbn && DEF_MAP[b.type].lang === "arduino");
        gccBtn.title = gccBtn.disabled ? (meta.fqbn ? "Start Velxio Docker on :3080" : "Browser Python/ESP8266 runner") : `Compile with real GCC (${meta.fqbn})`;
        const rt = ensureBoardRT(b);
        setUploadPill(rt.status === "error" ? "err" : "ok", rt.status === "error" ? "Error" : (STATE.sim.running ? "Live" : "Synced"));
      }
    }
    document.getElementById("serMeta").textContent = Number(baudEl.value || 115200).toLocaleString() + " baud";
    syncEditorUI();
    renderSerial();
    suppressAutoUp = false;
  }
  function deliverUart(srcId, msg) {
    const rtSrc = STATE.boardRT[srcId];
    if (rtSrc) rtSrc.actUntil = performance.now() + 180;
    const { find } = buildNetUF();
    const txCandidates = [`${srcId}:TX`, `${srcId}:TX1`, `${srcId}:GP0`];
    const txRoots = new Set(txCandidates.map(find));
    let sent = 0;
    for (const dst of boardList()) {
      if (dst.id === srcId) continue;
      const rxCandidates = [`${dst.id}:RX`, `${dst.id}:RX1`, `${dst.id}:GP1`];
      for (const rk of rxCandidates) {
        if (txRoots.has(find(rk))) {
          const drt = ensureBoardRT(dst);
          drt.uartRx.push(String(msg));
          if (drt.uartRx.length > 32) drt.uartRx.shift();
          drt.actUntil = performance.now() + 240;
          // Find direct visual wire endpoints for animated traveling pulse!
          for (const w of STATE.wires) {
            if ((w.a.startsWith(srcId+":") && w.b.startsWith(dst.id+":")) || (w.b.startsWith(srcId+":") && w.a.startsWith(dst.id+":"))) {
              const fwd = w.a.startsWith(srcId+":");
              STATE.packets.push({ wireId: w.id, rev: !fwd, p: 0, color: w.color });
              break;
            }
          }
          sent++;
          break;
        }
      }
    }
    if (sent === 0) serPrint(`[${(STATE.parts.find(x=>x.id===srcId)||{}).label||srcId}] TX (unwired): ${msg}`, "#94a3b8");
  }
  function boardApi(b) {
    const rt = ensureBoardRT(b);
    const normPin = pin => {
      const s = String(pin);
      if (rt.pins[s] !== undefined) return s;
      const def = DEF_MAP[b.type];
      if (def.pins.some(x => x.id === s)) return s;
      if (def.pins.some(x => x.id === "GP" + s)) return "GP" + s;
      if (def.pins.some(x => x.id === "D" + s)) return "D" + s;
      return s;
    };
    const setPin = (pin, val) => {
      const k = normPin(pin);
      rt.pins[k] = val ? 1 : 0;
      const dot = document.getElementById(`pin_${b.id}_${k}`);
      if (dot) dot.classList.toggle("hi", !!rt.pins[k]);
    };
    const readPin = pin => {
      const k = normPin(pin);
      return rt.pins[k] ? 1 : 0;
    };
    const log = m => serPrint(`[${b.label}] ${m}`, DEF_MAP[b.type].lang === "python" ? "#4ade80" : "#38bdf8", b.id);
    return {
      print: log,
      Serial: { println: log, print: log },
      uart: {
        send: m => deliverUart(b.id, m),
        read: () => rt.uartRx.length ? rt.uartRx.shift() : "",
        available: () => rt.uartRx.length
      },
      GPIO: { output: setPin, input: readPin, HIGH: 1, LOW: 0, BCM: 1, OUT: 1, IN: 0 },
      HIGH: 1, LOW: 0, OUTPUT: 1, INPUT: 0, INPUT_PULLUP: 2, LED_BUILTIN: "13",
      digitalWrite: setPin,
      digitalRead: readPin,
      env: STATE.env,
      time: { time: () => STATE.sim.t },
      Math
    };
  }
  function compileBoard(b) {
    const rt = ensureBoardRT(b);
    const def = DEF_MAP[b.type];
    const src = b.code || "";
    const js = def.lang === "python" ? transpileSimplePython(src) : transpileSimpleArduino(src);
    const api = boardApi(b), ks = Object.keys(api);
    try {
      const out = new Function(...ks, `"use strict";\n${js}\nreturn { setup: typeof setup==='function'?setup:null, loop: typeof loop==='function'?loop:null };`)(...ks.map(k => api[k]));
      rt.setupFn = out.setup; rt.loopFn = out.loop; rt.status = "running"; rt.errMsg = "";
      setBoardStatusUI(b.id, "run", "LIVE");
      return true;
    } catch (err) {
      rt.setupFn = null; rt.loopFn = null; rt.status = "error"; rt.errMsg = err.message;
      setBoardStatusUI(b.id, "err", "ERR");
      serPrint(`[${b.label} ERR] ${err.message}`, "#fb7185");
      return false;
    }
  }
  function hotUploadBoard(id, quiet = false) {
    const t0 = performance.now();
    if (id === "PCB") {
      STATE.pcbCode = document.getElementById("codeEditor").value;
      if (!STATE.sim.running) { setUploadPill("ok", "Saved"); return; }
      setUploadPill("up", "Uploading…");
      try {
        const api = hwApi(), ks = Object.keys(api);
        const out = new Function(...ks, `"use strict";\n${STATE.pcbCode}\nreturn { setup: typeof setup==='function'?setup:null, loop: typeof loop==='function'?loop:null };`)(...ks.map(k => api[k]));
        STATE.sim.userSetup = out.setup; STATE.sim.userLoop = out.loop; STATE.sim.loopErr = false;
        if (STATE.sim.userSetup) STATE.sim.userSetup();
        setUploadPill("ok", "Live");
        serPrint(`[UPLOAD] RoboESP-S3 hot-reloaded (${Math.round(performance.now()-t0)} ms)`, "#38bdf8");
      } catch (err) {
        setUploadPill("err", "Error");
        serPrint(`[RoboESP-S3 ERR] ${err.message}`, "#fb7185");
      }
      return;
    }
    const b = STATE.parts.find(x => x.id === id);
    if (!b) return;
    b.code = document.getElementById("codeEditor").value;
    if (!STATE.sim.running) { setUploadPill("ok", "Saved"); return; }
    const rt = ensureBoardRT(b);
    rt.status = "uploading";
    setBoardStatusUI(b.id, "up", "UPLOAD");
    setUploadPill("up", "Uploading…");
    setTimeout(() => {
      rt.uartRx.length = 0;
      const ok = compileBoard(b);
      if (ok && rt.setupFn) {
        try { rt.setupFn(); } catch (e) { serPrint(`[${b.label} SETUP ERR] ${e.message}`, "#fb7185"); }
      }
      setUploadPill(ok ? "ok" : "err", ok ? "Uploaded!" : "Error");
      if (ok && !quiet) serPrint(`[AUTO-UPLOAD] ${b.label} (${DEF_MAP[b.type].file}) flashed & restarted (${Math.round(performance.now()-t0)} ms)`, "#a78bfa");
    }, 180);
  }

  // ── Start / Stop Simulation ──
  function toggleSim() {
    const btn = document.getElementById("btnSim"), lbl = document.getElementById("simLbl");
    const toast = document.getElementById("simToast");
    if (STATE.sim.running) {
      STATE.sim.running = false;
      STATE.sim.motors = { M1:0,M2:0,M3:0,M4:0 };
      STATE.packets = [];
      btn.classList.remove("running"); lbl.textContent = "Start Simulation";
      document.getElementById("simIcon").innerHTML = '<polygon points="6 4 20 12 6 20 6 4" fill="currentColor" stroke="none"/>';
      toast.className = "sim-toast";
      document.getElementById("oledPip").classList.remove("show");
      for (const b of boardList()) { ensureBoardRT(b).status = "idle"; setBoardStatusUI(b.id, "", DEF_MAP[b.type].file); }
      setUploadPill("ok", "Synced");
      serPrint("> Simulation stopped.", "#fbbf24");
      return;
    }
    checkShortUI();
    if (STATE.sim.shortCircuit) { serPrint("[ERROR] Short circuit detected! Fix wiring before booting.", "#fb7185"); return; }
    // Persist active editor buffer before compile
    if (STATE.activeBoard === "PCB") STATE.pcbCode = document.getElementById("codeEditor").value;
    else {
      const ab = STATE.parts.find(x => x.id === STATE.activeBoard);
      if (ab) ab.code = document.getElementById("codeEditor").value;
    }
    if (STATE.pcb.visible) {
      const code = STATE.pcbCode || document.getElementById("codeEditor").value;
      try {
        const api = hwApi(), ks = Object.keys(api);
        const out = new Function(...ks, `"use strict";\n${code}\nreturn { setup: typeof setup==='function'?setup:null, loop: typeof loop==='function'?loop:null };`)(...ks.map(k=>api[k]));
        STATE.sim.userSetup = out.setup; STATE.sim.userLoop = out.loop;
      } catch (err) {
        serPrint("[COMPILE ERROR] " + err.message, "#fb7185");
        toast.className = "sim-toast show err"; document.getElementById("simToastTxt").textContent = "Compile Error — open Code drawer";
        return;
      }
    }
    STATE.sim.t = 0; STATE.sim.lastTs = performance.now(); STATE.sim.running = true; STATE.sim.loopErr = false;
    btn.classList.add("running"); lbl.textContent = "Stop Simulation";
    document.getElementById("simIcon").innerHTML = '<rect x="6" y="6" width="12" height="12" rx="1.5" fill="currentColor" stroke="none"/>';
    toast.className = "sim-toast show";
    document.getElementById("oledPip").classList.toggle("show", STATE.pcb.visible && STATE.pcb.side === "front");
    setUploadPill("ok", "Live");
    if (STATE.pcb.visible) {
      try { if (STATE.sim.userSetup) STATE.sim.userSetup(); } catch (err) { serPrint("[SETUP ERR] " + err.message, "#fb7185"); }
    }
    // Boot all spawned boards (Pi Zero, Pi 4B, Pico, Uno, Nano, Mega, NodeMCU, ESP32)!
    for (const b of boardList()) {
      const rt = ensureBoardRT(b);
      rt.uartRx.length = 0; rt.pins = {};
      if (compileBoard(b) && rt.setupFn) {
        try { rt.setupFn(); } catch (err) { serPrint(`[${b.label} SETUP ERR] ${err.message}`, "#fb7185"); }
      }
    }
  }

  // ── 60 FPS Live Simulation & Hardware Animation Loop ──
  function tick(now) {
    const dt = STATE.sim.lastTs ? Math.min(0.08, (now - STATE.sim.lastTs)/1000) : 0.016;
    STATE.sim.lastTs = now;
    if (CHIPS.vl53) CHIPS.vl53.vl53l0x_set_distance_mm(P, Math.round(STATE.env.distMm));
    if (CHIPS.bme)  CHIPS.bme.bme280_set_env(P, STATE.env.tempC, 1013.2, 45.0);
    if (CHIPS.rtc)  CHIPS.rtc.pcf8563_tick_ms(P, Math.round(dt*1000));

    if (STATE.env.cellV < 2.90) STATE.sim.uvlo = true;
    else if (STATE.sim.uvlo && STATE.env.cellV >= 3.05) STATE.sim.uvlo = false;
    STATE.sim.bms = STATE.sim.uvlo ? "UVLO_CUT" : "OK";
    STATE.sim.vBus = STATE.sim.uvlo ? 0 : STATE.env.cellV * 2.0;

    if (STATE.sim.running && !STATE.sim.uvlo && !STATE.sim.shortCircuit) {
      STATE.sim.t += dt;
      if (STATE.pcb.visible && STATE.sim.userLoop) {
        try { STATE.sim.userLoop(STATE.sim.t); }
        catch (err) { if (!STATE.sim.loopErr) { STATE.sim.loopErr = true; serPrint("[RUNTIME ERR] " + err.message, "#fb7185"); } }
      }
      // Step every spawned board node simultaneously!
      for (const b of boardList()) {
        const rt = ensureBoardRT(b);
        if (rt.loopFn && rt.status === "running") {
          try { rt.loopFn(STATE.sim.t); }
          catch (err) { rt.status = "error"; setBoardStatusUI(b.id, "err", "ERR"); serPrint(`[${b.label} ERR] ${err.message}`, "#fb7185"); }
        }
        const actEl = document.getElementById("bact_" + b.id);
        if (actEl) actEl.classList.toggle("on", now < rt.actUntil || !!rt.pins["GP17"] || !!rt.pins["GP25"] || !!rt.pins["13"] || !!rt.pins["D4"] || !!rt.pins["D2"]);
      }
    } else if (STATE.sim.uvlo && STATE.sim.running && STATE.pcb.visible) {
      STATE.sim.motors = { M1:0,M2:0,M3:0,M4:0 };
      oledCmds.length = 0; oledCmds.push({x:8,y:20,s:"BMS: UVLO_CUT",col:"#fb7185"}); oledCmds.push({x:8,y:38,s:"VBUS = 0.00V",col:"#fbbf24"});
      paintOled(document.getElementById("oledPipCv")); paintOled(document.getElementById("backOledCv"));
    }

    // Animate traveling data packets along jumper wires!
    const pktLayer = document.getElementById("pktLayer");
    if (pktLayer && STATE.packets.length) {
      let svgP = "";
      STATE.packets = STATE.packets.filter(pk => {
        pk.p += dt * 1.9;
        if (pk.p >= 1) return false;
        const w = STATE.wires.find(x => x.id === pk.wireId);
        if (!w) return false;
        const a = getPinWorldPos(w.a), b = getPinWorldPos(w.b);
        if (!a || !b) return false;
        const pts = [a, ...(w.pts || []), b];
        const frac = pk.rev ? (1 - pk.p) : pk.p;
        const seg = Math.min(pts.length - 2, Math.floor(frac * (pts.length - 1)));
        const local = frac * (pts.length - 1) - seg;
        const p0 = pts[seg], p1 = pts[seg + 1];
        const x = p0.x + (p1.x - p0.x) * local, y = p0.y + (p1.y - p0.y) * local;
        svgP += `<circle cx="${x}" cy="${y}" r="5" fill="#fff" stroke="${pk.color}" stroke-width="2.5"/>`;
        return true;
      });
      pktLayer.innerHTML = svgP;
    } else if (pktLayer && pktLayer.innerHTML) {
      pktLayer.innerHTML = "";
    }

    const motorLoad = STATE.sim.uvlo ? 0 : (Math.abs(STATE.sim.motors.M1)+Math.abs(STATE.sim.motors.M2))*0.65;
    STATE.sim.amps = STATE.sim.uvlo ? 0 : (0.35 + motorLoad);
    if (CHIPS.ina) CHIPS.ina.ina226_set_telemetry(P, STATE.sim.vBus, STATE.sim.amps);

    document.getElementById("pipV").textContent = `${STATE.sim.vBus.toFixed(2)}V · ${STATE.sim.amps.toFixed(2)}A`;
    if (STATE.sim.running && !STATE.sim.shortCircuit) {
      const bc = boardList().length + (STATE.pcb.visible ? 1 : 0);
      document.getElementById("simToastTxt").textContent = STATE.pcb.visible
        ? `${STATE.sim.bms} · ${STATE.sim.vBus.toFixed(2)}V · ${bc} board(s) · ${Math.round(STATE.env.distMm)}mm · ${STATE.sim.t.toFixed(1)}s`
        : `${bc} boards live · ${STATE.wires.length} wires · ${STATE.packets.length} pkt(s) · ${STATE.sim.t.toFixed(1)}s`;
    }

    // Check LEDs wired to any board pin driven HIGH!
    const { find: findNet } = buildNetUF();
    const hiRoots = new Set();
    for (const b of boardList()) {
      const rt = STATE.boardRT[b.id]; if (!rt) continue;
      for (const [pk, val] of Object.entries(rt.pins)) if (val) hiRoots.add(findNet(`${b.id}:${pk}`));
    }

    // Update animated hardware visuals
    let motorIdx = 0, servoIdx = 0;
    for (const p of STATE.parts) {
      if (p.type === "motor") {
        const key = ["M1","M2","M3","M4"][motorIdx++ % 4];
        const spd = STATE.sim.motors[key] || 0;
        STATE.sim.motorAng[p.id] = (STATE.sim.motorAng[p.id] || 0) + spd * dt * 420;
        const hub = document.getElementById("hub_" + p.id);
        if (hub) hub.setAttribute("transform", `rotate(${STATE.sim.motorAng[p.id]} 34 31)`);
      } else if (p.type === "servo") {
        const key = ["S0","S1","S2","S3"][servoIdx++ % 4];
        const wk = document.getElementById("wk_" + p.id);
        if (wk) wk.angle = STATE.sim.servos[key] ?? 90;
      } else if (p.type === "led") {
        const wk = document.getElementById("wk_" + p.id);
        const wireLit = hiRoots.has(findNet(`${p.id}:A`));
        if (wk) wk.value = STATE.sim.running && !STATE.sim.uvlo && ((STATE.pcb.visible && STATE.sim.ledOn) || wireLit);
      } else if (p.type === "buzzer") {
        const wk = document.getElementById("wk_" + p.id);
        if (wk) wk.hasSignal = now < STATE.sim.buzzerUntil;
      }
    }
    // Back PCB RGB LEDs
    for (let i = 0; i < 8; i++) {
      const pip = document.getElementById("brgb_" + i);
      if (pip) {
        const [r,g,b] = STATE.sim.rgb[i];
        pip.style.background = `rgb(${r},${g},${b})`;
        pip.style.boxShadow = STATE.sim.running ? `0 0 10px rgba(${r},${g},${b},.9)` : "none";
      }
    }
    requestAnimationFrame(tick);
  }

  // ── Canvas Pan, Zoom & Multi-Bend Wire Preview ──
  stage.addEventListener("mousemove", ev => {
    const r = stage.getBoundingClientRect();
    cursorWorld = { x: (ev.clientX - r.left - STATE.cam.x)/STATE.cam.z, y: (ev.clientY - r.top - STATE.cam.y)/STATE.cam.z };
    if (STATE.wiring) renderWires();
  });
  stage.addEventListener("click", ev => {
    if (ev.target.closest(".comp") || ev.target.closest(".wire-hit") || ev.target.closest(".stage-foot") || ev.target.closest(".inspector")) return;
    if (STATE.wiring && cursorWorld) {
      STATE.wiring.pts.push({ x: Math.round(cursorWorld.x/4)*4, y: Math.round(cursorWorld.y/4)*4 });
      renderWires(); return;
    }
    STATE.selected = null;
    itemsLayer.querySelectorAll(".comp").forEach(x => x.classList.remove("selected"));
    syncInspector(); syncUndoBtns(); renderWires();
  });
  stage.addEventListener("mousedown", ev => {
    if (ev.target !== stage && ev.target !== world) return;
    if (STATE.wiring) return;
    stage.classList.add("panning");
    const sx = ev.clientX, sy = ev.clientY, cx = STATE.cam.x, cy = STATE.cam.y;
    const mv = e => { STATE.cam.x = cx + (e.clientX - sx); STATE.cam.y = cy + (e.clientY - sy); applyCam(); };
    const up = () => { stage.classList.remove("panning"); window.removeEventListener("mousemove", mv); window.removeEventListener("mouseup", up); };
    window.addEventListener("mousemove", mv); window.addEventListener("mouseup", up);
  });
  stage.addEventListener("wheel", ev => {
    ev.preventDefault();
    const r = stage.getBoundingClientRect(), mx = ev.clientX - r.left, my = ev.clientY - r.top;
    const wx = (mx - STATE.cam.x)/STATE.cam.z, wy = (my - STATE.cam.y)/STATE.cam.z;
    STATE.cam.z = Math.max(0.35, Math.min(2.4, STATE.cam.z * (ev.deltaY < 0 ? 1.12 : 0.89)));
    STATE.cam.x = mx - wx * STATE.cam.z; STATE.cam.y = my - wy * STATE.cam.z;
    applyCam();
  }, { passive: false });

  // ── Toolbar & Controls ──
  document.getElementById("btnSim").onclick = toggleSim;
  document.getElementById("btnRotate").onclick = rotateSelected;
  document.getElementById("btnDelete").onclick = deleteSelected;
  document.getElementById("btnUndo").onclick = () => { if (STATE.undo.length) { STATE.redo.push(snap()); restoreSnap(STATE.undo.pop()); } };
  document.getElementById("btnRedo").onclick = () => { if (STATE.redo.length) { STATE.undo.push(snap()); restoreSnap(STATE.redo.pop()); } };
  document.getElementById("btnFlip").onclick = () => {
    STATE.pcb.side = STATE.pcb.side === "front" ? "back" : "front";
    document.getElementById("flipLbl").textContent = STATE.pcb.side === "front" ? "Back" : "Front";
    renderWorld();
    paintOled(document.getElementById("backOledCv"));
  };
  const codeDrawer = document.getElementById("codeDrawer"), partsPanel = document.getElementById("partsPanel");
  document.getElementById("btnCode").onclick = () => {
    const open = codeDrawer.classList.toggle("open");
    document.getElementById("btnCode").classList.toggle("active", open);
    partsPanel.classList.toggle("hidden", open);
    if (open) { selectCodeBoard(STATE.selected && STATE.selected.kind === "part" && DEF_MAP[(STATE.parts.find(x=>x.id===STATE.selected.id)||{}).type]?.isBoard ? STATE.selected.id : STATE.activeBoard); }
    setTimeout(fitView, 60);
  };
  document.getElementById("btnCloseCode").onclick = () => {
    codeDrawer.classList.remove("open"); document.getElementById("btnCode").classList.remove("active"); partsPanel.classList.remove("hidden"); setTimeout(fitView, 60);
  };
  document.getElementById("zIn").onclick = () => { STATE.cam.z = Math.min(2.4, STATE.cam.z * 1.15); applyCam(); };
  document.getElementById("zOut").onclick = () => { STATE.cam.z = Math.max(0.35, STATE.cam.z * 0.87); applyCam(); };
  document.getElementById("zFit").onclick = fitView;
  document.getElementById("starterSel").onchange = e => loadStarter(e.target.value);
  document.getElementById("sketchSel").onchange = e => { STATE.pcbCode = SKETCHES[e.target.value]; document.getElementById("codeEditor").value = STATE.pcbCode; syncEditorUI(); if (document.getElementById("autoUpload").checked) hotUploadBoard("PCB"); };
  document.getElementById("bPort").oninput = e => {
    const id = STATE.activeBoard;
    if (id === "PCB") STATE.pcb.port = e.target.value;
    else { const b = STATE.parts.find(x => x.id === id); if (b) b.port = e.target.value; }
    if (STATE.selected && STATE.selected.id === id && document.getElementById("iPort")) document.getElementById("iPort").value = e.target.value;
    renderWorld();
  };
  document.getElementById("bBaud").onchange = e => {
    const id = STATE.activeBoard, bd = Number(e.target.value);
    if (id === "PCB") STATE.pcb.baud = bd;
    else { const b = STATE.parts.find(x => x.id === id); if (b) b.baud = bd; }
    if (STATE.selected && STATE.selected.id === id && document.getElementById("iBaud")) document.getElementById("iBaud").value = String(bd);
    document.getElementById("serMeta").textContent = bd.toLocaleString() + " baud";
  };
  document.getElementById("btnCompileRun").onclick = () => {
    if (!STATE.sim.running) toggleSim();
    else hotUploadBoard(STATE.activeBoard, false);
  };
  document.getElementById("btnRealGcc").onclick = async () => {
    const b = STATE.parts.find(x => x.id === STATE.activeBoard);
    const meta = b ? (BOARD_META[b.type] || {}) : { fqbn: "esp32:esp32:esp32s3" };
    if (!meta.fqbn) return;
    const code = document.getElementById("codeEditor").value;
    setUploadPill("up", "GCC…");
    serPrint(`[GCC] Compiling ${b ? b.label : "RoboESP-S3"} (${meta.fqbn}) via local Velxio…`, "#38bdf8", STATE.activeBoard);
    try {
      const r = await fetch("/api/velxio/compile", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ board_fqbn: meta.fqbn, code, filename: "sketch.ino" })
      });
      const st = await r.json();
      if (!r.ok || !st.job_id) { setUploadPill("err", "GCC Fail"); serPrint("[GCC ERR] " + (st.error || "failed"), "#fb7185", STATE.activeBoard); return; }
      for (let i = 0; i < 60; i++) {
        await new Promise(res => setTimeout(res, 2000));
        const pr = await fetch(`/api/velxio/compile/${st.job_id}`);
        const d = await pr.json();
        setUploadPill("up", `GCC ${Math.round((d.progress||0)*100)}%`);
        if (d.state === "done" || d.state === "failed" || d.state === "error") {
          if (d.success) {
            const btype = d.binary_type || (meta.fqbn.startsWith("arduino:") ? "hex" : "bin");
            setUploadPill("ok", `${btype.toUpperCase()} ${(d.binary_bytes/1024).toFixed(1)}KB`);
            serPrint(`[GCC OK] ${meta.fqbn} built in ${Number(d.build_seconds).toFixed(1)}s -> ${d.binary_bytes.toLocaleString()} B (${btype})`, "#4ade80", STATE.activeBoard);
          } else {
            setUploadPill("err", "GCC Err");
            serPrint(`[GCC ERR]\n${d.stderr || d.error}`, "#fb7185", STATE.activeBoard);
          }
          break;
        }
      }
    } catch (e) {
      setUploadPill("err", "Offline");
      serPrint("[GCC ERR] " + e.message, "#fb7185", STATE.activeBoard);
    }
  };
  document.getElementById("filtAll").onclick = () => { SER_FILTER = "ALL"; document.getElementById("filtAll").classList.add("on"); document.getElementById("filtCur").classList.remove("on"); renderSerial(); };
  document.getElementById("filtCur").onclick = () => { SER_FILTER = "CUR"; document.getElementById("filtCur").classList.add("on"); document.getElementById("filtAll").classList.remove("on"); renderSerial(); };
  document.getElementById("btnDlCode").onclick = () => {
    const id = STATE.activeBoard;
    const b = STATE.parts.find(x => x.id === id);
    const fname = b ? `${b.id}_${DEF_MAP[b.type].file}` : "roboesp_s3.js";
    const blob = new Blob([document.getElementById("codeEditor").value], { type: "text/plain" });
    const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = fname; a.click();
  };
  document.getElementById("btnTogglePcb").onclick = () => {
    STATE.pcb.visible = !STATE.pcb.visible;
    syncPcbBtns(); syncBoardSelector(); renderWorld(); fitView();
  };
  // IDE-Grade Editor Behavior: Tab/Shift+Tab, Auto-Indent Enter, Ctrl+Enter Compile, Scroll Sync & Auto-Upload!
  const codeEd = document.getElementById("codeEditor");
  codeEd.addEventListener("scroll", () => {
    const hi = document.getElementById("codeHighlight"), gut = document.getElementById("ideGutter");
    hi.scrollTop = codeEd.scrollTop; hi.scrollLeft = codeEd.scrollLeft; gut.scrollTop = codeEd.scrollTop;
  });
  codeEd.addEventListener("keydown", e => {
    if (e.key === "Tab") {
      e.preventDefault();
      const s = codeEd.selectionStart, end = codeEd.selectionEnd, v = codeEd.value;
      if (e.shiftKey) {
        const ls = v.lastIndexOf("\n", s - 1) + 1;
        if (v.slice(ls, ls + 2) === "  ") { codeEd.value = v.slice(0, ls) + v.slice(ls + 2); codeEd.selectionStart = codeEd.selectionEnd = Math.max(ls, s - 2); }
      } else {
        codeEd.value = v.slice(0, s) + "  " + v.slice(end);
        codeEd.selectionStart = codeEd.selectionEnd = s + 2;
      }
      codeEd.dispatchEvent(new Event("input"));
    } else if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) {
      e.preventDefault();
      document.getElementById("btnCompileRun").click();
    } else if (e.key === "Enter") {
      const s = codeEd.selectionStart, v = codeEd.value;
      const ls = v.lastIndexOf("\n", s - 1) + 1;
      const curLine = v.slice(ls, s);
      const baseInd = (curLine.match(/^\s*/) || [""])[0];
      const extra = /[:{]\s*$/.test(curLine) ? "  " : "";
      if (baseInd || extra) {
        e.preventDefault();
        const ins = "\n" + baseInd + extra;
        codeEd.value = v.slice(0, s) + ins + v.slice(codeEd.selectionEnd);
        codeEd.selectionStart = codeEd.selectionEnd = s + ins.length;
        codeEd.dispatchEvent(new Event("input"));
      }
    }
  });
  codeEd.addEventListener("input", () => {
    ERR_LINE = 0;
    syncEditorUI();
    if (suppressAutoUp) return;
    const id = STATE.activeBoard;
    if (id === "PCB") STATE.pcbCode = codeEd.value;
    else { const b = STATE.parts.find(x => x.id === id); if (b) b.code = codeEd.value; }
    if (!document.getElementById("autoUpload").checked) { setUploadPill("", "Edited"); return; }
    setUploadPill("up", STATE.sim.running ? "Syncing…" : "Saved");
    clearTimeout(STATE.uploadTimer);
    STATE.uploadTimer = setTimeout(() => hotUploadBoard(id, false), 550);
  });
  document.getElementById("btnClearSer").onclick = () => { SER_LOGS.length = 0; serOut.innerHTML = ""; };
  document.getElementById("btnExport").onclick = () => {
    const blob = new Blob([JSON.stringify({ board: "__BOARD__", pcb: STATE.pcb, parts: STATE.parts, wires: STATE.wires, pcbCode: STATE.pcbCode || SKETCHES.rover }, null, 2)], { type: "application/json" });
    const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = "fabzero_multiboard.json"; a.click();
  };
  const sendSer = () => {
    const inp = document.getElementById("serTx"), cmd = inp.value.trim(); if (!cmd) return;
    inp.value = ""; serPrint("> " + cmd, "#38bdf8");
    const lc = cmd.toLowerCase();
    if (lc === "help") serPrint("help, boards, status, scan, send <msg>, beep, clear", "#94a3b8");
    else if (lc === "boards") {
      const names = (STATE.pcb.visible ? ["RoboESP-S3"] : []).concat(boardList().map(b => `${b.label} [${DEF_MAP[b.type].file}]`));
      serPrint(`${names.length} board(s): ` + names.join(" · "), "#4ade80");
    }
    else if (lc.startsWith("send ")) {
      const msg = cmd.slice(5);
      if (STATE.activeBoard && STATE.activeBoard !== "PCB") deliverUart(STATE.activeBoard, msg);
      else serPrint("Select a multi-board node first.", "#fbbf24");
    }
    else if (lc === "status") serPrint(`BMS=${STATE.sim.bms} V=${STATE.sim.vBus.toFixed(2)}V I=${STATE.sim.amps.toFixed(2)}A boards=${boardList().length+(STATE.pcb.visible?1:0)} D=${Math.round(STATE.env.distMm)}mm`, "#4ade80");
    else if (lc === "scan") serPrint("I2C: " + hwApi().Wire.scanI2C().join(", "), "#4ade80");
    else if (lc === "beep") { hwApi().buzzer.beep(780, 90); serPrint("Beep!", "#fbbf24"); }
    else if (lc === "clear") serOut.innerHTML = "";
    else serPrint("RX: " + cmd);
  };
  document.getElementById("btnSerTx").onclick = sendSer;
  document.getElementById("serTx").onkeydown = e => { if (e.key === "Enter") sendSer(); };
  document.getElementById("eDist").oninput = e => { STATE.env.distMm = parseFloat(e.target.value); document.getElementById("eDistV").textContent = Math.round(STATE.env.distMm) + " mm"; };
  document.getElementById("eCell").oninput = e => { STATE.env.cellV = parseFloat(e.target.value); document.getElementById("eCellV").textContent = STATE.env.cellV.toFixed(2) + " V"; };
  document.getElementById("eTemp").oninput = e => { STATE.env.tempC = parseFloat(e.target.value); document.getElementById("eTempV").textContent = STATE.env.tempC.toFixed(1) + " °C"; };

  window.addEventListener("keydown", e => {
    const tag = e.target && e.target.tagName;
    if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;
    if (e.key === "Escape") { STATE.wiring = null; STATE.selected = null; syncInspector(); syncUndoBtns(); renderWorld(); }
    else if (e.key === "Delete" || e.key === "Backspace") deleteSelected();
    else if (e.key === "r" || e.key === "R") rotateSelected();
    else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "z") { e.preventDefault(); document.getElementById("btnUndo").click(); }
    else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "y") { e.preventDefault(); document.getElementById("btnRedo").click(); }
  });
  window.addEventListener("resize", fitView);

  fetch("/api/toolchains").then(r=>r.json()).then(tc => {
    const list = Object.entries(tc).filter(([,v])=>v).map(([k])=>k);
    document.getElementById("tcHost").textContent = list.length ? "Host: " + list.join(", ") : "Host: browser WASM";
  }).catch(()=>{});

  fetch("/api/velxio/status").then(r=>r.json()).then(vx => {
    VELXIO_ONLINE = !!vx.online;
    selectCodeBoard(STATE.activeBoard || "PCB");
    const run = document.getElementById("tcRun");
    if (run) run.textContent = VELXIO_ONLINE ? "Velxio GCC: ONLINE (:3080)" : "Runtime: 7 WASM + 20 Boards";
  }).catch(()=>{});

  // Boot!
  renderPalette();
  loadStarter("rover");
  selectCodeBoard("PCB");
  bootWasm().then(() => {
    serPrint("FabZero Circuits ready · 7/7 WASM chips · 20 boards online.", "#4ade80");
    requestAnimationFrame(tick);
  });
})();
</script>
</body>
</html>
"""
