from pathlib import Path

GEN = Path(r"C:\Users\Admin\.gemini\antigravity\scratch\roboesp-s3-v4.1\scripts\generate_design.py")
src = GEN.read_text(encoding="utf-8")

# 1. Update U1 pinmap — ZERO shared pins + 4 FREE native GPIOs (IO4..IO7)
old_u1_nets = '''        nets={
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
        },'''
new_u1_nets = '''        nets={
            "1": "GND", "2": "+3V3", "3": "CHIP_EN",
            "4": "SPARE_IO4", "5": "SPARE_IO5", "6": "SPARE_IO6", "7": "SPARE_IO7",
            "8": "I2S_DOUT", "9": "I2S_DIN", "10": "CAN_TX", "11": "CAN_RX",
            "12": "I2C_SDA", "13": "USB_DN_MCU", "14": "USB_DP_MCU",
            "15": "I2S_LRC", "16": "NC", "17": "I2C_SCL",
            "18": "ENC1_A", "19": "ENC1_B", "20": "ENC2_A", "21": "ENC2_B",
            "22": "IR_RX", "23": "I2S_BCLK", "24": "US_ECHO", "25": "US_TRIG",
            "26": "NC", "27": "BOOT_BTN", "28": "NC", "29": "NC", "30": "NC",
            "31": "RGB_DIN_RAW", "32": "SD_CS", "33": "SD_MOSI", "34": "SD_SCK", "35": "SD_MISO",
            "36": "UART0_RX", "37": "UART0_TX", "38": "IR_TX", "39": "VBAT_ADC",
            "40": "GND", "41": "GND",
        },'''
assert old_u1_nets in src, "old_u1_nets missing"
src = src.replace(old_u1_nets, new_u1_nets, 1)

# 2. Move DRV_nSLEEP / DRV_nFAULT to PCA9555 (U11) P10 / P11 (pins 13, 14) + J18 pins 13, 14
old_u11_loop = '''    for i in range(8):
        u11_nets[str(4 + i)] = f"P0{i}"
        u11_nets[str(13 + i)] = f"P1{i}"'''
new_u11_loop = '''    for i in range(8):
        u11_nets[str(4 + i)] = f"P0{i}"
        u11_nets[str(13 + i)] = f"P1{i}"
    u11_nets["13"] = "DRV_nSLEEP"  # P10 -> DRV8833 nSLEEP (10k pull-down R28 -> safe OFF at boot)
    u11_nets["14"] = "DRV_nFAULT"  # P11 -> DRV8833 nFAULT (10k pull-up R29 -> triggers EXP_INT)'''
assert old_u11_loop in src, "old_u11_loop missing"
src = src.replace(old_u11_loop, new_u11_loop, 1)

old_j18 = '''            **{str(5 + i): f"P0{i}" for i in range(8)},
            **{str(13 + i): f"P1{i}" for i in range(8)},'''
new_j18 = '''            **{str(5 + i): f"P0{i}" for i in range(8)},
            "13": "DRV_nSLEEP", "14": "DRV_nFAULT",
            **{str(15 + i): f"P1{2 + i}" for i in range(6)},'''
assert old_j18 in src, "old_j18 missing"
src = src.replace(old_j18, new_j18, 1)
src = src.replace(
    'notes="1=+3V3, 2=GND, 3=EXP_INT, 4=+5V_BUCK, 5-12=P00..P07, 13-20=P10..P17",',
    'notes="1=+3V3, 2=GND, 3=EXP_INT, 4=+5V_BUCK, 5-12=P00..P07, 13=DRV_nSLEEP, 14=DRV_nFAULT, 15-20=P12..P17",',
)

# 3. Update J19 to expose all 4 freed native GPIOs (SPARE_IO4..7)!
old_j19 = '''        group="Connectors", notes="Native ESP32-S3 header: +3V3,GND,IO3,IO21,IO39-42,ENC1A/B,ENC2A/B,TRIG,ECHO,nFLT,nSLP",
        pcb_x=114.5, pcb_y=75.0, pcb_rot=90.0, pkg_type="hdr2x8_254", unit_cost_usd_est=0.08,
        nets={
            "1": "+3V3", "2": "GND", "3": "I2S_LRC", "4": "I2S_BCLK",
            "5": "SD_CS", "6": "SD_MOSI", "7": "SD_SCK", "8": "SD_MISO",
            "9": "ENC1_A", "10": "ENC1_B", "11": "ENC2_A", "12": "ENC2_B",
            "13": "MUX_IO2", "14": "MUX_IO14", "15": "DRV_nFAULT", "16": "DRV_nSLEEP",
        },'''
new_j19 = '''        group="Connectors", notes="Native ESP32-S3 header: +3V3,GND,FREE IO4-7,SPI IO39-42,ENC1/2,I2S LRC/BCLK",
        pcb_x=114.5, pcb_y=75.0, pcb_rot=90.0, pkg_type="hdr2x8_254", unit_cost_usd_est=0.08,
        nets={
            "1": "+3V3", "2": "GND", "3": "SPARE_IO4", "4": "SPARE_IO5",
            "5": "SD_CS", "6": "SD_MOSI", "7": "SD_SCK", "8": "SD_MISO",
            "9": "ENC1_A", "10": "ENC1_B", "11": "ENC2_A", "12": "ENC2_B",
            "13": "SPARE_IO6", "14": "SPARE_IO7", "15": "I2S_LRC", "16": "I2S_BCLK",
        },'''
assert old_j19 in src, "old_j19 missing"
src = src.replace(old_j19, new_j19, 1)

# 4. Rewire Q7..Q10 + R53..R56 from PWM12..15 -> LOAD1_G..LOAD4_G (driven by U22 0x42 @ 1.5 kHz!)
src = src.replace('pwm = f"PWM{12 + idx}"', 'pwm = f"LOAD{idx + 1}_G"')
src = src.replace(
    'notes="4x PWM MOSFET load outputs: 1=VMOT, 2=LOAD1_D, 3=LOAD2_D, 4=LOAD3_D, 5=LOAD4_D",',
    'notes="4x 1.5kHz PWM MOSFET loads (U22 0x42): 1=VMOT, 2=LOAD1_D, 3=LOAD2_D, 4=LOAD3_D, 5=LOAD4_D",',
)
src = src.replace(
    'notes="1=+3V3, 2=GND, 3-14=PWM4..PWM15 (PCA9685 ch4-15)",',
    'notes="1=+3V3, 2=GND, 3-14=PWM4..PWM15 (ALL 12 free 50Hz servo/PWM ch on U10 0x40!)",',
)

# 5. Replace the 12 0R mode-select jumpers (R57..R69) with U22 PCA9685 #2 (0x42) + C68 + R70!
j_start = src.index('    # 13. Zero-Conflict 0-Ohm Mode-Select Jumpers')
j_end = src.index('    # Clean, verified 96 x 66 mm front-side coordinates')
new_u22_block = '''    # 13. Second PCA9685PW (U22, I2C 0x42, 1.5 kHz) — Zero-Jumper Motor & MOSFET Load Driver!
    # Drives M1-M4 (8 ch -> U6/U7) + 4x MOSFET Loads (4 ch -> Q7-Q10), freeing IO4-7 + IO15-18 + IO47-48!
    u22_nets = {
        "1": "GND", "2": "+3V3", "3": "GND", "4": "GND", "5": "GND", "24": "GND",
        "14": "GND", "23": "PCA2_nOE", "25": "GND", "26": "I2C_SCL", "27": "I2C_SDA", "28": "+3V3",
        "6": "M1_IN1", "7": "M1_IN2", "8": "M2_IN1", "9": "M2_IN2",
        "10": "M3_IN1", "11": "M3_IN2", "12": "M4_IN1", "13": "M4_IN2",
        "15": "LOAD1_G", "16": "LOAD2_G", "17": "LOAD3_G", "18": "LOAD4_G",
        "19": "NC", "20": "NC", "21": "NC", "22": "NC",
    }
    c.append(Component(
        ref="U22", sym_name="PCA9685PW", value="PCA9685PW,118",
        footprint="Package_SO:TSSOP-28_4.4x9.7mm_P0.65mm", sheet="07_Ultimate_Pack",
        lcsc="C2678753", group="GPIO & PWM Expansion",
        notes="2nd PCA9685 @ I2C 0x42 (A1=+3V3). 1.5kHz PWM for M1-M4 (DRV1/2) + 4x MOSFET loads (Q7-Q10) — zero jumpers!",
        pcb_x=165.0, pcb_y=91.5, pkg_type="tssop28", unit_cost_usd_est=0.35, nets=u22_nets, layer="F.Cu",
    ))
    c.append(Component(
        ref="C68", sym_name="C", value="100nF_25V",
        footprint="Capacitor_SMD:C_0603_1608Metric", sheet="07_Ultimate_Pack",
        group="GPIO & PWM Expansion", notes="U22 (0x42) VDD bypass",
        pcb_x=165.0, pcb_y=85.2, pkg_type="c0603", unit_cost_usd_est=0.005, nets={"1": "+3V3", "2": "GND"}, layer="F.Cu",
    ))
    c.append(Component(
        ref="R70", sym_name="R", value="10k_1%",
        footprint="Resistor_SMD:R_0603_1608Metric", sheet="07_Ultimate_Pack",
        group="GPIO & PWM Expansion", notes="U22 PCA2_nOE pull-down (outputs enabled; DRV_nSLEEP keeps motors OFF at boot)",
        pcb_x=160.2, pcb_y=91.5, pkg_type="r0603", unit_cost_usd_est=0.005, nets={"1": "PCA2_nOE", "2": "GND"}, layer="F.Cu",
    ))

'''
src = src[:j_start] + new_u22_block + src[j_end:]

# Update _pos_override tail (remove R57..R69 overrides, keep C53/C31/C35 clean)
old_ovr_v4 = '''        # Sheet 07 — F.Cu Bulk Cap & Zero-Conflict Mode Jumpers (clear of C31 & U6!)
        "C53": (123.5, 125.2, 0.0),
        "C31": (169.3, 102.0, 0.0),
        "C35": (169.3, 113.0, 0.0),
        "R57": (159.8, 86.2, 0.0), "R58": (163.0, 86.2, 0.0),
        "R59": (159.8, 88.5, 0.0), "R60": (163.0, 88.5, 0.0),
        "R61": (166.2, 86.2, 0.0), "R62": (169.4, 86.2, 0.0),
        "R63": (166.2, 88.5, 0.0), "R64": (169.4, 88.5, 0.0),
        "R65": (159.8, 90.8, 0.0), "R66": (163.0, 90.8, 0.0),
        "R68": (166.2, 90.8, 0.0), "R69": (169.4, 90.8, 0.0),'''
new_ovr_v41 = '''        # Sheet 07 — F.Cu Bulk Cap & 2nd PCA9685PW (0x42, Zero-Jumper!)
        "C53": (123.5, 125.2, 0.0),
        "C31": (169.3, 102.5, 0.0),
        "C35": (169.3, 113.0, 0.0),
        "U22": (165.0, 91.5, 0.0), "C68": (165.0, 85.2, 0.0), "R70": (160.2, 91.5, 0.0),'''
assert old_ovr_v4 in src, "old_ovr_v4 missing"
src = src.replace(old_ovr_v4, new_ovr_v41, 1)

# 6. Update notes, silkscreen, titles, revision, and 9 unique I2C devices
src = src.replace('RoboESP-S3 Ultimate v4.0', 'RoboESP-S3 Ultimate v4.1 (Zero-Jumper)')
src = src.replace('ROBOESP-S3 ULTIMATE v4.0 | 96x66mm 6-LAYER', 'ROBOESP-S3 v4.1 ZERO-JUMPER | 96x66mm 6-LAYER')
src = src.replace('ROBOESP-S3 ULTIMATE v4.0 | 6-LAYER ENIG | TENTED VIAS', 'ROBOESP-S3 v4.1 ZERO-JUMPER | 9x I2C | 6-LAYER ENIG')
src = src.replace('(rev "4.0")', '(rev "4.1")')
src = src.replace('"revision": "4.0",', '"revision": "4.1",')

old_i2c = '''        "i2c_addresses": {
            "PCA9555PW": "0x20",
            "VL53L0X": "0x29",
            "OLED_1.3_SSD1306": "0x3C",
            "PCA9685PW": "0x40",
            "INA226AIDGSR": "0x41",
            "PCF8563T": "0x51",
            "MPU-6050": "0x68",
            "BME280": "0x76",
        },'''
new_i2c = '''        "i2c_addresses": {
            "PCA9555PW": "0x20",
            "VL53L0X": "0x29",
            "OLED_1.3_SSD1306": "0x3C",
            "PCA9685_Servos_50Hz": "0x40",
            "INA226AIDGSR": "0x41",
            "PCA9685_Motors_1k5Hz": "0x42",
            "PCF8563T": "0x51",
            "MPU-6050": "0x68",
            "BME280": "0x76",
        },'''
assert old_i2c in src, "old_i2c missing"
src = src.replace(old_i2c, new_i2c, 1)

src = src.replace(
    '"2. 8 UNIQUE I2C DEVICES (IO8/IO9): PCA9555=0x20, VL53L0X=0x29, OLED=0x3C, PCA9685=0x40, INA226=0x41, PCF8563=0x51, MPU-6050=0x68, BME280=0x76."',
    '"2. 9 UNIQUE I2C DEVICES (IO8/IO9): 0x20 PCA9555, 0x29 ToF, 0x3C OLED, 0x40 Servos(50Hz), 0x41 INA226, 0x42 Motors+Loads(1.5kHz), 0x51 RTC, 0x68 IMU, 0x76 BME280."'
)
src = src.replace(
    '"3. ZERO-CONFLICT 0R MODE JUMPERS: Default populated Audio(I2S)+CAN (R57-60) & IR TX/RX (R65/68); DNP alt 4WD M3/M4 (R61-64) & HC-SR04 (R66/69)."',
    '"3. ZERO JUMPERS! U22 (0x42, 1.5kHz) drives M1-M4 + 4x MOSFET loads; IO4-7 FREE on J19; IO47/48=HC-SR04; IO2/14=IR; IO15-18=Audio+CAN all simultaneously!"'
)
src = src.replace(
    '"Notes: 8 unique I2C devices on IO8/IO9: PCA9555=0x20, VL53L0X=0x29, OLED=0x3C, PCA9685=0x40, INA226=0x41, PCF8563=0x51, MPU-6050=0x68, BME280=0x76.",',
    '"Notes: 9 unique I2C devices on IO8/IO9 incl. U22 PCA9685 (0x42, 1.5kHz) driving M1-M4 + 4x MOSFET loads simultaneously!",'
)
src = src.replace(
    '"0R Mode Jumpers: R57-60 (Pop) Audio+CAN vs R61-64 (DNP) 4WD M3/M4; R65/68 (Pop) IR TX/RX vs R66/69 (DNP) HC-SR04. LD1-LD8 chain off D3 RGB_DO.",',
    '"ZERO mode jumpers! All peripherals (4WD + Audio + CAN + IR + HC-SR04 + 16 Servos + 4x MOSFET + OLED + microSD + 8-LED bar) run at once! IO4-7 FREE.",'
)
src = src.replace(
    'Generated RoboESP-S3 Ultimate v4.1 (Zero-Jumper): {len(comps)} components, {len(bom_rows)} BOM lines, 6-layer 96x66 mm (N16R8, OLED, microSD, 8x I2C, Audio, CAN, IR, LoRa DNP, 4x MOSFET, 8-LED bar).',
    'Generated RoboESP-S3 Ultimate v4.1 (Zero-Jumper): {len(comps)} components, {len(bom_rows)} BOM lines, 6-layer 96x66 mm (N16R8, 9x I2C, dual PCA9685, 4 free GPIOs).'
)

GEN.write_text(src, encoding="utf-8")
print("Patched generate_design.py for Ultimate v4.1 (Zero-Jumper)!")
