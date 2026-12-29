from pathlib import Path

GEN = Path(r"C:\Users\Admin\.gemini\antigravity\scratch\roboesp-s3-v5\scripts\generate_design.py")
src = GEN.read_text(encoding="utf-8")

# 1. Add TPS54531 symbol & Conn_40P header symbol
sym_extra = '''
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
'''
src = src.replace(
    '    for n in (2, 3, 4, 5, 14, 16, 20):',
    sym_extra + '\n    for n in (2, 3, 4, 5, 14, 16, 20, 40):',
    1
)

# 2. Wire U1 freed pins IO4..IO7 directly to the Raspberry Pi 40-pin dock!
old_io47 = '"4": "SPARE_IO4", "5": "SPARE_IO5", "6": "SPARE_IO6", "7": "SPARE_IO7",'
new_io47 = '"4": "S3_TX_TO_PI", "5": "PI_TX_TO_S3", "6": "PI_SHUTDOWN", "7": "PI_ALIVE",'
assert old_io47 in src, "old_io47 missing"
src = src.replace(old_io47, new_io47, 1)

old_j19_nets = '''            "1": "+3V3", "2": "GND", "3": "SPARE_IO4", "4": "SPARE_IO5",
            "5": "SD_CS", "6": "SD_MOSI", "7": "SD_SCK", "8": "SD_MISO",
            "9": "ENC1_A", "10": "ENC1_B", "11": "ENC2_A", "12": "ENC2_B",
            "13": "SPARE_IO6", "14": "SPARE_IO7", "15": "I2S_LRC", "16": "I2S_BCLK",'''
new_j19_nets = '''            "1": "+3V3", "2": "GND", "3": "S3_TX_TO_PI", "4": "PI_TX_TO_S3",
            "5": "SD_CS", "6": "SD_MOSI", "7": "SD_SCK", "8": "SD_MISO",
            "9": "ENC1_A", "10": "ENC1_B", "11": "ENC2_A", "12": "ENC2_B",
            "13": "PI_SHUTDOWN", "14": "PI_ALIVE", "15": "I2S_LRC", "16": "I2S_BCLK",'''
assert old_j19_nets in src, "old_j19_nets missing"
src = src.replace(old_j19_nets, new_j19_nets, 1)

# 3. Add Sheet 07 Pi-Hybrid Carrier Dock (J25 2x20 + U23 TPS54531 5V/5A + L4 + D6 + passives)
anchor_v5 = '    # Clean, verified 96 x 66 mm front-side coordinates'
pi_block = '''    # ---- v5.0 Raspberry Pi Hybrid Carrier Bay (100x100mm bottom extension: y=136..170) ----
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
        ("R71", "R", "100k_1%", "Resistor_SMD:R_0603_1608Metric", {"1": "+5V_PI", "2": "PI5_FB"}, 114.2, 156.5, "r0603", "TPS54531 FB top"),
        ("R72", "R", "18.7k_1%", "Resistor_SMD:R_0603_1608Metric", {"1": "PI5_FB", "2": "GND"}, 114.2, 158.8, "r0603", "TPS54531 FB bot -> 5.078V (Vref=0.80V)"),
        ("R73", "R", "10k_1%", "Resistor_SMD:R_0603_1608Metric", {"1": "PI5_COMP", "2": "PI5_RC"}, 114.2, 143.0, "r0603", "TPS54531 COMP resistor"),
        ("R74", "R", "10k_1%", "Resistor_SMD:R_0603_1608Metric", {"1": "VMOT", "2": "PI5_EN"}, 104.2, 153.5, "r0603", "TPS54531 EN pull-up"),
    ]
    for ref, sym, val, fp, nets, px, py, pt, note in pi_passives:
        c.append(Component(ref=ref, sym_name=sym, value=val, footprint=fp, sheet="07_Ultimate_Pack", group="Raspberry Pi Power (5A)", notes=note, pcb_x=px, pcb_y=py, pkg_type=pt, nets=nets, unit_cost_usd_est=0.05 if sym == "CP" else 0.006))

'''
assert anchor_v5 in src
src = src.replace(anchor_v5, pi_block + anchor_v5, 1)

# 4. Add soic8_ep footprint helper
old_soic8 = '    elif pkg_type == "soic8":'
new_soic8_ep = '''    elif pkg_type == "soic8_ep":
        for i in range(4):
            pads.append(f'(pad "{i+1}" smd roundrect (at -2.47 {-1.905 + i*1.27:.3f}) (size 1.5 0.6) (layers {sl}) (roundrect_rratio 0.2) {np(str(i+1))})')
        for i in range(4):
            pads.append(f'(pad "{8-i}" smd roundrect (at 2.47 {-1.905 + i*1.27:.3f}) (size 1.5 0.6) (layers {sl}) (roundrect_rratio 0.2) {np(str(8-i))})')
        pads.append(f'(pad "9" smd rect (at 0 0) (size 2.3 3.0) (layers {sl}) {np("9")})')
    elif pkg_type == "soic8":'''
assert old_soic8 in src
src = src.replace(old_soic8, new_soic8_ep, 1)

# 5. Expand PCB outline from 96x66 (100,70)..(196,136) -> 100x100 (100,70)..(200,170)!
src = src.replace(
    '(gr_rect (start 100 70) (end 196 136)',
    '(gr_rect (start 100 70) (end 200 170)'
)

# Move 4x M3 mounting holes to 100x100 corners + add 4x M2.5 Pi Zero 2 W mounting holes!
old_mh = '''    # 4x M3 Mounting Holes (4.5 mm inset -> 87 x 57 mm pitch)
    for idx, (hx, hy) in enumerate([(104.5, 74.5), (191.5, 74.5), (104.5, 131.5), (191.5, 131.5)], 1):
        lines.append(f'  (footprint "MountingHole:MountingHole_3.2mm_M3" (layer "F.Cu") (uuid "{det_uuid(f"mh:{idx}")}") (at {hx} {hy})')
        lines.append(f'    (property "Reference" "H{idx}" (at 0 -3.2 0) (layer "F.SilkS") (effects (font (size 0.8 0.8))))')
        lines.append(f'    (property "Value" "M3" (at 0 3.2 0) (layer "F.Fab") (effects (font (size 0.8 0.8))))')
        lines.append('    (pad "" np_thru_hole circle (at 0 0) (size 3.2 3.2) (drill 3.2) (layers "*.Cu" "*.Mask"))')
        lines.append('  )')'''
new_mh = '''    # 4x M3 Outer Corner Mounting Holes (100x100mm board -> 91x91mm pitch)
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
        lines.append('  )')'''
assert old_mh in src
src = src.replace(old_mh, new_mh, 1)

# 6. Update silkscreen & dashed Pi Zero 2 W bay outline
src = src.replace('ROBOESP-S3 v4.1 ZERO-JUMPER | 96x66mm 6-LAYER', 'ROBOESP-S3 v5.0 PI-HYBRID | 100x100mm 6-LAYER')
src = src.replace('ROBOESP-S3 v4.1 ZERO-JUMPER | 9x I2C | 6-LAYER ENIG', 'ROBOESP-S3 v5.0 PI-HYBRID | 100x100mm 6-LAYER')
pi_silk_line = '''    lines.append(f'  (gr_rect (start 117.5 140.0) (end 182.5 170.0) (stroke (width 0.18) (type dash)) (fill none) (layer "F.SilkS") (uuid "{det_uuid("fsilk:pi_bay")}"))')
    lines.append(f'  (gr_text "RASPBERRY PI ZERO 2 W / PI 4 / PI 5 DOCK (40-PIN GPIO) | +5V_PI 5A RAIL" (at 150.0 154.0 0) (layer "F.SilkS") (uuid "{det_uuid("fsilk:pi_lbl")}") (effects (font (size 0.85 0.85) (thickness 0.14))))')
    lines.append(f'  (gr_text "PI 5V/5A BUCK" (at 109.5 141.2 0) (layer "F.SilkS") (uuid "{det_uuid("fsilk:pibuck_lbl")}") (effects (font (size 0.72 0.72) (thickness 0.14))))')
'''
src = src.replace('    # 4x M3 Outer Corner Mounting Holes', pi_silk_line + '    # 4x M3 Outer Corner Mounting Holes', 1)

# 7. Update revision, board_mm, calculations, and print summary
src = src.replace('(rev "4.1")', '(rev "5.0")')
src = src.replace('"revision": "4.1",', '"revision": "5.0",')
src = src.replace('"board_mm": {"width": 96.0, "height": 66.0, "layers": 6, "mounting_holes_mm": [87.0, 57.0]},', '"board_mm": {"width": 100.0, "height": 100.0, "layers": 6, "mounting_holes_mm": [91.0, 91.0], "pi_zero_holes_mm": [58.0, 23.0]},')
src = src.replace(
    'ina_imax_a = 0.08192 / 0.020',
    'ina_imax_a = 0.08192 / 0.020\n    vout_pi5 = 0.800 * (1 + 100e3 / 18.7e3)'
)
src = src.replace(
    '"ina226_shunt": {"r_shunt_ohm": 0.020, "imax_a": round(ina_imax_a, 2), "lsb_ma": 0.125},',
    '"ina226_shunt": {"r_shunt_ohm": 0.020, "imax_a": round(ina_imax_a, 2), "lsb_ma": 0.125},\n        "pi5_buck": {"vout_v": round(vout_pi5, 3), "imax_a": 5.0, "ic": "TPS54531DDAR"},'
)
src = src.replace('RoboESP-S3 Ultimate v4.1 (Zero-Jumper)', 'RoboESP-S3 v5.0 Pi-Hybrid (100x100mm)')
src = src.replace('6-layer 96x66 mm', '6-layer 100x100 mm')

GEN.write_text(src, encoding="utf-8")
print("Patched generate_design.py for RoboESP-S3 v5.0 Pi-Hybrid (100x100mm)!")
