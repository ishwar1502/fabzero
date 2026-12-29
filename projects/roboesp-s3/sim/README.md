# Running RoboESP-S3 v2.0 Virtually

You have **two ways** to run RoboESP-S3 v2.0 virtually without physical hardware:

## Option 1: Built-in Interactive Virtual Bench (Zero Setup)
Open `roboesp_s3_simulator.html` directly in Antigravity (or any browser). It simulates:
- Power rails (`USB-C`, `SW3` → `Q6 AO4407A`, `TPS54302` 5.08 V buck w/ 5.83–6.74 V UVLO, `SS34` diode-OR, `SY8089` 3.32 V buck)
- 2S battery charging & midpoint balancing (`IP2326`), plus `HY2120-CB` OV/UV/SC trips
- Back-side **8×8 WS2812B-2020-V6 RGB Matrix** (`IO21`, 25% cap ~0.58 A) with live smiley/radar/battery/rainbow animations
- **`PCA9685` (`0x40`)** 16-ch servo/PWM expander & **`PCA9555` (`0x20`)** 16-bit GPIO expander
- 2D differential 4WD rover arena with draggable obstacles, live `HC-SR04` ultrasonic raycasting, wheel encoders, `MPU-6050` tilt, front RGB LED, and live USB CDC Serial Monitor

## Option 2: Real ESP32-S3 Firmware in Wokwi
Wokwi executes the compiled `firmware/src/main.cpp` binary on a simulated `ESP32-S3`:
1. Build firmware with PlatformIO in `../firmware`: `pio run`
2. Open this folder in VS Code with the **Wokwi Simulator** extension (uses `sim/wokwi.toml` + `sim/diagram.json`) and press **F1 → Wokwi: Start Simulator**, or paste `firmware/src/main.cpp` and `sim/diagram.json` into https://wokwi.com/projects/new/esp32-s3.
3. Adjust `vbat_pot` to simulate battery divider voltage (`IO1`), click `us1` (`HC-SR04`) to adjust distance, flip `nfault_sw` to test `DRV_nFAULT`, and press `BOOT` (`IO0`) to trigger the `M1–M4` LED sweep and matrix mood change.

> **Note:** Wokwi simulates the MCU, `8×8` NeoPixel matrix, `MPU-6050`, and `HC-SR04`, but does not include built-in parts for `IP2326`, `HY2120-CB`, `DRV8833`, `PCA9685`, or `PCA9555`. Use **Option 1** for full power/BMS/expander/matrix simulation and **Option 2** for real ESP32-S3 C++ firmware validation.
