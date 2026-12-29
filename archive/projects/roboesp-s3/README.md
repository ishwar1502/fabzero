# RoboESP-S3 v1.0

Low-cost, feature-packed **all-in-one ESP32-S3 robotics controller** replacing an ESP32 dev board, L298N/TB6612 motor driver, TP4056 LiPo charger, 2S BMS, and 5 V buck module on a single **80 × 55 mm, 2-layer PCB**.

## What's Included
- [`kicad/`](kicad/) — KiCad 8 project (`RoboESP-S3.kicad_pro`), custom symbol library (`RoboESP-S3.kicad_sym`), hierarchical root + 5 sub-schematics (`01_MCU_USB` .. `05_Sensors_IO`), and unrouted 80 × 55 mm PCB floorplan (`RoboESP-S3.kicad_pcb`) with pad footprints, netlist, mounting holes, and antenna keepout.
- [`manufacturing/BOM_JLCPCB.csv`](manufacturing/BOM_JLCPCB.csv) — Grouped JLCPCB/LCSC BOM (**129 parts / 72 unique lines**, only datasheet/search-verified LCSC IDs included; generic passives marked for JLCPCB Basic selection).
- [`firmware/`](firmware/) — PlatformIO / Arduino-ESP32 self-test firmware using native USB-C CDC (RGB LED, buzzer, battery voltage ADC, I2C scan + MPU-6050, ultrasonic divider read, encoder interrupts, and `BOOT`-triggered M1–M4 sweep).
- [`docs/DESIGN_GUIDE.md`](docs/DESIGN_GUIDE.md) — Pin map, safeguards, power/divider math, PCB routing checklist, and safe first-time bring-up steps.
- [`scripts/`](scripts/) — `generate_design.py` (single-source-of-truth generator) and `validate_design.py` (automated S-expression, UUID, pinout, keepout, electrical-margin, and BOM verifier).

## Quick Verification
```bash
python3 scripts/generate_design.py
python3 scripts/validate_design.py
```

## Important Before Fabricating
The PCB file `kicad/RoboESP-S3.kicad_pcb` is an **unrouted starter floorplan**. Open `kicad/RoboESP-S3.kicad_pro` in KiCad 8/9 to:
1. Double-check footprints & `LED1` polarity against the `IP2326` v1.0 datasheet.
2. Route traces (wide pours for `VMOT`/`GND`/`+5V_BUCK`, 90 Ω USB diff pair, tight switching loops), stitch thermal vias, and keep the antenna zone clear.
3. Pass ERC and DRC, inspect Gerbers, and export final `BOM` + `CPL` files for your fab house.
