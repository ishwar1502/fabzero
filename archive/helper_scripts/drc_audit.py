import sys
from pathlib import Path
from collections import defaultdict

root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(r"C:\Users\Admin\.gemini\antigravity\scratch\roboesp-s3-v4")
sys.path.insert(0, str(root / "scripts"))
import export_kicad_svgs as ex
import route_pcb as rp

tree = ex.parse_sexp((root / "kicad" / "RoboESP-S3.kicad_pcb").read_text(encoding="utf-8"))
pads, nid2nm, nm2nid = rp.extract_pads(tree)
gnd_id = nm2nid["GND"]

segs = []
for s in ex.find_all(tree, "segment"):
    st, en = ex.find_one(s, "start"), ex.find_one(s, "end")
    lay = str(ex.find_one(s, "layer")[1])
    nid = int(ex.find_one(s, "net")[1])
    w = float(ex.find_one(s, "width")[1])
    pl = rp.PLANE_NAMES.index(lay)
    segs.append((pl, float(st[1]), float(st[2]), float(en[1]), float(en[2]), w, nid, nid2nm.get(nid, "?")))

vias = []
for v in ex.find_all(tree, "via"):
    at = ex.find_one(v, "at")
    sz = float(ex.find_one(v, "size")[1])
    dr = float(ex.find_one(v, "drill")[1])
    nid = int(ex.find_one(v, "net")[1])
    vias.append((float(at[1]), float(at[2]), sz, dr, nid, nid2nm.get(nid, "?")))

print(f"Loaded {len(segs)} segs, {len(vias)} vias, {len(pads)} pads")

# 1. Exact crossings
print("\n=== Crossings ===")
for i in range(len(segs)):
    for j in range(i + 1, len(segs)):
        if rp.seg_cross(segs[i], segs[j]):
            print("  CROSS:", segs[i], " X ", segs[j])

# 2. Check seg-to-foreign-seg overlap/clearance (< 0.08 mm edge gap)
def seg_seg_dist(s1, s2):
    _, x1, y1, x2, y2, w1, _, _ = s1
    _, x3, y3, x4, y4, w2, _, _ = s2
    if rp.seg_cross(s1, s2):
        return -(w1 + w2) / 2
    d = min(
        rp.pt_to_seg_dist(x1, y1, x3, y3, x4, y4),
        rp.pt_to_seg_dist(x2, y2, x3, y3, x4, y4),
        rp.pt_to_seg_dist(x3, y3, x1, y1, x2, y2),
        rp.pt_to_seg_dist(x4, y4, x1, y1, x2, y2),
    )
    return d - (w1 + w2) / 2

buckets = defaultdict(list)
for i, (pl, x1, y1, x2, y2, *_) in enumerate(segs):
    for bx in range(int(min(x1, x2) // 4), int(max(x1, x2) // 4) + 1):
        for by in range(int(min(y1, y2) // 4), int(max(y1, y2) // 4) + 1):
            buckets[(pl, bx, by)].append(i)

seen = set()
min_ss = 999.0
bad_ss = []
for blist in buckets.values():
    for ii in range(len(blist)):
        i = blist[ii]
        for jj in range(ii + 1, len(blist)):
            j = blist[jj]
            k = (i, j) if i < j else (j, i)
            if k in seen: continue
            seen.add(k)
            if segs[i][0] != segs[j][0] or segs[i][6] == segs[j][6]:
                continue
            if max(segs[i][1], segs[i][3]) < min(segs[j][1], segs[j][3]) - 1.0: continue
            if max(segs[j][1], segs[j][3]) < min(segs[i][1], segs[i][3]) - 1.0: continue
            if max(segs[i][2], segs[i][4]) < min(segs[j][2], segs[j][4]) - 1.0: continue
            if max(segs[j][2], segs[j][4]) < min(segs[i][2], segs[i][4]) - 1.0: continue
            g = seg_seg_dist(segs[i], segs[j])
            if g < min_ss: min_ss = g
            if g < 0.08:
                bad_ss.append((g, segs[i], segs[j]))

print(f"\n=== Foreign seg-seg clearance: min = {min_ss:.3f} mm, count(<0.08mm) = {len(bad_ss)} ===")
for g, a, b in sorted(bad_ss, key=lambda z: z[0])[:10]:
    print(f"  gap={g:+.3f}mm  {rp.PLANE_NAMES[a[0]]} {a[7]}({a[5]:.2f}) [{a[1]:.2f},{a[2]:.2f}->{a[3]:.2f},{a[4]:.2f}] vs {b[7]}({b[5]:.2f}) [{b[1]:.2f},{b[2]:.2f}->{b[3]:.2f},{b[4]:.2f}]")

# 3. Via-via clearance
min_vv = 999.0
bad_vv = []
for i in range(len(vias)):
    for j in range(i + 1, len(vias)):
        if vias[i][4] == vias[j][4]: continue
        g = ((vias[i][0]-vias[j][0])**2 + (vias[i][1]-vias[j][1])**2)**0.5 - (vias[i][2]+vias[j][2])/2
        if g < min_vv: min_vv = g
        if g < 0.09:
            bad_vv.append((g, vias[i], vias[j]))
print(f"\n=== Foreign via-via clearance: min = {min_vv:.3f} mm, count(<0.09mm) = {len(bad_vv)} ===")
for g, a, b in sorted(bad_vv, key=lambda z: z[0])[:10]:
    print(f"  gap={g:+.3f}mm  {a[5]}({a[0]:.2f},{a[1]:.2f} d={a[2]}) vs {b[5]}({b[0]:.2f},{b[1]:.2f} d={b[2]})")

# 4. Foreign seg-pad overlap (gap < 0.0)
def seg_rect_gap(s, p):
    _, x1, y1, x2, y2, w, _, _ = s
    rx0, ry0, rx1, ry1 = p.x - p.w/2, p.y - p.h/2, p.x + p.w/2, p.y + p.h/2
    steps = max(1, int((((x2-x1)**2 + (y2-y1)**2)**0.5) / 0.1))
    md = 999.0
    for k in range(steps + 1):
        t = k / steps
        d = rp.pt_to_rect_dist(x1 + (x2-x1)*t, y1 + (y2-y1)*t, rx0, ry0, rx1, ry1)
        if d < md: md = d
    return md - w/2

bad_sp = []
for s in segs:
    pl, x1, y1, x2, y2, w, nid, nm = s
    for p in pads:
        if p.npth or p.net_id == 0 or p.net_id == nid:
            continue
        if p.tht or p.layer == rp.PLANE_NAMES[pl]:
            if max(x1,x2) < p.x-p.w/2-0.5 or min(x1,x2) > p.x+p.w/2+0.5: continue
            if max(y1,y2) < p.y-p.h/2-0.5 or min(y1,y2) > p.y+p.h/2+0.5: continue
            g = seg_rect_gap(s, p)
            if g < 0.0:
                bad_sp.append((g, s, p))
print(f"\n=== Foreign seg-pad OVERLAPS (<0mm): count = {len(bad_sp)} ===")
for g, s, p in sorted(bad_sp, key=lambda z: z[0])[:15]:
    print(f"  gap={g:+.3f}mm  {rp.PLANE_NAMES[s[0]]} {s[7]}({s[5]:.2f}) [{s[1]:.2f},{s[2]:.2f}->{s[3]:.2f},{s[4]:.2f}] vs pad {p.ref}.{p.pin}({p.net_name}) ({p.x:.2f},{p.y:.2f} {p.w:.2f}x{p.h:.2f})")

# 5. Foreign via-pad overlaps (< 0mm)
bad_vp = []
for v in vias:
    vx, vy, sz, dr, nid, nm = v
    for p in pads:
        if p.npth or p.net_id == 0 or p.net_id == nid:
            continue
        if abs(vx - p.x) > p.w/2 + sz/2 + 0.2 or abs(vy - p.y) > p.h/2 + sz/2 + 0.2:
            continue
        g = rp.pt_to_rect_dist(vx, vy, p.x-p.w/2, p.y-p.h/2, p.x+p.w/2, p.y+p.h/2) - sz/2
        if g < 0.0:
            bad_vp.append((g, v, p))
print(f"\n=== Foreign via-pad OVERLAPS (<0mm): count = {len(bad_vp)} ===")
for g, v, p in sorted(bad_vp, key=lambda z: z[0])[:15]:
    print(f"  gap={g:+.3f}mm  via {v[5]}({v[0]:.2f},{v[1]:.2f} d={v[2]}) vs pad {p.ref}.{p.pin}({p.net_name}) ({p.x:.2f},{p.y:.2f})")
