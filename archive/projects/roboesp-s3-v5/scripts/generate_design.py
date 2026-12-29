#!/usr/bin/env python3
"""
RoboESP-S3 v5.0 Pi-Hybrid (100x100mm) — Single-source-of-truth hardware design generator (6-Layer, Peak Sanity All-in-One).

Generates:
  - kicad/RoboESP-S3.kicad_pro       (KiCad 8 project JSON, 4-layer)
  - kicad/RoboESP-S3.kicad_sym       (Custom symbol library, datasheet-verified pins)
  - kicad/RoboESP-S3.kicad_sch       (Root hierarchical schematic)
  - kicad/01_MCU_USB.kicad_sch       (ESP32-S3-WROOM-1, USB-C, ESD, buttons, RGB status, VBAT ADC)
  - kicad/02_Battery_Charger_BMS.kicad_sch (IP2326 2S charger, HY2120-CB BMS, AO4407A power switch)
  - kicad/03_Power_Rails.kicad_sch   (TPS54302 5.08V/3A buck, SS34 OR-ing, SY8089 3.315V/2A buck)
  - kicad/04_Motor_Drivers.kicad_sch (2x DRV8833PWP / AT8833CT quad H-bridge + bulk caps + terminals)
  - kicad/05_Sensors_IO.kicad_sch    (MPU-6050, Qwiic, HC-SR04 divider, 4x servo, 2x encoder)
  - kicad/06_LED_Matrix_Exp.kicad_sch (8x8 WS2812B-2020-V6 back matrix, SN74AHCT1G125, PCA9685, PCA9555, breakout headers)
  - kicad/RoboESP-S3.kicad_pcb       (96x66 mm 4-layer PCB floorplan w/ pads, nets & 4-layer antenna keepout)
  - manufacturing/BOM_JLCPCB.csv     (JLCPCB/LCSC BOM; only verified LCSC IDs included)
  - docs/design_data.json            (Structured spec, pinout, calculations, BOM summary)
"""

from __future__ import annotations

import csv
import json
import math
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

ROOT_DIR = Path(__file__).resolve().parent.parent
KICAD_DIR = ROOT_DIR / "kicad"
MFG_DIR = ROOT_DIR / "manufacturing"
DOCS_DIR = ROOT_DIR / "docs"

NS = uuid.UUID("a3f0c8d2-5b1e-4e92-9f7a-2c4d6e8f1033")


def det_uuid(key: str) -> str:
    return str(uuid.uuid5(NS, key))


def esc(s: str) -> str:
    return s.replace("\\", "\\\\").replace('"', '\\"')


# ---------------------------------------------------------------------------
# Symbol Definitions (pin_num, pin_name, elec_type, side: L/R/T/B)
# Every multi-pin IC pinout verified against official datasheets.
# ---------------------------------------------------------------------------

@dataclass
class PinDef:
    num: str
    name: str
    etype: str = "passive"
    side: str = "L"


@dataclass
class SymDef:
    name: str
    ref_prefix: str
    pins: List[PinDef]
    body_w: float = 15.24  # mm (multiple of 2.54)
    pin_pitch: float = 2.54
    description: str = ""
    footprint_hint: str = ""
    pin_coords: Dict[str, Tuple[float, float, float]] = field(default_factory=dict)  # num -> (x, y, angle)
    body_h: float = 0.0

    def compute_geometry(self) -> None:
        groups = {"L": [], "R": [], "T": [], "B": []}
        for p in self.pins:
            groups[p.side].append(p)
        pitch = self.pin_pitch
        max_lr = max(len(groups["L"]), len(groups["R"]), 1)
        max_tb = max(len(groups["T"]), len(groups["B"]), 0)
        min_w_tb = (max_tb + 1) * pitch if max_tb else 0
        self.body_w = max(self.body_w, math.ceil(min_w_tb / 2.54) * 2.54)
        self.body_h = max(5.08, (max_lr + 1) * pitch)
        hw = self.body_w / 2.0
        hh = self.body_h / 2.0
        # Snap half sizes to 2.54? Keep centered on 2.54 grid
        if abs((hw / 2.54) - round(hw / 2.54)) > 1e-3:
            hw = math.ceil(hw / 2.54) * 2.54
            self.body_w = hw * 2.0
        if abs((hh / 2.54) - round(hh / 2.54)) > 1e-3:
            hh = math.ceil(hh / 2.54) * 2.54
            self.body_h = hh * 2.0
        pin_len = 2.54
        self.pin_coords.clear()
        for i, p in enumerate(groups["L"]):
            y = hh - pitch * (i + 1)
            # snap y to 2.54
            y = round(y / 2.54) * 2.54
            self.pin_coords[p.num] = (-hw - pin_len, y, 0.0)
        for i, p in enumerate(groups["R"]):
            y = hh - pitch * (i + 1)
            y = round(y / 2.54) * 2.54
            self.pin_coords[p.num] = (hw + pin_len, y, 180.0)
        for i, p in enumerate(groups["T"]):
            x = -hw + pitch * (i + 1)
            x = round(x / 2.54) * 2.54
            self.pin_coords[p.num] = (x, hh + pin_len, 270.0)
        for i, p in enumerate(groups["B"]):
            x = -hw + pitch * (i + 1)
            x = round(x / 2.54) * 2.54
            self.pin_coords[p.num] = (x, -hh - pin_len, 90.0)


def make_header_sym(n: int) -> SymDef:
    s = SymDef(
        name=f"Conn_{n:02d}P",
        ref_prefix="J",
        pins=[PinDef(str(i), f"P{i}", "passive", "L") for i in range(1, n + 1)],
        body_w=7.62,
        description=f"{n}-pin connector / header",
    )
    s.compute_geometry()
    return s


def build_symbol_defs() -> Dict[str, SymDef]:
    syms: List[SymDef] = []

    syms.append(SymDef("R", "R", [PinDef("1", "1", "passive", "L"), PinDef("2", "2", "passive", "R")], body_w=5.08, description="Resistor"))
    syms.append(SymDef("C", "C", [PinDef("1", "1", "passive", "L"), PinDef("2", "2", "passive", "R")], body_w=5.08, description="Capacitor"))
    syms.append(SymDef("CP", "C", [PinDef("1", "+", "passive", "L"), PinDef("2", "-", "passive", "R")], body_w=5.08, description="Polarized capacitor"))
    syms.append(SymDef("L", "L", [PinDef("1", "1", "passive", "L"), PinDef("2", "2", "passive", "R")], body_w=5.08, description="Inductor"))
    syms.append(SymDef("D_Schottky", "D", [PinDef("1", "K", "passive", "R"), PinDef("2", "A", "passive", "L")], body_w=5.08, description="Schottky diode (SS34 SMA)"))
    syms.append(SymDef("LED", "LED", [PinDef("1", "K", "passive", "R"), PinDef("2", "A", "passive", "L")], body_w=5.08, description="LED"))
    syms.append(SymDef("SW_Push", "SW", [PinDef("1", "1", "passive", "L"), PinDef("2", "2", "passive", "R")], body_w=5.08, description="Tactile push button"))
    syms.append(SymDef("SW_SPST", "SW", [PinDef("1", "COM", "passive", "L"), PinDef("2", "NO", "passive", "R")], body_w=5.08, description="Slide switch"))
    syms.append(SymDef("JP_2P", "JP", [PinDef("1", "1", "passive", "L"), PinDef("2", "2", "passive", "R")], body_w=5.08, description="Solder jumper"))
    syms.append(SymDef("Buzzer", "BZ", [PinDef("1", "+", "passive", "L"), PinDef("2", "-", "passive", "R")], body_w=5.08, description="Passive piezo buzzer"))
    syms.append(SymDef("TP", "TP", [PinDef("1", "TP", "passive", "L")], body_w=5.08, description="Test point"))
    syms.append(SymDef("NMOS_SOT23", "Q", [
        PinDef("1", "G", "input", "L"),
        PinDef("2", "S", "passive", "R"),
        PinDef("3", "D", "passive", "R"),
    ], body_w=10.16, description="AO3400A N-CH MOSFET SOT-23 (1=G, 2=S, 3=D)"))
    syms.append(SymDef("PMOS_SOIC8", "Q", [
        PinDef("1", "S1", "passive", "L"),
        PinDef("2", "S2", "passive", "L"),
        PinDef("3", "S3", "passive", "L"),
        PinDef("4", "G", "input", "L"),
        PinDef("5", "D1", "passive", "R"),
        PinDef("6", "D2", "passive", "R"),
        PinDef("7", "D3", "passive", "R"),
        PinDef("8", "D4", "passive", "R"),
    ], body_w=10.16, description="AO4407A P-CH MOSFET SOIC-8 (1-3=S, 4=G, 5-8=D)"))

    # ESP32-S3-WROOM-1 (41 pins, verified Espressif datasheet)
    esp_left = [
        ("1", "GND", "power_in"), ("2", "3V3", "power_in"), ("3", "EN", "input"),
        ("4", "IO4", "bidirectional"), ("5", "IO5", "bidirectional"), ("6", "IO6", "bidirectional"),
        ("7", "IO7", "bidirectional"), ("8", "IO15", "bidirectional"), ("9", "IO16", "bidirectional"),
        ("10", "IO17", "bidirectional"), ("11", "IO18", "bidirectional"), ("12", "IO8", "bidirectional"),
        ("13", "IO19_DN", "bidirectional"), ("14", "IO20_DP", "bidirectional"),
        ("15", "IO3", "bidirectional"), ("16", "IO46", "bidirectional"), ("17", "IO9", "bidirectional"),
        ("18", "IO10", "bidirectional"), ("19", "IO11", "bidirectional"), ("20", "IO12", "bidirectional"),
        ("21", "IO13", "bidirectional"),
    ]
    esp_right = [
        ("41", "EPAD_GND", "power_in"), ("40", "GND", "power_in"), ("39", "IO1", "bidirectional"),
        ("38", "IO2", "bidirectional"), ("37", "TXD0_IO43", "bidirectional"), ("36", "RXD0_IO44", "bidirectional"),
        ("35", "IO42", "bidirectional"), ("34", "IO41", "bidirectional"), ("33", "IO40", "bidirectional"),
        ("32", "IO39", "bidirectional"), ("31", "IO38", "bidirectional"), ("30", "IO37_PSRAM", "bidirectional"),
        ("29", "IO36_PSRAM", "bidirectional"), ("28", "IO35_PSRAM", "bidirectional"), ("27", "IO0_BOOT", "bidirectional"),
        ("26", "IO45", "bidirectional"), ("25", "IO48", "bidirectional"), ("24", "IO47", "bidirectional"),
        ("23", "IO21", "bidirectional"), ("22", "IO14", "bidirectional"),
    ]
    syms.append(SymDef(
        "ESP32-S3-WROOM-1", "U",
        [PinDef(n, nm, t, "L") for n, nm, t in esp_left] +
        [PinDef(n, nm, t, "R") for n, nm, t in esp_right],
        body_w=25.4, description="Espressif ESP32-S3-WROOM-1 (N8R2 / N16R8)"
    ))

    # IP2326 (QFN-24 + EPAD 25, verified Injoinic datasheet)
    syms.append(SymDef(
        "IP2326", "U",
        [
            PinDef("1", "DM", "bidirectional", "L"),
            PinDef("2", "DP", "bidirectional", "L"),
            PinDef("3", "VSET", "passive", "L"),
            PinDef("4", "NTC", "input", "L"),
            PinDef("5", "BAT_STAT", "output", "L"),
            PinDef("6", "LED", "output", "L"),
            PinDef("7", "TIME_SET", "passive", "L"),
            PinDef("8", "VIN_UVSET", "passive", "L"),
            PinDef("9", "VIN_OVSET", "passive", "L"),
            PinDef("10", "CON_SEL", "input", "L"),
            PinDef("11", "ISET", "passive", "L"),
            PinDef("12", "EN", "input", "L"),
            PinDef("13", "VIN", "power_in", "R"),
            PinDef("14", "BST", "passive", "R"),
            PinDef("15", "LX1", "power_out", "R"),
            PinDef("16", "LX2", "power_out", "R"),
            PinDef("17", "LX3", "power_out", "R"),
            PinDef("18", "PGND", "power_in", "R"),
            PinDef("19", "VSYS1", "power_out", "R"),
            PinDef("20", "VSYS2", "power_out", "R"),
            PinDef("21", "VOUT1", "power_out", "R"),
            PinDef("22", "VOUT2", "power_out", "R"),
            PinDef("23", "VBATM", "input", "R"),
            PinDef("24", "VBAT_GND", "input", "R"),
            PinDef("25", "EPAD", "power_in", "R"),
        ],
        body_w=20.32, description="INJOINIC IP2326 2S/3S 15W boost charger QFN-24-EP"
    ))

    # HY2120-CB (SOT-23-6, verified HYCON datasheet)
    syms.append(SymDef(
        "HY2120-CB", "U",
        [
            PinDef("1", "OD", "output", "L"),
            PinDef("2", "OC", "output", "L"),
            PinDef("3", "CS", "input", "L"),
            PinDef("4", "VC", "input", "R"),
            PinDef("5", "VDD", "power_in", "R"),
            PinDef("6", "VSS", "power_in", "R"),
        ],
        body_w=15.24, description="HYCON HY2120-CB 2S Li-ion protection IC SOT-23-6"
    ))

    # TPS54302DDCR (SOT-23-6, verified TI datasheet)
    syms.append(SymDef(
        "TPS54302DDCR", "U",
        [
            PinDef("1", "GND", "power_in", "L"),
            PinDef("2", "SW", "power_out", "L"),
            PinDef("3", "VIN", "power_in", "L"),
            PinDef("4", "FB", "input", "R"),
            PinDef("5", "EN", "input", "R"),
            PinDef("6", "BOOT", "passive", "R"),
        ],
        body_w=15.24, description="TI TPS54302DDCR 4.5-28V 3A synchronous buck"
    ))

    # SY8089A1AAC (SOT-23-5, verified Silergy datasheet)
    syms.append(SymDef(
        "SY8089A1AAC", "U",
        [
            PinDef("1", "EN", "input", "L"),
            PinDef("2", "GND", "power_in", "L"),
            PinDef("3", "LX", "power_out", "L"),
            PinDef("4", "IN", "power_in", "R"),
            PinDef("5", "FB", "input", "R"),
        ],
        body_w=15.24, description="Silergy SY8089A1AAC 2.5-5.5V 2A synchronous buck"
    ))

    # DRV8833PWP (HTSSOP-16-EP, verified TI datasheet)
    syms.append(SymDef(
        "DRV8833PWP", "U",
        [
            PinDef("1", "nSLEEP", "input", "L"),
            PinDef("2", "AOUT1", "output", "L"),
            PinDef("3", "AISEN", "passive", "L"),
            PinDef("4", "AOUT2", "output", "L"),
            PinDef("5", "BOUT2", "output", "L"),
            PinDef("6", "BISEN", "passive", "L"),
            PinDef("7", "BOUT1", "output", "L"),
            PinDef("8", "nFAULT", "open_collector", "L"),
            PinDef("16", "AIN1", "input", "R"),
            PinDef("15", "AIN2", "input", "R"),
            PinDef("14", "VINT", "passive", "R"),
            PinDef("13", "GND", "power_in", "R"),
            PinDef("12", "VM", "power_in", "R"),
            PinDef("11", "VCP", "passive", "R"),
            PinDef("10", "BIN2", "input", "R"),
            PinDef("9", "BIN1", "input", "R"),
            PinDef("17", "EPAD", "power_in", "R"),
        ],
        body_w=20.32, description="TI DRV8833PWP / AT8833CT Dual H-Bridge 2.7-10.8V 1.5A RMS"
    ))

    # MPU-6050 (QFN-24, verified InvenSense datasheet; EPAD intentionally unsoldered!)
    mpu_left = [
        ("1", "CLKIN", "input"), ("2", "NC", "no_connect"), ("3", "NC", "no_connect"),
        ("4", "NC", "no_connect"), ("5", "NC", "no_connect"), ("6", "AUX_DA", "bidirectional"),
        ("7", "AUX_CL", "output"), ("8", "VLOGIC", "power_in"), ("9", "AD0", "input"),
        ("10", "REGOUT", "passive"), ("11", "FSYNC", "input"), ("12", "INT", "output"),
    ]
    mpu_right = [
        ("24", "SDA", "bidirectional"), ("23", "SCL", "input"), ("22", "RESV", "no_connect"),
        ("21", "RESV", "no_connect"), ("20", "CPOUT", "passive"), ("19", "RESV", "no_connect"),
        ("18", "GND", "power_in"), ("17", "NC", "no_connect"), ("16", "NC", "no_connect"),
        ("15", "NC", "no_connect"), ("14", "NC", "no_connect"), ("13", "VDD", "power_in"),
    ]
    syms.append(SymDef(
        "MPU-6050", "U",
        [PinDef(n, nm, t, "L") for n, nm, t in mpu_left] +
        [PinDef(n, nm, t, "R") for n, nm, t in mpu_right],
        body_w=20.32, description="TDK InvenSense MPU-6050 6-axis IMU QFN-24"
    ))

    # USBLC6-2SC6 (SOT-23-6, verified ST datasheet)
    syms.append(SymDef(
        "USBLC6-2SC6", "U",
        [
            PinDef("1", "IO1_IN", "passive", "L"),
            PinDef("2", "GND", "power_in", "L"),
            PinDef("3", "IO2_IN", "passive", "L"),
            PinDef("6", "IO1_OUT", "passive", "R"),
            PinDef("5", "VBUS", "power_in", "R"),
            PinDef("4", "IO2_OUT", "passive", "R"),
        ],
        body_w=15.24, description="ST USBLC6-2SC6 USB 2.0 ESD array SOT-23-6"
    ))

    # TYPE-C-31-M-12 (16-pin USB-C receptacle, verified)
    syms.append(SymDef(
        "TYPE-C-31-M-12", "J",
        [
            PinDef("A1B12", "GND1", "passive", "L"),
            PinDef("B1A12", "GND2", "passive", "L"),
            PinDef("A4B9", "VBUS1", "passive", "L"),
            PinDef("B4A9", "VBUS2", "passive", "L"),
            PinDef("A5", "CC1", "bidirectional", "L"),
            PinDef("B5", "CC2", "bidirectional", "L"),
            PinDef("S1", "SH1", "passive", "L"),
            PinDef("S2", "SH2", "passive", "L"),
            PinDef("A6", "DP1", "bidirectional", "R"),
            PinDef("B6", "DP2", "bidirectional", "R"),
            PinDef("A7", "DN1", "bidirectional", "R"),
            PinDef("B7", "DN2", "bidirectional", "R"),
            PinDef("A8", "SBU1", "bidirectional", "R"),
            PinDef("B8", "SBU2", "bidirectional", "R"),
            PinDef("S3", "SH3", "passive", "R"),
            PinDef("S4", "SH4", "passive", "R"),
        ],
        body_w=17.78, description="16-pin USB-C receptacle (USB 2.0)"
    ))

    # WS2812B-2020 (verified C965555 / C52917434: 1=DO, 2=GND, 3=DI, 4=VDD)
    syms.append(SymDef(
        "WS2812B-2020", "D",
        [
            PinDef("3", "DI", "input", "L"),
            PinDef("2", "GND", "power_in", "L"),
            PinDef("4", "VDD", "power_in", "R"),
            PinDef("1", "DO", "output", "R"),
        ],
        body_w=15.24, description="Worldsemi WS2812B-2020 / V6 RGB LED (1=DO,2=GND,3=DI,4=VDD)"
    ))

    # PCA9685PW,118 (TSSOP-28, verified NXP datasheet / LCSC C2678753)
    pca9685_left = [
        ("1", "A0", "input"), ("2", "A1", "input"), ("3", "A2", "input"),
        ("4", "A3", "input"), ("5", "A4", "input"), ("24", "A5", "input"),
        ("23", "nOE", "input"), ("25", "EXTCLK", "input"), ("26", "SCL", "input"),
        ("27", "SDA", "bidirectional"), ("28", "VDD", "power_in"), ("14", "VSS", "power_in"),
    ]
    pca9685_right = [(str(6 + i), f"LED{i}", "output") for i in range(8)] + [
        (str(15 + i), f"LED{8 + i}", "output") for i in range(8)
    ]
    syms.append(SymDef(
        "PCA9685PW", "U",
        [PinDef(n, nm, t, "L") for n, nm, t in pca9685_left] +
        [PinDef(n, nm, t, "R") for n, nm, t in pca9685_right],
        body_w=20.32, description="NXP PCA9685PW,118 16-ch 12-bit I2C PWM/Servo driver TSSOP-28"
    ))

    # PCA9555PW,118 (TSSOP-24, verified NXP Rev.10 datasheet / LCSC C128392)
    pca9555_left = [
        ("1", "nINT", "open_collector"), ("2", "A1", "input"), ("3", "A2", "input"),
        ("21", "A0", "input"), ("22", "SCL", "input"), ("23", "SDA", "bidirectional"),
        ("24", "VDD", "power_in"), ("12", "VSS", "power_in"),
    ]
    pca9555_right = [(str(4 + i), f"IO0_{i}", "bidirectional") for i in range(8)] + [
        (str(13 + i), f"IO1_{i}", "bidirectional") for i in range(8)
    ]
    syms.append(SymDef(
        "PCA9555PW", "U",
        [PinDef(n, nm, t, "L") for n, nm, t in pca9555_left] +
        [PinDef(n, nm, t, "R") for n, nm, t in pca9555_right],
        body_w=20.32, description="NXP PCA9555PW,118 16-bit I2C GPIO expander w/ interrupt TSSOP-24"
    ))

    # SN74AHCT1G125DBVR (SOT-23-5, verified TI datasheet / LCSC C7484)
    syms.append(SymDef(
        "SN74AHCT1G125", "U",
        [
            PinDef("1", "nOE", "input", "L"),
            PinDef("2", "A", "input", "L"),
            PinDef("3", "GND", "power_in", "L"),
            PinDef("4", "Y", "output", "R"),
            PinDef("5", "VCC", "power_in", "R"),
        ],
        body_w=15.24, description="TI SN74AHCT1G125DBVR 3.3V->5V single buffer SOT-23-5"
    ))

    # Push-Push microSD Card Slot (TF-01A / DM3AT-SF-PEJM5, SPI mode, LCSC C91145)
    syms.append(SymDef(
        "MicroSD_SPI", "J",
        [
            PinDef("1", "DAT2", "bidirectional", "L"),
            PinDef("2", "CS_DAT3", "input", "L"),
            PinDef("3", "MOSI_CMD", "input", "L"),
            PinDef("4", "VDD", "power_in", "L"),
            PinDef("5", "SCK_CLK", "input", "L"),
            PinDef("6", "VSS", "power_in", "R"),
            PinDef("7", "MISO_DAT0", "output", "R"),
            PinDef("8", "DAT1", "bidirectional", "R"),
            PinDef("9", "CD_SW", "output", "R"),
            PinDef("10", "SHIELD", "power_in", "R"),
        ],
        body_w=17.78, description="Push-push microSD card slot (TF-01A, LCSC C91145) SPI mode"
    ))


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


    # --- v5.0 Pi-Hybrid Symbols ---
    syms.append(SymDef(
        "TPS54531", "U",
        [
            PinDef("1", "BOOT", "passive", "R"),
            PinDef("2", "VIN", "power_in", "L"),
            PinDef("3", "EN", "input", "L"),
            PinDef("4", "SS", "passive", "L"),
            PinDef("5", "VSENSE", "input", "R"),
            PinDef("6", "COMP", "passive", "R"),
            PinDef("7", "GND", "power_in", "L"),
            PinDef("8", "PH", "power_out", "R"),
            PinDef("9", "EPAD", "power_in", "R"),
        ],
        body_w=17.78, description="TI TPS54531DDAR 3.5-28V 5A Buck Regulator SOIC-8-EP (Pi 4/5 5.08V rail)"
    ))

    for n in (2, 3, 4, 5, 14, 16, 20, 40):
        syms.append(make_header_sym(n))

    sym_map: Dict[str, SymDef] = {}
    for s in syms:
        s.compute_geometry()
        sym_map[s.name] = s
    return sym_map


def render_symbol_sexp(sym: SymDef, lib_prefix: str = "") -> str:
    full_name = f"{lib_prefix}{sym.name}"
    hw = sym.body_w / 2.0
    hh = sym.body_h / 2.0
    lines = [
        f'(symbol "{esc(full_name)}" (pin_names (offset 1.016)) (exclude_from_sim no) (in_bom yes) (on_board yes)',
        f'  (property "Reference" "{sym.ref_prefix}" (at {-hw:.2f} {hh + 1.27:.2f} 0) (effects (font (size 1.27 1.27))))',
        f'  (property "Value" "{esc(sym.name)}" (at 0 {-hh - 1.524:.2f} 0) (effects (font (size 1.27 1.27))))',
        f'  (property "Footprint" "{esc(sym.footprint_hint)}" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))',
        f'  (property "Datasheet" "~" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))',
        f'  (property "Description" "{esc(sym.description)}" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))',
        f'  (symbol "{esc(sym.name)}_0_1"',
        f'    (rectangle (start {-hw:.2f} {hh:.2f}) (end {hw:.2f} {-hh:.2f})',
        '      (stroke (width 0.254) (type default))',
        '      (fill (type background))',
        '    )',
        '  )',
        f'  (symbol "{esc(sym.name)}_1_1"',
    ]
    for p in sym.pins:
        px, py, ang = sym.pin_coords[p.num]
        lines.append(
            f'    (pin {p.etype} line (at {px:.2f} {py:.2f} {ang:.0f}) (length 2.54)'
            f' (name "{esc(p.name)}" (effects (font (size 1.016 1.016))))'
            f' (number "{esc(p.num)}" (effects (font (size 1.016 1.016)))))'
        )
    lines.append('  )')
    lines.append(')')
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Component Instance & Netlist Definition (Single Source of Truth)
# ---------------------------------------------------------------------------

@dataclass
class Component:
    ref: str
    sym_name: str
    value: str
    footprint: str
    sheet: str
    nets: Dict[str, str]  # pin_num -> net_name ("NC" for no-connect)
    lcsc: str = ""
    populate: str = "Yes"
    group: str = ""
    notes: str = ""
    pcb_x: float = 140.0
    pcb_y: float = 97.5
    pcb_rot: float = 0.0
    pkg_type: str = ""  # footprint generator key
    unit_cost_usd_est: float = 0.0
    layer: str = "F.Cu"


def build_components() -> List[Component]:
    c: List[Component] = []
    # Origin of PCB is (100, 70) -> (196, 136) => 96 x 66 mm 4-layer
    # Top edge y=70 (ESP32 antenna overhangs past y=70!), bottom edge y=136
    # Left edge x=100 (USB-C & battery), right edge x=196 (Motor screw terminals)
    # Back side (B.Cu) hosts 8x8 WS2812B-2020-V6 RGB LED matrix inside [125.0..165.5, 82.0..120.0]

    # ---- Sheet 01: MCU & USB ----
    c.append(Component(
        ref="U1", sym_name="ESP32-S3-WROOM-1", value="ESP32-S3-WROOM-1-N16R8",
        footprint="RF_Module:ESP32-S3-WROOM-1", sheet="01_MCU_USB",
        lcsc="C2913202", group="MCU & Radio",
        notes="Upgraded to 16MB Flash + 8MB Octal PSRAM (future-proof). IO35-37 & IO45-46 strictly NC.",
        pcb_x=148.0, pcb_y=79.5, pcb_rot=0.0, pkg_type="wroom1",
        unit_cost_usd_est=4.85,
        nets={
            "1": "GND", "2": "+3V3", "3": "CHIP_EN",
            "4": "S3_TX_TO_PI", "5": "PI_TX_TO_S3", "6": "PI_SHUTDOWN", "7": "PI_ALIVE",
            "8": "I2S_DOUT", "9": "I2S_DIN", "10": "CAN_TX", "11": "CAN_RX",
            "12": "I2C_SDA", "13": "USB_DN_MCU", "14": "USB_DP_MCU",
            "15": "I2S_LRC", "16": "NC", "17": "I2C_SCL",
            "18": "ENC1_A", "19": "ENC1_B", "20": "ENC2_A", "21": "ENC2_B",
            "22": "IR_RX", "23": "I2S_BCLK", "24": "US_ECHO", "25": "US_TRIG",
            "26": "NC", "27": "BOOT_BTN", "28": "NC", "29": "NC", "30": "NC",
            "31": "RGB_DIN_RAW", "32": "SD_CS", "33": "SD_MOSI", "34": "SD_SCK", "35": "SD_MISO",
            "36": "UART0_RX", "37": "UART0_TX", "38": "IR_TX", "39": "VBAT_ADC",
            "40": "GND", "41": "GND",
        },
    ))
    c.append(Component(
        ref="J1", sym_name="TYPE-C-31-M-12", value="TYPE-C-31-M-12",
        footprint="Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12", sheet="01_MCU_USB",
        lcsc="C165948", group="USB-C",
        notes="16-pin USB 2.0 receptacle with 5.1k CC pull-downs (5V only).",
        pcb_x=104.2, pcb_y=86.5, pcb_rot=90.0, pkg_type="usbc16",
        unit_cost_usd_est=0.14,
        nets={
            "A1B12": "GND", "B1A12": "GND", "A4B9": "VBUS", "B4A9": "VBUS",
            "A5": "USB_CC1", "B5": "USB_CC2",
            "A6": "USB_DP_RAW", "B6": "USB_DP_RAW", "A7": "USB_DN_RAW", "B7": "USB_DN_RAW",
            "A8": "NC", "B8": "NC", "S1": "GND", "S2": "GND", "S3": "GND", "S4": "GND",
        },
    ))
    c.append(Component(
        ref="U9", sym_name="USBLC6-2SC6", value="USBLC6-2SC6",
        footprint="Package_TO_SOT_SMD:SOT-23-6", sheet="01_MCU_USB",
        lcsc="C7519", group="USB-C",
        notes="USB 2.0 ESD protection array placed directly behind J1.",
        pcb_x=113.0, pcb_y=86.5, pcb_rot=0.0, pkg_type="sot23_6",
        unit_cost_usd_est=0.06,
        nets={"1": "USB_DP_RAW", "2": "GND", "3": "USB_DN_RAW", "4": "USB_DN_ESD", "5": "VBUS", "6": "USB_DP_ESD"},
    ))
    c.append(Component(ref="SW1", sym_name="SW_Push", value="RST_BTN", footprint="Button_Switch_SMD:SW_SPST_TL3342", sheet="01_MCU_USB", group="UI", notes="Tactile reset switch", pcb_x=127.5, pcb_y=75.5, pkg_type="sw_tact", unit_cost_usd_est=0.04, nets={"1": "CHIP_EN", "2": "GND"}))
    c.append(Component(ref="SW2", sym_name="SW_Push", value="BOOT_BTN", footprint="Button_Switch_SMD:SW_SPST_TL3342", sheet="01_MCU_USB", group="UI", notes="Boot / user button (GPIO0)", pcb_x=127.5, pcb_y=81.5, pkg_type="sw_tact", unit_cost_usd_est=0.04, nets={"1": "BOOT_BTN", "2": "GND"}))
    c.append(Component(ref="D3", sym_name="WS2812B-2020", value="WS2812B-2020-V6", footprint="LED_SMD:LED_WS2812B-2020_PLCC4_2.0x2.0mm", sheet="01_MCU_USB", lcsc="C52917434", group="UI", notes="Status RGB pixel (1=DO, 2=GND, 3=DI, 4=VDD); runs on V_LOGIC_5V for USB-only debug.", pcb_x=162.5, pcb_y=75.5, pkg_type="ws2812_2020", unit_cost_usd_est=0.053, nets={"1": "RGB_DO", "2": "GND", "3": "RGB_DIN", "4": "V_LOGIC_5V"}))
    c.append(Component(ref="J2", sym_name="Conn_04P", value="UART0_DBG", footprint="Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical", sheet="01_MCU_USB", group="Connectors", notes="1=GND, 2=+3V3, 3=TX0(IO43), 4=RX0(IO44)", pcb_x=165.0, pcb_y=80.0, pcb_rot=90.0, pkg_type="hdr1x4_254", unit_cost_usd_est=0.04, nets={"1": "GND", "2": "+3V3", "3": "UART0_TX", "4": "UART0_RX"}))

    # Sheet 01 passives (BZ1, Q5, D4, R7, R8 removed in v2.0 -> IO21 drives back LED matrix)
    s01_passives = [
        ("C1", "C", "22uF_10V", "Capacitor_SMD:C_0805_2012Metric", {"1": "+3V3", "2": "GND"}, 134.5, 76.5, "c0805", "ESP32 3V3 bulk cap"),
        ("C2", "C", "100nF_25V", "Capacitor_SMD:C_0603_1608Metric", {"1": "+3V3", "2": "GND"}, 134.5, 79.0, "c0603", "ESP32 3V3 decoupling"),
        ("C3", "C", "1uF_16V", "Capacitor_SMD:C_0603_1608Metric", {"1": "CHIP_EN", "2": "GND"}, 132.0, 74.5, "c0603", "EN RC delay cap"),
        ("C4", "C", "100nF_25V", "Capacitor_SMD:C_0603_1608Metric", {"1": "VBAT_ADC", "2": "GND"}, 157.0, 96.5, "c0603", "ADC1 filter cap"),
        ("C5", "C", "100nF_25V", "Capacitor_SMD:C_0603_1608Metric", {"1": "V_LOGIC_5V", "2": "GND"}, 162.5, 78.0, "c0603", "WS2812B bypass"),
        ("C6", "C", "10uF_16V", "Capacitor_SMD:C_0805_2012Metric", {"1": "VBUS", "2": "GND"}, 112.0, 81.5, "c0805", "VBUS bulk cap"),
        ("R1", "R", "10k_1%", "Resistor_SMD:R_0603_1608Metric", {"1": "+3V3", "2": "CHIP_EN"}, 132.0, 76.5, "r0603", "EN pull-up"),
        ("R2", "R", "22R_1%", "Resistor_SMD:R_0603_1608Metric", {"1": "USB_DN_ESD", "2": "USB_DN_MCU"}, 117.5, 87.5, "r0603", "USB D- series damping"),
        ("R3", "R", "22R_1%", "Resistor_SMD:R_0603_1608Metric", {"1": "USB_DP_ESD", "2": "USB_DP_MCU"}, 117.5, 85.2, "r0603", "USB D+ series damping"),
        ("R4", "R", "100k_1%", "Resistor_SMD:R_0603_1608Metric", {"1": "VMOT", "2": "VBAT_ADC"}, 153.0, 96.5, "r0603", "VBAT divider top (ratio 0.248)"),
        ("R5", "R", "33k_1%", "Resistor_SMD:R_0603_1608Metric", {"1": "VBAT_ADC", "2": "GND"}, 155.0, 96.5, "r0603", "VBAT divider bottom (2.08V @ 8.4V)"),
        ("R6", "R", "330R_1%", "Resistor_SMD:R_0603_1608Metric", {"1": "RGB_DIN_RAW", "2": "RGB_DIN"}, 159.5, 75.5, "r0603", "WS2812B data protection"),
        ("R9", "R", "5.1k_1%", "Resistor_SMD:R_0603_1608Metric", {"1": "USB_CC1", "2": "GND"}, 111.0, 90.0, "r0603", "USB-C CC1 pull-down (5V)"),
        ("R10", "R", "5.1k_1%", "Resistor_SMD:R_0603_1608Metric", {"1": "USB_CC2", "2": "GND"}, 113.5, 90.0, "r0603", "USB-C CC2 pull-down (5V)"),
    ]
    for ref, sym, val, fp, nets, px, py, pt, note in s01_passives:
        c.append(Component(ref=ref, sym_name=sym, value=val, footprint=fp, sheet="01_MCU_USB", group="Passives (0603/0805)", notes=note, pcb_x=px, pcb_y=py, pkg_type=pt, nets=nets, unit_cost_usd_est=0.005))

    # ---- Sheet 02: 2S Battery, Charger (IP2326) & BMS (HY2120-CB) ----
    c.append(Component(
        ref="J3", sym_name="Conn_03P", value="BAT_2S_JST_XH",
        footprint="Connector_JST:JST_XH_B3B-XH-A_1x03_P2.50mm_Vertical", sheet="02_Battery_Charger_BMS",
        group="Connectors", notes="2S LiPo/18650 balance pack: 1=B-, 2=BM (3.7V midpoint), 3=B+ (7.4V)",
        pcb_x=106.0, pcb_y=115.0, pkg_type="jst_xh_3", unit_cost_usd_est=0.08,
        nets={"1": "B_NEG", "2": "B_MID", "3": "B_POS"},
    ))
    c.append(Component(
        ref="U2", sym_name="IP2326", value="IP2326",
        footprint="Package_DFN_QFN:QFN-24-1EP_4x4mm_P0.5mm_EP2.5x2.5mm", sheet="02_Battery_Charger_BMS",
        lcsc="C2832094", group="2S Charger",
        notes="15W 2S boost charger w/ balancing. DM/DP LEFT NC so USB-C stays strictly 5V (never negotiates 7-9V QC!).",
        pcb_x=110.5, pcb_y=96.5, pkg_type="qfn24_4x4", unit_cost_usd_est=0.45,
        nets={
            "1": "NC", "2": "NC", "3": "NC", "4": "CHG_NTC", "5": "CHG_BATSTAT", "6": "CHG_LED",
            "7": "NC", "8": "NC", "9": "NC", "10": "NC", "11": "CHG_ISET", "12": "CHG_EN",
            "13": "VBUS", "14": "CHG_BST", "15": "CHG_LX", "16": "CHG_LX", "17": "CHG_LX",
            "18": "GND", "19": "CHG_VSYS", "20": "CHG_VSYS", "21": "B_POS", "22": "B_POS",
            "23": "CHG_VBATM", "24": "CHG_VBATGND", "25": "GND",
        },
    ))
    c.append(Component(
        ref="L1", sym_name="L", value="2.2uH_4.5A",
        footprint="Inductor_SMD:L_6.3x6.3_H3", sheet="02_Battery_Charger_BMS",
        group="2S Charger", notes="Shielded boost inductor, Isat >= 4.5A, DCR < 40 mOhm (e.g., SWPA6045S2R2MT).",
        pcb_x=105.0, pcb_y=102.5, pkg_type="ind_6x6", unit_cost_usd_est=0.12,
        nets={"1": "VBUS", "2": "CHG_LX"},
    ))
    c.append(Component(ref="LED1", sym_name="LED", value="CHG_LED_Amber", footprint="LED_SMD:LED_0603_1608Metric", sheet="02_Battery_Charger_BMS", group="UI", notes="VERIFY polarity on IP2326 v1.0 PDF Fig.1 (open-drain sink from VBUS vs push-pull to GND) before fab.", pcb_x=103.5, pcb_y=92.0, pkg_type="c0603", unit_cost_usd_est=0.01, nets={"1": "CHG_LED", "2": "CHG_LED_A"}))
    c.append(Component(ref="TP1", sym_name="TP", value="TP_BATSTAT", footprint="TestPoint:TestPoint_Pad_D1.0mm", sheet="02_Battery_Charger_BMS", group="Test Points", notes="IP2326 BAT_STAT pin", pcb_x=115.0, pcb_y=93.0, pkg_type="tp", nets={"1": "CHG_BATSTAT"}))
    c.append(Component(
        ref="U3", sym_name="HY2120-CB", value="HY2120-CB",
        footprint="Package_TO_SOT_SMD:SOT-23-6", sheet="02_Battery_Charger_BMS",
        lcsc="C116509", group="2S BMS",
        notes="OV 4.28V, UV 2.90V, DOC 200mV, SC 1.0V (internal delays).",
        pcb_x=114.5, pcb_y=111.5, pkg_type="sot23_6", unit_cost_usd_est=0.25,
        nets={"1": "BMS_OD", "2": "BMS_OC", "3": "BMS_CS", "4": "BMS_VC", "5": "BMS_VDD", "6": "B_NEG"},
    ))
    # 2P+2P back-to-back N-MOSFET BMS switch (~7.7A OC trip, ultra-low drop)
    c.append(Component(ref="Q1", sym_name="NMOS_SOT23", value="AO3400A", footprint="Package_TO_SOT_SMD:SOT-23", sheet="02_Battery_Charger_BMS", lcsc="C20917", group="2S BMS", notes="BMS Discharge FET 1/2 (parallel)", pcb_x=113.0, pcb_y=116.5, pkg_type="sot23", unit_cost_usd_est=0.02, nets={"1": "BMS_OD", "2": "B_NEG", "3": "BMS_COM_D"}))
    c.append(Component(ref="Q2", sym_name="NMOS_SOT23", value="AO3400A", footprint="Package_TO_SOT_SMD:SOT-23", sheet="02_Battery_Charger_BMS", lcsc="C20917", group="2S BMS", notes="BMS Discharge FET 2/2 (parallel)", pcb_x=116.5, pcb_y=116.5, pkg_type="sot23", unit_cost_usd_est=0.02, nets={"1": "BMS_OD", "2": "B_NEG", "3": "BMS_COM_D"}))
    c.append(Component(ref="Q3", sym_name="NMOS_SOT23", value="AO3400A", footprint="Package_TO_SOT_SMD:SOT-23", sheet="02_Battery_Charger_BMS", lcsc="C20917", group="2S BMS", notes="BMS Charge FET 1/2 (parallel)", pcb_x=113.0, pcb_y=120.0, pkg_type="sot23", unit_cost_usd_est=0.02, nets={"1": "BMS_OC", "2": "GND", "3": "BMS_COM_D"}))
    c.append(Component(ref="Q4", sym_name="NMOS_SOT23", value="AO3400A", footprint="Package_TO_SOT_SMD:SOT-23", sheet="02_Battery_Charger_BMS", lcsc="C20917", group="2S BMS", notes="BMS Charge FET 2/2 (parallel)", pcb_x=116.5, pcb_y=120.0, pkg_type="sot23", unit_cost_usd_est=0.02, nets={"1": "BMS_OC", "2": "GND", "3": "BMS_COM_D"}))

    # High-side P-MOSFET load switch (tiny slide switch carries only ~84 uA!)
    c.append(Component(
        ref="Q6", sym_name="PMOS_SOIC8", value="AO4407A",
        footprint="Package_SO:SOIC-8_3.9x4.9mm_P1.27mm", sheet="02_Battery_Charger_BMS",
        lcsc="C16072", group="Power Switch",
        notes="High-side 30V 12A P-MOSFET load switch; feeds VMOT safely w/o heating slide switch.",
        pcb_x=124.5, pcb_y=115.5, pkg_type="soic8", unit_cost_usd_est=0.12,
        nets={"1": "B_POS", "2": "B_POS", "3": "B_POS", "4": "PWR_GATE", "5": "VMOT_RAW", "6": "VMOT_RAW", "7": "VMOT_RAW", "8": "VMOT_RAW"},
    ))
    c.append(Component(ref="SW3", sym_name="SW_SPST", value="ON_OFF_SW", footprint="Button_Switch_SMD:SW_SPDT_CK_JS102011SAQN", sheet="02_Battery_Charger_BMS", group="Power Switch", notes="Tiny SMD slide switch controlling Q6 gate (only 84uA). OFF = safe USB charging.", pcb_x=104.5, pcb_y=121.0, pkg_type="sw_slide", unit_cost_usd_est=0.08, nets={"1": "PWR_SW_NODE", "2": "GND"}))
    c.append(Component(ref="JP2", sym_name="JP_2P", value="EXT_PWR_SW", footprint="Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical", sheet="02_Battery_Charger_BMS", populate="DNP", group="Power Switch", notes="Optional chassis power switch in parallel w/ SW3.", pcb_x=108.5, pcb_y=121.5, pkg_type="hdr1x2_254", nets={"1": "PWR_SW_NODE", "2": "GND"}))

    s02_passives = [
        ("C7", "C", "10uF_16V", "Capacitor_SMD:C_0805_2012Metric", {"1": "VBUS", "2": "GND"}, 114.5, 96.5, "c0805", "IP2326 VIN bulk"),
        ("C8", "C", "100nF_25V", "Capacitor_SMD:C_0603_1608Metric", {"1": "VBUS", "2": "GND"}, 114.5, 98.8, "c0603", "IP2326 VIN decoupling"),
        ("C9", "C", "100nF_25V", "Capacitor_SMD:C_0603_1608Metric", {"1": "CHG_BST", "2": "CHG_LX"}, 110.5, 100.5, "c0603", "IP2326 BST cap"),
        ("C10", "C", "22uF_16V", "Capacitor_SMD:C_0805_2012Metric", {"1": "CHG_VSYS", "2": "GND"}, 111.0, 103.0, "c0805", "IP2326 VSYS ceramic 1"),
        ("C11", "C", "22uF_16V", "Capacitor_SMD:C_0805_2012Metric", {"1": "CHG_VSYS", "2": "GND"}, 113.5, 103.0, "c0805", "IP2326 VSYS ceramic 2"),
        ("C12", "C", "10uF_16V", "Capacitor_SMD:C_0805_2012Metric", {"1": "B_POS", "2": "GND"}, 116.0, 103.0, "c0805", "IP2326 VOUT cap"),
        ("C13", "C", "100nF_25V", "Capacitor_SMD:C_0603_1608Metric", {"1": "BMS_VDD", "2": "B_NEG"}, 118.0, 110.0, "c0603", "HY2120 VDD filter"),
        ("C14", "C", "100nF_25V", "Capacitor_SMD:C_0603_1608Metric", {"1": "BMS_VC", "2": "B_NEG"}, 118.0, 112.0, "c0603", "HY2120 VC filter"),
        ("R11", "R", "51k_1%", "Resistor_SMD:R_0603_1608Metric", {"1": "CHG_NTC", "2": "GND"}, 106.5, 95.5, "r0603", "Disables NTC fault (swap w/ 82k + 100k B4100 NTC if desired)"),
        ("R12", "R", "1k_1%", "Resistor_SMD:R_0603_1608Metric", {"1": "VBUS", "2": "CHG_LED_A"}, 105.5, 92.0, "r0603", "Charge LED current limit"),
        ("R13", "R", "100k_1%", "Resistor_SMD:R_0603_1608Metric", {"1": "CHG_ISET", "2": "GND"}, 106.5, 97.5, "r0603", "ICHG = 90000/100k = 0.90A"),
        ("R14", "R", "10k_1%", "Resistor_SMD:R_0603_1608Metric", {"1": "VBUS", "2": "CHG_EN"}, 106.5, 93.5, "r0603", "Enables IP2326 when USB-C plugged in"),
        ("R15", "R", "100R_1%", "Resistor_SMD:R_0603_1608Metric", {"1": "CHG_VBATM", "2": "B_MID"}, 115.0, 106.0, "r0603", "2S cell balance resistor (Rcb >= 100R)"),
        ("R16", "R", "100R_1%", "Resistor_SMD:R_0603_1608Metric", {"1": "CHG_VBATGND", "2": "B_NEG"}, 115.0, 108.0, "r0603", "Kelvin battery-neg sense (prevents sneak current)"),
        ("R17", "R", "330R_1%", "Resistor_SMD:R_0603_1608Metric", {"1": "B_POS", "2": "BMS_VDD"}, 120.5, 110.0, "r0603", "HY2120 VDD ESD/filter R1"),
        ("R18", "R", "330R_1%", "Resistor_SMD:R_0603_1608Metric", {"1": "B_MID", "2": "BMS_VC"}, 120.5, 112.0, "r0603", "HY2120 VC ESD/filter R2"),
        ("R19", "R", "2k_1%", "Resistor_SMD:R_0603_1608Metric", {"1": "BMS_CS", "2": "GND"}, 111.5, 111.5, "r0603", "HY2120 CS sense R3"),
        ("R20", "R", "100k_1%", "Resistor_SMD:R_0603_1608Metric", {"1": "B_POS", "2": "PWR_GATE"}, 124.5, 111.5, "r0603", "Q6 gate pull-up (default OFF)"),
        ("R38", "R", "10k_1%", "Resistor_SMD:R_0603_1608Metric", {"1": "PWR_GATE", "2": "PWR_SW_NODE"}, 121.5, 118.5, "r0603", "Q6 gate pull-down via SW3"),
    ]
    for ref, sym, val, fp, nets, px, py, pt, note in s02_passives:
        c.append(Component(ref=ref, sym_name=sym, value=val, footprint=fp, sheet="02_Battery_Charger_BMS", group="Passives (0603/0805)", notes=note, pcb_x=px, pcb_y=py, pkg_type=pt, nets=nets, unit_cost_usd_est=0.005))

    # ---- Sheet 03: Power Rails (TPS54302 5.08V + Diode-OR + SY8089 3.315V) ----
    c.append(Component(
        ref="U4", sym_name="TPS54302DDCR", value="TPS54302DDCR",
        footprint="Package_TO_SOT_SMD:SOT-23-6", sheet="03_Power_Rails",
        lcsc="C311983", group="Power Regulation",
        notes="4.5-28V -> 5.08V 3A sync buck (400kHz). EN UVLO = 6.74V on / 5.83V off (TI EVM).",
        pcb_x=131.5, pcb_y=112.0, pkg_type="sot23_6", unit_cost_usd_est=0.25,
        nets={"1": "GND", "2": "BUCK5_SW", "3": "VMOT", "4": "BUCK5_FB", "5": "BUCK5_EN", "6": "BUCK5_BOOT"},
    ))
    c.append(Component(ref="L2", sym_name="L", value="10uH_4A", footprint="Inductor_SMD:L_6.3x6.3_H3", sheet="03_Power_Rails", group="Power Regulation", notes="Shielded buck inductor, Isat >= 4A (TPS54302).", pcb_x=137.0, pcb_y=112.0, pkg_type="ind_6x6", unit_cost_usd_est=0.14, nets={"1": "BUCK5_SW", "2": "+5V_BUCK"}))
    c.append(Component(ref="D1", sym_name="D_Schottky", value="SS34", footprint="Diode_SMD:D_SMA", sheet="03_Power_Rails", lcsc="C8678", group="Power Regulation", notes="Diode-OR USB VBUS -> V_LOGIC_5V (safe flashing w/o battery)", pcb_x=125.0, pcb_y=102.0, pkg_type="sma", unit_cost_usd_est=0.03, nets={"1": "V_LOGIC_5V", "2": "VBUS"}))
    c.append(Component(ref="D2", sym_name="D_Schottky", value="SS34", footprint="Diode_SMD:D_SMA", sheet="03_Power_Rails", lcsc="C8678", group="Power Regulation", notes="Diode-OR +5V_BUCK -> V_LOGIC_5V", pcb_x=130.0, pcb_y=102.0, pkg_type="sma", unit_cost_usd_est=0.03, nets={"1": "V_LOGIC_5V", "2": "+5V_BUCK"}))
    c.append(Component(
        ref="U5", sym_name="SY8089A1AAC", value="SY8089A1AAC",
        footprint="Package_TO_SOT_SMD:SOT-23-5", sheet="03_Power_Rails",
        lcsc="C479074", group="Power Regulation",
        notes="2.5-5.5V -> 3.315V 2A sync buck (1.5MHz). Keep VIN <= 5.5V!",
        pcb_x=136.5, pcb_y=101.0, pkg_type="sot23_5", unit_cost_usd_est=0.10,
        nets={"1": "V_LOGIC_5V", "2": "GND", "3": "BUCK3_LX", "4": "V_LOGIC_5V", "5": "BUCK3_FB"},
    ))
    c.append(Component(ref="L3", sym_name="L", value="2.2uH_2.5A", footprint="Inductor_SMD:L_4x4", sheet="03_Power_Rails", group="Power Regulation", notes="Shielded buck inductor, Isat >= 2.5A (SY8089).", pcb_x=141.5, pcb_y=101.0, pkg_type="ind_4x4", unit_cost_usd_est=0.08, nets={"1": "BUCK3_LX", "2": "+3V3"}))
    c.append(Component(ref="LED2", sym_name="LED", value="PWR_LED_Green", footprint="LED_SMD:LED_0603_1608Metric", sheet="03_Power_Rails", group="UI", notes="3.3V power indicator (cut JP1 for sleep current tests).", pcb_x=143.5, pcb_y=97.0, pkg_type="c0603", unit_cost_usd_est=0.01, nets={"1": "PWR_LED_K", "2": "+3V3"}))
    c.append(Component(ref="JP1", sym_name="JP_2P", value="PWR_LED_EN", footprint="Jumper:SolderJumper-2_P1.3mm_Open_Pad1.0x1.5mm", sheet="03_Power_Rails", group="UI", notes="Bridge closed by default; cut to disable LED2.", pcb_x=141.0, pcb_y=97.0, pkg_type="sj2", nets={"1": "PWR_LED_K", "2": "PWR_LED_R"}))

    s03_passives = [
        ("C15", "C", "10uF_25V", "Capacitor_SMD:C_0805_2012Metric", {"1": "VMOT", "2": "GND"}, 129.0, 117.0, "c0805", "TPS54302 VIN cap 1"),
        ("C16", "C", "10uF_25V", "Capacitor_SMD:C_0805_2012Metric", {"1": "VMOT", "2": "GND"}, 131.5, 117.0, "c0805", "TPS54302 VIN cap 2"),
        ("C17", "C", "100nF_25V", "Capacitor_SMD:C_0603_1608Metric", {"1": "VMOT", "2": "GND"}, 133.5, 117.0, "c0603", "TPS54302 VIN HF bypass"),
        ("C18", "C", "100nF_25V", "Capacitor_SMD:C_0603_1608Metric", {"1": "BUCK5_BOOT", "2": "BUCK5_SW"}, 131.5, 108.5, "c0603", "TPS54302 BOOT cap"),
        ("C19", "C", "75pF_C0G", "Capacitor_SMD:C_0603_1608Metric", {"1": "+5V_BUCK", "2": "BUCK5_FB"}, 136.0, 117.0, "c0603", "TPS54302 feed-forward cap"),
        ("C20", "C", "22uF_10V", "Capacitor_SMD:C_0805_2012Metric", {"1": "+5V_BUCK", "2": "GND"}, 140.5, 115.5, "c0805", "TPS54302 COUT 1"),
        ("C21", "C", "22uF_10V", "Capacitor_SMD:C_0805_2012Metric", {"1": "+5V_BUCK", "2": "GND"}, 143.0, 115.5, "c0805", "TPS54302 COUT 2"),
        ("C22", "C", "100nF_25V", "Capacitor_SMD:C_0603_1608Metric", {"1": "+5V_BUCK", "2": "GND"}, 143.0, 113.0, "c0603", "TPS54302 COUT HF bypass"),
        ("C23", "C", "10uF_10V", "Capacitor_SMD:C_0805_2012Metric", {"1": "V_LOGIC_5V", "2": "GND"}, 132.5, 104.5, "c0805", "V_LOGIC_5V bulk"),
        ("C24", "C", "100nF_25V", "Capacitor_SMD:C_0603_1608Metric", {"1": "V_LOGIC_5V", "2": "GND"}, 134.5, 104.5, "c0603", "V_LOGIC_5V bypass"),
        ("C25", "C", "10uF_10V", "Capacitor_SMD:C_0805_2012Metric", {"1": "V_LOGIC_5V", "2": "GND"}, 136.5, 104.5, "c0805", "SY8089 CIN"),
        ("C26", "C", "100nF_25V", "Capacitor_SMD:C_0603_1608Metric", {"1": "V_LOGIC_5V", "2": "GND"}, 138.5, 104.5, "c0603", "SY8089 CIN bypass"),
        ("C27", "C", "22pF_C0G", "Capacitor_SMD:C_0603_1608Metric", {"1": "+3V3", "2": "BUCK3_FB"}, 140.5, 104.5, "c0603", "SY8089 feed-forward cap"),
        ("C28", "C", "22uF_10V", "Capacitor_SMD:C_0805_2012Metric", {"1": "+3V3", "2": "GND"}, 144.5, 101.0, "c0805", "SY8089 COUT 1"),
        ("C29", "C", "22uF_10V", "Capacitor_SMD:C_0805_2012Metric", {"1": "+3V3", "2": "GND"}, 144.5, 103.5, "c0805", "SY8089 COUT 2"),
        ("C30", "C", "100nF_25V", "Capacitor_SMD:C_0603_1608Metric", {"1": "+3V3", "2": "GND"}, 142.5, 104.5, "c0603", "SY8089 COUT bypass"),
        ("R21", "R", "510k_1%", "Resistor_SMD:R_0603_1608Metric", {"1": "VMOT", "2": "BUCK5_EN"}, 129.0, 114.5, "r0603", "TPS54302 UVLO top (6.74V start)"),
        ("R22", "R", "105k_1%", "Resistor_SMD:R_0603_1608Metric", {"1": "BUCK5_EN", "2": "GND"}, 131.0, 114.5, "r0603", "TPS54302 UVLO bot (5.83V stop)"),
        ("R23", "R", "100k_1%", "Resistor_SMD:R_0603_1608Metric", {"1": "+5V_BUCK", "2": "BUCK5_FB"}, 136.0, 119.0, "r0603", "TPS54302 FB top"),
        ("R24", "R", "13.3k_1%", "Resistor_SMD:R_0603_1608Metric", {"1": "BUCK5_FB", "2": "GND"}, 138.0, 119.0, "r0603", "TPS54302 FB bot -> 5.077V"),
        ("R25", "R", "100k_1%", "Resistor_SMD:R_0603_1608Metric", {"1": "+3V3", "2": "BUCK3_FB"}, 138.5, 98.5, "r0603", "SY8089 FB top"),
        ("R26", "R", "22.1k_1%", "Resistor_SMD:R_0603_1608Metric", {"1": "BUCK3_FB", "2": "GND"}, 140.5, 98.5, "r0603", "SY8089 FB bot -> 3.315V"),
        ("R27", "R", "1k_1%", "Resistor_SMD:R_0603_1608Metric", {"1": "PWR_LED_R", "2": "GND"}, 145.5, 97.0, "r0603", "PWR LED resistor"),
    ]
    for ref, sym, val, fp, nets, px, py, pt, note in s03_passives:
        c.append(Component(ref=ref, sym_name=sym, value=val, footprint=fp, sheet="03_Power_Rails", group="Passives (0603/0805)", notes=note, pcb_x=px, pcb_y=py, pkg_type=pt, nets=nets, unit_cost_usd_est=0.005))

    # ---- Sheet 04: Motor Drivers (2x DRV8833PWP / AT8833CT) ----
    c.append(Component(
        ref="U6", sym_name="DRV8833PWP", value="DRV8833PWP",
        footprint="Package_SO:HTSSOP-16-1EP_4.4x5mm_P0.65mm_EP3.4x5mm", sheet="04_Motor_Drivers",
        lcsc="C50506", group="Motor Drivers",
        notes="Motors 1 & 2 (2.7-10.8V, 1.5A RMS / 2A peak). Alt: AT8833CT (verify rating for 2S!).",
        pcb_x=163.5, pcb_y=84.0, pkg_type="htssop16", unit_cost_usd_est=1.80,
        nets={
            "1": "DRV_nSLEEP", "2": "M1A", "3": "U6_AISEN", "4": "M1B",
            "5": "M2B", "6": "U6_BISEN", "7": "M2A", "8": "DRV_nFAULT",
            "9": "M2_IN1", "10": "M2_IN2", "11": "U6_VCP", "12": "VMOT",
            "13": "GND", "14": "U6_VINT", "15": "M1_IN2", "16": "M1_IN1", "17": "GND",
        },
    ))
    c.append(Component(
        ref="U7", sym_name="DRV8833PWP", value="DRV8833PWP",
        footprint="Package_SO:HTSSOP-16-1EP_4.4x5mm_P0.65mm_EP3.4x5mm", sheet="04_Motor_Drivers",
        lcsc="C50506", group="Motor Drivers (4WD Optional)",
        notes="Motors 3 & 4 (can mark DNP for 2WD builds to save cost).",
        pcb_x=163.5, pcb_y=103.0, pkg_type="htssop16", unit_cost_usd_est=1.80,
        nets={
            "1": "DRV_nSLEEP", "2": "M3A", "3": "U7_AISEN", "4": "M3B",
            "5": "M4B", "6": "U7_BISEN", "7": "M4A", "8": "DRV_nFAULT",
            "9": "M4_IN1", "10": "M4_IN2", "11": "U7_VCP", "12": "VMOT",
            "13": "GND", "14": "U7_VINT", "15": "M3_IN2", "16": "M3_IN1", "17": "GND",
        },
    ))
    c.append(Component(ref="J4", sym_name="Conn_02P", value="MOTOR_1", footprint="TerminalBlock:TerminalBlock_bornier-2_P5.08mm", sheet="04_Motor_Drivers", group="Connectors", notes="Motor 1 screw terminal", pcb_x=174.5, pcb_y=79.5, pkg_type="term2_35", unit_cost_usd_est=0.10, nets={"1": "M1A", "2": "M1B"}))
    c.append(Component(ref="J5", sym_name="Conn_02P", value="MOTOR_2", footprint="TerminalBlock:TerminalBlock_bornier-2_P5.08mm", sheet="04_Motor_Drivers", group="Connectors", notes="Motor 2 screw terminal", pcb_x=174.5, pcb_y=88.5, pkg_type="term2_35", unit_cost_usd_est=0.10, nets={"1": "M2A", "2": "M2B"}))
    c.append(Component(ref="J6", sym_name="Conn_02P", value="MOTOR_3", footprint="TerminalBlock:TerminalBlock_bornier-2_P5.08mm", sheet="04_Motor_Drivers", group="Connectors (4WD Optional)", notes="Motor 3 screw terminal", pcb_x=174.5, pcb_y=98.5, pkg_type="term2_35", unit_cost_usd_est=0.10, nets={"1": "M3A", "2": "M3B"}))
    c.append(Component(ref="J7", sym_name="Conn_02P", value="MOTOR_4", footprint="TerminalBlock:TerminalBlock_bornier-2_P5.08mm", sheet="04_Motor_Drivers", group="Connectors (4WD Optional)", notes="Motor 4 screw terminal", pcb_x=174.5, pcb_y=107.5, pkg_type="term2_35", unit_cost_usd_est=0.10, nets={"1": "M4A", "2": "M4B"}))

    s04_passives = [
        ("C31", "CP", "220uF_16V_SMD", "Capacitor_SMD:CP_Elec_6.3x5.4", {"1": "VMOT", "2": "GND"}, 156.5, 92.5, "cap_smd_6x5", "U6 VMOT low-profile SMD polymer/elec bulk cap"),
        ("C32", "C", "100nF_25V", "Capacitor_SMD:C_0603_1608Metric", {"1": "VMOT", "2": "GND"}, 163.5, 79.0, "c0603", "U6 VM decoupling"),
        ("C33", "C", "10nF_25V", "Capacitor_SMD:C_0603_1608Metric", {"1": "U6_VCP", "2": "VMOT"}, 160.5, 79.0, "c0603", "U6 charge-pump cap"),
        ("C34", "C", "2.2uF_10V", "Capacitor_SMD:C_0603_1608Metric", {"1": "U6_VINT", "2": "GND"}, 166.5, 79.0, "c0603", "U6 internal reg bypass"),
        ("C35", "CP", "220uF_16V_SMD", "Capacitor_SMD:CP_Elec_6.3x5.4", {"1": "VMOT", "2": "GND"}, 156.5, 111.5, "cap_smd_6x5", "U7 VMOT low-profile SMD polymer/elec bulk cap"),
        ("C36", "C", "100nF_25V", "Capacitor_SMD:C_0603_1608Metric", {"1": "VMOT", "2": "GND"}, 163.5, 98.0, "c0603", "U7 VM decoupling"),
        ("C37", "C", "10nF_25V", "Capacitor_SMD:C_0603_1608Metric", {"1": "U7_VCP", "2": "VMOT"}, 160.5, 98.0, "c0603", "U7 charge-pump cap"),
        ("C38", "C", "2.2uF_10V", "Capacitor_SMD:C_0603_1608Metric", {"1": "U7_VINT", "2": "GND"}, 166.5, 98.0, "c0603", "U7 internal reg bypass"),
        ("R28", "R", "10k_1%", "Resistor_SMD:R_0603_1608Metric", {"1": "DRV_nSLEEP", "2": "GND"}, 159.0, 84.0, "r0603", "nSLEEP pull-down (motors OFF at boot)"),
        ("R29", "R", "10k_1%", "Resistor_SMD:R_0603_1608Metric", {"1": "+3V3", "2": "DRV_nFAULT"}, 159.0, 86.5, "r0603", "nFAULT open-drain pull-up"),
        ("R30", "R", "0R1_1%_1206", "Resistor_SMD:R_1206_3216Metric", {"1": "U6_AISEN", "2": "GND"}, 161.5, 89.5, "r1206", "M1 current limit 2.0A (0.2V/0.1R)"),
        ("R31", "R", "0R1_1%_1206", "Resistor_SMD:R_1206_3216Metric", {"1": "U6_BISEN", "2": "GND"}, 165.5, 89.5, "r1206", "M2 current limit 2.0A"),
        ("R32", "R", "0R1_1%_1206", "Resistor_SMD:R_1206_3216Metric", {"1": "U7_AISEN", "2": "GND"}, 161.5, 108.5, "r1206", "M3 current limit 2.0A"),
        ("R33", "R", "0R1_1%_1206", "Resistor_SMD:R_1206_3216Metric", {"1": "U7_BISEN", "2": "GND"}, 165.5, 108.5, "r1206", "M4 current limit 2.0A"),
    ]
    for ref, sym, val, fp, nets, px, py, pt, note in s04_passives:
        c.append(Component(ref=ref, sym_name=sym, value=val, footprint=fp, sheet="04_Motor_Drivers", group="Motor Passives", notes=note, pcb_x=px, pcb_y=py, pkg_type=pt, nets=nets, unit_cost_usd_est=0.04 if sym == "CP" else 0.01))

    # ---- Sheet 05: Sensors, Servos, Encoders & Expansion ----
    c.append(Component(
        ref="U8", sym_name="MPU-6050", value="MPU-6050",
        footprint="Sensor_Motion:InvenSense_QFN-24_4x4mm_P0.5mm", sheet="05_Sensors_IO",
        lcsc="C24112", group="Sensors (Optional)",
        notes="I2C addr 0x68 (AD0=GND). Keep EPAD unsoldered per InvenSense datasheet; RESV 19,21,22 NC.",
        pcb_x=140.0, pcb_y=93.0, pkg_type="qfn24_4x4", unit_cost_usd_est=1.10,
        nets={
            "1": "GND", "2": "NC", "3": "NC", "4": "NC", "5": "NC",
            "6": "NC", "7": "NC", "8": "+3V3", "9": "GND", "10": "IMU_REGOUT",
            "11": "GND", "12": "IMU_INT", "13": "+3V3",
            "14": "NC", "15": "NC", "16": "NC", "17": "NC", "18": "GND",
            "19": "NC", "20": "IMU_CPOUT", "21": "NC", "22": "NC",
            "23": "I2C_SCL", "24": "I2C_SDA",
        },
    ))
    c.append(Component(ref="TP2", sym_name="TP", value="TP_IMU_INT", footprint="TestPoint:TestPoint_Pad_D1.0mm", sheet="05_Sensors_IO", group="Test Points", notes="MPU-6050 interrupt pad", pcb_x=144.0, pcb_y=91.0, pkg_type="tp", nets={"1": "IMU_INT"}))
    c.append(Component(ref="J8", sym_name="Conn_04P", value="QWIIC_I2C", footprint="Connector_JST:JST_SH_SM04B-SRSS-TB_1x04-1MP_P1.00mm_Horizontal", sheet="05_Sensors_IO", group="Connectors", notes="1=GND, 2=+3V3, 3=SDA(IO8), 4=SCL(IO9)", pcb_x=118.0, pcb_y=75.0, pkg_type="jst_sh_4", unit_cost_usd_est=0.07, nets={"1": "GND", "2": "+3V3", "3": "I2C_SDA", "4": "I2C_SCL"}))
    c.append(Component(ref="J9", sym_name="Conn_04P", value="HC_SR04_5V", footprint="Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical", sheet="05_Sensors_IO", group="Connectors", notes="1=+5V, 2=TRIG(IO2), 3=ECHO_5V(divider->3.0V IO14), 4=GND", pcb_x=162.5, pcb_y=120.5, pkg_type="hdr1x4_254", unit_cost_usd_est=0.04, nets={"1": "+5V_BUCK", "2": "US_TRIG", "3": "US_ECHO_5V", "4": "GND"}))
    c.append(Component(ref="J10", sym_name="Conn_03P", value="SERVO_1", footprint="Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical", sheet="05_Sensors_IO", group="Connectors", notes="1=GND, 2=+5V_BUCK, 3=PWM0 (PCA9685 ch0)", pcb_x=133.5, pcb_y=121.0, pkg_type="hdr1x3_254", unit_cost_usd_est=0.03, nets={"1": "GND", "2": "+5V_BUCK", "3": "PWM0"}))
    c.append(Component(ref="J11", sym_name="Conn_03P", value="SERVO_2", footprint="Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical", sheet="05_Sensors_IO", group="Connectors", notes="1=GND, 2=+5V_BUCK, 3=PWM1 (PCA9685 ch1)", pcb_x=137.5, pcb_y=121.0, pkg_type="hdr1x3_254", unit_cost_usd_est=0.03, nets={"1": "GND", "2": "+5V_BUCK", "3": "PWM1"}))
    c.append(Component(ref="J12", sym_name="Conn_03P", value="SERVO_3", footprint="Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical", sheet="05_Sensors_IO", group="Connectors", notes="1=GND, 2=+5V_BUCK, 3=PWM2 (PCA9685 ch2)", pcb_x=141.5, pcb_y=121.0, pkg_type="hdr1x3_254", unit_cost_usd_est=0.03, nets={"1": "GND", "2": "+5V_BUCK", "3": "PWM2"}))
    c.append(Component(ref="J13", sym_name="Conn_03P", value="SERVO_4", footprint="Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical", sheet="05_Sensors_IO", group="Connectors", notes="1=GND, 2=+5V_BUCK, 3=PWM3 (PCA9685 ch3)", pcb_x=145.5, pcb_y=121.0, pkg_type="hdr1x3_254", unit_cost_usd_est=0.03, nets={"1": "GND", "2": "+5V_BUCK", "3": "PWM3"}))
    c.append(Component(ref="J14", sym_name="Conn_04P", value="ENC_LEFT", footprint="Connector_JST:JST_PH_B4B-PH-K_1x04_P2.00mm_Vertical", sheet="05_Sensors_IO", group="Connectors", notes="1=+3V3, 2=ENC1_A(IO10), 3=ENC1_B(IO11), 4=GND", pcb_x=171.0, pcb_y=120.5, pkg_type="jst_ph_4", unit_cost_usd_est=0.06, nets={"1": "+3V3", "2": "ENC1_A", "3": "ENC1_B", "4": "GND"}))
    c.append(Component(ref="J15", sym_name="Conn_04P", value="ENC_RIGHT", footprint="Connector_JST:JST_PH_B4B-PH-K_1x04_P2.00mm_Vertical", sheet="05_Sensors_IO", group="Connectors", notes="1=+3V3, 2=ENC2_A(IO12), 3=ENC2_B(IO13), 4=GND", pcb_x=176.5, pcb_y=120.5, pkg_type="jst_ph_4", unit_cost_usd_est=0.06, nets={"1": "+3V3", "2": "ENC2_A", "3": "ENC2_B", "4": "GND"}))

    s05_passives = [
        ("C39", "C", "100nF_25V", "Capacitor_SMD:C_0603_1608Metric", {"1": "+3V3", "2": "GND"}, 137.0, 91.5, "c0603", "MPU-6050 VDD bypass"),
        ("C40", "C", "100nF_25V", "Capacitor_SMD:C_0603_1608Metric", {"1": "+3V3", "2": "GND"}, 137.0, 94.0, "c0603", "MPU-6050 VLOGIC bypass"),
        ("C41", "C", "100nF_25V", "Capacitor_SMD:C_0603_1608Metric", {"1": "IMU_REGOUT", "2": "GND"}, 140.0, 96.5, "c0603", "MPU-6050 REGOUT filter"),
        ("C42", "C", "2.2nF_50V", "Capacitor_SMD:C_0603_1608Metric", {"1": "IMU_CPOUT", "2": "GND"}, 142.5, 96.5, "c0603", "MPU-6050 charge pump"),
        ("C43", "CP", "220uF_10V_SMD", "Capacitor_SMD:CP_Elec_6.3x5.4", {"1": "+5V_BUCK", "2": "GND"}, 148.5, 113.0, "cap_smd_6x5", "Servo rail low-profile SMD bulk cap"),
        ("R34", "R", "4.7k_1%", "Resistor_SMD:R_0603_1608Metric", {"1": "+3V3", "2": "I2C_SDA"}, 121.0, 78.0, "r0603", "I2C SDA pull-up"),
        ("R35", "R", "4.7k_1%", "Resistor_SMD:R_0603_1608Metric", {"1": "+3V3", "2": "I2C_SCL"}, 121.0, 80.0, "r0603", "I2C SCL pull-up"),
        ("R36", "R", "10k_1%", "Resistor_SMD:R_0603_1608Metric", {"1": "US_ECHO_5V", "2": "US_ECHO"}, 161.0, 116.0, "r0603", "HC-SR04 ECHO divider top (5V->3.0V)"),
        ("R37", "R", "15k_1%", "Resistor_SMD:R_0603_1608Metric", {"1": "US_ECHO", "2": "GND"}, 163.5, 116.0, "r0603", "HC-SR04 ECHO divider bottom"),
    ]
    for ref, sym, val, fp, nets, px, py, pt, note in s05_passives:
        c.append(Component(ref=ref, sym_name=sym, value=val, footprint=fp, sheet="05_Sensors_IO", group="Sensor Passives", notes=note, pcb_x=px, pcb_y=py, pkg_type=pt, nets=nets, unit_cost_usd_est=0.04 if sym == "CP" else 0.005))

    # ---- MicroSD Push-Push Slot (B.Cu left edge, SPI on freed IO39-42) ----
    c.append(Component(
        ref="J20", sym_name="MicroSD_SPI", value="MICROSD_TF01A",
        footprint="Connector_Card:microSD_HC_Hirose_DM3AT-SF-PEJM5", sheet="05_Sensors_IO",
        lcsc="C91145", group="Storage (microSD)",
        notes="Back-side push-push microSD slot (card exits left edge below USB-C). SPI: CS=IO39, MOSI=IO40, SCK=IO41, MISO=IO42.",
        pcb_x=107.8, pcb_y=106.0, pcb_rot=0.0, pkg_type="microsd_spi",
        unit_cost_usd_est=0.25, layer="B.Cu",
        nets={
            "1": "NC", "2": "SD_CS", "3": "SD_MOSI", "4": "+3V3", "5": "SD_SCK",
            "6": "GND", "7": "SD_MISO", "8": "NC", "9": "NC", "10": "GND",
        },
    ))
    sd_passives = [
        ("R43", "R", "10k_1%", "Resistor_SMD:R_0603_1608Metric", {"1": "+3V3", "2": "SD_CS"}, 119.0, 99.0, "r0603", "microSD CS pull-up (B.Cu)"),
        ("R44", "R", "10k_1%", "Resistor_SMD:R_0603_1608Metric", {"1": "+3V3", "2": "SD_MOSI"}, 119.0, 101.2, "r0603", "microSD MOSI pull-up (B.Cu)"),
        ("R45", "R", "10k_1%", "Resistor_SMD:R_0603_1608Metric", {"1": "+3V3", "2": "SD_SCK"}, 119.0, 103.4, "r0603", "microSD SCK pull-up (B.Cu)"),
        ("R46", "R", "10k_1%", "Resistor_SMD:R_0603_1608Metric", {"1": "+3V3", "2": "SD_MISO"}, 119.0, 105.6, "r0603", "microSD MISO pull-up (B.Cu)"),
        ("C57", "C", "100nF_25V", "Capacitor_SMD:C_0603_1608Metric", {"1": "+3V3", "2": "GND"}, 119.0, 107.8, "c0603", "microSD VDD bypass (B.Cu)"),
        ("C58", "C", "10uF_10V", "Capacitor_SMD:C_0805_2012Metric", {"1": "+3V3", "2": "GND"}, 119.0, 110.2, "c0805", "microSD VDD bulk cap (B.Cu)"),
    ]
    for ref, sym, val, fp, nets, px, py, pt, note in sd_passives:
        c.append(Component(ref=ref, sym_name=sym, value=val, footprint=fp, sheet="05_Sensors_IO", group="Storage (microSD)", notes=note, pcb_x=px, pcb_y=py, pkg_type=pt, nets=nets, unit_cost_usd_est=0.005, layer="B.Cu"))

    # ---- Sheet 06: I2C GPIO & PWM Expansion (PCA9685 + PCA9555 + DevKit Native Headers) ----
    u10_nets = {
        "1": "GND", "2": "GND", "3": "GND", "4": "GND", "5": "GND", "24": "GND",
        "14": "GND", "23": "PCA_nOE", "25": "GND", "26": "I2C_SCL", "27": "I2C_SDA", "28": "+3V3",
    }
    for i in range(8):
        u10_nets[str(6 + i)] = f"PWM{i}"
        u10_nets[str(15 + i)] = f"PWM{8 + i}"
    c.append(Component(
        ref="U10", sym_name="PCA9685PW", value="PCA9685PW,118",
        footprint="Package_SO:TSSOP-28_4.4x9.7mm_P0.65mm", sheet="06_GPIO_PWM_Exp",
        lcsc="C2678753", group="GPIO & PWM Expansion",
        notes="I2C addr 0x40 (A0-A5=GND). 16-ch 12-bit PWM/Servo driver; frees IO39-42.",
        pcb_x=127.0, pcb_y=94.0, pkg_type="tssop28", unit_cost_usd_est=0.35, nets=u10_nets,
    ))
    u11_nets = {
        "1": "EXP_INT", "2": "GND", "3": "GND", "21": "GND",
        "12": "GND", "22": "I2C_SCL", "23": "I2C_SDA", "24": "+3V3",
    }
    for i in range(8):
        u11_nets[str(4 + i)] = f"P0{i}"
        u11_nets[str(13 + i)] = f"P1{i}"
    u11_nets["13"] = "DRV_nSLEEP"  # P10 -> DRV8833 nSLEEP (10k pull-down R28 -> safe OFF at boot)
    u11_nets["14"] = "DRV_nFAULT"  # P11 -> DRV8833 nFAULT (10k pull-up R29 -> triggers EXP_INT)
    c.append(Component(
        ref="U11", sym_name="PCA9555PW", value="PCA9555PW,118",
        footprint="Package_SO:TSSOP-24_4.4x7.8mm_P0.65mm", sheet="06_GPIO_PWM_Exp",
        lcsc="C128392", group="GPIO & PWM Expansion",
        notes="I2C addr 0x20 (A0-A2=GND). +16 5V-tolerant digital GPIOs w/ open-drain INT.",
        pcb_x=136.0, pcb_y=94.0, pkg_type="tssop24", unit_cost_usd_est=0.28, nets=u11_nets,
    ))
    c.append(Component(
        ref="J17", sym_name="Conn_14P", value="PWM_AUX_2x7",
        footprint="Connector_PinHeader_2.54mm:PinHeader_2x07_P2.54mm_Vertical", sheet="06_GPIO_PWM_Exp",
        group="Connectors", notes="1=+3V3, 2=GND, 3-14=PWM4..PWM15 (ALL 12 free 50Hz servo/PWM ch on U10 0x40!)",
        pcb_x=154.0, pcb_y=130.5, pcb_rot=90.0, pkg_type="hdr2x7_254", unit_cost_usd_est=0.07,
        nets={"1": "+3V3", "2": "GND", **{str(3 + i): f"PWM{4 + i}" for i in range(12)}},
    ))
    c.append(Component(
        ref="J18", sym_name="Conn_20P", value="IO_EXP_2x10",
        footprint="Connector_PinHeader_2.54mm:PinHeader_2x10_P2.54mm_Vertical", sheet="06_GPIO_PWM_Exp",
        group="Connectors", notes="1=+3V3, 2=GND, 3=EXP_INT, 4=+5V_BUCK, 5-12=P00..P07, 13=DRV_nSLEEP, 14=DRV_nFAULT, 15-20=P12..P17",
        pcb_x=176.0, pcb_y=75.0, pcb_rot=90.0, pkg_type="hdr2x10_254", unit_cost_usd_est=0.10,
        nets={
            "1": "+3V3", "2": "GND", "3": "EXP_INT", "4": "+5V_BUCK",
            **{str(5 + i): f"P0{i}" for i in range(8)},
            "13": "DRV_nSLEEP", "14": "DRV_nFAULT",
            **{str(15 + i): f"P1{2 + i}" for i in range(6)},
        },
    ))
    c.append(Component(
        ref="J19", sym_name="Conn_16P", value="DEVKIT_GPIO_2x8",
        footprint="Connector_PinHeader_2.54mm:PinHeader_2x08_P2.54mm_Vertical", sheet="06_GPIO_PWM_Exp",
        group="Connectors", notes="Native ESP32-S3 header: +3V3,GND,FREE IO4-7,SPI IO39-42,ENC1/2,I2S LRC/BCLK",
        pcb_x=114.5, pcb_y=75.0, pcb_rot=90.0, pkg_type="hdr2x8_254", unit_cost_usd_est=0.08,
        nets={
            "1": "+3V3", "2": "GND", "3": "S3_TX_TO_PI", "4": "PI_TX_TO_S3",
            "5": "SD_CS", "6": "SD_MOSI", "7": "SD_SCK", "8": "SD_MISO",
            "9": "ENC1_A", "10": "ENC1_B", "11": "ENC2_A", "12": "ENC2_B",
            "13": "PI_SHUTDOWN", "14": "PI_ALIVE", "15": "I2S_LRC", "16": "I2S_BCLK",
        },
    ))
    s06_passives = [
        ("R40", "R", "10k_1%", "Resistor_SMD:R_0603_1608Metric", {"1": "PCA_nOE", "2": "GND"}, 123.5, 99.5, "r0603", "PCA9685 nOE pull-down (outputs enabled)"),
        ("R42", "R", "10k_1%", "Resistor_SMD:R_0603_1608Metric", {"1": "+3V3", "2": "EXP_INT"}, 133.5, 99.5, "r0603", "PCA9555 open-drain INT pull-up"),
        ("C54", "C", "100nF_25V", "Capacitor_SMD:C_0603_1608Metric", {"1": "+3V3", "2": "GND"}, 127.0, 88.0, "c0603", "PCA9685 VDD bypass"),
        ("C55", "C", "10uF_10V", "Capacitor_SMD:C_0805_2012Metric", {"1": "+3V3", "2": "GND"}, 127.0, 100.5, "c0805", "PCA9685 bulk cap"),
        ("C56", "C", "100nF_25V", "Capacitor_SMD:C_0603_1608Metric", {"1": "+3V3", "2": "GND"}, 136.0, 88.5, "c0603", "PCA9555 VDD bypass"),
    ]
    for ref, sym, val, fp, nets, px, py, pt, note in s06_passives:
        c.append(Component(ref=ref, sym_name=sym, value=val, footprint=fp, sheet="06_GPIO_PWM_Exp", group="Passives (0603/0805)", notes=note, pcb_x=px, pcb_y=py, pkg_type=pt, nets=nets, unit_cost_usd_est=0.005))

    # ---- Sheet 07: Ultimate v4.0 Pack (OLED, I2C Sensors, Audio, CAN, IR, LoRa DNP, Nav, 4x MOSFET, 8-LED Bar, Mode Jumpers) ----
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
    c.append(Component(ref="C63", sym_name="C", value="100nF_25V", footprint="Capacitor_SMD:C_0603_1608Metric", sheet="07_Ultimate_Pack", group="Smart I2C Sensors", notes="PCF8563T VDD bypass", pcb_x=119.0, pcb_y=80.2, pkg_type="c0603", unit_cost_usd_est=0.005, layer="B.Cu", nets={"1": "+3V3", "2": "GND"}))

    # 5. Back centerpiece: 1.3" I2C OLED header (0x3C, SSD1306/SH1106) — B.Cu SMD female header pads
    c.append(Component(
        ref="J21", sym_name="Conn_04P", value="OLED_1.3_I2C",
        footprint="Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical_SMD", sheet="07_Ultimate_Pack",
        group="Display & Nav (Back)", notes="1.3\" SSD1306/SH1106 OLED (0x3C): 1=GND, 2=+3V3, 3=SCL, 4=SDA. Module bay 35x33mm.",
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
        pwm = f"LOAD{idx + 1}_G"
        ldn = f"LOAD{idx + 1}_D"
        # Place neatly on F.Cu lower-center gap (clear of C53 & headers) OR right below OLED? Let's place cleanly on B.Cu x=122..158? Let's check with exact script!
        qx = 123.8 + idx * 4.4
        c.append(Component(ref=qref, sym_name="NMOS_SOT23", value="AO3400A", footprint="Package_TO_SOT_SMD:SOT-23", sheet="07_Ultimate_Pack", lcsc="C20917", group="MOSFET Load Outputs", notes=f"Load Ch{idx+1} low-side PWM driver (30V 5.7A, gate={pwm}).", pcb_x=qx, pcb_y=117.2, pkg_type="sot23", unit_cost_usd_est=0.02, layer="B.Cu", nets={"1": pwm, "2": "GND", "3": ldn}))
        c.append(Component(ref=rref, sym_name="R", value="10k_1%", footprint="Resistor_SMD:R_0603_1608Metric", sheet="07_Ultimate_Pack", group="MOSFET Load Outputs", notes=f"{qref} gate pull-down (default OFF at boot)", pcb_x=qx, pcb_y=120.0, pkg_type="r0603", unit_cost_usd_est=0.005, layer="B.Cu", nets={"1": pwm, "2": "GND"}))

    c.append(Component(
        ref="J24", sym_name="Conn_05P", value="LOAD_4CH",
        footprint="Connector_PinHeader_2.54mm:PinHeader_1x05_P2.54mm_Vertical_SMD", sheet="07_Ultimate_Pack",
        group="MOSFET Load Outputs", notes="4x 1.5kHz PWM MOSFET loads (U22 0x42): 1=VMOT, 2=LOAD1_D, 3=LOAD2_D, 4=LOAD3_D, 5=LOAD4_D",
        pcb_x=147.8, pcb_y=119.6, pcb_rot=90.0, pkg_type="hdr1x5_smd_254", unit_cost_usd_est=0.07, layer="B.Cu",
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

    # 13. Second PCA9685PW (U22, I2C 0x42, 1.5 kHz) — Zero-Jumper Motor & MOSFET Load Driver!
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

    # ---- v5.0 Raspberry Pi Hybrid Carrier Bay (100x100mm bottom extension: y=136..170) ----
    # Exact Raspberry Pi 40-pin GPIO pinout (J25, 2x20 horizontal centered at x=150.0, y=144.0)
    pi_nets = {str(i): "NC" for i in range(1, 41)}
    pi_nets["2"] = "+5V_PI"
    pi_nets["4"] = "+5V_PI"
    for gp in ("6", "9", "14", "20", "25", "30", "34", "39"):
        pi_nets[gp] = "GND"
    pi_nets["8"]  = "PI_TX_TO_S3"   # Pi GPIO14 TXD -> ESP32 IO5 RX
    pi_nets["10"] = "S3_TX_TO_PI"   # Pi GPIO15 RXD <- ESP32 IO4 TX
    pi_nets["37"] = "PI_SHUTDOWN"   # Pi GPIO26 <- ESP32 IO6 safe Linux shutdown
    pi_nets["35"] = "PI_ALIVE"      # Pi GPIO19 -> ESP32 IO7 alive heartbeat
    c.append(Component(
        ref="J25", sym_name="Conn_40P", value="RPI_GPIO_2x20",
        footprint="Connector_PinHeader_2.54mm:PinHeader_2x20_P2.54mm_Vertical", sheet="07_Ultimate_Pack",
        group="Raspberry Pi Dock",
        notes="Official 40-pin Pi GPIO header (Pi Zero 2 W flat fit 65x30mm, or Pi 4/5 via standoffs). 3.3V pins left NC!",
        pcb_x=150.0, pcb_y=143.5, pcb_rot=90.0, pkg_type="hdr2x20_254", unit_cost_usd_est=0.25, nets=pi_nets, layer="F.Cu",
    ))

    # Dedicated High-Current 5.08V / 5A Raspberry Pi Buck Rail (TPS54531DDAR, SOIC-8-EP)
    c.append(Component(
        ref="U23", sym_name="TPS54531", value="TPS54531DDAR",
        footprint="Package_SO:SOIC-8-1EP_3.9x4.9mm_P1.27mm_EP2.29x3mm", sheet="07_Ultimate_Pack",
        lcsc="C50164", group="Raspberry Pi Power (5A)",
        notes="Dedicated 5.08V/5A buck for Raspberry Pi Zero 2 W / Pi 4 / Pi 5 (zero brownout from servos/motors!).",
        pcb_x=109.5, pcb_y=151.0, pkg_type="soic8_ep", unit_cost_usd_est=0.58, layer="F.Cu",
        nets={
            "1": "PI5_BOOT", "2": "VMOT", "3": "PI5_EN", "4": "PI5_SS",
            "5": "PI5_FB", "6": "PI5_COMP", "7": "GND", "8": "PI5_SW", "9": "GND",
        },
    ))
    c.append(Component(ref="L4", sym_name="L", value="4.7uH_7A", footprint="Inductor_SMD:L_6.3x6.3_H3", sheet="07_Ultimate_Pack", group="Raspberry Pi Power (5A)", notes="High-current shielded buck inductor for +5V_PI rail (Isat >= 7A)", pcb_x=109.5, pcb_y=158.8, pkg_type="ind_6x6", unit_cost_usd_est=0.35, nets={"1": "PI5_SW", "2": "+5V_PI"}))
    c.append(Component(ref="D6", sym_name="D_Schottky", value="SS54", footprint="Diode_SMD:D_SMA", sheet="07_Ultimate_Pack", lcsc="C22452", group="Raspberry Pi Power (5A)", notes="5A Schottky catch diode for TPS54531 asynchronous buck", pcb_x=116.5, pcb_y=151.0, pcb_rot=90.0, pkg_type="sma", unit_cost_usd_est=0.06, nets={"1": "PI5_SW", "2": "GND"}))
    pi_passives = [
        ("C69", "C", "22uF_25V", "Capacitor_SMD:C_0805_2012Metric", {"1": "VMOT", "2": "GND"}, 104.2, 146.0, "c0805", "TPS54531 VIN bulk 1"),
        ("C70", "C", "100nF_25V", "Capacitor_SMD:C_0603_1608Metric", {"1": "VMOT", "2": "GND"}, 104.2, 148.5, "c0603", "TPS54531 VIN HF bypass"),
        ("C71", "CP", "220uF_10V_SMD", "Capacitor_SMD:CP_Elec_6.3x5.4", {"1": "+5V_PI", "2": "GND"}, 189.0, 152.0, "cap_smd_6x5", "Dedicated +5V_PI bulk cap (low-profile SMD)"),
        ("C72", "C", "10nF_25V", "Capacitor_SMD:C_0603_1608Metric", {"1": "PI5_SS", "2": "GND"}, 104.2, 151.0, "c0603", "TPS54531 soft-start cap"),
        ("C73", "C", "100nF_25V", "Capacitor_SMD:C_0603_1608Metric", {"1": "PI5_BOOT", "2": "PI5_SW"}, 109.5, 146.0, "c0603", "TPS54531 BOOT cap"),
        ("C74", "C", "22uF_10V", "Capacitor_SMD:C_0805_2012Metric", {"1": "+5V_PI", "2": "GND"}, 189.0, 158.0, "c0805", "+5V_PI ceramic COUT"),
        ("C75", "C", "10nF_25V", "Capacitor_SMD:C_0603_1608Metric", {"1": "PI5_RC", "2": "GND"}, 114.2, 145.5, "c0603", "TPS54531 COMP cap"),
        ("R71", "R", "100k_1%", "Resistor_SMD:R_0603_1608Metric", {"1": "+5V_PI", "2": "PI5_FB"}, 115.8, 156.5, "r0603", "TPS54531 FB top"),
        ("R72", "R", "18.7k_1%", "Resistor_SMD:R_0603_1608Metric", {"1": "PI5_FB", "2": "GND"}, 115.8, 158.8, "r0603", "TPS54531 FB bot -> 5.078V (Vref=0.80V)"),
        ("R73", "R", "10k_1%", "Resistor_SMD:R_0603_1608Metric", {"1": "PI5_COMP", "2": "PI5_RC"}, 114.2, 143.0, "r0603", "TPS54531 COMP resistor"),
        ("R74", "R", "10k_1%", "Resistor_SMD:R_0603_1608Metric", {"1": "VMOT", "2": "PI5_EN"}, 104.2, 153.5, "r0603", "TPS54531 EN pull-up"),
    ]
    for ref, sym, val, fp, nets, px, py, pt, note in pi_passives:
        c.append(Component(ref=ref, sym_name=sym, value=val, footprint=fp, sheet="07_Ultimate_Pack", group="Raspberry Pi Power (5A)", notes=note, pcb_x=px, pcb_y=py, pkg_type=pt, nets=nets, unit_cost_usd_est=0.05 if sym == "CP" else 0.006))

    # Clean, verified 96 x 66 mm front-side coordinates (THT kept outside B.Cu matrix [125.0..165.5, 82.0..120.0])
    _pos_override = {
        # Sheet 01 — MCU & USB
        "U1": (148.0, 79.5, 0.0), "J1": (104.2, 87.5, 90.0), "U9": (113.0, 87.5, 0.0),
        "SW1": (127.0, 82.0, 0.0), "SW2": (127.0, 87.5, 0.0), "D3": (161.8, 79.2, 0.0),
        "J2": (171.0, 80.8, 90.0),
        "C1": (136.0, 78.2, 0.0), "C2": (136.0, 80.7, 0.0), "C3": (134.8, 74.2, 0.0),
        "C4": (157.8, 96.5, 0.0), "C5": (161.8, 81.8, 0.0), "C6": (112.0, 82.5, 0.0),
        "R1": (132.5, 78.2, 0.0), "R2": (117.8, 88.8, 0.0), "R3": (117.8, 86.2, 0.0),
        "R4": (151.8, 96.5, 0.0), "R5": (154.8, 96.5, 0.0), "R6": (159.0, 79.2, 0.0),
        "R9": (110.6, 91.2, 0.0), "R10": (113.8, 91.2, 0.0),
        # Sheet 02 — Charger, BMS & High-Side Switch
        "J3": (107.5, 117.5, 0.0), "U2": (112.5, 100.0, 0.0), "L1": (105.5, 106.2, 0.0),
        "LED1": (103.8, 94.8, 0.0), "TP1": (117.2, 96.5, 0.0), "U3": (118.5, 114.5, 0.0),
        "Q1": (113.0, 123.0, 0.0), "Q2": (117.0, 123.0, 0.0), "Q3": (113.0, 127.0, 0.0), "Q4": (117.0, 127.0, 0.0),
        "Q6": (127.2, 116.8, 0.0), "SW3": (112.0, 132.0, 0.0), "JP2": (119.5, 132.0, 0.0),
        "C7": (116.8, 99.8, 0.0), "C8": (116.8, 102.3, 0.0), "C9": (112.5, 104.2, 0.0),
        "C10": (111.5, 107.2, 0.0), "C11": (114.8, 107.2, 0.0), "C12": (118.1, 107.2, 0.0),
        "C13": (122.0, 112.2, 0.0), "C14": (122.0, 114.5, 0.0),
        "R11": (108.5, 98.8, 0.0), "R12": (107.0, 94.8, 0.0), "R13": (108.5, 101.2, 0.0),
        "R14": (108.5, 96.8, 0.0), "R15": (117.0, 109.7, 0.0), "R16": (117.0, 111.7, 0.0),
        "R17": (125.0, 111.2, 0.0), "R18": (125.0, 113.2, 0.0), "R19": (114.8, 114.5, 0.0),
        "R20": (127.8, 112.5, 0.0), "R38": (123.0, 120.5, 0.0),
        # Sheet 03 — Power Rails (5.08V + Diode-OR + 3.315V)
        "U4": (136.0, 116.5, 0.0), "L2": (142.8, 116.5, 0.0),
        "D1": (132.2, 107.2, 0.0), "D2": (139.0, 107.2, 0.0),
        "U5": (145.8, 108.0, 0.0), "L3": (151.0, 108.0, 0.0),
        "LED2": (155.4, 101.8, 0.0), "JP1": (152.0, 101.8, 0.0),
        "C15": (131.5, 121.0, 0.0), "C16": (134.9, 121.0, 0.0), "C17": (138.0, 121.0, 0.0),
        "C18": (136.0, 112.8, 0.0), "C19": (141.0, 121.0, 0.0), "C20": (146.8, 121.0, 0.0),
        "C21": (150.2, 121.0, 0.0), "C22": (150.2, 117.4, 0.0),
        "C23": (140.2, 111.8, 0.0), "C24": (143.6, 111.8, 0.0), "C25": (146.9, 111.8, 0.0),
        "C26": (150.2, 111.8, 0.0), "C27": (153.2, 111.8, 0.0), "C28": (155.4, 107.2, 0.0),
        "C29": (155.4, 109.6, 0.0), "C30": (158.6, 109.6, 0.0),
        "R21": (132.5, 117.5, 0.0), "R22": (132.5, 115.0, 0.0), "R23": (140.5, 123.2, 0.0),
        "R24": (143.6, 123.2, 0.0), "R25": (147.8, 104.8, 0.0), "R26": (151.0, 104.8, 0.0),
        "R27": (158.6, 101.8, 0.0),
        # Sheet 04 — Motor Drivers (shifted right of B.Cu matrix!)
        "U6": (179.5, 90.0, 0.0), "U7": (179.5, 109.0, 0.0),
        "J4": (190.5, 85.0, 0.0), "J5": (190.5, 94.0, 0.0),
        "J6": (190.5, 104.0, 0.0), "J7": (190.5, 113.0, 0.0),
        "C31": (169.3, 96.0, 0.0), "C32": (179.5, 84.5, 0.0), "C33": (176.5, 84.5, 0.0), "C34": (182.5, 84.5, 0.0),
        "C35": (169.3, 110.5, 0.0), "C36": (179.5, 103.5, 0.0), "C37": (176.5, 103.5, 0.0), "C38": (182.5, 103.5, 0.0),
        "R28": (174.0, 86.2, 0.0), "R29": (172.8, 93.2, 0.0),
        "R30": (177.0, 95.5, 0.0), "R31": (182.0, 95.5, 0.0),
        "R32": (177.0, 114.5, 0.0), "R33": (182.0, 114.5, 0.0),
        # Sheet 05 — Sensors, Servos, Encoders (THT kept outside matrix box!)
        "U8": (146.2, 99.0, 0.0), "TP2": (149.8, 99.0, 0.0), "J8": (131.5, 74.8, 0.0),
        "J9": (169.5, 130.5, 90.0),
        "J10": (128.5, 130.5, 0.0), "J11": (132.5, 130.5, 0.0),
        "J12": (136.5, 130.5, 0.0), "J13": (140.5, 130.5, 0.0),
        "J14": (178.5, 129.5, 0.0), "J15": (184.5, 129.5, 0.0),
        "C39": (142.2, 97.5, 0.0), "C40": (142.2, 100.0, 0.0),
        "C41": (145.6, 102.5, 0.0), "C42": (148.6, 102.5, 0.0),
        "C43": (170.5, 121.0, 0.0),
        "R34": (121.2, 81.2, 0.0), "R35": (121.2, 83.4, 0.0),
        "R36": (166.5, 126.0, 0.0), "R37": (170.0, 126.0, 0.0),
        # Sheet 06 — PCA9685 + PCA9555 + Breakout Headers (reclaimed buzzer area + edges!)
        "U10": (125.5, 96.5, 0.0), "U11": (134.8, 99.0, 0.0),
        "R40": (122.0, 103.5, 0.0), "R42": (131.5, 104.2, 0.0),
        "C54": (125.5, 90.5, 0.0), "C55": (125.5, 103.5, 0.0), "C56": (134.8, 93.2, 0.0),
        "J17": (153.5, 130.5, 90.0), "J18": (175.5, 75.5, 90.0), "J19": (118.2, 75.5, 90.0),
        # Sheet 07 — F.Cu Bulk Cap & 2nd PCA9685PW (0x42, Zero-Jumper!)
        "C53": (123.5, 125.2, 0.0),
        "C31": (169.3, 102.5, 0.0),
        "C35": (169.3, 113.0, 0.0),
        "U22": (165.0, 91.5, 0.0), "C68": (165.0, 85.2, 0.0), "R70": (165.0, 98.0, 0.0),
    }
    for _comp in c:
        if _comp.ref in _pos_override:
            _comp.pcb_x, _comp.pcb_y, _comp.pcb_rot = _pos_override[_comp.ref]
    return c


# ---------------------------------------------------------------------------
# Schematic Generator (KiCad 8.0 S-expression)
# ---------------------------------------------------------------------------

def render_sheet_sch(
    sheet_name: str,
    title: str,
    root_uuid: str,
    sheet_uuid: str,
    comps: List[Component],
    sym_map: Dict[str, SymDef],
    notes: List[str],
) -> str:
    is_matrix = sheet_name == "07_Ultimate_Pack"
    paper_sz = "A2" if is_matrix else "A3"
    used_syms = sorted({comp.sym_name for comp in comps})
    parts = [
        '(kicad_sch (version 20231120) (generator "eeschema") (generator_version "8.0")',
        f'  (uuid "{sheet_uuid}")',
        f'  (paper "{paper_sz}")',
        '  (title_block',
        f'    (title "RoboESP-S3 v5.0 Pi-Hybrid (100x100mm) — {esc(title)}")',
        '    (date "2026-12-29")',
        '    (rev "5.0")',
        '    (comment 1 "Ultimate v4.0: ESP32-S3-N16R8 + 1.3in OLED + microSD + 8x I2C + Audio + CAN + IR + LoRa DNP + 4x MOSFET")',
        '    (comment 2 "Generated deterministically by scripts/generate_design.py (6-layer 100x100 mm)")',
        '  )',
        '  (lib_symbols',
    ]
    for sn in used_syms:
        sym_txt = render_symbol_sexp(sym_map[sn], lib_prefix="RoboESP:")
        parts.append("\n".join("    " + ln for ln in sym_txt.splitlines()))
    parts.append('  )')

    # Separate ICs/connectors from small passives for clean grid layout
    def snap(v: float) -> float:
        return round(v / 2.54) * 2.54

    placed: List[Tuple[Component, float, float]] = []
    if is_matrix:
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
            cx += 43.18
    else:
        big = [x for x in comps if len(sym_map[x.sym_name].pins) >= 3]
        small = [x for x in comps if len(sym_map[x.sym_name].pins) < 3]
        cx, cy = 55.88, 55.88
        row_max_h = 0.0
        for comp in big:
            sd = sym_map[comp.sym_name]
            w_span = sd.body_w + 48.26
            h_span = sd.body_h + 25.40
            if cx + w_span / 2.0 > 385.0:
                cx = 55.88
                cy += row_max_h + 15.24
                row_max_h = 0.0
            px = snap(cx + w_span / 2.0)
            py = snap(cy + sd.body_h / 2.0)
            placed.append((comp, px, py))
            cx += w_span + 10.16
            row_max_h = max(row_max_h, h_span)

        cy = max(cy + row_max_h + 12.7, 152.4)
        cx = 40.64
        for comp in small:
            if cx > 370.0:
                cx = 40.64
                cy += 20.32
            placed.append((comp, snap(cx), snap(cy)))
            cx += 40.64

    for comp, sx, sy in placed:
        sd = sym_map[comp.sym_name]
        inst_uuid = det_uuid(f"inst:{sheet_name}:{comp.ref}")
        dnp_flag = "yes" if comp.populate == "DNP" else "no"
        in_bom = "no" if comp.populate == "DNP" else "yes"
        parts.append(f'  (symbol (lib_id "RoboESP:{esc(comp.sym_name)}") (at {sx:.2f} {sy:.2f} 0) (unit 1)')
        parts.append(f'    (exclude_from_sim no) (in_bom {in_bom}) (on_board yes) (dnp {dnp_flag}) (fields_autoplaced yes)')
        parts.append(f'    (uuid "{inst_uuid}")')
        parts.append(f'    (property "Reference" "{esc(comp.ref)}" (at {sx:.2f} {sy - sd.body_h/2 - 2.54:.2f} 0) (effects (font (size 1.27 1.27))))')
        parts.append(f'    (property "Value" "{esc(comp.value)}" (at {sx:.2f} {sy + sd.body_h/2 + 2.54:.2f} 0) (effects (font (size 1.27 1.27))))')
        parts.append(f'    (property "Footprint" "{esc(comp.footprint)}" (at {sx:.2f} {sy:.2f} 0) (effects (font (size 1.27 1.27)) hide))')
        parts.append(f'    (property "LCSC" "{esc(comp.lcsc)}" (at {sx:.2f} {sy:.2f} 0) (effects (font (size 1.27 1.27)) hide))')
        for p in sd.pins:
            parts.append(f'    (pin "{esc(p.num)}" (uuid "{det_uuid(f"pin:{comp.ref}:{p.num}")}"))')
        parts.append(f'    (instances (project "RoboESP-S3" (path "/{root_uuid}/{sheet_uuid}" (reference "{esc(comp.ref)}") (unit 1))))')
        parts.append('  )')

        # Wire stub + global_label or no_connect at EXACT KiCad schematic coords (y inverted vs symbol y!)
        for p in sd.pins:
            rx, ry, _ = sd.pin_coords[p.num]
            wx = sx + rx
            wy = sy - ry  # KiCad symbol +Y is up; schematic +Y is down!
            net = comp.nets.get(p.num, "NC")
            if net == "NC":
                parts.append(f'  (no_connect (at {wx:.2f} {wy:.2f}) (uuid "{det_uuid(f"nc:{comp.ref}:{p.num}")}"))')
            else:
                stub = -5.08 if p.side == "L" else 5.08
                ex = wx + stub
                ey = wy
                rot = 180 if p.side == "L" else 0
                just = "right" if p.side == "L" else "left"
                parts.append(
                    f'  (wire (pts (xy {wx:.2f} {wy:.2f}) (xy {ex:.2f} {ey:.2f}))'
                    f' (stroke (width 0) (type default))'
                    f' (uuid "{det_uuid(f"w:{comp.ref}:{p.num}")}"))'
                )
                parts.append(
                    f'  (global_label "{esc(net)}" (shape bidirectional) (at {ex:.2f} {ey:.2f} {rot}) (fields_autoplaced yes)'
                    f' (effects (font (size 1.016 1.016)) (justify {just}))'
                    f' (uuid "{det_uuid(f"gl:{comp.ref}:{p.num}")}")'
                    f' (property "Intersheetrefs" "${{INTERSHEET_REFS}}" (at {ex:.2f} {ey:.2f} 0) (effects (font (size 1.016 1.016)) hide)))'
                )

    # Add engineering notes at bottom-left
    ny = 355.0 if is_matrix else 250.0
    for idx, note in enumerate(notes):
        parts.append(
            f'  (text "{esc(note)}" (exclude_from_sim no) (at 25.4 {ny + idx * 5.08:.2f} 0)'
            f' (effects (font (size 1.524 1.524)) (justify left))'
            f' (uuid "{det_uuid(f"note:{sheet_name}:{idx}")}"))'
        )

    parts.append(')')
    return "\n".join(parts) + "\n"


def render_root_sch(root_uuid: str, sheets: List[Tuple[str, str, str]]) -> str:
    parts = [
        '(kicad_sch (version 20231120) (generator "eeschema") (generator_version "8.0")',
        f'  (uuid "{root_uuid}")',
        '  (paper "A3")',
        '  (title_block',
        '    (title "RoboESP-S3 v5.0 Pi-Hybrid (100x100mm) — Peak Sanity Robotics & AI Controller (6-Layer)")',
        '    (date "2026-12-29")',
        '    (rev "5.0")',
        '    (comment 1 "Replaces ESP32 + L298N + TP4056 + 2S BMS + Buck + PCA9685 + PCA9555 + 8x8 RGB Matrix")',
        '    (comment 2 "96x66mm 6-layer PCB | N16R8 | OLED + microSD | 8x I2C | I2S Audio | CAN | IR | LoRa DNP | 4x MOSFET")',
        '  )',
        '  (lib_symbols)',
        '  (text "RoboESP-S3 v5.0 Pi-Hybrid (100x100mm) — Hierarchical Schematic Root" (exclude_from_sim no) (at 35.56 30.48 0) (effects (font (size 3.0 3.0) bold) (justify left)) (uuid "' + det_uuid("root:h1") + '"))',
        '  (text "Double-click any sub-sheet block below to inspect its full circuit. Cross-sheet connections use Global Labels." (exclude_from_sim no) (at 35.56 38.10 0) (effects (font (size 1.524 1.524)) (justify left)) (uuid "' + det_uuid("root:h2") + '"))',
    ]
    positions = [
        (25.40, 52.00), (118.00, 52.00), (210.60, 52.00), (303.20, 52.00),
        (25.40, 126.00), (118.00, 126.00), (210.60, 126.00),
    ]
    for (fname, title, suuid), (x, y) in zip(sheets, positions):
        parts.append(f'  (sheet (at {x:.2f} {y:.2f}) (size 82.00 48.00) (exclude_from_sim no) (in_bom yes) (on_board yes) (fields_autoplaced yes)')
        parts.append(f'    (stroke (width 0.254) (type solid)) (fill (color 255 255 230 1.0))')
        parts.append(f'    (uuid "{suuid}")')
        parts.append(f'    (property "Sheetname" "{esc(title)}" (at {x:.2f} {y - 2.0:.2f} 0) (effects (font (size 1.55 1.55) bold) (justify left bottom)))')
        parts.append(f'    (property "Sheetfile" "{esc(fname)}.kicad_sch" (at {x:.2f} {y + 50.00:.2f} 0) (effects (font (size 1.20 1.20)) (justify left top)))')
        parts.append(f'    (instances (project "RoboESP-S3" (path "/{root_uuid}" (page "{sheets.index((fname, title, suuid)) + 2}"))))')
        parts.append('  )')

    notes = [
        "KEY ULTIMATE v4.0 ARCHITECTURE & SAFEGUARDS:",
        "1. 6-LAYER PCB (96x66mm ENIG): F.Cu MCU/Power/Motors | In1+In4 solid GND | In2+In3 hidden signal/pwr | B.Cu OLED + Sensors + Audio + CAN + LoRa DNP + microSD.",
        "2. 9 UNIQUE I2C DEVICES (IO8/IO9): 0x20 PCA9555, 0x29 ToF, 0x3C OLED, 0x40 Servos(50Hz), 0x41 INA226, 0x42 Motors+Loads(1.5kHz), 0x51 RTC, 0x68 IMU, 0x76 BME280.",
        "3. ZERO JUMPERS! U22 (0x42, 1.5kHz) drives M1-M4 + 4x MOSFET loads; IO4-7 FREE on J19; IO47/48=HC-SR04; IO2/14=IR; IO15-18=Audio+CAN all simultaneously!",
        "4. ESP32-S3-WROOM-1-N16R8 (16MB Flash + 8MB Octal PSRAM); IO35-37 & IO45-46 NC; antenna keepout clear on ALL 6 layers; IP2326 DM/DP NC.",
        "5. Slim 8x WS2812B-2020-V6 RGB status strip (LD1-LD8) chains from D3 RGB_DO (zero extra pin!). 4x AO3400A MOSFET loads driven by PCA9685 PWM12-15.",
    ]
    for i, n in enumerate(notes):
        parts.append(f'  (text "{esc(n)}" (exclude_from_sim no) (at 25.40 {205.00 + i * 6.35:.2f} 0) (effects (font (size 1.45 1.45)) (justify left)) (uuid "{det_uuid(f"root:n:{i}")}"))')

    parts.append(')')
    return "\n".join(parts) + "\n"


# ---------------------------------------------------------------------------
# PCB Floorplan Generator (KiCad 8.0, 96x66 mm 4-layer w/ B.Cu 8x8 RGB Matrix)
# ---------------------------------------------------------------------------

def gen_fp_pads(pkg_type: str, net_id_map: Dict[str, int], nets: Dict[str, str], layer: str = "F.Cu") -> List[str]:
    def np(pin: str) -> str:
        nm = nets.get(pin, "NC")
        if nm == "NC" or nm not in net_id_map:
            return ""
        return f'(net {net_id_map[nm]} "{esc(nm)}")'

    sl = '"B.Cu" "B.Paste" "B.Mask"' if layer == "B.Cu" else '"F.Cu" "F.Paste" "F.Mask"'
    mx = -1.0 if layer == "B.Cu" else 1.0  # mirror X for back-side viewing convention

    pads: List[str] = []

    if pkg_type in ("r0603", "c0603"):
        pads.append(f'(pad "1" smd roundrect (at {-0.8*mx:.2f} 0) (size 0.9 0.95) (layers {sl}) (roundrect_rratio 0.25) {np("1")})')
        pads.append(f'(pad "2" smd roundrect (at {0.8*mx:.2f} 0) (size 0.9 0.95) (layers {sl}) (roundrect_rratio 0.25) {np("2")})')
    elif pkg_type == "c0805":
        pads.append(f'(pad "1" smd roundrect (at {-1.0*mx:.2f} 0) (size 1.15 1.35) (layers {sl}) (roundrect_rratio 0.25) {np("1")})')
        pads.append(f'(pad "2" smd roundrect (at {1.0*mx:.2f} 0) (size 1.15 1.35) (layers {sl}) (roundrect_rratio 0.25) {np("2")})')
    elif pkg_type == "r1206":
        pads.append(f'(pad "1" smd roundrect (at {-1.5*mx:.2f} 0) (size 1.2 1.8) (layers {sl}) (roundrect_rratio 0.2) {np("1")})')
        pads.append(f'(pad "2" smd roundrect (at {1.5*mx:.2f} 0) (size 1.2 1.8) (layers {sl}) (roundrect_rratio 0.2) {np("2")})')
    elif pkg_type == "sma":
        pads.append(f'(pad "1" smd roundrect (at {-2.0*mx:.2f} 0) (size 1.8 1.6) (layers {sl}) (roundrect_rratio 0.15) {np("1")})')
        pads.append(f'(pad "2" smd roundrect (at {2.0*mx:.2f} 0) (size 1.8 1.6) (layers {sl}) (roundrect_rratio 0.15) {np("2")})')
    elif pkg_type == "ind_6x6":
        pads.append(f'(pad "1" smd roundrect (at -2.6 0) (size 2.0 4.2) (layers {sl}) (roundrect_rratio 0.1) {np("1")})')
        pads.append(f'(pad "2" smd roundrect (at 2.6 0) (size 2.0 4.2) (layers {sl}) (roundrect_rratio 0.1) {np("2")})')
    elif pkg_type == "ind_4x4":
        pads.append(f'(pad "1" smd roundrect (at -1.55 0) (size 1.2 3.6) (layers {sl}) (roundrect_rratio 0.1) {np("1")})')
        pads.append(f'(pad "2" smd roundrect (at 1.55 0) (size 1.2 3.6) (layers {sl}) (roundrect_rratio 0.1) {np("2")})')
    elif pkg_type == "cap_elec_8":
        pads.append(f'(pad "1" thru_hole rect (at -1.75 0) (size 1.8 1.8) (drill 0.9) (layers "*.Cu" "*.Mask") {np("1")})')
        pads.append(f'(pad "2" thru_hole circle (at 1.75 0) (size 1.8 1.8) (drill 0.9) (layers "*.Cu" "*.Mask") {np("2")})')
    elif pkg_type == "cap_smd_6x5":
        # Low-profile 6.3x5.4mm SMD aluminum polymer / electrolytic (KiCad CP_Elec_6.3x5.4)
        pads.append(f'(pad "1" smd roundrect (at {-2.75*mx:.2f} 0) (size 2.6 1.6) (layers {sl}) (roundrect_rratio 0.15) {np("1")})')
        pads.append(f'(pad "2" smd roundrect (at {2.75*mx:.2f} 0) (size 2.6 1.6) (layers {sl}) (roundrect_rratio 0.15) {np("2")})')
    elif pkg_type == "microsd_spi":
        # TF-01A push-push microSD slot on B.Cu: card mouth faces -X (left edge), 8 signal pins along inner edge + 2 shield tabs
        for i in range(8):
            py = -3.85 + i * 1.10
            pads.append(f'(pad "{i+1}" smd roundrect (at {5.8*(-mx):.2f} {py:.2f}) (size 1.6 0.68) (layers {sl}) (roundrect_rratio 0.15) {np(str(i+1))})')
        pads.append(f'(pad "9" smd roundrect (at {5.8*(-mx):.2f} 5.10) (size 1.4 0.85) (layers {sl}) (roundrect_rratio 0.15) {np("9")})')
        pads.append(f'(pad "10" smd roundrect (at {-1.8*(-mx):.2f} -6.50) (size 2.2 1.4) (layers {sl}) (roundrect_rratio 0.15) {np("10")})')
        pads.append(f'(pad "10" smd roundrect (at {-1.8*(-mx):.2f} 6.50) (size 2.2 1.4) (layers {sl}) (roundrect_rratio 0.15) {np("10")})')
    elif pkg_type == "vssop10":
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
    elif pkg_type == "sot23":
        pads.append(f'(pad "1" smd roundrect (at -0.95 1.0) (size 0.65 0.9) (layers {sl}) (roundrect_rratio 0.2) {np("1")})')
        pads.append(f'(pad "2" smd roundrect (at 0.95 1.0) (size 0.65 0.9) (layers {sl}) (roundrect_rratio 0.2) {np("2")})')
        pads.append(f'(pad "3" smd roundrect (at 0.0 -1.0) (size 0.65 0.9) (layers {sl}) (roundrect_rratio 0.2) {np("3")})')
    elif pkg_type == "sot23_5":
        for idx, (px, py) in enumerate([(-0.95, 1.3), (0.0, 1.3), (0.95, 1.3), (0.95, -1.3), (-0.95, -1.3)], 1):
            pads.append(f'(pad "{idx}" smd roundrect (at {px} {py}) (size 0.6 1.05) (layers {sl}) (roundrect_rratio 0.2) {np(str(idx))})')
    elif pkg_type == "sot23_6":
        for idx, (px, py) in enumerate([(-0.95, 1.3), (0.0, 1.3), (0.95, 1.3), (0.95, -1.3), (0.0, -1.3), (-0.95, -1.3)], 1):
            pads.append(f'(pad "{idx}" smd roundrect (at {px} {py}) (size 0.6 1.05) (layers {sl}) (roundrect_rratio 0.2) {np(str(idx))})')
    elif pkg_type == "soic8_ep":
        for i in range(4):
            pads.append(f'(pad "{i+1}" smd roundrect (at -2.47 {-1.905 + i*1.27:.3f}) (size 1.5 0.6) (layers {sl}) (roundrect_rratio 0.2) {np(str(i+1))})')
        for i in range(4):
            pads.append(f'(pad "{8-i}" smd roundrect (at 2.47 {-1.905 + i*1.27:.3f}) (size 1.5 0.6) (layers {sl}) (roundrect_rratio 0.2) {np(str(8-i))})')
        pads.append(f'(pad "9" smd rect (at 0 0) (size 2.3 3.0) (layers {sl}) {np("9")})')
    elif pkg_type == "soic8":
        for i in range(4):
            pads.append(f'(pad "{i+1}" smd roundrect (at -2.47 {-1.905 + i*1.27:.3f}) (size 1.5 0.6) (layers {sl}) (roundrect_rratio 0.2) {np(str(i+1))})')
        for i in range(4):
            pads.append(f'(pad "{8-i}" smd roundrect (at 2.47 {-1.905 + i*1.27:.3f}) (size 1.5 0.6) (layers {sl}) (roundrect_rratio 0.2) {np(str(8-i))})')
    elif pkg_type == "htssop16":
        for i in range(8):
            pads.append(f'(pad "{i+1}" smd roundrect (at -2.95 {-2.275 + i*0.65:.3f}) (size 1.45 0.4) (layers {sl}) (roundrect_rratio 0.2) {np(str(i+1))})')
        for i in range(8):
            pads.append(f'(pad "{16-i}" smd roundrect (at 2.95 {-2.275 + i*0.65:.3f}) (size 1.45 0.4) (layers {sl}) (roundrect_rratio 0.2) {np(str(16-i))})')
        pads.append(f'(pad "17" smd rect (at 0 0) (size 2.8 4.4) (layers {sl}) {np("17")})')
    elif pkg_type == "tssop24":
        for i in range(12):
            pads.append(f'(pad "{i+1}" smd roundrect (at -2.95 {-3.575 + i*0.65:.3f}) (size 1.45 0.4) (layers {sl}) (roundrect_rratio 0.2) {np(str(i+1))})')
        for i in range(12):
            pads.append(f'(pad "{24-i}" smd roundrect (at 2.95 {-3.575 + i*0.65:.3f}) (size 1.45 0.4) (layers {sl}) (roundrect_rratio 0.2) {np(str(24-i))})')
    elif pkg_type == "tssop28":
        for i in range(14):
            pads.append(f'(pad "{i+1}" smd roundrect (at -2.95 {-4.225 + i*0.65:.3f}) (size 1.45 0.4) (layers {sl}) (roundrect_rratio 0.2) {np(str(i+1))})')
        for i in range(14):
            pads.append(f'(pad "{28-i}" smd roundrect (at 2.95 {-4.225 + i*0.65:.3f}) (size 1.45 0.4) (layers {sl}) (roundrect_rratio 0.2) {np(str(28-i))})')
    elif pkg_type == "qfn24_4x4":
        for i in range(6):
            pads.append(f'(pad "{i+1}" smd roundrect (at -1.95 {-1.25 + i*0.5:.2f}) (size 0.8 0.28) (layers {sl}) (roundrect_rratio 0.2) {np(str(i+1))})')
        for i in range(6):
            pads.append(f'(pad "{i+7}" smd roundrect (at {-1.25 + i*0.5:.2f} 1.95) (size 0.28 0.8) (layers {sl}) (roundrect_rratio 0.2) {np(str(i+7))})')
        for i in range(6):
            pads.append(f'(pad "{i+13}" smd roundrect (at 1.95 {1.25 - i*0.5:.2f}) (size 0.8 0.28) (layers {sl}) (roundrect_rratio 0.2) {np(str(i+13))})')
        for i in range(6):
            pads.append(f'(pad "{i+19}" smd roundrect (at {1.25 - i*0.5:.2f} -1.95) (size 0.28 0.8) (layers {sl}) (roundrect_rratio 0.2) {np(str(i+19))})')
        if "25" in nets:
            pads.append(f'(pad "25" smd rect (at 0 0) (size 2.5 2.5) (layers {sl}) {np("25")})')
    elif pkg_type == "wroom1":
        # ESP32-S3-WROOM-1: 18x25.5mm, antenna end up (-Y). Pads 1-14 left, 15-26 bottom, 27-40 right, 41 EPAD
        for i in range(14):
            pads.append(f'(pad "{i+1}" smd rect (at -8.75 {-5.46 + i*1.27:.3f}) (size 1.5 0.9) (layers {sl}) {np(str(i+1))})')
        for i in range(12):
            pads.append(f'(pad "{i+15}" smd rect (at {-6.985 + i*1.27:.3f} 12.75) (size 0.9 1.5) (layers {sl}) {np(str(i+15))})')
        for i in range(14):
            pads.append(f'(pad "{40-i}" smd rect (at 8.75 {-5.46 + i*1.27:.3f}) (size 1.5 0.9) (layers {sl}) {np(str(40-i))})')
        pads.append(f'(pad "41" smd rect (at -1.5 1.8) (size 3.9 3.9) (layers {sl}) {np("41")})')
    elif pkg_type == "usbc16":
        pin_list = [
            ("A1B12", -3.2), ("A4B9", -2.4), ("B8", -1.75), ("A5", -1.25), ("B7", -0.75), ("A6", -0.25),
            ("A7", 0.25), ("B6", 0.75), ("A8", 1.25), ("B5", 1.75), ("B4A9", 2.4), ("B1A12", 3.2),
        ]
        for pn, px in pin_list:
            pads.append(f'(pad "{pn}" smd roundrect (at {px} -3.6) (size 0.35 1.15) (layers {sl}) (roundrect_rratio 0.2) {np(pn)})')
        for pn, px, py in [("S1", -4.32, -2.5), ("S2", 4.32, -2.5), ("S3", -4.32, 1.5), ("S4", 4.32, 1.5)]:
            pads.append(f'(pad "{pn}" thru_hole oval (at {px} {py}) (size 1.1 2.0) (drill oval 0.6 1.5) (layers "*.Cu" "*.Mask") {np(pn)})')
    elif pkg_type == "ws2812_2020":
        for pn, px, py in [("1", -0.9, -0.55), ("2", 0.9, -0.55), ("3", 0.9, 0.55), ("4", -0.9, 0.55)]:
            pads.append(f'(pad "{pn}" smd rect (at {px*mx:.2f} {py:.2f}) (size 0.7 0.65) (layers {sl}) {np(pn)})')
    elif pkg_type == "sw_tact":
        pads.append(f'(pad "1" smd rect (at -2.25 0) (size 1.2 1.4) (layers {sl}) {np("1")})')
        pads.append(f'(pad "2" smd rect (at 2.25 0) (size 1.2 1.4) (layers {sl}) {np("2")})')
    elif pkg_type == "sw_slide":
        pads.append(f'(pad "1" smd rect (at -2.5 0) (size 1.0 1.4) (layers {sl}) {np("1")})')
        pads.append(f'(pad "2" smd rect (at 0.0 0) (size 1.0 1.4) (layers {sl}) {np("2")})')
    elif pkg_type == "sj2":
        sm = '"B.Cu" "B.Mask"' if layer == "B.Cu" else '"F.Cu" "F.Mask"'
        pads.append(f'(pad "1" smd rect (at -0.65 0) (size 1.0 1.4) (layers {sm}) {np("1")})')
        pads.append(f'(pad "2" smd rect (at 0.65 0) (size 1.0 1.4) (layers {sm}) {np("2")})')
    elif pkg_type == "tp":
        sm = '"B.Cu" "B.Mask"' if layer == "B.Cu" else '"F.Cu" "F.Mask"'
        pads.append(f'(pad "1" smd circle (at 0 0) (size 1.0 1.0) (layers {sm}) {np("1")})')
    elif pkg_type == "term2_35":
        pads.append(f'(pad "1" thru_hole rect (at 0 -2.54) (size 2.4 2.4) (drill 1.2) (layers "*.Cu" "*.Mask") {np("1")})')
        pads.append(f'(pad "2" thru_hole circle (at 0 2.54) (size 2.4 2.4) (drill 1.2) (layers "*.Cu" "*.Mask") {np("2")})')
    elif pkg_type == "jst_xh_3":
        for i in range(3):
            sh = "rect" if i == 0 else "circle"
            pads.append(f'(pad "{i+1}" thru_hole {sh} (at {-2.5 + i*2.5:.2f} 0) (size 1.7 1.7) (drill 0.9) (layers "*.Cu" "*.Mask") {np(str(i+1))})')
    elif pkg_type == "jst_ph_4":
        for i in range(4):
            sh = "rect" if i == 0 else "circle"
            pads.append(f'(pad "{i+1}" thru_hole {sh} (at 0 {-3.0 + i*2.0:.2f}) (size 1.4 1.4) (drill 0.8) (layers "*.Cu" "*.Mask") {np(str(i+1))})')
    elif pkg_type == "jst_sh_4":
        for i in range(4):
            pads.append(f'(pad "{i+1}" smd rect (at {-1.5 + i*1.0:.2f} 0) (size 0.6 1.55) (layers {sl}) {np(str(i+1))})')
    elif pkg_type in ("hdr1x2_254", "hdr1x3_254", "hdr1x4_254"):
        n = int(pkg_type[5])
        for i in range(n):
            sh = "rect" if i == 0 else "circle"
            pads.append(f'(pad "{i+1}" thru_hole {sh} (at 0 {-(n-1)*1.27 + i*2.54:.2f}) (size 1.7 1.7) (drill 1.0) (layers "*.Cu" "*.Mask") {np(str(i+1))})')
    elif pkg_type.startswith("hdr2x") and pkg_type.endswith("_254"):
        rows = int(pkg_type[5:-4])
        y0 = -(rows - 1) * 1.27
        for i in range(rows):
            for col in range(2):
                pn = i * 2 + col + 1
                sh = "rect" if pn == 1 else "circle"
                pads.append(f'(pad "{pn}" thru_hole {sh} (at {-1.27 + col*2.54:.2f} {y0 + i*2.54:.2f}) (size 1.7 1.7) (drill 1.0) (layers "*.Cu" "*.Mask") {np(str(pn))})')
    return pads


def render_pcb(comps: List[Component]) -> str:
    # Collect sorted nets
    net_names = sorted({n for comp in comps for n in comp.nets.values() if n != "NC"})
    net_id_map = {n: idx + 1 for idx, n in enumerate(net_names)}

    lines = [
        '(kicad_pcb (version 20240108) (generator "pcbnew") (generator_version "8.0")',
        '  (general (thickness 1.6) (legacy_teardrops no))',
        '  (paper "A4")',
        '  (layers',
        '    (0 "F.Cu" signal)',
        '    (1 "In1.Cu" power "GND")',
        '    (2 "In2.Cu" signal "SIG1")',
        '    (3 "In3.Cu" signal "PWR_SIG")',
        '    (4 "In4.Cu" power "GND")',
        '    (31 "B.Cu" signal)',
        '    (32 "B.Adhes" user "B.Adhesive")',
        '    (33 "F.Adhes" user "F.Adhesive")',
        '    (34 "B.Paste" user)',
        '    (35 "F.Paste" user)',
        '    (36 "B.SilkS" user "B.Silkscreen")',
        '    (37 "F.SilkS" user "F.Silkscreen")',
        '    (38 "B.Mask" user)',
        '    (39 "F.Mask" user)',
        '    (40 "Dwgs.User" user "User.Drawings")',
        '    (41 "Cmts.User" user "User.Comments")',
        '    (42 "Eco1.User" user "User.Eco1")',
        '    (43 "Eco2.User" user "User.Eco2")',
        '    (44 "Edge.Cuts" user)',
        '    (45 "Margin" user)',
        '    (46 "B.CrtYd" user "B.Courtyard")',
        '    (47 "F.CrtYd" user "F.Courtyard")',
        '    (48 "B.Fab" user)',
        '    (49 "F.Fab" user)',
        '  )',
        '  (setup (pad_to_mask_clearance 0.05)',
        '    (stackup',
        '      (layer "F.SilkS" (type "Top Silk Screen"))',
        '      (layer "F.Mask" (type "Top Solder Mask") (thickness 0.01) (color "Black"))',
        '      (layer "F.Cu" (type "copper") (thickness 0.035))',
        '      (layer "dielectric 1" (type "prepreg") (thickness 0.10) (material "FR4") (epsilon_r 4.5) (loss_tangent 0.02))',
        '      (layer "In1.Cu" (type "copper") (thickness 0.0175))',
        '      (layer "dielectric 2" (type "core") (thickness 0.55) (material "FR4") (epsilon_r 4.5) (loss_tangent 0.02))',
        '      (layer "In2.Cu" (type "copper") (thickness 0.0175))',
        '      (layer "dielectric 3" (type "prepreg") (thickness 0.10) (material "FR4") (epsilon_r 4.5) (loss_tangent 0.02))',
        '      (layer "In3.Cu" (type "copper") (thickness 0.0175))',
        '      (layer "dielectric 4" (type "core") (thickness 0.55) (material "FR4") (epsilon_r 4.5) (loss_tangent 0.02))',
        '      (layer "In4.Cu" (type "copper") (thickness 0.0175))',
        '      (layer "dielectric 5" (type "prepreg") (thickness 0.10) (material "FR4") (epsilon_r 4.5) (loss_tangent 0.02))',
        '      (layer "B.Cu" (type "copper") (thickness 0.035))',
        '      (layer "B.Mask" (type "Bottom Solder Mask") (thickness 0.01) (color "Black"))',
        '      (layer "B.SilkS" (type "Bottom Silk Screen"))',
        '      (copper_finish "ENIG")',
        '    )',
        '    (pcbplotparams (layerselection 0x00010fc_ffffffff) (plot_on_all_layers_selection 0x0000000_00000000))',
        '  )',
        '  (net 0 "")',
    ]
    for nm, nid in net_id_map.items():
        lines.append(f'  (net {nid} "{esc(nm)}")')

    # Board outline: 96 x 66 mm at (100, 70) .. (196, 136)
    lines.append(f'  (gr_rect (start 100 70) (end 200 170) (stroke (width 0.15) (type solid)) (fill none) (layer "Edge.Cuts") (uuid "{det_uuid("pcb:edge")}" ))')

    # Front silkscreen labels (positioned clear of headers & pads!)
    silk_texts = [
        (148.0, 125.0, "ROBOESP-S3 v5.0 PI-HYBRID | 100x100mm 6-LAYER", 0.9),
        (106.5, 79.5, "USB-C 5V", 0.8),
        (117.5, 72.2, "DEVKIT GPIO (2x8)", 0.7),
        (176.5, 72.2, "PCA9555 GPIO (2x10)", 0.7),
        (107.0, 111.5, "2S CHARGER", 0.75),
        (115.0, 130.8, "2S BMS", 0.72),
        (125.5, 90.6, "PCA9685", 0.62),
        (134.8, 93.6, "PCA9555", 0.62),
        (151.8, 114.8, "5V/3.3V BUCKS", 0.68),
        (179.5, 81.8, "DRV1 M1-M2", 0.72),
        (179.5, 100.8, "DRV2 M3-M4", 0.72),
        (134.5, 126.0, "S1  S2  S3  S4", 0.72),
        (153.5, 126.0, "PWM4-15 (2x7)", 0.7),
        (169.5, 127.8, "HC-SR04", 0.68),
        (181.5, 124.0, "ENC L/R", 0.7),
        (107.5, 113.5, "2S B- BM B+", 0.7),
        (171.0, 83.6, "UART0", 0.66),
    ]
    for idx, (tx, ty, txt, sz) in enumerate(silk_texts):
        lines.append(
            f'  (gr_text "{esc(txt)}" (at {tx} {ty} 0) (layer "F.SilkS") (uuid "{det_uuid(f"silk:{idx}")}")'
            f' (effects (font (size {sz} {sz}) (thickness 0.14))))'
        )

    # Back silkscreen labels for Ultimate v4.0 Pack (mirrored flag for KiCad B.SilkS)
    back_texts = [
        (140.0, 102.0, "1.3\" OLED BAY (I2C 0x3C)", 0.85),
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
        (151.25, 126.2, "ROBOESP-S3 v5.0 PI-HYBRID | 100x100mm 6-LAYER", 0.68),
    ]
    for idx, (tx, ty, txt, sz) in enumerate(back_texts):
        lines.append(
            f'  (gr_text "{esc(txt)}" (at {tx} {ty} 0) (layer "B.SilkS") (uuid "{det_uuid(f"bsilk:{idx}")}")'
            f' (effects (font (size {sz} {sz}) (thickness 0.14)) (justify mirror)))'
        )

    lines.append(f'  (gr_rect (start 122.5 85.0) (end 157.5 115.5) (stroke (width 0.15) (type dash)) (fill none) (layer "B.SilkS") (uuid "{det_uuid("bsilk:oled_bay")}"))')
    lines.append(f'  (gr_rect (start 117.5 140.0) (end 182.5 170.0) (stroke (width 0.18) (type dash)) (fill none) (layer "F.SilkS") (uuid "{det_uuid("fsilk:pi_bay")}"))')
    lines.append(f'  (gr_text "RASPBERRY PI ZERO 2 W / PI 4 / PI 5 DOCK (40-PIN GPIO) | +5V_PI 5A RAIL" (at 150.0 154.0 0) (layer "F.SilkS") (uuid "{det_uuid("fsilk:pi_lbl")}") (effects (font (size 0.85 0.85) (thickness 0.14))))')
    lines.append(f'  (gr_text "PI 5V/5A BUCK" (at 109.5 141.2 0) (layer "F.SilkS") (uuid "{det_uuid("fsilk:pibuck_lbl")}") (effects (font (size 0.72 0.72) (thickness 0.14))))')
    # 4x M3 Outer Corner Mounting Holes (100x100mm board -> 91x91mm pitch)
    for idx, (hx, hy) in enumerate([(104.5, 74.5), (195.5, 74.5), (104.5, 165.5), (195.5, 165.5)], 1):
        lines.append(f'  (footprint "MountingHole:MountingHole_3.2mm_M3" (layer "F.Cu") (uuid "{det_uuid(f"mh:{idx}")}") (at {hx} {hy})')
        lines.append(f'    (property "Reference" "H{idx}" (at 0 -3.2 0) (layer "F.SilkS") (effects (font (size 0.8 0.8))))')
        lines.append(f'    (property "Value" "M3" (at 0 3.2 0) (layer "F.Fab") (effects (font (size 0.8 0.8))))')
        lines.append('    (pad "" np_thru_hole circle (at 0 0) (size 3.2 3.2) (drill 3.2) (layers "*.Cu" "*.Mask"))')
        lines.append('  )')
    # 4x M2.5 Raspberry Pi Zero 2 W exact mounting holes (58 x 23 mm pitch, centered at x=150.0, y=155.0)
    for idx, (hx, hy) in enumerate([(121.0, 143.5), (179.0, 143.5), (121.0, 166.5), (179.0, 166.5)], 5):
        lines.append(f'  (footprint "MountingHole:MountingHole_2.7mm_M2.5" (layer "F.Cu") (uuid "{det_uuid(f"mh:{idx}")}") (at {hx} {hy})')
        lines.append(f'    (property "Reference" "H{idx}" (at 0 -2.6 0) (layer "F.SilkS") (effects (font (size 0.65 0.65))))')
        lines.append(f'    (property "Value" "M2.5_PI" (at 0 2.6 0) (layer "F.Fab") (effects (font (size 0.65 0.65))))')
        lines.append('    (pad "" np_thru_hole circle (at 0 0) (size 2.7 2.7) (drill 2.7) (layers "*.Cu" "*.Mask"))')
        lines.append('  )')

    # Antenna keepout zone on ALL 6 layers under ESP32-S3-WROOM-1 PCB antenna
    lines.append(f'  (zone (net 0) (net_name "") (layers "F.Cu" "In1.Cu" "In2.Cu" "In3.Cu" "In4.Cu" "B.Cu") (uuid "{det_uuid("pcb:ant_keepout")}") (name "ESP32_ANT_KEEPOUT")')
    lines.append('    (hatch edge 0.5)')
    lines.append('    (connect_pads (clearance 0))')
    lines.append('    (min_thickness 0.25)')
    lines.append('    (keepout (tracks not_allowed) (vias not_allowed) (pads not_allowed) (copperpour not_allowed) (footprints not_allowed))')
    lines.append('    (fill (thermal_gap 0.5) (thermal_bridge_width 0.5))')
    lines.append('    (polygon (pts (xy 139.0 66.0) (xy 157.0 66.0) (xy 157.0 74.0) (xy 139.0 74.0)))')
    lines.append('  )')

    # Place all component footprints (F.Cu and B.Cu)
    for comp in comps:
        pads = gen_fp_pads(comp.pkg_type, net_id_map, comp.nets, layer=comp.layer)
        silk_layer = "B.SilkS" if comp.layer == "B.Cu" else "F.SilkS"
        fab_layer = "B.Fab" if comp.layer == "B.Cu" else "F.Fab"
        mirror_txt = " (justify mirror)" if comp.layer == "B.Cu" else ""
        ref_sz = 0.45 if comp.ref.startswith("LD") else 0.7
        ref_dy = -1.35 if comp.ref.startswith("LD") else -1.8
        lines.append(f'  (footprint "{esc(comp.footprint)}" (layer "{comp.layer}") (uuid "{det_uuid(f"fp:{comp.ref}")}") (at {comp.pcb_x:.2f} {comp.pcb_y:.2f} {comp.pcb_rot:.1f})')
        lines.append(f'    (property "Reference" "{esc(comp.ref)}" (at 0 {ref_dy} 0) (layer "{silk_layer}") (effects (font (size {ref_sz} {ref_sz}) (thickness 0.1)){mirror_txt}))')
        lines.append(f'    (property "Value" "{esc(comp.value)}" (at 0 1.8 0) (layer "{fab_layer}") (effects (font (size 0.55 0.55) (thickness 0.1)){mirror_txt}))')
        for p in pads:
            lines.append("    " + p)
        lines.append('  )')

    lines.append(')')
    return "\n".join(lines) + "\n"


def render_kicad_pro() -> str:
    proj = {
        "board": {"3dviewports": [], "design_settings": {"defaults": {"board_outline_line_width": 0.15}}},
        "libraries": {"pinned_footprint_libs": [], "pinned_symbol_libs": ["RoboESP-S3"]},
        "meta": {"filename": "RoboESP-S3.kicad_pro", "version": 1},
        "net_settings": {
            "classes": [
                {"name": "Default", "track_width": 0.22, "clearance": 0.2, "via_diameter": 0.6, "via_drill": 0.3},
                {"name": "Power_VMOT", "track_width": 1.2, "clearance": 0.25, "via_diameter": 0.8, "via_drill": 0.4},
                {"name": "Power_5V_3V3", "track_width": 0.6, "clearance": 0.2, "via_diameter": 0.6, "via_drill": 0.3},
                {"name": "USB_Diff", "track_width": 0.28, "clearance": 0.2, "via_diameter": 0.6, "via_drill": 0.3},
            ],
            "meta": {"version": 3},
        },
        "schematic": {"legacy_lib_dir": "", "legacy_lib_list": []},
        "sheets": [
            [det_uuid("root"), ""],
            [det_uuid("sheet:01_MCU_USB"), "01_MCU_USB"],
            [det_uuid("sheet:02_Battery_Charger_BMS"), "02_Battery_Charger_BMS"],
            [det_uuid("sheet:03_Power_Rails"), "03_Power_Rails"],
            [det_uuid("sheet:04_Motor_Drivers"), "04_Motor_Drivers"],
            [det_uuid("sheet:05_Sensors_IO"), "05_Sensors_IO"],
            [det_uuid("sheet:06_GPIO_PWM_Exp"), "06_GPIO_PWM_Exp"],
            [det_uuid("sheet:07_Ultimate_Pack"), "07_Ultimate_Pack"],
        ],
    }
    return json.dumps(proj, indent=2) + "\n"


def render_sym_lib_table() -> str:
    return (
        '(sym_lib_table\n'
        '  (version 7)\n'
        '  (lib (name "RoboESP-S3")(type "KiCad")(uri "${KIPRJMOD}/RoboESP-S3.kicad_sym")(options "")(descr "Local RoboESP-S3 symbols"))\n'
        ')\n'
    )


def compute_calculations() -> Dict[str, dict]:
    vref_tps = 0.596
    r23, r24 = 100e3, 13.3e3
    vout_5v = vref_tps * (1 + r23 / r24)

    vref_sy = 0.600
    r25, r26 = 100e3, 22.1e3
    vout_3v3 = vref_sy * (1 + r25 / r26)

    ichg_a = 90000.0 / 100e3
    pin_chg_5v_a = (8.4 * ichg_a) / (5.0 * 0.92)

    r_top_bat, r_bot_bat = 100e3, 33e3
    adc_ratio = r_bot_bat / (r_top_bat + r_bot_bat)
    vadc_8v4 = 8.4 * adc_ratio
    vadc_6v0 = 6.0 * adc_ratio

    r_echo_top, r_echo_bot = 10e3, 15e3
    v_echo_3v = 5.0 * r_echo_bot / (r_echo_top + r_echo_bot)

    i_chop_a = 0.20 / 0.10
    bms_oc_trip_typ_a = 0.20 / (2 * (0.026 / 2.0))

    # Slim 8-LED WS2812B-2020-V6 RGB status strip (~35 mA full white per LED)
    mat_full_white_a = 8 * 0.035
    mat_25pct_a = mat_full_white_a * 0.25
    ina_imax_a = 0.08192 / 0.020
    vout_pi5 = 0.800 * (1 + 100e3 / 18.7e3)

    return {
        "buck_5v": {"vout_v": round(vout_5v, 3), "r_top_ohm": r23, "r_bot_ohm": r24, "target_v": 5.08, "uvlo_start_v": 6.74, "uvlo_stop_v": 5.83},
        "buck_3v3": {"vout_v": round(vout_3v3, 3), "r_top_ohm": r25, "r_bot_ohm": r26, "target_v": 3.30},
        "charger_ip2326": {"ichg_a": round(ichg_a, 2), "riset_ohm": 100e3, "est_5v_input_a": round(pin_chg_5v_a, 2), "cv_v": 8.40},
        "vbat_adc": {"ratio": round(adc_ratio, 5), "vadc_at_8v4": round(vadc_8v4, 3), "vadc_at_6v0": round(vadc_6v0, 3)},
        "ultrasonic_divider": {"v_echo_out_v": round(v_echo_3v, 3), "r_top_ohm": r_echo_top, "r_bot_ohm": r_echo_bot},
        "drv8833_ichop": {"i_chop_a": round(i_chop_a, 2), "rsense_ohm": 0.10},
        "bms_hy2120": {"ov_cell_v": 4.28, "uv_cell_v": 2.90, "oc_trip_est_a": round(bms_oc_trip_typ_a, 1), "mosfets": "4x AO3400A (2P+2P)"},
        "rgb_status_bar": {"pixels": 8, "grid": "1x8", "ic": "WS2812B-2020-V6", "full_white_a": round(mat_full_white_a, 2), "cap_25pct_a": round(mat_25pct_a, 2)},
        "ina226_shunt": {"r_shunt_ohm": 0.020, "imax_a": round(ina_imax_a, 2), "lsb_ma": 0.125},
        "pi5_buck": {"vout_v": round(vout_pi5, 3), "imax_a": 5.0, "ic": "TPS54531DDAR"},
    }


def main() -> None:
    for d in (KICAD_DIR, MFG_DIR, DOCS_DIR):
        d.mkdir(parents=True, exist_ok=True)

    sym_map = build_symbol_defs()
    comps = build_components()
    calcs = compute_calculations()

    # 1. Custom symbol library
    sym_lib = ['(kicad_symbol_lib (version 20231120) (generator "kicad_symbol_editor")']
    for name in sorted(sym_map):
        sym_lib.append("\n".join("  " + ln for ln in render_symbol_sexp(sym_map[name]).splitlines()))
    sym_lib.append(')')
    (KICAD_DIR / "RoboESP-S3.kicad_sym").write_text("\n".join(sym_lib) + "\n", encoding="utf-8")

    # 2. Hierarchical schematics
    root_uuid = det_uuid("root")
    sheets = [
        ("01_MCU_USB", "MCU & Native USB-C", det_uuid("sheet:01_MCU_USB")),
        ("02_Battery_Charger_BMS", "2S Charger (IP2326) & BMS", det_uuid("sheet:02_Battery_Charger_BMS")),
        ("03_Power_Rails", "5V & 3.3V Buck Rails", det_uuid("sheet:03_Power_Rails")),
        ("04_Motor_Drivers", "Quad H-Bridge Motor Drivers", det_uuid("sheet:04_Motor_Drivers")),
        ("05_Sensors_IO", "Sensors, Servos & I/O", det_uuid("sheet:05_Sensors_IO")),
        ("06_GPIO_PWM_Exp", "PCA9685 PWM & PCA9555 GPIO Exp", det_uuid("sheet:06_GPIO_PWM_Exp")),
        ("07_Ultimate_Pack", "Ultimate Pack: OLED, Sensors, Audio, CAN, LoRa DNP", det_uuid("sheet:07_Ultimate_Pack")),
    ]
    sheet_notes = {
        "01_MCU_USB": [
            "Notes: Native USB on IO19 (D-) / IO20 (D+) eliminates CP2102/CH340. 5.1k CC1/CC2 pull-downs lock USB-C PD to 5V.",
            "IO35-37 left NC for N16R8 Octal PSRAM compatibility. IO45/IO46 floating. Buzzer removed in v2.0 -> IO21 drives back RGB matrix.",
        ],
        "02_Battery_Charger_BMS": [
            "Notes: IP2326 DM/DP intentionally NC so USB-C stays at 5V (never negotiates 7-9V QC!). ISET=100k -> 0.9A charge (~1.6A @ 5V).",
            "HY2120-CB + 4x AO3400A (2P+2P) cuts shorts in 250us; ~7.7A OC trip. Verify LED1 polarity on IP2326 v1.0 PDF Fig.1.",
        ],
        "03_Power_Rails": [
            "Notes: TPS54302 -> 5.077V (R23=100k, R24=13.3k, C19=75pF). UVLO start 6.74V / stop 5.83V protects 2S pack.",
            "SS34 diode-OR feeds V_LOGIC_5V from USB VBUS or +5V_BUCK so USB flashing works safely with battery OFF.",
        ],
        "04_Motor_Drivers": [
            "Notes: Populate U6 only for 2WD or U6+U7 for 4WD / 2 steppers. R30-R33 = 0.1R -> 2.0A peak chopping limit.",
            "Keep 470uF/16V bulk caps (C31/C35) + 100nF (C32/C36) right at VM pins. Tie driver PGND to In1.Cu star ground.",
        ],
        "05_Sensors_IO": [
            "Notes: MPU-6050 EPAD must NOT be soldered (per datasheet); RESV 19,21,22 NC. Servos J10-J13 moved to PCA9685 PWM0-PWM3!",
            "R36 (10k) + R37 (15k) divides 5V HC-SR04 ECHO safely down to 3.00V for ESP32-S3 IO14.",
        ],
        "06_GPIO_PWM_Exp": [
            "Notes: I2C addresses: PCA9555=0x20, PCA9685=0x40, MPU-6050=0x68 (zero conflicts on IO8/IO9!).",
            "J17 breaks out PWM4-PWM15; J18 breaks out +16 digital GPIOs (5V-tolerant); J19 exposes native ESP32-S3 pins incl. freed IO39-42.",
        ],
        "07_Ultimate_Pack": [
            "Notes: 9 unique I2C devices on IO8/IO9 incl. U22 PCA9685 (0x42, 1.5kHz) driving M1-M4 + 4x MOSFET loads simultaneously!",
            "ZERO mode jumpers! All peripherals (4WD + Audio + CAN + IR + HC-SR04 + 16 Servos + 4x MOSFET + OLED + microSD + 8-LED bar) run at once! IO4-7 FREE.",
        ],
    }

    (KICAD_DIR / "RoboESP-S3.kicad_sch").write_text(render_root_sch(root_uuid, sheets), encoding="utf-8")
    for fname, title, suuid in sheets:
        scomps = [x for x in comps if x.sheet == fname]
        (KICAD_DIR / f"{fname}.kicad_sch").write_text(
            render_sheet_sch(fname, title, root_uuid, suuid, scomps, sym_map, sheet_notes[fname]),
            encoding="utf-8",
        )

    # 3. Project & lib table & PCB floorplan
    (KICAD_DIR / "RoboESP-S3.kicad_pro").write_text(render_kicad_pro(), encoding="utf-8")
    (KICAD_DIR / "sym-lib-table").write_text(render_sym_lib_table(), encoding="utf-8")
    (KICAD_DIR / "RoboESP-S3.kicad_pcb").write_text(render_pcb(comps), encoding="utf-8")

    # 4. BOM CSV grouped cleanly
    bom_groups: Dict[Tuple[str, str, str, str], List[Component]] = {}
    for comp in comps:
        key = (comp.value, comp.footprint, comp.lcsc or "Generic (verify on JLCPCB)", comp.populate)
        bom_groups.setdefault(key, []).append(comp)

    bom_rows = []
    for (val, fp, lcsc, pop), items in sorted(bom_groups.items(), key=lambda kv: (kv[1][0].group, kv[1][0].ref)):
        refs = ",".join(x.ref for x in items)
        est_unit = items[0].unit_cost_usd_est
        bom_rows.append({
            "Comment": val,
            "Designator": refs,
            "Footprint": fp,
            "LCSC Part #": lcsc,
            "Qty": len(items),
            "Populate": pop,
            "Group": items[0].group,
            "Est_Unit_USD": f"{est_unit:.3f}",
            "Notes": items[0].notes,
        })

    with (MFG_DIR / "BOM_JLCPCB.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(bom_rows[0].keys()))
        writer.writeheader()
        writer.writerows(bom_rows)

    # 5. Structured design JSON
    esp_pins = []
    u1 = next(x for x in comps if x.ref == "U1")
    u1_sym = sym_map["ESP32-S3-WROOM-1"]
    for p in u1_sym.pins:
        esp_pins.append({"pad": p.num, "name": p.name, "net": u1.nets[p.num]})

    total_est_4wd = sum(x.unit_cost_usd_est for x in comps if x.populate == "Yes")
    total_est_2wd = sum(x.unit_cost_usd_est for x in comps if x.populate == "Yes" and x.ref not in ("U7", "J6", "J7", "C35", "C36", "C37", "C38", "R32", "R33"))

    data = {
        "name": "RoboESP-S3",
        "revision": "5.0",
        "date": "2026-12-29",
        "board_mm": {"width": 100.0, "height": 100.0, "layers": 6, "mounting_holes_mm": [91.0, 91.0], "pi_zero_holes_mm": [58.0, 23.0]},
        "component_count": len(comps),
        "unique_bom_lines": len(bom_rows),
        "est_bom_usd_4wd_with_imu": round(total_est_4wd, 2),
        "est_bom_usd_2wd_with_imu": round(total_est_2wd, 2),
        "est_bom_usd_2wd_no_imu": round(total_est_2wd - 1.10, 2),
        "i2c_addresses": {
            "PCA9555PW": "0x20",
            "VL53L0X": "0x29",
            "OLED_1.3_SSD1306": "0x3C",
            "PCA9685_Servos_50Hz": "0x40",
            "INA226AIDGSR": "0x41",
            "PCA9685_Motors_1k5Hz": "0x42",
            "PCF8563T": "0x51",
            "MPU-6050": "0x68",
            "BME280": "0x76",
        },
        "calculations": calcs,
        "esp32_pinmap": esp_pins,
        "components": [
            {
                "ref": x.ref, "value": x.value, "sheet": x.sheet, "footprint": x.footprint,
                "lcsc": x.lcsc, "populate": x.populate, "group": x.group, "layer": x.layer,
                "pcb_x": round(x.pcb_x - 100.0, 2), "pcb_y": round(x.pcb_y - 70.0, 2),
                "notes": x.notes,
            }
            for x in comps
        ],
    }
    (DOCS_DIR / "design_data.json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")

    print(f"Generated RoboESP-S3 v5.0 Pi-Hybrid (100x100mm): {len(comps)} components, {len(bom_rows)} BOM lines, 6-layer 100x100 mm (N16R8, 9x I2C, dual PCA9685, 4 free GPIOs).")
    print(f"Est. BOM (USD, PCB/shipping excl.): 4WD+IMU=${total_est_4wd:.2f}, 2WD+IMU=${total_est_2wd:.2f}, 2WD no IMU=${total_est_2wd-1.10:.2f}")


if __name__ == "__main__":
    main()
