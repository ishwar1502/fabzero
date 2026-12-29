"""Behavioral Power & BMS Co-Simulator for FabZero (pure Python 3.10+).

Models the full power propagation graph from USB-C / 2S Li-ion pack through:
  IP2326 (5V-locked charger) -> HY2120-CB (2S OV/UV/OC BMS) -> SW3/High-Side FET
  -> TPS54302 (+5V_BUCK / 3A), TPS54531 (+5V_PI / 5A), SY8089 (+3V3 / 2A)
  -> INA226 telemetry & brownout/fault states.

Also works gracefully on generic single-rail USB boards without BMS/Pi.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Dict, List


# Default datasheet thresholds (overridable via PowerState / config)
CELL_OV_TRIP_V = 4.28
CELL_UV_TRIP_V = 2.90
CELL_UV_REC_V = 3.05
BMS_OC_TRIP_A = 6.00
DRV_STALL_A = 3.50

BUCK_5V_MAX_A = 3.00
BUCK_PI_MAX_A = 5.00
BUCK_3V3_MAX_A = 2.00
BUCK_5V_EFF = 0.90
BUCK_3V3_EFF = 0.92


@dataclass
class PowerInputs:
    usb_c_connected: bool = False
    sw3_on: bool = True
    cell1_v: float = 3.85
    cell2_v: float = 3.85
    motor_load_a: float = 0.80
    servo_load_a: float = 0.50
    pi_load_a: float = 1.20
    mcu_3v3_load_a: float = 0.25
    bms_uv_latched: bool = False
    bms_ov_latched: bool = False
    bms_oc_latched: bool = False


@dataclass
class PowerResult:
    v_pack_raw: float
    v_bus: float
    v_5v_buck: float
    v_5v_pi: float
    v_3v3: float
    v_bat_adc: float
    i_total_a: float
    i_charge_a: float
    power_w: float
    efficiency_pct: float
    bms_state: str           # OK | UVLO_CUT | OV_CUT | OC_CUT | SW3_OFF
    charging: bool
    drv_fault: bool
    brownout_warn: bool
    rail_alerts: List[str]
    bms_uv_latched: bool
    bms_ov_latched: bool
    bms_oc_latched: bool

    def to_dict(self) -> dict:
        return asdict(self)


def step_power_sim(inp: PowerInputs) -> PowerResult:
    """Evaluate one instant of the behavioral power & BMS propagation graph."""
    alerts: List[str] = []
    v_raw = max(0.0, inp.cell1_v) + max(0.0, inp.cell2_v)
    v_min_cell = min(inp.cell1_v, inp.cell2_v)
    v_max_cell = max(inp.cell1_v, inp.cell2_v)

    # HY2120-CB 2S BMS protection latches with hysteresis
    uv = inp.bms_uv_latched
    ov = inp.bms_ov_latched
    oc = inp.bms_oc_latched

    if v_min_cell < CELL_UV_TRIP_V:
        uv = True
    elif uv and v_min_cell >= CELL_UV_REC_V:
        uv = False

    if v_max_cell > CELL_OV_TRIP_V:
        ov = True
    elif ov and v_max_cell <= 4.18:
        ov = False

    # IP2326 5V-locked boost charger (charges 2S pack when USB-C present & not OV)
    charging = inp.usb_c_connected and (not ov) and (v_max_cell < 4.20)
    i_charge = 0.0
    if charging:
        # Taper charge current smoothly near 4.2V/cell
        i_charge = max(0.15, min(1.50, (4.20 - v_max_cell) * 2.5))

    # Determine battery-side output gate
    if not inp.sw3_on:
        bms_state = "SW3_OFF"
        pack_en = False
    elif uv:
        bms_state = "UVLO_CUT"
        pack_en = False
        alerts.append(f"HY2120 UVLO tripped (min cell {v_min_cell:.2f}V < {CELL_UV_TRIP_V:.2f}V)")
    elif ov:
        bms_state = "OV_CUT"
        pack_en = False
        alerts.append(f"HY2120 OV tripped (max cell {v_max_cell:.2f}V > {CELL_OV_TRIP_V:.2f}V)")
    elif oc:
        bms_state = "OC_CUT"
        pack_en = False
        alerts.append(f"HY2120 OC latch active (toggle SW3 to reset)")
    else:
        bms_state = "OK"
        pack_en = True

    if not inp.sw3_on:
        oc = False  # SW3 power cycle resets OC latch

    # DRV8833 OCP stall check
    drv_fault = pack_en and (inp.motor_load_a > DRV_STALL_A)
    eff_motor_a = 0.0 if drv_fault else (inp.motor_load_a if pack_en else 0.0)
    if drv_fault:
        alerts.append(f"DRV8833 nFAULT asserted (motor stall {inp.motor_load_a:.2f}A > {DRV_STALL_A:.2f}A)")

    # Downstream rail input source (SS34 diode-OR fallback from USB-C 5V for 3.3V logic)
    v_bus = round(v_raw, 3) if pack_en else 0.0
    has_5v_input = pack_en and (v_raw >= 5.60)
    brownout = False

    # TPS54302 (+5V_BUCK for servos/peripherals)
    if has_5v_input:
        sag = max(0.0, (inp.servo_load_a - BUCK_5V_MAX_A) * 0.45)
        v_5v_buck = max(3.6, 5.08 - sag)
        if inp.servo_load_a > BUCK_5V_MAX_A:
            brownout = True
            alerts.append(f"TPS54302 overload ({inp.servo_load_a:.2f}A > {BUCK_5V_MAX_A:.1f}A)")
    else:
        v_5v_buck = 0.0

    # TPS54531 (+5V_PI dedicated 5A Raspberry Pi rail)
    if has_5v_input:
        sag_pi = max(0.0, (inp.pi_load_a - BUCK_PI_MAX_A) * 0.35)
        v_5v_pi = max(3.9, 5.078 - sag_pi)
        if inp.pi_load_a > BUCK_PI_MAX_A:
            brownout = True
            alerts.append(f"TPS54531 Pi rail overload ({inp.pi_load_a:.2f}A > {BUCK_PI_MAX_A:.1f}A)")
    else:
        v_5v_pi = 0.0

    # SY8089 (+3V3 logic rail — fed from +5V_BUCK or USB-C diode-OR)
    if v_5v_buck >= 3.8:
        v_3v3 = 3.315
    elif inp.usb_c_connected:
        v_3v3 = 3.30
    else:
        v_3v3 = 0.0

    if v_3v3 > 0.0 and inp.mcu_3v3_load_a > BUCK_3V3_MAX_A:
        brownout = True
        v_3v3 = max(2.5, v_3v3 - (inp.mcu_3v3_load_a - BUCK_3V3_MAX_A) * 0.6)
        alerts.append(f"SY8089 3V3 overload ({inp.mcu_3v3_load_a:.2f}A > {BUCK_3V3_MAX_A:.1f}A)")

    # Total battery current reflected at INA226 20mOhm shunt
    p_out_5v = (inp.servo_load_a * v_5v_buck) + (inp.pi_load_a * v_5v_pi)
    p_out_3v3 = inp.mcu_3v3_load_a * v_3v3 if v_5v_buck >= 3.8 else 0.0
    p_out_mot = eff_motor_a * v_bus
    p_buck_in = (p_out_5v / BUCK_5V_EFF) + (p_out_3v3 / (BUCK_5V_EFF * BUCK_3V3_EFF))
    p_total_bat = p_out_mot + p_buck_in

    i_total = (p_total_bat / v_bus) if v_bus > 0.5 else 0.0
    if pack_en and i_total > BMS_OC_TRIP_A:
        oc = True
        bms_state = "OC_CUT"
        v_bus = 0.0
        v_5v_buck = 0.0
        v_5v_pi = 0.0
        v_3v3 = 3.30 if inp.usb_c_connected else 0.0
        i_total = 0.0
        p_total_bat = 0.0
        alerts.append(f"HY2120 OC tripped (total > {BMS_OC_TRIP_A:.1f}A) — toggle SW3 to reset")

    p_useful = p_out_mot + p_out_5v + p_out_3v3
    eff = (p_useful / p_total_bat * 100.0) if p_total_bat > 0.05 else 0.0

    # VBAT_ADC resistor divider (~1/3 scaling into ESP32-S3 IO1 ADC)
    v_bat_adc = round(v_bus * 0.3125, 3)

    return PowerResult(
        v_pack_raw=round(v_raw, 3),
        v_bus=round(v_bus, 3),
        v_5v_buck=round(v_5v_buck, 3),
        v_5v_pi=round(v_5v_pi, 3),
        v_3v3=round(v_3v3, 3),
        v_bat_adc=v_bat_adc,
        i_total_a=round(i_total, 3),
        i_charge_a=round(i_charge, 3),
        power_w=round(p_total_bat, 3),
        efficiency_pct=round(eff, 1),
        bms_state=bms_state,
        charging=charging,
        drv_fault=drv_fault,
        brownout_warn=brownout,
        rail_alerts=alerts,
        bms_uv_latched=uv,
        bms_ov_latched=ov,
        bms_oc_latched=oc,
    )


def run_default_scenarios() -> List[Dict[str, object]]:
    """Run canonical pre-fab power & BMS fault-injection scenarios."""
    cases = [
        ("Nominal 2S (7.7V)", PowerInputs(cell1_v=3.85, cell2_v=3.85, motor_load_a=0.8, servo_load_a=0.5, pi_load_a=1.2)),
        ("USB-C Charging", PowerInputs(usb_c_connected=True, cell1_v=3.60, cell2_v=3.60, motor_load_a=0.0, servo_load_a=0.2, pi_load_a=0.8)),
        ("Low Cell UVLO (2.75V)", PowerInputs(cell1_v=2.75, cell2_v=3.50, motor_load_a=1.0, servo_load_a=0.5, pi_load_a=1.0)),
        ("UVLO + USB-C Backup", PowerInputs(usb_c_connected=True, cell1_v=2.75, cell2_v=3.50, motor_load_a=1.0, servo_load_a=0.5, pi_load_a=1.0)),
        ("Motor Stall (4.2A)", PowerInputs(cell1_v=3.85, cell2_v=3.85, motor_load_a=4.2, servo_load_a=0.4, pi_load_a=1.0)),
        ("Over-Current BMS Cut", PowerInputs(cell1_v=3.70, cell2_v=3.70, motor_load_a=3.2, servo_load_a=2.5, pi_load_a=3.0)),
    ]
    return [{"scenario": name, "inputs": asdict(inp), "result": step_power_sim(inp).to_dict()} for name, inp in cases]
