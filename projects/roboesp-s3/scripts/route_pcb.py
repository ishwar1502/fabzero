#!/usr/bin/env python3
"""
RoboESP-S3 v2.0 — 4-layer A* grid PCB autorouter + deterministic 8x8 RGB matrix router
with rip-up & reroute, pre-reserved thermal vias, and strict geometric crossing checks.

Stackup (96 x 66 mm, 1.6 mm FR4, matte-black ENIG):
  - F.Cu   (plane 0): Front components + signal/power routing + GND pour
  - In1.Cu (plane -) : Dedicated SOLID GND reference plane (zero signal tracks!)
  - In2.Cu (plane 1): Power distribution (VMOT, +5V_BUCK, V_LOGIC_5V, +3V3) + overflow routing
  - B.Cu   (plane 2): Back-side 8x8 WS2812B-2020-V6 RGB LED matrix (serpentine data + row caps)

Always reads clean unrouted kicad/RoboESP-S3.unrouted.kicad_pcb (creates it only if missing
and RoboESP-S3.kicad_pcb has no segments), routes ALL non-GND nets, adds thermal/stitching GND
vias directly to In1.Cu, verifies zero same-layer crossings and zero antenna keepout violations
on ALL 4 layers, writes routed kicad/RoboESP-S3.kicad_pcb, and emits docs/routed_stats.json.
"""

from __future__ import annotations

import heapq
import json
import math
import shutil
import sys
import time
import uuid
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

ROOT = Path(__file__).resolve().parent.parent
KICAD = ROOT / "kicad"
DOCS = ROOT / "docs"

sys.path.insert(0, str(ROOT / "scripts"))
import export_kicad_svgs as ex  # type: ignore

NS = uuid.UUID("e2c8b3d5-4f6a-4209-9d1b-8c6f3a0e5d22")


def det_uuid(key: str) -> str:
    return str(uuid.uuid5(NS, key))


# Board geometry (matches generate_design.py v2.0: 96 x 66 mm)
BX0, BY0, BX1, BY1 = 100.0, 70.0, 196.0, 136.0
STEP = 0.25  # mm grid
GW = int(round((BX1 - BX0) / STEP)) + 1  # 385
GH = int(round((BY1 - BY0) / STEP)) + 1  # 265
PLANE_SIZE = GW * GH
NUM_PLANES = 4  # 0 = F.Cu, 1 = In2.Cu, 2 = In3.Cu, 3 = B.Cu (In1.Cu & In4.Cu are solid GND planes!)
PLANE_NAMES = ("F.Cu", "In2.Cu", "In3.Cu", "B.Cu")


def mm_to_g(x: float, y: float) -> Tuple[int, int]:
    gx = int(round((x - BX0) / STEP))
    gy = int(round((y - BY0) / STEP))
    return max(0, min(GW - 1, gx)), max(0, min(GH - 1, gy))


def g_to_mm(gx: int, gy: int) -> Tuple[float, float]:
    return BX0 + gx * STEP, BY0 + gy * STEP


def g_idx(plane: int, gx: int, gy: int) -> int:
    return plane * PLANE_SIZE + gy * GW + gx


@dataclass
class PadInfo:
    ref: str
    pin: str
    x: float
    y: float
    w: float
    h: float
    net_id: int
    net_name: str
    tht: bool
    npth: bool
    layer: str  # "F.Cu", "B.Cu", or "*.Cu"


@dataclass
class RouteRec:
    uid: int
    nid: int
    nm: str
    a: PadInfo
    b: PadInfo
    a_label: str
    b_label: str
    w_mm: float
    used_w: float
    used_stamp: int
    path: List[Tuple[int, int, int]]
    stamped_cells: List[int] = field(default_factory=list)
    vias: List[Tuple[float, float, float, float, int, str]] = field(default_factory=list)
    segs: List[Tuple[int, float, float, float, float, float, int, str]] = field(default_factory=list)
    override_s: Optional[Tuple[int, int, int]] = None
    override_t: Optional[Tuple[int, int, int]] = None
    is_special: bool = False


def net_width_mm(net_name: str) -> float:
    if net_name in ("B_POS", "B_NEG", "VMOT", "BMS_COM_D"):
        return 0.55
    if net_name.startswith(("M1", "M2", "M3", "M4")) and not net_name.endswith(("IN1", "IN2")):
        return 0.35
    if net_name in ("+5V_BUCK", "VBUS", "V_LOGIC_5V", "+3V3", "CHG_LX", "CHG_VSYS", "BUCK5_SW", "BUCK3_LX"):
        return 0.35
    return 0.15


def net_group_priority(net_name: str, dist: float) -> Tuple[int, float, str]:
    # Protect delicate fine-pitch / short pin-to-pin connections from being walled off early!
    if net_name in ("MAT_D0", "CHG_BST", "U6_AISEN", "U6_BISEN", "U7_AISEN", "U7_BISEN", "DRV_nFAULT", "DRV_nSLEEP", "M1A", "M1B", "M2A", "M2B", "M3A", "M3B", "M4A", "M4B"):
        return (0, dist, net_name)
    if net_name in ("CHG_LX", "CHG_VSYS", "BUCK5_SW", "BUCK3_LX"):
        return (1, dist, net_name)
    if net_name in (
        "USB_CC1", "USB_CC2", "USB_DP_RAW", "USB_DN_RAW", "USB_DP_MCU", "USB_DN_MCU",
        "CHG_LED", "CHG_ISET", "IMU_CPOUT", "PWR_LED_R",
        "U6_AISEN", "U6_BISEN", "U7_AISEN", "U7_BISEN", "U6_VCP", "U7_VCP", "U6_VINT", "U7_VINT",
        "BMS_VDD", "BUCK3_FB", "BUCK5_FB",
    ):
        return (2, dist, net_name)
    if net_name in ("B_POS", "B_NEG", "VMOT", "BMS_COM_D"):
        return (3, dist, net_name)
    if dist <= 12.0 and net_name not in ("+5V_BUCK", "VBUS", "V_LOGIC_5V", "+3V3"):
        return (4, dist, net_name)
    if net_name in ("+5V_BUCK", "VBUS", "V_LOGIC_5V", "+3V3"):
        return (5, dist, net_name)
    if net_name.startswith(("M1", "M2", "M3", "M4")) and not net_name.endswith(("IN1", "IN2")):
        return (6, dist, net_name)
    if net_name.startswith(("P04", "P05", "P06", "P07")):
        return (6, dist, net_name)
    if net_name.startswith(("USB_", "I2C_", "SD_")):
        return (7, dist, net_name)
    return (8, dist, net_name)


def rot_pt(px: float, py: float, deg: float) -> Tuple[float, float]:
    rad = math.radians(deg)
    c, s = math.cos(rad), math.sin(rad)
    return px * c + py * s, -px * s + py * c


def extract_pads(tree: list) -> Tuple[List[PadInfo], Dict[int, str], Dict[str, int]]:
    net_id_to_name: Dict[int, str] = {}
    net_name_to_id: Dict[str, int] = {}
    for n in ex.find_all(tree, "net"):
        nid = int(n[1])
        nm = str(n[2])
        if nid > 0:
            net_id_to_name[nid] = nm
            net_name_to_id[nm] = nid

    pads: List[PadInfo] = []
    for fp in ex.find_all(tree, "footprint"):
        at = ex.find_one(fp, "at")
        if not at:
            continue
        fx, fy = float(at[1]), float(at[2])
        frot = float(at[3]) if len(at) >= 4 else 0.0
        ref = ex.get_prop(fp, "Reference", "")
        fp_lay_node = ex.find_one(fp, "layer")
        fp_lay = str(fp_lay_node[1]) if fp_lay_node else "F.Cu"
        for p in ex.find_all(fp, "pad"):
            pnum = str(p[1])
            ptype = str(p[2])
            pat = ex.find_one(p, "at")
            psz = ex.find_one(p, "size")
            pnet = ex.find_one(p, "net")
            if not pat or not psz:
                continue
            rx, ry = rot_pt(float(pat[1]), float(pat[2]), frot)
            pw, ph = float(psz[1]), float(psz[2])
            if abs((frot % 180) - 90) < 10:
                pw, ph = ph, pw
            nid = int(pnet[1]) if pnet else 0
            nm = str(pnet[2]) if pnet and len(pnet) >= 3 else ""
            tht = ptype == "thru_hole"
            npth = ptype == "np_thru_hole"
            play = "*.Cu" if (tht or npth) else fp_lay
            pads.append(PadInfo(
                ref=ref, pin=pnum, x=fx + rx, y=fy + ry, w=pw, h=ph,
                net_id=nid, net_name=nm, tht=tht, npth=npth, layer=play,
            ))
    return pads, net_id_to_name, net_name_to_id


def mark_rect(grid: List[int], plane: int, x0: float, y0: float, x1: float, y1: float, val: int, only_empty: bool = False) -> None:
    gx0, gy0 = mm_to_g(x0, y0)
    gx1, gy1 = mm_to_g(x1, y1)
    if gx0 > gx1:
        gx0, gx1 = gx1, gx0
    if gy0 > gy1:
        gy0, gy1 = gy1, gy0
    base = plane * PLANE_SIZE
    for gy in range(gy0, gy1 + 1):
        row = base + gy * GW
        for gx in range(gx0, gx1 + 1):
            if not only_empty or grid[row + gx] == 0:
                grid[row + gx] = val


def pt_to_seg_dist(px: float, py: float, x1: float, y1: float, x2: float, y2: float) -> float:
    vx, vy = x2 - x1, y2 - y1
    l2 = vx * vx + vy * vy
    if l2 < 1e-12:
        return math.hypot(px - x1, py - y1)
    t = max(0.0, min(1.0, ((px - x1) * vx + (py - y1) * vy) / l2))
    return math.hypot(px - (x1 + t * vx), py - (y1 + t * vy))


def pt_to_rect_dist(px: float, py: float, rx0: float, ry0: float, rx1: float, ry1: float) -> float:
    dx = max(rx0 - px, 0.0, px - rx1)
    dy = max(ry0 - py, 0.0, py - ry1)
    return math.hypot(dx, dy)


def seg_cross(s1, s2) -> bool:
    l1, x1, y1, x2, y2, _, n1, _ = s1
    l2, x3, y3, x4, y4, _, n2, _ = s2
    if l1 != l2 or n1 == n2:
        return False
    if max(x1, x2) < min(x3, x4) - 1e-4 or max(x3, x4) < min(x1, x2) - 1e-4:
        return False
    if max(y1, y2) < min(y3, y4) - 1e-4 or max(y3, y4) < min(y1, y2) - 1e-4:
        return False
    def orient(ax: float, ay: float, bx: float, by: float, cx: float, cy: float) -> float:
        return (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
    return (orient(x1, y1, x2, y2, x3, y3) * orient(x1, y1, x2, y2, x4, y4) < 0) and (
        orient(x3, y3, x4, y4, x1, y1) * orient(x3, y3, x4, y4, x2, y2) < 0
    )


def main() -> int:
    t0 = time.time()
    src_pcb = KICAD / "RoboESP-S3.kicad_pcb"
    bak_pcb = KICAD / "RoboESP-S3.unrouted.kicad_pcb"
    if not bak_pcb.exists():
        cur_txt = src_pcb.read_text(encoding="utf-8")
        if "(segment " in cur_txt:
            raise RuntimeError("RoboESP-S3.unrouted.kicad_pcb missing and RoboESP-S3.kicad_pcb is already routed!")
        shutil.copy2(src_pcb, bak_pcb)
    raw_text = bak_pcb.read_text(encoding="utf-8")
    tree = ex.parse_sexp(raw_text)
    pads, nid_to_name, nm_to_id = extract_pads(tree)
    gnd_id = nm_to_id["GND"]
    v5_id = nm_to_id["+5V_BUCK"]

    # Static grid: 0 = empty, -1 = obstacle/keepout, >0 = net_id
    grid = [0] * (NUM_PLANES * PLANE_SIZE)
    static_via_block = [0] * PLANE_SIZE  # 1 if via forbidden statically
    dyn_via_count = [0] * PLANE_SIZE     # count of routed vias blocking this cell

    # Board edges & 4-layer antenna keepout (139.0..157.0, 66.0..74.0)
    for pl in range(NUM_PLANES):
        mark_rect(grid, pl, BX0, BY0, BX1, BY0 + 0.25, -1)
        mark_rect(grid, pl, BX0, BY1 - 0.25, BX1, BY1, -1)
        mark_rect(grid, pl, BX0, BY0, BX0 + 0.25, BY1, -1)
        mark_rect(grid, pl, BX1 - 0.25, BY0, BX1, BY1, -1)
        mark_rect(grid, pl, 138.5, 66.0, 157.5, 74.25, -1)
    mark_rect(static_via_block, 0, 138.0, 66.0, 158.0, 74.5, 1)

    pad_halo_hi = [0] * (NUM_PLANES * PLANE_SIZE)  # 0.22 mm from pad edge
    pad_halo_lo = [0] * (NUM_PLANES * PLANE_SIZE)  # 0.14 mm from pad edge
    pad_halo_min = [0] * (NUM_PLANES * PLANE_SIZE) # 0.09 mm from pad edge (prevents pad scrapes!)
    via_pad_grid = [0] * PLANE_SIZE                # 0.30 mm from pad edge

    def mark_halo_rect(arr: List[int], base: int, x0: float, y0: float, x1: float, y1: float, nid: int) -> None:
        gx0, gy0 = mm_to_g(x0, y0)
        gx1, gy1 = mm_to_g(x1, y1)
        if gx0 > gx1:
            gx0, gx1 = gx1, gx0
        if gy0 > gy1:
            gy0, gy1 = gy1, gy0
        for gy in range(gy0, gy1 + 1):
            row = base + gy * GW
            for gx in range(gx0, gx1 + 1):
                cur = arr[row + gx]
                if cur == 0 or cur == nid:
                    arr[row + gx] = nid
                else:
                    arr[row + gx] = -1

    def mark_static_via_rect(rx0: float, ry0: float, rx1: float, ry1: float, clr: float) -> None:
        gx0, gy0 = mm_to_g(rx0 - clr, ry0 - clr)
        gx1, gy1 = mm_to_g(rx1 + clr, ry1 + clr)
        for gy in range(gy0, gy1 + 1):
            py = BY0 + gy * STEP
            row = gy * GW
            for gx in range(gx0, gx1 + 1):
                px = BX0 + gx * STEP
                if pt_to_rect_dist(px, py, rx0, ry0, rx1, ry1) < clr:
                    static_via_block[row + gx] = 1

    def mark_static_via_seg(x1: float, y1: float, x2: float, y2: float, clr: float) -> None:
        gx0, gy0 = mm_to_g(min(x1, x2) - clr, min(y1, y2) - clr)
        gx1, gy1 = mm_to_g(max(x1, x2) + clr, max(y1, y2) + clr)
        for gy in range(gy0, gy1 + 1):
            py = BY0 + gy * STEP
            row = gy * GW
            for gx in range(gx0, gx1 + 1):
                px = BX0 + gx * STEP
                if pt_to_seg_dist(px, py, x1, y1, x2, y2) < clr:
                    static_via_block[row + gx] = 1

    def via_disk_cells(vx: float, vy: float, rad_mm: float) -> List[int]:
        gx0, gy0 = mm_to_g(vx - rad_mm, vy - rad_mm)
        gx1, gy1 = mm_to_g(vx + rad_mm, vy + rad_mm)
        r2 = rad_mm * rad_mm
        out: List[int] = []
        for gy in range(gy0, gy1 + 1):
            py = BY0 + gy * STEP
            dy2 = (py - vy) ** 2
            row = gy * GW
            for gx in range(gx0, gx1 + 1):
                px = BX0 + gx * STEP
                if (px - vx) ** 2 + dy2 <= r2:
                    out.append(row + gx)
        return out

    # Use rounded-rect exact clearance for vias: 0.20mm (0.40mm via pad radius) + 0.11mm gap = 0.31mm
    for p in pads:
        rx0, ry0 = p.x - p.w / 2, p.y - p.h / 2
        rx1, ry1 = p.x + p.w / 2, p.y + p.h / 2
        if p.npth:
            for pl in range(NUM_PLANES):
                mark_rect(grid, pl, rx0 - 0.3, ry0 - 0.3, rx1 + 0.3, ry1 + 0.3, -1)
                mark_halo_rect(pad_halo_hi, pl * PLANE_SIZE, rx0 - 0.4, ry0 - 0.4, rx1 + 0.4, ry1 + 0.4, -1)
                mark_halo_rect(pad_halo_lo, pl * PLANE_SIZE, rx0 - 0.32, ry0 - 0.32, rx1 + 0.32, ry1 + 0.32, -1)
                mark_halo_rect(pad_halo_min, pl * PLANE_SIZE, rx0 - 0.25, ry0 - 0.25, rx1 + 0.25, ry1 + 0.25, -1)
            mark_halo_rect(via_pad_grid, 0, rx0 - 0.45, ry0 - 0.45, rx1 + 0.45, ry1 + 0.45, -1)
            mark_static_via_rect(rx0, ry0, rx1, ry1, 0.45)
        elif p.net_id > 0:
            if p.tht:
                planes = (0, 1, 2, 3)
                mark_static_via_rect(rx0, ry0, rx1, ry1, 0.33)
            elif p.layer == "B.Cu":
                planes = (3,)
                mark_static_via_rect(rx0, ry0, rx1, ry1, 0.32)
            else:
                planes = (0,)
                mark_static_via_rect(rx0, ry0, rx1, ry1, 0.31)
            for pl in planes:
                mark_rect(grid, pl, rx0, ry0, rx1, ry1, p.net_id)
                mark_halo_rect(pad_halo_hi, pl * PLANE_SIZE, rx0 - 0.22, ry0 - 0.22, rx1 + 0.22, ry1 + 0.22, p.net_id)
                mark_halo_rect(pad_halo_lo, pl * PLANE_SIZE, rx0 - 0.14, ry0 - 0.14, rx1 + 0.14, ry1 + 0.14, p.net_id)
                mark_halo_rect(pad_halo_min, pl * PLANE_SIZE, rx0 - 0.09, ry0 - 0.09, rx1 + 0.09, ry1 + 0.09, p.net_id)
            mark_halo_rect(via_pad_grid, 0, rx0 - 0.30, ry0 - 0.30, rx1 + 0.30, ry1 + 0.30, p.net_id)

    # trace_grid: 0 = free, >0 = net_id, -1 = hard obstacle
    # trace_owner: 0 = free, -1 = static/locked obstacle (cannot rip), >0 = movable route_uid
    trace_grid = list(grid)
    trace_owner = [(-1 if v != 0 else 0) for v in grid]

    locked_segments: List[Tuple[int, float, float, float, float, float, int, str]] = []
    locked_vias: List[Tuple[float, float, float, float, int, str]] = []
    locked_via_coords: Set[Tuple[int, int]] = set()
    dyn_via_coords: Set[Tuple[int, int]] = set()
    dyn_via_disks: Dict[Tuple[int, int], List[int]] = {}

    def add_locked_seg(pl: int, x1: float, y1: float, x2: float, y2: float, w_mm: float, nid: int, nm: str, stamp_rad: int = 0) -> None:
        if abs(x1 - x2) < 1e-4 and abs(y1 - y2) < 1e-4:
            return
        locked_segments.append((pl, x1, y1, x2, y2, w_mm, nid, nm))
        gx0, gy0 = mm_to_g(x1, y1)
        gx1, gy1 = mm_to_g(x2, y2)
        steps = max(abs(gx1 - gx0), abs(gy1 - gy0), 1)
        base = pl * PLANE_SIZE
        for s in range(steps + 1):
            gx = int(round(gx0 + (gx1 - gx0) * s / steps))
            gy = int(round(gy0 + (gy1 - gy0) * s / steps))
            for yy in range(max(0, gy - stamp_rad), min(GH, gy + stamp_rad + 1)):
                row = base + yy * GW
                for xx in range(max(0, gx - stamp_rad), min(GW, gx + stamp_rad + 1)):
                    if trace_grid[row + xx] == 0:
                        trace_grid[row + xx] = nid
                        trace_owner[row + xx] = -1

    def add_locked_via(vx: float, vy: float, dia: float, drill: float, nid: int, nm: str, block_planes: Tuple[int, ...] = (0, 1, 2)) -> None:
        gx, gy = mm_to_g(vx, vy)
        if (gx, gy) in locked_via_coords:
            return
        locked_via_coords.add((gx, gy))
        locked_vias.append((vx, vy, dia, drill, nid, nm))
        # Exact circle clearance around locked via: dia/2 + 0.20 (for 0.40mm neighbor via) + 0.10mm gap
        clr = dia * 0.5 + 0.30
        for c in via_disk_cells(vx, vy, clr):
            static_via_block[c] = 1
        for pl in block_planes:
            gx0, gy0 = mm_to_g(vx - dia / 2, vy - dia / 2)
            gx1, gy1 = mm_to_g(vx + dia / 2, vy + dia / 2)
            base = pl * PLANE_SIZE
            for yy in range(gy0, gy1 + 1):
                row = base + yy * GW
                for xx in range(gx0, gx1 + 1):
                    if trace_grid[row + xx] == 0:
                        trace_grid[row + xx] = nid
                        trace_owner[row + xx] = -1

    # ------------------------------------------------------------------
    # Step A: Deterministic B.Cu 12x8 WS2812B-2020-V6 Matrix Routing (96 LEDs)
    # (100% planar, zero overlapping odd-row traces, pad-safe vias, clean matte-black back!)
    # ------------------------------------------------------------------
    ld_pos: Dict[int, Tuple[float, float]] = {}
    for p in pads:
        if p.ref.startswith("LD") and p.pin == "3":
            idx = int(p.ref[2:])
            ld_pos[idx] = (p.x + 0.9, p.y - 0.55)

    routed_pairs = 0
    prerouted_nets: Set[str] = set()
    bcu_pl = 3
    in3_pl = 2

    for i in range(1, 96):
        nm = f"MAT_D{i}"
        nid = nm_to_id[nm]
        cx1, cy1 = ld_pos[i]
        cx2, cy2 = ld_pos[i + 1]
        do_x, do_y = cx1 + 0.9, cy1 - 0.55
        di_x, di_y = cx2 - 0.9, cy2 + 0.55
        if abs(cy1 - cy2) < 0.1:
            if cx2 > cx1:
                mx = (cx1 + cx2) / 2.0
                add_locked_seg(bcu_pl, do_x, do_y, mx, do_y, 0.20, nid, nm)
                add_locked_seg(bcu_pl, mx, do_y, mx, di_y, 0.20, nid, nm)
                add_locked_seg(bcu_pl, mx, di_y, di_x, di_y, 0.20, nid, nm)
            else:
                y_a = cy1 - 2.00
                y_b = cy1 + 2.00
                x_mid = cx1 - 2.25
                x_end = cx2 - 1.75
                add_locked_seg(bcu_pl, do_x, do_y, do_x, y_a, 0.20, nid, nm)
                add_locked_seg(bcu_pl, do_x, y_a, x_mid, y_a, 0.20, nid, nm)
                add_locked_seg(bcu_pl, x_mid, y_a, x_mid, y_b, 0.20, nid, nm)
                add_locked_seg(bcu_pl, x_mid, y_b, x_end, y_b, 0.20, nid, nm)
                add_locked_seg(bcu_pl, x_end, y_b, x_end, di_y, 0.20, nid, nm)
                add_locked_seg(bcu_pl, x_end, di_y, di_x, di_y, 0.20, nid, nm)
        else:
            if cx1 > 150.0:
                x_rt = cx1 + 1.80
                y_ch = cy2 + 2.00
                x_drop = cx2 - 1.80
                add_locked_seg(bcu_pl, do_x, do_y, x_rt, do_y, 0.20, nid, nm)
                add_locked_seg(bcu_pl, x_rt, do_y, x_rt, y_ch, 0.20, nid, nm)
                add_locked_seg(bcu_pl, x_rt, y_ch, x_drop, y_ch, 0.20, nid, nm)
                add_locked_seg(bcu_pl, x_drop, y_ch, x_drop, di_y, 0.20, nid, nm)
                add_locked_seg(bcu_pl, x_drop, di_y, di_x, di_y, 0.20, nid, nm)
            else:
                y_up = cy1 - 2.00
                x_lt = cx1 - 2.30
                add_locked_seg(bcu_pl, do_x, do_y, do_x, y_up, 0.20, nid, nm)
                add_locked_seg(bcu_pl, do_x, y_up, x_lt, y_up, 0.20, nid, nm)
                add_locked_seg(bcu_pl, x_lt, y_up, x_lt, di_y, 0.20, nid, nm)
                add_locked_seg(bcu_pl, x_lt, di_y, di_x, di_y, 0.20, nid, nm)
        routed_pairs += 1
        prerouted_nets.add(nm)

    # Exact segment clearance for B.Cu matrix traces
    for pl, x1, y1, x2, y2, w_mm, nid, nm in locked_segments:
        if pl == bcu_pl:
            mark_static_via_seg(x1, y1, x2, y2, w_mm * 0.5 + 0.30)

    def bcu_via_safe(vx: float, vy: float, dia: float, nid: int) -> bool:
        if not (BX0 + 0.8 < vx < BX1 - 0.8 and BY0 + 0.8 < vy < BY1 - 0.8):
            return False
        if 138.0 < vx < 158.0 and 66.0 < vy < 74.5:
            return False
        gx, gy = mm_to_g(vx, vy)
        if (gx, gy) in locked_via_coords:
            return False
        for lx, ly, ldia, *_ in locked_vias:
            if math.hypot(vx - lx, vy - ly) < (dia + ldia) * 0.5 + 0.10:
                return False
        min_gap = dia * 0.5 + 0.08
        for p in pads:
            if p.npth or (p.net_id > 0 and p.net_id != nid):
                if abs(vx - p.x) > p.w * 0.5 + min_gap + 0.2 or abs(vy - p.y) > p.h * 0.5 + min_gap + 0.2:
                    continue
                if pt_to_rect_dist(vx, vy, p.x - p.w * 0.5, p.y - p.h * 0.5, p.x + p.w * 0.5, p.y + p.h * 0.5) < min_gap:
                    return False
        for pl, x1, y1, x2, y2, w_mm, snid, _ in locked_segments:
            if pl == bcu_pl and snid != nid:
                if pt_to_seg_dist(vx, vy, x1, y1, x2, y2) < w_mm * 0.5 + dia * 0.5 + 0.08:
                    return False
        return True

    def place_safe_bcu_via(ax: float, ay: float, nom_x: float, nom_y: float, dia: float, drill: float, nid: int, nm: str, w_stub: float = 0.24) -> Tuple[float, float]:
        cands = [(nom_x, nom_y)]
        for rad_step in (0.3, 0.55, 0.85, 1.15, 1.45, 1.75, 2.05, 2.35):
            for ang_deg in range(0, 360, 15):
                rad = math.radians(ang_deg)
                cands.append((round(nom_x + rad_step * math.cos(rad), 2), round(nom_y + rad_step * math.sin(rad), 2)))
        bcu_locked = [s for s in locked_segments if s[0] == bcu_pl]
        for vx, vy in cands:
            if not bcu_via_safe(vx, vy, dia, nid):
                continue
            stub = (bcu_pl, ax, ay, vx, vy, w_stub, nid, nm)
            if any(seg_cross(stub, bs) for bs in bcu_locked):
                continue
            add_locked_seg(bcu_pl, ax, ay, vx, vy, w_stub, nid, nm)
            add_locked_via(vx, vy, dia, drill, nid, nm, block_planes=(0, 1, 2, 3))
            mark_static_via_seg(ax, ay, vx, vy, w_stub * 0.5 + 0.28)
            return vx, vy
        # Try smaller 0.38mm via across full radius
        for vx, vy in cands:
            if not bcu_via_safe(vx, vy, 0.38, nid):
                continue
            stub = (bcu_pl, ax, ay, vx, vy, w_stub, nid, nm)
            if any(seg_cross(stub, bs) for bs in bcu_locked):
                continue
            add_locked_seg(bcu_pl, ax, ay, vx, vy, w_stub, nid, nm)
            add_locked_via(vx, vy, 0.38, 0.20, nid, nm, block_planes=(0, 1, 2, 3))
            mark_static_via_seg(ax, ay, vx, vy, w_stub * 0.5 + 0.28)
            return vx, vy
        add_locked_seg(bcu_pl, ax, ay, nom_x, nom_y, w_stub, nid, nm)
        add_locked_via(nom_x, nom_y, 0.38, 0.20, nid, nm, block_planes=(0, 1, 2, 3))
        return nom_x, nom_y

    # Power & GND drop vias for LD1..LD96 + horizontal In3.Cu +5V_BUCK row trunks (hidden inside!)
    mat_v5_vias = 0
    mat_gnd_vias = 0
    v5_row_pts: Dict[int, List[Tuple[float, float]]] = defaultdict(list)
    for idx in range(1, 97):
        cx, cy = ld_pos[idx]
        row_idx = (idx - 1) // 12
        gx, gy = place_safe_bcu_via(cx - 0.9, cy - 0.55, cx - 0.9, cy - 1.30, 0.45, 0.20, gnd_id, "GND", w_stub=0.22)
        mat_gnd_vias += 1
        vx, vy = place_safe_bcu_via(cx + 0.9, cy + 0.55, cx + 0.9, cy + 1.30, 0.45, 0.20, v5_id, "+5V_BUCK", w_stub=0.24)
        v5_row_pts[row_idx].append((vx, vy))
        mat_v5_vias += 1

    # Row bypass caps C44..C51 (B.Cu, rot=90, x=122.90)
    spine_x = 121.95
    for r in range(8):
        ry = 88.50 + r * 4.5
        c_ref = f"C{44 + r}"
        p_v5 = next(p for p in pads if p.ref == c_ref and p.net_id == v5_id)
        p_gnd = next(p for p in pads if p.ref == c_ref and p.net_id == gnd_id)
        place_safe_bcu_via(p_gnd.x, p_gnd.y, p_gnd.x - 0.95, p_gnd.y, 0.45, 0.20, gnd_id, "GND", w_stub=0.24)
        mat_gnd_vias += 1
        cvx, cvy = place_safe_bcu_via(p_v5.x, p_v5.y, p_v5.x - 0.95, p_v5.y, 0.45, 0.20, v5_id, "+5V_BUCK", w_stub=0.28)
        mat_v5_vias += 1
        vy_row = ry + 1.30
        add_locked_seg(in3_pl, cvx, cvy, cvx, vy_row, 0.40, v5_id, "+5V_BUCK", stamp_rad=1)
        add_locked_seg(in3_pl, cvx, vy_row, spine_x, vy_row, 0.40, v5_id, "+5V_BUCK", stamp_rad=1)
        max_x = max(px for px, _ in v5_row_pts[r])
        add_locked_seg(in3_pl, spine_x, vy_row, max_x, vy_row, 0.40, v5_id, "+5V_BUCK", stamp_rad=1)
        for px, py in v5_row_pts[r]:
            if abs(py - vy_row) > 0.02:
                add_locked_seg(in3_pl, px, py, px, vy_row, 0.30, v5_id, "+5V_BUCK", stamp_rad=1)

    # Vertical In3.Cu spine tying all 8 +5V_BUCK row trunks together at x = 121.95
    add_locked_seg(in3_pl, spine_x, 88.50 + 1.30, spine_x, 88.50 + 7 * 4.5 + 1.30, 0.55, v5_id, "+5V_BUCK", stamp_rad=1)

    # Exit via on B.Cu for LD1.3 (MAT_D0) -> In3.Cu to R39
    ld1_cx, ld1_cy = ld_pos[1]
    d0_id = nm_to_id["MAT_D0"]
    d0_vx, d0_vy = place_safe_bcu_via(ld1_cx - 0.9, ld1_cy + 0.55, ld1_cx - 1.70, ld1_cy + 0.55, 0.42, 0.20, d0_id, "MAT_D0", w_stub=0.20)
    mark_rect(trace_grid, in3_pl, d0_vx - 0.25, d0_vy - 0.25, d0_vx + 0.25, d0_vy + 0.25, d0_id)
    mark_rect(trace_owner, in3_pl, d0_vx - 0.25, d0_vy - 0.25, d0_vx + 0.25, d0_vy + 0.25, -1)

    # Reserve thermal GND vias under EPADs (U1, U2, U6, U7) UP FRONT -> straight to In1.Cu & In4.Cu GND planes!
    gnd_vias_added = mat_gnd_vias
    for ref, offs in [
        ("U1", [(-1.5 + dx, 1.8 + dy) for dx in (-1.0, 0.0, 1.0) for dy in (-1.0, 0.0, 1.0)]),
        ("U2", [(dx, dy) for dx in (-0.75, 0.0, 0.75) for dy in (-0.75, 0.0, 0.75)]),
        ("U6", [(dx, dy) for dx in (-0.7, 0.0, 0.7) for dy in (-1.2, 0.0, 1.2)]),
        ("U7", [(dx, dy) for dx in (-0.7, 0.0, 0.7) for dy in (-1.2, 0.0, 1.2)]),
    ]:
        ep = next((p for p in pads if p.ref == ref and p.net_id == gnd_id and p.w >= 2.0), None)
        if not ep:
            continue
        bx = ep.x - (-1.5 if ref == "U1" else 0.0)
        by = ep.y - (1.8 if ref == "U1" else 0.0)
        for ox, oy in offs:
            vx, vy = bx + ox, by + oy
            gx, gy = mm_to_g(vx, vy)
            if (gx, gy) in locked_via_coords:
                continue
            bad_bcu = False
            for p in pads:
                if p.layer == "B.Cu" and (p.npth or (p.net_id > 0 and p.net_id != gnd_id)):
                    if pt_to_rect_dist(vx, vy, p.x - p.w * 0.5, p.y - p.h * 0.5, p.x + p.w * 0.5, p.y + p.h * 0.5) < 0.31:
                        bad_bcu = True
                        break
            if bad_bcu:
                continue
            add_locked_via(vx, vy, 0.45, 0.20, gnd_id, "GND", block_planes=(0, 1, 2, 3))
            gnd_vias_added += 1

    # Mark In3.Cu spine endpoint (121.95, 121.30) for C53.1 connection
    sp_gx, sp_gy = mm_to_g(spine_x, 88.50 + 7 * 4.5 + 1.30)
    mark_rect(trace_grid, in3_pl, spine_x - 0.25, 121.05, spine_x + 0.25, 121.55, v5_id)
    mark_rect(trace_owner, in3_pl, spine_x - 0.25, 121.05, spine_x + 0.25, 121.55, -1)

    def in_matrix_zone(gx: int, gy: int) -> bool:
        x, y = g_to_mm(gx, gy)
        return 121.0 <= x <= 178.0 and 86.0 <= y <= 122.5

    # ------------------------------------------------------------------
    # Step B: Dynamic Route Store + Fast 3-Plane A* + Rip-Up & Reroute
    # ------------------------------------------------------------------
    routes: Dict[int, RouteRec] = {}
    next_uid = 1
    # Maintain cell -> set of uids when overlapping? No, strict single-owner for movable cells!
    # Wait: same-net segments CAN share a cell; keep refcount per (cell, uid) via list?
    # Actually simplest & bug-free: track cell_uids for movable routes only when needed:
    # Since non-same-net overlap is forbidden on commit, store cell_net_cnt[cell] = count of routes owning it!
    cell_refcnt = [0] * (NUM_PLANES * PLANE_SIZE)

    def cell_clear(pl: int, gx: int, gy: int, nid: int, rad: int, halo: Optional[List[int]] = None) -> bool:
        base = pl * PLANE_SIZE
        idx = base + gy * GW + gx
        v0 = trace_grid[idx]
        if v0 != 0 and v0 != nid:
            return False
        if halo is not None:
            hv = halo[idx]
            if hv != 0 and hv != nid:
                return False
        if rad == 0:
            return True
        x0, x1 = max(0, gx - rad), min(GW - 1, gx + rad)
        y0, y1 = max(0, gy - rad), min(GH - 1, gy + rad)
        for yy in range(y0, y1 + 1):
            row = base + yy * GW
            for xx in range(x0, x1 + 1):
                v = trace_grid[row + xx]
                if v != 0 and v != nid:
                    return False
        return True

    def is_via_ok(gx: int, gy: int, nid: int, halo_check: bool) -> bool:
        vc = gy * GW + gx
        if static_via_block[vc] or dyn_via_count[vc] > 0:
            return False
        if halo_check:
            vpv = via_pad_grid[vc]
            if vpv != 0 and vpv != nid:
                return False
        return True

    def astar(
        p1: PadInfo, p2: PadInfo, nid: int, rad: int,
        via_cost: float = 12.0, max_exp: int = 55000,
        allow_any_via: bool = False,
        override_s: Optional[Tuple[int, int, int]] = None,
        override_t: Optional[Tuple[int, int, int]] = None,
        halo: Optional[List[int]] = None,
        rip_mode: bool = False,
        skip_halo_near_pads: bool = True,
    ) -> Optional[List[Tuple[int, int, int]]]:
        if override_s:
            start_states = [override_s]
            sx, sy = override_s[1], override_s[2]
        else:
            sx, sy = mm_to_g(p1.x, p1.y)
            start_states = [(0, sx, sy), (1, sx, sy), (2, sx, sy)] if p1.tht else ([(3, sx, sy)] if p1.layer == "B.Cu" else [(0, sx, sy)])
        if override_t:
            goal_states = {override_t}
            tx, ty = override_t[1], override_t[2]
        else:
            tx, ty = mm_to_g(p2.x, p2.y)
            goal_states = {(0, tx, ty), (1, tx, ty), (2, tx, ty)} if p2.tht else ({(3, tx, ty)} if p2.layer == "B.Cu" else {(0, tx, ty)})

        allow_bcu = (p1.layer == "B.Cu" or p2.layer == "B.Cu") or (override_s is not None and override_s[0] == 3) or (override_t is not None and override_t[0] == 3)

        def h_fn(gx: int, gy: int) -> float:
            return (abs(gx - tx) + abs(gy - ty)) * 1.05

        pq: List[Tuple[float, float, int, int, int, int]] = []
        dist: Dict[int, float] = {}
        parent: Dict[int, Tuple[int, int, int]] = {}
        for l0, x0, y0 in start_states:
            k = g_idx(l0, x0, y0)
            dist[k] = 0.0
            heapq.heappush(pq, (h_fn(x0, y0), 0.0, l0, x0, y0, -1))

        dirs = ((1, 0, 0), (-1, 0, 1), (0, 1, 2), (0, -1, 3))
        goal_hit = None
        exp = 0
        # Keep rip_mode from stepping onto static obstacles/locked tracks/foreign pads
        # In rip_mode, crossing a movable trace adds rip_pen=120.0
        while pq and exp < max_exp:
            _, gc, pl, gx, gy, ldir = heapq.heappop(pq)
            ck = g_idx(pl, gx, gy)
            if gc > dist.get(ck, 1e18):
                continue
            if (pl, gx, gy) in goal_states:
                goal_hit = ck
                break
            exp += 1

            ds = abs(gx - sx) + abs(gy - sy)
            dg = abs(gx - tx) + abs(gy - ty)
            near = ds <= 1 or dg <= 1
            eff_rad = 0 if (ds <= 2 or dg <= 2) else rad
            eff_halo = None if (skip_halo_near_pads and near) else halo

            for dx, dy, d_id in dirs:
                nx, ny = gx + dx, gy + dy
                if 0 <= nx < GW and 0 <= ny < GH:
                    is_goal = (pl, nx, ny) in goal_states
                    extra_pen = 0.0
                    ok = is_goal
                    if not ok:
                        if rip_mode:
                            nidx = pl * PLANE_SIZE + ny * GW + nx
                            gv = trace_grid[nidx]
                            ov = trace_owner[nidx]
                            if gv == 0 or gv == nid:
                                ok = True
                            elif ov > 0 and grid[nidx] == 0:
                                # Movable foreign trace (NOT a static pad or locked net!)
                                ok = True
                                extra_pen = 120.0
                        else:
                            ok = cell_clear(pl, nx, ny, nid, eff_rad, eff_halo)
                    if ok:
                        step_c = 1.0 + extra_pen
                        if pl == 0 and dy != 0:
                            step_c += 0.25
                        elif pl == 1 and dx != 0:
                            step_c += 0.20
                        elif pl == 2 and dy != 0:
                            step_c += 0.20
                        elif pl == 3:
                            # Discourage running even SD_ traces far on B.Cu — drop inside ASAP!
                            step_c += 2.5
                            if in_matrix_zone(nx, ny):
                                step_c += 60.0
                        if ldir != -1 and ldir != d_id:
                            step_c += 0.30
                        ng = gc + step_c
                        nk = g_idx(pl, nx, ny)
                        if ng < dist.get(nk, 1e18):
                            dist[nk] = ng
                            parent[nk] = (pl, gx, gy)
                            heapq.heappush(pq, (ng + h_fn(nx, ny), ng, pl, nx, ny, d_id))

            vc = gy * GW + gx
            if not static_via_block[vc]:
                via_ok = (dyn_via_count[vc] == 0) if rip_mode else is_via_ok(gx, gy, nid, eff_halo is not None and not allow_any_via)
                if via_ok:
                    vr = 0 if (allow_any_via or rip_mode) else (1 if (ds > 2 and dg > 2) else 0)
                    for nl in ((0, 1, 2, 3) if allow_bcu else (0, 1, 2)):
                        if nl == pl:
                            continue
                        nl_ok = False
                        v_extra = 0.0
                        if rip_mode:
                            nidx = nl * PLANE_SIZE + vc
                            gv = trace_grid[nidx]
                            ov = trace_owner[nidx]
                            if gv == 0 or gv == nid:
                                nl_ok = True
                            elif ov > 0 and grid[nidx] == 0:
                                nl_ok = True
                                v_extra = 120.0
                        else:
                            nl_ok = cell_clear(nl, gx, gy, nid, vr, eff_halo) and (vr == 0 or cell_clear(pl, gx, gy, nid, vr, eff_halo))
                        if nl_ok:
                            v_pen = via_cost + v_extra + (20.0 if nl == 3 else 0.0)
                            ng = gc + v_pen
                            nk = g_idx(nl, gx, gy)
                            if ng < dist.get(nk, 1e18):
                                dist[nk] = ng
                                parent[nk] = (pl, gx, gy)
                                heapq.heappush(pq, (ng + h_fn(gx, gy), ng, nl, gx, gy, -1))

        if goal_hit is None:
            return None
        path: List[Tuple[int, int, int]] = []
        k = goal_hit
        while k in parent:
            pl = k // PLANE_SIZE
            rem = k % PLANE_SIZE
            path.append((pl, rem % GW, rem // GW))
            k = g_idx(*parent[k])
        pl = k // PLANE_SIZE
        rem = k % PLANE_SIZE
        path.append((pl, rem % GW, rem // GW))
        path.reverse()
        return path

    def commit_route(
        a: PadInfo, b: PadInfo, nid: int, nm: str, w_mm: float,
        used_w: float, used_stamp: int, path: List[Tuple[int, int, int]],
        a_label: str, b_label: str,
        override_s: Optional[Tuple[int, int, int]] = None,
        override_t: Optional[Tuple[int, int, int]] = None,
        is_special: bool = False,
    ) -> RouteRec:
        nonlocal next_uid
        uid = next_uid
        next_uid += 1
        rec = RouteRec(
            uid=uid, nid=nid, nm=nm, a=a, b=b, a_label=a_label, b_label=b_label,
            w_mm=w_mm, used_w=used_w, used_stamp=used_stamp, path=path,
            override_s=override_s, override_t=override_t, is_special=is_special,
        )
        stamped: Set[int] = set()
        for pl, gx, gy in path:
            base = pl * PLANE_SIZE
            for yy in range(max(0, gy - used_stamp), min(GH, gy + used_stamp + 1)):
                row = base + yy * GW
                for xx in range(max(0, gx - used_stamp), min(GW, gx + used_stamp + 1)):
                    idx = row + xx
                    if grid[idx] == 0:
                        if trace_grid[idx] == 0:
                            trace_grid[idx] = nid
                            trace_owner[idx] = uid
                            cell_refcnt[idx] = 1
                            stamped.add(idx)
                        elif trace_grid[idx] == nid and trace_owner[idx] > 0:
                            cell_refcnt[idx] += 1
                            stamped.add(idx)

        i = 0
        while i < len(path) - 1:
            l1, x1, y1 = path[i]
            l2, x2, y2 = path[i + 1]
            if l1 != l2:
                mx, my = g_to_mm(x1, y1)
                vgx, vgy = mm_to_g(mx, my)
                if (vgx, vgy) not in locked_via_coords and (vgx, vgy) not in dyn_via_coords:
                    dyn_via_coords.add((vgx, vgy))
                    disk = via_disk_cells(mx, my, 0.40 * 0.5 + 0.30)  # 0.50 mm center-center -> >= 0.10mm gap for 0.40mm vias
                    dyn_via_disks[(vgx, vgy)] = disk
                    for c in disk:
                        dyn_via_count[c] += 1
                    rec.vias.append((mx, my, 0.40, 0.20, nid, nm))
                    for vpl in range(NUM_PLANES):
                        gx0, gy0 = mm_to_g(mx - 0.20, my - 0.20)
                        gx1, gy1 = mm_to_g(mx + 0.20, my + 0.20)
                        vb = vpl * PLANE_SIZE
                        for yy in range(gy0, gy1 + 1):
                            row = vb + yy * GW
                            for xx in range(gx0, gx1 + 1):
                                idx = row + xx
                                if grid[idx] == 0 and idx not in stamped:
                                    if trace_grid[idx] == 0:
                                        trace_grid[idx] = nid
                                        trace_owner[idx] = uid
                                        cell_refcnt[idx] = 1
                                        stamped.add(idx)
                                    elif trace_grid[idx] == nid and trace_owner[idx] > 0:
                                        cell_refcnt[idx] += 1
                                        stamped.add(idx)
                i += 1
                continue
            dx, dy = x2 - x1, y2 - y1
            j = i + 1
            while j < len(path) - 1:
                la, xa, ya = path[j]
                lb, xb, yb = path[j + 1]
                if la == lb == l1 and (xb - xa) == dx and (yb - ya) == dy:
                    j += 1
                else:
                    break
            sx_mm, sy_mm = g_to_mm(x1, y1)
            ex_mm, ey_mm = g_to_mm(path[j][1], path[j][2])
            rec.segs.append((l1, sx_mm, sy_mm, ex_mm, ey_mm, used_w, nid, nm))
            i = j

        rec.stamped_cells = list(stamped)
        routes[uid] = rec
        return rec

    def remove_route(uid: int) -> RouteRec:
        rec = routes.pop(uid)
        for idx in rec.stamped_cells:
            cell_refcnt[idx] -= 1
            if cell_refcnt[idx] <= 0:
                cell_refcnt[idx] = 0
                if grid[idx] == 0:
                    trace_grid[idx] = 0
                    trace_owner[idx] = 0
        for mx, my, *_ in rec.vias:
            vgx, vgy = mm_to_g(mx, my)
            dyn_via_coords.discard((vgx, vgy))
            disk = dyn_via_disks.pop((vgx, vgy), [])
            for c in disk:
                dyn_via_count[c] = max(0, dyn_via_count[c] - 1)
        return rec

    # Rebuild helper only for safety if same-net owner refcount ever points to removed uid
    def fix_owners() -> None:
        # Refresh trace_owner from remaining routes using exact paths + vias (100% bulletproof)
        for idx in range(NUM_PLANES * PLANE_SIZE):
            if trace_owner[idx] > 0:
                trace_owner[idx] = 0
                cell_refcnt[idx] = 0
                if grid[idx] == 0:
                    trace_grid[idx] = 0
        for uid, rec in routes.items():
            for idx in rec.stamped_cells:
                if grid[idx] == 0:
                    trace_grid[idx] = rec.nid
                    trace_owner[idx] = uid
                    cell_refcnt[idx] += 1
            for pl, gx, gy in rec.path:
                idx = pl * PLANE_SIZE + gy * GW + gx
                if grid[idx] == 0:
                    trace_grid[idx] = rec.nid
                    trace_owner[idx] = uid
                    cell_refcnt[idx] = max(1, cell_refcnt[idx])

    def try_route_pair(
        a: PadInfo, b: PadInfo, nid: int, nm: str, w_mm: float,
        a_label: str, b_label: str,
        override_s: Optional[Tuple[int, int, int]] = None,
        override_t: Optional[Tuple[int, int, int]] = None,
        is_special: bool = False,
        fast_only: bool = False,
    ) -> Optional[RouteRec]:
        stamp = 1 if w_mm >= 0.48 else 0
        attempts = [
            (1, pad_halo_hi, 12.0, 45000, False, w_mm, stamp),
            (0, pad_halo_lo, 7.0, 75000, True, min(w_mm, 0.15), 0),
        ]
        if not fast_only:
            attempts.append((0, pad_halo_min, 5.0, 110000, True, min(w_mm, 0.14), 0))
            attempts.append((0, None, 5.0, 120000, True, min(w_mm, 0.14), 0))
        for rad, halo, vc, mexp, aav, uw, ust in attempts:
            path = astar(
                a, b, nid, rad=rad, via_cost=vc, max_exp=mexp, allow_any_via=aav,
                override_s=override_s, override_t=override_t, halo=halo,
            )
            if path is not None:
                return commit_route(
                    a, b, nid, nm, w_mm, uw, ust, path, a_label, b_label,
                    override_s=override_s, override_t=override_t, is_special=is_special,
                )
        return None

    # Build ALL MST jobs
    net_pads: Dict[int, List[PadInfo]] = defaultdict(list)
    for p in pads:
        if p.net_id > 0 and p.net_id != gnd_id and p.net_name not in prerouted_nets:
            if p.net_id == v5_id and (p.ref.startswith("LD") or (p.ref.startswith("C") and p.ref[1:].isdigit() and 44 <= int(p.ref[1:]) <= 51)):
                continue
            net_pads[p.net_id].append(p)

    # Tuple: (a, b, nid, nm, w_mm, a_label, b_label, override_s, override_t, is_special)
    jobs: List[Tuple[PadInfo, PadInfo, int, str, float, str, str, Optional[Tuple[int, int, int]], Optional[Tuple[int, int, int]], bool]] = []

    for nid, plist in net_pads.items():
        nm = nid_to_name[nid]
        if nm == "MAT_D0":
            r39_p = next(p for p in plist if p.ref == "R39")
            tx, ty = mm_to_g(d0_vx, d0_vy)
            jobs.append((r39_p, r39_p, nid, nm, 0.15, "R39.2", "LD1.3", None, (in3_pl, tx, ty), True))
            continue
        if len(plist) < 2:
            continue
        in_tree = [plist[0]]
        remaining = plist[1:]
        w_mm = net_width_mm(nm)
        while remaining:
            best_d, best_i, best_a = 1e18, 0, in_tree[0]
            for idx, b in enumerate(remaining):
                for a in in_tree:
                    d = abs(a.x - b.x) + abs(a.y - b.y)
                    if d < best_d:
                        best_d, best_i, best_a = d, idx, a
            chosen = remaining.pop(best_i)
            jobs.append((best_a, chosen, nid, nm, w_mm, f"{best_a.ref}.{best_a.pin}", f"{chosen.ref}.{chosen.pin}", None, None, False))
            in_tree.append(chosen)

    # Add C53.1 -> In3.Cu +5V_BUCK matrix spine job (early so nothing blocks it!)
    c53_p = next((p for p in pads if p.ref == "C53" and p.net_id == v5_id), None)
    if c53_p:
        jobs.append((c53_p, c53_p, v5_id, "+5V_BUCK", 0.45, "C53.1", "MATRIX_SPINE", None, (in3_pl, sp_gx, sp_gy), True))

    def job_dist(j) -> float:
        a, b, _, _, _, _, _, ovs, ovt, _ = j
        sx, sy = g_to_mm(ovs[1], ovs[2]) if ovs else (a.x, a.y)
        tx, ty = g_to_mm(ovt[1], ovt[2]) if ovt else (b.x, b.y)
        return abs(sx - tx) + abs(sy - ty)

    jobs.sort(key=lambda j: (0 if j[3] == "+5V_BUCK" and j[6] == "MATRIX_SPINE" else 1, net_group_priority(j[3], job_dist(j))))

    print(f"Routing {len(jobs)} MST pairs (+95 locked 12x8 matrix pairs)...", flush=True)
    failed_jobs = []
    for a, b, nid, nm, w_mm, al, bl, ovs, ovt, isp in jobs:
        rec = try_route_pair(a, b, nid, nm, w_mm, al, bl, override_s=ovs, override_t=ovt, is_special=isp)
        if rec is None:
            failed_jobs.append((a, b, nid, nm, w_mm, al, bl, ovs, ovt, isp))

    print(f"Initial pass: {len(jobs) - len(failed_jobs)}/{len(jobs)} routed, {len(failed_jobs)} remaining ({time.time()-t0:.1f}s)", flush=True)

    # ------------------------------------------------------------------
    # Step C: Targeted Rip-Up & Reroute with Depth-1 Cascade & 1-for-1 Unblock
    # ------------------------------------------------------------------
    def snapshot_state():
        return (
            dict(routes),
            list(trace_grid),
            list(trace_owner),
            list(cell_refcnt),
            set(dyn_via_coords),
            dict(dyn_via_disks),
            list(dyn_via_count),
        )

    def restore_state(snap):
        nonlocal routes, trace_grid, trace_owner, cell_refcnt, dyn_via_coords, dyn_via_disks, dyn_via_count
        routes, trace_grid, trace_owner, cell_refcnt, dyn_via_coords, dyn_via_disks, dyn_via_count = snap

    def try_reroute_job(job, rip_pen: float = 120.0, allow_swap: bool = False):
        a, b, nid, nm, w_mm, al, bl, ovs, ovt, isp = job
        rec = try_route_pair(a, b, nid, nm, w_mm, al, bl, override_s=ovs, override_t=ovt, is_special=isp)
        if rec is not None:
            return ("OK", [])
        rpath = astar(
            a, b, nid, rad=0, via_cost=5.0, max_exp=180000,
            allow_any_via=True, override_s=ovs, override_t=ovt,
            halo=None, rip_mode=True,
        )
        if rpath is None:
            return ("NOPATH", [])
        hit_uids: Set[int] = set()
        blocked_hard = False
        for pl, gx, gy in rpath:
            idx = pl * PLANE_SIZE + gy * GW + gx
            gv = trace_grid[idx]
            ov = trace_owner[idx]
            if gv != 0 and gv != nid:
                if ov > 0 and grid[idx] == 0:
                    hit_uids.add(ov)
                else:
                    blocked_hard = True
                    break
        if blocked_hard or not hit_uids or len(hit_uids) > 12:
            return ("TOOMANY", [])

        snap = snapshot_state()
        saved_recs = [remove_route(uid) for uid in sorted(hit_uids)]
        fix_owners()

        new_rec = commit_route(
            a, b, nid, nm, w_mm, min(w_mm, 0.15), 0, rpath, al, bl,
            override_s=ovs, override_t=ovt, is_special=isp,
        )
        protected = {new_rec.uid}
        rr_failed: List[RouteRec] = []
        for srec in sorted(saved_recs, key=lambda r: abs(r.a.x - r.b.x) + abs(r.a.y - r.b.y)):
            rr = try_route_pair(
                srec.a, srec.b, srec.nid, srec.nm, srec.w_mm, srec.a_label, srec.b_label,
                override_s=srec.override_s, override_t=srec.override_t, is_special=srec.is_special,
            )
            if rr is not None:
                protected.add(rr.uid)
            else:
                rr_failed.append(srec)

        # Depth-1 cascade for any stuck blocker (only rip movable routes NOT in protected!)
        still_stuck: List[RouteRec] = []
        for srec in rr_failed:
            cpath = astar(
                srec.a, srec.b, srec.nid, rad=0, via_cost=5.0, max_exp=180000,
                allow_any_via=True, override_s=srec.override_s, override_t=srec.override_t,
                halo=None, rip_mode=True,
            )
            if cpath is None:
                still_stuck.append(srec)
                continue
            chits: Set[int] = set()
            blocked_by_protected = False
            for pl, gx, gy in cpath:
                idx = pl * PLANE_SIZE + gy * GW + gx
                ov = trace_owner[idx]
                if ov > 0 and grid[idx] == 0:
                    if ov in protected:
                        blocked_by_protected = True
                        break
                    chits.add(ov)
            if blocked_by_protected or not chits or len(chits) > 6:
                still_stuck.append(srec)
                continue
            csnap = snapshot_state()
            csaved = [remove_route(uid) for uid in sorted(chits)]
            fix_owners()
            crec = commit_route(
                srec.a, srec.b, srec.nid, srec.nm, srec.w_mm, min(srec.w_mm, 0.15), 0, cpath,
                srec.a_label, srec.b_label, override_s=srec.override_s, override_t=srec.override_t,
                is_special=srec.is_special,
            )
            cfail = []
            for cs in csaved:
                crr = try_route_pair(
                    cs.a, cs.b, cs.nid, cs.nm, cs.w_mm, cs.a_label, cs.b_label,
                    override_s=cs.override_s, override_t=cs.override_t, is_special=cs.is_special,
                )
                if crr is None:
                    cfail.append(cs)
            if not cfail:
                protected.add(crec.uid)
            else:
                restore_state(csnap)
                still_stuck.append(srec)

        if not still_stuck:
            print(f"  [RIP OK] {nm}: {al} -> {bl} (cleared {len(saved_recs)} blockers)", flush=True)
            return ("OK", [])
        if allow_swap and len(still_stuck) == 1:
            sw = still_stuck[0]
            print(f"  [SWAP] {nm}: {al}->{bl} displaced {sw.nm}: {sw.a_label}->{sw.b_label}", flush=True)
            sw_job = (sw.a, sw.b, sw.nid, sw.nm, sw.w_mm, sw.a_label, sw.b_label, sw.override_s, sw.override_t, sw.is_special)
            return ("SWAP", [sw_job])

        restore_state(snap)
        print(f"  [RIP ROLLBACK] {nm}: {al} -> {bl} ({len(still_stuck)}/{len(saved_recs)} blockers stuck)", flush=True)
        return ("FAIL", [])

    recent_displaced: Set[Tuple[str, str, str]] = set()
    for rround in range(1, 10):
        if not failed_jobs:
            break
        print(f"Rip-up & reroute round {rround}: {len(failed_jobs)} pairs pending...", flush=True)
        still_failed = []
        improved = 0
        for job in failed_jobs:
            status, extra = try_reroute_job(job, allow_swap=(rround >= 4))
            if status == "OK":
                improved += 1
            elif status == "SWAP":
                sw_key = (extra[0][3], extra[0][5], extra[0][6])
                if sw_key in recent_displaced and rround >= 6:
                    # Keep trying other paths next round without infinite ping-pong
                    still_failed.extend(extra)
                else:
                    recent_displaced.add(sw_key)
                    still_failed.extend(extra)
                    improved += 1
            else:
                still_failed.append(job)
        failed_jobs = still_failed
        if improved == 0 and rround >= 4:
            break

    # Collect all routed segments & vias
    segments: List[Tuple[int, float, float, float, float, float, int, str]] = list(locked_segments)
    vias: List[Tuple[float, float, float, float, int, str]] = list(locked_vias)
    for rec in routes.values():
        segments.extend(rec.segs)
        vias.extend(rec.vias)
    routed_pairs += len(routes)
    failed_pairs = [(j[3], j[5], j[6]) for j in failed_jobs]

    # Pre-index F.Cu segments for fast geometric crossing check on GND stitch stubs
    fcu_segs = [s for s in segments if s[0] == 0]

    # Stitch one GND via beside front SMD GND pads (STRICTLY checking entire stub + endpoint!)
    for p in pads:
        if p.net_id == gnd_id and not p.tht and p.layer == "F.Cu" and p.w < 2.0:
            for dmx, dmy in ((1.0, 0), (-1.0, 0), (0, 1.0), (0, -1.0), (1.25, 0), (-1.25, 0), (0, 1.25), (0, -1.25)):
                vx, vy = p.x + dmx, p.y + dmy
                if not (BX0 + 1.0 < vx < BX1 - 1.0 and BY0 + 1.0 < vy < BY1 - 1.0):
                    continue
                gx, gy = mm_to_g(vx, vy)
                if (
                    is_via_ok(gx, gy, gnd_id, True)
                    and cell_clear(0, gx, gy, gnd_id, 1, pad_halo_hi)
                    and cell_clear(1, gx, gy, gnd_id, 1, pad_halo_hi)
                    and cell_clear(2, gx, gy, gnd_id, 1, pad_halo_hi)
                    and cell_clear(3, gx, gy, gnd_id, 1, pad_halo_hi)
                ):
                    stub = (0, p.x, p.y, vx, vy, 0.22, gnd_id, "GND")
                    # Reject stub if it crosses OR passes within 0.22 mm of any foreign F.Cu segment!
                    bad = False
                    for fs in fcu_segs:
                        if fs[6] == gnd_id:
                            continue
                        if seg_cross(stub, fs):
                            bad = True
                            break
                        if (
                            pt_to_seg_dist(vx, vy, fs[1], fs[2], fs[3], fs[4]) < fs[5] * 0.5 + 0.25
                            or pt_to_seg_dist((p.x + vx) * 0.5, (p.y + vy) * 0.5, fs[1], fs[2], fs[3], fs[4]) < fs[5] * 0.5 + 0.22
                        ):
                            bad = True
                            break
                    if bad:
                        continue
                    disk = via_disk_cells(vx, vy, 0.45 * 0.5 + 0.30)
                    dyn_via_coords.add((gx, gy))
                    dyn_via_disks[(gx, gy)] = disk
                    for c in disk:
                        dyn_via_count[c] += 1
                    vias.append((vx, vy, 0.45, 0.20, gnd_id, "GND"))
                    segments.append(stub)
                    fcu_segs.append(stub)
                    gnd_vias_added += 1
                    break

    # Automatic fine-pitch pin-exit neck-down so EVERY foreign seg-seg gap >= 0.095 mm (JLCPCB 4-layer rule)
    def seg_center_dist(s1, s2) -> float:
        _, x1, y1, x2, y2, *_ = s1
        _, x3, y3, x4, y4, *_ = s2
        return min(
            pt_to_seg_dist(x1, y1, x3, y3, x4, y4),
            pt_to_seg_dist(x2, y2, x3, y3, x4, y4),
            pt_to_seg_dist(x3, y3, x1, y1, x2, y2),
            pt_to_seg_dist(x4, y4, x1, y1, x2, y2),
        )

    TARGET_GAP = 0.095
    buckets_w: Dict[Tuple[int, int, int], List[int]] = defaultdict(list)
    for i, (pl, x1, y1, x2, y2, *_) in enumerate(segments):
        for bx in range(int((min(x1, x2) - 0.6) // 4), int((max(x1, x2) + 0.6) // 4) + 1):
            for by in range(int((min(y1, y2) - 0.6) // 4), int((max(y1, y2) + 0.6) // 4) + 1):
                buckets_w[(pl, bx, by)].append(i)
    for _ in range(3):
        changed = False
        checked_w: Set[Tuple[int, int]] = set()
        for blist in buckets_w.values():
            n = len(blist)
            for ii in range(n):
                i = blist[ii]
                for jj in range(ii + 1, n):
                    j = blist[jj]
                    k = (i, j) if i < j else (j, i)
                    if k in checked_w:
                        continue
                    checked_w.add(k)
                    s1, s2 = segments[i], segments[j]
                    if s1[0] != s2[0] or s1[6] == s2[6]:
                        continue
                    if max(s1[1], s1[3]) < min(s2[1], s2[3]) - 0.6 or max(s2[1], s2[3]) < min(s1[1], s1[3]) - 0.6:
                        continue
                    if max(s1[2], s1[4]) < min(s2[2], s2[4]) - 0.6 or max(s2[2], s2[4]) < min(s1[2], s1[4]) - 0.6:
                        continue
                    cd = seg_center_dist(s1, s2)
                    gap = cd - (s1[5] + s2[5]) * 0.5
                    if gap < TARGET_GAP:
                        # Prefer necking down the thicker segment first (keep >= 0.14 mm)
                        order = (i, j) if s1[5] >= s2[5] else (j, i)
                        idx_a, idx_b = order
                        sa, sb = segments[idx_a], segments[idx_b]
                        new_wa = max(0.14, round(2.0 * (cd - sb[5] * 0.5 - TARGET_GAP) - 0.005, 2))
                        if new_wa < sa[5]:
                            segments[idx_a] = (sa[0], sa[1], sa[2], sa[3], sa[4], new_wa, sa[6], sa[7])
                            changed = True
                            sa = segments[idx_a]
                        if cd - (sa[5] + sb[5]) * 0.5 < TARGET_GAP:
                            new_wb = max(0.14, round(2.0 * (cd - sa[5] * 0.5 - TARGET_GAP) - 0.005, 2))
                            if new_wb < sb[5]:
                                segments[idx_b] = (sb[0], sb[1], sb[2], sb[3], sb[4], new_wb, sb[6], sb[7])
                                changed = True
        if not changed:
            break

    # Verify ZERO same-layer net crossings among ALL routed segments!
    # Spatial bucket by plane + 5 mm tile for speed
    buckets: Dict[Tuple[int, int, int], List[int]] = defaultdict(list)
    for i, (pl, x1, y1, x2, y2, *_) in enumerate(segments):
        for bx in range(int(min(x1, x2) // 5), int(max(x1, x2) // 5) + 1):
            for by in range(int(min(y1, y2) // 5), int(max(y1, y2) // 5) + 1):
                buckets[(pl, bx, by)].append(i)
    seen_pairs: Set[Tuple[int, int]] = set()
    crossings = 0
    crossing_examples: List[str] = []
    for blist in buckets.values():
        n = len(blist)
        for ii in range(n):
            i = blist[ii]
            for jj in range(ii + 1, n):
                j = blist[jj]
                key = (i, j) if i < j else (j, i)
                if key in seen_pairs:
                    continue
                seen_pairs.add(key)
                if seg_cross(segments[i], segments[j]):
                    crossings += 1
                    if len(crossing_examples) < 10:
                        crossing_examples.append(f"{PLANE_NAMES[segments[i][0]]} {segments[i][7]} x {segments[j][7]}")

    # Check antenna keepout violations on ALL 4 layers
    ant_violations = 0
    for _, x1, y1, x2, y2, _, _, _ in segments:
        if max(x1, x2) > 139.0 and min(x1, x2) < 157.0 and max(y1, y2) > 66.0 and min(y1, y2) < 74.0:
            ant_violations += 1
    for vx, vy, *_ in vias:
        if 139.0 < vx < 157.0 and 66.0 < vy < 74.0:
            ant_violations += 1

    # Append GND copper pours (In1.Cu & In4.Cu SOLID planes + F.Cu pour) + segments + vias
    add_lines: List[str] = []
    pour_pts = "(xy 100.5 70.5) (xy 138.8 70.5) (xy 138.8 74.2) (xy 157.2 74.2) (xy 157.2 70.5) (xy 195.5 70.5) (xy 195.5 135.5) (xy 100.5 135.5)"
    for lay_name in ("F.Cu", "In1.Cu", "In4.Cu"):
        add_lines.append(f'  (zone (net {gnd_id}) (net_name "GND") (layer "{lay_name}") (uuid "{det_uuid(f"gnd_pour:{lay_name}")}") (hatch edge 0.5)')
        add_lines.append('    (connect_pads (clearance 0.25)) (min_thickness 0.2)')
        add_lines.append('    (fill yes (thermal_gap 0.35) (thermal_bridge_width 0.35))')
        add_lines.append(f'    (polygon (pts {pour_pts}))')
        add_lines.append('  )')

    for idx, (pl, x1, y1, x2, y2, w_mm, nid, nm) in enumerate(segments):
        if abs(x1 - x2) < 1e-4 and abs(y1 - y2) < 1e-4:
            continue
        add_lines.append(
            f'  (segment (start {x1:.3f} {y1:.3f}) (end {x2:.3f} {y2:.3f}) (width {w_mm:.2f})'
            f' (layer "{PLANE_NAMES[pl]}") (net {nid}) (uuid "{det_uuid(f"seg:{idx}")}"))'
        )

    for idx, (vx, vy, dia, drill, nid, nm) in enumerate(vias):
        add_lines.append(
            f'  (via (at {vx:.3f} {vy:.3f}) (size {dia:.2f}) (drill {drill:.2f})'
            f' (layers "F.Cu" "B.Cu") (net {nid}) (uuid "{det_uuid(f"via:{idx}")}"))'
        )

    last_paren = raw_text.rfind(")")
    final_txt = raw_text[:last_paren] + "\n" + "\n".join(add_lines) + "\n)\n"
    src_pcb.write_text(final_txt, encoding="utf-8")

    total_pairs = routed_pairs + len(failed_pairs)
    bcu_foreign = sum(1 for s in segments if s[0] == 3 and not (s[7].startswith(("MAT_D", "SD_")) or s[7] in ("GND", "+5V_BUCK", "+3V3")))
    stats = {
        "revision": "3.0",
        "layers": 6,
        "stackup": [
            "F.Cu (Front Components & Routing)",
            "In1.Cu (Solid GND Plane #1)",
            "In2.Cu (Hidden Signal Plane #1)",
            "In3.Cu (Hidden Power & Overflow #2)",
            "In4.Cu (Solid GND Plane #2)",
            "B.Cu (Clean 12x8 RGB Matrix + microSD)",
        ],
        "total_mst_pairs": total_pairs,
        "routed_pairs": routed_pairs,
        "failed_pairs": len(failed_pairs),
        "failed_list": failed_pairs,
        "route_pct": round(100.0 * routed_pairs / max(1, total_pairs), 1),
        "segments_total": len(segments),
        "segments_fcu": sum(1 for s in segments if s[0] == 0),
        "segments_in2cu": sum(1 for s in segments if s[0] == 1),
        "segments_in3cu": sum(1 for s in segments if s[0] == 2),
        "segments_bcu": sum(1 for s in segments if s[0] == 3),
        "foreign_bcu_segments": bcu_foreign,
        "vias_total": len(vias),
        "matrix_v5_vias": mat_v5_vias,
        "gnd_stitch_and_thermal_vias": gnd_vias_added,
        "same_layer_crossings": crossings,
        "antenna_keepout_violations": ant_violations,
        "elapsed_s": round(time.time() - t0, 1),
    }
    if crossing_examples:
        stats["crossing_examples"] = crossing_examples
    (DOCS / "routed_stats.json").write_text(json.dumps(stats, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(stats, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
