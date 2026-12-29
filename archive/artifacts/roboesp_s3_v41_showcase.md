# RoboESP-S3 Ultimate v4.1 — Zero-Jumper Edition

> **Standalone Project:** Built in [roboesp-s3-v4.1](file:///C:/Users/Admin/.gemini/antigravity/scratch/roboesp-s3-v4.1) — your previous builds stay untouched in [roboesp-s3](file:///C:/Users/Admin/.gemini/antigravity/scratch/roboesp-s3) (`v3.0`) and [roboesp-s3-v4](file:///C:/Users/Admin/.gemini/antigravity/scratch/roboesp-s3-v4) (`v4.0`).

---

## What We Rectified (v4.0 → v4.1)
**ALL 12 `0 Ω` mode-select jumpers are gone!** Adding a **2nd `PCA9685PW` (`U22`, `0x42`, `1.5 kHz`)** (~**+₹32 / +\$0.34**) + moving `DRV_nSLEEP`/`DRV_nFAULT` to `PCA9555` (`P10`/`P11`) lets **EVERY SINGLE PERIPHERAL run simultaneously** — AND **frees 4 native ESP32-S3 GPIOs (`IO4–IO7`)** right onto the `J19` header!

````carousel
![RoboESP-S3 v4.1 Zero-Jumper — Front Studio Render (Dual PCA9685 + N16R8 + 4× 220µF SMD Caps)](C:/Users/Admin/.gemini/antigravity/brain/a421dfea-b3d3-4f9d-9659-18ad01575575/roboesp_s3_v41_hero_1798567813257.jpg)
<!-- slide -->
![CAD-Exact v4.1 Back Lit Layout (OLED: 4WD+I2S+CAN+IR: ALL ON! · 9×I2C OK)](C:/Users/Admin/.gemini/antigravity/brain/a421dfea-b3d3-4f9d-9659-18ad01575575/v41_bottom_lit_albedo.png)
<!-- slide -->
![Matching Back Studio Photo (v4.0/v4.1 identical back footprint layout)](C:/Users/Admin/.gemini/antigravity/brain/a421dfea-b3d3-4f9d-9659-18ad01575575/roboesp_s3_v4_back_hero_1798567172085.jpg)
<!-- slide -->
![CAD-Exact v4.1 Front Layout (2880×1980 from routed KiCad PCB)](C:/Users/Admin/.gemini/antigravity/brain/a421dfea-b3d3-4f9d-9659-18ad01575575/v41_top_albedo.png)
<!-- slide -->
![6-Layer Copper Routing Map (2,118 Segs, 633 Vias, 0 Violations)](C:/Users/Admin/.gemini/antigravity/brain/a421dfea-b3d3-4f9d-9659-18ad01575575/v41_pcb_routed_preview.png)
````

> [!NOTE]
> `front_v41.jpg` is an AI studio render (minor text glitches: `PCA968S 0x42`, `S1 S1`, `PWM -15`, `5V/3,3V`, `M4S5`). The `v4.1` back render hit an HTTP 503 capacity error and was not retried — slide 2 shows the exact `v4.1` CAD back texture and slide 3 shows the physically identical back layout photo from `v4.0`. Always use [RoboESP-S3.kicad_pcb](file:///C:/Users/Admin/.gemini/antigravity/scratch/roboesp-s3-v4.1/kicad/RoboESP-S3.kicad_pcb) for fabrication.

---

## Verified DRC & Electrical Specs

| Metric | Ultimate v4.1 Result | Status |
| :--- | :--- | :---: |
| **0 Ω Mode Jumpers** | **0** (every peripheral runs at the same time!) | ✅ |
| **Free Native GPIOs** | **4** (`IO4, IO5, IO6, IO7` broken out on `J19`!) | ✅ |
| **Components / BOM** | **191 parts** · **97 BOM rows** · **165 nets** *(9 fewer parts than v4.0!)* | ✅ |
| **Routing Completion** | **381 / 381 (100.0%)** in Round 1 (`32.8 s`) | ✅ |
| **Segments / Tented Vias** | **2,118 segs** (`903 F / 431 In2 / 425 In3 / 359 B`) · **633 vias** | ✅ |
| **Crossings / Overlaps** | **0 crossings · 0 OLED bay stray · 0 keepout · 0 seg–pad · 0 via–pad** | ✅ |
| **Min Clearances** | **`seg–seg = 0.095 mm` · `via–via = 0.112 mm`** | ✅ |
| **Validator Errors / Warn** | **0 / 0** | ✅ |
| **Est. Parts BOM** | **\$22.61** (~₹2,116) 4WD+IMU · **\$20.52** (~₹1,921) 2WD+IMU · **\$19.42** (~₹1,818) 2WD no IMU | ✅ |

---

## 9 Unique I2C Devices (`IO8` SDA / `IO9` SCL — Zero Collisions)

| Addr | Ref | Chip | Role |
| :---: | :---: | :--- | :--- |
| `0x20` | `U11` | `PCA9555PW` | 16-bit GPIO (`P00–04` 5-way nav, `P05–07` LoRa, `P10=DRV_nSLEEP`, `P11=DRV_nFAULT`, `P12–17` free) |
| `0x29` | `U15` | `VL53L0X` | Time-of-Flight laser rangefinder (`2 m`) |
| `0x3C` | `J21` | `1.3" OLED` | `SSD1306`/`SH1106` center display |
| `0x40` | `U10` | `PCA9685 #1` | **`50 Hz` Servo Bank** — `S1–S4` (`J10–13`) + **12 free servo channels** (`J17`) |
| `0x41` | `U13` | `INA226AIDGSR` | High-side `VMOT` V/I/W/mAh meter (`20 mΩ` shunt, `4.1 A` FS) |
| **`0x42`** | **`U22`** | **`PCA9685 #2`** | **`1.5 kHz` Motor & Load Bank** — **`M1–M4`** (`DRV1/2`) + **`4× AO3400A` MOSFET loads** (`Q7–Q10`) |
| `0x51` | `U19` | `PCF8563T` | RTC + `32.768 kHz` crystal (`Y1`) |
| `0x68` | `U8` | `MPU-6050` | 6-axis IMU (EPAD unsoldered) |
| `0x76` | `U14` | `BME280` | Temp / Humidity / Pressure / Altitude |

---

## Deliverables

- **Interactive Studio Panel:** [roboesp_s3_studio.html](file:///C:/Users/Admin/.gemini/antigravity/scratch/roboesp-s3-v4.1/docs/roboesp_s3_studio.html)
- **Routed 6-Layer PCB:** [RoboESP-S3.kicad_pcb](file:///C:/Users/Admin/.gemini/antigravity/scratch/roboesp-s3-v4.1/kicad/RoboESP-S3.kicad_pcb)
- **Schematics:** [RoboESP-S3.kicad_sch](file:///C:/Users/Admin/.gemini/antigravity/scratch/roboesp-s3-v4.1/kicad/RoboESP-S3.kicad_sch) · [07_Ultimate_Pack.kicad_sch](file:///C:/Users/Admin/.gemini/antigravity/scratch/roboesp-s3-v4.1/kicad/07_Ultimate_Pack.kicad_sch)
- **JLCPCB BOM:** [BOM_JLCPCB.csv](file:///C:/Users/Admin/.gemini/antigravity/scratch/roboesp-s3-v4.1/manufacturing/BOM_JLCPCB.csv)
- **Bring-Up Firmware:** [main.cpp](file:///C:/Users/Admin/.gemini/antigravity/scratch/roboesp-s3-v4.1/firmware/src/main.cpp)
- **Stats & Data:** [routed_stats.json](file:///C:/Users/Admin/.gemini/antigravity/scratch/roboesp-s3-v4.1/docs/routed_stats.json) · [design_data.json](file:///C:/Users/Admin/.gemini/antigravity/scratch/roboesp-s3-v4.1/docs/design_data.json)
