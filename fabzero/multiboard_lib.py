"""Multi-board hardware catalog, CAD SVGs, Python/Arduino starter code & hot-upload runtime for FabZero Circuits."""

from __future__ import annotations

MULTIBOARD_CSS = r"""
  .board-node{border-radius:10px}
  .board-badge{
    position:absolute;top:-22px;left:0;right:0;display:flex;justify-content:space-between;align-items:center;
    font-family:var(--mono);font-size:10px;font-weight:700;color:#334155;pointer-events:auto;cursor:grab;white-space:nowrap;gap:6px
  }
  .board-badge .bstat{display:inline-flex;align-items:center;gap:3px;font-size:9.5px;padding:1px 5px;border-radius:999px;background:#fff;border:1px solid var(--border2);color:var(--ink3)}
  .board-badge .bstat.run{background:#dcfce7;border-color:#bbf7d0;color:#15803d}
  .board-badge .bstat.up{background:#e0f2fe;border-color:#bae6fd;color:#0369a1}
  .board-badge .bstat.err{background:#fee2e2;border-color:#fecaca;color:#b91c1c}
  .board-led{position:absolute;width:6px;height:6px;border-radius:50%;pointer-events:none;transition:.08s}
  .board-led.pwr{background:#22c55e;box-shadow:0 0 6px #22c55e}
  .board-led.act{background:#334155}
  .board-led.act.on{background:#38bdf8;box-shadow:0 0 8px #38bdf8}
  .board-led.tx.on{background:#f59e0b;box-shadow:0 0 8px #f59e0b}
  .pin.board-pin{width:8.5px;height:8.5px;border:1.3px solid rgba(251,191,36,.85);background:rgba(15,23,42,.38)}
  .pin.board-pin.hi{background:#22c55e;border-color:#fff;box-shadow:0 0 6px #22c55e}
  .pin.board-pin:hover{transform:translate(-50%,-50%) scale(1.6)}
  .code-bar{display:flex;align-items:center;gap:5px;padding:6px 10px;background:#f8fafc;border-bottom:1px solid var(--border);flex-wrap:wrap}
  .code-bar select{flex:1;min-width:130px;height:27px;border:1px solid var(--border2);border-radius:6px;font-size:11.5px;font-family:var(--mono);padding:0 6px;background:#fff;color:var(--ink)}
  .up-pill{font-family:var(--mono);font-size:10px;font-weight:700;padding:2px 7px;border-radius:999px;background:#f1f5f9;color:var(--ink3);border:1px solid var(--border2);white-space:nowrap}
  .up-pill.up{background:#e0f2fe;color:#0369a1;border-color:#bae6fd}
  .up-pill.ok{background:#dcfce7;color:#15803d;border-color:#bbf7d0}
  .up-pill.err{background:#fee2e2;color:#b91c1c;border-color:#fecaca}
  .auto-lbl{display:inline-flex;align-items:center;gap:4px;font-size:10.5px;font-weight:600;color:var(--ink2);cursor:pointer;user-select:none;white-space:nowrap}
  .auto-lbl input{accent-color:#16a34a;margin:0}
  .honest-note{padding:5px 10px;background:#fefce8;border-top:1px solid #fef08a;font-size:10px;color:#713f12;line-height:1.35}
"""

MULTIBOARD_JS = r"""
  // ── Multi-Board SVG Artwork (Raspberry Pi Zero 2 W, Pi 4B, Pico, NodeMCU ESP8266) ──
  const piZeroSvg = id => {
    const pins = [];
    for (let i = 0; i < 20; i++) {
      const px = 22 + i * 9.8;
      pins.push(`<circle cx="${px}" cy="11" r="2.2" fill="#facc15" stroke="#854d0e" stroke-width="0.6"/>`);
      pins.push(`<circle cx="${px}" cy="20" r="2.2" fill="#facc15" stroke="#854d0e" stroke-width="0.6"/>`);
    }
    return `<svg width="248" height="114" viewBox="0 0 248 114" class="part-drag-handle" style="filter:drop-shadow(0 8px 18px rgba(15,23,42,.22))">
      <rect x="1" y="1" width="246" height="112" rx="10" fill="#15803d" stroke="#14532d" stroke-width="1.6"/>
      <rect x="5" y="5" width="238" height="104" rx="7" fill="none" stroke="rgba(255,255,255,.16)" stroke-width="0.8"/>
      <!-- Mounting holes -->
      ${[[12,12],[236,12],[12,102],[236,102]].map(([x,y])=>`<circle cx="${x}" cy="${y}" r="5.5" fill="#facc15"/><circle cx="${x}" cy="${y}" r="3.4" fill="#eef2f6"/>`).join("")}
      <!-- 40-pin GPIO header -->
      <rect x="16" y="6" width="206" height="20" rx="2.5" fill="#1e293b" stroke="#0f172a" stroke-width="0.8"/>
      ${pins.join("")}
      <!-- Broadcom RP3A0-AU SiP -->
      <rect x="92" y="42" width="46" height="44" rx="2" fill="#1e293b" stroke="#475569" stroke-width="1"/>
      <text x="115" y="62" font-size="6.8" fill="#cbd5e1" font-family="monospace" text-anchor="middle" font-weight="700">RP3A0</text>
      <text x="115" y="72" font-size="5.5" fill="#94a3b8" font-family="monospace" text-anchor="middle">Pi Zero 2 W</text>
      <!-- WiFi RF shield -->
      <rect x="34" y="44" width="38" height="30" rx="2" fill="#cbd5e1" stroke="#64748b" stroke-width="1"/>
      <text x="53" y="61" font-size="5.6" fill="#334155" font-family="monospace" text-anchor="middle" font-weight="700">WiFi/BT</text>
      <!-- microSD cage -->
      <rect x="2" y="42" width="24" height="36" rx="2" fill="#94a3b8" stroke="#475569" stroke-width="1"/>
      <text x="14" y="62" font-size="5" fill="#0f172a" font-family="monospace" text-anchor="middle" transform="rotate(-90 14 62)">SD</text>
      <!-- CSI ribbon connector -->
      <rect x="220" y="34" width="26" height="46" rx="2" fill="#f8fafc" stroke="#64748b" stroke-width="0.9"/>
      <rect x="239" y="37" width="6" height="40" rx="1" fill="#334155"/>
      <!-- Mini-HDMI + Dual micro-USB -->
      <rect x="40" y="96" width="38" height="17" rx="2" fill="#cbd5e1" stroke="#475569" stroke-width="1"/>
      <text x="59" y="107" font-size="5.2" fill="#0f172a" font-family="monospace" text-anchor="middle">HDMI</text>
      <rect x="132" y="99" width="28" height="14" rx="2" fill="#cbd5e1" stroke="#475569" stroke-width="1"/>
      <text x="146" y="108" font-size="4.8" fill="#0f172a" font-family="monospace" text-anchor="middle">USB</text>
      <rect x="176" y="99" width="28" height="14" rx="2" fill="#cbd5e1" stroke="#475569" stroke-width="1"/>
      <text x="190" y="108" font-size="4.8" fill="#0f172a" font-family="monospace" text-anchor="middle">PWR</text>
      <text x="143" y="40" font-size="5.6" fill="#dcfce7" font-family="monospace" font-weight="700">PI ZERO 2 W</text>
      <text x="143" y="50" font-size="4.9" fill="#bbf7d0" font-family="monospace">GPIO 40-pin · Py</text>
      <text x="143" y="59" font-size="4.5" fill="#bbf7d0" font-family="monospace">TX14 RX15 SDA2</text>
    </svg>`;
  };

  const rpi4Svg = id => {
    const pins = [];
    for (let i = 0; i < 20; i++) {
      const px = 28 + i * 8.6;
      pins.push(`<circle cx="${px}" cy="12" r="2" fill="#facc15" stroke="#854d0e" stroke-width="0.5"/>`);
      pins.push(`<circle cx="${px}" cy="20" r="2" fill="#facc15" stroke="#854d0e" stroke-width="0.5"/>`);
    }
    return `<svg width="268" height="176" viewBox="0 0 268 176" class="part-drag-handle" style="filter:drop-shadow(0 10px 22px rgba(15,23,42,.24))">
      <rect x="1" y="1" width="266" height="174" rx="10" fill="#166534" stroke="#14532d" stroke-width="1.6"/>
      ${[[12,12],[184,12],[12,164],[184,164]].map(([x,y])=>`<circle cx="${x}" cy="${y}" r="6" fill="#facc15"/><circle cx="${x}" cy="${y}" r="3.6" fill="#eef2f6"/>`).join("")}
      <!-- 40-pin GPIO header -->
      <rect x="22" y="7" width="178" height="19" rx="2.5" fill="#1e293b" stroke="#0f172a" stroke-width="0.8"/>
      ${pins.join("")}
      <!-- Metallic Ethernet + Dual USB3 + Dual USB2 -->
      <rect x="206" y="18" width="60" height="44" rx="3" fill="#cbd5e1" stroke="#475569" stroke-width="1.2"/>
      <text x="236" y="43" font-size="7" fill="#0f172a" font-family="monospace" text-anchor="middle" font-weight="700">GbE</text>
      <rect x="210" y="72" width="56" height="40" rx="3" fill="#93c5fd" stroke="#1d4ed8" stroke-width="1"/>
      <text x="238" y="95" font-size="7" fill="#1e3a8a" font-family="monospace" text-anchor="middle" font-weight="700">USB 3</text>
      <rect x="210" y="120" width="56" height="40" rx="3" fill="#cbd5e1" stroke="#475569" stroke-width="1"/>
      <text x="238" y="143" font-size="7" fill="#0f172a" font-family="monospace" text-anchor="middle" font-weight="700">USB 2</text>
      <!-- Broadcom BCM2711 SoC + RAM + WiFi -->
      <rect x="82" y="64" width="46" height="46" rx="2" fill="#e2e8f0" stroke="#64748b" stroke-width="1.2"/>
      <text x="105" y="85" font-size="6.5" fill="#0f172a" font-family="monospace" text-anchor="middle" font-weight="700">BCM2711</text>
      <text x="105" y="95" font-size="5.5" fill="#475569" font-family="monospace" text-anchor="middle">Quad Cortex-A72</text>
      <rect x="138" y="70" width="32" height="36" rx="2" fill="#1e293b" stroke="#475569" stroke-width="1"/>
      <text x="154" y="90" font-size="6" fill="#cbd5e1" font-family="monospace" text-anchor="middle">RAM</text>
      <rect x="26" y="42" width="36" height="38" rx="2" fill="#cbd5e1" stroke="#64748b" stroke-width="1"/>
      <text x="44" y="63" font-size="5.8" fill="#334155" font-family="monospace" text-anchor="middle" font-weight="700">WiFi</text>
      <!-- USB-C + 2x Micro HDMI -->
      <rect x="24" y="158" width="28" height="17" rx="2" fill="#cbd5e1" stroke="#475569" stroke-width="1"/>
      <text x="38" y="169" font-size="4.8" fill="#0f172a" font-family="monospace" text-anchor="middle">USB-C</text>
      <rect x="66" y="160" width="24" height="15" rx="2" fill="#cbd5e1" stroke="#475569" stroke-width="1"/>
      <rect x="100" y="160" width="24" height="15" rx="2" fill="#cbd5e1" stroke="#475569" stroke-width="1"/>
      <text x="95" y="138" font-size="8" fill="#dcfce7" font-family="monospace" text-anchor="middle" font-weight="700">RASPBERRY PI 4B</text>
      <text x="95" y="150" font-size="5.6" fill="#bbf7d0" font-family="monospace" text-anchor="middle">40-pin GPIO · Python</text>
    </svg>`;
  };

  const piPicoSvg = id => {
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
      <text x="39" y="114" font-size="5.5" fill="#dcfce7" font-family="monospace" text-anchor="middle" font-weight="700">Pi Pico</text>
      <text x="39" y="124" font-size="4.6" fill="#bbf7d0" font-family="monospace" text-anchor="middle">MicroPython</text>
      ${pins.join("")}
    </svg>`;
  };

  const nodeMcuSvg = id => {
    const pins = [];
    for (let i = 0; i < 12; i++) {
      const py = 16 + i * 11.2;
      pins.push(`<circle cx="8" cy="${py}" r="2.7" fill="#e2e8f0" stroke="#64748b" stroke-width="0.7"/>`);
      pins.push(`<circle cx="92" cy="${py}" r="2.7" fill="#e2e8f0" stroke="#64748b" stroke-width="0.7"/>`);
    }
    return `<svg width="100" height="162" viewBox="0 0 100 162" class="part-drag-handle" style="filter:drop-shadow(0 8px 18px rgba(15,23,42,.24))">
      <rect x="1" y="1" width="98" height="160" rx="7" fill="#1e293b" stroke="#0f172a" stroke-width="1.5"/>
      <!-- PCB WiFi Antenna -->
      <path d="M26 16 v-8 h8 v8 h8 v-8 h8 v8 h8 v-8 h8 v8 h8" fill="none" stroke="#facc15" stroke-width="2"/>
      <!-- Metallic ESP-12E RF Shield -->
      <rect x="20" y="24" width="60" height="58" rx="3" fill="#cbd5e1" stroke="#64748b" stroke-width="1.2"/>
      <text x="50" y="50" font-size="7" fill="#0f172a" font-family="monospace" text-anchor="middle" font-weight="700">ESP-12E</text>
      <text x="50" y="61" font-size="5.6" fill="#334155" font-family="monospace" text-anchor="middle">ESP8266 WiFi</text>
      <text x="50" y="72" font-size="5.2" fill="#475569" font-family="monospace" text-anchor="middle">NodeMCU</text>
      <!-- CP2102 chip -->
      <rect x="38" y="96" width="24" height="22" rx="2" fill="#0f172a" stroke="#475569" stroke-width="0.8"/>
      <!-- RST + FLASH buttons + microUSB -->
      <rect x="22" y="138" width="12" height="10" rx="1.5" fill="#cbd5e1" stroke="#475569" stroke-width="0.8"/>
      <rect x="66" y="138" width="12" height="10" rx="1.5" fill="#cbd5e1" stroke="#475569" stroke-width="0.8"/>
      <rect x="37" y="146" width="26" height="15" rx="2" fill="#e2e8f0" stroke="#475569" stroke-width="1"/>
      <text x="50" y="133" font-size="5.6" fill="#94a3b8" font-family="monospace" text-anchor="middle">NodeMCU v3</text>
      ${pins.join("")}
    </svg>`;
  };

  // Board Pin Maps (shared between visual hotspots and wire coordinate solver)
  const BOARD_PINS = {
    pi_zero: [
      { id: "3V3",   x: 22,  y: 20, label: "3V3 Power" },
      { id: "5V",    x: 22,  y: 11, label: "5V Power" },
      { id: "SDA",   x: 31.8,y: 20, label: "GPIO2 (I2C SDA)" },
      { id: "SCL",   x: 41.6,y: 20, label: "GPIO3 (I2C SCL)" },
      { id: "GND",   x: 41.6,y: 11, label: "GND" },
      { id: "TX",    x: 51.4,y: 11, label: "GPIO14 (UART TX)" },
      { id: "RX",    x: 61.2,y: 11, label: "GPIO15 (UART RX)" },
      { id: "GP17",  x: 71.0,y: 20, label: "GPIO17" },
      { id: "GP18",  x: 71.0,y: 11, label: "GPIO18 (PWM)" },
      { id: "GP27",  x: 80.8,y: 20, label: "GPIO27" },
      { id: "GP22",  x: 90.6,y: 20, label: "GPIO22" },
      { id: "GP23",  x: 90.6,y: 11, label: "GPIO23" },
      { id: "GP24",  x: 100.4,y:11, label: "GPIO24" },
      { id: "GP25",  x: 110.2,y:11, label: "GPIO25" },
      { id: "GP26",  x: 188.6,y:20, label: "GPIO26 (Shutdown)" },
    ],
    rpi4: [
      { id: "3V3",   x: 28,  y: 20, label: "3V3 Power" },
      { id: "5V",    x: 28,  y: 12, label: "5V Power" },
      { id: "SDA",   x: 36.6,y: 20, label: "GPIO2 (SDA)" },
      { id: "SCL",   x: 45.2,y: 20, label: "GPIO3 (SCL)" },
      { id: "GND",   x: 45.2,y: 12, label: "GND" },
      { id: "TX",    x: 53.8,y: 12, label: "GPIO14 (TX)" },
      { id: "RX",    x: 62.4,y: 12, label: "GPIO15 (RX)" },
      { id: "GP17",  x: 71.0,y: 20, label: "GPIO17" },
      { id: "GP18",  x: 71.0,y: 12, label: "GPIO18" },
      { id: "GP27",  x: 79.6,y: 20, label: "GPIO27" },
      { id: "GP22",  x: 88.2,y: 20, label: "GPIO22" },
      { id: "GP26",  x: 174.2,y:20, label: "GPIO26" },
    ],
    pi_pico: [
      { id: "GP0",   x: 8,  y: 12,   label: "GP0 / TX0" },
      { id: "GP1",   x: 8,  y: 21.5, label: "GP1 / RX0" },
      { id: "GND",   x: 8,  y: 31,   label: "GND" },
      { id: "GP2",   x: 8,  y: 40.5, label: "GP2" },
      { id: "GP3",   x: 8,  y: 50,   label: "GP3" },
      { id: "GP4",   x: 8,  y: 59.5, label: "GP4 / SDA" },
      { id: "GP5",   x: 8,  y: 69,   label: "GP5 / SCL" },
      { id: "GP15",  x: 8,  y: 154.5,label: "GP15" },
      { id: "TX",    x: 8,  y: 12,   label: "GP0 (UART TX)" },
      { id: "RX",    x: 8,  y: 21.5, label: "GP1 (UART RX)" },
      { id: "3V3",   x: 70, y: 40.5, label: "3V3 OUT" },
      { id: "5V",    x: 70, y: 12,   label: "VBUS 5V" },
      { id: "GP25",  x: 70, y: 107,  label: "LED / GP25" },
      { id: "GP26",  x: 70, y: 97.5, label: "GP26 / ADC0" },
    ].filter((v, i, a) => a.findIndex(x => x.id === v.id) === i),
    nodemcu: [
      { id: "TX",    x: 92, y: 16,   label: "TX / GPIO1" },
      { id: "RX",    x: 92, y: 27.2, label: "RX / GPIO3" },
      { id: "D1",    x: 92, y: 38.4, label: "D1 / SCL (GPIO5)" },
      { id: "D2",    x: 92, y: 49.6, label: "D2 / SDA (GPIO4)" },
      { id: "D3",    x: 92, y: 60.8, label: "D3 (GPIO0)" },
      { id: "D4",    x: 92, y: 72,   label: "D4 / LED (GPIO2)" },
      { id: "3V3",   x: 92, y: 83.2, label: "3V3" },
      { id: "GND",   x: 92, y: 94.4, label: "GND" },
      { id: "D5",    x: 92, y: 105.6,label: "D5 (GPIO14)" },
      { id: "D6",    x: 92, y: 116.8,label: "D6 (GPIO12)" },
      { id: "D7",    x: 92, y: 128,  label: "D7 (GPIO13)" },
      { id: "A0",    x: 8,  y: 16,   label: "A0 (ADC)" },
      { id: "VIN",   x: 8,  y: 139.2,label: "VIN 5V" },
    ],
    uno: [
      { id: "13", x: 125, y: 9, label: "D13 / LED" },
      { id: "12", x: 134.5, y: 9, label: "D12" },
      { id: "11", x: 144, y: 9, label: "D11 (PWM)" },
      { id: "10", x: 153.5, y: 9, label: "D10 (PWM)" },
      { id: "9",  x: 163, y: 9, label: "D9 (PWM)" },
      { id: "8",  x: 173, y: 9, label: "D8" },
      { id: "7",  x: 189, y: 9, label: "D7" },
      { id: "6",  x: 198.5, y: 9, label: "D6 (PWM)" },
      { id: "5",  x: 208, y: 9, label: "D5 (PWM)" },
      { id: "4",  x: 217.5, y: 9, label: "D4" },
      { id: "3",  x: 227, y: 9, label: "D3 (PWM)" },
      { id: "2",  x: 236.5, y: 9, label: "D2" },
      { id: "TX", x: 246, y: 9, label: "D1 (TX)" },
      { id: "RX", x: 255.5, y: 9, label: "D0 (RX)" },
      { id: "GND",x: 115.5, y: 9, label: "GND" },
      { id: "3V3",x: 150, y: 191.5, label: "3.3V" },
      { id: "5V", x: 160, y: 191.5, label: "5V" },
      { id: "A0", x: 208, y: 191.5, label: "A0" },
      { id: "A4", x: 246, y: 191.5, label: "A4 (SDA)" },
      { id: "A5", x: 255.5, y: 191.5, label: "A5 (SCL)" },
    ],
    nano: [
      { id: "TX", x: 154.1, y: 4.8, label: "TX1" },
      { id: "RX", x: 144.5, y: 4.8, label: "RX0" },
      { id: "GND",x: 125.3, y: 4.8, label: "GND" },
      { id: "D2", x: 115.7, y: 4.8, label: "D2" },
      { id: "D3", x: 106.1, y: 4.8, label: "D3 (PWM)" },
      { id: "D4", x: 96.5,  y: 4.8, label: "D4" },
      { id: "D5", x: 86.9,  y: 4.8, label: "D5 (PWM)" },
      { id: "13", x: 19.7,  y: 62.4,label: "D13 / LED" },
      { id: "3V3",x: 29.3,  y: 62.4,label: "3.3V" },
      { id: "A0", x: 48.5,  y: 62.4,label: "A0" },
      { id: "5V", x: 125.3, y: 62.4,label: "5V" },
    ],
    mega: [
      { id: "13", x: 129, y: 9, label: "D13 / LED" },
      { id: "GND",x: 119, y: 9, label: "GND" },
      { id: "SDA",x: 100, y: 9, label: "SDA" },
      { id: "SCL",x: 90,  y: 9, label: "SCL" },
      { id: "TX", x: 247.5, y: 9, label: "TX0" },
      { id: "RX", x: 257.5, y: 9, label: "RX0" },
      { id: "TX1",x: 299.5, y: 9, label: "TX1" },
      { id: "RX1",x: 309,   y: 9, label: "RX1" },
      { id: "5V", x: 160, y: 184.5, label: "5V" },
      { id: "3V3",x: 150, y: 184.5, label: "3.3V" },
      { id: "A0", x: 208, y: 184.5, label: "A0" },
    ],
    esp32: [
      { id: "3V3",x: 101.3, y: 158.5, label: "3V3" },
      { id: "GND",x: 101.3, y: 149,   label: "GND" },
      { id: "VIN",x: 5,     y: 158.5, label: "VIN 5V" },
      { id: "D2", x: 101.3, y: 130.4, label: "D2 / LED" },
      { id: "D4", x: 101.3, y: 120,   label: "D4" },
      { id: "RX", x: 101.3, y: 110.8, label: "RX2 (IO16)" },
      { id: "TX", x: 101.3, y: 101,   label: "TX2 (IO17)" },
      { id: "D18",x: 101.3, y: 81.7,  label: "D18 (SCK)" },
      { id: "D21",x: 101.3, y: 62.9,  label: "D21 (SDA)" },
      { id: "D22",x: 101.3, y: 34,    label: "D22 (SCL)" },
    ],
    rp2040_nano: [
      { id: "TX", x: 154, y: 5, label: "TX" },
      { id: "RX", x: 144, y: 5, label: "RX" },
      { id: "GND",x: 125, y: 5, label: "GND" },
      { id: "13", x: 20,  y: 62,label: "D13" },
      { id: "5V", x: 125, y: 62,label: "5V" },
    ],
  };

  // Extra Sensor/Display pin maps (exact @wokwi/elements pixel coordinates)
  const EXTRA_PINS = {
    ssd1306: [
      { id: "DATA", x: 36.5, y: 12.5, label: "SDA" },
      { id: "CLK",  x: 45.5, y: 12.5, label: "SCL" },
      { id: "VIN",  x: 93.5, y: 12.5, label: "VCC" },
      { id: "GND",  x: 103.5,y: 12,   label: "GND" },
    ],
    mpu6050: [
      { id: "SDA", x: 45.6, y: 5.78, label: "SDA" },
      { id: "SCL", x: 55.2, y: 5.78, label: "SCL" },
      { id: "GND", x: 64.8, y: 5.78, label: "GND" },
      { id: "VCC", x: 74.4, y: 5.78, label: "VCC" },
    ],
    dht22: [
      { id: "VCC", x: 15,   y: 114.9, label: "VCC" },
      { id: "SDA", x: 24.5, y: 114.9, label: "DATA" },
      { id: "GND", x: 43.8, y: 114.9, label: "GND" },
    ],
    microsd: [
      { id: "GND", x: 76.7, y: 28.5, label: "GND" },
      { id: "SCK", x: 76.7, y: 38.2, label: "SCK" },
      { id: "VCC", x: 76.7, y: 47.6, label: "VCC" },
      { id: "DI",  x: 76.7, y: 57.5, label: "MOSI" },
      { id: "CS",  x: 76.7, y: 66.9, label: "CS" },
    ],
    joystick: [
      { id: "VCC",  x: 33,   y: 115.8, label: "VCC" },
      { id: "VERT", x: 42.6, y: 115.8, label: "VRy" },
      { id: "HORZ", x: 52.2, y: 115.8, label: "VRx" },
      { id: "SEL",  x: 61.8, y: 115.8, label: "SW" },
      { id: "GND",  x: 71.4, y: 115.8, label: "GND" },
    ],
  };

  // Default starter code per board type (edit anytime -> auto-uploads live!)
  const DEFAULT_BOARD_CODE = {
    pi_zero: `# Raspberry Pi Zero 2 W — main.py (edit to Auto-Upload!)
import time

tick = 0

def setup():
    print("Pi Zero 2 W booted (GPIO 40-pin ready)")

def loop(t):
    global tick
    tick += 1
    if tick % 35 == 1:
        msg = f"PING #{tick // 35 + 1} temp={env.tempC:.1f}C"
        uart.send(msg)
        GPIO.output("GP17", 1)
    elif tick % 35 == 12:
        GPIO.output("GP17", 0)
    rx = uart.read()
    if rx:
        print(f"RX <- {rx}")
`,
    rpi4: `# Raspberry Pi 4B — main.py (edit to Auto-Upload!)
tick = 0

def setup():
    print("Raspberry Pi 4B coordinator online")

def loop(t):
    global tick
    tick += 1
    rx = uart.read()
    if rx:
        print(f"HUB GOT: {rx}")
        uart.send(f"ACK:{rx}")
    if tick % 55 == 1:
        uart.send(f"HEARTBEAT t={t:.1f}s")
`,
    pi_pico: `# Raspberry Pi Pico (RP2040) — main.py
tick = 0

def setup():
    print("RP2040 MicroPython ready")

def loop(t):
    global tick
    tick += 1
    GPIO.output("GP25", 1 if (tick // 18) % 2 == 0 else 0)
    if tick % 48 == 1:
        uart.send("PICO_ALIVE")
    rx = uart.read()
    if rx:
        print(f"Pico RX: {rx}")
`,
    nodemcu: `// NodeMCU ESP8266 — sketch.ino (edit to Auto-Upload!)
int n = 0;

void setup() {
  Serial.println("NodeMCU ESP8266 WiFi bridge ready");
}

void loop(float t) {
  n++;
  String rx = uart.read();
  if (rx) {
    Serial.println("WiFi TX cloud <- " + rx);
    digitalWrite("D4", 1);
  } else if (n % 20 == 0) {
    digitalWrite("D4", 0);
  }
}
`,
    uno: `// Arduino Uno — sketch.ino (edit to Auto-Upload!)
int count = 0;

void setup() {
  Serial.println("Arduino Uno online (D13 LED + UART)");
}

void loop(float t) {
  count++;
  String rx = uart.read();
  if (rx) {
    Serial.println("UNO RX: " + rx);
    digitalWrite("13", 1);
    uart.send("UNO_OK");
  } else if (count % 18 == 0) {
    digitalWrite("13", 0);
  }
  if (count % 70 == 0) {
    Serial.println("UNO alive tick=" + count);
  }
}
`,
    nano: `// Arduino Nano — sketch.ino (edit to Auto-Upload!)
int k = 0;

void setup() {
  Serial.println("Arduino Nano worker online");
}

void loop(float t) {
  k++;
  digitalWrite("13", (k / 20) % 2);
  String rx = uart.read();
  if (rx) {
    Serial.println("NANO GOT: " + rx);
  }
}
`,
    mega: `// Arduino Mega 2560 — sketch.ino
int k = 0;

void setup() {
  Serial.println("Arduino Mega 2560 ready");
}

void loop(float t) {
  k++;
  String rx = uart.read();
  if (rx) Serial.println("MEGA RX: " + rx);
  if (k % 60 == 0) uart.send("MEGA_STATUS_OK");
}
`,
    esp32: `// ESP32 DevKit V1 — sketch.ino
int k = 0;

void setup() {
  Serial.println("ESP32 DevKit V1 online");
}

void loop(float t) {
  k++;
  digitalWrite("D2", (k / 16) % 2);
  String rx = uart.read();
  if (rx) Serial.println("ESP32 RX: " + rx);
  if (k % 50 == 0) uart.send("ESP32_RSSI=-54");
}
`,
    rp2040_nano: `// Nano RP2040 Connect — sketch.ino
void setup() {
  Serial.println("Nano RP2040 ready");
}

void loop(float t) {
  String rx = uart.read();
  if (rx) Serial.println("RP2040 RX: " + rx);
}
`,
  };

  // Safe browser Python-subset transpiler (for Raspberry Pi / Pico main.py live hot-upload!)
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
      } else if (/^(.+?)\s+if\s+(.+?)\s+else\s+(.+)$/.test(line)) {
        const ex = convExpr(line);
        out.push(ex + ";");
      } else {
        // Inline Python ternary `a if cond else b` inside call args
        line = convExpr(line).replace(/([^,(]+?)\s+if\s+([^,)]+?)\s+else\s+([^,)]+)/g, "($2 ? $1 : $3)");
        out.push(line + ";");
      }
    }
    while (indents.length > 1) { indents.pop(); out.push("}"); }
    return out.join("\n");
  }

  // Lightweight Arduino-C++ -> JS shim for Uno / Nano / Mega / NodeMCU / ESP32 sketches
  function transpileSimpleArduino(src) {
    return src
      .replace(/^\s*#include.*$/gm, "")
      .replace(/\bvoid\s+(\w+)\s*\(([^)]*)\)/g, (_, fn, args) =>
        `function ${fn}(${args.replace(/\b(int|float|double|long|unsigned|bool|String|char|const)\b/g, "").replace(/\s+/g, " ").trim()})`)
      .replace(/\b(constexpr\s+|const\s+)?(unsigned\s+)?(int|float|double|long|bool|uint8_t|uint16_t|uint32_t|String)\s+(\w+)\s*=/g, "var $4 =")
      .replace(/Serial\.begin\([^)]*\)\s*;?/g, "")
      .replace(/pinMode\([^)]*\)\s*;?/g, "");
  }
"""
