"""Local zero-dependency web studio server (`fabzero serve`) for drag-and-drop KiCad inspection."""

from __future__ import annotations

import json
import os
import re
import shutil
import tempfile
import threading
import urllib.error
import urllib.request
import uuid
from collections import OrderedDict
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Dict, Optional, Tuple

from . import __version__
from .catalog import default_catalog_path, load_catalog
from .dual_brain import DualBrainState
from .exporter import build_html_report, build_velxio_board, build_wokwi_diagram
from .importer import load_kicad_project
from .power_sim import run_default_scenarios
from .safety_lint import run_safety_lint
from .velxio_export import build_velxio_vlx, dump_velxio_vlx
from .workbench_ui import build_workbench_html

_LANDING_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>FabZero v__VER__ — Studio Home</title>
<style>
  :root{
    --canvas:#eef2f6;--dot:#cbd5e1;--bar:#ffffff;--bar2:#f8fafc;
    --border:#dbe2ea;--border2:#cbd5e1;
    --ink:#0f172a;--ink2:#475569;--ink3:#64748b;
    --blue:#0284c7;--blue-dk:#0369a1;--blue-bg:#e0f2fe;--blue-bd:#bae6fd;
    --green:#16a34a;--green-dk:#15803d;--green-bg:#dcfce7;--green-bd:#bbf7d0;
    --amber:#b45309;--amber-bg:#fef3c7;--amber-bd:#fde68a;
    --red:#b91c1c;--red-bg:#fee2e2;--red-bd:#fecaca;
    --mono:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;
    --sans:"Segoe UI",Inter,-apple-system,BlinkMacSystemFont,Roboto,sans-serif;
  }
  *{box-sizing:border-box}
  html,body{margin:0;min-height:100vh;font-family:var(--sans);font-size:13.5px;color:var(--ink);
    background-color:var(--canvas);
    background-image:radial-gradient(var(--dot) 1.1px, transparent 1.1px);
    background-size:24px 24px;}
  header.topbar{
    position:sticky;top:0;height:52px;background:var(--bar);border-bottom:1px solid var(--border);
    display:flex;align-items:center;justify-content:space-between;padding:0 16px;gap:12px;
    z-index:40;box-shadow:0 1px 3px rgba(15,23,42,.05);
  }
  .brand{display:flex;align-items:center;gap:10px;min-width:0}
  .fz-mark{
    width:32px;height:32px;border-radius:8px;flex-shrink:0;
    background:linear-gradient(135deg,#0284c7,#16a34a);color:#fff;
    display:grid;place-items:center;font-weight:800;font-family:var(--mono);font-size:12.5px;
    box-shadow:0 2px 6px rgba(2,132,199,.28);text-decoration:none;
  }
  .brand-title{font-weight:700;font-size:14.5px;letter-spacing:-.01em;white-space:nowrap}
  .brand-sub{font-size:10.5px;color:var(--ink3);font-family:var(--mono);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
  .nav-seg{display:flex;align-items:center;gap:2px;background:#f1f5f9;border:1px solid var(--border);border-radius:9px;padding:3px}
  .nav-seg a{
    padding:5px 11px;border-radius:6px;font-size:12px;font-weight:600;color:var(--ink2);
    text-decoration:none;white-space:nowrap;transition:.12s;
  }
  .nav-seg a:hover{color:var(--ink);background:rgba(255,255,255,.7)}
  .nav-seg a.active{background:#fff;color:var(--blue-dk);box-shadow:0 1px 2px rgba(15,23,42,.09)}
  .top-right{display:flex;align-items:center;gap:8px;flex-shrink:0}
  @media(max-width:760px){
    header.topbar{height:auto;flex-wrap:wrap;padding:8px 12px;gap:8px}
    .brand-sub{display:none}
    .nav-seg{order:3;width:100%;justify-content:center}
    .nav-seg a{flex:1;text-align:center;padding:5px 8px;font-size:11.5px}
    .top-right{gap:6px}
    #healthPill{display:none}
  }

  .wrap{max-width:1240px;margin:0 auto;padding:22px 20px 44px}
  .hero{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:flex-end;gap:14px;margin-bottom:18px}
  .hero h1{margin:0;font-size:24px;letter-spacing:-.025em;color:var(--ink)}
  .hero p{margin:4px 0 0;color:var(--ink2);max-width:680px;font-size:13.5px}
  .launch-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;margin-bottom:16px}
  @media(max-width:860px){.launch-grid{grid-template-columns:1fr}}
  .launch-card{
    background:var(--bar);border:1px solid var(--border);border-radius:12px;padding:15px 16px;
    display:flex;flex-direction:column;gap:8px;text-decoration:none;color:inherit;
    box-shadow:0 2px 8px rgba(15,23,42,.04);transition:.14s;
  }
  .launch-card:hover{border-color:var(--blue);box-shadow:0 8px 22px rgba(2,132,199,.12);transform:translateY(-1px)}
  .lc-top{display:flex;align-items:center;justify-content:space-between;gap:8px}
  .lc-icon{width:34px;height:34px;border-radius:9px;display:grid;place-items:center;background:var(--blue-bg);color:var(--blue-dk);border:1px solid var(--blue-bd)}
  .lc-icon.green{background:var(--green-bg);color:var(--green-dk);border-color:var(--green-bd)}
  .lc-icon.slate{background:#f1f5f9;color:var(--ink2);border-color:var(--border2)}
  .lc-title{font-weight:700;font-size:14.5px;color:var(--ink)}
  .lc-desc{font-size:12.5px;color:var(--ink2);line-height:1.45;flex:1}
  .lc-cta{font-size:12px;font-weight:700;color:var(--blue-dk);font-family:var(--mono)}
  .lc-cta.green{color:var(--green-dk)}

  .grid{display:grid;grid-template-columns:1.1fr 1fr;gap:14px;margin-bottom:14px}
  @media(max-width:900px){.grid{grid-template-columns:1fr}}
  .card{
    background:var(--bar);border:1px solid var(--border);border-radius:12px;overflow:hidden;
    box-shadow:0 2px 8px rgba(15,23,42,.04);
  }
  .card-hd{
    padding:10px 15px;background:var(--bar2);border-bottom:1px solid var(--border);
    display:flex;align-items:center;justify-content:space-between;gap:10px;
  }
  .card-hd h2{margin:0;font-size:13.5px;font-weight:700;color:var(--ink)}
  .card-body{padding:14px 15px}

  .drop{
    border:2px dashed var(--border2);border-radius:11px;padding:28px 16px;text-align:center;
    background:#f8fafc;cursor:pointer;transition:.14s;margin:10px 0 12px;
  }
  .drop:hover,.drop.over{border-color:var(--blue);background:var(--blue-bg)}
  .drop-icon{
    width:40px;height:40px;border-radius:10px;margin:0 auto 8px;display:grid;place-items:center;
    background:#fff;border:1px solid var(--border);color:var(--blue-dk);
  }

  .btn{
    background:#fff;border:1px solid var(--border2);color:var(--ink);padding:7px 12px;border-radius:8px;
    font-family:var(--sans);font-size:12px;font-weight:600;cursor:pointer;transition:.12s;
    text-decoration:none;display:inline-flex;align-items:center;gap:6px;white-space:nowrap;
  }
  .btn:hover{background:#f1f5f9;border-color:#94a3b8}
  .btn.pri{background:var(--green);color:#fff;border-color:var(--green-dk);box-shadow:0 1px 2px rgba(22,163,74,.28)}
  .btn.pri:hover{background:var(--green-dk);color:#fff}
  .btn.sky{background:var(--blue);color:#fff;border-color:var(--blue-dk)}
  .btn.sky:hover{background:var(--blue-dk);color:#fff}
  .btn.dng{background:#fff;color:var(--red);border-color:var(--red-bd)}
  .btn.dng:hover{background:var(--red-bg)}

  .row{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin:8px 0}
  .mono{font-family:var(--mono)}.muted{color:var(--ink2)}.dim{color:var(--ink3)}
  .ok{color:#15803d}.wa{color:#b45309}.er{color:#b91c1c}.cy{color:#0369a1}
  .t-ok{color:#4ade80}.t-wa{color:#fbbf24}.t-er{color:#fb7185}.t-cy{color:#38bdf8}.t-dim{color:#94a3b8}

  .pill{
    font-family:var(--mono);font-size:10.5px;padding:3px 8px;border-radius:999px;font-weight:700;
    background:var(--green-bg);color:var(--green-dk);border:1px solid var(--green-bd);white-space:nowrap;
  }
  .pill.off{background:#f1f5f9;color:var(--ink3);border-color:var(--border2)}
  .pill.info{background:var(--blue-bg);color:var(--blue-dk);border-color:var(--blue-bd)}
  .pill.warn{background:var(--amber-bg);color:var(--amber);border-color:var(--amber-bd)}
  .pill.fail{background:var(--red-bg);color:var(--red);border-color:var(--red-bd)}

  .term{
    background:#0f172a;color:#e2e8f0;border:1px solid #334155;border-radius:9px;
    padding:10px 12px;font-family:var(--mono);font-size:11.5px;height:192px;overflow:auto;
    line-height:1.48;margin-top:10px;
  }
  #upResult{
    margin-top:10px;padding:11px 12px;border-radius:10px;background:#f8fafc;
    border:1px solid var(--border);display:none;font-family:var(--mono);font-size:12px;
  }

  .chips-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(122px,1fr));gap:8px}
  .chip-tile{
    border:1px solid var(--border);border-radius:9px;padding:9px 10px;background:#fff;
    display:flex;flex-direction:column;gap:4px;
  }
  .chip-tile .nm{font-family:var(--mono);font-weight:700;font-size:12px;color:var(--ink)}
  .chip-tile .sz{font-family:var(--mono);font-size:10.5px;color:var(--ink3)}
  .tc-row{display:flex;flex-wrap:wrap;gap:6px}
  svg.ico{width:17px;height:17px;stroke:currentColor;fill:none;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}
</style>
</head>
<body>
<header class="topbar">
  <div class="brand">
    <a class="fz-mark" href="/" title="FabZero Home">FZ</a>
    <div>
      <div class="brand-title">FabZero Studio</div>
      <div class="brand-sub">v__VER__ · AGPL-3.0 · 100% Offline PCB Lab</div>
    </div>
  </div>
  <nav class="nav-seg" aria-label="FabZero views">
    <a class="active" href="/">Studio</a>
    <a href="/api/demo/report">Inspector &amp; 3D</a>
    <a href="/workbench">Circuits</a>
  </nav>
  <div class="top-right">
    <span class="pill" id="healthPill">Checking…</span>
    <a class="btn pri" href="/workbench">Open Circuits</a>
  </div>
</header>

<div class="wrap">
  <div class="hero">
    <div>
      <h1>Design, inspect, wire &amp; test PCBs before fabrication.</h1>
      <p>Upload any KiCad 7/8 project for automated safety linting, 2D/3D layer inspection, live WASM peripheral HIL, and Tinkercad-style circuit prototyping — or export a native <code>.vlx</code> project straight into Velxio QEMU.</p>
    </div>
    <div class="row" style="margin:0">
      <a class="btn sky" href="/api/demo/vlx" download>⬇ RoboESP-S3.vlx</a>
      <a class="btn" href="/api/demo/report">Demo Inspector</a>
    </div>
  </div>

  <section class="launch-grid">
    <a class="launch-card" href="/workbench">
      <div class="lc-top">
        <div class="lc-icon green"><svg class="ico" viewBox="0 0 24 24"><rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/><path d="M10 6.5h4a2.5 2.5 0 0 1 2.5 2.5v5"/><path d="M6.5 10v4A2.5 2.5 0 0 0 9 16.5h5"/></svg></div>
        <span class="pill">Interactive</span>
      </div>
      <div class="lc-title">Circuits Workbench</div>
      <div class="lc-desc">Wire motors, servos, sensors, LEDs, and a half-size breadboard onto the real RoboESP-S3 v5.0 PCB. Edit code, check shorts, and run 7 live WASM chips.</div>
      <div class="lc-cta green">Launch /workbench →</div>
    </a>
    <a class="launch-card" href="/api/demo/report">
      <div class="lc-top">
        <div class="lc-icon"><svg class="ico" viewBox="0 0 24 24"><path d="M12 2L2 7l10 5 10-5-10-5z"/><path d="M2 17l10 5 10-5"/><path d="M2 12l10 5 10-5"/></svg></div>
        <span class="pill info">2D + 3D</span>
      </div>
      <div class="lc-title">Inspector, 3D Twin &amp; Power Lab</div>
      <div class="lc-desc">Pan/zoom all 6 copper layers, resolve I2C straps, run BMS UVLO/OC &amp; DRV8833 stall fault injection on a live oscilloscope, and orbit the exploded 3D PCB twin.</div>
      <div class="lc-cta">Open Inspector →</div>
    </a>
    <a class="launch-card" href="/api/demo/vlx" download>
      <div class="lc-top">
        <div class="lc-icon slate"><svg class="ico" viewBox="0 0 24 24"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg></div>
        <span class="pill off">ESP32-S3 QEMU</span>
      </div>
      <div class="lc-title">Velxio Native Project (.vlx)</div>
      <div class="lc-desc">Download the validated <code>velxio-project</code> bundle with embedded <code>main.cpp</code>, OLED/IMU/ToF/SD/NeoPixel wiring, and import directly into Velxio (<code>localhost:3080</code>).</div>
      <div class="lc-cta">Download .vlx →</div>
    </a>
  </section>

  <div class="grid">
    <section class="card">
      <div class="card-hd">
        <h2>Inspect Any KiCad Project</h2>
        <span class="pill off">KiCad 7 / 8</span>
      </div>
      <div class="card-body">
        <div class="muted" style="font-size:12.5px">Drop a <code>.kicad_pcb</code> (plus optional <code>.kicad_sch</code> files) to parse, run pre-fab safety checks, and open its daylight Inspector &amp; 3D Twin.</div>
        <div class="drop" id="dropZone">
          <div class="drop-icon"><svg class="ico" viewBox="0 0 24 24"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="17 8 12 3 7 8"/><line x1="12" y1="3" x2="12" y2="15"/></svg></div>
          <div style="font-size:14px;font-weight:700;margin-bottom:3px">Drag &amp; drop KiCad files here, or click to browse</div>
          <div class="dim mono" style="font-size:11px">Accepts .kicad_pcb, .kicad_sch, .kicad_pro (up to 20 MB)</div>
          <input type="file" id="fileInput" multiple accept=".kicad_pcb,.kicad_sch,.kicad_pro" style="display:none">
        </div>
        <div class="row" style="margin:0;justify-content:space-between">
          <span class="dim mono" style="font-size:11px">Zero KiCad install needed · pure Python parser</span>
          <a class="btn" href="/api/demo/report">Try RoboESP-S3 v5.0 Demo</a>
        </div>
        <div id="upResult"></div>
      </div>
    </section>

    <section class="card">
      <div class="card-hd">
        <h2>Dual-Brain Console (ESP32-S3 &harr; Raspberry Pi)</h2>
        <span class="pill off" id="piState">OFF</span>
      </div>
      <div class="card-body">
        <div class="dim mono" style="font-size:11px">UART1 @ 921,600 baud · IO6 &rarr; GPIO26 (PI_SHUTDOWN) · IO7 &larr; GPIO19 (PI_ALIVE)</div>
        <div class="row" style="margin-top:9px">
          <span class="pill off" id="piAlive">PI_ALIVE: LOW</span>
          <span class="pill off" id="piShut">PI_SHUTDOWN: LOW</span>
          <span class="mono muted" id="piV5" style="font-size:11.5px">+5V_PI: 0.00V</span>
        </div>
        <div class="row">
          <button class="btn pri" id="dbBoot">Boot Pi</button>
          <button class="btn" id="dbPing">Send Ping</button>
          <button class="btn" id="dbShut">Safe Shutdown</button>
          <button class="btn dng" id="dbCut">Cut +5V_PI</button>
          <button class="btn" id="dbReset">Reset</button>
        </div>
        <div class="term" id="dbLog"></div>
      </div>
    </section>
  </div>

  <div class="grid" style="margin-bottom:0">
    <section class="card">
      <div class="card-hd">
        <h2>Wave-1 Virtual Chip Pack (C99 &rarr; WASM)</h2>
        <span class="pill info" id="chipCount">Loading…</span>
      </div>
      <div class="card-body">
        <div class="chips-grid" id="chipsGrid"></div>
      </div>
    </section>

    <section class="card">
      <div class="card-hd">
        <h2>Local Host Toolchains</h2>
        <span class="pill off">Detected</span>
      </div>
      <div class="card-body">
        <div class="tc-row" id="tcRow"></div>
        <div class="muted" style="font-size:12px;margin-top:10px;line-height:1.5">
          Full Xtensa <code>ESP32-S3</code> firmware compilation &amp; QEMU runs via Velxio Docker (<code>ghcr.io/davidmonterocrespo24/velxio:master</code> on <code>localhost:3080</code>). Export <code>RoboESP-S3.vlx</code> above and import it there.
        </div>
        <div class="row" style="margin-top:10px;margin-bottom:0">
          <a class="btn sky" href="http://localhost:3080" target="_blank" rel="noopener">Open Local Velxio (:3080)</a>
          <a class="btn" href="/api/demo/vlx" download>Download .vlx</a>
        </div>
      </div>
    </section>
  </div>
</div>

<script>
(() => {
  const esc = s => String(s ?? "").replace(/[&<>"']/g, m => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"})[m]);

  fetch("/api/health").then(r => r.json()).then(d => {
    document.getElementById("healthPill").textContent = `${d.catalog_parts} parts · ${d.chips_wasm} WASM ready`;
  }).catch(() => {
    const p = document.getElementById("healthPill"); p.textContent = "API Error"; p.className = "pill fail";
  });

  fetch("/api/chips").then(r => r.json()).then(d => {
    const list = d.chips || [];
    document.getElementById("chipCount").textContent = `${list.filter(c=>c.wasm).length}/${list.length} WASM`;
    document.getElementById("chipsGrid").innerHTML = list.map(c =>
      `<div class="chip-tile"><div style="display:flex;justify-content:space-between;align-items:center"><span class="nm">${esc(c.name.toUpperCase())}</span><span class="pill ${c.wasm?'':'warn'}" style="padding:1px 6px;font-size:9.5px">${c.wasm?'WASM':'C99'}</span></div><div class="sz">${c.wasm ? (c.wasm_bytes/1024).toFixed(1)+' KB' : 'source only'}</div></div>`
    ).join("");
  });

  fetch("/api/toolchains").then(r => r.json()).then(tc => {
    document.getElementById("tcRow").innerHTML = Object.entries(tc).map(([k,v]) =>
      `<span class="pill ${v?'':'off'}">${esc(k)}: ${v?'found':'not installed'}</span>`
    ).join("");
  });

  // File upload / drag-and-drop
  const dz = document.getElementById("dropZone");
  const fi = document.getElementById("fileInput");
  const res = document.getElementById("upResult");
  dz.onclick = () => fi.click();
  dz.ondragover = e => { e.preventDefault(); dz.classList.add("over"); };
  dz.ondragleave = () => dz.classList.remove("over");
  dz.ondrop = e => { e.preventDefault(); dz.classList.remove("over"); handleFiles(e.dataTransfer.files); };
  fi.onchange = () => handleFiles(fi.files);

  async function handleFiles(fileList) {
    if (!fileList || !fileList.length) return;
    res.style.display = "block";
    res.innerHTML = `<span class="cy">Parsing ${fileList.length} file(s)…</span>`;
    const files = [];
    for (const f of fileList) files.push({ name: f.name, content: await f.text() });
    const r = await fetch("/api/inspect", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ files })
    });
    const d = await r.json();
    if (!r.ok) {
      res.innerHTML = `<span class="er">ERROR: ${esc(d.error || "Inspection failed")}</span>`;
      return;
    }
    const s = d.summary;
    const cls = s.fail > 0 ? "er" : (s.warn > 0 ? "wa" : "ok");
    res.innerHTML = `<div style="margin-bottom:4px"><strong class="${cls}">${esc(d.project)}</strong> · ${s.pass} PASS | ${s.warn} WARN | ${s.fail} FAIL</div>` +
      `<div class="muted" style="font-size:11px;margin-bottom:8px">${d.component_count} components · ${d.net_count} nets · ${d.i2c_count} I2C devices</div>` +
      `<a class="btn sky" href="${esc(d.report_url)}">Open Inspector &amp; 3D Twin →</a>`;
  }

  // Dual-Brain Console
  function renderDB(st) {
    const pSt = document.getElementById("piState");
    pSt.textContent = st.pi_state;
    pSt.className = "pill " + (st.pi_state === "RUNNING" ? "" : (st.pi_state === "OFF" || st.pi_state === "HALTED" ? "off" : "warn"));
    const pAl = document.getElementById("piAlive");
    pAl.textContent = "PI_ALIVE: " + (st.pi_alive_pin ? "HIGH" : "LOW");
    pAl.className = "pill " + (st.pi_alive_pin ? "" : "off");
    const pSh = document.getElementById("piShut");
    pSh.textContent = "PI_SHUTDOWN: " + (st.pi_shutdown_pin ? "HIGH" : "LOW");
    pSh.className = "pill " + (st.pi_shutdown_pin ? "warn" : "off");
    document.getElementById("piV5").textContent = `+5V_PI: ${Number(st.pi_v5).toFixed(2)}V` + (st.unsafe_cuts ? ` · UNSAFE CUTS: ${st.unsafe_cuts}` : "");
    const logEl = document.getElementById("dbLog");
    logEl.innerHTML = (st.uart_log || []).map(x => {
      const col = x.dir === "WARN" ? "t-er" : (x.dir === "PI->S3" ? "t-ok" : (x.dir === "S3->PI" ? "t-cy" : "t-dim"));
      return `<div><span class="t-dim">${esc(x.t)}</span> <strong class="${col}">[${esc(x.dir)}]</strong> ${esc(x.msg)}</div>`;
    }).join("") || `<div class="t-dim">Pi powered off. Click "Boot Pi" to start dual-brain link.</div>`;
    logEl.scrollTop = logEl.scrollHeight;
  }

  async function dbAction(action, payload={}) {
    const r = await fetch("/api/dual-brain", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ action, payload })
    });
    const d = await r.json();
    renderDB(d.state);
  }
  document.getElementById("dbBoot").onclick = () => dbAction("boot");
  document.getElementById("dbPing").onclick = () => dbAction("send", { cmd: "ping" });
  document.getElementById("dbShut").onclick = () => dbAction("shutdown");
  document.getElementById("dbCut").onclick = () => dbAction("power_off");
  document.getElementById("dbReset").onclick = () => dbAction("reset");
  dbAction("status");
})();
</script>
</body>
</html>
"""


class StudioState:
    def __init__(self, catalog_path: Optional[Path] = None, demo_kicad_dir: Optional[Path] = None) -> None:
        self.catalog_path = catalog_path or default_catalog_path()
        self.demo_kicad_dir = demo_kicad_dir or (Path(__file__).resolve().parent.parent / "examples" / "roboesp_s3_v5" / "kicad")
        self.lock = threading.Lock()
        self.reports: "OrderedDict[str, str]" = OrderedDict()
        self.demo_html_cache: Optional[str] = None
        self.dual_brain = DualBrainState()
        self.dual_brain.pi_power_ok = False
        self.dual_brain.pi_v5 = 0.0

    def store_report(self, html_doc: str) -> str:
        rid = uuid.uuid4().hex[:12]
        with self.lock:
            self.reports[rid] = html_doc
            while len(self.reports) > 10:
                self.reports.popitem(last=False)
        return rid

    def get_report(self, rid: str) -> Optional[str]:
        with self.lock:
            return self.reports.get(rid)

    def get_demo_report(self) -> str:
        with self.lock:
            if self.demo_html_cache is not None:
                return self.demo_html_cache
        board = load_kicad_project(self.demo_kicad_dir, catalog_path=self.catalog_path)
        safety = run_safety_lint(board, catalog_path=self.catalog_path)
        velxio = build_velxio_board(board, safety, catalog_path=self.catalog_path)
        wokwi = build_wokwi_diagram(board, catalog_path=self.catalog_path)
        html_doc = build_html_report(board, safety, velxio=velxio, wokwi=wokwi)
        with self.lock:
            self.demo_html_cache = html_doc
        return html_doc


def _chip_inventory() -> list:
    chips_dir = Path(__file__).resolve().parent.parent / "chips"
    items = []
    if chips_dir.is_dir():
        for d in sorted(p for p in chips_dir.iterdir() if p.is_dir() and p.name not in ("common", "tests")):
            c = (d / f"{d.name}.chip.c").is_file()
            j = (d / f"{d.name}.chip.json").is_file()
            w = d / f"{d.name}.chip.wasm"
            if c or j:
                items.append({
                    "name": d.name,
                    "src": c,
                    "manifest": j,
                    "wasm": w.is_file(),
                    "wasm_bytes": w.stat().st_size if w.is_file() else 0,
                })
    return items


def _make_handler(state: StudioState):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args) -> None:
            return  # keep console clean

        def _send(self, code: int, body: bytes, ctype: str) -> None:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _send_json(self, code: int, obj: object) -> None:
            self._send(code, json.dumps(obj).encode("utf-8"), "application/json; charset=utf-8")

        def do_GET(self) -> None:
            path = self.path.split("?", 1)[0]
            if path == "/" or path == "/index.html":
                self._send(HTTPStatus.OK, _LANDING_HTML.replace("__VER__", __version__).encode("utf-8"), "text/html; charset=utf-8")
                return
            if path.startswith("/static/"):
                static_dir = (Path(__file__).resolve().parent / "static").resolve()
                fname = path[len("/static/"):]
                if "/" in fname or "\\" in fname or ".." in fname or not fname:
                    self._send_json(HTTPStatus.FORBIDDEN, {"error": "forbidden"})
                    return
                target = (static_dir / fname).resolve()
                if target.parent != static_dir or not target.is_file():
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "not_found"})
                    return
                ctype = {
                    ".js": "application/javascript; charset=utf-8",
                    ".png": "image/png",
                    ".svg": "image/svg+xml",
                    ".css": "text/css; charset=utf-8",
                    ".wasm": "application/wasm",
                }.get(target.suffix.lower(), "application/octet-stream")
                self._send(HTTPStatus.OK, target.read_bytes(), ctype)
                return
            if path == "/api/health":
                chips = _chip_inventory()
                cat = load_catalog(state.catalog_path).get("parts", {})
                self._send_json(HTTPStatus.OK, {
                    "status": "ok",
                    "version": __version__,
                    "catalog_parts": len(cat),
                    "chips_total": len(chips),
                    "chips_wasm": sum(1 for c in chips if c["wasm"]),
                })
                return
            if path == "/api/chips":
                self._send_json(HTTPStatus.OK, {"chips": _chip_inventory()})
                return
            if path == "/api/toolchains":
                self._send_json(HTTPStatus.OK, {
                    "arduino-cli": shutil.which("arduino-cli") is not None,
                    "platformio": shutil.which("pio") is not None,
                    "qemu-xtensa": shutil.which("qemu-system-xtensa") is not None,
                    "docker": shutil.which("docker") is not None,
                })
                return
            if path == "/api/velxio/status":
                vx = os.environ.get("FABZERO_VELXIO_URL", "http://127.0.0.1:3080").rstrip("/")
                try:
                    with urllib.request.urlopen(f"{vx}/health", timeout=1.5) as resp:
                        ok = resp.status == 200
                    self._send_json(HTTPStatus.OK, {"online": ok, "url": vx})
                except Exception:
                    self._send_json(HTTPStatus.OK, {"online": False, "url": vx})
                return
            if path.startswith("/api/velxio/compile/"):
                jid = path[len("/api/velxio/compile/"):]
                if not re.fullmatch(r"[a-f0-9]{16,64}", jid):
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "invalid_job_id"})
                    return
                vx = os.environ.get("FABZERO_VELXIO_URL", "http://127.0.0.1:3080").rstrip("/")
                try:
                    with urllib.request.urlopen(f"{vx}/api/compile/status/{jid}", timeout=10) as resp:
                        data = json.loads(resp.read().decode("utf-8"))
                    res = data.get("result") or {}
                    bin_b64 = res.get("binary_content") or res.get("hex_content") or ""
                    self._send_json(HTTPStatus.OK, {
                        "state": data.get("state"),
                        "stage": data.get("stage"),
                        "progress": data.get("progress") or 0,
                        "build_seconds": data.get("build_seconds") or 0,
                        "success": bool(res.get("success")),
                        "binary_type": res.get("binary_type"),
                        "binary_bytes": (len(bin_b64) * 3) // 4 if bin_b64 else 0,
                        "stderr": (res.get("stderr") or "")[-2500:],
                        "error": data.get("error") or res.get("error") or "",
                        "stdout_tail": "\n".join((data.get("stdout") or "").splitlines()[-12:]),
                    })
                except urllib.error.HTTPError as exc:
                    self._send_json(exc.code, {"error": f"velxio_http_{exc.code}"})
                except Exception as exc:
                    self._send_json(HTTPStatus.BAD_GATEWAY, {"error": str(exc)})
                return
            if path == "/workbench" or path == "/workbench/":
                html_doc = build_workbench_html(__version__)
                self._send(HTTPStatus.OK, html_doc.encode("utf-8"), "text/html; charset=utf-8")
                return
            if path == "/api/sim":
                self._send_json(HTTPStatus.OK, {"scenarios": run_default_scenarios()})
                return
            if path == "/api/demo/report":
                html_doc = state.get_demo_report()
                self._send(HTTPStatus.OK, html_doc.encode("utf-8"), "text/html; charset=utf-8")
                return
            if path == "/api/demo/vlx":
                board = load_kicad_project(state.demo_kicad_dir, catalog_path=state.catalog_path)
                safety = run_safety_lint(board, catalog_path=state.catalog_path)
                velxio = build_velxio_board(board, safety, catalog_path=state.catalog_path)
                wokwi = build_wokwi_diagram(board, catalog_path=state.catalog_path)
                fw = state.demo_kicad_dir.parent / "firmware" / "main.cpp"
                vlx = build_velxio_vlx(board, safety, wokwi, velxio, firmware_path=fw if fw.is_file() else None)
                body = dump_velxio_vlx(vlx).encode("utf-8")
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Disposition", f'attachment; filename="{board["project"]}.vlx"')
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            if path.startswith("/api/reports/"):
                rid = path[len("/api/reports/"):]
                doc = state.get_report(rid)
                if doc is None:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "report_not_found"})
                    return
                self._send(HTTPStatus.OK, doc.encode("utf-8"), "text/html; charset=utf-8")
                return
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "not_found"})

        def do_POST(self) -> None:
            path = self.path.split("?", 1)[0]
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length > 20 * 1024 * 1024:
                    self._send_json(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {"error": "payload_too_large"})
                    return
                raw = self.rfile.read(length) if length > 0 else b"{}"
                body = json.loads(raw.decode("utf-8"))
            except (ValueError, UnicodeDecodeError):
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "invalid_json"})
                return

            if path == "/api/inspect":
                files = body.get("files") or []
                if not isinstance(files, list) or not files:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "No files uploaded"})
                    return
                try:
                    with tempfile.TemporaryDirectory() as tmp:
                        tdir = Path(tmp)
                        for f in files:
                            fname = Path(str(f.get("name", ""))).name
                            if not fname.endswith((".kicad_pcb", ".kicad_sch", ".kicad_pro")):
                                continue
                            (tdir / fname).write_text(str(f.get("content", "")), encoding="utf-8")
                        board = load_kicad_project(tdir, catalog_path=state.catalog_path)
                        safety = run_safety_lint(board, catalog_path=state.catalog_path)
                        velxio = build_velxio_board(board, safety, catalog_path=state.catalog_path)
                        wokwi = build_wokwi_diagram(board, catalog_path=state.catalog_path)
                        html_doc = build_html_report(board, safety, velxio=velxio, wokwi=wokwi)
                        rid = state.store_report(html_doc)
                    self._send_json(HTTPStatus.OK, {
                        "id": rid,
                        "project": board["project"],
                        "component_count": board["component_count"],
                        "net_count": board["net_count"],
                        "i2c_count": len(safety["i2c_devices"]),
                        "summary": safety["summary"],
                        "report_url": f"/api/reports/{rid}",
                    })
                except Exception as exc:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
                return

            if path == "/api/velxio/compile":
                allowed_fqbns = {
                    "arduino:avr:uno", "arduino:avr:nano", "arduino:avr:mega", "arduino:avr:leonardo",
                    "arduino:avr:pro", "esp32:esp32:esp32", "esp32:esp32:esp32s3", "esp32:esp32:esp32c3",
                    "rp2040:rp2040:rpipico", "rp2040:rp2040:rpipicow",
                }
                fqbn = str(body.get("board_fqbn", ""))
                code = str(body.get("code", ""))
                fname = Path(str(body.get("filename", "sketch.ino"))).name
                if fqbn not in allowed_fqbns:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": f"Unsupported FQBN: {fqbn}"})
                    return
                if not code.strip() or len(code) > 262144:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Code empty or too large"})
                    return
                if not fname.endswith((".ino", ".cpp", ".c", ".h")):
                    fname = "sketch.ino"
                vx = os.environ.get("FABZERO_VELXIO_URL", "http://127.0.0.1:3080").rstrip("/")
                payload = json.dumps({"files": [{"name": fname, "content": code}], "board_fqbn": fqbn}).encode("utf-8")
                try:
                    req = urllib.request.Request(f"{vx}/api/compile/start", data=payload, headers={"Content-Type": "application/json"}, method="POST")
                    with urllib.request.urlopen(req, timeout=15) as resp:
                        data = json.loads(resp.read().decode("utf-8"))
                    self._send_json(HTTPStatus.OK, data)
                except urllib.error.HTTPError as exc:
                    self._send_json(exc.code, {"error": exc.read().decode("utf-8", "replace")[:400]})
                except Exception as exc:
                    self._send_json(HTTPStatus.BAD_GATEWAY, {"error": f"Velxio unreachable at {vx}: {exc}"})
                return

            if path == "/api/dual-brain":
                act = str(body.get("action", "status"))
                payload = body.get("payload") if isinstance(body.get("payload"), dict) else {}
                with state.lock:
                    db = state.dual_brain
                    if act == "boot":
                        db.power_on(5.078)
                        for _ in range(3):
                            db.tick(1.0)
                    elif act == "send":
                        db.send_json(payload)
                    elif act == "shutdown":
                        db.request_shutdown()
                        for _ in range(3):
                            db.tick(1.0)
                    elif act == "power_off":
                        db.power_off(0.0)
                    elif act == "reset":
                        state.dual_brain = DualBrainState()
                        state.dual_brain.pi_power_ok = False
                        state.dual_brain.pi_v5 = 0.0
                        db = state.dual_brain
                    snap = db.to_dict()
                self._send_json(HTTPStatus.OK, {"state": snap})
                return

            self._send_json(HTTPStatus.NOT_FOUND, {"error": "not_found"})

    return Handler


def create_server(
    host: str = "127.0.0.1",
    port: int = 8765,
    catalog_path: Optional[Path] = None,
    demo_kicad_dir: Optional[Path] = None,
) -> Tuple[ThreadingHTTPServer, StudioState]:
    state = StudioState(catalog_path=catalog_path, demo_kicad_dir=demo_kicad_dir)
    srv = ThreadingHTTPServer((host, port), _make_handler(state))
    return srv, state


def serve_forever(host: str = "127.0.0.1", port: int = 8765, catalog_path: Optional[Path] = None) -> int:
    srv, _ = create_server(host=host, port=port, catalog_path=catalog_path)
    print(f"FabZero v{__version__} Studio listening at http://{host}:{port}  (AGPL-3.0, Ctrl+C to stop)")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down FabZero Studio...")
    finally:
        srv.server_close()
    return 0
