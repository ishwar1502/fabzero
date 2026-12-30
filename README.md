# FabZero

**Test, lint, and virtually boot *any* custom KiCad PCB before spending money on fabrication.**

FabZero is an open-source (`AGPL-3.0-only`) **Universal KiCad → Velxio Simulator Bridge & Pre-Fabrication Safety Linter**. It parses KiCad 7/8 `.kicad_sch` and `.kicad_pcb` files directly (zero KiCad install, zero third-party Python dependencies), catches dangerous electrical bugs before fab, resolves dynamic I2C addresses from copper nets and pull-up/pull-down resistor straps, and generates ready-to-run simulation bundles plus an **interactive offline PCB studio**.

> Built as a standalone bridge designed to plug into **[Velxio](https://github.com/davidmonterocrespo24/velxio)** (`AGPL-3.0`) and **Wokwi**.

![RoboESP-S3 v5.0 Pi-Hybrid Benchmark](archive/projects/roboesp-s3-v5/renders/v5_pi_hybrid_comparison.jpg)

---

## Architecture

```mermaid
flowchart LR
    K["KiCad 7/8 Project\n(.kicad_pcb + .kicad_sch)"] --> I["Importer\n(Edge.Cuts, pads, tracks, vias, DNP)"]
    C["Declarative Catalog\n(catalog/parts.json)"] --> I
    I --> B["board.json\n(fabzero/board@0.2)"]
    B --> L["Rule-Driven Safety Linter\n(I2C, Voltage, Strapping, Keepouts)"]
    C --> L
    L --> E["Dynamic Exporters\n(Velxio + Wokwi + Offline Studio)"]
    B --> E
    E --> O1["report.html (Interactive PCB Map)"]
    E --> O2["velxio_board.json"]
    E --> O3["wokwi_diagram.json + wokwi.toml"]
```

---

## Key Features (v1.0.0)

- **Pure Python 3.10+ stdlib** — zero runtime dependencies, zero KiCad installation needed, iterative S-expression parser handles large multi-layer routed PCBs safely.
- **Full PCB Geometry Extraction** — parses `Edge.Cuts` (`gr_rect`, `gr_line`, `gr_arc`, `gr_poly`), copper layers, keepout zones, component metadata (`LCSC`, `MPN`, `DNP` from schematics and footprints), pad dimensions/drills, copper tracks, and vias.
- **Declarative, Rule-Driven Safety Linter** — zero hardcoded board hacks:
  - `DUPLICATE_REFDES` — catches duplicate placed reference designators.
  - `I2C_COLLISION` — resolves runtime addresses from direct power rails **and 1-hop pull-up/pull-down resistor straps**, excluding `DNP` parts.
  - `ESP32_S3_PINS` / `ESP32_C3_PINS` — declarative reserved & strapping pin checks.
  - `RPI_POWER_ISO` — prevents 3.3 V back-feeding & dual-master I2C conflicts on Pi docks.
  - `IP2326_5V_LOCK` — verifies fast-charge negotiation pins stay locked when downstream rails are 5 V-rated.
  - `VOLTAGE_DOMAIN` — flags direct `>3.6 V` power rails tied to `3.3 V` MCU IO pins (recognizes resistor dividers to `GND`).
  - `KEEPOUT` — flags foreign components inside antenna/keepout zones (owner-aware).
  - `DANGLING_NETS` — catches single-pin nets (configurable via `--config`).
  - `SIM_COVERAGE` — breaks down Velxio native, WASM chip pack, behavioral power, and unmapped IC coverage.
- **Dynamic Wokwi & Velxio Exporters** — traces peripherals directly from the PCB netlist (including series resistors, voltage dividers, and daisy-chained `WS2812B` strips) and automatically discovers dual-brain MCU ↔ SBC UART/control nets.
- **100% Offline Interactive Studio (`report.html`)** — pan/zoom HTML5 Canvas PCB map with layer toggles, hover tooltips, click-to-highlight nets across all layers, searchable Safety/I2C/Components/Nets/Coverage tabs, and one-click JSON downloads. Zero external CDNs.

---

## Quickstart

```bash
# Run directly (no install required)
python -m fabzero inspect examples/roboesp_s3_v5/kicad --out out/v5_demo

# Validate the community part catalog
python -m fabzero validate-catalog

# Browse supported parts, chip status, power/BMS sim, dual-brain demo & local web studio
python -m fabzero list-parts
python -m fabzero chips
python -m fabzero sim
python -m fabzero dual-brain
python -m fabzero serve --port 8765   # http://127.0.0.1:8765

# Or run via Docker Compose
docker compose up --build

# Optional editable CLI install
pip install -e .
fabzero inspect examples/roboesp_s3_v5/kicad --out out/v5_demo
```

Outputs generated in `out/v5_demo/`:
- `report.html` — standalone offline interactive PCB map & verification dashboard
- `board.json` — canonical board graph (`fabzero/board@0.2`)
- `safety_report.json` — structured safety checks, resolved I2C addresses, power rails, and twin coverage
- `velxio_board.json` — Velxio dual-brain + WASM virtual chip bundle
- `wokwi_diagram.json` + `wokwi.toml` — netlist-derived Wokwi simulation project

Optional `--config rules.json` lets you configure board-specific allowances (e.g., `allowed_single_pin_nets` or `ignore_keepout_refs`) without touching FabZero code.

---

## Flagship Benchmark: `RoboESP-S3 v5.0 Pi-Hybrid`

| Metric | Result |
| :--- | :--- |
| **Board** | `100 × 100 mm`, 6-layer ENIG |
| **Parsed** | `214` components (`3` DNP), `173` nets, `2,293` tracks, `676` vias |
| **Smart Parts Mapped** | `35` parts (`16` Velxio native · `13` WASM chip · `6` behavioral power · `0` unmapped U-refs) |
| **I2C Bus Resolved** | `9` unique addresses (`0x20, 0x29, 0x3C, 0x40, 0x41, 0x42, 0x51, 0x68, 0x76`) |
| **Safety Gate** | `9 PASS · 0 WARN · 0 FAIL` |
| **Dual-Brain Link** | `U1 (esp32-s3) ↔ J25 (raspberry-pi-3)` auto-detected (`S3_TX_TO_PI`, `PI_TX_TO_S3`, `PI_ALIVE`, `PI_SHUTDOWN`) |
| **Wokwi Auto-Trace** | OLED, MPU-6050, HC-SR04 (through `R36` divider), microSD, and 9-LED WS2812B chain (through `R6`) |

---

## Repository Layout

```text
fabzero/
├── fabzero/             # Pure-Python core: sexp_parser, catalog, importer, safety_lint, exporter, cli
├── catalog/             # parts.json + JSON Schema (schema.json)
├── chips/               # Virtual IC library (C99 -> WASM for velxio-chips); starts with PCA9685
├── examples/            # Flagship benchmark KiCad project (roboesp_s3_v5)
├── tests/               # Unit & regression suite (RoboESP-S3 v5 + synthetic universal boards)
├── archive/             # Historical RoboESP-S3 v3/v4/v4.1/v5 hardware files, renders & specs
├── .github/workflows/   # CI workflow (catalog validation, unittest, benchmark inspect)
├── pyproject.toml       # PEP 621 package & CLI definition
├── CONTRIBUTING.md      # Contributor guide for catalog parts & WASM chips
└── LICENSE              # Full GNU AGPLv3 license text
```

---

## Roadmap

- [x] **Phase 1 — MVP (`v0.1.0`):** KiCad S-expression importer, I2C strap resolver, safety linter, HTML dashboard, RoboESP-S3 v5 benchmark.
- [x] **Phase 1.5 — Universal Polish (`v0.2.0`):** Full `Edge.Cuts` geometry, rule-driven catalog & safety checks, 1-hop pull-up/pull-down straps, voltage-domain & duplicate-refdes checks, dynamic Wokwi/Velxio exporters, interactive offline Canvas PCB studio, `pyproject.toml` & CI.
- [x] **Phase 2 — Wave-1 Virtual Chip Pack (`v0.3.0`):** Portable C99 + `.chip.json` + `.chip.wasm` models for all 7 core ICs (`PCA9685`, `PCA9555`, `INA226`, `BME280`, `VL53L0X`, `PCF8563T`, `DRV8833`), C99 host unit-test suite (`chips/tests/test_chips.c`), `chips/Dockerfile`, `fabzero chips` CLI, and live chip readiness badges inside `report.html`.
- [x] **Phase 3 — Behavioral Power/BMS + Live 3D PCB Twin (`v0.4.0`):** `fabzero/power_sim.py` + `fabzero sim` CLI (`IP2326` → `HY2120` 2S OV/UV/OC → `TPS54302`/`TPS54531`/`SY8089` + `DRV8833` stall), real base64-embedded `.chip.wasm` Hardware-in-the-Loop registers inside `report.html` (`INA226`, `BME280`, `VL53L0X`, `PCF8563`, `DRV8833`), live oscilloscope, fault presets, and a 100% offline 360° **3D PCB Twin** with exploded layers, OLED readout & live RGB status bar!
- [x] **Phase 4 — Dual-Brain Orchestrator + Web Studio & Docker (`v1.0.0`):** `fabzero/dual_brain.py` (`ESP32-S3 ↔ Raspberry Pi` `921,600` baud JSON UART, `PI_ALIVE`/`PI_SHUTDOWN`, unsafe hard-cut detector), zero-dependency drag-and-drop web app (`fabzero serve`), root `Dockerfile`, and `docker-compose.yml` with optional upstream Velxio profile!
- [x] **Phase 5 — Tinkercad-Grade Circuits Workbench (`v2.0.0`):** Full daylight CAD prototyping studio at `http://127.0.0.1:8765/workbench` — **real CAD-exact `RoboESP-S3 v5.0` Front/Back PCB artwork** (flip board to view live `1.3" OLED` + 8 glowing `WS2812B` LEDs on exact pads!), bundled **`@wokwi/elements`** photorealistic MIT hardware components (Servo, LED, Pushbutton, Potentiometer, Resistor, Buzzer, HC-SR04, NeoPixel, Slide Switch), precision custom SVG **Yellow TT Geared DC Motor** & **Half-Size Solderless Breadboard** (emerald strip hover + union-find continuity & short-circuit detector!), multi-bend shaded rubber jumper wires with color swatches, Undo/Redo, Rotate (`R`), floating Component Inspector popover, searchable visual Components drawer, and slide-out **Code + Serial Monitor** drawer running all 7 compiled `.chip.wasm` chips! *(100% offline, zero external CDNs.)*
- [x] **Phase 6 — Native Upstream Velxio Bridge (`v2.1.0`):** Verified directly against [`davidmonterocrespo24/velxio`](https://github.com/davidmonterocrespo24/velxio) — `fabzero/velxio_export.py` generates real **`velxio-project` `.vlx` files** (validated with Velxio's own `parse_vlx()`, exact `ssd1306` `DATA`/`CLK`/`VIN` pin aliases + real `main.cpp`!), `GET /api/demo/vlx` + `.vlx` download button inside `/workbench`, and 6 real **`velxio-chip.h` SDK adapters** (`chips/velxio_sdk/*_vx.c` + `velxio-chip/v1` `.chip.json`) ready to compile inside Velxio for real **Xtensa `ESP32-S3` QEMU** execution!
- [x] **Phase 7 — Unified Daylight CAD Suite (`v2.2.0`):** Brought Studio Home (`/`), the 2D/3D PCB Inspector & Power/Faults Lab (`report.html`), and the Circuits Workbench (`/workbench`) onto one cohesive daylight blueprint design system with a shared `Studio | Inspector & 3D | Circuits` switcher (server-only so offline `report.html` stays 100% self-contained), mobile-responsive header, live chip pack tiles, local toolchain detection, and quick Velxio launch link.
- [x] **Phase 8 — Multi-Board Lab & Live Auto-Upload (`v2.3.0`):** Expanded `/workbench` with a **`Boards & MCUs`** category (**Raspberry Pi Zero 2 W**, **Raspberry Pi 4B**, **Pi Pico RP2040**, **Arduino Uno**, **Arduino Nano**, **Arduino Mega 2560**, **NodeMCU ESP8266**, **ESP32 DevKit V1**, **Nano RP2040 Connect**) plus extra real `@wokwi/elements` sensors/displays (`OLED SSD1306`, `MPU-6050`, `DHT22`, `microSD`, `Joystick`). Add as many boards as you need, wire them together (`TX ↔ RX`, `GPIO → LED`, shared `GND`) with animated traveling data packets, switch each board's `main.py` / `sketch.ino` editor tab, and edit while running with debounced **Auto-Upload** hot-reload (restarts only the edited board without stopping the cluster). Includes a 5-board **`Multi-Board Cluster`** starter (`2× Pi Zero + Uno + Nano + NodeMCU`). *(Note: browser mode runs live Python GPIO/UART & Arduino sketches with instant hot-upload; full Raspberry Pi Linux OS needs real Pi SSH or velxio.dev, and real ESP32-S3 QEMU uses `.vlx` → `localhost:3080`.)*
- [x] **Phase 9 — Full Arduino/ESP/Pi Catalog, IDE Editor, Ports & Real GCC Proxy (`v2.4.0`):** Expanded to **20 boards** (adding **Pi 3B+**, **Pi 5**, **Pi Pico W**, **Arduino Leonardo**, **Arduino Pro Mini**, **ESP32-S3 DevKitC**, **ESP32-C3 SuperMini**, **ESP32-CAM**, **XIAO ESP32-S3**, **Wemos D1 Mini**). Upgraded the Code panel into a line-numbered, syntax-highlighted IDE (`Tab`/`Shift+Tab`, auto-indent `Enter`, `Ctrl+Enter` Compile & Run), clickable **`</>`** badges on every board (above jumper wires), visual board tabs, editable virtual **Port & Baud** synced with Inspector, **`All / This Board`** terminal filter, and **`Real GCC`** compilation proxied via `/api/velxio/compile` to local Velxio Docker (`:3080`) for real `arduino:avr:*`, `esp32:esp32:*`, and `rp2040:*` builds (verified **`arduino:avr:uno` compiled in `1.0 s` → `1,509 B` HEX**!).

### Running Real `ESP32-S3` C++ Firmware in Upstream Velxio (QEMU)
**Option A — Prebuilt official Docker image (fastest, no ESP-IDF build or license key needed):**
1. Start **Docker Desktop** and wait until it shows **Engine running**.
2. Run (single line, works in `cmd.exe` and PowerShell):
   `docker run -d --name velxio -p 3080:80 -v velxio-data:/app/data -v velxio-arduino-libs:/root/.arduino15 -v velxio-arduino-user-libs:/root/Arduino -v velxio-ccache:/var/cache/ccache -v velxio-build:/var/lib/velxio-build ghcr.io/davidmonterocrespo24/velxio:master`
3. Open `http://localhost:3080` and import `out/v5_demo/RoboESP-S3.vlx` (or click **`.vlx`** in FabZero Studio / Circuits) to compile & run `main.cpp` on QEMU. *(Note: self-hosted Velxio runs Arduino, RP2040, ESP32, ESP32-S3, and ESP32-C3 locally; Raspberry Pi Linux & STM32 are hosted-only at velxio.dev.)*

**Option B — Build upstream Velxio from source:**
1. Clone upstream Velxio locally (gitignored in FabZero):
   `git clone --depth 1 https://github.com/davidmonterocrespo24/velxio.git upstream/velxio`
2. Copy `upstream/velxio/.env.example` to `upstream/velxio/.env` and set a free personal `VELXIO_LICENSE_KEY` from https://velxio.dev/license/signup (or compile QEMU per `upstream/velxio/docs/BUILD-QEMU.md` and drop the `.so` + ROM files into `upstream/velxio/prebuilt/qemu/`).
3. Run `cd upstream/velxio && docker compose up --build` (no `#` comments if pasting into `cmd.exe`).

---

## License

`AGPL-3.0-only` — see [LICENSE](LICENSE). Compatible with upstream [davidmonterocrespo24/velxio](https://github.com/davidmonterocrespo24/velxio).
