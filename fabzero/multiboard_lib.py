"""Multi-board hardware catalog (20 Arduino, ESP, and Raspberry Pi boards), CAD SVGs, IDE highlighter & runtimes."""

from __future__ import annotations

MULTIBOARD_CSS = r"""
  .board-node{border-radius:10px}
  .board-badge{
    position:absolute;top:-28px;left:0;display:flex;align-items:center;gap:5px;
    font-family:var(--mono);font-size:10px;font-weight:700;color:#0f172a;
    background:rgba(255,255,255,.96);border:1px solid var(--border2);border-radius:999px;
    padding:2px 4px 2px 8px;box-shadow:0 2px 6px rgba(15,23,42,.10);
    pointer-events:auto;cursor:grab;white-space:nowrap;z-index:30;
  }
  .board-badge .bport{color:var(--ink3);font-weight:600;font-size:9px}
  .board-badge .bstat{display:inline-flex;align-items:center;gap:3px;font-size:9px;padding:1px 5px;border-radius:999px;background:#f1f5f9;border:1px solid var(--border2);color:var(--ink3)}
  .board-badge .bstat.run{background:#dcfce7;border-color:#bbf7d0;color:#15803d}
  .board-badge .bstat.up{background:#e0f2fe;border-color:#bae6fd;color:#0369a1}
  .board-badge .bstat.err{background:#fee2e2;border-color:#fecaca;color:#b91c1c}
  .board-badge .bcode-btn{
    border:1px solid #bae6fd;background:#e0f2fe;color:#0369a1;border-radius:999px;
    font-family:var(--mono);font-size:9.5px;font-weight:800;padding:1px 6px;cursor:pointer;line-height:1.3;
  }
  .board-badge .bcode-btn:hover{background:#0284c7;color:#fff;border-color:#0284c7}
  .board-led{position:absolute;width:6px;height:6px;border-radius:50%;pointer-events:none;transition:.08s}
  .board-led.pwr{background:#22c55e;box-shadow:0 0 6px #22c55e}
  .board-led.act{background:#334155}
  .board-led.act.on{background:#38bdf8;box-shadow:0 0 8px #38bdf8}
  .pin.board-pin{width:8.5px;height:8.5px;border:1.3px solid rgba(251,191,36,.85);background:rgba(15,23,42,.38)}
  .pin.board-pin.hi{background:#22c55e;border-color:#fff;box-shadow:0 0 6px #22c55e}
  .pin.board-pin:hover{transform:translate(-50%,-50%) scale(1.6)}

  /* ── Upgraded Wide Code IDE + Terminal Drawer ── */
  aside.code-drawer{width:470px;max-width:52vw}
  .board-tabs{
    display:flex;gap:4px;padding:6px 8px;background:#f1f5f9;border-bottom:1px solid var(--border);
    overflow-x:auto;flex-shrink:0;scrollbar-width:thin;
  }
  .btab{
    display:inline-flex;align-items:center;gap:5px;padding:4px 9px;border-radius:7px;
    border:1px solid var(--border2);background:#fff;color:var(--ink2);font-family:var(--mono);
    font-size:10.5px;font-weight:600;cursor:pointer;white-space:nowrap;flex-shrink:0;transition:.12s;
  }
  .btab:hover{border-color:#0284c7;color:#0369a1}
  .btab.active{background:#0284c7;border-color:#0369a1;color:#fff;box-shadow:0 1px 4px rgba(2,132,199,.3)}
  .btab .ldot{width:6px;height:6px;border-radius:50%;background:#cbd5e1}
  .btab.live .ldot{background:#22c55e}
  .btab.active.live .ldot{background:#bbf7d0}
  .btab.err .ldot{background:#ef4444}
  .port-bar{
    display:flex;align-items:center;gap:6px;padding:5px 10px;background:#f8fafc;
    border-bottom:1px solid var(--border);font-family:var(--mono);font-size:10.5px;color:var(--ink2);flex-wrap:wrap;
  }
  .port-bar input,.port-bar select{
    height:24px;border:1px solid var(--border2);border-radius:5px;padding:0 6px;
    font-family:var(--mono);font-size:10.5px;background:#fff;color:var(--ink);
  }
  .port-bar input{width:96px}
  .port-bar .fqbn-tag{margin-left:auto;font-size:9.5px;color:var(--ink3);background:#f1f5f9;padding:2px 6px;border-radius:4px;border:1px solid var(--border)}
  .code-bar{display:flex;align-items:center;gap:5px;padding:6px 10px;background:#fff;border-bottom:1px solid var(--border);flex-wrap:wrap}
  .up-pill{font-family:var(--mono);font-size:10px;font-weight:700;padding:2px 7px;border-radius:999px;background:#f1f5f9;color:var(--ink3);border:1px solid var(--border2);white-space:nowrap}
  .up-pill.up{background:#e0f2fe;color:#0369a1;border-color:#bae6fd}
  .up-pill.ok{background:#dcfce7;color:#15803d;border-color:#bbf7d0}
  .up-pill.err{background:#fee2e2;color:#b91c1c;border-color:#fecaca}
  .auto-lbl{display:inline-flex;align-items:center;gap:4px;font-size:10.5px;font-weight:600;color:var(--ink2);cursor:pointer;user-select:none;white-space:nowrap}
  .auto-lbl input{accent-color:#16a34a;margin:0}
  .ide-wrap{
    flex:1;min-height:210px;position:relative;display:flex;background:#0f172a;overflow:hidden;
    font-family:var(--mono);font-size:12px;line-height:1.55;
  }
  .ide-gutter{
    width:40px;padding:10px 6px 10px 0;text-align:right;background:#0b1220;color:#475569;
    border-right:1px solid #1e293b;user-select:none;overflow:hidden;flex-shrink:0;
    font-family:var(--mono);font-size:12px;line-height:1.55;
  }
  .ide-gutter .err-ln{color:#fb7185;font-weight:700}
  .ide-stage{position:relative;flex:1;overflow:hidden}
  pre#codeHighlight,textarea#codeEditor{
    position:absolute;inset:0;width:100%;height:100%;margin:0;padding:10px 12px;
    border:none;outline:none;font-family:var(--mono);font-size:12px;line-height:1.55;
    tab-size:2;white-space:pre;overflow:auto;box-sizing:border-box;
  }
  pre#codeHighlight{pointer-events:none;color:#e2e8f0;background:transparent}
  textarea#codeEditor{
    background:transparent;color:transparent;caret-color:#38bdf8;resize:none;
    -webkit-text-fill-color:transparent;
  }
  textarea#codeEditor::selection{background:rgba(56,189,248,.32);color:transparent}
  .tok-kw{color:#c084fc;font-weight:600}
  .tok-str{color:#86efac}
  .tok-cmt{color:#64748b;font-style:italic}
  .tok-num{color:#fbbf24}
  .tok-fn{color:#38bdf8}
  .tok-pp{color:#f472b6}
  .ser-hd .filt{display:inline-flex;gap:3px;margin-left:auto;margin-right:6px}
  .ser-hd .filt button{border:1px solid var(--border2);background:#fff;border-radius:4px;font-family:var(--mono);font-size:9.5px;padding:1px 6px;cursor:pointer;color:var(--ink2)}
  .ser-hd .filt button.on{background:#0f172a;color:#fff;border-color:#0f172a}
  .honest-note{padding:5px 10px;background:#fefce8;border-top:1px solid #fef08a;font-size:10px;color:#713f12;line-height:1.35}
  .btn-run{background:#16a34a;color:#fff;border:1px solid #15803d;border-radius:6px;padding:4px 9px;font-family:var(--sans);font-size:11px;font-weight:700;cursor:pointer;white-space:nowrap}
  .btn-run:hover{background:#15803d}
  .btn-gcc{background:#0284c7;color:#fff;border:1px solid #0369a1;border-radius:6px;padding:4px 9px;font-family:var(--sans);font-size:11px;font-weight:700;cursor:pointer;white-space:nowrap}
  .btn-gcc:hover:not(:disabled){background:#0369a1}
  .btn-gcc:disabled{opacity:.42;cursor:not-allowed}
"""

MULTIBOARD_JS = r"""
  // ── Board Metadata (Port, Baud, FQBN, Specs) for ALL 20 boards ──
  const BOARD_META = {
    pi_zero:     { fqbn: "",                         port: "/dev/ttyAMA0", baud: 115200, mcu: "RP3A0 Quad A53" },
    rpi3:        { fqbn: "",                         port: "/dev/ttyS0",   baud: 115200, mcu: "BCM2837B0 A53" },
    rpi4:        { fqbn: "",                         port: "/dev/ttyAMA0", baud: 115200, mcu: "BCM2711 A72" },
    rpi5:        { fqbn: "",                         port: "/dev/ttyAMA0", baud: 921600, mcu: "BCM2712 A76" },
    pi_pico:     { fqbn: "rp2040:rp2040:rpipico",    port: "COM11",        baud: 115200, mcu: "RP2040 Dual M0+" },
    pi_pico_w:   { fqbn: "rp2040:rp2040:rpipicow",   port: "COM12",        baud: 115200, mcu: "RP2040 + CYW43439" },
    uno:         { fqbn: "arduino:avr:uno",          port: "COM3",         baud: 115200, mcu: "ATmega328P" },
    nano:        { fqbn: "arduino:avr:nano",         port: "COM4",         baud: 115200, mcu: "ATmega328P" },
    mega:        { fqbn: "arduino:avr:mega",         port: "COM5",         baud: 115200, mcu: "ATmega2560" },
    leonardo:    { fqbn: "arduino:avr:leonardo",     port: "COM6",         baud: 115200, mcu: "ATmega32U4" },
    pro_mini:    { fqbn: "arduino:avr:pro",          port: "COM7",         baud: 57600,  mcu: "ATmega328P 3.3V" },
    rp2040_nano: { fqbn: "rp2040:rp2040:rpipicow",   port: "COM8",         baud: 115200, mcu: "RP2040 + Nina W102" },
    esp32:       { fqbn: "esp32:esp32:esp32",        port: "/dev/ttyUSB0", baud: 115200, mcu: "ESP32-D0WDQ6" },
    esp32_s3:    { fqbn: "esp32:esp32:esp32s3",      port: "COM9",         baud: 115200, mcu: "ESP32-S3-WROOM-1" },
    esp32_c3:    { fqbn: "esp32:esp32:esp32c3",      port: "COM10",        baud: 115200, mcu: "ESP32-C3 RISC-V" },
    esp32_cam:   { fqbn: "esp32:esp32:esp32",        port: "/dev/ttyUSB1", baud: 115200, mcu: "ESP32-S + OV2640" },
    xiao_s3:     { fqbn: "esp32:esp32:esp32s3",      port: "COM14",        baud: 115200, mcu: "XIAO ESP32-S3" },
    nodemcu:     { fqbn: "",                         port: "/dev/ttyUSB2", baud: 115200, mcu: "ESP-12E (ESP8266)" },
    d1_mini:     { fqbn: "",                         port: "/dev/ttyUSB3", baud: 115200, mcu: "Wemos D1 (ESP8266)" },
  };

  // ── Multi-Board SVG Artwork ──
  const piZeroSvg = (id, title="PI ZERO 2 W") => {
    const pins = [];
    for (let i = 0; i < 20; i++) {
      const px = 22 + i * 9.8;
      pins.push(`<circle cx="${px}" cy="11" r="2.2" fill="#facc15" stroke="#854d0e" stroke-width="0.6"/>`);
      pins.push(`<circle cx="${px}" cy="20" r="2.2" fill="#facc15" stroke="#854d0e" stroke-width="0.6"/>`);
    }
    return `<svg width="248" height="114" viewBox="0 0 248 114" class="part-drag-handle" style="filter:drop-shadow(0 8px 18px rgba(15,23,42,.22))">
      <rect x="1" y="1" width="246" height="112" rx="10" fill="#15803d" stroke="#14532d" stroke-width="1.6"/>
      ${[[12,12],[236,12],[12,102],[236,102]].map(([x,y])=>`<circle cx="${x}" cy="${y}" r="5.5" fill="#facc15"/><circle cx="${x}" cy="${y}" r="3.4" fill="#eef2f6"/>`).join("")}
      <rect x="16" y="6" width="206" height="20" rx="2.5" fill="#1e293b" stroke="#0f172a" stroke-width="0.8"/>
      ${pins.join("")}
      <rect x="92" y="42" width="46" height="44" rx="2" fill="#1e293b" stroke="#475569" stroke-width="1"/>
      <text x="115" y="62" font-size="6.8" fill="#cbd5e1" font-family="monospace" text-anchor="middle" font-weight="700">RP3A0</text>
      <text x="115" y="72" font-size="5.3" fill="#94a3b8" font-family="monospace" text-anchor="middle">${title}</text>
      <rect x="34" y="44" width="38" height="30" rx="2" fill="#cbd5e1" stroke="#64748b" stroke-width="1"/>
      <text x="53" y="61" font-size="5.6" fill="#334155" font-family="monospace" text-anchor="middle" font-weight="700">WiFi/BT</text>
      <rect x="2" y="42" width="24" height="36" rx="2" fill="#94a3b8" stroke="#475569" stroke-width="1"/>
      <text x="14" y="62" font-size="5" fill="#0f172a" font-family="monospace" text-anchor="middle" transform="rotate(-90 14 62)">SD</text>
      <rect x="220" y="34" width="26" height="46" rx="2" fill="#f8fafc" stroke="#64748b" stroke-width="0.9"/>
      <rect x="239" y="37" width="6" height="40" rx="1" fill="#334155"/>
      <rect x="40" y="96" width="38" height="17" rx="2" fill="#cbd5e1" stroke="#475569" stroke-width="1"/>
      <text x="59" y="107" font-size="5.2" fill="#0f172a" font-family="monospace" text-anchor="middle">HDMI</text>
      <rect x="132" y="99" width="28" height="14" rx="2" fill="#cbd5e1" stroke="#475569" stroke-width="1"/>
      <text x="146" y="108" font-size="4.8" fill="#0f172a" font-family="monospace" text-anchor="middle">USB</text>
      <rect x="176" y="99" width="28" height="14" rx="2" fill="#cbd5e1" stroke="#475569" stroke-width="1"/>
      <text x="190" y="108" font-size="4.8" fill="#0f172a" font-family="monospace" text-anchor="middle">PWR</text>
      <text x="143" y="40" font-size="5.6" fill="#dcfce7" font-family="monospace" font-weight="700">${title}</text>
      <text x="143" y="50" font-size="4.9" fill="#bbf7d0" font-family="monospace">GPIO 40-pin · Py</text>
      <text x="143" y="59" font-size="4.5" fill="#bbf7d0" font-family="monospace">TX14 RX15 SDA2</text>
    </svg>`;
  };

  const rpi4Svg = (id, label="RASPBERRY PI 4B", soc="BCM2711", sub="Quad A72") => {
    const pins = [];
    for (let i = 0; i < 20; i++) {
      const px = 28 + i * 8.6;
      pins.push(`<circle cx="${px}" cy="12" r="2" fill="#facc15" stroke="#854d0e" stroke-width="0.5"/>`);
      pins.push(`<circle cx="${px}" cy="20" r="2" fill="#facc15" stroke="#854d0e" stroke-width="0.5"/>`);
    }
    return `<svg width="268" height="176" viewBox="0 0 268 176" class="part-drag-handle" style="filter:drop-shadow(0 10px 22px rgba(15,23,42,.24))">
      <rect x="1" y="1" width="266" height="174" rx="10" fill="#166534" stroke="#14532d" stroke-width="1.6"/>
      ${[[12,12],[184,12],[12,164],[184,164]].map(([x,y])=>`<circle cx="${x}" cy="${y}" r="6" fill="#facc15"/><circle cx="${x}" cy="${y}" r="3.6" fill="#eef2f6"/>`).join("")}
      <rect x="22" y="7" width="178" height="19" rx="2.5" fill="#1e293b" stroke="#0f172a" stroke-width="0.8"/>
      ${pins.join("")}
      <rect x="206" y="18" width="60" height="44" rx="3" fill="#cbd5e1" stroke="#475569" stroke-width="1.2"/>
      <text x="236" y="43" font-size="7" fill="#0f172a" font-family="monospace" text-anchor="middle" font-weight="700">GbE</text>
      <rect x="210" y="72" width="56" height="40" rx="3" fill="#93c5fd" stroke="#1d4ed8" stroke-width="1"/>
      <text x="238" y="95" font-size="7" fill="#1e3a8a" font-family="monospace" text-anchor="middle" font-weight="700">USB 3</text>
      <rect x="210" y="120" width="56" height="40" rx="3" fill="#cbd5e1" stroke="#475569" stroke-width="1"/>
      <text x="238" y="143" font-size="7" fill="#0f172a" font-family="monospace" text-anchor="middle" font-weight="700">USB 2</text>
      <rect x="82" y="64" width="46" height="46" rx="2" fill="#e2e8f0" stroke="#64748b" stroke-width="1.2"/>
      <text x="105" y="85" font-size="6.5" fill="#0f172a" font-family="monospace" text-anchor="middle" font-weight="700">${soc}</text>
      <text x="105" y="95" font-size="5.3" fill="#475569" font-family="monospace" text-anchor="middle">${sub}</text>
      <rect x="138" y="70" width="32" height="36" rx="2" fill="#1e293b" stroke="#475569" stroke-width="1"/>
      <text x="154" y="90" font-size="6" fill="#cbd5e1" font-family="monospace" text-anchor="middle">RAM</text>
      <rect x="26" y="42" width="36" height="38" rx="2" fill="#cbd5e1" stroke="#64748b" stroke-width="1"/>
      <text x="44" y="63" font-size="5.8" fill="#334155" font-family="monospace" text-anchor="middle" font-weight="700">WiFi</text>
      <rect x="24" y="158" width="28" height="17" rx="2" fill="#cbd5e1" stroke="#475569" stroke-width="1"/>
      <text x="38" y="169" font-size="4.8" fill="#0f172a" font-family="monospace" text-anchor="middle">USB-C</text>
      <rect x="66" y="160" width="24" height="15" rx="2" fill="#cbd5e1" stroke="#475569" stroke-width="1"/>
      <rect x="100" y="160" width="24" height="15" rx="2" fill="#cbd5e1" stroke="#475569" stroke-width="1"/>
      <text x="95" y="138" font-size="7.6" fill="#dcfce7" font-family="monospace" text-anchor="middle" font-weight="700">${label}</text>
      <text x="95" y="150" font-size="5.6" fill="#bbf7d0" font-family="monospace" text-anchor="middle">40-pin GPIO · Python</text>
    </svg>`;
  };

  const piPicoSvg = (id, label="Pi Pico", wifi=false) => {
    const pins = [];
    for (let i = 0; i < 16; i++) {
      const py = 12 + i * 9.5;
      pins.push(`<circle cx="8" cy="${py}" r="2.6" fill="#facc15" stroke="#854d0e" stroke-width="0.6"/>`);
      pins.push(`<circle cx="70" cy="${py}" r="2.6" fill="#facc15" stroke="#854d0e" stroke-width="0.6"/>`);
    }
    return `<svg width="78" height="172" viewBox="0 0 78 172" class="part-drag-handle" style="filter:drop-shadow(0 8px 16px rgba(15,23,42,.22))">
      <rect x="1" y="1" width="76" height="170" rx="6" fill="#15803d" stroke="#14532d" stroke-width="1.4"/>
      <rect x="24" y="0" width="30" height="15" rx="2" fill="#cbd5e1" stroke="#475569" stroke-width="1"/>
      <rect x="26" y="42" width="12" height="10" rx="1.5" fill="#f8fafc" stroke="#64748b" stroke-width="0.8"/>
      <rect x="26" y="70" width="26" height="26" rx="2" fill="#1e293b" stroke="#475569" stroke-width="1"/>
      <text x="39" y="85" font-size="5.5" fill="#e2e8f0" font-family="monospace" text-anchor="middle" font-weight="700">RP2040</text>
      ${wifi ? `<rect x="20" y="128" width="38" height="30" rx="2" fill="#cbd5e1" stroke="#64748b" stroke-width="1"/><text x="39" y="145" font-size="5.2" fill="#0f172a" font-family="monospace" text-anchor="middle" font-weight="700">WiFi</text>` : ""}
      <text x="39" y="112" font-size="5.4" fill="#dcfce7" font-family="monospace" text-anchor="middle" font-weight="700">${label}</text>
      <text x="39" y="121" font-size="4.4" fill="#bbf7d0" font-family="monospace" text-anchor="middle">MicroPython</text>
      ${pins.join("")}
    </svg>`;
  };

  const nodeMcuSvg = (id, title="ESP-12E", sub="ESP8266 WiFi", foot="NodeMCU v3", bg="#1e293b", w=100, h=162) => {
    const pins = [];
    const cnt = h > 140 ? 12 : 8;
    const step = (h - 32) / Math.max(1, cnt - 1);
    for (let i = 0; i < cnt; i++) {
      const py = 16 + i * step;
      pins.push(`<circle cx="8" cy="${py}" r="2.6" fill="#e2e8f0" stroke="#64748b" stroke-width="0.7"/>`);
      pins.push(`<circle cx="${w-8}" cy="${py}" r="2.6" fill="#e2e8f0" stroke="#64748b" stroke-width="0.7"/>`);
    }
    return `<svg width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" class="part-drag-handle" style="filter:drop-shadow(0 8px 18px rgba(15,23,42,.24))">
      <rect x="1" y="1" width="${w-2}" height="${h-2}" rx="7" fill="${bg}" stroke="#0f172a" stroke-width="1.5"/>
      <path d="M${w*0.24} 16 v-8 h8 v8 h8 v-8 h8 v8 h8 v-8 h8 v8" fill="none" stroke="#facc15" stroke-width="2"/>
      <rect x="${w*0.18}" y="24" width="${w*0.64}" height="${h*0.36}" rx="3" fill="#cbd5e1" stroke="#64748b" stroke-width="1.2"/>
      <text x="${w/2}" y="${24+h*0.16}" font-size="7" fill="#0f172a" font-family="monospace" text-anchor="middle" font-weight="700">${title}</text>
      <text x="${w/2}" y="${24+h*0.24}" font-size="5.3" fill="#334155" font-family="monospace" text-anchor="middle">${sub}</text>
      <rect x="${w/2-12}" y="${h-58}" width="24" height="18" rx="2" fill="#0f172a" stroke="#475569" stroke-width="0.8"/>
      <rect x="${w/2-13}" y="${h-16}" width="26" height="15" rx="2" fill="#e2e8f0" stroke="#475569" stroke-width="1"/>
      <text x="${w/2}" y="${h-26}" font-size="5.4" fill="#cbd5e1" font-family="monospace" text-anchor="middle">${foot}</text>
      ${pins.join("")}
    </svg>`;
  };

  const esp32CamSvg = () => `
    <svg width="96" height="148" viewBox="0 0 96 148" class="part-drag-handle" style="filter:drop-shadow(0 8px 18px rgba(15,23,42,.24))">
      <rect x="1" y="1" width="94" height="146" rx="6" fill="#0f172a" stroke="#334155" stroke-width="1.4"/>
      <rect x="16" y="8" width="64" height="24" rx="2" fill="#cbd5e1" stroke="#64748b" stroke-width="1"/>
      <text x="48" y="23" font-size="5.6" fill="#0f172a" font-family="monospace" text-anchor="middle" font-weight="700">microSD</text>
      <rect x="30" y="42" width="36" height="36" rx="4" fill="#1e293b" stroke="#64748b" stroke-width="1.2"/>
      <circle cx="48" cy="60" r="12" fill="#020617" stroke="#94a3b8" stroke-width="1.5"/>
      <circle cx="48" cy="60" r="6" fill="#0284c7" opacity=".75"/>
      <rect x="20" y="90" width="56" height="44" rx="2" fill="#cbd5e1" stroke="#64748b" stroke-width="1"/>
      <text x="48" y="110" font-size="6.2" fill="#0f172a" font-family="monospace" text-anchor="middle" font-weight="700">ESP32-CAM</text>
      <text x="48" y="121" font-size="4.9" fill="#475569" font-family="monospace" text-anchor="middle">OV2640 WiFi</text>
      ${[20,34,48,62,76,90,104,118].map(y=>`<circle cx="7" cy="${y}" r="2.5" fill="#facc15"/><circle cx="89" cy="${y}" r="2.5" fill="#facc15"/>`).join("")}
    </svg>`;

  const xiaoSvg = () => `
    <svg width="74" height="92" viewBox="0 0 74 92" class="part-drag-handle" style="filter:drop-shadow(0 6px 14px rgba(15,23,42,.22))">
      <rect x="1" y="1" width="72" height="90" rx="6" fill="#0f172a" stroke="#334155" stroke-width="1.4"/>
      <rect x="21" y="0" width="32" height="16" rx="3" fill="#e2e8f0" stroke="#64748b" stroke-width="1"/>
      <rect x="17" y="24" width="40" height="48" rx="3" fill="#cbd5e1" stroke="#64748b" stroke-width="1"/>
      <text x="37" y="46" font-size="6.2" fill="#0f172a" font-family="monospace" text-anchor="middle" font-weight="700">XIAO</text>
      <text x="37" y="56" font-size="5" fill="#334155" font-family="monospace" text-anchor="middle">ESP32-S3</text>
      ${[16,28,40,52,64,76,86].map(y=>`<circle cx="6" cy="${y}" r="2.6" fill="#facc15"/><circle cx="68" cy="${y}" r="2.6" fill="#facc15"/>`).join("")}
    </svg>`;

  const proMiniSvg = (id, title="PRO MINI", bg="#1d4ed8", w=164, h=72) => `
    <svg width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" class="part-drag-handle" style="filter:drop-shadow(0 6px 14px rgba(15,23,42,.22))">
      <rect x="1" y="1" width="${w-2}" height="${h-2}" rx="5" fill="${bg}" stroke="#1e3a8a" stroke-width="1.4"/>
      <rect x="${w/2-18}" y="${h/2-14}" width="36" height="28" rx="2" fill="#1e293b" stroke="#64748b" stroke-width="1" transform="rotate(45 ${w/2} ${h/2})"/>
      <text x="34" y="38" font-size="6.5" fill="#eff6ff" font-family="monospace" font-weight="700">${title}</text>
      <text x="34" y="48" font-size="4.8" fill="#bfdbfe" font-family="monospace">ATmega328P</text>
      ${Array.from({length:12},(_,i)=>16+i*12).map(x=>`<circle cx="${x}" cy="8" r="2.4" fill="#facc15"/><circle cx="${x}" cy="${h-8}" r="2.4" fill="#facc15"/>`).join("")}
    </svg>`;

  const leonardoSvg = () => `
    <svg width="244" height="176" viewBox="0 0 244 176" class="part-drag-handle" style="filter:drop-shadow(0 8px 18px rgba(15,23,42,.24))">
      <rect x="1" y="1" width="242" height="174" rx="8" fill="#0e7490" stroke="#155e75" stroke-width="1.5"/>
      <rect x="0" y="38" width="28" height="32" rx="2" fill="#e2e8f0" stroke="#475569" stroke-width="1"/>
      <rect x="0" y="118" width="38" height="38" rx="2" fill="#1e293b" stroke="#475569" stroke-width="1"/>
      <rect x="108" y="68" width="44" height="44" rx="2" fill="#1e293b" stroke="#64748b" stroke-width="1" transform="rotate(45 130 90)"/>
      <text x="130" y="90" font-size="6.2" fill="#e2e8f0" font-family="monospace" text-anchor="middle" font-weight="700">32U4</text>
      <text x="155" y="48" font-size="11" fill="#ecfeff" font-family="monospace" font-weight="700">LEONARDO</text>
      <text x="155" y="61" font-size="6" fill="#cffafe" font-family="monospace">Native USB HID · Arduino</text>
      ${Array.from({length:14},(_,i)=>68+i*12).map(x=>`<circle cx="${x}" cy="10" r="2.6" fill="#facc15"/>`).join("")}
      ${Array.from({length:12},(_,i)=>84+i*12).map(x=>`<circle cx="${x}" cy="166" r="2.6" fill="#facc15"/>`).join("")}
    </svg>`;

  // ── Board Pin Maps ──
  const pi40Pins = (startX, step, yTop, yBot, gndX, txX, rxX, sdaX, sclX, gp17X, gp26X) => [
    { id: "3V3",  x: startX, y: yBot, label: "3V3 Power" },
    { id: "5V",   x: startX, y: yTop, label: "5V Power" },
    { id: "SDA",  x: sdaX,   y: yBot, label: "GPIO2 (I2C SDA)" },
    { id: "SCL",  x: sclX,   y: yBot, label: "GPIO3 (I2C SCL)" },
    { id: "GND",  x: gndX,   y: yTop, label: "GND" },
    { id: "TX",   x: txX,    y: yTop, label: "GPIO14 (UART TX)" },
    { id: "RX",   x: rxX,    y: yTop, label: "GPIO15 (UART RX)" },
    { id: "GP17", x: gp17X,  y: yBot, label: "GPIO17" },
    { id: "GP18", x: gp17X,  y: yTop, label: "GPIO18 (PWM)" },
    { id: "GP27", x: gp17X + step, y: yBot, label: "GPIO27" },
    { id: "GP22", x: gp17X + step*2, y: yBot, label: "GPIO22" },
    { id: "GP26", x: gp26X,  y: yBot, label: "GPIO26" },
  ];
  const BOARD_PINS = {
    pi_zero: pi40Pins(22, 9.8, 11, 20, 41.6, 51.4, 61.2, 31.8, 41.6, 71.0, 188.6),
    rpi3:    pi40Pins(28, 8.6, 12, 20, 45.2, 53.8, 62.4, 36.6, 45.2, 71.0, 174.2),
    rpi4:    pi40Pins(28, 8.6, 12, 20, 45.2, 53.8, 62.4, 36.6, 45.2, 71.0, 174.2),
    rpi5:    pi40Pins(28, 8.6, 12, 20, 45.2, 53.8, 62.4, 36.6, 45.2, 71.0, 174.2),
    pi_pico: [
      { id: "TX", x: 8, y: 12, label: "GP0 (TX)" }, { id: "RX", x: 8, y: 21.5, label: "GP1 (RX)" },
      { id: "GND", x: 8, y: 31, label: "GND" }, { id: "GP2", x: 8, y: 40.5, label: "GP2" },
      { id: "GP4", x: 8, y: 59.5, label: "GP4 / SDA" }, { id: "GP5", x: 8, y: 69, label: "GP5 / SCL" },
      { id: "5V", x: 70, y: 12, label: "VBUS 5V" }, { id: "3V3", x: 70, y: 40.5, label: "3V3" },
      { id: "GP25", x: 70, y: 107, label: "LED / GP25" },
    ],
    nodemcu: [
      { id: "TX", x: 92, y: 16, label: "TX / GPIO1" }, { id: "RX", x: 92, y: 27.8, label: "RX / GPIO3" },
      { id: "D1", x: 92, y: 39.6, label: "D1 / SCL" }, { id: "D2", x: 92, y: 51.4, label: "D2 / SDA" },
      { id: "D4", x: 92, y: 75, label: "D4 / LED" }, { id: "3V3", x: 92, y: 86.8, label: "3V3" },
      { id: "GND", x: 92, y: 98.6, label: "GND" }, { id: "D5", x: 92, y: 110.4, label: "D5" },
      { id: "A0", x: 8, y: 16, label: "A0 (ADC)" }, { id: "VIN", x: 8, y: 145.8, label: "VIN 5V" },
    ],
    d1_mini: [
      { id: "TX", x: 84, y: 16, label: "TX" }, { id: "RX", x: 84, y: 29.7, label: "RX" },
      { id: "D1", x: 84, y: 43.4, label: "D1 / SCL" }, { id: "D2", x: 84, y: 57.1, label: "D2 / SDA" },
      { id: "D4", x: 84, y: 84.5, label: "D4 / LED" }, { id: "GND", x: 84, y: 98.2, label: "GND" },
      { id: "5V", x: 8, y: 98.2, label: "5V" }, { id: "3V3", x: 8, y: 84.5, label: "3V3" },
    ],
    esp32_s3: [
      { id: "TX", x: 96, y: 16, label: "TX / IO43" }, { id: "RX", x: 96, y: 28.5, label: "RX / IO44" },
      { id: "IO8", x: 96, y: 53.5, label: "IO8 / SDA" }, { id: "IO9", x: 96, y: 66, label: "IO9 / SCL" },
      { id: "IO48", x: 96, y: 78.5, label: "IO48 / RGB" }, { id: "GND", x: 96, y: 141, label: "GND" },
      { id: "3V3", x: 8, y: 16, label: "3V3" }, { id: "5V", x: 8, y: 141, label: "5V" },
    ],
    esp32_c3: [
      { id: "TX", x: 78, y: 16, label: "TX / IO21" }, { id: "RX", x: 78, y: 31.4, label: "RX / IO20" },
      { id: "IO8", x: 78, y: 62.2, label: "IO8 / LED" }, { id: "GND", x: 78, y: 108.4, label: "GND" },
      { id: "5V", x: 8, y: 108.4, label: "5V" }, { id: "3V3", x: 8, y: 93, label: "3V3" },
    ],
    esp32_cam: [
      { id: "5V", x: 7, y: 20, label: "5V" }, { id: "GND", x: 7, y: 34, label: "GND" },
      { id: "TX", x: 89, y: 34, label: "U0T (TX)" }, { id: "RX", x: 89, y: 48, label: "U0R (RX)" },
      { id: "IO4", x: 89, y: 76, label: "IO4 (Flash LED)" }, { id: "3V3", x: 7, y: 104, label: "3V3" },
    ],
    xiao_s3: [
      { id: "TX", x: 68, y: 16, label: "D6 / TX" }, { id: "RX", x: 68, y: 28, label: "D7 / RX" },
      { id: "SDA", x: 6, y: 64, label: "D4 / SDA" }, { id: "SCL", x: 6, y: 76, label: "D5 / SCL" },
      { id: "5V", x: 68, y: 86, label: "5V" }, { id: "GND", x: 68, y: 76, label: "GND" }, { id: "3V3", x: 68, y: 64, label: "3V3" },
    ],
    pro_mini: [
      { id: "TX", x: 16, y: 8, label: "TX1" }, { id: "RX", x: 28, y: 8, label: "RX0" },
      { id: "GND", x: 40, y: 8, label: "GND" }, { id: "13", x: 136, y: 64, label: "D13 / LED" },
      { id: "VCC", x: 100, y: 64, label: "VCC" }, { id: "A4", x: 64, y: 64, label: "A4 / SDA" },
    ],
    leonardo: [
      { id: "TX", x: 224, y: 10, label: "D1 (TX)" }, { id: "RX", x: 212, y: 10, label: "D0 (RX)" },
      { id: "13", x: 104, y: 10, label: "D13 / LED" }, { id: "GND", x: 92, y: 10, label: "GND" },
      { id: "5V", x: 132, y: 166, label: "5V" }, { id: "3V3", x: 120, y: 166, label: "3V3" },
      { id: "A0", x: 168, y: 166, label: "A0" },
    ],
    uno: [
      { id: "13", x: 125, y: 9, label: "D13 / LED" }, { id: "12", x: 134.5, y: 9, label: "D12" },
      { id: "11", x: 144, y: 9, label: "D11 (PWM)" }, { id: "10", x: 153.5, y: 9, label: "D10 (PWM)" },
      { id: "9", x: 163, y: 9, label: "D9 (PWM)" }, { id: "8", x: 173, y: 9, label: "D8" },
      { id: "7", x: 189, y: 9, label: "D7" }, { id: "6", x: 198.5, y: 9, label: "D6 (PWM)" },
      { id: "5", x: 208, y: 9, label: "D5 (PWM)" }, { id: "4", x: 217.5, y: 9, label: "D4" },
      { id: "3", x: 227, y: 9, label: "D3 (PWM)" }, { id: "2", x: 236.5, y: 9, label: "D2" },
      { id: "TX", x: 246, y: 9, label: "D1 (TX)" }, { id: "RX", x: 255.5, y: 9, label: "D0 (RX)" },
      { id: "GND", x: 115.5, y: 9, label: "GND" }, { id: "3V3", x: 150, y: 191.5, label: "3.3V" },
      { id: "5V", x: 160, y: 191.5, label: "5V" }, { id: "A0", x: 208, y: 191.5, label: "A0" },
      { id: "A4", x: 246, y: 191.5, label: "A4 (SDA)" }, { id: "A5", x: 255.5, y: 191.5, label: "A5 (SCL)" },
    ],
    nano: [
      { id: "TX", x: 154.1, y: 4.8, label: "TX1" }, { id: "RX", x: 144.5, y: 4.8, label: "RX0" },
      { id: "GND", x: 125.3, y: 4.8, label: "GND" }, { id: "D2", x: 115.7, y: 4.8, label: "D2" },
      { id: "D3", x: 106.1, y: 4.8, label: "D3 (PWM)" }, { id: "D4", x: 96.5, y: 4.8, label: "D4" },
      { id: "13", x: 19.7, y: 62.4, label: "D13 / LED" }, { id: "3V3", x: 29.3, y: 62.4, label: "3.3V" },
      { id: "A0", x: 48.5, y: 62.4, label: "A0" }, { id: "5V", x: 125.3, y: 62.4, label: "5V" },
    ],
    mega: [
      { id: "13", x: 129, y: 9, label: "D13 / LED" }, { id: "GND", x: 119, y: 9, label: "GND" },
      { id: "SDA", x: 100, y: 9, label: "SDA" }, { id: "SCL", x: 90, y: 9, label: "SCL" },
      { id: "TX", x: 247.5, y: 9, label: "TX0" }, { id: "RX", x: 257.5, y: 9, label: "RX0" },
      { id: "TX1", x: 299.5, y: 9, label: "TX1" }, { id: "RX1", x: 309, y: 9, label: "RX1" },
      { id: "5V", x: 160, y: 184.5, label: "5V" }, { id: "3V3", x: 150, y: 184.5, label: "3.3V" },
      { id: "A0", x: 208, y: 184.5, label: "A0" },
    ],
    esp32: [
      { id: "3V3", x: 101.3, y: 158.5, label: "3V3" }, { id: "GND", x: 101.3, y: 149, label: "GND" },
      { id: "VIN", x: 5, y: 158.5, label: "VIN 5V" }, { id: "D2", x: 101.3, y: 130.4, label: "D2 / LED" },
      { id: "D4", x: 101.3, y: 120, label: "D4" }, { id: "RX", x: 101.3, y: 110.8, label: "RX2 (IO16)" },
      { id: "TX", x: 101.3, y: 101, label: "TX2 (IO17)" }, { id: "D18", x: 101.3, y: 81.7, label: "D18" },
      { id: "D21", x: 101.3, y: 62.9, label: "D21 (SDA)" }, { id: "D22", x: 101.3, y: 34, label: "D22 (SCL)" },
    ],
    rp2040_nano: [
      { id: "TX", x: 154, y: 5, label: "TX" }, { id: "RX", x: 144, y: 5, label: "RX" },
      { id: "GND", x: 125, y: 5, label: "GND" }, { id: "13", x: 20, y: 62, label: "D13" },
      { id: "5V", x: 125, y: 62, label: "5V" },
    ],
  };
  BOARD_PINS.pi_pico_w = BOARD_PINS.pi_pico;

  const EXTRA_PINS = {
    ssd1306: [
      { id: "DATA", x: 36.5, y: 12.5, label: "SDA" }, { id: "CLK", x: 45.5, y: 12.5, label: "SCL" },
      { id: "VIN", x: 93.5, y: 12.5, label: "VCC" }, { id: "GND", x: 103.5, y: 12, label: "GND" },
    ],
    mpu6050: [
      { id: "SDA", x: 45.6, y: 5.78, label: "SDA" }, { id: "SCL", x: 55.2, y: 5.78, label: "SCL" },
      { id: "GND", x: 64.8, y: 5.78, label: "GND" }, { id: "VCC", x: 74.4, y: 5.78, label: "VCC" },
    ],
    dht22: [
      { id: "VCC", x: 15, y: 114.9, label: "VCC" }, { id: "SDA", x: 24.5, y: 114.9, label: "DATA" },
      { id: "GND", x: 43.8, y: 114.9, label: "GND" },
    ],
    microsd: [
      { id: "GND", x: 76.7, y: 28.5, label: "GND" }, { id: "SCK", x: 76.7, y: 38.2, label: "SCK" },
      { id: "VCC", x: 76.7, y: 47.6, label: "VCC" }, { id: "DI", x: 76.7, y: 57.5, label: "MOSI" },
      { id: "CS", x: 76.7, y: 66.9, label: "CS" },
    ],
    joystick: [
      { id: "VCC", x: 33, y: 115.8, label: "VCC" }, { id: "VERT", x: 42.6, y: 115.8, label: "VRy" },
      { id: "HORZ", x: 52.2, y: 115.8, label: "VRx" }, { id: "SEL", x: 61.8, y: 115.8, label: "SW" },
      { id: "GND", x: 71.4, y: 115.8, label: "GND" },
    ],
  };

  // Default starter code for every board family
  const pyTpl = (title, ledPin="GP17") => `# ${title} — main.py (edit & click Run or Auto!)
tick = 0

def setup():
    print("${title} booted (UART + GPIO ready)")

def loop(t):
    global tick
    tick += 1
    if tick % 36 == 1:
        seq = tick // 36 + 1
        uart.send(f"MSG #{seq} temp={env.tempC:.1f}C")
        GPIO.output("${ledPin}", 1)
    elif tick % 36 == 14:
        GPIO.output("${ledPin}", 0)
    rx = uart.read()
    if rx:
        print(f"RX <- {rx}")
`;
  const inoTpl = (title, ledPin="13") => `// ${title} — sketch.ino (edit & click Compile & Run!)
int count = 0;

void setup() {
  Serial.begin(115200);
  Serial.println("${title} online!");
}

void loop() {
  count++;
  String rx = uart.read();
  if (rx) {
    Serial.println("RX: " + rx);
    digitalWrite("${ledPin}", 1);
    uart.send("ACK_" + count);
  } else if (count % 22 == 0) {
    digitalWrite("${ledPin}", 0);
  }
  if (count % 65 == 0) {
    Serial.println("${title} alive #" + count);
  }
}
`;
  const DEFAULT_BOARD_CODE = {
    pi_zero: pyTpl("Pi Zero 2 W"),
    rpi3: pyTpl("Raspberry Pi 3B+"),
    rpi4: pyTpl("Raspberry Pi 4B"),
    rpi5: pyTpl("Raspberry Pi 5"),
    pi_pico: pyTpl("Pi Pico RP2040", "GP25"),
    pi_pico_w: pyTpl("Pi Pico W", "GP25"),
    uno: inoTpl("Arduino Uno", "13"),
    nano: inoTpl("Arduino Nano", "13"),
    mega: inoTpl("Arduino Mega 2560", "13"),
    leonardo: inoTpl("Arduino Leonardo", "13"),
    pro_mini: inoTpl("Arduino Pro Mini", "13"),
    rp2040_nano: inoTpl("Nano RP2040", "13"),
    esp32: inoTpl("ESP32 DevKit V1", "D2"),
    esp32_s3: inoTpl("ESP32-S3 DevKitC", "IO48"),
    esp32_c3: inoTpl("ESP32-C3 SuperMini", "IO8"),
    esp32_cam: inoTpl("ESP32-CAM", "IO4"),
    xiao_s3: inoTpl("XIAO ESP32-S3", "TX"),
    nodemcu: inoTpl("NodeMCU ESP8266", "D4"),
    d1_mini: inoTpl("Wemos D1 Mini", "D4"),
  };

  // Safe Python-subset -> JS transpiler (real indent-aware execution!)
  function transpileSimplePython(src) {
    const rawLines = src.replace(/\r\n/g, "\n").split("\n");
    const out = [];
    const indents = [0];
    const globals = new Set();
    for (const ln of rawLines) {
      const m = ln.match(/^\s*global\s+(.+)$/);
      if (m) m[1].split(",").forEach(g => globals.add(g.trim()));
    }
    const convExpr = e => e
      .replace(/(\b[\w.)]+|\([^)]+\))\s*\/\/\s*([\w.(]+)/g, "Math.floor(($1)/($2))")
      .replace(/\bf"([^"]*)"/g, (_, body) => "`" + body.replace(/\{([^}:]+)(?::\.(\d+)f)?\}/g, (_, ex, dec) => dec ? "${Number(" + ex + ").toFixed(" + dec + ")}" : "${" + ex + "}") + "`")
      .replace(/\bf'([^']*)'/g, (_, body) => "`" + body.replace(/\{([^}:]+)(?::\.(\d+)f)?\}/g, (_, ex, dec) => dec ? "${Number(" + ex + ").toFixed(" + dec + ")}" : "${" + ex + "}") + "`")
      .replace(/\bTrue\b/g, "true").replace(/\bFalse\b/g, "false").replace(/\bNone\b/g, "null")
      .replace(/\band\b/g, "&&").replace(/\bor\b/g, "||").replace(/\bnot\s+/g, "!");

    for (let raw of rawLines) {
      let stripped = "", inStr = null;
      for (let i = 0; i < raw.length; i++) {
        const ch = raw[i];
        if ((ch === '"' || ch === "'") && raw[i-1] !== "\\") inStr = inStr === ch ? null : (inStr || ch);
        if (ch === "#" && !inStr) break;
        stripped += ch;
      }
      if (!stripped.trim()) continue;
      if (/^\s*(import |from |global )/.test(stripped)) continue;
      const indent = raw.match(/^(\s*)/)[1].replace(/\t/g, "    ").length;
      while (indent < indents[indents.length - 1]) { indents.pop(); out.push("}"); }
      let line = stripped.trim();

      if (/^def\s+(\w+)\s*\(([^)]*)\)\s*:$/.test(line)) {
        const [, fn, args] = line.match(/^def\s+(\w+)\s*\(([^)]*)\)\s*:$/);
        out.push(`function ${fn}(${args}) {`);
        indents.push(indent + 1);
      } else if (/^if\s+(.+):$/.test(line)) {
        out.push(`if (${convExpr(line.slice(3, -1).trim())}) {`);
        indents.push(indent + 1);
      } else if (/^elif\s+(.+):$/.test(line)) {
        out.push(`else if (${convExpr(line.slice(5, -1).trim())}) {`);
        indents.push(indent + 1);
      } else if (line === "else:") {
        out.push("else {");
        indents.push(indent + 1);
      } else if (/^for\s+(\w+)\s+in\s+range\(([^)]+)\)\s*:$/.test(line)) {
        const [, v, rng] = line.match(/^for\s+(\w+)\s+in\s+range\(([^)]+)\)\s*:$/);
        const pts = rng.split(",").map(s => s.trim());
        const start = pts.length >= 2 ? pts[0] : "0";
        const end = pts.length >= 2 ? pts[1] : pts[0];
        out.push(`for (let ${v} = ${start}; ${v} < ${end}; ${v}++) {`);
        indents.push(indent + 1);
      } else if (/^(\w+)\s*=\s*(.+)$/.test(line) && !/==/.test(line.split("=")[0])) {
        const [, name, rhs] = line.match(/^(\w+)\s*=\s*(.+)$/);
        if (indents.length === 1) out.push(`var ${name} = ${convExpr(rhs)};`);
        else if (globals.has(name)) out.push(`${name} = ${convExpr(rhs)};`);
        else out.push(`var ${name} = ${convExpr(rhs)};`);
      } else {
        line = convExpr(line).replace(/([^,(]+?)\s+if\s+([^,)]+?)\s+else\s+([^,)]+)/g, "($2 ? $1 : $3)");
        out.push(line + ";");
      }
    }
    while (indents.length > 1) { indents.pop(); out.push("}"); }
    return out.join("\n");
  }

  function transpileSimpleArduino(src) {
    return src
      .replace(/^\s*#include.*$/gm, "")
      .replace(/\bvoid\s+(\w+)\s*\(([^)]*)\)/g, (_, fn, args) =>
        `function ${fn}(${args.replace(/\b(int|float|double|long|unsigned|bool|String|char|const)\b/g, "").replace(/\s+/g, " ").trim()})`)
      .replace(/\b(constexpr\s+|const\s+)?(unsigned\s+)?(int|float|double|long|bool|uint8_t|uint16_t|uint32_t|String)\s+(\w+)\s*=/g, "var $4 =")
      .replace(/Serial\.begin\([^)]*\)\s*;?/g, "")
      .replace(/pinMode\([^)]*\)\s*;?/g, "")
      .replace(/delay\([^)]*\)\s*;?/g, "");
  }

  // Zero-dependency offline syntax highlighter (keeps native textarea typing 100% crisp!)
  function highlightCode(src, lang) {
    const esc = s => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
    const kw = lang === "python"
      ? /\b(def|return|if|elif|else|for|in|range|while|import|from|as|global|True|False|None|and|or|not|pass|break|continue)\b/g
      : /\b(void|int|float|double|long|bool|char|String|const|constexpr|let|var|if|else|for|while|return|function|true|false|null|typeof|new|unsigned|uint8_t|uint16_t|uint32_t)\b/g;
    const tokRe = lang === "python"
      ? /(#[^\n]*|f?"(?:\\.|[^"\\])*"|f?'(?:\\.|[^'\\])*'|\b\d+(?:\.\d+)?\b|\b[A-Za-z_]\w*(?=\s*\()|\b[A-Za-z_]\w*\b)/g
      : /(\/\/[^\n]*|\/\*[\s\S]*?\*\/|^\s*#\w+[^\n]*|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|\b\d+(?:\.\d+)?\b|\b[A-Za-z_]\w*(?=\s*\()|\b[A-Za-z_]\w*\b)/gm;
    let out = "", last = 0, m;
    while ((m = tokRe.exec(src)) !== null) {
      out += esc(src.slice(last, m.index));
      const t = m[0];
      if ((lang === "python" && t[0] === "#") || t.startsWith("//") || t.startsWith("/*")) out += `<span class="tok-cmt">${esc(t)}</span>`;
      else if (lang !== "python" && t.trimStart().startsWith("#")) out += `<span class="tok-pp">${esc(t)}</span>`;
      else if (t[0] === '"' || t[0] === "'" || t.startsWith('f"') || t.startsWith("f'")) out += `<span class="tok-str">${esc(t)}</span>`;
      else if (/^\d/.test(t)) out += `<span class="tok-num">${esc(t)}</span>`;
      else if (new RegExp(`^${kw.source}$`).test(t)) out += `<span class="tok-kw">${esc(t)}</span>`;
      else if (src[m.index + t.length] === "(") out += `<span class="tok-fn">${esc(t)}</span>`;
      else out += esc(t);
      last = m.index + t.length;
    }
    return out + esc(src.slice(last)) + (src.endsWith("\n") ? " " : "");
  }
"""
