"""
RoboESP-S3 v2.0 — Blender 4.x Cycles Photorealistic Render Script

Reads footprint coordinates directly from kicad/RoboESP-S3.kicad_pcb (zero drift!)
for the 96 x 66 mm 4-layer ENIG PCB with:
  - NO buzzer
  - Top side: ESP32-S3-WROOM-1, USB-C, PCA9685, PCA9555, DevKit/IO/PWM headers,
              4x green motor terminals, 4x 470 uF caps, 2x DRV8833, IP2326, MPU-6050
  - Back side (B.Cu): 64x WS2812B-2020-V6 RGB LED matrix + 8x 0603 row bypass caps

Usage (on any machine with Blender 4.x installed):
  blender --background --python blender/render_roboesp_s3.py

Produces:
  - blender/roboesp_s3_v2.blend
  - blender/render_hero_3q.png
  - blender/render_top.png
  - blender/render_bottom_matrix.png
"""

import math
import re
from pathlib import Path
import bpy

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PCB_PATH = ROOT / "kicad" / "RoboESP-S3.kicad_pcb"
TOP_TEX = HERE / "top_albedo.png"
USE_LIT_MATRIX = True
BOT_TEX = HERE / ("bottom_lit_albedo.png" if USE_LIT_MATRIX else "bottom_albedo.png")

# Scale: 1 Blender unit = 1 cm (96 x 66 x 1.6 mm => 9.6 x 6.6 x 0.16)
BX0, BY0 = 100.0, 70.0
BW, BH, BT = 9.6, 6.6, 0.16

SMILE = [
    "..XXXX..",
    ".X....X.",
    "X.O..O.X",
    "X......X",
    "X.M..M.X",
    "X..MM..X",
    ".X....X.",
    "..XXXX..",
]
SMILE_RGB = {
    "X": (0.22, 0.74, 0.97),
    "O": (0.20, 0.83, 0.60),
    "M": (0.96, 0.45, 0.71),
}


def parse_pcb_footprints(pcb_file: Path):
    """Lightweight footprint reader (ref -> (x, y, rot, layer))."""
    txt = pcb_file.read_text(encoding="utf-8")
    fps = {}
    for blk in txt.split("\n  (footprint ")[1:]:
        rm = re.search(r'\(property "Reference" "([^"]+)"', blk)
        am = re.search(r'\(at\s+([-\d.]+)\s+([-\d.]+)(?:\s+([-\d.]+))?\)', blk)
        lm = re.search(r'\(layer "([^"]+)"\)', blk)
        if rm and am:
            fps[rm.group(1)] = (
                float(am.group(1)),
                float(am.group(2)),
                float(am.group(3) or 0.0),
                lm.group(1) if lm else "F.Cu",
            )
    return fps


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_mat(name, color, metallic=0.0, roughness=0.4, tex_path=None, emission=None, emission_strength=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if emission is not None and "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = (*emission, 1.0)
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    if tex_path and tex_path.exists():
        img = bpy.data.images.load(str(tex_path))
        tn = nt.nodes.new("ShaderNodeTexImage")
        tn.image = img
        nt.links.new(tn.outputs["Color"], bsdf.inputs["Base Color"])
    return mat


def mm_to_b(x_mm, y_mm, z_mm=0.0, bottom=False):
    """Map KiCad mm (100..196, 70..136) into Blender cm centered at origin."""
    cx = ((x_mm - BX0) - 48.0) / 10.0
    cy = (33.0 - (y_mm - BY0)) / 10.0
    cz = (-BT / 2.0 - z_mm / 10.0) if bottom else (BT / 2.0 + z_mm / 10.0)
    return cx, cy, cz


def add_box(name, x_mm, y_mm, w_mm, h_mm, t_mm, mat, rot_deg=0.0, bottom=False):
    cx, cy, cz = mm_to_b(x_mm, y_mm, t_mm / 2.0, bottom=bottom)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(cx, cy, cz), rotation=(0.0, 0.0, math.radians(rot_deg)))
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = (w_mm / 10.0, h_mm / 10.0, t_mm / 10.0)
    obj.data.materials.append(mat)
    bpy.ops.object.modifier_add(type="BEVEL")
    obj.modifiers["Bevel"].width = 0.012
    obj.modifiers["Bevel"].segments = 2
    return obj


def add_cyl(name, x_mm, y_mm, d_mm, t_mm, mat, bottom=False):
    cx, cy, cz = mm_to_b(x_mm, y_mm, t_mm / 2.0, bottom=bottom)
    bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=d_mm / 20.0, depth=t_mm / 10.0, location=(cx, cy, cz))
    obj = bpy.context.active_object
    obj.name = name
    obj.data.materials.append(mat)
    return obj


def build_board():
    fps = parse_pcb_footprints(PCB_PATH)

    m_pcb_edge = make_mat("FR4_4L_Edge", (0.24, 0.22, 0.14), 0.05, 0.58)
    m_cu_inner = make_mat("Copper_Inner", (0.78, 0.52, 0.28), 0.92, 0.28)
    m_top = make_mat("SolderMask_Top", (0.04, 0.05, 0.06), 0.08, 0.36, TOP_TEX)
    m_bot = make_mat("SolderMask_Bot", (0.04, 0.05, 0.06), 0.08, 0.36, BOT_TEX)
    m_metal = make_mat("Brushed_Steel", (0.78, 0.80, 0.82), 0.96, 0.26)
    m_ic = make_mat("IC_Epoxy", (0.05, 0.05, 0.06), 0.0, 0.42)
    m_ferrite = make_mat("Ferrite", (0.18, 0.19, 0.21), 0.15, 0.55)
    m_green = make_mat("Terminal_Green", (0.06, 0.40, 0.18), 0.0, 0.35)
    m_white = make_mat("JST_White", (0.90, 0.88, 0.82), 0.0, 0.40)
    m_cap = make_mat("Cap_Navy", (0.08, 0.14, 0.30), 0.2, 0.30)
    m_hdr = make_mat("Header_Black", (0.06, 0.06, 0.07), 0.0, 0.45)
    m_led_body = make_mat("WS2812_Body", (0.93, 0.94, 0.96), 0.0, 0.28)
    m_led_off = make_mat("WS2812_Lens_Off", (0.28, 0.30, 0.34), 0.05, 0.15)
    m_cap_smd = make_mat("MLCC_Tan", (0.56, 0.40, 0.22), 0.1, 0.38)
    m_glow = {k: make_mat(f"LED_Glow_{k}", rgb, 0.0, 0.1, emission=rgb, emission_strength=9.0) for k, rgb in SMILE_RGB.items()}

    # 4-layer FR-4 PCB body + subtle inner copper plane bands (In1.Cu / In2.Cu)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0))
    pcb = bpy.context.active_object
    pcb.name = "PCB_FR4_4Layer"
    pcb.scale = (BW, BH, BT)
    pcb.data.materials.append(m_pcb_edge)

    for z_off, nm in ((-0.024, "In1_GND_Edge"), (0.024, "In2_PWR_Edge")):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, z_off))
        pl = bpy.context.active_object
        pl.name = nm
        pl.scale = (BW + 0.002, BH + 0.002, 0.005)
        pl.data.materials.append(m_cu_inner)

    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0, 0, BT / 2.0 + 0.002))
    ptop = bpy.context.active_object
    ptop.name = "PCB_Top_Mask"
    ptop.scale = (BW, BH, 1.0)
    ptop.data.materials.append(m_top)

    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0, 0, -BT / 2.0 - 0.002), rotation=(math.pi, 0, 0))
    pbot = bpy.context.active_object
    pbot.name = "PCB_Bot_Mask"
    pbot.scale = (BW, BH, 1.0)
    pbot.data.materials.append(m_bot)

    # Top-side ESP32-S3-WROOM-1
    ux, uy, _, _ = fps["U1"]
    add_box("ESP32_PCB", ux, uy, 18.0, 25.5, 0.8, m_ic)
    add_box("ESP32_Can", ux, uy + 2.8, 16.0, 16.2, 2.4, m_metal)

    # Connectors, switches, inductors, ICs (read dynamically from PCB!)
    specs = [
        ("J1", 8.2, 9.2, 3.2, m_metal),
        ("J3", 10.0, 5.8, 7.0, m_white),
        ("SW3", 6.7, 3.6, 3.5, m_metal),
        ("SW1", 4.4, 3.6, 2.0, m_white),
        ("SW2", 4.4, 3.6, 2.0, m_white),
        ("L1", 6.0, 6.0, 3.0, m_ferrite),
        ("L2", 6.2, 6.2, 3.2, m_ferrite),
        ("L3", 4.0, 4.0, 2.0, m_ferrite),
        ("U2", 4.0, 4.0, 0.8, m_ic),
        ("U3", 2.9, 1.6, 1.1, m_ic),
        ("Q6", 4.9, 3.9, 1.5, m_ic),
        ("U4", 2.9, 1.6, 1.1, m_ic),
        ("U5", 2.9, 1.6, 1.1, m_ic),
        ("U6", 4.4, 5.0, 1.1, m_ic),
        ("U7", 4.4, 5.0, 1.1, m_ic),
        ("U8", 4.0, 4.0, 0.9, m_ic),
        ("U10", 4.4, 9.7, 1.2, m_ic),
        ("U11", 4.4, 7.8, 1.2, m_ic),
        ("U12", 2.9, 1.6, 1.1, m_ic),
        ("J2", 2.6, 10.2, 2.5, m_hdr),
        ("J8", 6.0, 4.0, 2.9, m_white),
        ("J9", 2.6, 10.2, 2.5, m_hdr),
        ("J10", 2.5, 7.6, 2.5, m_hdr),
        ("J11", 2.5, 7.6, 2.5, m_hdr),
        ("J12", 2.5, 7.6, 2.5, m_hdr),
        ("J13", 2.5, 7.6, 2.5, m_hdr),
        ("J14", 4.4, 8.2, 6.0, m_white),
        ("J15", 4.4, 8.2, 6.0, m_white),
        ("J17", 5.1, 17.8, 2.5, m_hdr),
        ("J18", 5.1, 25.4, 2.5, m_hdr),
        ("J19", 5.1, 20.3, 2.5, m_hdr),
        ("D3", 2.2, 2.0, 0.85, m_led_body),
    ]
    for ref, w, h, t, mat in specs:
        if ref in fps:
            x, y, rot, _ = fps[ref]
            add_box(ref, x, y, w, h, t, mat, rot_deg=rot)

    # 4x Green Motor Screw Terminals
    for ref in ("J4", "J5", "J6", "J7"):
        if ref in fps:
            x, y, rot, _ = fps[ref]
            add_box(f"TERM_{ref}", x, y, 7.6, 8.2, 10.0, m_green, rot_deg=rot)
            add_cyl(f"SCREW_{ref}_A", x, y - 2.0, 2.8, 10.4, m_metal)
            add_cyl(f"SCREW_{ref}_B", x, y + 2.0, 2.8, 10.4, m_metal)

    # 4x 470 uF Electrolytic Bulk Caps (C31, C35, C43, C53)
    for ref in ("C31", "C35", "C43", "C53"):
        if ref in fps:
            x, y, _, _ = fps[ref]
            add_cyl(ref, x, y, 8.0, 11.5, m_cap)
            add_cyl(f"{ref}_top", x, y, 7.2, 11.7, m_metal)

    # Back-side 64x WS2812B-2020-V6 RGB LED Matrix + 8x 0603 row bypass caps (B.Cu!)
    for r in range(8):
        cref = f"C{44 + r}"
        if cref in fps:
            x, y, rot, _ = fps[cref]
            add_box(cref, x, y, 1.6, 0.8, 0.8, m_cap_smd, rot_deg=rot, bottom=True)

    for r in range(8):
        for c in range(8):
            idx = r * 8 + (c + 1) if r % 2 == 0 else r * 8 + (8 - c)
            ref = f"LD{idx}"
            if ref not in fps:
                continue
            x, y, _, _ = fps[ref]
            add_box(f"{ref}_body", x, y, 2.2, 2.0, 0.85, m_led_body, bottom=True)
            ch = SMILE[r][c]
            lmat = m_glow[ch] if (USE_LIT_MATRIX and ch in m_glow) else m_led_off
            add_cyl(f"{ref}_lens", x, y, 1.35, 0.90, lmat, bottom=True)


def setup_studio():
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 96
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 1000

    m_bg = make_mat("Studio_Mat", (0.10, 0.11, 0.13), 0.0, 0.72)
    bpy.ops.mesh.primitive_plane_add(size=80.0, location=(0, 0, -BT / 2.0 - 0.14))
    bpy.context.active_object.data.materials.append(m_bg)

    for nm, loc, rot, energy, size in [
        ("Key", (7.5, -8.0, 9.0), (0.72, 0.1, 0.65), 420.0, 7.0),
        ("Fill", (-8.5, -4.0, 6.0), (0.85, 0.0, -0.95), 160.0, 9.0),
        ("Rim", (0.0, 9.0, 5.5), (-0.9, 0.0, 0.0), 260.0, 8.0),
    ]:
        bpy.ops.object.light_add(type="AREA", location=loc, rotation=rot)
        lt = bpy.context.active_object
        lt.name = nm
        lt.data.energy = energy
        lt.data.size = size


def render_view(cam_loc, target, fname):
    bpy.ops.object.camera_add(location=cam_loc)
    cam = bpy.context.active_object
    from mathutils import Vector
    direction = Vector(target) - Vector(cam_loc)
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = 50
    bpy.context.scene.camera = cam
    bpy.context.scene.render.filepath = str(HERE / fname)
    bpy.ops.render.render(write_still=True)


def main():
    clear_scene()
    build_board()
    setup_studio()
    bpy.ops.wm.save_as_mainfile(filepath=str(HERE / "roboesp_s3_v2.blend"))
    render_view((6.8, -8.8, 6.4), (0.0, 0.0, 0.2), "render_hero_3q.png")
    render_view((0.0, -0.01, 14.2), (0.0, 0.0, 0.0), "render_top.png")
    render_view((2.8, -6.5, -10.5), (0.0, 0.0, -0.1), "render_bottom_matrix.png")
    print("Blender v2.0 renders complete.")


if __name__ == "__main__":
    main()
