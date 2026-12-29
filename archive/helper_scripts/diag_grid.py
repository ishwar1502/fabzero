import json
import sys
from pathlib import Path

root = Path(r"C:\Users\Admin\.gemini\antigravity\scratch\roboesp-s3")
sys.path.insert(0, str(root / "scripts"))
import export_kicad_svgs as ex
import route_pcb as rp

stats = json.loads((root / "docs" / "routed_stats.json").read_text())
tree = ex.parse_sexp((root / "kicad" / "RoboESP-S3.unrouted.kicad_pcb").read_text(encoding="utf-8"))
pads, nid2nm, nm2nid = rp.extract_pads(tree)
pmap = {(p.ref, p.pin): p for p in pads}

grid = [0] * (rp.NUM_PLANES * rp.PLANE_SIZE)
for p in pads:
    if p.npth:
        for pl in range(rp.NUM_PLANES):
            rp.mark_rect(grid, pl, p.x - p.w / 2 - 0.3, p.y - p.h / 2 - 0.3, p.x + p.w / 2 + 0.3, p.y + p.h / 2 + 0.3, -1)
    elif p.net_id > 0:
        pls = (0, 1, 2) if p.tht else ((2,) if p.layer == "B.Cu" else (0,))
        for pl in pls:
            rp.mark_rect(grid, pl, p.x - p.w / 2, p.y - p.h / 2, p.x + p.w / 2, p.y + p.h / 2, p.net_id)

def free_neighbors(p):
    pl = 2 if p.layer == "B.Cu" else 0
    gx, gy = rp.mm_to_g(p.x, p.y)
    seen = {(gx, gy)}
    q = [(gx, gy)]
    maxd = 0
    while q and len(seen) < 300:
        x, y = q.pop(0)
        d = abs(x - gx) + abs(y - gy)
        if d > maxd:
            maxd = d
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = x + dx, y + dy
            if 0 <= nx < rp.GW and 0 <= ny < rp.GH and (nx, ny) not in seen:
                v = grid[pl * rp.PLANE_SIZE + ny * rp.GW + nx]
                if v == 0 or v == p.net_id:
                    seen.add((nx, ny))
                    q.append((nx, ny))
    return maxd, len(seen)

print(f"Failed pairs: {len(stats['failed_list'])}")
checked = set()
for nm, a, b in stats["failed_list"]:
    for key in (a, b):
        if key in checked:
            continue
        checked.add(key)
        ref, pin = key.split(".")
        p = pmap[(ref, pin)]
        md, sz = free_neighbors(p)
        if md < 12:
            print(f"  TRAPPED: {nm:15s} {key:8s} ({p.x:.2f},{p.y:.2f}) sz={p.w:.2f}x{p.h:.2f} lay={p.layer} maxd={md} area={sz}")

print("\n--- Fine pitch pad checks ---")
for ref in ("J1", "U1", "U2", "U5", "U6", "U7", "U8", "U10", "U11"):
    ps = sorted([p for p in pads if p.ref == ref], key=lambda z: (round(z.x, 1), round(z.y, 1)))
    min_gap = 999
    for i in range(len(ps)):
        for j in range(i + 1, len(ps)):
            a, b = ps[i], ps[j]
            if a.npth or b.npth:
                continue
            gx = max(0.0, abs(a.x - b.x) - (a.w + b.w) / 2)
            gy = max(0.0, abs(a.y - b.y) - (a.h + b.h) / 2)
            g = max(gx, gy)
            if g < min_gap:
                min_gap = g
    print(f"  {ref:4s}: {len(ps):2d} pads, min edge-to-edge gap = {min_gap:.3f} mm")
    for p in ps:
        if any(k == f"{p.ref}.{p.pin}" for _, a, b in stats["failed_list"] for k in (a, b)):
            print(f"    FAIL pad {p.pin:3s}: ({p.x:.2f},{p.y:.2f}) {p.w:.2f}x{p.h:.2f} {p.net_name}")

# Check ALL failed pairs' endpoints on the CURRENT routed PCB (did other nets wall them in?)
routed_tree = ex.parse_sexp((root / "kicad" / "RoboESP-S3.kicad_pcb").read_text(encoding="utf-8"))
rgrid = list(grid)
for s in ex.find_all(routed_tree, "segment"):
    st, en = ex.find_one(s, "start"), ex.find_one(s, "end")
    lay = str(ex.find_one(s, "layer")[1])
    nid = int(ex.find_one(s, "net")[1])
    if lay not in rp.PLANE_NAMES:
        continue
    pl = rp.PLANE_NAMES.index(lay)
    x1, y1, x2, y2 = float(st[1]), float(st[2]), float(en[1]), float(en[2])
    gx0, gy0 = rp.mm_to_g(x1, y1)
    gx1, gy1 = rp.mm_to_g(x2, y2)
    steps = max(abs(gx1 - gx0), abs(gy1 - gy0), 1)
    for k in range(steps + 1):
        gx = int(round(gx0 + (gx1 - gx0) * k / steps))
        gy = int(round(gy0 + (gy1 - gy0) * k / steps))
        if rgrid[pl * rp.PLANE_SIZE + gy * rp.GW + gx] == 0:
            rgrid[pl * rp.PLANE_SIZE + gy * rp.GW + gx] = nid

print("\n--- Trapped AFTER routing (blocked by other nets on F.Cu) ---")
checked.clear()
for nm, a, b in stats["failed_list"]:
    for key in (a, b):
        if key in checked:
            continue
        checked.add(key)
        ref, pin = key.split(".")
        p = pmap[(ref, pin)]
        pl = 2 if p.layer == "B.Cu" else 0
        gx, gy = rp.mm_to_g(p.x, p.y)
        seen = {(gx, gy)}
        q = [(gx, gy)]
        maxd = 0
        while q and len(seen) < 400:
            x, y = q.pop(0)
            maxd = max(maxd, abs(x - gx) + abs(y - gy))
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = x + dx, y + dy
                if 0 <= nx < rp.GW and 0 <= ny < rp.GH and (nx, ny) not in seen:
                    v = rgrid[pl * rp.PLANE_SIZE + ny * rp.GW + nx]
                    if v == 0 or v == p.net_id:
                        seen.add((nx, ny))
                        q.append((nx, ny))
        if maxd < 15:
            print(f"  BLOCKED: {nm:15s} {key:8s} ({p.x:.2f},{p.y:.2f}) maxd={maxd} area={len(seen)}")
