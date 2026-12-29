#!/usr/bin/env python3
"""
Independent validator for AetherChoir.gdlvl.

Deliberately does NOT import the generator: it re-implements the documented
GD 2.209 .gdlvl container decoding from scratch and audits the result:

  * gzip + URL-safe-base64 layers (outer file and inner k4 level string)
  * plist fields (k2 name, k48 object count sync, k21/k8/k23, kCEK)
  * kS38 colour-channel header (every channel the level references exists)
  * object records: key/value pairing, schema keys per class (subset table
    for the classes this level uses, from the GD Info Explorer schema)
  * trigger group references exist; Move/Rotate targets contain deco only
  * no duplicated solid objects; spawn runway free of hazards
  * portal inventory and a ground-spike spacing report

Usage:  python3 tools/validate_level.py [path/to/AetherChoir.gdlvl]
Exit code 0 = all checks passed.
"""

import base64
import collections
import gzip
import hashlib
import os
import re
import sys

COMMON = {1, 2, 3, 4, 5, 6, 13, 19, 20, 21, 22, 24, 25, 32, 33, 34, 36, 41, 42,
          43, 44, 54, 57, 61, 64, 67, 96, 99, 103, 108, 115, 116, 117, 121, 128,
          129, 131, 132, 134, 135, 136, 137, 155, 156, 170, 193, 274, 279, 284,
          289, 343, 356, 369, 372, 444, 446, 495, 496, 497, 507, 509, 511, 534}
TRIG = COMMON | {62, 11, 87, 30, 85, 281, 280}
ALLOWED = {
    899: TRIG | {10, 7, 8, 9, 35, 17, 15, 16, 23, 50, 210, 49, 60},
    901: TRIG | {10, 51, 28, 29, 58, 59, 143, 144, 141, 142, 100, 395, 71, 138,
                200, 101, 394, 396, 544, 397, 393},
    1346: TRIG | {10, 68, 69, 51, 71, 100, 394, 401, 402, 138, 200, 397, 403, 70,
                 516, 517, 518, 519},
    1329: COMMON | {106, 126, 122, 107, 127, 123, 214, 462, 592, 12},
    914: COMMON | {31, 488},
    3600: TRIG | {51, 71, 460, 487, 461},
}
SOLID_OR_HAZARD = {1, 8, 207, 208}
PORTAL_NAMES = {10: "BlueGrav", 11: "YellowGrav", 12: "Cube", 13: "Ship",
                47: "Ball", 111: "UFO", 202: "Fast", 201: "Normal",
                45: "MirrorOn", 46: "MirrorOff", 286: "DualOn", 287: "DualOff"}


def b64d(s):
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def main():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(root, "AetherChoir.gdlvl")
    problems = []
    notes = []

    data = open(path, "rb").read()
    notes.append(f"file: {os.path.basename(path)}  {len(data)} bytes  "
                 f"sha256 {hashlib.sha256(data).hexdigest()[:16]}...")
    text = data.decode("ascii").strip()
    if not re.fullmatch(r"[A-Za-z0-9_\-=]+", text):
        problems.append("outer layer is not URL-safe base64 text")
    xml = gzip.decompress(b64d(text)).decode("utf-8")
    if '<plist version="1.0" gjver="2.0">' not in xml:
        problems.append("plist header (gjver=2.0) missing")

    def field(key, tag):
        m = re.search(rf"<k>{key}</k><{tag}>(.*?)</{tag}>", xml)
        return m.group(1) if m else None

    name = field("k2", "s")
    k4 = field("k4", "s")
    k48 = field("k48", "i")
    if field("kCEK", "i") != "4":
        problems.append("kCEK != 4")
    if not k4:
        problems.append("k4 level data missing")
        k4 = ""
    level_string = gzip.decompress(b64d(k4)).decode("utf-8")

    segs = [s for s in level_string.split(";") if s]
    header, objs = segs[0], segs[1:]
    notes.append(f"level: '{name}'  objects: {len(objs)}  (k48={k48})")
    if k48 is None or int(k48) != len(objs):
        problems.append(f"k48 object count {k48} != actual {len(objs)}")

    # header channels
    toks = header.split(",")
    if toks[0] != "kS38":
        problems.append("level string does not start with kS38 settings")
    chan_ids = set()
    chan_raw = toks[1] if len(toks) > 1 else ""
    for ch in chan_raw.split("|"):
        if not ch:
            continue
        ent = dict(zip(ch.split("_")[::2], ch.split("_")[1::2]))
        if "6" in ent:
            chan_ids.add(int(ent["6"]))
    notes.append(f"colour channels defined: {sorted(chan_ids)}")

    parsed = []
    for o in objs:
        kv = o.split(",")
        if len(kv) % 2:
            problems.append(f"odd token count in object: {o[:80]}")
            continue
        parsed.append(dict(zip(kv[::2], kv[1::2])))

    referenced = set()
    for d in parsed:
        oid = int(d["1"])
        allowed = ALLOWED.get(oid, COMMON)
        for k in d:
            if int(k) not in allowed:
                problems.append(f"object id {oid} uses key {k} outside schema")
        for k in ("21", "22"):
            if k in d and int(d[k]) >= 1000:
                referenced.add(int(d[k]))
        if oid == 899 and "23" in d:
            referenced.add(int(d["23"]))
    missing = referenced - chan_ids
    if missing:
        problems.append(f"colour channels referenced but not defined: {sorted(missing)}")

    # duplicate solids
    seen = set()
    for d in parsed:
        oid = int(d["1"])
        if oid in SOLID_OR_HAZARD:
            pos = (oid, d["2"], d["3"])
            if pos in seen:
                problems.append(f"duplicate solid object at {pos}")
            seen.add(pos)

    # groups + trigger targets
    groups = collections.defaultdict(list)
    for d in parsed:
        if "57" in d:
            for g in d["57"].split("."):
                if g:
                    groups[int(g)].append(int(d["1"]))
    for d in parsed:
        oid = int(d["1"])
        if oid in (901, 1346):
            g = int(d.get("51", "-1"))
            if g not in groups:
                problems.append(f"trigger (id {oid}) targets missing group {g}")
            elif any(i in SOLID_OR_HAZARD for i in groups[g]):
                problems.append(f"trigger targets group {g} containing solids/hazards")
    notes.append(f"groups: {sorted(groups)}")

    # spawn runway
    for d in parsed:
        if d["1"] == "8" and float(d["2"]) < 15 + 30 * 14:
            problems.append("hazard spike inside spawn runway (cols < 14)")

    # portal inventory
    inv = collections.Counter()
    for d in parsed:
        oid = int(d["1"])
        if oid in PORTAL_NAMES:
            inv[PORTAL_NAMES[oid]] += 1
    notes.append(f"portals: {dict(inv)}")

    # ground spike spacing report (cube sections only: rows below y=45, x<23850)
    cols = sorted({round((float(d["2"]) - 15) / 30) for d in parsed
                   if d["1"] == "8" and float(d["3"]) < 45 and "6" not in d})
    runs = []
    for c in cols:
        if runs and c == runs[-1][-1] + 1:
            runs[-1].append(c)
        else:
            runs.append([c])
    gaps = [runs[i + 1][0] - runs[i][-1] for i in range(len(runs) - 1)
            if runs[i + 1][0] < 1006]  # pre-finale only (fast portal col)
    if gaps:
        notes.append(f"ground spike groups (pre-finale): {len(runs)}  "
                     f"min edge-to-edge gap: {min(gaps)} cols  max: {max(gaps)} cols")

    for n in notes:
        print("  " + n)
    if problems:
        print(f"\nFAIL ({len(problems)} problem(s)):")
        for p in problems[:30]:
            print("  -", p)
        return 1
    print("\nPASS - container, schema keys, channels, groups, solids, "
          "spawn runway and portal inventory all check out.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
