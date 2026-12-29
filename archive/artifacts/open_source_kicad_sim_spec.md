# Open-Source Spec: All-in-One Universal KiCad → Velxio Simulator

> **Working Name:** `Velxio-KiCad` *(or `OpenBoardSim`)* — **License:** `AGPLv3` *(required when building on top of Velxio's open-source edition; check commercial dual-license rules only if closing the source).*
>
> **Core Goal:** Drop in **any** KiCad 8 project (`.kicad_sch` + `.kicad_pcb`) — from a simple Arduino shield to **`RoboESP-S3 v5.0 Pi-Hybrid`** — and automatically get a **live virtual board** running real firmware, real I2C/SPI/UART/CAN peripherals, power/safety simulation, and a live 3D twin.

---

## 1. Is Velxio Built in a Good Language?

**Yes — very solid, practical stack for an open-source hardware tool.** It is *not* pure Rust (which makes it **easier** for web + Python + embedded contributors to jump in):

| Layer | Language / Tech | Why It's Good (or Weak) |
| :--- | :--- | :--- |
| **Frontend UI & Canvas** | **TypeScript + React + Vite + Monaco Editor** | Fast 60 FPS UI, huge contributor pool, native browser WASM support. |
| **Light MCU Emulators** | **TypeScript / JS / WASM** (`avr8js`, `rp2040js`, custom RISC-V) | Instant zero-install simulation in the browser for Arduino, RP2040, ESP32-C3. |
| **Heavy CPU Emulators** | **C / C++ (`libqemu`)** bridged via **WebSockets** | Real instruction-accurate emulation for **`ESP32-S3`** (Xtensa) and **`Raspberry Pi`** (ARM Linux). |
| **Backend & Compiler** | **Python + FastAPI + Uvicorn + Docker** | Async `arduino-cli` / `ESP-IDF` builds — **perfect fit** for our KiCad parser & power co-simulator! |
| **Custom Chips SDK** | **C → WebAssembly (`velxio-chips`)** | Near-native speed, tiny sandboxed `.wasm` files that run on any OS/browser. |
| **Packaging** | **Docker + Docker Compose** | One command (`docker compose up`) gives every contributor identical toolchains. |

**Honest weaknesses to know upfront:**
- **Not ideal for sub-microsecond SPICE transistor math** (we shouldn't replace `LTspice` — we model *behavioral* power rails & safety rules, and optionally hand off buck stages to `ngspice`).
- **`AGPLv3` copyleft:** If you fork/host Velxio publicly as a web app, you **must** keep your changes open-source under `AGPLv3`. (Great for a free FOSS project!)
- **QEMU backend uses Docker/Linux:** Windows contributors run it cleanly via **Docker Desktop / WSL2**.

---

## 2. High-Level System Architecture

```mermaid
flowchart TD
    A["User Drops KiCad 8 Project (.kicad_sch + .kicad_pcb)"] --> B["Layer 1: Universal KiCad Importer (Python/FastAPI)"]
    B --> C["Canonical Board Graph (board.json: parts, nets, pins, coords, layers)"]
    C --> D["Layer 2: Part Matcher & Rule Engine (YAML DB)"]
    D --> E["Safety & Electrical Lint (I2C collisions, voltage domains, strapping pins)"]
    D --> F["Layer 3: Virtual Peripheral Pack (C -> WASM via velxio-chips)"]
    C --> G["Layer 4: Behavioral Power & BMS Engine (Python/TS)"]
    F --> H["Layer 5: Velxio Runtime Orchestrator"]
    G --> H
    H --> I["ESP32-S3 / AVR / RP2040 / STM32 Emulators"]
    H --> J["Raspberry Pi Linux QEMU (UART / Shutdown / Alive Bridge)"]
    I --> K["Interactive 3D PCB Twin + Oscilloscope + OLED + Motors + Serial"]
    J --> K
```

---

## 3. Detailed Spec of the 5 Layers We Build

### Layer 1 — Universal KiCad Importer (`backend/kicad_bridge/`)
*Language: Python 3.12 (plugs straight into Velxio's FastAPI backend)*
- Parses KiCad 7/8 `.kicad_sch`, `.kicad_pcb`, `.kicad_pro`, and `BOM_*.csv` **with zero KiCad install required** (reuses proven S-expression parsing!).
- Emits a single standardized **`board.schema.json`**:
  - Board outline, thickness, layer stackup (`2/4/6` layers), keepout zones, mounting holes.
  - Every component (`ref`, `value`, `mpn`, `lcsc`, `footprint`, `x`, `y`, `rot`, `side: F.Cu/B.Cu`, `dnp`).
  - Complete netlist (`net_name -> [ref.pin, ...]`).
  - Exact pad geometry & copper tracks for the 3D twin and net highlighter.
- **Stretch:** Add Eagle/Altium netlist import later via `universal-netlist` format.

### Layer 2 — Component Catalog & Electrical Safety Engine (`catalog/`)
*Format: Declarative YAML manifests — super easy for the community to submit PRs!*
- Maps real part names / footprints / LCSC IDs to virtual models:
  - Example: `C2913202` / `ESP32-S3-WROOM-1-N16R8` → Velxio `esp32-s3` backend + Octal PSRAM flag (`IO35–37` reserved!).
- **Automatic Pre-Boot Electrical Guardrails** (runs *before* simulation starts!):
  - **I2C Address Collision Detector** (reads `A0/A1/A2` strapped nets to compute actual runtime address!).
  - **Voltage-Mismatch Detector** (flags `5 V` output wired straight to a `3.3 V` MCU pin without divider, or `3.3 V` rail tied directly into Pi `3.3 V`).
  - **Strapping & Reserved Pin Checker** (ESP32-S3 `IO35–37`, `IO45–46`, boot pins).
  - **Power Budget Estimator** (flags undersized buck/LDO vs connected servo/LED/Pi peak current).
  - **DNP & Jumper Aware** (lets user toggle `0 Ω` jumpers or DNP parts virtually!).

### Layer 3 — Open-Source WASM Chip Library (`chips/` via `velxio-chips`)
*Language: C99 compiled to `.wasm` with Emscripten / Clang*

Priority Wave 1 (covers **`RoboESP-S3 v5.0`** + 80% of robotics boards!):
| Chip | Bus | Virtual Behavior | UI Widget / Controls |
| :--- | :---: | :--- | :--- |
| **`PCA9685`** | I2C (`0x40–0x7F`) | Real `PRE_SCALE` freq (`50 Hz` / `1.5 kHz`), 16× 12-bit PWM regs | Live duty/angle bars |
| **`PCA9555`** | I2C (`0x20–0x27`) | 16-bit I/O dir/val regs + open-drain `nINT` | Clickable pin toggles |
| **`INA226`** | I2C (`0x40–0x4F`) | Real shunt/bus V/I/W math (`20 mΩ` customizable) + `ALERT` | Live wattmeter readout |
| **`BME280`** | I2C (`0x76/0x77`) | Register-accurate temp/hum/press + calibration NVM | Env sliders (°C, %RH, hPa) |
| **`VL53L0X`** | I2C (`0x29`) | Distance measurement polling/ranging | Obstacle distance slider |
| **`PCF8563T`** | I2C (`0x51`) | Live ticking RTC (syncs to host clock or accelerated time) | Time override toggle |
| **`DRV8833`** | GPIO/PWM | Dual H-bridge truth table, `nSLEEP`, `nFAULT`, `I_chop` | Spinning wheel animation |
| **`SSD1306/SH1106`** | I2C (`0x3C/3D`) | Live `128×64` pixel framebuffer | Crisp virtual OLED |
| **`WS2812B` Strip/Matrix** | 1-wire | Exact GRB bitstream decoder | Glowing RGB LEDs |
| **`MAX98357A` / `INMP441`** | I2S | Web Audio speaker output + mic tone/wav input | Play/mic test button |
| **`SN65HVD230` (CAN)** | UART/TWAI | Virtual CAN bus hub (multi-board frame viewer!) | Live CAN frame sniffer |

*(Wave 2: `MPU-6050` 3D tilt widget, `SX1262 LoRa` virtual radio mesh, `SD` card SPI backed by browser virtual filesystem, `IR TX/RX` NEC decoder!)*

### Layer 4 — Behavioral Power & BMS Co-Simulator (`engine/power_sim/`)
*Language: TypeScript (runs every simulation tick in the browser — instant feedback!)*
- Models **power graph propagation** from USB-C / 2S Battery → Charger (`IP2326`) → BMS (`HY2120-CB` OV/UV/OC trip!) → High-Side Switch (`AO4407A`) → Bucks (`TPS54302`, `TPS54531`, `SY8089` with real `UVLO` thresholds & `SS34` diode-OR).
- **Dynamic feedback:** Turning on motors/servos/Pi increases total current → updates **`INA226` I2C registers** in real time → drains virtual `2S` battery voltage → trips **`UVLO` / brownout reset** if the user pulls too much current!
- **Optional `ngspice` mode (Phase 4):** Run real transient SPICE sim on a selected sub-circuit (like `TPS54531` loop/ripple) inside the backend container.

### Layer 5 — Dual-Brain Orchestrator + Live 3D PCB Twin
- **Multi-MCU Sync:** Spawns multiple Velxio CPU targets in one project (e.g., `ESP32-S3` + `Raspberry Pi`), wires virtual **UART / CAN / SPI / GPIO** nets directly from `board.json` (e.g., `S3_TX_TO_PI ↔ Pi GPIO15 RXD`, `PI_SHUTDOWN ↔ Pi GPIO26`).
- **Live 3D PCB Twin (`Three.js` / WebGL):** Replaces our standalone `Canvas` viewer with the **actual KiCad PCB** synced live to simulation state — glowing RGB LEDs, real-time `OLED` texture, spinning wheels, blinking power LEDs, **click any pad to attach a virtual oscilloscope probe or multimeter!**
- **Fault Injection Panel:** Drag sliders to drop cell voltage, trigger motor stall/over-current, flip `SW3`, press `5-way nav`, or unplug USB-C — watch how your *real* firmware reacts!

---

## 4. Proposed Repository Layout

```text
velxio-kicad/
├── upstream/velxio/            # Git submodule or clean fork of davidmonterocrespo24/velxio (AGPLv3)
├── kicad_bridge/               # Python FastAPI plugin: .kicad_sch/.kicad_pcb -> board.json
│   ├── sexp_parser.py
│   ├── netlist_builder.py
│   ├── safety_lint.py          # I2C collisions, voltage domains, ESP32 strapping checks
│   └── power_graph.py
├── catalog/                    # Community YAML part definitions (MPN/LCSC -> WASM chip + pins)
│   ├── mcu/                    # esp32-s3.yaml, arduino-uno.yaml, rp2040.yaml, rpi-zero-2w.yaml
│   ├── i2c/                    # pca9685.yaml, pca9555.yaml, ina226.yaml, bme280.yaml, ...
│   └── power/                  # tps54302.yaml, tps54531.yaml, ip2326.yaml, hy2120.yaml
├── chips/                      # C99 -> WASM virtual IC library (velxio-chips SDK)
│   ├── pca9685/
│   ├── pca9555/
│   ├── ina226/
│   ├── bme280/
│   ├── vl53l0x/
│   ├── drv8833/
│   └── build_all.sh
├── frontend_3d/                # React + Three.js live 3D PCB twin + fault-injection HUD
├── examples/
│   └── roboesp_s3_v5/          # Flagship reference benchmark! (KiCad files + firmware)
├── docker-compose.yml          # One-command local dev (Frontend + FastAPI + QEMU + WASM build)
├── LICENSE                     # AGPL-3.0
└── README.md
```

---

## 5. 4-Phase Open-Source Roadmap

| Phase | Target | Deliverable (What Works) |
| :---: | :---: | :--- |
| **Phase 1 — MVP** | **Weeks 1–2** | `kicad_bridge` parses **any** KiCad 8 project → `board.json` + **Safety Lint CLI/Report** + **auto-generated Velxio/Wokwi project**. Benchmark passes on **`RoboESP-S3 v5.0`**! |
| **Phase 2 — Chip Pack** | **Weeks 3–4** | Build Wave-1 **`velxio-chips` WASM pack** (`PCA9685`, `PCA9555`, `INA226`, `BME280`, `VL53L0X`, `DRV8833`, `PCF8563`). Our real `v5.0` `main.cpp` boots and talks to all **9 virtual I2C devices**! |
| **Phase 3 — Power + 3D** | **Weeks 5–6** | Live **Behavioral Power & BMS engine** (feeding `INA226` + UVLO brownouts) + **live Three.js 3D PCB twin** with OLED framebuffer, RGB bar, spinning motors & fault sliders. |
| **Phase 4 — Dual-Brain + Community** | **Weeks 7–8+** | **Dual QEMU sync** (`ESP32-S3 ↔ Raspberry Pi` over virtual UART + safe shutdown), **virtual CAN sniffer**, optional **`ngspice` buck sim**, **GitHub Actions CI** + public docs site + contributor guide for adding new chips! |

---

## 6. Success Criteria (When We Know It Truly Works)
1. **Zero manual wiring:** Drop `RoboESP-S3.kicad_pcb` + `.kicad_sch` into the app → **every net, I2C address, and pin maps automatically**.
2. **Real firmware unmodified:** Compile `firmware/src/main.cpp` for `ESP32-S3` → **`scanI2C()` prints all 9 devices (`0x20, 0x29, 0x3C, 0x40, 0x41, 0x42, 0x51, 0x68, 0x76`)**!
3. **Real fault catching:** Drag `2S` cell voltage below `2.90 V` → **BMS cuts `VMOT`, `INA226` drops to `0 A`, and `ESP32-S3` detects low voltage via `IO1`!**
4. **Works on *other* boards too:** Drop in a simple Arduino Uno shield or custom ESP32-C3 sensor board → auto-parses, lints, and boots cleanly.

---

## 7. Next Immediate Decision to Kick Off
To start **Phase 1 today** inside a clean new repo folder `C:\Users\Admin\.gemini\antigravity\scratch\velxio-kicad`:
1. Confirm you want **`AGPLv3`** open-source license and a project name (e.g. `velxio-kicad` / `OpenBoardSim`).
2. Confirm whether **Phase 1** starts with the **Python `kicad_bridge` + Safety Lint + YAML catalog + first WASM chip (`PCA9685`)** right on your PC (no Docker needed for Phase 1!).
