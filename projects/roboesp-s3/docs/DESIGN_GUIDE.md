# RoboESP-S3 v1.0 — Engineering Design Guide

All-in-one **80 × 55 mm, 2-layer** ESP32-S3 robotics controller that replaces an ESP32 dev board, L298N/TB6612FNG motor driver, TP4056 charger, 2S BMS, and 5 V buck converter on a single PCB.

> **Status:** Complete hierarchical KiCad 8 schematics, custom symbol library, verified netlist, LCSC BOM, starter firmware, and **unrouted** 80 × 55 mm PCB floorplan (with pads, nets, and antenna keepout). **Route tracks, pour GND/PGND planes, stitch vias, verify `LED1` polarity on the IP2326 v1.0 PDF, and pass KiCad DRC before sending Gerbers to fabrication.**

---

## 1. Key Specifications
| Spec | Value |
| :--- | :--- |
| **MCU** | `ESP32-S3-WROOM-1-N8R2` (`C2913204`) — drop-in compatible with `N16R8` (`C2913202`) |
| **USB Interface** | Native USB-C (`GPIO19` D−, `GPIO20` D+) w/ `USBLC6-2SC6` ESD & 5.1 kΩ CC1/CC2 |
| **Battery Input** | 2S LiPo / 2× 18650 (6.0–8.4 V) via 3-pin JST-XH (`B-`, `BM`, `B+`) |
| **Charger IC** | `IP2326` (`C2832094`, QFN-24-EP) — 5 V → 8.4 V sync boost, **0.90 A**, built-in 2S balancing |
| **Protection (BMS)** | `HY2120-CB` (`C116509`) + 4× `AO3400A` (`C20917`, 2P+2P) — OV 4.28 V/cell, UV 2.90 V/cell, ~7.7 A OC trip, 250 µs SC |
| **Power Switch** | High-side `AO4407A` P-MOSFET (`C16072`, 30 V / 12 A) switched by `SW3` (carries only ~84 µA!) |
| **5 V Rail (Servos)** | `TPS54302DDCR` (`C311983`) — **5.077 V / 3 A** sync buck (UVLO: ON ≥ 6.74 V, OFF ≤ 5.83 V) |
| **3.3 V Rail (Logic)** | `SY8089A1AAC` (`C479074`) — **3.315 V / 2 A** sync buck fed by `SS34` diode-OR (`VBUS` or `+5V_BUCK`) |
| **Motor Drivers** | 2× `DRV8833PWP` (`C50506`) — 4 DC motors or 2 steppers (2.7–10.8 V, 1.5 A RMS / 2.0 A chop) |
| **Peripherals** | 4× Servos, 2× Quadrature Encoders, `HC-SR04` (5 V→3.0 V divider), `MPU-6050` IMU, Qwiic I2C, `WS2812B-2020`, Piezo Buzzer, 2×5 Expansion Header, UART0 Debug |
| **Board Size** | 80 × 55 mm, 2-layer, 1.6 mm FR-4, 4× M3 holes (72 × 47 mm spacing) |

---

## 2. Critical Design Safeguards (Why This Board Won't Reset or Fry)
1. **`IP2326` `DM`/`DP` intentionally left NC:** Connecting them to USB-C `D+`/`D-` would collide with ESP32-S3 native USB and negotiate 7–9 V QC fast charge—destroying the `5.5 V`-max `SY8089`! Leaving them NC locks USB-C strictly to 5.0 V.
2. **Safe USB flashing with battery OFF:** `D1`/`D2` (`SS34`) diode-OR `VBUS` and `+5V_BUCK` into `V_LOGIC_5V` (feeding only `SY8089`, `WS2812B`, and buzzer). Plugging in USB-C powers & flashes the ESP32-S3 even with `SW3` OFF or no battery attached—motors and servos stay dead and zero current back-feeds your laptop.
3. **No burnt slide switch:** Motor current (up to 4–8 A peaks) passes through `Q6` (`AO4407A`, SOIC-8), while `SW3` only pulls `Q6`'s gate low through `R38` (10 kΩ).
4. **Anti-brownout motor separation:** Motors run straight off `VMOT` with `470 µF / 16 V` + `100 nF` right at each `DRV8833` `VM` pin. `DRV_nSLEEP` (`IO48`) has a `10 kΩ` pull-down so motors remain safely disabled during boot/reset.
5. **Universal `N8R2` / `N16R8` footprint:** Pads `28–30` (`IO35–37`) are NC (reserved for Octal PSRAM on `-R8`). Strapping pins `IO45`/`IO46` float safely.
6. **Hardware 2S over-discharge protection:** `TPS54302` `EN` divider (`510 kΩ` / `105 kΩ`) cuts `+5V_BUCK` at `5.83 V` (`2.915 V/cell`) before `HY2120-CB` hard-cuts the battery at `2.90 V/cell`.

---

## 3. Verified Design Calculations
| Circuit | Formula & Components | Result |
| :--- | :--- | :--- |
| **5 V Buck (`U4`)** | `0.596 × (1 + 100k / 13.3k)` (`R23`, `R24`, `C19=75 pF`) | **5.077 V** (UVLO 5.83–6.74 V) |
| **3.3 V Buck (`U5`)** | `0.600 × (1 + 100k / 22.1k)` (`R25`, `R26`, `C27=22 pF`) | **3.315 V** |
| **Charger (`U2`)** | `ICHG = 90000 / 100k` (`R13`), `I_in ≈ (8.4 × 0.9)/(5 × 0.92)` | **0.90 A** (~1.64 A from 5 V) |
| **VBAT Sense (`IO1`)** | `V × 33k / (100k + 33k)` (`R4`, `R5`, `C4=100 nF`) | **2.084 V @ 8.4 V** (ratio `0.24812`) |
| **HC-SR04 Echo (`IO14`)** | `5.0 × 15k / (10k + 15k)` (`R36`, `R37`) | **3.00 V** (safe for 3.3 V GPIO) |
| **DRV8833 Limit** | `0.20 V / 0.10 Ω` (`R30–R33`, 1206 1%) | **2.00 A** peak per channel |
| **BMS OC Trip (`U3`)** | `0.20 V / (2 × 0.026/2)` (4× `AO3400A` 2P+2P) | **~7.7 A** (est. worst-case) |

---

## 4. Cost-Cutting Options (Same PCB!)
- **2WD Build:** Mark `U7`, `J6`, `J7`, `C35–C38`, `R32–R33` as **DNP**.
- **Low-cost Motor Driver:** `AT8833CT` is a pin-compatible HTSSOP-16-EP alternative to TI `DRV8833PWP` on LCSC/JLCPCB at a fraction of the price—**verify its voltage rating (≥10 V) in the datasheet before using on 2S!**
- **Optional IMU:** Leave `U8` (`MPU-6050`) + `C39–C42` DNP if using external Qwiic sensors or no balancing/gyro features.
- **Note on `IO47`/`IO48`:** Both are 3.3 V on all standard `N4`/`N8R2`/`N8R8`/`N16R8` modules (only rare `N16R16V(A)` uses 1.8 V there).

---

## 5. PCB Routing Checklist (Before Generating Gerbers)
1. **Antenna keepout:** Keep ALL copper, traces, vias, and pours out of `ESP32_ANT_KEEPOUT` (`x = 31–49 mm, y = -4..+4 mm` relative to top-left corner). Keep 2S battery cells/wires away from the antenna end.
2. **Replace floorplan footprints with exact KiCad / JLCPCB footprints:** Confirm pin-1 dots and pad dimensions from each IC datasheet before ordering PCBA (especially `J1` `TYPE-C-31-M-12`, `U2` `IP2326`, `U6`/`U7` `HTSSOP-16-EP`, `U8` `MPU-6050` **with NO center die pad!**).
3. **High-current trace widths (1 oz Cu, ΔT = 10–20 °C):**
   - `B_POS`, `B_NEG`, `VMOT`, `GND` battery return: **≥ 1.5–2.5 mm** (or wide polygons + stitching vias).
   - Motor outputs `M1A/B..M4A/B`: **≥ 0.8–1.2 mm**.
   - `+5V_BUCK` (servo rail): **≥ 1.0–1.5 mm**.
4. **Switching converter tight loops:** Place `C7/C8/C10/C11` + `L1` right next to `U2` (`IP2326`), `C15/C16/L2/C20/C21` tight at `U4` (`TPS54302`), and `C25/L3/C28/C29` tight at `U5` (`SY8089`). Keep `FB` traces short and away from `SW`/`LX` nodes.
5. **Star ground:** Separate noisy motor/buck return current from MCU/IMU ground; tie both together cleanly near `J3` `B-` / `Q3`/`Q4` ground.
6. **USB 2.0 differential pair:** Route `USB_DP`/`USB_DN` (`J1` → `U9` → `R2/R3` → `U1`) parallel, equal-length, over solid ground plane, targeting ~90 Ω differential impedance.
7. **Thermal vias:** Add 3×3 or 4×4 via grids (0.3 mm drill) under `U1` EPAD, `U2` EPAD, `U6` EPAD, and `U7` EPAD (tented/plugged as supported by fab).
8. **Verify `LED1` polarity:** Confirm whether `IP2326` pin 6 sinks current from `VBUS` or sources to `GND` on the Injoinic v1.0 PDF Fig. 1.
9. **Run KiCad ERC + DRC** until zero errors remain, and **visually verify** Gerbers in a viewer (e.g., KiCad Gerber Viewer / JLCPCB DFM) before ordering.

---

## 6. Safe First-Time Bring-Up Sequence
1. **Visual & ohm check:** Verify no solder bridges between `3V3`/`5V`/`VMOT`/`GND` with a multimeter before applying power.
2. **USB-C only (NO battery, `SW3` OFF):** Plug into PC. Check `V_LOGIC_5V ≈ 4.65–4.9 V`, `+3V3 ≈ 3.31 V`. Confirm `ESP32-S3` enumerates as USB Serial/JTAG and flash `firmware/`. Verify RGB turns amber & buzzer beeps.
3. **Bench PSU before LiPo:** Feed **7.4 V current-limited to 500 mA** into `J3` (`B-`/`B+`, midpoint `3.7 V` via two 1 kΩ resistors for quick BMS wake check). Flip `SW3` ON. Check `+5V_BUCK ≈ 5.08 V`, `VBAT` readout in serial monitor matches multimeter within ±0.1 V.
4. **2S LiPo check (pre-balanced cells!):** Plug in a matched, pre-balanced 2S pack (`|Vcell1 - Vcell2| < 0.05 V` — `IP2326` balances at ~20–40 mA). Test charging with `SW3` OFF using a **5 V / 2 A USB-C adapter**; confirm charge current (~0.8–0.9 A into pack) and that `U2` stays warm, not scorching.
5. **Actuator test (wheels OFF the ground!):** Press `BOOT` (`GPIO0`) to run the `M1–M4` sweep and watch `nFAULT=1`. Then test servos and `HC-SR04` distance output.

---

## 7. Assembly Options
- **JLCPCB Economic/Standard SMT (Recommended):** `IP2326` and `MPU-6050` are 4×4 mm QFN-24 (0.5 mm pitch) and `DRV8833PWP` has a thermal EPAD—SMT assembly guarantees reliable joints. Hand-solder THT screw terminals, headers, and `470 µF` electrolytic caps afterward if desired to reduce PCBA fee.
- **Hand-soldering:** Possible only with hot-air rework station + stencil + flux for `IP2326`, `MPU-6050`, and `DRV8833PWP` EPADs. (If you only own a basic soldering iron, consider a `1S` revision using `TP4056` + `DW01A` + `TC1508A`.)
