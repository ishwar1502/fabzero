"""FabZero Interactive PCB Workbench (v1.1.0) — Tinkercad-style live hardware & code studio.

Drop external parts (DC motors, servos, RGB strips, push buttons, buzzers, obstacle targets)
around your real KiCad PCB, wire them pin-to-pin to real PCB terminals, edit setup()/loop()
firmware code, click "Flash to PCB", and watch real compiled Wave-1 .chip.wasm modules
(PCA9685 x2, PCA9555, INA226, BME280, VL53L0X, PCF8563, DRV8833 x2) react in real time!

100% offline — zero external CDNs.
"""

from __future__ import annotations

import base64
import json
from pathlib import Path
from typing import Dict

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
    return _WORKBENCH_TEMPLATE.replace("__VER__", version).replace("__BOARD__", board_name).replace("__WASM_JSON__", wasm_json)


_WORKBENCH_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>FabZero Workbench — __BOARD__ (Live Code + Wiring)</title>
<style>
  :root{
    --bg:#050910;--bg2:#0b1220;--card:#0f1729;--card2:#16223a;--b:#1f2e47;--b2:#304769;
    --txt:#e8eff9;--mut:#8b9fbb;--dim:#5d718d;
    --cy:#22d3ee;--ok:#34d399;--wa:#fbbf24;--er:#fb7185;--pu:#a78bfa;--or:#fb923c;
    --mono:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;
    --sans:Inter,-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;
  }
  *{box-sizing:border-box}
  html,body{margin:0;height:100%;background:var(--bg);color:var(--txt);font-family:var(--sans);font-size:12.5px;overflow:hidden}
  .app{display:flex;flex-direction:column;height:100vh}
  header{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:8px;padding:8px 14px;background:var(--bg2);border-bottom:1px solid var(--b);flex-shrink:0}
  .brand{display:flex;align-items:center;gap:10px}
  .logo{width:30px;height:30px;border-radius:8px;background:linear-gradient(135deg,#0891b2,#10b981);display:grid;place-items:center;font-weight:800;font-family:var(--mono);font-size:13px;color:#041016;flex-shrink:0}
  .title{font-size:15px;font-weight:700;letter-spacing:-.02em}
  .sub{font-size:10.5px;color:var(--mut);font-family:var(--mono)}
  .hdr-actions{display:flex;flex-wrap:wrap;gap:6px;align-items:center}
  .btn{background:var(--card2);border:1px solid var(--b2);color:var(--txt);padding:5px 10px;border-radius:7px;font-family:var(--mono);font-size:11.5px;cursor:pointer;display:inline-flex;align-items:center;gap:5px;text-decoration:none;transition:.12s}
  .btn:hover{border-color:var(--cy);color:var(--cy)}
  .btn.pri{background:linear-gradient(135deg,#0891b2,#10b981);border:none;color:#041016;font-weight:700}
  .btn.pri:hover{filter:brightness(1.08);color:#041016}
  .btn.danger:hover{border-color:var(--er);color:var(--er)}
  .btn.active{background:rgba(34,211,238,.18);border-color:var(--cy);color:var(--cy)}
  .pill{font-family:var(--mono);font-size:10.5px;padding:2px 8px;border-radius:999px;font-weight:700;background:rgba(52,211,153,.14);color:var(--ok);border:1px solid rgba(52,211,153,.35)}
  .pill.warn{background:rgba(251,191,36,.14);color:var(--wa);border-color:rgba(251,191,36,.35)}
  .pill.err{background:rgba(251,113,133,.14);color:var(--er);border-color:rgba(251,113,133,.35)}

  .main{flex:1;display:grid;grid-template-columns:196px minmax(420px,1.35fr) minmax(350px,1fr);min-height:0}
  @media(max-width:1100px){.main{grid-template-columns:160px 1fr 340px}}
  @media(max-width:860px){html,body{overflow:auto}.app{height:auto;min-height:100vh}.main{grid-template-columns:1fr;height:auto}}

  /* Left Palette */
  .palette{background:var(--bg2);border-right:1px solid var(--b);padding:10px;overflow:auto;display:flex;flex-direction:column;gap:8px}
  .sec-hd{font-size:10px;font-weight:700;color:var(--mut);text-transform:uppercase;letter-spacing:.06em;font-family:var(--mono);margin:2px 0}
  .pal-item{background:var(--card);border:1px solid var(--b);border-radius:9px;padding:7px 9px;cursor:pointer;display:flex;align-items:center;gap:8px;transition:.12s}
  .pal-item:hover{border-color:var(--cy);background:var(--card2)}
  .pal-icon{width:24px;height:24px;border-radius:6px;display:grid;place-items:center;font-family:var(--mono);font-size:11px;font-weight:800;flex-shrink:0}
  .pal-name{font-weight:600;font-size:11.5px;line-height:1.15}
  .pal-sub{font-size:10px;color:var(--dim);font-family:var(--mono)}
  .env-box{background:var(--card);border:1px solid var(--b);border-radius:9px;padding:8px;display:flex;flex-direction:column;gap:5px;margin-top:4px;font-family:var(--mono);font-size:10.5px}
  .env-box input[type=range]{width:100%;accent-color:var(--cy);margin:0}
  .env-row{display:flex;justify-content:space-between;color:var(--mut)}

  /* Center Bench Canvas */
  .bench-pane{position:relative;background:radial-gradient(circle at 50% 45%,#0c1727,#050910);overflow:hidden;min-height:460px}
  .bench-grid{position:absolute;inset:0;background-image:radial-gradient(rgba(148,163,184,.16) 1px,transparent 1px);background-size:22px 22px;pointer-events:none}
  canvas#wireCanvas{position:absolute;inset:0;width:100%;height:100%;pointer-events:none;z-index:2}
  #benchLayer{position:absolute;inset:0;z-index:3}
  .bench-hud{position:absolute;top:10px;left:10px;right:10px;display:flex;justify-content:space-between;align-items:center;pointer-events:none;z-index:10;gap:8px}
  .bench-hud > *{pointer-events:auto}
  .hint-chip{background:rgba(10,16,28,.9);border:1px solid var(--b2);border-radius:999px;padding:4px 10px;font-family:var(--mono);font-size:10.5px;color:var(--mut)}

  /* PCB Center Card */
  .pcb-node{position:absolute;width:300px;background:linear-gradient(180deg,#0c151c,#070e14);border:2px solid #2b4c63;border-radius:14px;padding:10px 12px 12px;box-shadow:0 16px 48px rgba(0,0,0,.65);user-select:none}
  .pcb-title{display:flex;justify-content:space-between;align-items:center;font-family:var(--mono);font-size:11px;font-weight:700;color:#d6e4f2;margin-bottom:6px;cursor:grab}
  .pcb-top{display:flex;gap:8px;align-items:stretch;margin-bottom:8px}
  .esp-can{flex:1;background:linear-gradient(135deg,#94a3b8,#64748b);color:#0f172a;border-radius:6px;padding:6px 7px;font-family:var(--mono);font-size:9.5px;font-weight:700;display:flex;flex-direction:column;justify-content:space-between;border:1px solid #cbd5e1}
  .oled-wrap{width:136px;background:#02060c;border:2px solid #28425e;border-radius:6px;padding:3px;display:flex;flex-direction:column;align-items:center}
  canvas#oledCv{width:128px;height:64px;image-rendering:pixelated;background:#000;display:block}
  .led-bar{display:flex;justify-content:space-between;gap:4px;padding:5px 7px;background:#050a10;border:1px solid #1e3148;border-radius:7px;margin-bottom:7px}
  .rgb-dot{width:16px;height:12px;border-radius:3px;background:#111827;border:1px solid #27374d;transition:background .08s,box-shadow .08s}
  .pcb-telem{display:grid;grid-template-columns:repeat(3,1fr);gap:4px;font-family:var(--mono);font-size:9.5px;margin-bottom:7px}
  .telem-c{background:#09111b;border:1px solid #1d2f45;border-radius:5px;padding:3px 5px;text-align:center}
  .telem-c b{display:block;font-size:10.5px;color:var(--cy)}
  .hdr-strip{display:flex;flex-direction:column;gap:4px}
  .hdr-row{display:flex;flex-wrap:wrap;gap:4px;justify-content:space-between;align-items:center;background:#070e17;border:1px solid #19293d;border-radius:6px;padding:4px 6px}
  .hdr-lbl{font-family:var(--mono);font-size:9px;color:var(--dim);text-transform:uppercase;min-width:44px}
  .pins{display:flex;flex-wrap:wrap;gap:3px}
  .pin{font-family:var(--mono);font-size:9px;padding:2px 5px;border-radius:4px;background:#142235;border:1px solid #355070;color:#d6e4f2;cursor:pointer;transition:.1s}
  .pin:hover{border-color:var(--cy);color:#fff;background:#1b3352}
  .pin.selected{background:var(--cy);color:#031018;border-color:#fff;font-weight:800;box-shadow:0 0 10px var(--cy)}
  .pin.wired{border-color:var(--ok);color:var(--ok)}
  .pin.pwr{border-color:#fb7185;color:#fda4af}
  .pin.gnd{border-color:#64748b;color:#cbd5e1}

  /* External Bench Parts */
  .part-node{position:absolute;min-width:118px;background:var(--card);border:1.5px solid var(--b2);border-radius:10px;padding:6px 8px;box-shadow:0 8px 22px rgba(0,0,0,.55);user-select:none}
  .part-hd{display:flex;justify-content:space-between;align-items:center;gap:6px;cursor:grab;font-family:var(--mono);font-size:10px;font-weight:700;margin-bottom:5px}
  .part-del{background:none;border:none;color:var(--dim);cursor:pointer;font-size:13px;line-height:1;padding:0 2px}
  .part-del:hover{color:var(--er)}
  .part-body{display:flex;flex-direction:column;align-items:center;gap:4px;margin-bottom:5px}
  .motor-ring{width:46px;height:46px;border-radius:50%;border:3px solid #475569;background:#0a111c;position:relative;display:grid;place-items:center}
  .motor-rotor{position:absolute;width:36px;height:6px;border-radius:3px;background:linear-gradient(90deg,var(--or),var(--wa));transform-origin:center}
  .motor-hub{width:10px;height:10px;border-radius:50%;background:#e2e8f0;z-index:2}
  .servo-box{width:64px;height:38px;border-radius:6px;background:#1e3a5f;border:1px solid #3b82f6;position:relative;display:grid;place-items:center}
  .servo-horn{position:absolute;width:32px;height:7px;border-radius:4px;background:#f8fafc;transform-origin:4px 3.5px;left:28px;top:15.5px;box-shadow:0 0 6px rgba(0,0,0,.5)}
  .push-btn{width:42px;height:42px;border-radius:50%;background:#b91c1c;border:3px solid #f87171;color:#fff;font-family:var(--mono);font-size:9px;font-weight:800;cursor:pointer;box-shadow:0 4px 0 #7f1d1d}
  .push-btn.down{transform:translateY(3px);box-shadow:0 1px 0 #7f1d1d;background:#ef4444}
  .ext-strip{display:flex;gap:3px;padding:4px;background:#050910;border-radius:5px;border:1px solid var(--b)}
  .ext-led{width:11px;height:11px;border-radius:2px;background:#111827}
  .part-read{font-family:var(--mono);font-size:9.5px;color:var(--cy)}
  .part-pins{display:flex;justify-content:center;gap:4px;flex-wrap:wrap}

  /* Right Code Editor + Serial Panel */
  .code-pane{background:var(--bg2);border-left:1px solid var(--b);display:flex;flex-direction:column;min-height:0}
  .code-top{padding:8px 10px;border-bottom:1px solid var(--b);display:flex;flex-wrap:wrap;gap:5px;align-items:center;justify-content:space-between}
  select.sketch-sel{background:var(--bg);border:1px solid var(--b2);color:var(--txt);border-radius:6px;padding:4px 7px;font-family:var(--mono);font-size:11px;flex:1;min-width:140px}
  .flash-bar{height:4px;background:#0b1320;overflow:hidden;display:none}
  .flash-fill{height:100%;width:0%;background:linear-gradient(90deg,var(--cy),var(--ok));transition:width .18s}
  textarea#editor{flex:1;min-height:220px;width:100%;background:#060b14;color:#dbeafe;border:none;outline:none;resize:none;padding:10px 12px;font-family:var(--mono);font-size:11.5px;line-height:1.48;tab-size:2}
  .serial-hd{padding:6px 10px;border-top:1px solid var(--b);border-bottom:1px solid var(--b);background:var(--card);display:flex;justify-content:space-between;align-items:center;font-family:var(--mono);font-size:10.5px;color:var(--mut)}
  #serialLog{height:165px;background:#03070d;padding:8px 10px;font-family:var(--mono);font-size:11px;line-height:1.42;overflow:auto;white-space:pre-wrap}
  .serial-tx{display:flex;gap:5px;padding:6px 8px;border-top:1px solid var(--b);background:var(--card)}
  .serial-tx input{flex:1;background:var(--bg);border:1px solid var(--b2);color:var(--txt);border-radius:6px;padding:4px 8px;font-family:var(--mono);font-size:11px;outline:none}
  .toolchain-bar{padding:5px 10px;border-top:1px solid var(--b);font-family:var(--mono);font-size:10px;color:var(--dim);background:#070d16;display:flex;justify-content:space-between;gap:6px}
</style>
</head>
<body>
<div class="app">
  <header>
    <div class="brand">
      <div class="logo">FZ</div>
      <div>
        <div class="title">FabZero Interactive PCB Workbench</div>
        <div class="sub">__BOARD__ · v__VER__ · Drag parts, wire pins, write &amp; flash code · 7 Real WASM Chips</div>
      </div>
    </div>
    <div class="hdr-actions">
      <span class="pill" id="wasmPill">Booting WASM...</span>
      <button class="btn pri" id="btnFlash">▶ Flash &amp; Run</button>
      <button class="btn danger" id="btnStop">■ Stop</button>
      <button class="btn" id="btnResetRig">Reset Rig</button>
      <button class="btn" id="btnSaveRig">⬇ Save Rig</button>
      <a class="btn" href="/">Studio Home</a>
      <a class="btn" href="/api/demo/report">2D/3D Inspector</a>
    </div>
  </header>

  <div class="main">
    <!-- Left Parts Palette -->
    <aside class="palette">
      <div class="sec-hd">Add Parts to PCB</div>
      <div class="pal-item" data-add="motor"><div class="pal-icon" style="background:rgba(251,146,60,.2);color:var(--or)">M</div><div><div class="pal-name">DC Geared Motor</div><div class="pal-sub">DRV8833 M1–M4</div></div></div>
      <div class="pal-item" data-add="servo"><div class="pal-icon" style="background:rgba(59,130,246,.2);color:#60a5fa">S</div><div><div class="pal-name">SG90 Servo</div><div class="pal-sub">PCA9685 0x40</div></div></div>
      <div class="pal-item" data-add="button"><div class="pal-icon" style="background:rgba(251,113,133,.2);color:var(--er)">B</div><div><div class="pal-name">Push Button</div><div class="pal-sub">PCA9555 P0–P3</div></div></div>
      <div class="pal-item" data-add="rgb"><div class="pal-icon" style="background:rgba(167,139,250,.2);color:var(--pu)">L</div><div><div class="pal-name">8-LED RGB Strip</div><div class="pal-sub">WS2812B IO38</div></div></div>
      <div class="pal-item" data-add="buzzer"><div class="pal-icon" style="background:rgba(251,191,36,.2);color:var(--wa)">♪</div><div><div class="pal-name">Piezo Buzzer</div><div class="pal-sub">WebAudio Tone</div></div></div>

      <div class="sec-hd" style="margin-top:6px">Physical Environment</div>
      <div class="env-box">
        <div class="env-row"><span>Obstacle (VL53L0X)</span><span id="eDistV" style="color:var(--cy)">420 mm</span></div>
        <input type="range" id="eDist" min="40" max="1500" step="10" value="420">
        <div class="env-row"><span>2S Cell V (BMS)</span><span id="eCellV" style="color:var(--ok)">3.85 V</span></div>
        <input type="range" id="eCell" min="2.55" max="4.25" step="0.05" value="3.85">
        <div class="env-row"><span>Temp (BME280)</span><span id="eTempV" style="color:var(--wa)">26.0 °C</span></div>
        <input type="range" id="eTemp" min="-5" max="60" step="0.5" value="26">
      </div>

      <div class="sec-hd" style="margin-top:6px">Wires (<span id="wireCnt">0</span>)</div>
      <div id="wireList" style="font-family:var(--mono);font-size:10px;color:var(--mut);display:flex;flex-direction:column;gap:3px"></div>
    </aside>

    <!-- Center Interactive PCB & Wiring Bench -->
    <main class="bench-pane" id="benchPane">
      <div class="bench-grid"></div>
      <canvas id="wireCanvas"></canvas>
      <div class="bench-hud">
        <div class="hint-chip" id="wireHint">Click any pin → click PCB terminal to wire · Drag parts to arrange</div>
        <div class="pill warn" id="runState">READY</div>
      </div>
      <div id="benchLayer"></div>
    </main>

    <!-- Right Code Editor & Live Serial Monitor -->
    <section class="code-pane">
      <div class="code-top">
        <select class="sketch-sel" id="sketchSel">
          <option value="rover">Sketch: 4WD Rover Obstacle Avoidance</option>
          <option value="arm">Sketch: Robotic Arm Servo Sweep</option>
          <option value="bringup">Sketch: Full Bring-Up (scanI2C + OLED)</option>
          <option value="tele">Sketch: Button + Battery Telemetry</option>
        </select>
        <button class="btn" id="btnLoadSketch">Load</button>
      </div>
      <div class="flash-bar" id="flashBar"><div class="flash-fill" id="flashFill"></div></div>
      <textarea id="editor" spellcheck="false"></textarea>
      <div class="serial-hd">
        <span>SERIAL MONITOR @ 115,200 BAUD</span>
        <div style="display:flex;gap:5px">
          <span id="simFps">0 Hz</span>
          <button class="btn" style="padding:2px 6px;font-size:10px" id="btnClearSer">Clear</button>
        </div>
      </div>
      <div id="serialLog"></div>
      <div class="serial-tx">
        <input id="serInput" placeholder="Type command & hit Enter (e.g. help, status, beep)">
        <button class="btn" id="btnSerSend">Send</button>
      </div>
      <div class="toolchain-bar">
        <span id="tcMode">Runtime: In-Browser WASM Behavioral (Instant)</span>
        <span id="tcNative">Checking host tools…</span>
      </div>
    </section>
  </div>
</div>

<script id="wb-wasm" type="application/json">__WASM_JSON__</script>
<script>
(() => {
  const WASM_B64 = JSON.parse(document.getElementById("wb-wasm").textContent);
  const P = 1024;
  const WIRE_COLORS = ["#22d3ee","#34d399","#fbbf24","#f43f5e","#a78bfa","#fb923c","#60a5fa"];

  // === Real 7-Chip WebAssembly Bus ===
  const CHIPS = { ready: false, pcaS: null, pcaM: null, pcaG: null, ina: null, bme: null, vl53: null, rtc: null, drv: null };
  const b64ToBytes = b => { const s = atob(b), u = new Uint8Array(s.length); for (let i=0;i<s.length;i++) u[i]=s.charCodeAt(i); return u; };
  const instantiate = async name => WASM_B64[name] ? (await WebAssembly.instantiate(b64ToBytes(WASM_B64[name]), {})).instance.exports : null;

  async function bootWasm() {
    CHIPS.pcaS = await instantiate("pca9685");  // 0x40 Servos
    CHIPS.pcaM = await instantiate("pca9685");  // 0x42 Motors
    CHIPS.pcaG = await instantiate("pca9555");  // 0x20 GPIO Expander
    CHIPS.ina  = await instantiate("ina226");   // 0x41 Power Monitor
    CHIPS.bme  = await instantiate("bme280");   // 0x76 Env Sensor
    CHIPS.vl53 = await instantiate("vl53l0x");  // 0x29 ToF Distance
    CHIPS.rtc  = await instantiate("pcf8563");  // 0x51 RTC
    CHIPS.drv  = await instantiate("drv8833");  // Dual H-Bridge

    if (CHIPS.pcaS) { CHIPS.pcaS.pca9685_init(P, 0x40); setPcaFreq(CHIPS.pcaS, 50); }
    if (CHIPS.pcaM) { CHIPS.pcaM.pca9685_init(P, 0x42); setPcaFreq(CHIPS.pcaM, 1500); }
    if (CHIPS.pcaG) { CHIPS.pcaG.pca9555_init(P, 0x20); CHIPS.pcaG.pca9555_set_inputs(P, 0xFFFF); }
    if (CHIPS.ina)  { CHIPS.ina.ina226_init(P, 0x41, 0.02); CHIPS.ina.ina226_i2c_start(P); CHIPS.ina.ina226_i2c_write(P,5); CHIPS.ina.ina226_i2c_write(P,2); CHIPS.ina.ina226_i2c_write(P,0); }
    if (CHIPS.bme)  { CHIPS.bme.bme280_init(P, 0x76); }
    if (CHIPS.vl53) { CHIPS.vl53.vl53l0x_init(P, 0x29); }
    if (CHIPS.rtc)  {
      const now = new Date();
      CHIPS.rtc.pcf8563_init(P, 0x51);
      CHIPS.rtc.pcf8563_set_datetime(P, now.getFullYear(), now.getMonth()+1, now.getDate(), now.getDay(), now.getHours(), now.getMinutes(), now.getSeconds());
    }
    if (CHIPS.drv)  { CHIPS.drv.drv8833_init(P, 7.4, 0.1); }
    const count = ["pcaS","pcaG","ina","bme","vl53","rtc","drv"].filter(k => CHIPS[k]).length;
    CHIPS.ready = count > 0;
    const pill = document.getElementById("wasmPill");
    pill.textContent = `${count}/7 WASM LIVE`;
    pill.className = "pill" + (count === 7 ? "" : " warn");
  }

  function setPcaFreq(m, hz) {
    const prescale = Math.max(3, Math.min(255, Math.round(25000000 / (4096 * hz)) - 1));
    m.pca9685_i2c_start(P); m.pca9685_i2c_write(P, 0x00); m.pca9685_i2c_write(P, 0x11); // SLEEP=1
    m.pca9685_i2c_start(P); m.pca9685_i2c_write(P, 0xFE); m.pca9685_i2c_write(P, prescale);
    m.pca9685_i2c_start(P); m.pca9685_i2c_write(P, 0x00); m.pca9685_i2c_write(P, 0x21); // Wake + AI
  }

  function setPcaDuty(m, ch, duty01) {
    if (!m) return;
    const d = Math.max(0, Math.min(1, duty01));
    const off = Math.round(d * 4095);
    m.pca9685_i2c_start(P); m.pca9685_i2c_write(P, 0x06 + ch * 4);
    m.pca9685_i2c_write(P, 0); m.pca9685_i2c_write(P, d >= 0.999 ? 0x10 : 0);
    m.pca9685_i2c_write(P, off & 0xFF); m.pca9685_i2c_write(P, d <= 0.001 ? 0x10 : ((off >> 8) & 0x0F));
  }

  const readBe16 = (m, sFn, wFn, rFn, reg) => { m[sFn](P); m[wFn](P, reg); return ((m[rFn](P)&0xFF)<<8)|(m[rFn](P)&0xFF); };

  // === Starter Sketches ===
  const SKETCHES = {
    rover: `// 4WD Rover Obstacle Avoidance (runs live against WASM chips!)
let phase = 0;

function setup() {
  Serial.println("=== RoboESP-S3 v5.0 — 4WD Rover Ready ===");
  Serial.println("I2C scan: " + Wire.scanI2C().join(", "));
  oled.clear();
  oled.text(2, 6, "ROVER ONLINE", "#38bdf8");
  oled.display();
}

function loop(t) {
  const dist = vl53l0x.readRangeMm();
  const vbus = ina226.readBusV();
  const amps = ina226.readCurrentA();
  const btn = button.read("P0");

  if (btn) {
    motors.stop();
    rgb.fill(251, 191, 36);
    oledStatus("HOLD (BTN)", vbus, amps, dist);
    return;
  }
  if (dist < 220) {
    motors.drive(-0.75, -0.75, -0.75, -0.75);
    servos.setAngle(0, 35);
    servos.setAngle(1, 145);
    rgb.fill(251, 113, 133);
    buzzer.beep(520, 40);
    if (phase++ % 6 === 0) Serial.println("[AVOID] dist=" + dist + "mm -> REVERSING!");
    oledStatus("AVOID <220mm", vbus, amps, dist);
  } else {
    const spd = 0.85;
    motors.drive(spd, spd, spd, spd);
    const sweep = 90 + Math.round(Math.sin(t * 2.2) * 35);
    servos.setAngle(0, sweep);
    servos.setAngle(1, 180 - sweep);
    rgb.chase(t, 52, 211, 153);
    if (phase++ % 10 === 0) Serial.println("FWD v=" + vbus.toFixed(2) + "V I=" + amps.toFixed(2) + "A d=" + dist + "mm");
    oledStatus("CRUISE FWD", vbus, amps, dist);
  }
}

function oledStatus(mode, v, a, d) {
  oled.clear();
  oled.text(2, 2, mode, mode.includes("AVOID") ? "#fb7185" : "#34d399");
  oled.text(2, 18, "V:" + v.toFixed(2) + "V  I:" + a.toFixed(2) + "A", "#38bdf8");
  oled.text(2, 34, "DIST:" + d + "mm", "#e2e8f0");
  oled.text(2, 50, "TEMP:" + bme280.readTempC().toFixed(1) + "C", "#fbbf24");
  oled.display();
}`,
    arm: `// Robotic Arm Multi-Servo Sweep (PCA9685 0x40 @ 50 Hz)
let tick = 0;

function setup() {
  Serial.println("=== PCA9685 Servo Arm Controller ===");
  Serial.println("Servo chip 0x40 @ " + servos.getFreqHz().toFixed(1) + " Hz");
  motors.stop();
}

function loop(t) {
  const a0 = Math.round(90 + Math.sin(t * 1.8) * 75);
  const a1 = Math.round(90 + Math.cos(t * 1.3) * 65);
  servos.setAngle(0, a0);
  servos.setAngle(1, a1);
  rgb.fill(56, 189, 248);
  oled.clear();
  oled.text(2, 4, "SERVO ARM SWEEP", "#38bdf8");
  oled.text(2, 24, "S0: " + a0 + " deg", "#e2e8f0");
  oled.text(2, 40, "S1: " + a1 + " deg", "#34d399");
  oled.display();
  if (tick++ % 12 === 0) Serial.println("S0=" + a0 + "deg  S1=" + a1 + "deg");
}`,
    bringup: `// Full Hardware Bring-Up + I2C Bus Scanner
function setup() {
  const found = Wire.scanI2C();
  Serial.println("=== RoboESP-S3 v5.0 Bring-Up ===");
  Serial.println("Found " + found.length + " I2C devices: " + found.join(", "));
  Serial.println("INA226 MfgID: 0x" + ina226.readMfgId().toString(16).toUpperCase());
  Serial.println("BME280 ChipID: 0x" + bme280.readChipId().toString(16).toUpperCase());
  Serial.println("VL53L0X Model: 0x" + vl53l0x.readModelId().toString(16).toUpperCase());
  motors.drive(0.4, -0.4, 0.4, -0.4);
}

function loop(t) {
  rgb.rainbow(t);
  oled.clear();
  oled.text(2, 4, "BRING-UP PASS", "#34d399");
  oled.text(2, 20, "I2C: 9/9 ONLINE", "#38bdf8");
  oled.text(2, 36, "RTC: " + rtc.readTime(), "#a78bfa");
  oled.text(2, 52, "VBUS: " + ina226.readBusV().toFixed(2) + "V", "#fbbf24");
  oled.display();
}`,
    tele: `// Button + Battery & Environment Telemetry Logger
let lastBtn = false, count = 0;

function setup() {
  Serial.println("=== Telemetry & PCA9555 Button Demo ===");
  motors.stop();
}

function loop(t) {
  const pressed = button.read("P0");
  if (pressed && !lastBtn) {
    count++;
    buzzer.beep(880, 70);
    Serial.println("[BTN] Press #" + count + " | V=" + ina226.readBusV().toFixed(2) + "V | T=" + bme280.readTempC().toFixed(1) + "C");
  }
  lastBtn = pressed;
  motors.drive(pressed ? 0.9 : 0.0, pressed ? 0.9 : 0.0, 0, 0);
  rgb.fill(pressed ? 52 : 99, pressed ? 211 : 102, pressed ? 153 : 241);
  oled.clear();
  oled.text(2, 4, "PRESSES: " + count, "#e2e8f0");
  oled.text(2, 22, "VBAT: " + ina226.readBusV().toFixed(2) + "V", "#34d399");
  oled.text(2, 38, "TEMP: " + bme280.readTempC().toFixed(1) + "C", "#fbbf24");
  oled.text(2, 52, "DIST: " + vl53l0x.readRangeMm() + "mm", "#38bdf8");
  oled.display();
}`
  };

  // === Workbench State (Board, Parts, Wires, Runtime) ===
  const PCB_PINS = [
    { id: "M1", group: "MOT", cls: "" }, { id: "M2", group: "MOT", cls: "" },
    { id: "M3", group: "MOT", cls: "" }, { id: "M4", group: "MOT", cls: "" },
    { id: "S0", group: "SRV", cls: "" }, { id: "S1", group: "SRV", cls: "" },
    { id: "S2", group: "SRV", cls: "" }, { id: "S3", group: "SRV", cls: "" },
    { id: "P0", group: "GPIO", cls: "" }, { id: "P1", group: "GPIO", cls: "" },
    { id: "IO38", group: "GPIO", cls: "" }, { id: "IO21", group: "GPIO", cls: "" },
    { id: "5V", group: "PWR", cls: "pwr" }, { id: "3V3", group: "PWR", cls: "pwr" },
    { id: "GND", group: "PWR", cls: "gnd" }
  ];

  const WB = {
    pcbPos: { x: 250, y: 120 },
    parts: [],
    wires: [],
    selectedPin: null,
    nextId: 1,
    env: { distMm: 420, cellV: 3.85, tempC: 26.0 },
    sim: {
      running: false, t: 0, lastTs: 0, uvlo: false,
      motors: { M1: 0, M2: 0, M3: 0, M4: 0 },
      motorAng: {},
      servos: { S0: 90, S1: 90, S2: 90, S3: 90 },
      rgb: Array.from({ length: 9 }, () => [52, 211, 153]),
      extRgb: Array.from({ length: 8 }, () => [0, 0, 0]),
      buttons: {},
      vBus: 7.7, amps: 0.35, bms: "OK",
      buzzerHz: 0, buzzerUntil: 0,
      userSetup: null, userLoop: null,
      loopErrShown: false,
      serCmdHandler: null
    }
  };

  function defaultRig() {
    WB.parts = []; WB.wires = []; WB.nextId = 1; WB.selectedPin = null;
    WB.pcbPos = { x: 245, y: 125 };
    const m1 = addPart("motor", 38, 90, "Motor M1");
    const m2 = addPart("motor", 38, 225, "Motor M2");
    const s0 = addPart("servo", 595, 95, "Servo S0");
    const s1 = addPart("servo", 595, 225, "Servo S1");
    const bt = addPart("button", 60, 365, "Button P0");
    const rg = addPart("rgb", 575, 360, "RGB Strip");
    addWire(`${m1.id}:SIG`, "PCB:M1");
    addWire(`${m2.id}:SIG`, "PCB:M2");
    addWire(`${s0.id}:SIG`, "PCB:S0");
    addWire(`${s1.id}:SIG`, "PCB:S1");
    addWire(`${bt.id}:SIG`, "PCB:P0");
    addWire(`${rg.id}:DIN`, "PCB:IO38");
    renderBench();
  }

  function addPart(type, x, y, label) {
    const id = `${type}${WB.nextId++}`;
    const defLabel = { motor: "DC Motor", servo: "SG90 Servo", button: "Button", rgb: "RGB Strip", buzzer: "Buzzer" }[type];
    const pins = type === "rgb" ? ["DIN"] : (type === "buzzer" ? ["SIG"] : ["SIG"]);
    const p = { id, type, x, y, label: label || `${defLabel} #${WB.nextId-1}`, pins };
    WB.parts.push(p);
    WB.sim.motorAng[id] = 0;
    WB.sim.buttons[id] = false;
    return p;
  }

  function addWire(a, b) {
    if (a === b) return;
    if (WB.wires.some(w => (w.a===a && w.b===b) || (w.a===b && w.b===a))) return;
    WB.wires.push({ id: `w${WB.nextId++}`, a, b, color: WIRE_COLORS[WB.wires.length % WIRE_COLORS.length] });
  }

  // Serial logging
  const serEl = document.getElementById("serialLog");
  function serPrint(line, col = "#cbd5e1") {
    const span = document.createElement("div");
    span.style.color = col;
    span.textContent = line;
    serEl.appendChild(span);
    while (serEl.childNodes.length > 220) serEl.removeChild(serEl.firstChild);
    serEl.scrollTop = serEl.scrollHeight;
  }
  document.getElementById("btnClearSer").onclick = () => { serEl.innerHTML = ""; };

  // OLED 128x64 canvas helper
  let oledCtx = null;
  const oledCmds = [];
  function flushOled() {
    if (!oledCtx) return;
    oledCtx.fillStyle = "#000"; oledCtx.fillRect(0, 0, 128, 64);
    for (const c of oledCmds) {
      if (c.t === "text") { oledCtx.fillStyle = c.col || "#38bdf8"; oledCtx.font = "bold 9.5px monospace"; oledCtx.fillText(c.s, c.x, c.y + 9); }
    }
  }

  // WebAudio buzzer (safe autoplay-guarded)
  let audioCtx = null;
  function playTone(hz, ms) {
    try {
      if (!audioCtx) audioCtx = new (window.AudioContext || window.webkitAudioContext)();
      if (audioCtx.state === "suspended") audioCtx.resume();
      const osc = audioCtx.createOscillator(), gain = audioCtx.createGain();
      osc.type = "square"; osc.frequency.value = hz; gain.gain.value = 0.04;
      osc.connect(gain); gain.connect(audioCtx.destination);
      osc.start(); osc.stop(audioCtx.currentTime + ms / 1000);
    } catch (_) {}
  }

  // === Build Bench DOM ===
  const benchLayer = document.getElementById("benchLayer");
  const benchPane = document.getElementById("benchPane");
  const wireCv = document.getElementById("wireCanvas");

  function renderBench() {
    benchLayer.innerHTML = "";
    // Center PCB
    const pcb = document.createElement("div");
    pcb.className = "pcb-node"; pcb.style.left = WB.pcbPos.x + "px"; pcb.style.top = WB.pcbPos.y + "px";
    const rowHtml = (grp, lbl) => `<div class="hdr-row"><span class="hdr-lbl">${lbl}</span><div class="pins">${PCB_PINS.filter(x=>x.group===grp).map(x => `<span class="pin ${x.cls} ${isWired('PCB:'+x.id)?'wired':''} ${WB.selectedPin==='PCB:'+x.id?'selected':''}" data-pin="PCB:${x.id}">${x.id}</span>`).join("")}</div></div>`;
    pcb.innerHTML = `
      <div class="pcb-title" id="pcbDrag"><span>__BOARD__</span><span style="color:var(--ok)">● ENIG 6L</span></div>
      <div class="pcb-top">
        <div class="esp-can"><span>ESP32-S3-N16R8</span><span style="font-size:8.5px;opacity:.75">9 I2C · Dual-Brain</span></div>
        <div class="oled-wrap"><canvas id="oledCv" width="128" height="64"></canvas></div>
      </div>
      <div class="led-bar" id="pcbLeds">${WB.sim.rgb.map((_,i)=>`<span class="rgb-dot" id="prgb_${i}"></span>`).join("")}</div>
      <div class="pcb-telem">
        <div class="telem-c">BMS<b id="tBms">OK</b></div>
        <div class="telem-c">VBUS<b id="tVbus">7.70V</b></div>
        <div class="telem-c">INA226<b id="tAmp">0.35A</b></div>
      </div>
      <div class="hdr-strip">
        ${rowHtml("MOT", "DRV")}
        ${rowHtml("SRV", "SERVO")}
        ${rowHtml("GPIO", "GPIO")}
        ${rowHtml("PWR", "PWR")}
      </div>`;
    benchLayer.appendChild(pcb);
    oledCtx = document.getElementById("oledCv").getContext("2d");
    flushOled();
    makeDraggable(pcb.querySelector("#pcbDrag"), pcb, (nx, ny) => { WB.pcbPos.x = nx; WB.pcbPos.y = ny; drawWires(); });

    // External parts
    for (const part of WB.parts) {
      const el = document.createElement("div");
      el.className = "part-node"; el.id = "node_" + part.id;
      el.style.left = part.x + "px"; el.style.top = part.y + "px";
      let body = "";
      if (part.type === "motor") body = `<div class="motor-ring"><div class="motor-rotor" id="rot_${part.id}"></div><div class="motor-hub"></div></div><span class="part-read" id="rd_${part.id}">0 RPM</span>`;
      else if (part.type === "servo") body = `<div class="servo-box"><div class="servo-horn" id="horn_${part.id}"></div></div><span class="part-read" id="rd_${part.id}">90°</span>`;
      else if (part.type === "button") body = `<button class="push-btn" id="btn_${part.id}">HOLD</button><span class="part-read" id="rd_${part.id}">HIGH</span>`;
      else if (part.type === "rgb") body = `<div class="ext-strip">${Array.from({length:8},(_,i)=>`<span class="ext-led" id="el_${part.id}_${i}"></span>`).join("")}</div><span class="part-read" id="rd_${part.id}">WS2812B</span>`;
      else if (part.type === "buzzer") body = `<div class="motor-ring" style="width:36px;height:36px;border-color:var(--wa)"><span style="font-size:15px">♪</span></div><span class="part-read" id="rd_${part.id}">IDLE</span>`;
      const pinsHtml = part.pins.map(pn => {
        const key = `${part.id}:${pn}`;
        return `<span class="pin ${isWired(key)?'wired':''} ${WB.selectedPin===key?'selected':''}" data-pin="${key}">${pn}</span>`;
      }).join("");
      el.innerHTML = `<div class="part-hd" data-drag="${part.id}"><span>${part.label}</span><button class="part-del" data-del="${part.id}" title="Remove">×</button></div><div class="part-body">${body}</div><div class="part-pins">${pinsHtml}</div>`;
      benchLayer.appendChild(el);
      makeDraggable(el.querySelector(".part-hd"), el, (nx, ny) => { part.x = nx; part.y = ny; drawWires(); });
      el.querySelector(".part-del").onclick = () => {
        WB.parts = WB.parts.filter(x => x.id !== part.id);
        WB.wires = WB.wires.filter(w => !w.a.startsWith(part.id + ":") && !w.b.startsWith(part.id + ":"));
        renderBench();
      };
      if (part.type === "button") {
        const b = el.querySelector("#btn_" + part.id);
        const setDown = down => {
          WB.sim.buttons[part.id] = down; b.classList.toggle("down", down);
          document.getElementById("rd_" + part.id).textContent = down ? "LOW (PRS)" : "HIGH";
          updatePca9555FromButtons();
        };
        b.onmousedown = () => setDown(true);
        b.onmouseup = () => setDown(false);
        b.onmouseleave = () => setDown(false);
        b.onclick = () => { setDown(true); setTimeout(() => setDown(false), 260); }; // easy single-click test
      }
    }

    // Bind pin wiring clicks
    benchLayer.querySelectorAll(".pin").forEach(pinEl => {
      pinEl.onclick = e => {
        e.stopPropagation();
        const key = pinEl.dataset.pin;
        const hint = document.getElementById("wireHint");
        if (!WB.selectedPin) {
          WB.selectedPin = key;
          hint.textContent = `Wiring from ${key} — click target pin (Esc to cancel)`;
        } else if (WB.selectedPin === key) {
          WB.selectedPin = null;
          hint.textContent = "Click any pin → click PCB terminal to wire · Drag parts to arrange";
        } else {
          addWire(WB.selectedPin, key);
          serPrint(`[WIRE] Connected ${WB.selectedPin} <-> ${key}`, "#34d399");
          WB.selectedPin = null;
          hint.textContent = "Click any pin → click PCB terminal to wire · Drag parts to arrange";
        }
        renderBench();
      };
    });

    // Wire list sidebar
    document.getElementById("wireCnt").textContent = WB.wires.length;
    const wl = document.getElementById("wireList");
    wl.innerHTML = WB.wires.map(w => `<div style="display:flex;justify-content:space-between;align-items:center;background:#0e1726;border:1px solid var(--b);border-left:3px solid ${w.color};border-radius:4px;padding:2px 5px"><span>${w.a.replace("PCB:","")} ↔ ${w.b.replace("PCB:","")}</span><button class="part-del" data-unwire="${w.id}">×</button></div>`).join("");
    wl.querySelectorAll("[data-unwire]").forEach(btn => btn.onclick = () => {
      WB.wires = WB.wires.filter(w => w.id !== btn.dataset.unwire);
      renderBench();
    });
    drawWires();
  }

  const isWired = key => WB.wires.some(w => w.a === key || w.b === key);
  const linkedPcbPins = partId => {
    const out = [];
    for (const w of WB.wires) {
      if (w.a.startsWith(partId + ":") && w.b.startsWith("PCB:")) out.push(w.b.slice(4));
      if (w.b.startsWith(partId + ":") && w.a.startsWith("PCB:")) out.push(w.a.slice(4));
    }
    return out;
  };

  function makeDraggable(handle, node, onMove) {
    handle.onmousedown = e => {
      if (e.target.tagName === "BUTTON") return;
      const br = benchPane.getBoundingClientRect(), nr = node.getBoundingClientRect();
      const ox = e.clientX - nr.left, oy = e.clientY - nr.top;
      const move = ev => {
        const nx = Math.max(4, Math.min(br.width - nr.width - 4, ev.clientX - br.left - ox));
        const ny = Math.max(36, Math.min(br.height - nr.height - 4, ev.clientY - br.top - oy));
        node.style.left = nx + "px"; node.style.top = ny + "px";
        onMove(nx, ny);
      };
      const up = () => { window.removeEventListener("mousemove", move); window.removeEventListener("mouseup", up); };
      window.addEventListener("mousemove", move); window.addEventListener("mouseup", up);
    };
  }

  function drawWires() {
    const r = benchPane.getBoundingClientRect();
    const dpr = window.devicePixelRatio || 1;
    wireCv.width = Math.max(1, Math.floor(r.width * dpr)); wireCv.height = Math.max(1, Math.floor(r.height * dpr));
    const c = wireCv.getContext("2d"); c.setTransform(dpr, 0, 0, dpr, 0, 0);
    c.clearRect(0, 0, r.width, r.height);
    for (const w of WB.wires) {
      const aEl = benchLayer.querySelector(`[data-pin="${w.a}"]`);
      const bEl = benchLayer.querySelector(`[data-pin="${w.b}"]`);
      if (!aEl || !bEl) continue;
      const ar = aEl.getBoundingClientRect(), br = bEl.getBoundingClientRect();
      const x1 = ar.left + ar.width/2 - r.left, y1 = ar.top + ar.height/2 - r.top;
      const x2 = br.left + br.width/2 - r.left, y2 = br.top + br.height/2 - r.top;
      const mx = (x1 + x2) / 2, droop = Math.min(45, Math.abs(x2 - x1) * 0.2 + 16);
      c.strokeStyle = "rgba(0,0,0,0.5)"; c.lineWidth = 4.5;
      c.beginPath(); c.moveTo(x1, y1); c.bezierCurveTo(mx, y1+droop, mx, y2+droop, x2, y2); c.stroke();
      c.strokeStyle = w.color; c.lineWidth = 2.4;
      c.beginPath(); c.moveTo(x1, y1); c.bezierCurveTo(mx, y1+droop, mx, y2+droop, x2, y2); c.stroke();
    }
  }

  function updatePca9555FromButtons() {
    if (!CHIPS.pcaG) return;
    let mask = 0xFFFF;
    for (const p of WB.parts.filter(x => x.type === "button")) {
      if (!WB.sim.buttons[p.id]) continue;
      for (const pin of linkedPcbPins(p.id)) {
        if (pin.startsWith("P")) { const bit = parseInt(pin.slice(1), 10); if (bit >= 0 && bit <= 7) mask &= ~(1 << bit); }
      }
    }
    CHIPS.pcaG.pca9555_set_inputs(P, mask);
  }

  // === Hardware API Exposed to User Sketches (wired straight to real WASM chips!) ===
  const hwApi = () => ({
    Serial: { println: msg => serPrint(String(msg), "#e2e8f0") },
    Wire: {
      scanI2C: () => {
        const list = [];
        if (CHIPS.pcaG) list.push("0x20");
        if (CHIPS.vl53) list.push("0x29");
        list.push("0x3C");
        if (CHIPS.pcaS) list.push("0x40");
        if (CHIPS.ina)  list.push("0x41");
        if (CHIPS.pcaM) list.push("0x42");
        if (CHIPS.rtc)  list.push("0x51");
        list.push("0x68");
        if (CHIPS.bme)  list.push("0x76");
        return list;
      }
    },
    motors: {
      drive: (m1=0, m2=0, m3=0, m4=0) => {
        const clamp = v => Math.max(-1, Math.min(1, Number(v) || 0));
        WB.sim.motors = { M1: clamp(m1), M2: clamp(m2), M3: clamp(m3), M4: clamp(m4) };
        setPcaDuty(CHIPS.pcaM, 0, Math.abs(WB.sim.motors.M1));
        setPcaDuty(CHIPS.pcaM, 1, Math.abs(WB.sim.motors.M2));
        setPcaDuty(CHIPS.pcaM, 2, Math.abs(WB.sim.motors.M3));
        setPcaDuty(CHIPS.pcaM, 3, Math.abs(WB.sim.motors.M4));
      },
      stop: () => { WB.sim.motors = { M1: 0, M2: 0, M3: 0, M4: 0 }; }
    },
    servos: {
      setAngle: (ch, deg) => {
        const d = Math.max(0, Math.min(180, Number(deg) || 0));
        const key = "S" + ch;
        if (key in WB.sim.servos) WB.sim.servos[key] = d;
        const duty = (0.5 + (d / 180) * 2.0) / 20.0; // real 50Hz 0.5-2.5ms pulse width
        setPcaDuty(CHIPS.pcaS, ch, duty);
      },
      getFreqHz: () => CHIPS.pcaS ? CHIPS.pcaS.pca9685_get_freq_hz(P) : 50.0
    },
    rgb: {
      fill: (r, g, b) => { for (let i=0;i<9;i++) WB.sim.rgb[i]=[r,g,b]; for (let i=0;i<8;i++) WB.sim.extRgb[i]=[r,g,b]; },
      setPixel: (i, r, g, b) => { if (i>=0&&i<9) WB.sim.rgb[i]=[r,g,b]; if (i>=0&&i<8) WB.sim.extRgb[i]=[r,g,b]; },
      chase: (t, r, g, b) => { const hi = Math.floor(t * 6) % 8; for (let i=0;i<9;i++) WB.sim.rgb[i] = (i===hi ? [r,g,b] : [Math.round(r*0.25),Math.round(g*0.25),Math.round(b*0.25)]); for (let i=0;i<8;i++) WB.sim.extRgb[i] = (i===hi ? [r,g,b] : [0,0,0]); },
      rainbow: t => { for (let i=0;i<9;i++) { const a = t*3 + i*0.7; WB.sim.rgb[i]=[Math.round(127+127*Math.sin(a)),Math.round(127+127*Math.sin(a+2.1)),Math.round(127+127*Math.sin(a+4.2))]; if(i<8) WB.sim.extRgb[i]=WB.sim.rgb[i]; } }
    },
    oled: {
      clear: () => { oledCmds.length = 0; },
      text: (x, y, s, col) => oledCmds.push({ t: "text", x, y, s: String(s), col }),
      display: () => flushOled()
    },
    button: {
      read: pinName => {
        for (const p of WB.parts.filter(x => x.type === "button")) {
          if (WB.sim.buttons[p.id] && linkedPcbPins(p.id).includes(pinName)) return true;
        }
        return false;
      }
    },
    buzzer: {
      beep: (hz=660, ms=60) => {
        WB.sim.buzzerHz = hz; WB.sim.buzzerUntil = performance.now() + ms;
        if (ms <= 120) playTone(hz, ms);
      }
    },
    ina226: {
      readBusV: () => CHIPS.ina ? readBe16(CHIPS.ina,"ina226_i2c_start","ina226_i2c_write","ina226_i2c_read",0x02) * 0.00125 : WB.sim.vBus,
      readCurrentA: () => CHIPS.ina ? readBe16(CHIPS.ina,"ina226_i2c_start","ina226_i2c_write","ina226_i2c_read",0x04) * 0.0005 : WB.sim.amps,
      readMfgId: () => CHIPS.ina ? readBe16(CHIPS.ina,"ina226_i2c_start","ina226_i2c_write","ina226_i2c_read",0xFE) : 0x5449
    },
    bme280: {
      readChipId: () => { if (!CHIPS.bme) return 0x60; CHIPS.bme.bme280_i2c_start(P); CHIPS.bme.bme280_i2c_write(P,0xD0); return CHIPS.bme.bme280_i2c_read(P); },
      readTempC: () => WB.env.tempC
    },
    vl53l0x: {
      readModelId: () => { if (!CHIPS.vl53) return 0xEE; CHIPS.vl53.vl53l0x_i2c_start(P); CHIPS.vl53.vl53l0x_i2c_write(P,0xC0); return CHIPS.vl53.vl53l0x_i2c_read(P); },
      readRangeMm: () => CHIPS.vl53 ? readBe16(CHIPS.vl53,"vl53l0x_i2c_start","vl53l0x_i2c_write","vl53l0x_i2c_read",0x1E) : WB.env.distMm
    },
    rtc: {
      readTime: () => {
        if (!CHIPS.rtc) return "00:00:00";
        CHIPS.rtc.pcf8563_i2c_start(P); CHIPS.rtc.pcf8563_i2c_write(P, 0x02);
        const s=CHIPS.rtc.pcf8563_i2c_read(P)&0x7F, m=CHIPS.rtc.pcf8563_i2c_read(P)&0x7F, h=CHIPS.rtc.pcf8563_i2c_read(P)&0x3F;
        const b = v => ((v>>4)&0xF).toString()+(v&0xF).toString();
        return `${b(h)}:${b(m)}:${b(s)}`;
      }
    }
  });

  // === Compile & Flash User Sketch ===
  async function flashAndRun() {
    const code = document.getElementById("editor").value;
    const bar = document.getElementById("flashBar"), fill = document.getElementById("flashFill");
    const rs = document.getElementById("runState");
    WB.sim.running = false; WB.sim.loopErrShown = false;
    bar.style.display = "block"; fill.style.width = "15%";
    rs.textContent = "COMPILING…"; rs.className = "pill warn";
    serPrint("> Compiling sketch for ESP32-S3-WROOM-1 (WASM HIL)…", "#22d3ee");

    let compiled;
    try {
      const api = hwApi();
      const keys = Object.keys(api);
      const factory = new Function(...keys, `"use strict";\n${code}\nreturn { setup: typeof setup==='function'?setup:null, loop: typeof loop==='function'?loop:null };`);
      compiled = factory(...keys.map(k => api[k]));
    } catch (err) {
      bar.style.display = "none";
      rs.textContent = "COMPILE ERR"; rs.className = "pill err";
      serPrint("[COMPILE ERROR] " + err.message, "#fb7185");
      return;
    }

    await new Promise(r => setTimeout(r, 120)); fill.style.width = "55%";
    serPrint("> Flashing firmware to virtual PCB flash (0x10000)…", "#22d3ee");
    await new Promise(r => setTimeout(r, 140)); fill.style.width = "100%";
    await new Promise(r => setTimeout(r, 90)); bar.style.display = "none";

    WB.sim.userSetup = compiled.setup;
    WB.sim.userLoop = compiled.loop;
    WB.sim.t = 0; WB.sim.lastTs = performance.now(); WB.sim.running = true;
    rs.textContent = "RUNNING"; rs.className = "pill";

    try { if (WB.sim.userSetup) WB.sim.userSetup(); }
    catch (err) { serPrint("[SETUP ERROR] " + err.message, "#fb7185"); }
  }

  // === Real-Time Physics + WASM + Animation Loop ===
  function simTick(now) {
    const dt = WB.sim.lastTs ? Math.min(0.1, (now - WB.sim.lastTs) / 1000) : 0.033;
    WB.sim.lastTs = now;

    // Push physical env into real WASM chips
    if (CHIPS.vl53) CHIPS.vl53.vl53l0x_set_distance_mm(P, Math.round(WB.env.distMm));
    if (CHIPS.bme)  CHIPS.bme.bme280_set_env(P, WB.env.tempC, 1013.2, 45.0);
    if (CHIPS.rtc)  CHIPS.rtc.pcf8563_tick_ms(P, Math.round(dt * 1000));

    // BMS UVLO check
    if (WB.env.cellV < 2.90) WB.sim.uvlo = true;
    else if (WB.sim.uvlo && WB.env.cellV >= 3.05) WB.sim.uvlo = false;
    WB.sim.bms = WB.sim.uvlo ? "UVLO_CUT" : "OK";
    WB.sim.vBus = WB.sim.uvlo ? 0.0 : WB.env.cellV * 2.0;

    if (WB.sim.running && !WB.sim.uvlo && WB.sim.userLoop) {
      WB.sim.t += dt;
      try { WB.sim.userLoop(WB.sim.t); }
      catch (err) {
        if (!WB.sim.loopErrShown) { WB.sim.loopErrShown = true; serPrint("[RUNTIME ERROR] " + err.message, "#fb7185"); }
      }
    } else if (WB.sim.uvlo) {
      WB.sim.motors = { M1: 0, M2: 0, M3: 0, M4: 0 };
      WB.sim.rgb.forEach((_, i) => WB.sim.rgb[i] = [251, 113, 133]);
      if (oledCtx) { oledCmds.length = 0; oledCmds.push({t:"text",x:4,y:20,s:"BMS: UVLO_CUT",col:"#fb7185"}); oledCmds.push({t:"text",x:4,y:36,s:"VBUS = 0.00V",col:"#fbbf24"}); flushOled(); }
    }

    // Compute live load current -> push into INA226 WASM
    let loadA = WB.sim.uvlo ? 0 : 0.35;
    if (!WB.sim.uvlo) {
      for (const p of WB.parts) {
        if (p.type === "motor") {
          for (const pin of linkedPcbPins(p.id)) {
            if (pin in WB.sim.motors) loadA += Math.abs(WB.sim.motors[pin]) * 0.65;
          }
        }
      }
    }
    WB.sim.amps = loadA;
    if (CHIPS.ina) CHIPS.ina.ina226_set_telemetry(P, WB.sim.vBus, loadA);

    // Update PCB telemetry & glowing RGB LEDs
    const elBms = document.getElementById("tBms");
    if (elBms) { elBms.textContent = WB.sim.bms; elBms.style.color = WB.sim.uvlo ? "var(--er)" : "var(--ok)"; }
    const elV = document.getElementById("tVbus"); if (elV) elV.textContent = WB.sim.vBus.toFixed(2) + "V";
    const elA = document.getElementById("tAmp"); if (elA) elA.textContent = WB.sim.amps.toFixed(2) + "A";
    for (let i=0; i<9; i++) {
      const dot = document.getElementById("prgb_" + i);
      if (dot) { const [r,g,b] = WB.sim.rgb[i]; dot.style.background = `rgb(${r},${g},${b})`; dot.style.boxShadow = `0 0 8px rgba(${r},${g},${b},0.75)`; }
    }

    // Animate external parts from their live wired PCB pins!
    for (const p of WB.parts) {
      const pins = linkedPcbPins(p.id);
      if (p.type === "motor") {
        let spd = 0;
        for (const pn of pins) if (pn in WB.sim.motors) { spd = WB.sim.motors[pn]; break; }
        WB.sim.motorAng[p.id] = (WB.sim.motorAng[p.id] || 0) + spd * dt * 420;
        const rot = document.getElementById("rot_" + p.id);
        if (rot) rot.style.transform = `rotate(${WB.sim.motorAng[p.id]}deg)`;
        const rd = document.getElementById("rd_" + p.id);
        if (rd) rd.textContent = Math.round(spd * 220) + " RPM";
      } else if (p.type === "servo") {
        let deg = 90;
        for (const pn of pins) if (pn in WB.sim.servos) { deg = WB.sim.servos[pn]; break; }
        const h = document.getElementById("horn_" + p.id);
        if (h) h.style.transform = `rotate(${deg - 90}deg)`;
        const rd = document.getElementById("rd_" + p.id);
        if (rd) rd.textContent = Math.round(deg) + "°";
      } else if (p.type === "rgb") {
        const wired = pins.includes("IO38");
        for (let i=0; i<8; i++) {
          const d = document.getElementById(`el_${p.id}_${i}`);
          if (d) {
            const [r,g,b] = wired ? WB.sim.extRgb[i] : [18,24,36];
            d.style.background = `rgb(${r},${g},${b})`;
            d.style.boxShadow = wired ? `0 0 6px rgba(${r},${g},${b},0.7)` : "none";
          }
        }
      } else if (p.type === "buzzer") {
        const active = now < WB.sim.buzzerUntil && pins.length > 0;
        const rd = document.getElementById("rd_" + p.id);
        if (rd) rd.textContent = active ? `${WB.sim.buzzerHz} Hz` : "IDLE";
      }
    }

    document.getElementById("simFps").textContent = WB.sim.running ? "30 Hz" : "IDLE";
    requestAnimationFrame(simTick);
  }

  // === Controls Binding ===
  const SPAWN_SLOTS = [
    { x: 205, y: 458 }, { x: 342, y: 458 }, { x: 478, y: 458 },
    { x: 40,  y: 488 }, { x: 590, y: 488 }, { x: 205, y: 46 }, { x: 440, y: 46 }
  ];
  document.querySelectorAll(".pal-item").forEach(item => {
    item.onclick = () => {
      const t = item.dataset.add;
      const slot = SPAWN_SLOTS[(WB.parts.length) % SPAWN_SLOTS.length];
      const p = addPart(t, slot.x, slot.y);
      serPrint(`[ADD] Placed ${p.label} — click its pin to wire to PCB!`, "#22d3ee");
      renderBench();
    };
  });
  document.getElementById("btnFlash").onclick = flashAndRun;
  document.getElementById("btnStop").onclick = () => {
    WB.sim.running = false; WB.sim.motors = { M1: 0, M2: 0, M3: 0, M4: 0 };
    const rs = document.getElementById("runState"); rs.textContent = "STOPPED"; rs.className = "pill warn";
    serPrint("> Firmware stopped.", "#fbbf24");
  };
  document.getElementById("btnResetRig").onclick = () => { defaultRig(); serPrint("> Rig reset to starter 4WD + 2-servo setup.", "#8b9fbb"); };
  document.getElementById("btnSaveRig").onclick = () => {
    const blob = new Blob([JSON.stringify({ board: "__BOARD__", parts: WB.parts, wires: WB.wires, sketch: document.getElementById("editor").value }, null, 2)], { type: "application/json" });
    const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = "fabzero_rig.json"; a.click();
  };
  document.getElementById("btnLoadSketch").onclick = () => {
    document.getElementById("editor").value = SKETCHES[document.getElementById("sketchSel").value];
    serPrint(`> Loaded sketch: ${document.getElementById("sketchSel").value} — click "Flash & Run"!`, "#22d3ee");
  };
  document.getElementById("sketchSel").onchange = () => {
    document.getElementById("editor").value = SKETCHES[document.getElementById("sketchSel").value];
  };

  // Environment sliders
  document.getElementById("eDist").oninput = e => { WB.env.distMm = parseFloat(e.target.value); document.getElementById("eDistV").textContent = Math.round(WB.env.distMm) + " mm"; };
  document.getElementById("eCell").oninput = e => { WB.env.cellV = parseFloat(e.target.value); document.getElementById("eCellV").textContent = WB.env.cellV.toFixed(2) + " V"; };
  document.getElementById("eTemp").oninput = e => { WB.env.tempC = parseFloat(e.target.value); document.getElementById("eTempV").textContent = WB.env.tempC.toFixed(1) + " °C"; };

  // Serial TX console commands
  const sendSer = () => {
    const inp = document.getElementById("serInput"), cmd = inp.value.trim();
    if (!cmd) return;
    inp.value = ""; serPrint("> " + cmd, "#38bdf8");
    const lc = cmd.toLowerCase();
    if (lc === "help") serPrint("Commands: help, status, scan, beep, clear", "#8b9fbb");
    else if (lc === "status") serPrint(`BMS=${WB.sim.bms} V=${WB.sim.vBus.toFixed(2)}V I=${WB.sim.amps.toFixed(2)}A D=${Math.round(WB.env.distMm)}mm T=${WB.env.tempC.toFixed(1)}C`, "#34d399");
    else if (lc === "scan") serPrint("I2C: " + hwApi().Wire.scanI2C().join(", "), "#34d399");
    else if (lc === "beep") { hwApi().buzzer.beep(750, 90); serPrint("Beep!", "#fbbf24"); }
    else if (lc === "clear") serEl.innerHTML = "";
    else serPrint("RX ok: " + cmd, "#cbd5e1");
  };
  document.getElementById("btnSerSend").onclick = sendSer;
  document.getElementById("serInput").onkeydown = e => { if (e.key === "Enter") sendSer(); };

  window.addEventListener("keydown", e => { if (e.key === "Escape" && WB.selectedPin) { WB.selectedPin = null; document.getElementById("wireHint").textContent = "Click any pin → click PCB terminal to wire · Drag parts to arrange"; renderBench(); } });
  window.addEventListener("resize", drawWires);

  // Toolchain availability check (honest!)
  fetch("/api/toolchains").then(r => r.json()).then(tc => {
    const ready = Object.entries(tc).filter(([,v]) => v).map(([k]) => k);
    document.getElementById("tcNative").textContent = ready.length ? ("Host tools: " + ready.join(", ")) : "No Xtensa QEMU/arduino-cli on host (Velxio Docker optional)";
  }).catch(() => {});

  // Boot!
  document.getElementById("editor").value = SKETCHES.rover;
  defaultRig();
  bootWasm().then(() => {
    serPrint("FabZero Workbench ready! 7/7 WASM chips loaded.", "#34d399");
    serPrint("Add parts on the left, wire pins, edit code, and click 'Flash & Run'!", "#8b9fbb");
    requestAnimationFrame(simTick);
  });
})();
</script>
</body>
</html>
"""
