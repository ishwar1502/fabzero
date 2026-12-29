# FabZero

**Test, lint, and virtually boot *any* custom KiCad PCB before spending ₹1 on fabrication.**

FabZero is a free, open-source (`AGPLv3`) **Universal KiCad → Velxio Simulator Bridge** that parses KiCad 7/8 schematics and PCBs directly (zero KiCad install required), catches dangerous electrical bugs automatically, resolves dynamic I2C addresses from copper strapping nets, and exports ready-to-run simulation bundles for **[Velxio](https://github.com/davidmonterocrespo24/velxio)** and **Wokwi**.

## Quickstart (Pure Python 3.10+, Zero Extra Dependencies!)

```bash
python -m fabzero inspect examples/roboesp_s3_v5/kicad --out out/v5_demo
```

Outputs generated in `out/v5_demo/`:
- `board.json` — canonical board graph (outline, layers, keepouts, components, nets, pads, copper stats)
- `safety_report.json` — automated electrical checks (I2C collisions, ESP32-S3 PSRAM/strapping pins, Raspberry Pi 3.3V back-feed, IP2326 5V lock, dangling nets, keepouts)
- `velxio_board.json` — Velxio dual-brain + WASM virtual chip bundle
- `wokwi_diagram.json` + `wokwi.toml` — ready-to-run Wokwi project
- `report.html` — sleek standalone dark-mode verification dashboard

## Roadmap (Built on Top of Velxio, AGPLv3)
- [x] **Phase 1 (MVP — Done!):** Universal KiCad S-expression importer, dynamic I2C strap resolver, safety linter, extensible `catalog/parts.json`, Velxio/Wokwi exporters, HTML dashboard, and `RoboESP-S3 v5.0 Pi-Hybrid` benchmark.
- [x] **Chip Pack Seed:** `chips/pca9685/pca9685.chip.c` (real `SLEEP`/`PRE_SCALE`/`AUTO_INC` register model!).
- [ ] **Phase 2:** Compile full Wave-1 WASM chip pack (`PCA9685`, `PCA9555`, `INA226`, `BME280`, `VL53L0X`, `PCF8563`, `DRV8833`, `MAX98357A`, `SN65HVD230`).
- [ ] **Phase 3:** Live behavioral power/BMS co-sim + Three.js 3D PCB twin wired to live simulation state.
- [ ] **Phase 4:** Dual QEMU sync (`ESP32-S3 ↔ Raspberry Pi` UART/shutdown bridge) + Docker Compose one-command launch.

## License
`AGPL-3.0-only` (compatible with upstream [davidmonterocrespo24/velxio](https://github.com/davidmonterocrespo24/velxio)).
