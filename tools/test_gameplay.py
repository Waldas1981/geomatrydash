#!/usr/bin/env python3
"""
test_gameplay.py - hitbox audit + physics simulation test for AetherChoir.

1) HITBOX AUDIT: every solid object in the level is mapped to its GD
   hitbox FORM (squared / line / corner / pillar-top / pillar - see GD
   Creations Wiki "Level Editor" form table and GDCS static-objects guide),
   its edge segments are computed (flips applied), and required faces are
   checked: exposed tops need a top segment, exposed bottoms a bottom
   segment, 1-wide pillars need side segments, spike cores must not
   intersect solids. Any solid ID without a known form is reported.

2) PHYSICS SIM: a BFS autoplayer at 240 ticks/s using community-measured
   GD constants (1 vel = 54 u/s; cube jump 11.18 vel @1x / 11.42 @2x;
   gravity 0.216 vel/tick @240tps = 2799 u/s^2; terminal 810 u/s;
   yellow pad ~837 u/s, yellow orb ~595 u/s; ball gravity x0.6, switch
   velocity 181 u/s; spike hazard core 6x12u; player solid box 30x30,
   hazard box 12x12). It must find a surviving input sequence for every
   cube stretch (incl. the inverted-gravity ceiling run, parsed from the
   level's own gravity portals) and the ball stretch. Ship/UFO stretches
   are NOT physics-simulated (thrust curves) - they are covered by the
   hitbox audit plus static clearance checks in the generator validator.

The sim is an approximation (segment thickness 3u, axis-separated
collision, coarse ball mid-air flip branching) - it proves solvability
under the model, it is not a substitute for in-game practice mode.

Usage: python3 tools/test_gameplay.py [--quick]
Exit 0 = audit clean and all sim stretches solvable.
"""

import sys
import os
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import render_level as R

# ------------------------------------------------------------ hitbox forms
# local segment rects (dx0,dy0,dx1,dy1) for a cell centred at (0,0), 30x30.
TOP = (-15, 12, 15, 15)
BOT = (-15, -15, 15, -12)
LEFT = (-15, -15, -12, 15)
RIGHT = (12, -15, 15, 15)
FULL = (-15, -15, 15, 15)
FORMS = {
    1: [FULL],                 # Black Gradient Square - squared
    2: [TOP],                  # Grid Top - line (top)
    3: [TOP, LEFT],            # Grid Outer Corner - corner (top+left)
    5: [FULL],                 # Grid Inner - squared base (assumed)
    6: [TOP, LEFT, RIGHT],     # Grid Top Pillar - pillar top
    7: [LEFT, RIGHT],          # Grid Pillar - pillar length
    # legacy coloured-square family (should not occur in v6+ levels)
    207: [FULL], 208: [TOP], 209: [TOP, LEFT], 210: [BOT, LEFT],
    211: [FULL], 212: [TOP, LEFT, RIGHT], 213: [LEFT, RIGHT],
}
SOLID_IDS = set(FORMS)


def segments_of(d):
    oid = int(d["1"])
    cx, cy = float(d["2"]), float(d["3"])
    rects = list(FORMS[oid])
    if d.get("4") == "1":      # flip X
        rects = [(-x1, y0, -x0, y1) for (x0, y0, x1, y1) in rects]
    if d.get("5") == "1":      # flip Y
        rects = [(x0, -y1, x1, -y0) for (x0, y0, x1, y1) in rects]
    return [(cx + x0, cy + y0, cx + x1, cy + y1) for (x0, y0, x1, y1) in rects]


def has_seg(rects, cx, cy, side):
    for (x0, y0, x1, y1) in rects:
        if side == "top" and abs(y1 - (cy + 15)) < 0.01 and y0 > cy:
            return True
        if side == "bottom" and abs(y0 - (cy - 15)) < 0.01 and y1 < cy:
            return True
        if side == "left" and abs(x0 - (cx - 15)) < 0.01 and x1 < cx:
            return True
        if side == "right" and abs(x1 - (cx + 15)) < 0.01 and x0 > cx:
            return True
        if side == "full" and (x1 - x0) >= 29 and (y1 - y0) >= 29:
            return True
    return False


def spike_core(d):
    cx, cy = float(d["2"]), float(d["3"])
    if d.get("6") == "180":    # flipped spike hangs the core from its top
        return (cx - 3, cy + 3, cx + 3, cy + 15)
    return (cx - 3, cy - 15, cx + 3, cy - 3)


def overlap(a, b, eps=0.0):
    return a[0] < b[2] - eps and a[2] > b[0] + eps and a[1] < b[3] - eps and a[3] > b[1] + eps


# ------------------------------------------------------------------- audit
def audit(objs):
    problems = []
    solids = [(d, int(d["1"])) for _i, d in objs if int(d["1"]) in SOLID_IDS]
    unknown = [(int(d["1"]), float(d["2"])) for _i, d in objs
               if int(d["1"]) in (1, 2, 3, 4, 5, 6, 7, 207, 208, 209, 210, 211, 212, 213)
               and int(d["1"]) not in FORMS]
    if unknown:
        problems.append(f"solid ids with unknown hitbox form: {sorted(set(u[0] for u in unknown))}")
    cells = {}
    for d, oid in solids:
        cells[(float(d["2"]), float(d["3"]))] = d
    counts = {}
    for d, oid in solids:
        counts[oid] = counts.get(oid, 0) + 1
    seg_cache = {id(d): segments_of(d) for d, _o in solids}
    for d, oid in solids:
        cx, cy = float(d["2"]), float(d["3"])
        rects = seg_cache[id(d)]
        full = has_seg(rects, cx, cy, "full")
        up = (cx, cy + 30) in cells
        dn = (cx, cy - 30) in cells
        lf = (cx - 30, cy) in cells
        rt = (cx + 30, cy) in cells
        # exposed bottom (not resting on the ground plane) needs a bottom face
        if not dn and cy > 16 and not full and not has_seg(rects, cx, cy, "bottom"):
            problems.append(f"id{oid} at ({cx:.0f},{cy:.0f}) exposed bottom without bottom segment")
        # exposed top needs a top face, except flight-ceiling rows (cy>=225)
        # whose player-facing side is the bottom.
        if not up and cy < 225 and not full and not has_seg(rects, cx, cy, "top"):
            problems.append(f"id{oid} at ({cx:.0f},{cy:.0f}) exposed top without top segment")
        # 1-wide pillar cells need both side faces
        if not lf and not rt and not full:
            if not (has_seg(rects, cx, cy, "left") and has_seg(rects, cx, cy, "right")):
                problems.append(f"id{oid} at ({cx:.0f},{cy:.0f}) pillar cell missing side segment(s)")
    # spike cores must not intersect solid segments
    all_segs = [r for d, _o in solids for r in seg_cache[id(d)]]
    spikes = [d for _i, d in objs if d["1"] == "8"]
    for d in spikes:
        core = spike_core(d)
        for r in all_segs:
            if overlap(core, r, eps=0.01):
                problems.append(f"spike core at ({float(d['2']):.0f},{float(d['3']):.0f}) intersects solid")
                break
    return problems, counts


# ------------------------------------------------------------------ physics
DT = 1 / 240.0
GRAV = 2799.0            # 0.216 vel/tick @240tps x 54 u/s/vel x 240
JV = {311.58: 603.7, 387.42: 616.6}
PADV, ORBV, TERM = 837.0, 595.0, 810.0
BALL_GRAV = GRAV * 0.6
BALL_SWITCH = 181.0


class World:
    def __init__(self, objs, x0, x1):
        self.segs_by_col = {}
        self.spikes_by_col = {}
        self.pads = []       # rects
        self.orbs = []       # (cx, cy)
        self.portals = []    # (rect, G)
        for _i, d in objs:
            oid = int(d["1"])
            x, y = float(d.get("2", 0)), float(d.get("3", 0))
            if x < x0 - 600 or x > x1 + 600:
                continue
            if oid in SOLID_IDS:
                for r in segments_of(d):
                    c0 = int(r[0] // 30)
                    self.segs_by_col.setdefault(c0, []).append(r)
            elif oid == 8:
                self.spikes_by_col.setdefault(int(x // 30), []).append(spike_core(d))
            elif oid == 35:
                self.pads.append((x - 16, y - 10, x + 16, y + 10))
            elif oid == 36:
                self.orbs.append((x, y))
            elif oid in (10, 11):
                self.portals.append(((x - 15, y - 45, x + 15, y + 45), 1 if oid == 10 else -1))

    def segs_near(self, x):
        out = []
        for c in range(int((x - 20) // 30), int((x + 20) // 30) + 1):
            out.extend(self.segs_by_col.get(c, ()))
        return out

    def spikes_near(self, x):
        out = []
        for c in range(int((x - 20) // 30), int((x + 20) // 30) + 1):
            out.extend(self.spikes_by_col.get(c, ()))
        return out


def step(w, st, action, vx, jv, mode):
    """One tick. st=(x,y,vy,G,grounded). Returns new state or None (dead)."""
    x, y, vy, G, grounded = st
    # gravity portals (cube stretches)
    if mode == "cube":
        box = (x - 15, y - 15, x + 15, y + 15)
        for rect, pg in w.portals:
            if overlap(box, rect) and pg != G:
                G = pg
    if mode == "ball":
        if action == "flip":
            G = -G
            vy = -BALL_SWITCH * G
        ay = -BALL_GRAV * G
    else:
        ay = -GRAV * G
        if action == "jump" and grounded:
            vy = jv * G
        elif action == "orb":
            vy = ORBV * G
    vy += ay * DT
    if vy * ay > 0 and abs(vy) > TERM:
        vy = TERM if vy > 0 else -TERM
    px, py = x, y
    x += vx * DT
    y += vy * DT
    segs = w.segs_near(x)
    grounded = False
    # --- Y resolve ---
    if G > 0:
        gy = 15.0
        if y - 15 < 0:
            y, vy, grounded = gy, 0.0, True
        if vy <= 0:
            best = None
            for (sx0, sy0, sx1, sy1) in segs:
                if sx0 < x + 15 and sx1 > x - 15 and py - 15 >= sy1 - 2 and y - 15 < sy1:
                    if best is None or sy1 > best:
                        best = sy1
            if best is not None:
                y, vy, grounded = best + 15, 0.0, True
        else:
            for (sx0, sy0, sx1, sy1) in segs:
                if sx0 < x + 15 and sx1 > x - 15 and py + 15 <= sy0 + 2 and y + 15 > sy0:
                    return None  # bonked underside
    else:
        if vy >= 0:
            best = None
            for (sx0, sy0, sx1, sy1) in segs:
                if sx0 < x + 15 and sx1 > x - 15 and py + 15 <= sy0 + 2 and y + 15 > sy0:
                    if best is None or sy0 < best:
                        best = sy0
            if best is not None:
                y, vy, grounded = best - 15, 0.0, True
        else:
            for (sx0, sy0, sx1, sy1) in segs:
                if sx0 < x + 15 and sx1 > x - 15 and py - 15 >= sy1 - 2 and y - 15 < sy1:
                    return None  # bonked top while inverted
    # --- X resolve: any remaining solid overlap is a side hit ---
    box = (x - 15, y - 15, x + 15, y + 15)
    for r in segs:
        if overlap(box, r, eps=0.6):
            return None
    # --- pads ---
    if mode == "cube":
        for pr in w.pads:
            if overlap(box, pr) and vy * G < PADV * 0.95:
                vy = PADV * G
                grounded = False
                break
    # --- hazards (12x12 inner box vs 6x12 spike cores) ---
    hb = (x - 6, y - 6, x + 6, y + 6)
    for core in w.spikes_near(x):
        if overlap(hb, core):
            return None
    if y < -200 or y > 900:
        return None
    return (x, y, vy, G, grounded)


def simulate(w, x0, x1, vx, mode, g0=1, label=""):
    jv = JV.get(vx, 603.7)
    start = (x0, 15.0, 0.0, g0, True)
    frontier = {start}
    ticks = int((x1 - x0) / vx / DT * 1.6) + 240
    t0 = time.time()
    for tick in range(ticks):
        nxt = {}
        for st in frontier:
            x, y, vy, G, grounded = st
            actions = ["none"]
            if mode == "cube":
                if grounded:
                    actions.append("jump")
                for (ox, oy) in w.orbs:
                    if abs(ox - x) < 45 and abs(oy - y) < 45:
                        actions.append("orb")
                        break
            else:  # ball
                if grounded or tick % 12 == 0:
                    actions.append("flip")
            for a in actions:
                ns = step(w, st, a, vx, jv, mode)
                if ns is None:
                    continue
                if ns[0] >= x1:
                    print(f"  [sim] {label}: SOLVED in {tick} ticks ({time.time()-t0:.1f}s)")
                    return True
                key = (round(ns[0] / 3), round(ns[1] / 3), round(ns[2] / 27), ns[3], ns[4])
                nxt[key] = ns
        frontier = set(nxt.values())
        if not frontier:
            print(f"  [sim] {label}: NO SURVIVING LINE (all routes died by x={x:.0f}?? tick {tick})")
            return False
        if len(frontier) > 12000:
            print(f"  [sim] {label}: frontier explosion at tick {tick} ({len(frontier)} states) - aborting")
            return False
    print(f"  [sim] {label}: timeout")
    return False


def main():
    quick = "--quick" in sys.argv
    here = os.path.dirname(os.path.abspath(__file__))
    root = os.path.dirname(here)
    ls = open(os.path.join(root, "level_string.txt")).read()
    _chans, objs = R.parse_objects(ls)
    print("== hitbox audit ==")
    problems, counts = audit(objs)
    print("  solid forms in level:", {k: counts[k] for k in sorted(counts)})
    forms_used = {1: "squared", 2: "line-top", 3: "corner", 5: "squared(inner)",
                  6: "pillar-top", 7: "pillar", 207: "squared", 208: "line",
                  209: "corner", 210: "conn", 211: "squared", 212: "pillar-top", 213: "pillar"}
    for oid in sorted(counts):
        print(f"    id {oid}: {forms_used.get(oid, '?')} x{counts[oid]}")
    if problems:
        print(f"  AUDIT FAIL ({len(problems)}):")
        for p in problems[:20]:
            print("   -", p)
    else:
        print("  AUDIT PASS - every exposed face that needs a segment has one; "
              "no spike core intersects a solid.")
    print("== physics sim (BFS autoplayer) ==")
    stretches = [
        ("A cube", 285, 178 * 30, 311.58, "cube", 1),
        ("C cube+ceiling", 302 * 30, 532 * 30, 311.58, "cube", 1),
        ("E1 mirror", 644 * 30, 758 * 30, 311.58, "cube", 1),
        ("G finale 2x", 1006 * 30, 1210 * 30, 387.42, "cube", 1),
        ("D ball", 536 * 30, 633 * 30, 311.58, "ball", 1),
    ]
    if quick:
        stretches = stretches[:1]
    ok = True
    for label, x0, x1, vx, mode, g0 in stretches:
        # fix A start (285 is cols*30 approx of col 9.5; fine)
        w = World(objs, x0, x1)
        r = simulate(w, float(x0), float(x1), vx, mode, g0, label)
        ok = ok and r
    print("RESULT:", "PASS" if (ok and not problems) else "FAIL - see above")
    return 0 if (ok and not problems) else 1


if __name__ == "__main__":
    sys.exit(main())
