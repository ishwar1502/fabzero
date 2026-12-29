from pathlib import Path

GEN = Path(r"C:\Users\Admin\.gemini\antigravity\scratch\roboesp-s3-v4\scripts\generate_design.py")
src = GEN.read_text(encoding="utf-8")

# ------------------------------------------------------------------
# 1. Update docstring
# ------------------------------------------------------------------
old_doc = 'RoboESP-S3 v2.0 — Single-source-of-truth hardware design generator.'
new_doc = 'RoboESP-S3 Ultimate v4.0 — Single-source-of-truth hardware design generator (6-Layer, Peak Sanity All-in-One).'
assert old_doc in src, "old_doc missing"
src = src.replace(old_doc, new_doc, 1)

# ------------------------------------------------------------------
# 2. Add new symbols to build_symbol_defs()
# ------------------------------------------------------------------
new_syms = '''
    # --- Ultimate v4.0 Symbols ---
    syms.append(SymDef(
        "INA226", "U",
        [
            PinDef("1", "A1", "input", "L"),
            PinDef("2", "A0", "input", "L"),
            PinDef("3", "ALERT", "open_collector", "L"),
            PinDef("4", "SDA", "bidirectional", "L"),
            PinDef("5", "SCL", "input", "L"),
            PinDef("6", "VS", "power_in", "R"),
            PinDef("7", "GND", "power_in", "R"),
            PinDef("8", "VBUS", "input", "R"),
            PinDef("9", "IN-", "input", "R"),
            PinDef("10", "IN+", "input", "R"),
        ],
        body_w=17.78, description="TI INA226AIDGSR I2C power/current/voltage monitor VSSOP-10 (0x41)"
    ))
    syms.append(SymDef(
        "BME280", "U",
        [
            PinDef("1", "GND1", "power_in", "L"),
            PinDef("2", "CSB", "input", "L"),
            PinDef("3", "SDI", "bidirectional", "L"),
            PinDef("4", "SCK", "input", "L"),
            PinDef("5", "SDO", "input", "R"),
            PinDef("6", "VDDIO", "power_in", "R"),
            PinDef("7", "GND2", "power_in", "R"),
            PinDef("8", "VDD", "power_in", "R"),
        ],
        body_w=15.24, description="Bosch BME280 temp/humidity/pressure LGA-8 (0x76)"
    ))
    syms.append(SymDef(
        "VL53L0X", "U",
        [
            PinDef("1", "AVDDVCSEL", "power_in", "L"),
            PinDef("2", "AVSSVCSEL", "power_in", "L"),
            PinDef("3", "GND1", "power_in", "L"),
            PinDef("4", "GND2", "power_in", "L"),
            PinDef("5", "XSHUT", "input", "L"),
            PinDef("6", "GND3", "power_in", "L"),
            PinDef("7", "GPIO1", "open_collector", "R"),
            PinDef("8", "DNC", "no_connect", "R"),
            PinDef("9", "SDA", "bidirectional", "R"),
            PinDef("10", "SCL", "input", "R"),
            PinDef("11", "AVDD", "power_in", "R"),
            PinDef("12", "GND4", "power_in", "R"),
        ],
        body_w=17.78, description="ST VL53L0X Time-of-Flight laser distance LGA-12 (0x29)"
    ))
    syms.append(SymDef(
        "PCF8563", "U",
        [
            PinDef("1", "OSCI", "input", "L"),
            PinDef("2", "OSCO", "output", "L"),
            PinDef("3", "nINT", "open_collector", "L"),
            PinDef("4", "VSS", "power_in", "L"),
            PinDef("5", "SDA", "bidirectional", "R"),
            PinDef("6", "SCL", "input", "R"),
            PinDef("7", "CLKOUT", "output", "R"),
            PinDef("8", "VDD", "power_in", "R"),
        ],
        body_w=15.24, description="NXP PCF8563T I2C RTC SOIC-8 (0x51)"
    ))
    syms.append(SymDef(
        "Crystal_2P", "Y",
        [PinDef("1", "1", "passive", "L"), PinDef("2", "2", "passive", "R")],
        body_w=5.08, description="32.768kHz SMD crystal (SMD-3215)"
    ))
    syms.append(SymDef(
        "MAX98357A", "U",
        [
            PinDef("1", "DIN", "input", "L"),
            PinDef("2", "GAIN", "input", "L"),
            PinDef("3", "GND1", "power_in", "L"),
            PinDef("4", "nSD_MODE", "input", "L"),
            PinDef("5", "NC1", "no_connect", "L"),
            PinDef("6", "NC2", "no_connect", "L"),
            PinDef("7", "VDD1", "power_in", "L"),
            PinDef("8", "VDD2", "power_in", "L"),
            PinDef("9", "OUTP", "output", "R"),
            PinDef("10", "OUTN", "output", "R"),
            PinDef("11", "GND2", "power_in", "R"),
            PinDef("12", "NC3", "no_connect", "R"),
            PinDef("13", "NC4", "no_connect", "R"),
            PinDef("14", "LRCLK", "input", "R"),
            PinDef("15", "GND3", "power_in", "R"),
            PinDef("16", "BCLK", "input", "R"),
            PinDef("17", "EPAD", "power_in", "R"),
        ],
        body_w=20.32, description="ADI MAX98357AETE+T I2S Class-D 3W speaker amp TQFN-16"
    ))
    syms.append(SymDef(
        "INMP441", "U",
        [
            PinDef("1", "SD", "output", "L"),
            PinDef("2", "VDD", "power_in", "L"),
            PinDef("3", "GND1", "power_in", "L"),
            PinDef("4", "GND2", "power_in", "L"),
            PinDef("5", "L/R", "input", "L"),
            PinDef("6", "WS", "input", "R"),
            PinDef("7", "SCK", "input", "R"),
            PinDef("8", "CHIPEN", "input", "R"),
            PinDef("9", "GND3", "power_in", "R"),
        ],
        body_w=17.78, description="TDK InvenSense INMP441 I2S MEMS microphone LGA-9"
    ))
    syms.append(SymDef(
        "SN65HVD230", "U",
        [
            PinDef("1", "D", "input", "L"),
            PinDef("2", "GND", "power_in", "L"),
            PinDef("3", "VCC", "power_in", "L"),
            PinDef("4", "R", "output", "L"),
            PinDef("5", "VREF", "output", "R"),
            PinDef("6", "CANL", "bidirectional", "R"),
            PinDef("7", "CANH", "bidirectional", "R"),
            PinDef("8", "RS", "input", "R"),
        ],
        body_w=15.24, description="TI SN65HVD230DR 3.3V CAN bus transceiver SOIC-8"
    ))
    syms.append(SymDef(
        "SX1262_LoRa", "U",
        [
            PinDef("1", "GND1", "power_in", "L"),
            PinDef("2", "VCC", "power_in", "L"),
            PinDef("3", "SCK", "input", "L"),
            PinDef("4", "MISO", "output", "L"),
            PinDef("5", "MOSI", "input", "L"),
            PinDef("6", "NSS", "input", "R"),
            PinDef("7", "NRST", "input", "R"),
            PinDef("8", "DIO1", "output", "R"),
            PinDef("9", "GND2", "power_in", "R"),
            PinDef("10", "RF_IO", "bidirectional", "R"),
        ],
        body_w=17.78, description="SX1262 LoRa module 16x16mm castellation (DNP footprint)"
    ))
    syms.append(SymDef(
        "TSOP38238", "U",
        [
            PinDef("1", "OUT", "output", "R"),
            PinDef("2", "GND", "power_in", "L"),
            PinDef("3", "VS", "power_in", "L"),
        ],
        body_w=12.70, description="Vishay TSOP38238 38kHz IR receiver"
    ))
    syms.append(SymDef(
        "IR_LED", "D",
        [PinDef("1", "K", "passive", "R"), PinDef("2", "A", "passive", "L")],
        body_w=5.08, description="940nm SMD IR emitter LED"
    ))
    syms.append(SymDef(
        "NAV_5WAY", "SW",
        [
            PinDef("1", "UP", "passive", "L"),
            PinDef("2", "DOWN", "passive", "L"),
            PinDef("3", "LEFT", "passive", "L"),
            PinDef("4", "RIGHT", "passive", "R"),
            PinDef("5", "CENTER", "passive", "R"),
            PinDef("6", "COM", "passive", "R"),
        ],
        body_w=15.24, description="5-way tactile navigation switch (ALPS SKRH / equiv)"
    ))
    syms.append(SymDef(
        "UFL_RF", "J",
        [
            PinDef("1", "SIG", "bidirectional", "L"),
            PinDef("2", "GND1", "power_in", "R"),
            PinDef("3", "GND2", "power_in", "R"),
        ],
        body_w=10.16, description="U.FL / IPEX miniature coaxial RF connector (DNP)"
    ))
'''

target_hdr = '    for n in (2, 3, 4, 14, 16, 20):'
assert target_hdr in src, "target_hdr missing"
src = src.replace(target_hdr, new_syms + '\n    for n in (2, 3, 4, 5, 14, 16, 20):', 1)

# ------------------------------------------------------------------
# 3. Update U1 (N16R8, v4.0 pinmap), D3 (RGB_DO), Q6 (VMOT_RAW), J19, and replace Sheet 07
# ------------------------------------------------------------------
old_u1 = '''    c.append(Component(
        ref="U1", sym_name="ESP32-S3-WROOM-1", value="ESP32-S3-WROOM-1-N8R2",
        footprint="RF_Module:ESP32-S3-WROOM-1", sheet="01_MCU_USB",
        lcsc="C2913204", group="MCU & Radio",
        notes="Footprint-compatible with N16R8 (C2913202); keep IO35-37 NC for R8 Octal PSRAM.",
        pcb_x=148.0, pcb_y=79.5, pcb_rot=0.0, pkg_type="wroom1",
        unit_cost_usd_est=4.20,
        nets={
            "1": "GND", "2": "+3V3", "3": "CHIP_EN",
            "4": "M1_IN1", "5": "M1_IN2", "6": "M2_IN1", "7": "M2_IN2",
            "8": "M3_IN1", "9": "M3_IN2", "10": "M4_IN1", "11": "M4_IN2",
            "12": "I2C_SDA", "13": "USB_DN_MCU", "14": "USB_DP_MCU",
            "15": "SPARE_IO3", "16": "NC", "17": "I2C_SCL",
            "18": "ENC1_A", "19": "ENC1_B", "20": "ENC2_A", "21": "ENC2_B",
            "22": "US_ECHO", "23": "MATRIX_DIN_3V3", "24": "DRV_nFAULT", "25": "DRV_nSLEEP",
            "26": "NC", "27": "BOOT_BTN", "28": "NC", "29": "NC", "30": "NC",
            "31": "RGB_DIN_RAW", "32": "SD_CS", "33": "SD_MOSI", "34": "SD_SCK", "35": "SD_MISO",
            "36": "UART0_RX", "37": "UART0_TX", "38": "US_TRIG", "39": "VBAT_ADC",
            "40": "GND", "41": "GND",
        },
    ))'''
new_u1 = '''    c.append(Component(
        ref="U1", sym_name="ESP32-S3-WROOM-1", value="ESP32-S3-WROOM-1-N16R8",
        footprint="RF_Module:ESP32-S3-WROOM-1", sheet="01_MCU_USB",
        lcsc="C2913202", group="MCU & Radio",
        notes="Upgraded to 16MB Flash + 8MB Octal PSRAM (future-proof). IO35-37 & IO45-46 strictly NC.",
        pcb_x=148.0, pcb_y=79.5, pcb_rot=0.0, pkg_type="wroom1",
        unit_cost_usd_est=4.85,
        nets={
            "1": "GND", "2": "+3V3", "3": "CHIP_EN",
            "4": "M1_IN1", "5": "M1_IN2", "6": "M2_IN1", "7": "M2_IN2",
            "8": "MUX_IO15", "9": "MUX_IO16", "10": "MUX_IO17", "11": "MUX_IO18",
            "12": "I2C_SDA", "13": "USB_DN_MCU", "14": "USB_DP_MCU",
            "15": "I2S_LRC", "16": "NC", "17": "I2C_SCL",
            "18": "ENC1_A", "19": "ENC1_B", "20": "ENC2_A", "21": "ENC2_B",
            "22": "MUX_IO14", "23": "I2S_BCLK", "24": "DRV_nFAULT", "25": "DRV_nSLEEP",
            "26": "NC", "27": "BOOT_BTN", "28": "NC", "29": "NC", "30": "NC",
            "31": "RGB_DIN_RAW", "32": "SD_CS", "33": "SD_MOSI", "34": "SD_SCK", "35": "SD_MISO",
            "36": "UART0_RX", "37": "UART0_TX", "38": "MUX_IO2", "39": "VBAT_ADC",
            "40": "GND", "41": "GND",
        },
    ))'''
assert old_u1 in src, "old_u1 missing"
src = src.replace(old_u1, new_u1, 1)

# D3 chains into LD1..LD8 slim RGB status strip
old_d3 = 'nets={"1": "NC", "2": "GND", "3": "RGB_DIN", "4": "V_LOGIC_5V"}'
new_d3 = 'nets={"1": "RGB_DO", "2": "GND", "3": "RGB_DIN", "4": "V_LOGIC_5V"}'
assert old_d3 in src, "old_d3 missing"
src = src.replace(old_d3, new_d3, 1)

# Q6 drain feeds VMOT_RAW -> R50 (0R02 INA226 shunt) -> VMOT
old_q6 = 'nets={"1": "B_POS", "2": "B_POS", "3": "B_POS", "4": "PWR_GATE", "5": "VMOT", "6": "VMOT", "7": "VMOT", "8": "VMOT"}'
new_q6 = 'nets={"1": "B_POS", "2": "B_POS", "3": "B_POS", "4": "PWR_GATE", "5": "VMOT_RAW", "6": "VMOT_RAW", "7": "VMOT_RAW", "8": "VMOT_RAW"}'
assert old_q6 in src, "old_q6 missing"
src = src.replace(old_q6, new_q6, 1)

# Update J19 net labels for v4.0 (I2S_LRC, I2S_BCLK, MUX_IO2, MUX_IO14)
old_j19 = '''            "1": "+3V3", "2": "GND", "3": "SPARE_IO3", "4": "MATRIX_DIN_3V3",
            "5": "SD_CS", "6": "SD_MOSI", "7": "SD_SCK", "8": "SD_MISO",
            "9": "ENC1_A", "10": "ENC1_B", "11": "ENC2_A", "12": "ENC2_B",
            "13": "US_TRIG", "14": "US_ECHO", "15": "DRV_nFAULT", "16": "DRV_nSLEEP",'''
new_j19 = '''            "1": "+3V3", "2": "GND", "3": "I2S_LRC", "4": "I2S_BCLK",
            "5": "SD_CS", "6": "SD_MOSI", "7": "SD_SCK", "8": "SD_MISO",
            "9": "ENC1_A", "10": "ENC1_B", "11": "ENC2_A", "12": "ENC2_B",
            "13": "MUX_IO2", "14": "MUX_IO14", "15": "DRV_nFAULT", "16": "DRV_nSLEEP",'''
assert old_j19 in src, "old_j19 missing"
src = src.replace(old_j19, new_j19, 1)

# Replace Sheet 07 (96-LED matrix) with Ultimate v4.0 Pack (OLED, Sensors, Audio, CAN, IR, LoRa DNP, 5-way nav, 4x MOSFET, 8-LED bar, 0R mux jumpers)
s07_start = src.index('    # ---- Sheet 07: Back-Side 8x8 Addressable RGB Matrix')
s07_end = src.index('    # Clean, verified 96 x 66 mm front-side coordinates')

new_s07 = '''    # ---- Sheet 07: Ultimate v4.0 Pack (OLED, I2C Sensors, Audio, CAN, IR, LoRa DNP, Nav, 4x MOSFET, 8-LED Bar, Mode Jumpers) ----
    # 1. Power meter (INA226, 0x41) + high-side 20 mOhm shunt on VMOT_RAW -> VMOT
    c.append(Component(
        ref="U13", sym_name="INA226", value="INA226AIDGSR",
        footprint="Package_SO:VSSOP-10_3.0x3.0mm_P0.5mm", sheet="07_Ultimate_Pack",
        lcsc="C49661", group="Smart I2C Sensors",
        notes="I2C addr 0x41 (A1=GND, A0=VS). Measures VMOT voltage, current, watts & mAh via R50.",
        pcb_x=163.0, pcb_y=92.5, pkg_type="vssop10", unit_cost_usd_est=0.85, layer="B.Cu",
        nets={
            "1": "GND", "2": "+3V3", "3": "INA_ALERT", "4": "I2C_SDA", "5": "I2C_SCL",
            "6": "+3V3", "7": "GND", "8": "VMOT", "9": "VMOT", "10": "VMOT_RAW",
        },
    ))
    c.append(Component(ref="R50", sym_name="R", value="0R02_1%_1206", footprint="Resistor_SMD:R_1206_3216Metric", sheet="07_Ultimate_Pack", lcsc="C30738", group="Smart I2C Sensors", notes="INA226 20 mOhm shunt (0.02R, up to 4.09A full-scale @ 81.92mV).", pcb_x=163.0, pcb_y=97.0, pkg_type="r1206", unit_cost_usd_est=0.05, layer="B.Cu", nets={"1": "VMOT_RAW", "2": "VMOT"}))
    c.append(Component(ref="TP3", sym_name="TP", value="TP_INA_ALERT", footprint="TestPoint:TestPoint_Pad_D1.0mm", sheet="07_Ultimate_Pack", group="Test Points", notes="INA226 over-current alert output", pcb_x=163.0, pcb_y=89.0, pkg_type="tp", layer="B.Cu", nets={"1": "INA_ALERT"}))
    c.append(Component(ref="C60", sym_name="C", value="100nF_25V", footprint="Capacitor_SMD:C_0603_1608Metric", sheet="07_Ultimate_Pack", group="Smart I2C Sensors", notes="INA226 VS bypass", pcb_x=163.0, pcb_y=100.0, pkg_type="c0603", unit_cost_usd_est=0.005, layer="B.Cu", nets={"1": "+3V3", "2": "GND"}))

    # 2. Environmental sensor (BME280, 0x76) — unobstructed top edge on B.Cu
    c.append(Component(
        ref="U14", sym_name="BME280", value="BME280",
        footprint="Package_LGA:Bosch_LGA-8_2.5x2.5mm_P0.65mm", sheet="07_Ultimate_Pack",
        lcsc="C92489", group="Smart I2C Sensors",
        notes="I2C addr 0x76 (SDO=GND, CSB=+3V3). Temp / humidity / pressure / altitude.",
        pcb_x=156.5, pcb_y=81.5, pkg_type="lga8_bme", unit_cost_usd_est=1.60, layer="B.Cu",
        nets={"1": "GND", "2": "+3V3", "3": "I2C_SDA", "4": "I2C_SCL", "5": "GND", "6": "+3V3", "7": "GND", "8": "+3V3"},
    ))
    c.append(Component(ref="C61", sym_name="C", value="100nF_25V", footprint="Capacitor_SMD:C_0603_1608Metric", sheet="07_Ultimate_Pack", group="Smart I2C Sensors", notes="BME280 VDD bypass", pcb_x=160.2, pcb_y=81.5, pkg_type="c0603", unit_cost_usd_est=0.005, layer="B.Cu", nets={"1": "+3V3", "2": "GND"}))

    # 3. Time-of-Flight laser rangefinder (VL53L0X, 0x29) — unobstructed top edge on B.Cu
    c.append(Component(
        ref="U15", sym_name="VL53L0X", value="VL53L0X",
        footprint="Sensor_Distance:ST_VL53L0X", sheet="07_Ultimate_Pack",
        lcsc="C91199", group="Smart I2C Sensors",
        notes="I2C addr 0x29. Up to 2 m laser distance (unobstructed window clear of OLED).",
        pcb_x=134.5, pcb_y=81.5, pkg_type="lga12_tof", unit_cost_usd_est=1.35, layer="B.Cu",
        nets={
            "1": "+3V3", "2": "GND", "3": "GND", "4": "GND", "5": "+3V3", "6": "GND",
            "7": "NC", "8": "NC", "9": "I2C_SDA", "10": "I2C_SCL", "11": "+3V3", "12": "GND",
        },
    ))
    c.append(Component(ref="C62", sym_name="C", value="100nF_25V", footprint="Capacitor_SMD:C_0603_1608Metric", sheet="07_Ultimate_Pack", group="Smart I2C Sensors", notes="VL53L0X AVDD bypass", pcb_x=130.5, pcb_y=81.5, pkg_type="c0603", unit_cost_usd_est=0.005, layer="B.Cu", nets={"1": "+3V3", "2": "GND"}))

    # 4. Real-Time Clock (PCF8563T, 0x51) + 32.768 kHz SMD crystal
    c.append(Component(
        ref="U19", sym_name="PCF8563", value="PCF8563T",
        footprint="Package_SO:SOIC-8_3.9x4.9mm_P1.27mm", sheet="07_Ultimate_Pack",
        lcsc="C7440", group="Smart I2C Sensors",
        notes="I2C addr 0x51. Keeps offline timestamps for microSD telemetry logs.",
        pcb_x=125.0, pcb_y=81.5, pkg_type="soic8", unit_cost_usd_est=0.22, layer="B.Cu",
        nets={"1": "RTC_OSCI", "2": "RTC_OSCO", "3": "NC", "4": "GND", "5": "I2C_SDA", "6": "I2C_SCL", "7": "NC", "8": "+3V3"},
    ))
    c.append(Component(ref="Y1", sym_name="Crystal_2P", value="32.768kHz", footprint="Crystal:Crystal_SMD_3215-2Pin_3.2x1.5mm", sheet="07_Ultimate_Pack", lcsc="C32346", group="Smart I2C Sensors", notes="32.768 kHz crystal for PCF8563T RTC", pcb_x=120.5, pcb_y=83.0, pcb_rot=90.0, pkg_type="xtal_3215", unit_cost_usd_est=0.04, layer="B.Cu", nets={"1": "RTC_OSCI", "2": "RTC_OSCO"}))
    c.append(Component(ref="C63", sym_name="C", value="100nF_25V", footprint="Capacitor_SMD:C_0603_1608Metric", sheet="07_Ultimate_Pack", group="Smart I2C Sensors", notes="PCF8563T VDD bypass", pcb_x=120.5, pcb_y=80.0, pkg_type="c0603", unit_cost_usd_est=0.005, layer="B.Cu", nets={"1": "+3V3", "2": "GND"}))

    # 5. Back centerpiece: 1.3" I2C OLED header (0x3C, SSD1306/SH1106) — B.Cu SMD female header pads
    c.append(Component(
        ref="J21", sym_name="Conn_04P", value="OLED_1.3_I2C",
        footprint="Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical_SMD", sheet="07_Ultimate_Pack",
        group="Display & Nav (Back)", notes="1.3\\" SSD1306/SH1106 OLED (0x3C): 1=GND, 2=+3V3, 3=SCL, 4=SDA. Module bay 35x33mm.",
        pcb_x=140.0, pcb_y=87.0, pcb_rot=90.0, pkg_type="hdr1x4_smd_254", unit_cost_usd_est=0.06, layer="B.Cu",
        nets={"1": "GND", "2": "+3V3", "3": "I2C_SCL", "4": "I2C_SDA"},
    ))

    # 6. Audio: MAX98357A I2S Class-D amp + speaker pads + INMP441 I2S MEMS mic
    c.append(Component(
        ref="U16", sym_name="MAX98357A", value="MAX98357AETE+T",
        footprint="Package_DFN_QFN:TQFN-16-1EP_3x3mm_P0.5mm_EP1.23x1.23mm", sheet="07_Ultimate_Pack",
        lcsc="C910544", group="Audio & Comms",
        notes="I2S Class-D 3W speaker amp (LRC=IO3, BCLK=IO21, DIN=MUX_IO15->R57). Powered from V_LOGIC_5V.",
        pcb_x=166.5, pcb_y=106.5, pkg_type="qfn16_3x3", unit_cost_usd_est=1.10, layer="B.Cu",
        nets={
            "1": "I2S_DOUT", "2": "GND", "3": "GND", "4": "V_LOGIC_5V",
            "5": "NC", "6": "NC", "7": "V_LOGIC_5V", "8": "V_LOGIC_5V",
            "9": "SPK_P", "10": "SPK_N", "11": "GND", "12": "NC",
            "13": "NC", "14": "I2S_LRC", "15": "GND", "16": "I2S_BCLK", "17": "GND",
        },
    ))
    c.append(Component(ref="SPK1", sym_name="Conn_02P", value="SPEAKER_4R", footprint="Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical_SMD", sheet="07_Ultimate_Pack", group="Audio & Comms", notes="4-8 Ohm speaker pads: 1=SPK_P, 2=SPK_N", pcb_x=161.2, pcb_y=106.5, pkg_type="hdr1x2_smd_254", unit_cost_usd_est=0.04, layer="B.Cu", nets={"1": "SPK_P", "2": "SPK_N"}))
    c.append(Component(ref="C64", sym_name="C", value="10uF_10V", footprint="Capacitor_SMD:C_0805_2012Metric", sheet="07_Ultimate_Pack", group="Audio & Comms", notes="MAX98357A VDD bulk cap", pcb_x=166.5, pcb_y=110.2, pkg_type="c0805", unit_cost_usd_est=0.01, layer="B.Cu", nets={"1": "V_LOGIC_5V", "2": "GND"}))

    c.append(Component(
        ref="U17", sym_name="INMP441", value="INMP441",
        footprint="Sensor_Audio:InvenSense_INMP441_LGA-9", sheet="07_Ultimate_Pack",
        lcsc="C5121275", group="Audio & Comms",
        notes="I2S digital MEMS mic (WS=IO3, SCK=IO21, SD=MUX_IO16->R58, L/R=GND Left).",
        pcb_x=173.5, pcb_y=117.5, pkg_type="lga9_mic", unit_cost_usd_est=0.95, layer="B.Cu",
        nets={"1": "I2S_DIN", "2": "+3V3", "3": "GND", "4": "GND", "5": "GND", "6": "I2S_LRC", "7": "I2S_BCLK", "8": "+3V3", "9": "GND"},
    ))
    c.append(Component(ref="C65", sym_name="C", value="100nF_25V", footprint="Capacitor_SMD:C_0603_1608Metric", sheet="07_Ultimate_Pack", group="Audio & Comms", notes="INMP441 VDD bypass", pcb_x=173.5, pcb_y=121.8, pkg_type="c0603", unit_cost_usd_est=0.005, layer="B.Cu", nets={"1": "+3V3", "2": "GND"}))

    # 7. CAN Bus (SN65HVD230DR + 120R term + 3-pin header)
    c.append(Component(
        ref="U18", sym_name="SN65HVD230", value="SN65HVD230DR",
        footprint="Package_SO:SOIC-8_3.9x4.9mm_P1.27mm", sheet="07_Ultimate_Pack",
        lcsc="C12084", group="Audio & Comms",
        notes="3.3V CAN bus transceiver (TX=MUX_IO17->R59, RX=MUX_IO18->R60, RS=GND high-speed 1 Mbps).",
        pcb_x=175.0, pcb_y=106.5, pkg_type="soic8", unit_cost_usd_est=0.38, layer="B.Cu",
        nets={"1": "CAN_TX", "2": "GND", "3": "+3V3", "4": "CAN_RX", "5": "NC", "6": "CAN_L", "7": "CAN_H", "8": "GND"},
    ))
    c.append(Component(ref="R51", sym_name="R", value="120R_1%", footprint="Resistor_SMD:R_0603_1608Metric", sheet="07_Ultimate_Pack", group="Audio & Comms", notes="CAN bus 120 Ohm termination resistor", pcb_x=179.8, pcb_y=104.5, pkg_type="r0603", unit_cost_usd_est=0.005, layer="B.Cu", nets={"1": "CAN_H", "2": "CAN_L"}))
    c.append(Component(ref="C66", sym_name="C", value="100nF_25V", footprint="Capacitor_SMD:C_0603_1608Metric", sheet="07_Ultimate_Pack", group="Audio & Comms", notes="SN65HVD230 VCC bypass", pcb_x=179.8, pcb_y=108.5, pkg_type="c0603", unit_cost_usd_est=0.005, layer="B.Cu", nets={"1": "+3V3", "2": "GND"}))
    c.append(Component(ref="J22", sym_name="Conn_03P", value="CAN_BUS", footprint="Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical_SMD", sheet="07_Ultimate_Pack", group="Audio & Comms", notes="1=CAN_H, 2=CAN_L, 3=GND", pcb_x=184.5, pcb_y=106.5, pkg_type="hdr1x3_smd_254", unit_cost_usd_est=0.05, layer="B.Cu", nets={"1": "CAN_H", "2": "CAN_L", "3": "GND"}))

    # 8. Optional SX1262 LoRa Module (DNP 16x16mm castellation) + U.FL coax jack
    c.append(Component(
        ref="U20", sym_name="SX1262_LoRa", value="SX1262_LORA_DNP",
        footprint="RF_Module:SX1262_16x16mm_Castellation", sheet="07_Ultimate_Pack",
        populate="DNP", group="RF Expansion (DNP)",
        notes="Optional 868/915MHz LoRa module (DNP). Shares SPI w/ microSD; CS/RST/DIO1 on PCA9555 P05-P07.",
        pcb_x=176.5, pcb_y=93.0, pkg_type="sx1262_module", unit_cost_usd_est=0.00, layer="B.Cu",
        nets={
            "1": "GND", "2": "+3V3", "3": "SD_SCK", "4": "SD_MISO", "5": "SD_MOSI",
            "6": "P05", "7": "P06", "8": "P07", "9": "GND", "10": "LORA_RF",
        },
    ))
    c.append(Component(ref="J23", sym_name="UFL_RF", value="UFL_LORA_DNP", footprint="Connector_Coaxial:U.FL_Hirose_U.FL-R-SMT-1_Vertical", sheet="07_Ultimate_Pack", populate="DNP", group="RF Expansion (DNP)", notes="Optional U.FL antenna jack for SX1262 LoRa (DNP).", pcb_x=163.5, pcb_y=85.5, pkg_type="ufl", unit_cost_usd_est=0.00, layer="B.Cu", nets={"1": "LORA_RF", "2": "GND", "3": "GND"}))

    # 9. IR TX (940nm LED + AO3400A + 33R) & IR RX (TSOP38238)
    c.append(Component(ref="D5", sym_name="IR_LED", value="IR_LED_940nm", footprint="LED_SMD:LED_0805_2012Metric", sheet="07_Ultimate_Pack", lcsc="C84256", group="IR Transceiver", notes="940nm IR blaster LED (~112mA pulsed @ 5V via R52=33R).", pcb_x=183.5, pcb_y=123.5, pkg_type="c0805", unit_cost_usd_est=0.03, layer="B.Cu", nets={"1": "IR_D", "2": "IR_A"}))
    c.append(Component(ref="Q11", sym_name="NMOS_SOT23", value="AO3400A", footprint="Package_TO_SOT_SMD:SOT-23", sheet="07_Ultimate_Pack", lcsc="C20917", group="IR Transceiver", notes="IR LED low-side driver (G=IR_TX from MUX_IO2->R65).", pcb_x=178.5, pcb_y=122.0, pkg_type="sot23", unit_cost_usd_est=0.02, layer="B.Cu", nets={"1": "IR_TX", "2": "GND", "3": "IR_D"}))
    c.append(Component(ref="R52", sym_name="R", value="33R_1%", footprint="Resistor_SMD:R_0603_1608Metric", sheet="07_Ultimate_Pack", group="IR Transceiver", notes="IR LED current limit (~112mA pulsed @ V_LOGIC_5V).", pcb_x=178.5, pcb_y=118.2, pkg_type="r0603", unit_cost_usd_est=0.005, layer="B.Cu", nets={"1": "V_LOGIC_5V", "2": "IR_A"}))
    c.append(Component(ref="U21", sym_name="TSOP38238", value="TSOP38238", footprint="OptoDevice:Vishay_MINIMOLD-3Pin", sheet="07_Ultimate_Pack", lcsc="C110443", group="IR Transceiver", notes="38kHz IR receiver (OUT=IR_RX from MUX_IO14->R68).", pcb_x=184.0, pcb_y=116.5, pkg_type="ir_rx3", unit_cost_usd_est=0.18, layer="B.Cu", nets={"1": "IR_RX", "2": "GND", "3": "+3V3"}))
    c.append(Component(ref="C67", sym_name="C", value="100nF_25V", footprint="Capacitor_SMD:C_0603_1608Metric", sheet="07_Ultimate_Pack", group="IR Transceiver", notes="TSOP38238 VS bypass", pcb_x=184.0, pcb_y=120.2, pkg_type="c0603", unit_cost_usd_est=0.005, layer="B.Cu", nets={"1": "+3V3", "2": "GND"}))

    # 10. 5-Way Tactile Navigation Switch (on PCA9555 P00..P04, EXP_INT wake)
    c.append(Component(
        ref="SW4", sym_name="NAV_5WAY", value="NAV_5WAY",
        footprint="Button_Switch_SMD:SW_ALPS_SKRH", sheet="07_Ultimate_Pack",
        lcsc="C115357", group="Display & Nav (Back)",
        notes="5-way joystick button (UP=P00, DN=P01, LT=P02, RT=P03, CTR=P04; EXP_INT wake).",
        pcb_x=164.5, pcb_y=117.5, pkg_type="nav5way", unit_cost_usd_est=0.35, layer="B.Cu",
        nets={"1": "P00", "2": "P01", "3": "P02", "4": "P03", "5": "P04", "6": "GND"},
    ))

    # 11. 4x Low-Side MOSFET Load Drivers (Q7-Q10, driven by PCA9685 PWM12..15) + LOAD_4CH header (J24)
    for idx in range(4):
        qref = f"Q{7 + idx}"
        rref = f"R{53 + idx}"
        pwm = f"PWM{12 + idx}"
        ldn = f"LOAD{idx + 1}_D"
        # Place neatly on F.Cu lower-center gap (clear of C53 & headers) OR right below OLED? Let's place cleanly on B.Cu x=122..158? Let's check with exact script!
        qx = 123.8 + idx * 4.4
        c.append(Component(ref=qref, sym_name="NMOS_SOT23", value="AO3400A", footprint="Package_TO_SOT_SMD:SOT-23", sheet="07_Ultimate_Pack", lcsc="C20917", group="MOSFET Load Outputs", notes=f"Load Ch{idx+1} low-side PWM driver (30V 5.7A, gate={pwm}).", pcb_x=qx, pcb_y=117.2, pkg_type="sot23", unit_cost_usd_est=0.02, layer="B.Cu", nets={"1": pwm, "2": "GND", "3": ldn}))
        c.append(Component(ref=rref, sym_name="R", value="10k_1%", footprint="Resistor_SMD:R_0603_1608Metric", sheet="07_Ultimate_Pack", group="MOSFET Load Outputs", notes=f"{qref} gate pull-down (default OFF at boot)", pcb_x=qx, pcb_y=120.0, pkg_type="r0603", unit_cost_usd_est=0.005, layer="B.Cu", nets={"1": pwm, "2": "GND"}))

    c.append(Component(
        ref="J24", sym_name="Conn_05P", value="LOAD_4CH",
        footprint="Connector_PinHeader_2.54mm:PinHeader_1x05_P2.54mm_Vertical_SMD", sheet="07_Ultimate_Pack",
        group="MOSFET Load Outputs", notes="4x PWM MOSFET load outputs: 1=VMOT, 2=LOAD1_D, 3=LOAD2_D, 4=LOAD3_D, 5=LOAD4_D",
        pcb_x=147.8, pcb_y=118.2, pcb_rot=90.0, pkg_type="hdr1x5_smd_254", unit_cost_usd_est=0.07, layer="B.Cu",
        nets={"1": "VMOT", "2": "LOAD1_D", "3": "LOAD2_D", "4": "LOAD3_D", "5": "LOAD4_D"},
    ))

    # 12. Slim 8-LED RGB Edge Status Bar (LD1..LD8 on B.Cu bottom strip, chained from D3 RGB_DO!)
    for idx in range(1, 9):
        lx = 129.5 + (idx - 1) * 4.0
        c.append(Component(
            ref=f"LD{idx}", sym_name="WS2812B-2020", value="WS2812B-2020-V6",
            footprint="LED_SMD:LED_WS2812B-2020_PLCC4_2.0x2.0mm", sheet="07_Ultimate_Pack",
            lcsc="C52917434", group="Display & Nav (Back)",
            notes=f"RGB status strip LED {idx}/8 (chained from front D3 RGB_DO, zero extra pin!).",
            pcb_x=lx, pcb_y=123.5, pcb_rot=0.0, pkg_type="ws2812_2020",
            unit_cost_usd_est=0.053, layer="B.Cu",
            nets={
                "3": "RGB_DO" if idx == 1 else f"RGB_D{idx - 1}",
                "2": "GND",
                "4": "V_LOGIC_5V",
                "1": f"RGB_D{idx}" if idx < 8 else "NC",
            },
        ))
    c.append(Component(ref="C44", sym_name="C", value="100nF_25V", footprint="Capacitor_SMD:C_0603_1608Metric", sheet="07_Ultimate_Pack", group="Display & Nav (Back)", notes="RGB status bar V_LOGIC_5V bypass", pcb_x=125.8, pcb_y=123.5, pkg_type="c0603", unit_cost_usd_est=0.005, layer="B.Cu", nets={"1": "V_LOGIC_5V", "2": "GND"}))
    c.append(Component(ref="C53", sym_name="CP", value="220uF_10V_SMD", footprint="Capacitor_SMD:CP_Elec_6.3x5.4", sheet="07_Ultimate_Pack", group="Power Regulation", notes="5V low-profile SMD bulk cap for servos + OLED + aux +5V_BUCK", pcb_x=123.5, pcb_y=125.2, pkg_type="cap_smd_6x5", unit_cost_usd_est=0.08, nets={"1": "+5V_BUCK", "2": "GND"}))

    # 13. Zero-Conflict 0-Ohm Mode-Select Jumpers (F.Cu near U1/U7/J9)
    # Default POPULATED (Yes): Audio + CAN + IR TX/RX
    # Alternate (DNP): 4WD Motors M3/M4 + HC-SR04 Ultrasonic
    mux_jumpers = [
        ("R57", "MUX_IO15", "I2S_DOUT", "Yes", 159.5, 92.5, "IO15 -> MAX98357A DIN (populated default)"),
        ("R58", "MUX_IO16", "I2S_DIN",  "Yes", 162.5, 92.5, "IO16 -> INMP441 SD (populated default)"),
        ("R59", "MUX_IO17", "CAN_TX",   "Yes", 159.5, 94.8, "IO17 -> SN65HVD230 D (populated default)"),
        ("R60", "MUX_IO18", "CAN_RX",   "Yes", 162.5, 94.8, "IO18 -> SN65HVD230 R (populated default)"),
        ("R61", "MUX_IO15", "M3_IN1",   "DNP", 165.5, 92.5, "IO15 -> DRV2 M3_IN1 (DNP: swap w/ R57 for 4WD)"),
        ("R62", "MUX_IO16", "M3_IN2",   "DNP", 168.5, 92.5, "IO16 -> DRV2 M3_IN2 (DNP: swap w/ R58 for 4WD)"),
        ("R63", "MUX_IO17", "M4_IN1",   "DNP", 165.5, 94.8, "IO17 -> DRV2 M4_IN1 (DNP: swap w/ R59 for 4WD)"),
        ("R64", "MUX_IO18", "M4_IN2",   "DNP", 168.5, 94.8, "IO18 -> DRV2 M4_IN2 (DNP: swap w/ R60 for 4WD)"),
        ("R65", "MUX_IO2",  "IR_TX",    "Yes", 159.5, 97.1, "IO2 -> Q11 IR TX gate (populated default)"),
        ("R66", "MUX_IO2",  "US_TRIG",  "DNP", 162.5, 97.1, "IO2 -> J9 HC-SR04 TRIG (DNP: swap w/ R65 for US)"),
        ("R68", "MUX_IO14", "IR_RX",    "Yes", 165.5, 97.1, "IO14 -> U21 TSOP38238 OUT (populated default)"),
        ("R69", "MUX_IO14", "US_ECHO",  "DNP", 168.5, 97.1, "IO14 -> R36/R37 ECHO divider (DNP: swap w/ R68 for US)"),
    ]
    for ref, n1, n2, pop, px, py, note in mux_jumpers:
        c.append(Component(ref=ref, sym_name="R", value="0R_1%" if pop == "Yes" else "0R_DNP", footprint="Resistor_SMD:R_0603_1608Metric", sheet="07_Ultimate_Pack", populate=pop, group="Mode Jumpers (0R)", notes=note, pcb_x=px, pcb_y=py, pkg_type="r0603", nets={"1": n1, "2": n2}, unit_cost_usd_est=0.003 if pop == "Yes" else 0.0, layer="F.Cu"))

'''
src = src[:s07_start] + new_s07 + src[s07_end:]

# Update _pos_override: remove U12/R41/R39/C52, nudge C31 down slightly so R57..R69 sit cleanly in x=159.5..168.5, y=92.5..97.1
old_ovr_tail = '''        # Sheet 07 — Matrix Level Shifter & Bulk Cap
        "U12": (161.2, 88.5, 0.0), "R41": (161.2, 85.0, 0.0), "R39": (161.2, 92.2, 0.0),
        "C52": (164.5, 88.5, 0.0), "C53": (123.5, 125.2, 0.0),'''
new_ovr_tail = '''        # Sheet 07 — F.Cu Bulk Cap & Zero-Conflict Mode Jumpers (clear of C31 & U6!)
        "C53": (123.5, 125.2, 0.0),
        "C31": (169.3, 102.0, 0.0),
        "C35": (169.3, 113.0, 0.0),
        "R57": (159.8, 86.2, 0.0), "R58": (163.0, 86.2, 0.0),
        "R59": (159.8, 88.5, 0.0), "R60": (163.0, 88.5, 0.0),
        "R61": (166.2, 86.2, 0.0), "R62": (169.4, 86.2, 0.0),
        "R63": (166.2, 88.5, 0.0), "R64": (169.4, 88.5, 0.0),
        "R65": (159.8, 90.8, 0.0), "R66": (163.0, 90.8, 0.0),
        "R68": (166.2, 90.8, 0.0), "R69": (169.4, 90.8, 0.0),'''
assert old_ovr_tail in src, "old_ovr_tail missing"
src = src.replace(old_ovr_tail, new_ovr_tail, 1)

# ------------------------------------------------------------------
# 4. Add new footprint pad definitions in gen_fp_pads()
# ------------------------------------------------------------------
new_fp_pads = '''    elif pkg_type == "vssop10":
        for i in range(5):
            pads.append(f'(pad "{i+1}" smd roundrect (at {-2.2*mx:.2f} {-1.0 + i*0.5:.2f}) (size 1.1 0.28) (layers {sl}) (roundrect_rratio 0.2) {np(str(i+1))})')
        for i in range(5):
            pads.append(f'(pad "{10-i}" smd roundrect (at {2.2*mx:.2f} {-1.0 + i*0.5:.2f}) (size 1.1 0.28) (layers {sl}) (roundrect_rratio 0.2) {np(str(10-i))})')
    elif pkg_type == "lga8_bme":
        for i in range(4):
            pads.append(f'(pad "{i+1}" smd rect (at {-1.05*mx:.2f} {-0.975 + i*0.65:.3f}) (size 0.65 0.35) (layers {sl}) {np(str(i+1))})')
        for i in range(4):
            pads.append(f'(pad "{8-i}" smd rect (at {1.05*mx:.2f} {-0.975 + i*0.65:.3f}) (size 0.65 0.35) (layers {sl}) {np(str(8-i))})')
    elif pkg_type == "lga12_tof":
        # ST VL53L0X LGA-12 (2.4 x 4.4 mm)
        for i in range(5):
            pads.append(f'(pad "{i+2}" smd rect (at {-0.85*mx:.2f} {-1.6 + i*0.8:.2f}) (size 0.55 0.42) (layers {sl}) {np(str(i+2))})')
        pads.append(f'(pad "1" smd rect (at {0.0:.2f} -1.85) (size 0.55 0.45) (layers {sl}) {np("1")})')
        pads.append(f'(pad "7" smd rect (at {0.0:.2f} 1.85) (size 0.55 0.45) (layers {sl}) {np("7")})')
        for i in range(5):
            pads.append(f'(pad "{12-i}" smd rect (at {0.85*mx:.2f} {-1.6 + i*0.8:.2f}) (size 0.55 0.42) (layers {sl}) {np(str(12-i))})')
    elif pkg_type == "qfn16_3x3":
        for i in range(4):
            pads.append(f'(pad "{i+1}" smd roundrect (at {-1.45*mx:.2f} {-0.75 + i*0.5:.2f}) (size 0.7 0.28) (layers {sl}) (roundrect_rratio 0.2) {np(str(i+1))})')
        for i in range(4):
            pads.append(f'(pad "{i+5}" smd roundrect (at {(-0.75 + i*0.5)*mx:.2f} 1.45) (size 0.28 0.7) (layers {sl}) (roundrect_rratio 0.2) {np(str(i+5))})')
        for i in range(4):
            pads.append(f'(pad "{i+9}" smd roundrect (at {1.45*mx:.2f} {0.75 - i*0.5:.2f}) (size 0.7 0.28) (layers {sl}) (roundrect_rratio 0.2) {np(str(i+9))})')
        for i in range(4):
            pads.append(f'(pad "{i+13}" smd roundrect (at {(0.75 - i*0.5)*mx:.2f} -1.45) (size 0.28 0.7) (layers {sl}) (roundrect_rratio 0.2) {np(str(i+13))})')
        pads.append(f'(pad "17" smd rect (at 0 0) (size 1.2 1.2) (layers {sl}) {np("17")})')
    elif pkg_type == "lga9_mic":
        # INMP441 bottom-port MEMS mic (4.72 x 3.76 mm)
        for i, (px, py) in enumerate([
            (-1.55, -1.0), (-1.55, 0.0), (-1.55, 1.0),
            (0.0, 1.25), (1.55, 1.0), (1.55, 0.0),
            (1.55, -1.0), (0.55, -1.25), (-0.55, -1.25),
        ], 1):
            pads.append(f'(pad "{i}" smd rect (at {px*mx:.2f} {py:.2f}) (size 0.75 0.55) (layers {sl}) {np(str(i))})')
    elif pkg_type == "sx1262_module":
        # 16 x 16 mm castellation LoRa module (5 pins left, 5 pins right)
        for i in range(5):
            pads.append(f'(pad "{i+1}" smd rect (at {-7.8*mx:.2f} {-5.0 + i*2.5:.2f}) (size 1.6 1.2) (layers {sl}) {np(str(i+1))})')
        for i in range(5):
            pads.append(f'(pad "{i+6}" smd rect (at {7.8*mx:.2f} {-5.0 + i*2.5:.2f}) (size 1.6 1.2) (layers {sl}) {np(str(i+6))})')
    elif pkg_type == "nav5way":
        # 5-way tactile nav switch (~6.5 x 6.5 mm SMD)
        for i, (px, py) in enumerate([(-2.8, -1.5), (-2.8, 0.0), (-2.8, 1.5), (2.8, -1.5), (2.8, 0.0), (2.8, 1.5)], 1):
            pads.append(f'(pad "{i}" smd rect (at {px*mx:.2f} {py:.2f}) (size 1.1 0.8) (layers {sl}) {np(str(i))})')
    elif pkg_type == "ir_rx3":
        for i, py in enumerate((-1.8, 0.0, 1.8), 1):
            pads.append(f'(pad "{i}" smd rect (at 0 {py:.2f}) (size 1.2 0.85) (layers {sl}) {np(str(i))})')
    elif pkg_type == "ufl":
        pads.append(f'(pad "1" smd rect (at {-1.4*mx:.2f} 0) (size 0.8 0.8) (layers {sl}) {np("1")})')
        pads.append(f'(pad "2" smd rect (at {0.6*mx:.2f} -1.1) (size 1.1 0.9) (layers {sl}) {np("2")})')
        pads.append(f'(pad "3" smd rect (at {0.6*mx:.2f} 1.1) (size 1.1 0.9) (layers {sl}) {np("3")})')
    elif pkg_type == "xtal_3215":
        pads.append(f'(pad "1" smd roundrect (at {-1.25*mx:.2f} 0) (size 1.0 1.4) (layers {sl}) (roundrect_rratio 0.15) {np("1")})')
        pads.append(f'(pad "2" smd roundrect (at {1.25*mx:.2f} 0) (size 1.0 1.4) (layers {sl}) (roundrect_rratio 0.15) {np("2")})')
    elif pkg_type.startswith("hdr1x") and pkg_type.endswith("_smd_254"):
        n = int(pkg_type[5])
        for i in range(n):
            pads.append(f'(pad "{i+1}" smd roundrect (at 0 {-(n-1)*1.27 + i*2.54:.2f}) (size 1.6 1.2) (layers {sl}) (roundrect_rratio 0.15) {np(str(i+1))})')
'''
target_fp = '    elif pkg_type == "sot23":'
assert target_fp in src, "target_fp missing"
src = src.replace(target_fp, new_fp_pads + target_fp, 1)

# ------------------------------------------------------------------
# 5. Update Sheet 07 name, silkscreen, titles, notes, calculations, JSON
# ------------------------------------------------------------------
src = src.replace('is_matrix = sheet_name == "07_RGB_Matrix_8x8"', 'is_matrix = sheet_name == "07_Ultimate_Pack"')
src = src.replace('RoboESP-S3 v2.0 — {esc(title)}', 'RoboESP-S3 Ultimate v4.0 — {esc(title)}')
src = src.replace('(rev "2.0")', '(rev "4.0")')
src = src.replace('All-in-One ESP32-S3 + 2S IP2326 + HY2120 + 2x DRV8833 + PCA9685 + PCA9555 + 8x8 RGB Matrix', 'Ultimate v4.0: ESP32-S3-N16R8 + 1.3in OLED + microSD + 8x I2C + Audio + CAN + IR + LoRa DNP + 4x MOSFET')
src = src.replace('Generated deterministically by scripts/generate_design.py (4-layer 96x66 mm)', 'Generated deterministically by scripts/generate_design.py (6-layer 96x66 mm)')
src = src.replace('RoboESP-S3 v2.0 — All-in-One ESP32-S3 Robotics Controller (4-Layer)', 'RoboESP-S3 Ultimate v4.0 — Peak Sanity Robotics & AI Controller (6-Layer)')
src = src.replace('96 x 66 mm 4-layer PCB | 2S LiPo (6.0-8.4V) | 4x DC Motors | 16x PWM | +16 I2C GPIO | 64x RGB', '96x66mm 6-layer PCB | N16R8 | OLED + microSD | 8x I2C | I2S Audio | CAN | IR | LoRa DNP | 4x MOSFET')
src = src.replace('RoboESP-S3 v2.0 — Hierarchical Schematic Root', 'RoboESP-S3 Ultimate v4.0 — Hierarchical Schematic Root')

# Also adjust Sheet 07 schematic grid layout so all parts spread cleanly (not looking for LD1..LD64 in 8x8)
old_mat_lay = '''    if is_matrix:
        # Place buffer/resistors/caps across top, and LD1..LD64 in an 8x8 grid below!
        top_comps = [x for x in comps if not x.ref.startswith("LD")]
        leds = [x for x in comps if x.ref.startswith("LD")]
        cx, cy = 48.26, 48.26
        for comp in top_comps:
            if cx > 520.0:
                cx = 48.26
                cy += 27.94
            placed.append((comp, snap(cx), snap(cy)))
            cx += 55.88
        gx0, gy0, dx, dy = 60.96, 116.84, 60.96, 27.94
        for idx, comp in enumerate(leds):
            r, col = divmod(idx, 8)
            placed.append((comp, snap(gx0 + col * dx), snap(gy0 + r * dy)))'''
new_mat_lay = '''    if is_matrix:
        big = [x for x in comps if len(sym_map[x.sym_name].pins) >= 3]
        small = [x for x in comps if len(sym_map[x.sym_name].pins) < 3]
        cx, cy = 50.80, 48.26
        row_max_h = 0.0
        for comp in big:
            sd = sym_map[comp.sym_name]
            w_span = sd.body_w + 48.26
            h_span = sd.body_h + 25.40
            if cx + w_span / 2.0 > 540.0:
                cx = 50.80
                cy += row_max_h + 15.24
                row_max_h = 0.0
            placed.append((comp, snap(cx + w_span / 2.0), snap(cy + sd.body_h / 2.0)))
            cx += w_span + 10.16
            row_max_h = max(row_max_h, h_span)
        cy = max(cy + row_max_h + 15.24, 210.0)
        cx = 45.72
        for comp in small:
            if cx > 530.0:
                cx = 45.72
                cy += 22.86
            placed.append((comp, snap(cx), snap(cy)))
            cx += 43.18'''
assert old_mat_lay in src, "old_mat_lay missing"
src = src.replace(old_mat_lay, new_mat_lay, 1)

# Update root sheet notes
old_rnotes = '''    notes = [
        "KEY v2.0 ARCHITECTURE & SAFEGUARDS:",
        "1. 4-LAYER PCB (96x66mm): F.Cu components | In1.Cu solid GND plane | In2.Cu power & overflow | B.Cu 8x8 WS2812B-2020-V6 RGB matrix.",
        "2. Buzzer removed -> freed IO21 drives back matrix through SN74AHCT1G125 (5.08V rail-to-rail) + 1k back-power guard + 330R damping.",
        "3. PCA9685 (0x40) drives S1-S4 + 12 extra PWM channels (J17), freeing native IO39-42 onto DevKit header J19. PCA9555 (0x20) adds 16 GPIOs (J18).",
        "4. IP2326 DP/DM NC (5V-only USB-C), AO4407A high-side switch (SW3 ~84uA), TPS54302 UVLO (6.74V/5.83V), SS34 diode-OR V_LOGIC_5V.",
        "5. Universal ESP32-S3-WROOM-1 footprint leaves IO35-37 NC (safe for N16R8) & IO45/IO46 floating; antenna keepout clear on ALL 4 layers.",
    ]'''
new_rnotes = '''    notes = [
        "KEY ULTIMATE v4.0 ARCHITECTURE & SAFEGUARDS:",
        "1. 6-LAYER PCB (96x66mm ENIG): F.Cu MCU/Power/Motors | In1+In4 solid GND | In2+In3 hidden signal/pwr | B.Cu OLED + Sensors + Audio + CAN + LoRa DNP + microSD.",
        "2. 8 UNIQUE I2C DEVICES (IO8/IO9): PCA9555=0x20, VL53L0X=0x29, OLED=0x3C, PCA9685=0x40, INA226=0x41, PCF8563=0x51, MPU-6050=0x68, BME280=0x76.",
        "3. ZERO-CONFLICT 0R MODE JUMPERS: Default populated Audio(I2S)+CAN (R57-60) & IR TX/RX (R65/68); DNP alt 4WD M3/M4 (R61-64) & HC-SR04 (R66/69).",
        "4. ESP32-S3-WROOM-1-N16R8 (16MB Flash + 8MB Octal PSRAM); IO35-37 & IO45-46 NC; antenna keepout clear on ALL 6 layers; IP2326 DM/DP NC.",
        "5. Slim 8x WS2812B-2020-V6 RGB status strip (LD1-LD8) chains from D3 RGB_DO (zero extra pin!). 4x AO3400A MOSFET loads driven by PCA9685 PWM12-15.",
    ]'''
assert old_rnotes in src, "old_rnotes missing"
src = src.replace(old_rnotes, new_rnotes, 1)

# Update PCB silkscreens (front + back)
src = src.replace('"ROBOESP-S3 v3.0 | 96x66mm 6-LAYER"', '"ROBOESP-S3 ULTIMATE v4.0 | 96x66mm 6-LAYER"')
old_bsilk = '''    # Back silkscreen labels for 8x8 RGB LED Matrix (mirrored flag for KiCad B.SilkS)
    back_texts = [
        (151.25, 85.0, "12x8 WS2812B-2020-V6 RGB MATRIX (96 LED)", 0.85),
        (151.25, 123.4, "ROBOESP-S3 v3.0 | 6-LAYER ENIG | TENTED VIAS", 0.78),
        (126.5, 86.2, "LD1 DIN", 0.60),
        (126.5, 122.4, "LD96", 0.60),
        (108.5, 97.5, "MICROSD (SPI)", 0.70),
    ]'''
new_bsilk = '''    # Back silkscreen labels for Ultimate v4.0 Pack (mirrored flag for KiCad B.SilkS)
    back_texts = [
        (140.0, 102.0, "1.3\\" OLED BAY (I2C 0x3C)", 0.85),
        (140.0, 104.5, "SSD1306 / SH1106 | 35x33mm", 0.62),
        (143.5, 121.8, "8-LED RGB STATUS BAR", 0.55),
        (134.5, 78.8, "VL53L0X", 0.55),
        (156.5, 78.8, "BME280", 0.55),
        (125.0, 78.8, "PCF8563 RTC", 0.52),
        (176.5, 93.0, "SX1262 LoRa (DNP)", 0.65),
        (166.5, 103.5, "I2S AMP", 0.52),
        (175.0, 103.5, "CAN 0x", 0.52),
        (164.5, 113.5, "5-WAY NAV", 0.52),
        (173.5, 114.2, "INMP441", 0.52),
        (184.0, 113.5, "IR RX/TX", 0.50),
        (147.8, 115.6, "4x MOSFET LOAD", 0.52),
        (108.5, 97.5, "MICROSD (SPI)", 0.68),
        (151.25, 126.2, "ROBOESP-S3 ULTIMATE v4.0 | 6-LAYER ENIG | TENTED VIAS", 0.68),
    ]'''
assert old_bsilk in src, "old_bsilk missing"
src = src.replace(old_bsilk, new_bsilk, 1)

# Add OLED bay silkscreen rectangle on B.SilkS right after back_texts loop
oled_rect_line = '''    lines.append(f'  (gr_rect (start 122.5 85.0) (end 157.5 115.5) (stroke (width 0.15) (type dash)) (fill none) (layer "B.SilkS") (uuid "{det_uuid("bsilk:oled_bay")}"))')\n'''
anchor_after_bsilk = '    # 4x M3 Mounting Holes'
assert anchor_after_bsilk in src
src = src.replace(anchor_after_bsilk, oled_rect_line + anchor_after_bsilk, 1)

# Update sheet name in kicad_pro, sheets list, sheet_notes, validate message
src = src.replace('[det_uuid("sheet:07_RGB_Matrix_8x8"), "07_RGB_Matrix_8x8"]', '[det_uuid("sheet:07_Ultimate_Pack"), "07_Ultimate_Pack"]')
src = src.replace('("07_RGB_Matrix_8x8", "Back 8x8 RGB LED Matrix (B.Cu)", det_uuid("sheet:07_RGB_Matrix_8x8"))', '("07_Ultimate_Pack", "Ultimate Pack: OLED, Sensors, Audio, CAN, LoRa DNP", det_uuid("sheet:07_Ultimate_Pack"))')

old_snotes = '''        "07_RGB_Matrix_8x8": [
            "Notes: 96x (12x8) WS2812B-2020-V6 (C52917434) on clean 6-layer B.Cu at 4.5mm pitch, serpentine, uniform rot=0.",
            "U12 (SN74AHCT1G125) shifts IO21 3.3V -> 5.08V rail-to-rail; R41 (1k) limits back-power when battery OFF. Cap FW brightness <= 25% (~0.58A).",
        ],'''
new_snotes = '''        "07_Ultimate_Pack": [
            "Notes: 8 unique I2C devices on IO8/IO9: PCA9555=0x20, VL53L0X=0x29, OLED=0x3C, PCA9685=0x40, INA226=0x41, PCF8563=0x51, MPU-6050=0x68, BME280=0x76.",
            "0R Mode Jumpers: R57-60 (Pop) Audio+CAN vs R61-64 (DNP) 4WD M3/M4; R65/68 (Pop) IR TX/RX vs R66/69 (DNP) HC-SR04. LD1-LD8 chain off D3 RGB_DO.",
        ],'''
assert old_snotes in src, "old_snotes missing"
src = src.replace(old_snotes, new_snotes, 1)

# Update calculations
old_calc_led = '''    # WS2812B-2020-V6: ~35 mA full white per LED (12x8 = 96 LEDs)
    mat_full_white_a = 96 * 0.035
    mat_25pct_a = mat_full_white_a * 0.25'''
new_calc_led = '''    # Slim 8-LED WS2812B-2020-V6 RGB status strip (~35 mA full white per LED)
    mat_full_white_a = 8 * 0.035
    mat_25pct_a = mat_full_white_a * 0.25
    ina_imax_a = 0.08192 / 0.020'''
assert old_calc_led in src, "old_calc_led missing"
src = src.replace(old_calc_led, new_calc_led, 1)

old_calc_entry = '"led_matrix_8x8": {"pixels": 96, "grid": "12x8", "ic": "WS2812B-2020-V6", "vih_at_5v08": round(0.55 * vout_5v, 2), "full_white_a": round(mat_full_white_a, 2), "cap_25pct_a": round(mat_25pct_a, 2)},'
new_calc_entry = '''"rgb_status_bar": {"pixels": 8, "grid": "1x8", "ic": "WS2812B-2020-V6", "full_white_a": round(mat_full_white_a, 2), "cap_25pct_a": round(mat_25pct_a, 2)},
        "ina226_shunt": {"r_shunt_ohm": 0.020, "imax_a": round(ina_imax_a, 2), "lsb_ma": 0.125},'''
assert old_calc_entry in src, "old_calc_entry missing"
src = src.replace(old_calc_entry, new_calc_entry, 1)

# Update design_data.json revision + i2c_addresses + print summary
src = src.replace('"revision": "3.0",', '"revision": "4.0",')
old_i2c = '"i2c_addresses": {"PCA9555PW": "0x20", "PCA9685PW": "0x40", "MPU-6050": "0x68"},'
new_i2c = '''"i2c_addresses": {
            "PCA9555PW": "0x20",
            "VL53L0X": "0x29",
            "OLED_1.3_SSD1306": "0x3C",
            "PCA9685PW": "0x40",
            "INA226AIDGSR": "0x41",
            "PCF8563T": "0x51",
            "MPU-6050": "0x68",
            "BME280": "0x76",
        },'''
assert old_i2c in src, "old_i2c missing"
src = src.replace(old_i2c, new_i2c, 1)

src = src.replace(
    'Generated RoboESP-S3 v3.0: {len(comps)} components, {len(bom_rows)} BOM lines, 6-layer 96x66 mm (12x8=96 LEDs, microSD, SMD polymer caps).',
    'Generated RoboESP-S3 Ultimate v4.0: {len(comps)} components, {len(bom_rows)} BOM lines, 6-layer 96x66 mm (N16R8, OLED, microSD, 8x I2C, Audio, CAN, IR, LoRa DNP, 4x MOSFET, 8-LED bar).'
)

GEN.write_text(src, encoding="utf-8")
print("Patched generate_design.py for Ultimate v4.0 successfully!")
