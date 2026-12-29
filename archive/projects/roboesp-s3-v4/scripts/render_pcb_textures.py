#!/usr/bin/env python3
"""
Generate high-resolution (2880x1980 px, 30 px/mm) matte-black ENIG 6-layer PCB textures
and F.Cu/In2.Cu/In3.Cu/B.Cu engineering preview directly from the routed Ultimate v4.0
kicad/RoboESP-S3.kicad_pcb. All positions are read dynamically from the PCB file.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import Dict, Tuple

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
KICAD = ROOT / "kicad"
BLENDER = ROOT / "blender"
DOCS = ROOT / "docs"

sys.path.insert(0, str(ROOT / "scripts"))
import export_kicad_svgs as ex  # type: ignore

BX0, BY0, BW, BH = 100.0, 70.0, 96.0, 66.0
PX_PER_MM = 30.0
W = int(BW * PX_PER_MM)  # 2880
H = int(BH * PX_PER_MM)  # 1980


def mm(x: float, y: float) -> Tuple[float, float]:
    return (x - BX0) * PX_PER_MM, (y - BY0) * PX_PER_MM


def load_font(size: int):
    for p in (
        r"C:\Windows\Fonts\segoeuib.ttf",
        r"C:\Windows\Fonts\arialbd.ttf",
        r"C:\Windows\Fonts\consolab.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ):
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def draw_rot_rect(draw: ImageDraw.ImageDraw, cx: float, cy: float, w: float, h: float, deg: float, fill, outline=None) -> None:
    rad = math.radians(deg)
    ca, sa = math.cos(rad), math.sin(rad)
    corners = [(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)]
    pts = [(cx + px * ca + py * sa, cy - px * sa + py * ca) for px, py in corners]
    draw.polygon(pts, fill=fill, outline=outline)


def render_all() -> None:
    BLENDER.mkdir(parents=True, exist_ok=True)
    DOCS.mkdir(parents=True, exist_ok=True)

    tree = ex.parse_sexp((KICAD / "RoboESP-S3.kicad_pcb").read_text(encoding="utf-8"))
    segs = ex.find_all(tree, "segment")
    vias = ex.find_all(tree, "via")
    fps = ex.find_all(tree, "footprint")
    gtexts = ex.find_all(tree, "gr_text")

    fp_pos: Dict[str, Tuple[float, float, float, str]] = {}
    for fp in fps:
        ref = ex.get_prop(fp, "Reference", "")
        at = ex.find_one(fp, "at")
        ln = ex.find_one(fp, "layer")
        if ref and at:
            fp_pos[ref] = (
                float(at[1]), float(at[2]),
                float(at[3]) if len(at) >= 4 else 0.0,
                str(ln[1]) if ln else "F.Cu",
            )

    font_xs = load_font(14)
    font_sm = load_font(18)
    font_md = load_font(22)
    font_lg = load_font(34)

    pour_pts = [
        mm(100.5, 70.5), mm(138.8, 70.5), mm(138.8, 74.2),
        mm(157.2, 74.2), mm(157.2, 70.5), mm(195.5, 70.5),
        mm(195.5, 135.5), mm(100.5, 135.5),
    ]
    kx0, ky0 = mm(139.0, 70.0)
    kx1, ky1 = mm(157.0, 74.0)

    # ---- 1. Engineering 6-Layer Copper Preview ----
    eng = Image.new("RGBA", (W, H), (14, 22, 18, 255))
    ed = ImageDraw.Draw(eng, "RGBA")
    ed.polygon(pour_pts, fill=(18, 42, 32, 255), outline=(45, 130, 88, 180))
    ed.rectangle([kx0, ky0, kx1, ky1], fill=(80, 20, 20, 150), outline=(239, 68, 68, 235), width=4)
    ed.text(((kx0 + kx1) / 2, (ky0 + ky1) / 2), "ANTENNA KEEPOUT\n(ALL 6 LAYERS)", fill=(255, 175, 175, 245), font=font_sm, anchor="mm", align="center")

    # OLED bay dashed outline hint
    ox0, oy0 = mm(122.5, 85.0)
    ox1, oy1 = mm(157.5, 115.5)
    ed.rectangle([ox0, oy0, ox1, oy1], outline=(56, 189, 248, 150), width=4)

    for target_layer, col in (
        ("B.Cu", (56, 139, 253, 210)),
        ("In3.Cu", (168, 85, 247, 195)),
        ("In2.Cu", (245, 158, 11, 195)),
        ("F.Cu", (239, 68, 68, 228)),
    ):
        for s in segs:
            if ex.find_one(s, "layer")[1] != target_layer:
                continue
            st, en = ex.find_one(s, "start"), ex.find_one(s, "end")
            wd = float(ex.find_one(s, "width")[1]) * PX_PER_MM
            p1, p2 = mm(float(st[1]), float(st[2])), mm(float(en[1]), float(en[2]))
            r = max(2, int(round(wd)))
            ed.line([p1, p2], fill=col, width=r)
            ed.ellipse([p1[0] - r / 2, p1[1] - r / 2, p1[0] + r / 2, p1[1] + r / 2], fill=col)
            ed.ellipse([p2[0] - r / 2, p2[1] - r / 2, p2[0] + r / 2, p2[1] + r / 2], fill=col)

    for v in vias:
        at = ex.find_one(v, "at")
        sz = float(ex.find_one(v, "size")[1]) * PX_PER_MM
        dr = float(ex.find_one(v, "drill")[1]) * PX_PER_MM
        cx, cy = mm(float(at[1]), float(at[2]))
        ed.ellipse([cx - sz / 2, cy - sz / 2, cx + sz / 2, cy + sz / 2], fill=(225, 195, 105, 255))
        ed.ellipse([cx - dr / 2, cy - dr / 2, cx + dr / 2, cy + dr / 2], fill=(14, 22, 18, 255))

    for fp in fps:
        at = ex.find_one(fp, "at")
        fx, fy = float(at[1]), float(at[2])
        frot = float(at[3]) if len(at) >= 4 else 0.0
        flay = str(ex.find_one(fp, "layer")[1])
        for p in ex.find_all(fp, "pad"):
            ptype = p[2]
            pat, psz = ex.find_one(p, "at"), ex.find_one(p, "size")
            rad = math.radians(frot)
            px = fx + float(pat[1]) * math.cos(rad) + float(pat[2]) * math.sin(rad)
            py = fy - float(pat[1]) * math.sin(rad) + float(pat[2]) * math.cos(rad)
            pw, ph = float(psz[1]) * PX_PER_MM, float(psz[2]) * PX_PER_MM
            cx, cy = mm(px, py)
            if ptype == "np_thru_hole":
                ed.ellipse([cx - pw / 2, cy - ph / 2, cx + pw / 2, cy + ph / 2], fill=(14, 22, 18, 255), outline=(220, 220, 220, 255), width=4)
            elif ptype == "thru_hole":
                ed.ellipse([cx - pw / 2, cy - ph / 2, cx + pw / 2, cy + ph / 2], fill=(215, 175, 70, 255))
                dr = ex.find_one(p, "drill")
                if dr and dr[1] != "oval":
                    d = float(dr[1]) * PX_PER_MM
                    ed.ellipse([cx - d / 2, cy - d / 2, cx + d / 2, cy + d / 2], fill=(14, 22, 18, 255))
            else:
                pcol = (96, 165, 250, 200) if flay == "B.Cu" else (218, 178, 72, 235)
                draw_rot_rect(ed, cx, cy, pw, ph, frot, fill=pcol)

    for gt in gtexts:
        if str(ex.find_one(gt, "layer")[1]) != "F.SilkS":
            continue
        at = ex.find_one(gt, "at")
        cx, cy = mm(float(at[1]), float(at[2]))
        ed.text((cx, cy), str(gt[1]), fill=(240, 244, 248, 230), font=font_sm, anchor="mm")
    ed.rectangle([2, 2, W - 3, H - 3], outline=(250, 204, 21, 255), width=6)
    ed.rectangle([W - 820, H - 64, W - 18, H - 16], fill=(10, 14, 18, 225), outline=(80, 90, 100, 200), width=2)
    ed.text((W - 419, H - 40), "v4.0  RED=F.Cu  AMBER=In2.Cu  VIOLET=In3.Cu  BLUE=B.Cu  (In1/In4=GND)", fill=(235, 240, 246, 255), font=font_xs, anchor="mm")
    eng.convert("RGB").save(DOCS / "pcb_routed_preview.png", quality=95)

    # ---- 2. Matte-Black ENIG Top Texture (N16R8, 4x 220uF SMD, Mode Jumpers R57-R69) ----
    top = Image.new("RGBA", (W, H), (22, 25, 29, 255))
    td = ImageDraw.Draw(top, "RGBA")
    td.polygon(pour_pts, fill=(30, 35, 38, 255))
    for s in segs:
        if ex.find_one(s, "layer")[1] != "F.Cu":
            continue
        st, en = ex.find_one(s, "start"), ex.find_one(s, "end")
        wd = float(ex.find_one(s, "width")[1]) * PX_PER_MM
        p1, p2 = mm(float(st[1]), float(st[2])), mm(float(en[1]), float(en[2]))
        r = max(3, int(round(wd)))
        td.line([p1, p2], fill=(52, 60, 62, 255), width=r + 2)
        td.line([p1, p2], fill=(40, 48, 50, 255), width=r)

    for v in vias:
        at = ex.find_one(v, "at")
        sz = float(ex.find_one(v, "size")[1]) * PX_PER_MM
        dr = float(ex.find_one(v, "drill")[1]) * PX_PER_MM
        cx, cy = mm(float(at[1]), float(at[2]))
        td.ellipse([cx - sz / 2, cy - sz / 2, cx + sz / 2, cy + sz / 2], fill=(195, 162, 82, 255))
        td.ellipse([cx - dr / 2, cy - dr / 2, cx + dr / 2, cy + dr / 2], fill=(16, 18, 21, 255))

    for fp in fps:
        at = ex.find_one(fp, "at")
        fx, fy = float(at[1]), float(at[2])
        frot = float(at[3]) if len(at) >= 4 else 0.0
        flay = str(ex.find_one(fp, "layer")[1])
        for p in ex.find_all(fp, "pad"):
            ptype = p[2]
            if flay == "B.Cu" and ptype not in ("thru_hole", "np_thru_hole"):
                continue
            pat, psz = ex.find_one(p, "at"), ex.find_one(p, "size")
            rad = math.radians(frot)
            px = fx + float(pat[1]) * math.cos(rad) + float(pat[2]) * math.sin(rad)
            py = fy - float(pat[1]) * math.sin(rad) + float(pat[2]) * math.cos(rad)
            pw, ph = float(psz[1]) * PX_PER_MM, float(psz[2]) * PX_PER_MM
            cx, cy = mm(px, py)
            if ptype == "np_thru_hole":
                td.ellipse([cx - pw * 0.85, cy - ph * 0.85, cx + pw * 0.85, cy + ph * 0.85], fill=(210, 174, 78, 255))
                td.ellipse([cx - pw / 2, cy - ph / 2, cx + pw / 2, cy + ph / 2], fill=(10, 12, 14, 255))
            elif ptype == "thru_hole":
                td.ellipse([cx - pw / 2, cy - ph / 2, cx + pw / 2, cy + ph / 2], fill=(216, 178, 82, 255))
                dr = ex.find_one(p, "drill")
                if dr and dr[1] != "oval":
                    d = float(dr[1]) * PX_PER_MM
                    td.ellipse([cx - d / 2, cy - d / 2, cx + d / 2, cy + d / 2], fill=(10, 12, 14, 255))
            else:
                draw_rot_rect(td, cx, cy, pw, ph, frot, fill=(216, 178, 82, 255))

    for gt in gtexts:
        if str(ex.find_one(gt, "layer")[1]) != "F.SilkS":
            continue
        at = ex.find_one(gt, "at")
        cx, cy = mm(float(at[1]), float(at[2]))
        td.text((cx, cy), str(gt[1]), fill=(242, 244, 246, 245), font=font_sm, anchor="mm")

    def box_ref(draw_ctx, ref: str, w_mm: float, h_mm: float, fill, outline, label: str = "", lcol=(240, 240, 240, 255), font=font_sm, flip_x: bool = False):
        if ref not in fp_pos:
            return
        x, y, rot, _ = fp_pos[ref]
        cx, cy = mm(x, y)
        if flip_x:
            cx = W - cx
        if abs((rot % 180) - 90) < 10 and ref not in ("J1",):
            w_mm, h_mm = h_mm, w_mm
        hw, hh = w_mm * PX_PER_MM / 2, h_mm * PX_PER_MM / 2
        draw_ctx.rectangle([cx - hw, cy - hh, cx + hw, cy + hh], fill=fill, outline=outline, width=4)
        if label:
            draw_ctx.text((cx, cy), label, fill=lcol, font=font, anchor="mm")

    # ESP32-S3-WROOM-1-N16R8
    ux, uy, _, _ = fp_pos["U1"]
    ucx, ucy = mm(ux, uy + 2.5)
    td.rectangle([ucx - 270, ucy - 300, ucx + 270, ucy + 300], fill=(24, 28, 32, 255), outline=(170, 175, 180, 255), width=4)
    td.rectangle([ucx - 234, ucy - 225, ucx + 234, ucy + 225], fill=(188, 194, 200, 255), outline=(120, 125, 130, 255), width=4)
    td.text((ucx, ucy), "ESP32-S3\nWROOM-1\nN16R8", fill=(40, 44, 52, 255), font=font_lg, anchor="mm", align="center")
    ax, ay = mm(ux, 72.1)
    td.rectangle([ax - 240, ay - 60, ax + 240, ay + 55], fill=(20, 22, 26, 255), outline=(70, 75, 80, 255), width=2)
    for k in range(5):
        ox = ax - 190 + k * 85
        td.line([(ox, ay + 35), (ox, ay - 36), (ox + 42, ay - 36), (ox + 42, ay + 35)], fill=(214, 176, 80, 255), width=10)

    box_ref(td, "J1", 8.2, 9.2, (190, 196, 202, 255), (110, 116, 122, 255), "USB-C", (40, 44, 50, 255))
    box_ref(td, "J3", 10.0, 5.8, (238, 236, 228, 255), (180, 178, 170, 255), "2S BAT", (40, 44, 50, 255))
    box_ref(td, "SW3", 6.8, 3.6, (165, 170, 176, 255), (80, 84, 88, 255), "ON/OFF", (20, 22, 24, 255))
    box_ref(td, "U2", 4.4, 4.4, (28, 30, 34, 255), (115, 120, 125, 255), "IP2326", font=font_xs)
    box_ref(td, "U3", 3.2, 2.2, (28, 30, 34, 255), (115, 120, 125, 255))
    box_ref(td, "Q6", 4.8, 5.4, (28, 30, 34, 255), (115, 120, 125, 255), "AO4407", font=font_xs)
    box_ref(td, "U4", 3.2, 2.2, (28, 30, 34, 255), (115, 120, 125, 255))
    box_ref(td, "U5", 3.0, 2.0, (28, 30, 34, 255), (115, 120, 125, 255))
    box_ref(td, "U8", 4.2, 4.2, (28, 30, 34, 255), (115, 120, 125, 255), "MPU", font=font_xs)
    box_ref(td, "U10", 4.4, 9.7, (28, 30, 34, 255), (125, 130, 136, 255), "9685", font=font_xs)
    box_ref(td, "U11", 4.4, 7.8, (28, 30, 34, 255), (125, 130, 136, 255), "9555", font=font_xs)
    box_ref(td, "U6", 5.0, 5.6, (28, 30, 34, 255), (120, 125, 130, 255), "DRV1", font=font_xs)
    box_ref(td, "U7", 5.0, 5.6, (28, 30, 34, 255), (120, 125, 130, 255), "DRV2", font=font_xs)
    box_ref(td, "L1", 6.2, 6.2, (74, 78, 84, 255), (45, 48, 52, 255), "2R2", (235, 238, 240, 255), font_md)
    box_ref(td, "L2", 6.2, 6.2, (74, 78, 84, 255), (45, 48, 52, 255), "100", (235, 238, 240, 255), font_md)
    box_ref(td, "L3", 4.0, 4.0, (74, 78, 84, 255), (45, 48, 52, 255), "2R2", font=font_xs)
    for ref, lbl in (("J4", "M1"), ("J5", "M2"), ("J6", "M3"), ("J7", "M4")):
        box_ref(td, ref, 7.6, 8.2, (28, 122, 68, 255), (18, 84, 46, 255), lbl, (240, 255, 240, 255), font_md)
    for ref in ("C31", "C35", "C43", "C53"):
        cx, cy = mm(fp_pos[ref][0], fp_pos[ref][1])
        sq = 3.3 * PX_PER_MM
        r = 3.15 * PX_PER_MM
        td.rectangle([cx - sq, cy - sq, cx + sq, cy + sq], fill=(30, 32, 36, 255), outline=(145, 150, 158, 255), width=3)
        td.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(208, 214, 222, 255), outline=(120, 128, 138, 255), width=5)
        td.arc([cx - r + 8, cy - r + 8, cx + r - 8, cy + r - 8], 130, 230, fill=(36, 62, 122, 255), width=16)
        td.text((cx + 8, cy), "220µF\nSMD", fill=(32, 36, 44, 255), font=font_xs, anchor="mm", align="center")
    # 0R mode jumpers visual block (R57-60, R65, R68 populated amber; DNP empty pads)
    for rref in ("R57", "R58", "R59", "R60", "R65", "R68"):
        box_ref(td, rref, 1.8, 1.0, (24, 28, 34, 255), (216, 178, 82, 255), "0R", (250, 204, 21, 255), font=load_font(10))
    for rref in ("R61", "R62", "R63", "R64", "R66", "R69"):
        box_ref(td, rref, 1.8, 1.0, (32, 38, 44, 255), (120, 128, 138, 255))
    box_ref(td, "SW1", 4.4, 3.6, (210, 212, 216, 255), (120, 124, 128, 255), "RST", (35, 38, 42, 255), font_xs)
    box_ref(td, "SW2", 4.4, 3.6, (210, 212, 216, 255), (120, 124, 128, 255), "BOOT", (35, 38, 42, 255), font_xs)
    box_ref(td, "D3", 2.4, 2.2, (245, 245, 245, 255), (180, 180, 180, 255))
    for ref in ("D1", "D2"):
        box_ref(td, ref, 4.4, 2.6, (26, 28, 32, 255), (120, 124, 128, 255), "SS34", font=font_xs)
    box_ref(td, "J8", 6.0, 4.0, (240, 238, 230, 255), (170, 168, 160, 255), "QWIIC", (40, 44, 48, 255), font_xs)
    box_ref(td, "J2", 2.6, 10.2, (34, 36, 40, 255), (120, 120, 120, 255), "UART0", font=font_xs)
    for ref in ("J10", "J11", "J12", "J13"):
        box_ref(td, ref, 2.5, 7.6, (34, 36, 40, 255), (110, 110, 110, 255))
    box_ref(td, "J17", 5.2, 17.8, (34, 36, 40, 255), (120, 120, 120, 255), "PWM 4-15", font=font_xs)
    box_ref(td, "J18", 5.2, 25.4, (34, 36, 40, 255), (120, 120, 120, 255), "PCA9555 2x10", font=font_xs)
    box_ref(td, "J19", 5.2, 20.3, (34, 36, 40, 255), (120, 120, 120, 255), "DEVKIT 2x8", font=font_xs)
    box_ref(td, "J9", 2.6, 10.2, (34, 36, 40, 255), (110, 110, 110, 255), "SR04", font=font_xs)
    box_ref(td, "J14", 4.4, 8.2, (240, 238, 230, 255), (170, 168, 160, 255), "EL", (40, 44, 48, 255), font_xs)
    box_ref(td, "J15", 4.4, 8.2, (240, 238, 230, 255), (170, 168, 160, 255), "ER", (40, 44, 48, 255), font_xs)
    top.convert("RGB").save(BLENDER / "top_albedo.png", quality=95)

    # ---- 3. Matte-Black ENIG Bottom Texture (Ultimate v4.0 All-in-One Back!) ----
    bot = Image.new("RGBA", (W, H), (16, 19, 23, 255))
    bd = ImageDraw.Draw(bot, "RGBA")
    bd.polygon(pour_pts, fill=(19, 22, 26, 255))
    for s in segs:
        if ex.find_one(s, "layer")[1] != "B.Cu":
            continue
        st, en = ex.find_one(s, "start"), ex.find_one(s, "end")
        wd = float(ex.find_one(s, "width")[1]) * PX_PER_MM
        p1, p2 = mm(float(st[1]), float(st[2])), mm(float(en[1]), float(en[2]))
        r = max(3, int(round(wd)))
        bd.line([p1, p2], fill=(28, 33, 39, 255), width=r + 1)
    # Tented / resin-capped matte-black vias
    for v in vias:
        at = ex.find_one(v, "at")
        sz = float(ex.find_one(v, "size")[1]) * PX_PER_MM
        cx, cy = mm(float(at[1]), float(at[2]))
        bd.ellipse([cx - sz / 2, cy - sz / 2, cx + sz / 2, cy + sz / 2], fill=(22, 26, 30, 255))

    for fp in fps:
        at = ex.find_one(fp, "at")
        fx, fy = float(at[1]), float(at[2])
        frot = float(at[3]) if len(at) >= 4 else 0.0
        flay = str(ex.find_one(fp, "layer")[1])
        for p in ex.find_all(fp, "pad"):
            ptype = p[2]
            if ptype not in ("thru_hole", "np_thru_hole") and flay != "B.Cu":
                continue
            pat, psz = ex.find_one(p, "at"), ex.find_one(p, "size")
            rad = math.radians(frot)
            px = fx + float(pat[1]) * math.cos(rad) + float(pat[2]) * math.sin(rad)
            py = fy - float(pat[1]) * math.sin(rad) + float(pat[2]) * math.cos(rad)
            pw, ph = float(psz[1]) * PX_PER_MM, float(psz[2]) * PX_PER_MM
            cx, cy = mm(px, py)
            if ptype == "np_thru_hole":
                bd.ellipse([cx - pw * 0.85, cy - ph * 0.85, cx + pw * 0.85, cy + ph * 0.85], fill=(210, 174, 78, 255))
                bd.ellipse([cx - pw / 2, cy - ph / 2, cx + pw / 2, cy + ph / 2], fill=(10, 12, 14, 255))
            elif ptype == "thru_hole":
                bd.ellipse([cx - pw / 2, cy - ph / 2, cx + pw / 2, cy + ph / 2], fill=(216, 178, 82, 255))
                dr = ex.find_one(p, "drill")
                if dr and dr[1] != "oval":
                    d = float(dr[1]) * PX_PER_MM
                    bd.ellipse([cx - d / 2, cy - d / 2, cx + d / 2, cy + d / 2], fill=(10, 12, 14, 255))
            else:
                draw_rot_rect(bd, cx, cy, pw, ph, frot, fill=(216, 178, 82, 255))

    bd.rectangle([kx0, ky0, kx1, ky1], fill=(22, 25, 29, 255), outline=(65, 70, 75, 255), width=2)
    bot_flip = bot.transpose(Image.FLIP_LEFT_RIGHT)
    bfd = ImageDraw.Draw(bot_flip, "RGBA")

    # 1.3" OLED Bay (unlit glass outline on bottom_albedo)
    f0 = mm(122.5, 85.0)
    f1 = mm(157.5, 115.5)
    ox0, oy0 = W - f1[0], f0[1]
    ox1, oy1 = W - f0[0], f1[1]
    bfd.rectangle([ox0, oy0, ox1, oy1], fill=(12, 16, 22, 255), outline=(225, 232, 240, 220), width=4)
    # 1.3" OLED glass bezel + J21 header bar
    bfd.rectangle([ox0 + 48, oy0 + 135, ox1 - 48, oy1 - 125], fill=(6, 8, 12, 255), outline=(70, 82, 96, 255), width=4)
    bfd.text(((ox0 + ox1) / 2, (oy0 + oy1) / 2), "1.3\" OLED BAY\nI2C 0x3C · 128×64", fill=(120, 136, 156, 230), font=load_font(34), anchor="mm", align="center")
    box_ref(bfd, "J21", 3.0, 10.6, (28, 32, 38, 255), (216, 178, 82, 255), "OLED I2C", (235, 240, 246, 255), font=font_xs, flip_x=True)

    # microSD slot (J20)
    if "J20" in fp_pos:
        sx, sy = mm(fp_pos["J20"][0], fp_pos["J20"][1])
        sx = W - sx
        hw, hh = 7.4 * PX_PER_MM, 7.2 * PX_PER_MM
        bfd.rectangle([sx - hw, sy - hh, sx + hw, sy + hh], fill=(182, 188, 196, 255), outline=(112, 118, 126, 255), width=6)
        bfd.rectangle([sx - hw + 18, sy - hh + 18, sx + hw - 18, sy + hh - 18], fill=(198, 204, 212, 255), outline=(140, 146, 154, 255), width=3)
        bfd.text((sx, sy), "microSD\nTF-01A\nPUSH-PUSH", fill=(44, 48, 56, 255), font=font_md, anchor="mm", align="center")

    # Sensors row (unobstructed!)
    box_ref(bfd, "U19", 4.2, 5.2, (28, 30, 34, 255), (140, 146, 154, 255), "RTC", font=font_xs, flip_x=True)
    box_ref(bfd, "Y1", 1.8, 3.6, (186, 192, 198, 255), (110, 116, 122, 255), "32k", (30, 34, 40, 255), font=load_font(12), flip_x=True)
    box_ref(bfd, "U15", 2.6, 4.6, (34, 24, 38, 255), (150, 140, 165, 255), "ToF", font=font_xs, flip_x=True)
    box_ref(bfd, "U14", 2.8, 2.8, (188, 192, 196, 255), (115, 120, 128, 255), "BME", (32, 36, 42, 255), font=load_font(12), flip_x=True)

    # Power meter INA226 + R50 shunt
    box_ref(bfd, "U13", 3.4, 3.4, (28, 30, 34, 255), (135, 140, 148, 255), "226", font=font_xs, flip_x=True)
    box_ref(bfd, "R50", 3.4, 1.9, (34, 38, 42, 255), (216, 178, 82, 255), "20m", (250, 204, 21, 255), font=load_font(12), flip_x=True)

    # Optional SX1262 LoRa DNP outline + U.FL
    if "U20" in fp_pos:
        lx, ly = mm(fp_pos["U20"][0], fp_pos["U20"][1])
        lx = W - lx
        hw, hh = 8.0 * PX_PER_MM, 8.0 * PX_PER_MM
        bfd.rectangle([lx - hw, ly - hh, lx + hw, ly + hh], fill=(22, 26, 32, 255), outline=(218, 178, 72, 220), width=5)
        bfd.text((lx, ly), "SX1262 LoRa\n16×16 mm\n(DNP PAD)", fill=(220, 195, 120, 240), font=font_md, anchor="mm", align="center")
    box_ref(bfd, "J23", 2.8, 2.8, (216, 178, 82, 255), (150, 120, 48, 255), "UFL", (28, 32, 38, 255), font=load_font(11), flip_x=True)

    # Audio (MAX98357A + SPK1 + INMP441), CAN (SN65HVD230 + J22), Nav (SW4), IR (U21 + D5 + Q11), 4x MOSFET + J24
    box_ref(bfd, "U16", 3.2, 3.2, (28, 30, 34, 255), (135, 140, 148, 255), "I2S", font=load_font(12), flip_x=True)
    box_ref(bfd, "SPK1", 2.4, 5.2, (36, 40, 46, 255), (216, 178, 82, 255), "SPK", font=font_xs, flip_x=True)
    box_ref(bfd, "U18", 4.2, 5.2, (28, 30, 34, 255), (135, 140, 148, 255), "CAN", font=font_xs, flip_x=True)
    box_ref(bfd, "J22", 2.6, 8.0, (34, 38, 44, 255), (216, 178, 82, 255), "CAN", font=font_xs, flip_x=True)
    box_ref(bfd, "SW4", 6.5, 6.5, (195, 200, 208, 255), (110, 116, 126, 255), "5-WAY", (30, 34, 42, 255), font=font_xs, flip_x=True)
    box_ref(bfd, "U17", 4.8, 3.8, (186, 192, 198, 255), (110, 116, 126, 255), "MIC", (30, 34, 42, 255), font=font_xs, flip_x=True)
    box_ref(bfd, "U21", 3.2, 4.8, (22, 24, 28, 255), (120, 126, 134, 255), "IR", font=font_xs, flip_x=True)
    box_ref(bfd, "D5", 2.2, 1.5, (38, 16, 32, 255), (180, 130, 160, 255), flip_x=True)
    for qref in ("Q7", "Q8", "Q9", "Q10", "Q11"):
        box_ref(bfd, qref, 2.8, 2.4, (28, 30, 34, 255), (135, 140, 148, 255), qref, font=load_font(11), flip_x=True)
    box_ref(bfd, "J24", 2.8, 12.8, (34, 38, 44, 255), (216, 178, 82, 255), "LOAD4", font=font_xs, flip_x=True)

    # Small SMD passives on back
    for rref in ("R43", "R44", "R45", "R46", "C57", "C58", "R51", "R52", "R53", "R54", "R55", "R56", "C44", "C60", "C61", "C62", "C63", "C64", "C65", "C66", "C67"):
        if rref in fp_pos:
            cx, cy = mm(fp_pos[rref][0], fp_pos[rref][1])
            cx = W - cx
            col = (142, 102, 58, 255) if rref.startswith("C") else (38, 42, 48, 255)
            bfd.rectangle([cx - 20, cy - 11, cx + 20, cy + 11], fill=col, outline=(216, 178, 82, 255), width=2)

    # 8x WS2812B-2020-V6 RGB edge status bar (LD1..LD8)
    for idx in range(1, 9):
        ref = f"LD{idx}"
        if ref in fp_pos:
            cx, cy = mm(fp_pos[ref][0], fp_pos[ref][1])
            cx = W - cx
            bfd.rectangle([cx - 32, cy - 29, cx + 32, cy + 29], fill=(238, 240, 244, 255), outline=(145, 150, 158, 255), width=3)
            bfd.ellipse([cx - 20, cy - 20, cx + 20, cy + 20], fill=(240, 238, 224, 255), outline=(185, 185, 178, 255), width=2)
            bfd.ellipse([cx - 8, cy - 8, cx + 8, cy + 8], fill=(95, 100, 110, 255))

    # Right-reading silkscreen headers
    bfd.text((W * 0.50, 220), "VL53L0X ToF  ·  BME280  ·  PCF8563 RTC  ·  SX1262 LoRa (DNP)", fill=(232, 236, 242, 245), font=load_font(22), anchor="mm")
    bfd.text((W * 0.50, H - 36), "ROBOESP-S3 ULTIMATE v4.0  ·  6-LAYER ENIG  ·  8× I2C  ·  OLED + AUDIO + CAN + IR + microSD", fill=(232, 236, 242, 245), font=load_font(22), anchor="mm")
    bot_flip.convert("RGB").save(BLENDER / "bottom_albedo.png", quality=95)

    # ---- 4. Lit Back Texture (Glowing 1.3" OLED Telemetry + Lit 8-LED RGB Status Strip!) ----
    bot_lit = bot_flip.copy()
    ld = ImageDraw.Draw(bot_lit, "RGBA")
    # Crisp cyan OLED screen mock-up
    ld.rectangle([ox0 + 48, oy0 + 135, ox1 - 48, oy1 - 125], fill=(6, 12, 22, 255), outline=(56, 189, 248, 210), width=4)
    ld.rectangle([ox0 + 54, oy0 + 141, ox1 - 54, oy0 + 220], fill=(14, 116, 144, 220))
    ld.text(((ox0 + ox1) / 2, oy0 + 180), "ROBOESP-S3 v4.0  7.92V", fill=(235, 252, 255, 255), font=load_font(34), anchor="mm")
    lines = [
        "INA226: 7.92V  0.48A  3.8W",
        "ToF: 42 cm   BME: 24.6°C",
        "IMU: OK  RTC: 23:42:08",
        "SD: LOG  CAN: ON  IR: RDY",
        "LOAD: [■][■][□][□]  8×I2C OK",
    ]
    for i, ln_txt in enumerate(lines):
        ld.text((ox0 + 82, oy0 + 265 + i * 76), ln_txt, fill=(103, 232, 249, 255), font=load_font(32), anchor="lm")

    # Glow on LD1..LD8 status bar
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow, "RGBA")
    bar_cols = [
        (56, 189, 248), (52, 211, 153), (52, 211, 153), (250, 204, 21),
        (251, 146, 60), (244, 114, 182), (168, 85, 247), (56, 189, 248),
    ]
    for idx in range(1, 9):
        ref = f"LD{idx}"
        if ref not in fp_pos:
            continue
        rc, gc, bc = bar_cols[idx - 1]
        cx, cy = mm(fp_pos[ref][0], fp_pos[ref][1])
        cx = W - cx
        for rad, alpha in ((96, 9), (74, 16), (54, 28), (38, 46), (26, 80)):
            gd.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], fill=(rc, gc, bc, alpha))
        gd.rectangle([cx - 32, cy - 29, cx + 32, cy + 29], fill=(min(255, rc + 55), min(255, gc + 55), min(255, bc + 55), 235))
        gd.ellipse([cx - 18, cy - 18, cx + 18, cy + 18], fill=(rc, gc, bc, 255))
        gd.ellipse([cx - 8, cy - 8, cx + 8, cy + 8], fill=(255, 255, 255, 255))

    bot_lit = Image.alpha_composite(bot_lit, glow)
    bot_lit.convert("RGB").save(BLENDER / "bottom_lit_albedo.png", quality=95)
    print("Saved Ultimate v4.0 6-layer CAD textures & copper preview!")


if __name__ == "__main__":
    render_all()
