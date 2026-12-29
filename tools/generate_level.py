#!/usr/bin/env python3
"""
AETHER CHOIR: ALIEN MIRROR - Geometry Dash level generator (.gdlvl, GD 2.209+).

Builds an original ~113 second Demon-intent level (tight ship/UFO/ball,
upside-down gravity runs incl. an inverted ship segment, a mirrored-screen
cube section, a symmetrical stacked dual, ringed-planet alien decoration)
from a real GD 2.209 export template:
the kS38 colour-channel header and level-start settings are taken verbatim
from a genuine in-game export (sample.gdlvl structure) so the container and
start settings are game-written; every object, trigger and colour channel
beyond that is generated here, deterministically (no randomness).

Container format (verified against a real export):
    .gdlvl = base64url( gzip( plist XML ) )          with = padding
    plist k4 = base64url( gzip( "<header>;<obj>;<obj>;..." ) )
    obj = "key,value,key,value,..."  (1=id, 2=x, 3=y, 21=colour1, 57=groups,
                                      155=colour1_index, ...)

Grid: 1 block = 30 units.  Column n centre x = 15 + 30*n, row k centre
y = 15 + 30*k.  Row 0 blocks sit on the ground (ground surface y=0).

Gameplay rules used throughout (see README.md for the full audit):
  * Demon-intent spacing: cube groups recover in 8-11 cols (singles, doubles,
    triples, pad over 5 spikes, 5-spike orb strips, platform+spike, wall-hop);
  * ship/ball/ufo corridors are tightened (9/7/8 blocks) with 10-11 col
    obstacle spacing and >= 3 blocks of vertical clearance;
  * the mirror-portal section is built forwards (the portal flips the screen
    only) with 8-col transition runways; the dual section is SYMMETRICAL -
    every obstacle exists mirrored in the floor and ceiling lanes, so both
    icons play the identical jump by symmetry;
  * every mode exit lands the player on open flat ground with >= 8 columns
    of runway before the next hazard;
  * mode-exit/gravity portal stacks span the corridor height, so conversion
    happens wherever the player is in the section;
  * object IDs whose solidity is ambiguous are NEVER placed in flight paths -
    decoration in corridors uses pulsing shapes/rods/gears/chains/text only,
    which are non-solid decoration objects.

Usage:  python3 tools/generate_level.py
Outputs: AetherChoir.gdlvl, level_string.txt (decoded k4 string).
Visual QA: tools/render_level.py renders real-sprite PNG crops (see renders/).
"""

import base64
import gzip
import hashlib
import io
import math
import os
import re
import sys

# ---------------------------------------------------------------- object IDs
BLOCK = 1                 # Black Gradient Square (solid)
SPIKE = 8                 # Black Gradient Spike (hazard)
GRAV_BLUE = 10            # Blue Gravity Portal (normal gravity)
GRAV_YELLOW = 11          # Yellow Gravity Portal (reversed gravity)
CUBE_PORTAL = 12
SHIP_PORTAL = 13
BALL_PORTAL = 47
UFO_PORTAL = 111
SPEED_FAST = 202          # Green fast speed portal
MIRROR_ON = 45            # Orange Mirror Portal (activation: screen reverses)
MIRROR_OFF = 46           # Blue Mirror Portal (deactivation: screen normal again)
DUAL_ON = 286             # Dual Portal (activation: second icon, inverted gravity)
DUAL_OFF = 287            # Exit Dual Portal
YEL_PAD = 35
YEL_ORB = 36
END_TRIGGER = 3600        # 2.2 End Trigger
SECRET_COIN = 1329
COLOR_TRIGGER = 899
MOVE_TRIGGER = 901
ROTATE_TRIGGER = 1346
PINK_PAD = 140            # (kept for documentation; unused, see README)

# decoration (non-solid)
ROD_TALL = 15
CHAIN_TALL = 41
PULSE_FILL = 50           # Pulsing Filled Circle
PULSE_RING = 51           # Pulsing Circle
PULSE_DIAMOND = 53
PULSE_STAR = 54
GEAR_LARGE = 85
PULSE_SQUARE = 148
PULSE_TRI = 149
PULSE_CROSS = 150
CLOUD_LARGE = 48
CLOUD_MED = 129           # Medium Cloud (decoration)
CLOUD_ROUND_M = 223       # Medium Round Cloud (decoration)
CLOUD_ROUND_L = 222       # Large Round Cloud (decoration)
GRAD_MED = 503            # Straight Medium Glow (decoration)
GRAD_MED_CORNER = 504
GRAD_CORNER_IN = 505
GRAD_SMALL_CORNER = 1009
GRAD_LARGE = 1011         # Straight Large Glow (decoration)
GRAD_LARGE_CORNER = 1012
DISC = 3637               # Large Circle (decoration disc)
RING_DISC = 3636          # Large Hollow Circle (decoration ring)
TEXT_OBJ = 914
COLORED_SQUARE = 207      # solid coloured square (intended-solid cells only)
COLORED_TOP = 208

# colour channels
CH_BG = 1000
CH_GROUND = 1001
CH_OBJECT = 1004
CH_LINE = 1009            # animated together with ground
CH_BG_A = 1013            # animated together with background
CH_BG_B = 1014
CH_GLOW_CYAN = 1015       # blending
CH_GLOW_ROSE = 1016       # blending
CH_GLOW_AMBER = 1017      # blending
CH_GLOW_VIOLET = 1018     # blending
CH_SLATE = 1019           # silhouettes (non-blending)
CH_BGFAR = 1020           # far parallax layer (atmospheric perspective)
CH_BLOCKFILL = 1021       # legacy slate fill (defined, sparingly used)
CH_SOLID_CYAN = 1022      # solid (non-blending) accent caps/details
CH_SOLID_ROSE = 1023
CH_SOLID_AMBER = 1024
CH_SOLID_VIOLET = 1025
CH_FG_DARK = 1026         # foreground shadow slabs
CH_RIDGE = 1028           # mountain ridge silhouette (between sky and far towers)
CH_BLOCK = 1029           # steel-blue tint for normal squared blocks (soft frame vs stark white)
CH_BGDEEP = 1030          # custom-background masses, darker than BG (palette-driven)
CH_BGVEIL = 1031          # custom-background masses, lighter than BG (palette-driven)
ACCENT_SOLID = {CH_GLOW_CYAN: CH_SOLID_CYAN, CH_GLOW_ROSE: CH_SOLID_ROSE,
                CH_GLOW_AMBER: CH_SOLID_AMBER, CH_GLOW_VIOLET: CH_SOLID_VIOLET}

GRID = 30
XSPEED_NORMAL = 311.58    # units/sec (community-measured 1x speed)
XSPEED_FAST = 387.42      # units/sec (2x "fast" portal class as measured by gdlvl.js examples)

def X(col):
    return 15 + 30 * col

def Y(row):
    return 15 + 30 * row

def fmt(v):
    if isinstance(v, float):
        if v == int(v):
            return str(int(v))
        return ("%g" % v)
    return str(v)

# ------------------------------------------------- allowed keys (GD schema)
# Subset of the published GD object schema (GD Info Explorer, via gdlvl.js
# data/schema.json) for the classes this generator emits. The validator
# rejects any object carrying a key outside its class table.
COMMON_KEYS = {
    1, 2, 3, 4, 5, 6, 13, 19, 20, 21, 22, 24, 25, 32, 33, 34, 36, 41, 42, 43,
    44, 54, 57, 61, 64, 67, 96, 99, 103, 108, 115, 116, 117, 121, 128, 129, 131,
    132, 134, 135, 136, 137, 155, 156, 170, 193, 274, 279, 284, 289, 343, 356,
    369, 372, 444, 446, 495, 496, 497, 507, 509, 511, 534,
}
TRIGGER_BASE = COMMON_KEYS | {
    62, 11, 87, 30, 85, 281, 280,
}
ALLOWED = {
    "common": COMMON_KEYS,
    "color": TRIGGER_BASE | {10, 7, 8, 9, 35, 17, 15, 16, 23, 50, 210, 49, 60},
    "move": TRIGGER_BASE | {10, 51, 28, 29, 58, 59, 143, 144, 141, 142, 100, 395,
                            71, 138, 200, 101, 394, 396, 544, 397, 393},
    "rotate": TRIGGER_BASE | {10, 68, 69, 51, 71, 100, 394, 401, 402, 138, 200,
                              397, 403, 70, 516, 517, 518, 519},
    "coin": COMMON_KEYS | {106, 126, 122, 107, 127, 123, 214, 462, 592, 12},
    "text": COMMON_KEYS | {31, 488},
    "end": TRIGGER_BASE | {51, 71, 460, 487, 461},
}
CLASS_OF = {
    COLOR_TRIGGER: "color", MOVE_TRIGGER: "move", ROTATE_TRIGGER: "rotate",
    SECRET_COIN: "coin", TEXT_OBJ: "text", END_TRIGGER: "end",
}

# ------------------------------------------- game-written start header
# Colour channels + start settings copied verbatim (token-for-token) from a
# genuine GD 2.209 in-game export ("Unnamed 0" sample). Only the RGB values
# inside channels 1000/1001/1004/1009/1013/1014 are retuned below, plus five
# new channels (1015-1021) appended in the same entry format.
SAMPLE_HEADER = (
    "kS38,1_40_2_125_3_255_11_255_12_255_13_255_4_-1_6_1000_7_1_15_1_18_0_8_1"
    "|1_0_2_102_3_255_11_255_12_255_13_255_4_-1_6_1001_7_1_15_1_18_0_8_1"
    "|1_0_2_102_3_255_11_255_12_255_13_255_4_-1_6_1009_7_1_15_1_18_0_8_1"
    "|1_255_2_255_3_255_11_255_12_255_13_255_4_-1_6_1002_5_1_7_1_15_1_18_0_8_1"
    "|1_40_2_125_3_255_11_255_12_255_13_255_4_-1_6_1013_7_1_15_1_18_0_8_1"
    "|1_40_2_125_3_255_11_255_12_255_13_255_4_-1_6_1014_7_1_15_1_18_0_8_1"
    "|1_125_2_255_3_0_11_255_12_255_13_255_4_-1_6_1005_5_1_7_1_15_1_18_0_8_1"
    "|1_0_2_255_3_255_11_255_12_255_13_255_4_-1_6_1006_5_1_7_1_15_1_18_0_8_1"
    "|1_255_2_255_3_255_11_255_12_255_13_255_4_-1_6_1004_7_1_15_1_18_0_8_1|"
    ",kA13,0,kA15,0,kA16,0,kA14,,kA6,0,kA7,0,kA25,0,kA17,0,kA18,0,kS39,0,"
    "kA2,0,kA3,0,kA8,0,kA4,0,kA9,0,kA10,0,kA22,0,kA23,0,kA24,0,kA27,1,kA40,1,"
    "kA57,1,kA58,1,kA48,1,kA41,1,kA42,1,kA63,0,kA29,0,kA31,1,kA32,1,kA36,0,"
    "kA43,0,kA44,0,kA45,1,kA46,0,kA47,0,kA33,1,kA34,1,kA35,0,kA37,1,kA38,1,"
    "kA39,1,kA19,0,kA26,0,kA20,0,kA21,0,kA49,0,kA50,0,kA51,0,kA52,0,kA53,,"
    "kA54,0,,,,,,,kA11,0"
)

# channel id -> (r, g, b, opacity, blending)
INITIAL_CHANNELS = {
    CH_BG: (40, 46, 116, 1, 0),
    CH_GROUND: (13, 15, 46, 1, 0),
    CH_LINE: (66, 74, 140, 1, 0),
    CH_BG_A: (16, 18, 54, 1, 0),
    CH_BG_B: (16, 18, 54, 1, 0),
    CH_OBJECT: (232, 238, 255, 1, 0),
    CH_GLOW_CYAN: (90, 230, 255, 1, 1),
    CH_GLOW_ROSE: (255, 120, 190, 1, 1),
    CH_GLOW_AMBER: (255, 195, 95, 1, 1),
    CH_GLOW_VIOLET: (165, 120, 255, 1, 1),
    CH_SLATE: (20, 24, 58, "0.97", 0),
    CH_BGFAR: (30, 34, 82, "0.95", 0),
    CH_BLOCKFILL: (94, 108, 168, 1, 0),
    CH_SOLID_CYAN: (0, 178, 208, 1, 0),
    CH_SOLID_ROSE: (218, 78, 148, 1, 0),
    CH_SOLID_AMBER: (232, 162, 42, 1, 0),
    CH_SOLID_VIOLET: (142, 92, 232, 1, 0),
    CH_FG_DARK: (12, 14, 32, 1, 0),
    CH_RIDGE: (33, 37, 90, "0.9", 0),
    CH_BLOCK: (148, 163, 205, 1, 0),
    CH_BGDEEP: (28, 32, 81, 1, 0),
    CH_BGVEIL: (61, 69, 158, 1, 0),
}

def build_header():
    toks = SAMPLE_HEADER.split(",")
    i = toks.index("kS38")
    chans = []
    for raw in toks[i + 1].split("|"):
        if not raw:
            continue
        parts = raw.split("_")
        ent = [[parts[j], parts[j + 1]] for j in range(0, len(parts) - 1, 2)]
        chans.append(ent)

    def setchan(ent, r, g, b, op, blend):
        def setk(k, v):
            for e in ent:
                if e[0] == k:
                    e[1] = str(v)
                    return
            ent.append([k, str(v)])
        setk("1", r); setk("2", g); setk("3", b)
        setk("11", r); setk("12", g); setk("13", b)
        if op != 1:
            setk("7", op)
        if blend:
            # insert 5_1 before 7_*, mirroring the game's own blended channels
            if not any(e[0] == "5" for e in ent):
                idx = next(j for j, e in enumerate(ent) if e[0] == "7")
                ent.insert(idx, ["5", "1"])

    have = set()
    for ent in chans:
        cid = int(next(v for k, v in ent if k == "6"))
        have.add(cid)
        if cid in INITIAL_CHANNELS:
            setchan(ent, *INITIAL_CHANNELS[cid])
    for cid, (r, g, b, op, blend) in INITIAL_CHANNELS.items():
        if cid not in have:
            ent = [["1", str(r)], ["2", str(g)], ["3", str(b)],
                   ["11", str(r)], ["12", str(g)], ["13", str(b)],
                   ["4", "-1"], ["6", str(cid)]]
            if blend:
                ent.append(["5", "1"])
            ent += [["7", str(op)], ["15", "1"], ["18", "0"], ["8", "1"]]
            chans.append(ent)
    toks[i + 1] = "|".join("_".join(f"{k}_{v}" for k, v in e) for e in chans) + "|"
    return ",".join(toks)


# ------------------------------------------------------------------- builder
class Builder:
    def __init__(self):
        self.objs = []            # list of list[(key, value)] strings
        self.occupied_ground = set()
        self.audit = []           # (section, pattern, col) for the QA report
        self.portals = []         # (kind, col, row)

    def add(self, oid, x, y, props=(), styled=True):
        """props: ordered iterable of (key:int,value). styled adds 155,1
        (colour_1_index) like every object in a real game export."""
        ent = [(1, oid), (2, x), (3, y)]
        if styled:
            ent.append((155, 1))
        ent += list(props)
        self.objs.append(ent)
        return ent

    def put(self, oid, col, row, props=(), styled=True, ground=False):
        if oid in (YEL_PAD,):
            y = Y(row) - 30 * 3 / 8     # pads sit 3/8 block below grid centre
        else:
            y = Y(row)
        if ground:
            self.occupied_ground.add(col)
        return self.add(oid, X(col), y, props, styled)

    def deco(self, oid, col, row, chan=None, chan2=None, scale=None, rot=None,
             groups=(), zlayer=None, zorder=None, dontfade=True, flipx=None, flipy=None,
             scalex=None, scaley=None):
        p = []
        if chan is not None:
            p.append((21, chan))
        if chan2 is not None:
            p.append((22, chan2))
        if zlayer is not None:
            p.append((24, zlayer))
        if zorder is not None:
            p.append((25, zorder))
        if scale is not None:
            p.append((32, scale))
        if scalex is not None:
            p.append((128, scalex))
        if scaley is not None:
            p.append((129, scaley))
        if rot is not None:
            p.append((6, rot))
        if flipx:
            p.append((4, 1))
        if flipy:
            p.append((5, 1))
        if groups:
            p.append((57, ".".join(str(g) for g in groups)))
        if dontfade:
            p += [(64, 1), (67, 1)]
        return self.put(oid, col, row, p)

    # ---- gameplay primitives (return next free cursor column) -------------
    def spikes(self, col, n, row=0, flip=False):
        for i in range(n):
            props = [(21, CH_OBJECT)] + ([(6, 180)] if flip else [])
            self.put(SPIKE, col + i, row, props, ground=(row == 0))
        self.audit.append(("spike-row", "x%d" % n, col))

    def block(self, col, row, chan=None):
        self.solid_set([(col, row)])

    def block_cap(self, col, row, accent, ground=False):
        # player-facing tip cell: solid-accent coloured square (both colour
        # layers = same solid accent channel, non-blending so it never
        # blows out; accent may be a glow channel id, mapped to its solid twin)
        s = ACCENT_SOLID.get(accent, accent)
        return self.put(COLORED_SQUARE, col, row, [(21, s), (22, s)],
                        ground=ground)

    def solid_set(self, cells, accent_cells=(), accent_chan=CH_GLOW_CYAN, facing="auto"):
        """Place gameplay solids as the game's own basic SQUARED block
        (ID 1): white frame + black gradient, tinted by channel 1.
        Normal cells use CH_BLOCK (soft steel-blue frame, dark gradient
        fill - the game's basic block with a builder tint, less stark
        than pure white against dark scenes); accent tip/fixture cells
        use the solid accent twin (coloured frame, same gradient).

        Why uniform ID 1 (not the line/corner/pillar variants 2/3/6/7)?
        The variant sprites are the sparse GRID tiles: transparent gaps
        between dark sub-squares, which read as wireframe holes at
        1-cell thickness (verified against the raw GD atlases). ID 1 is
        a full squared hitbox, so every exposed face (top, bottom,
        sides) is solid by construction - no pass-through cells, no
        clipping into ceilings - at the cost of jump-through play,
        which this level never uses. Down-facing sets (ceilings) flip
        Y so the dark end of the gradient faces the player riding
        underneath."""
        acc = ACCENT_SOLID.get(accent_chan, accent_chan)
        accset = set(accent_cells)
        fy = 1 if facing == "down" else 0
        for (c, r) in cells:
            c1 = acc if (c, r) in accset else CH_BLOCK
            props = [(21, c1)]
            if fy: props.append((5, 1))
            self.put(1, c, r, props, ground=(r == 0))

    def single(self, c):
        self.spikes(c, 1); self.audit.append(("cube", "single", c)); return c + 8

    def double(self, c):
        self.spikes(c, 2); self.audit.append(("cube", "double", c)); return c + 9

    def triple(self, c):
        self.spikes(c, 3); self.audit.append(("cube", "triple", c)); return c + 11

    def stairs(self, c, chan, ret=23):
        cells, tops = [], set()
        for i in range(3):
            for x in range(3):
                for h in range(i + 1):
                    cells.append((c + 5 * i + x, h))
                    if h == i:
                        tops.add((c + 5 * i + x, h))
        self.solid_set(cells, tops, chan)
        self.audit.append(("cube", "stairs3", c)); return c + ret

    def platform_spike(self, c, chan):
        cells = [(c + x, 0) for x in range(9)]
        self.solid_set(cells, {(c, 0), (c + 8, 0)}, chan, facing="up")
        self.put(SPIKE, c + 5, 1, [(21, CH_OBJECT)])
        self.audit.append(("cube", "platform+spike", c)); return c + 16

    def pad_jump(self, c):
        self.put(YEL_PAD, c, 0, ground=True)
        self.spikes(c + 4, 5)
        self.audit.append(("cube", "pad>5spikes", c)); return c + 18

    def orb_strip(self, c):
        self.spikes(c, 5)
        self.put(YEL_ORB, c + 2, 3)
        self.audit.append(("cube", "orb-strip5", c)); return c + 15

    def wall_hop(self, c):
        self.block(c, 0)
        self.spikes(c + 5, 2)
        self.audit.append(("cube", "wall+double", c)); return c + 15

    # ---- triggers ----------------------------------------------------------
    def color_trigger(self, col, chan, rgb, dur=2.0):
        r, g, b = rgb
        self.add(COLOR_TRIGGER, X(col), Y(6),
                 [(23, chan), (7, r), (8, g), (9, b), (10, dur)], styled=False)

    def palette(self, col, bg, ground, obj=None, dur=2.0):
        for ch in (CH_BG, CH_BG_A, CH_BG_B):
            self.color_trigger(col, ch, bg, dur)
        self.color_trigger(col, CH_GROUND, ground, dur)
        # custom-background mass channels derive from the section BG so the
        # huge soft shapes always read as atmospheric depth, never clash
        deep = tuple(max(0, int(v * 0.74)) for v in bg)
        veil = tuple(min(255, int(v * 1.18) + 6) for v in bg)
        self.color_trigger(col, CH_BGDEEP, deep, dur)
        self.color_trigger(col, CH_BGVEIL, veil, dur)
        # ground LINE brighter than the ground body (contrast guide / readability)
        line = tuple(min(255, int(v * 1.8) + 14) for v in ground)
        self.color_trigger(col, CH_LINE, line, dur)
        if obj:
            self.color_trigger(col, CH_OBJECT, obj, dur)

    def move_trigger(self, col, group, dx=0, dy=0, dur=2.0, easing=13):
        p = [(51, group)]
        if dx:
            p.append((28, dx))
        if dy:
            p.append((29, dy))
        p += [(10, dur), (30, easing)]
        self.add(MOVE_TRIGGER, X(col), Y(6), p, styled=False)

    def lock_trigger(self, col, group, modx, mody=0):
        """GD 2.2 parallax: Move trigger with Lock to Camera X/Y and a
        modifier (schema keys 141/142 lock, 143/144 mod). Duration -1 =
        follow permanently (re-fired per section start to bound drift)."""
        p = [(51, group), (141, 1), (143, modx)]
        if mody:
            p += [(142, 1), (144, mody)]
        p.append((10, -1))
        self.add(MOVE_TRIGGER, X(col), Y(6), p, styled=False)

    def rotate_trigger(self, col, group, degrees=45, dur=3.0):
        self.add(ROTATE_TRIGGER, X(col), Y(6),
                 [(51, group), (68, degrees), (10, dur), (30, 1)], styled=False)

    def portal(self, oid, col, row, kind):
        self.portals.append((kind, col, row))
        return self.put(oid, col, row)

    def portal_stack(self, oid, col, rows, kind):
        """A vertical stack of the same portal: guarantees the player crosses
        it at whatever height they happen to be in the corridor."""
        for r in rows:
            self.portal(oid, col, r, kind)

    def mirror_pylon(self, col, row_lo, row_hi, chan):
        """Alien mirrored pair, ANCHORED glow-orb lanterns: a floor
        lantern on a short stem and a ceiling lantern hanging on a
        stub from the corridor ceiling (decoration only)."""
        self.lamp(col, row_lo, chan, mount="stand", stub_len=0.3,
                  zlayer=-1, zorder=2)
        self.lamp(col, row_hi, chan, mount="hang",
                  stub_len=max(0.3, 8.5 - row_hi - 0.22),
                  zlayer=-1, zorder=2)

    def ceiling(self, c0, c1, row, chan, fixture_every=6):
        cells = [(c, row) for c in range(c0, c1 + 1)]
        fixtures = {(c, row) for c in range(c0, c1 + 1)
                    if (c - c0) % fixture_every == 0}
        self.solid_set(cells, fixtures, chan,
                       facing=("up" if row == 0 else "down"))

    def lamp(self, col, row, chan_glow, mount="hang", stub_len=0.6,
             groups=(), zlayer=-1, zorder=2):
        """Glow-orb lantern (YouTube glow-tutorial style): short anchored
        stub + hot solid core disc + additive glow halo. Replaces the old
        chain-hung diamond lamps - literal connected primitive shapes
        reading as cartoony. mount='hang': stub rises from the orb to
        the anchor above; mount='stand': stub drops from the orb toward
        the anchor below (stub_len = anchor distance)."""
        solid = ACCENT_SOLID.get(chan_glow, chan_glow)
        if mount == "hang":
            sy = row + stub_len / 2 + 0.22
        else:
            sy = row - stub_len / 2 - 0.22
        self.deco(PULSE_SQUARE, col, sy, chan=CH_FG_DARK, scalex=0.15,
                  scaley=stub_len, groups=groups, zlayer=zlayer,
                  zorder=zorder - 1)
        self.deco(GRAD_LARGE, col, row, chan=chan_glow, scale=1.3,
                  groups=groups, zlayer=zlayer, zorder=zorder + 1)
        self.deco(DISC, col, row, chan=solid, scale=0.55,
                  groups=groups, zlayer=zlayer, zorder=zorder)

    def wall_detail(self, c0, c1, h, chan_glow):
        """Corridor back-wall detailing behind gameplay (z -3/-2):
        vertical panel seams with steel rivets, soft junction shadow
        strips along floor/ceiling (ambient occlusion), and faint
        additive light washes. h = corridor interior height in rows
        (floor top to ceiling bottom). Non-solid decoration only."""
        for c in range(c0, c1 + 1, 4):
            self.deco(PULSE_SQUARE, c, h / 2 - 0.5, chan=CH_FG_DARK,
                      scalex=0.14, scaley=h, zlayer=-3, zorder=1)
            for ry in (0.7, h - 1.7):
                self.deco(PULSE_SQUARE, c + 0.45, ry, chan=CH_BLOCK,
                          scale=0.16, zlayer=-3, zorder=2)
        for c in range(c0 + 4, c1, 24):
            self.deco(PULSE_SQUARE, c + 8, 0.22, chan=CH_FG_DARK,
                      scalex=20, scaley=0.45, zlayer=-2, zorder=1)
            self.deco(PULSE_SQUARE, c + 8, h - 0.72, chan=CH_FG_DARK,
                      scalex=20, scaley=0.45, zlayer=-2, zorder=1)
        # (light-wash gradients were tried here and removed after render
        # QA: full-strength additive slabs read as cartoony rectangles.
        # The seams/rivets/junction shadows carry the wall detail.)

    # ---- decorative systems -------------------------------------------------
    def skyline(self, c0, c1, accent, accent2):
        """Layered, anchored background architecture (V4, render-verified):
        soft nebula glow gradients -> ringed planets + round clouds high in
        the sky -> far silhouette towers anchored on the ground line with
        lit windows and chain beacons -> solid mid towers with crystal tips
        -> arches whose beam carries a chain-hung lamp -> ground crystals
        in free gaps -> dark foreground shadow slabs (group 8). Every
        element touches the ground, a tower top, a beam or the top edge;
        nothing floats. Non-solid decoration IDs only."""
        solid = ACCENT_SOLID.get(accent, accent)
        solid2 = ACCENT_SOLID.get(accent2, accent2)
        # NEBULA backdrop: huge soft glow gradients (real glow sprites,
        # additive accent channels; alpha fade keeps them subtle)
        for j, c in enumerate(range(c0 + 24, c1, 48)):
            ch = solid2 if j % 2 == 0 else solid
            # one corner-glow sprite per pool: bright corner at the ground
            # line (hidden behind towers), fading up into the sky - no
            # hard edges, no quadrant seams
            # (pools are world-locked: parallax drift would bleed their
            # hard bottom edge into flight corridors, as renders showed)
            self.deco(GRAD_SMALL_CORNER, c, 2.2, chan=ch, scalex=26, scaley=15,
                      flipx=(j % 2 == 1), zlayer=-5, zorder=1)
        # RINGED PLANETS + moons, high and sparse (top edge anchor zone)
        for j, c in enumerate(range(c0 + 30, c1, 95)):
            py = 13.5 - (j % 2)
            pg = (1 + ((c // 95) % 4), 11)  # bob groups 1-4 + sky parallax 11
            self.deco(DISC, c, py, chan=CH_SLATE, scale=3.0, groups=pg, zlayer=-4, zorder=1)
            # crescent shading: a sky-coloured disc bites into the planet
            # edge (partial-masking trick from the detail-objects guide)
            self.deco(DISC, c + 0.55, py - 0.3, chan=CH_BG_A, scale=2.55,
                      groups=pg, zlayer=-4, zorder=2)
            self.deco(RING_DISC, c, py, chan=solid2, scalex=5.0, scaley=1.15,
                      rot=-12, groups=pg, zlayer=-4, zorder=3)
            for si, (sx, sy) in enumerate(((c - 3.4, py + 1.2), (c + 3.2, py - 1.4), (c + 1.8, py + 2.2))):
                self.deco(PULSE_STAR, sx, sy, chan=CH_OBJECT, scale=0.22,
                          groups=pg, zlayer=-4, zorder=3)
            self.deco(DISC, c + 14, py + 1.5, chan=CH_BGFAR, scale=0.9,
                      groups=pg, zlayer=-4, zorder=1)
        # FADING CLOUDS: dark soft silhouettes along the top edge
        for j, c in enumerate(range(c0 + 16, c1, 52)):
            self.deco(CLOUD_LARGE if j % 2 else CLOUD_MED, c,
                      13.2 + (j % 3) * 0.6, chan=CH_BGFAR, scale=2.4,
                      groups=(11,), zlayer=-4, zorder=1)
        # DISTANT MOONS: small dark discs scattered in the high sky
        for j, c in enumerate(range(c0 + 12, c1, 55)):
            if j % 4 == 1:
                continue
            self.deco(DISC, c, 11.5 + (j % 3) * 0.8, chan=CH_BGFAR,
                      scale=0.8 + (j % 3) * 0.3, groups=(11,), zlayer=-4, zorder=1)
        # CUSTOM BACKGROUND masses (glow-tutorial technique): enormous
        # overlapping LOW-CONTRAST shapes on the deepest layer (z -6),
        # palette-tinted (1030 deep / 1031 veil) so they shift value
        # with each section sky - the backdrop is tonal masses and
        # atmospheric perspective, never one flat colour.
        for j, c in enumerate(range(c0 + 10, c1, 44)):
            sy = [9, 7, 10, 8][j % 4]
            self.deco(PULSE_TRI, c, sy / 2 - 0.5, chan=CH_BGDEEP,
                      scalex=30, scaley=sy, zlayer=-6, zorder=1)
        # (lighter "veil" diamonds were tried here and removed after
        # render QA: hard-edged rotated squares read as graphic shapes
        # against the sky. The deep tonal masses carry the backdrop.)
        # MOUNTAIN RIDGE (group 13): overlapping crystal peaks anchored on
        # the ground line, value between sky and far towers
        for j, c in enumerate(range(c0 + 6, c1, 24)):
            sy = [6.5, 4.5, 8.0, 5.5][j % 4]
            self.deco(PULSE_TRI, c, sy / 2 - 0.5, chan=CH_RIDGE, scalex=13,
                      scaley=sy, groups=(13,), zlayer=-4, zorder=1)
        # FAR SILHOUETTE towers (tutorial block-design layering): dark
        # 3D offset silhouette behind, main body, recessed front panel,
        # lit window grid, stepped cap + antenna rod + glow-orb beacon,
        # ambient-occlusion pool at the base - structured, not slabs.
        heights = [7, 11, 9, 13, 10, 12]
        for idx, c in enumerate(range(c0 + 2, c1 - 3, 16)):
            h = heights[idx % len(heights)]
            w = 5 + (idx % 2) * 2
            cx = c + w / 2
            self.deco(PULSE_SQUARE, cx + 0.5, h / 2 - 0.65, chan=CH_FG_DARK,
                      scalex=w + 0.7, scaley=h, groups=(12,), zlayer=-4, zorder=1)
            self.deco(PULSE_SQUARE, cx, h / 2 - 0.5, chan=CH_BGFAR,
                      scalex=w, scaley=h, groups=(12,), zlayer=-4, zorder=2)
            self.deco(PULSE_SQUARE, cx - 0.3, h / 2 - 0.4, chan=CH_SLATE,
                      scalex=w - 1.6, scaley=h - 1.4, groups=(12,), zlayer=-4, zorder=3)
            for wi, wx in enumerate((cx - w / 4, cx + w / 4)):
                for wyi in range(5):
                    wy = 1.6 + wyi * 1.7
                    if wy > h - 1.2 or (idx * 3 + wi * 7 + wyi * 5) % 3 == 0:
                        continue
                    self.deco(PULSE_SQUARE, wx, wy,
                              chan=accent2 if (wi + wyi) % 3 else accent,
                              scale=0.3, groups=(12,), zlayer=-3, zorder=4)
            self.deco(PULSE_SQUARE, cx, h - 0.35, chan=CH_BGFAR,
                      scalex=w - 2.2, scaley=0.8, groups=(12,), zlayer=-4, zorder=2)
            if idx % 2 == 0:
                self.deco(PULSE_SQUARE, cx, h + 0.75, chan=CH_FG_DARK,
                          scalex=0.14, scaley=1.5, groups=(12,), zlayer=-3, zorder=2)
                self.deco(GRAD_LARGE, cx, h + 1.95, chan=accent, scale=0.95,
                          groups=(12,), zlayer=-3, zorder=4)
                self.deco(DISC, cx, h + 1.95, chan=solid, scale=0.3,
                          groups=(12,), zlayer=-3, zorder=3)
            self.deco(GRAD_SMALL_CORNER, cx, 0.6, chan=CH_FG_DARK,
                      scalex=w + 2.5, scaley=2.2, flipx=(idx % 2 == 0),
                      groups=(12,), zlayer=-3, zorder=1)
        # MID towers: narrower slate structures with a lit edge strip
        # (lighting detail), glow-orb finial resting on top, lit windows
        for j, c in enumerate(range(c0 + 9, c1, 29)):
            h = [5, 7, 6, 8][j % 4]
            self.deco(PULSE_SQUARE, c + 1, h / 2 - 0.5, chan=CH_SLATE,
                      scalex=2, scaley=h, groups=(14,), zlayer=-2, zorder=1)
            self.deco(PULSE_SQUARE, c + 0.15, h / 2 - 0.5, chan=CH_BLOCKFILL,
                      scalex=0.22, scaley=h - 0.8, groups=(14,), zlayer=-2, zorder=2)
            self.deco(GRAD_LARGE, c + 1, h - 0.45, chan=accent, scale=1.05,
                      groups=(14,), zlayer=-2, zorder=3)
            self.deco(DISC, c + 1, h - 0.45, chan=solid, scale=0.4,
                      groups=(14,), zlayer=-2, zorder=2)
            self.deco(PULSE_SQUARE, c + 1, h - 1, chan=accent2, scale=0.3,
                      groups=(14,), zlayer=-2, zorder=2)
            if h >= 7:
                self.deco(PULSE_SQUARE, c + 1, h - 2.6, chan=accent, scale=0.26,
                          groups=(14,), zlayer=-2, zorder=2)
        # ARCHES: grounded pillars + connecting beam + chain-hung lamp
        for c in range(c0 + 22, c1 - 12, 58):
            self.deco(PULSE_SQUARE, c, 3, chan=CH_SLATE, scalex=1.2, scaley=7,
                      groups=(14,), zlayer=-2, zorder=1)
            self.deco(PULSE_SQUARE, c + 11, 3, chan=CH_SLATE, scalex=1.2,
                      scaley=7, groups=(14,), zlayer=-2, zorder=1)
            self.deco(PULSE_SQUARE, c + 5.5, 6.8, chan=CH_SLATE, scalex=13,
                      scaley=1, groups=(14,), zlayer=-2, zorder=1)
            self.lamp(c + 5.5, 5.5, accent, mount="hang", stub_len=0.5,
                      groups=(14,), zlayer=-2, zorder=3)
            # soft light pool spilling from the lamp onto the ground gap
            self.deco(GRAD_SMALL_CORNER, c + 5.5, 0.7, chan=accent,
                      scalex=7, scaley=2.6, flipx=True, groups=(14,),
                      zlayer=-2, zorder=2)
        # GROUND CRYSTALS in free gaps (anchored, half-buried diamonds)
        for j, c in enumerate(range(c0 + 5, c1, 11)):
            if any((c + k) in self.occupied_ground for k in (-1, 0, 1)):
                continue
            self.deco(PULSE_DIAMOND, c, 0, chan=CH_SLATE, scale=0.85, rot=90,
                      zlayer=-1, zorder=1)
            if j % 3 == 0:
                self.deco(PULSE_DIAMOND, c, 0.9, chan=solid2, scale=0.4,
                          rot=90, zlayer=-1, zorder=2)
        # FOREGROUND rocks (group 8): dark crystal teeth BELOW the ground
        # line in front (z 2) - parallax rushes them past safely because
        # they can never overlap gameplay (all geometry is at y >= 0)
        for j, c in enumerate(range(c0 + 4, c1, 18)):
            if j % 3 == 2:
                self.deco(DISC, c, -2.3, chan=CH_FG_DARK, scale=1.9,
                          groups=(8,), zlayer=2, zorder=1)
            else:
                self.deco(PULSE_TRI, c, -1.2, chan=CH_FG_DARK, scalex=4,
                          scaley=3, groups=(8,), zlayer=2, zorder=1)
        # STARS along the top edge (white, sparse accent)
        for j, c in enumerate(range(c0 + 4, c1, 9)):
            ch = accent if j % 4 == 0 else CH_OBJECT
            self.deco(PULSE_STAR, c, 13 + (j % 3), chan=ch, scale=0.32,
                      groups=(11,), zlayer=-4, zorder=3)


    def ground_sparkles(self, c0, c1, chan):
        """Ground filler in obstacle-free gaps (tutorial ground-spike
        concept, kept clearly subordinate): low dark deco triangles at
        the ground line BEHIND gameplay, steel speckles as ground
        texture, and rare small accent crystals with a soft light pool.
        Requires +-2 cols clearance from any gameplay occupancy."""
        solid = ACCENT_SOLID.get(chan, chan)
        occ = self.occupied_ground
        def free(c):
            return all((c + k) not in occ for k in (-2, -1, 0, 1, 2))
        for j, c in enumerate(range(c0 + 2, c1 + 1, 8)):
            if not free(c):
                continue
            self.deco(PULSE_TRI, c, 0.3, chan=CH_FG_DARK, scalex=0.9,
                      scaley=0.9, zlayer=-1, zorder=1)
            for k in (-1.5, 2.0):
                if free(int(c + k)):
                    self.deco(PULSE_SQUARE, c + k, 0.62, chan=CH_BLOCK,
                              scale=0.22, zlayer=-1, zorder=1)
            if j % 3 == 0:
                self.deco(PULSE_DIAMOND, c, 0.1, chan=CH_SLATE, scale=0.6,
                          rot=90, zlayer=-1, zorder=1)
                self.deco(PULSE_DIAMOND, c, 0.55, chan=solid, scale=0.3,
                          rot=90, zlayer=-1, zorder=2)
                self.deco(GRAD_SMALL_CORNER, c, 0.5, chan=chan, scalex=3.2,
                          scaley=1.6, flipx=True, zlayer=-1, zorder=1)


    def gate_deco(self, col, chan):
        """Non-solid archway dressing a ground-level portal: two anchored
        pillars + connecting beam + glow-orb caps resting on the pillars
        + a hanging glow-orb lamp in the opening (all anchored)."""
        self.deco(PULSE_SQUARE, col - 3, 2.5, chan=CH_SLATE, scalex=0.9, scaley=6,
                  zlayer=-1, zorder=1)
        self.deco(PULSE_SQUARE, col + 3, 2.5, chan=CH_SLATE, scalex=0.9, scaley=6,
                  zlayer=-1, zorder=1)
        self.deco(PULSE_SQUARE, col, 5.8, chan=CH_SLATE, scalex=7.5, scaley=0.9,
                  zlayer=-1, zorder=1)
        # pillar edge highlights (lighting detail) + orb caps on stems
        for dc in (-3, 3):
            self.deco(PULSE_SQUARE, col + dc - 0.32, 2.5, chan=CH_BLOCKFILL,
                      scalex=0.16, scaley=5.2, zlayer=-1, zorder=2)
            self.lamp(col + dc, 5.95, chan, mount="stand", stub_len=0.3,
                      zlayer=-1, zorder=2)
        self.lamp(col, 4.7, chan, mount="hang", stub_len=0.45,
                  zlayer=-1, zorder=3)


    def title(self, col, row, text, chan, scale=1.4, flipx=False):
        self.deco(TEXT_OBJ, col, row, chan=chan, scale=scale, zlayer=-1, zorder=1,
                  dontfade=False, flipx=flipx)
        # append text string + a readable colour index override
        ent = self.objs[-1]
        ent.append((31, text))


# ------------------------------------------------------------------- build
def build():
    b = Builder()

    def pillar(col, side, h, ceil_row, chan):
        """Ship/UFO corridor pillar: 1-wide squared-block set, accent
        frame on the player-facing tip, plus a faint additive halo
        BEHIND the pillar (glow-tutorial outlining) so the silhouette
        separates from the corridor wall. Halo pulses with the glow
        channel. Decoration only - pillar cells unchanged."""
        if side == "F":
            b.deco(GRAD_MED, col, (h - 1) / 2, chan=chan, scalex=1.55,
                   scaley=h + 0.8, zlayer=-2, zorder=1)
            cells = [(col, r) for r in range(h)]
            b.solid_set(cells, {(col, h - 1)}, chan, facing="up")
        else:
            b.deco(GRAD_MED, col, ceil_row - (h + 1) / 2, chan=chan, scalex=1.55,
                   scaley=h + 0.8, flipy=True, zlayer=-2, zorder=1)
            cells = [(col, r) for r in range(ceil_row - h, ceil_row)]
            b.solid_set(cells, {(col, ceil_row - h)}, chan, facing="down")
        b.audit.append(("ship/ufo", "%s%d" % (side, h), col))

    # ---------- SECTION A: Threshold Court (cube, normal, HARD) ----------
    c = 16
    c = b.single(c)
    c = b.double(c)
    c = b.single(c)
    c = b.stairs(c, CH_GLOW_CYAN)
    c = b.double(c)
    c = b.pad_jump(c)
    c = b.single(c)
    c = b.platform_spike(c, CH_GLOW_ROSE)
    c = b.orb_strip(c)
    c = b.double(c)
    c = b.wall_hop(c)
    c = b.single(c)                       # spike at 154, landing ~161
    assert c == 162, c
    b.put(SECRET_COIN, 135, 2, [(12, 1)])  # over the double-spike jump arc at 130-131
    b.gate_deco(178, CH_GLOW_CYAN)
    b.portal_stack(SHIP_PORTAL, 178, (1, 2), "ship-in")
    b.title(10, 11, "AETHER CHOIR", CH_GLOW_CYAN, 1.8)
    b.title(168, 12, "THE NAVE", CH_GLOW_CYAN, 1.4)

    # ---------- SECTION B: The Nave (ship, tight; inverted-gravity tail) ----------
    b.ceiling(176, 294, 9, CH_GLOW_CYAN)
    for col, kind, h in [
        (192, "F", 5), (203, "C", 4), (214, "F", 4), (225, "C", 5),
        (236, "F", 3), (247, "C", 4), (258, "F", 5), (269, "C", 3), (280, "F", 4),
    ]:
        pillar(col, kind, h, 9, CH_GLOW_CYAN)
    # upside-down ship: yellow gravity stack, then blue gravity stack restores.
    # Stacks span rows 1-7 so the flip triggers at any corridor height; pillar
    # geometry is identical either way (symmetric corridor), so a missed stack
    # can never make the section impossible - only the controls differ.
    b.portal_stack(GRAV_YELLOW, 218, (1, 3, 5, 7), "ship-grav-inv")
    b.portal_stack(GRAV_BLUE, 262, (1, 3, 5, 7), "ship-grav-norm")
    for col in range(197, 286, 11):       # mirrored alien pylons (deco only)
        b.mirror_pylon(col, 1, 7, CH_GLOW_ROSE)
    for col in range(208, 288, 22):       # nave portholes (back-wall discs)
        b.deco(DISC, col, 4.5, chan=CH_BGFAR, scale=1.6, zlayer=-3, zorder=1)
        b.deco(PULSE_RING, col, 4.5, chan=CH_OBJECT, scale=2.9, zlayer=-3, zorder=2)
    b.put(SECRET_COIN, 264, 4, [(12, 2)])
    b.portal_stack(CUBE_PORTAL, 291, (1, 3, 5, 7), "ship-out")
    b.title(282, 6, "ROSE COURT", CH_GLOW_ROSE, 1.4)

    # ---------- SECTION C: Rose Court (cube, normal, HARD + gravity) ----------
    c = 308
    c = b.single(c)
    c = b.double(c)
    c = b.stairs(c, CH_GLOW_ROSE)
    c = b.pad_jump(c)
    c = b.platform_spike(c, CH_GLOW_CYAN)
    c = b.orb_strip(c)
    c = b.double(c)
    c = b.wall_hop(c)
    c = b.single(c)                       # spike 421, free cursor 429
    assert c == 429, c

    # ---------- upside-down cube run (ceiling, HARD) ----c

    # ---------- upside-down cube run (ceiling, HARD) ----------
    b.spikes(432, 1)                      # forces the jump through the gravity stack
    b.portal_stack(GRAV_YELLOW, 435, (1, 2, 3, 4), "grav-yellow-in")  # INVERTED gravity: fall up to the ceiling lane (blue=normal would never leave the floor)
    b.ceiling(433, 493, 8, CH_GLOW_VIOLET)
    b.spikes(454, 1, row=7, flip=True)    # ceiling single
    b.spikes(463, 2, row=7, flip=True)    # ceiling double
    b.spikes(473, 3, row=7, flip=True)    # ceiling triple
    b.portal_stack(GRAV_BLUE, 483, (5, 6, 7), "grav-blue-out")  # back to normal gravity: drop to the floor
    b.audit.append(("cube-grav", "ceiling-run+triple", 435))
    c = 496                               # flat runway after gravity landing (~488)
    c = b.single(c)
    c = b.double(c)
    c = b.single(c)                       # cursor 521; ball portal at 532 is a non-hazard gate
    assert c == 521, c
    b.gate_deco(532, CH_GLOW_VIOLET)
    b.portal_stack(BALL_PORTAL, 532, (1, 2), "ball-in")
    b.title(520, 12, "GRAVITY CRYPT", CH_GLOW_VIOLET, 1.4)

    # ---------- SECTION D: Gravity Crypt (ball, TIGHT) ----------
    b.ceiling(530, 635, 7, CH_GLOW_VIOLET)
    ball_seq = [  # (col, surface, count) every 10 cols; corridor only 7 blocks
        (542, "F", 1), (552, "C", 1), (562, "F", 2), (572, "C", 2),
        (582, "F", 1), (592, "C", 1), (602, "F", 2), (612, "C", 1), (622, "F", 1),
    ]
    for col, surf, n in ball_seq:
        if surf == "F":
            b.spikes(col, n, row=0)
        else:
            b.spikes(col, n, row=6, flip=True)
        b.audit.append(("ball", surf + "x%d" % n, col))
    for col in range(547, 630, 20):
        b.mirror_pylon(col, 1, 5, CH_GLOW_CYAN)
    for col in range(553, 630, 26):       # crypt portholes
        b.deco(DISC, col, 3.5, chan=CH_SLATE, scale=1.5, zlayer=-3, zorder=1)
        b.deco(PULSE_RING, col, 3.5, chan=CH_OBJECT, scale=2.7, zlayer=-3, zorder=2)
    b.portal_stack(CUBE_PORTAL, 633, (1, 2), "ball-out")  # ball ends this section on the floor

    # ---------- SECTION E1: Alien Mirror (cube behind orange mirror portal) ----------
    # Orange mirror portal reverses the SCREEN only; real travel stays +x and
    # patterns are built forwards exactly like a normal cube section. The
    # ~0.5 s flip animation is absorbed by 8-col runways at both ends, and the
    # title text is horizontally flipped so it reads correctly while mirrored.
    b.gate_deco(642, CH_GLOW_CYAN)
    b.portal_stack(MIRROR_ON, 642, (1, 2), "mirror-on")
    c = 650                               # first hazard 8 cols after the flip portal
    c = b.single(c)
    c = b.double(c)
    c = b.triple(c)
    c = b.pad_jump(c)
    c = b.platform_spike(c, CH_GLOW_CYAN)
    c = b.orb_strip(c)
    c = b.wall_hop(c)
    c = b.single(c)                       # spike 742, landing ~749
    assert c == 750, c
    b.portal_stack(MIRROR_OFF, 758, (1, 2), "mirror-off")  # 8 cols of flat runway before it
    b.title(664, 11, "ALIEN MIRROR", CH_GLOW_CYAN, 1.4, flipx=True)

    # ---------- SECTION E2: Stacked Selves (SYMMETRICAL DUAL cube) ----------
    # Dual portal spawns a second cube with inverted gravity on the ceiling.
    # Every obstacle is built mirrored (floor + flipped ceiling copy at the
    # same column), so both icons jump at the same instant and the section is
    # safe by symmetry - it is a mirrored solo section played twice at once.
    b.portal_stack(DUAL_ON, 766, (1, 2), "dual-on")
    b.ceiling(764, 874, 0, CH_GLOW_VIOLET)
    b.ceiling(764, 874, 8, CH_GLOW_VIOLET)
    # (entry runway: first obstacle at 780 = 14 cols for the top icon to reach
    #  the ceiling and settle before the first synchronized jump)
    def dual_spikes(col, n):
        b.spikes(col, n, row=1)            # on top of the row-0 floor lane
        b.spikes(col, n, row=7, flip=True) # hanging under the row-8 ceiling lane
        b.audit.append(("dual", "spikesx%d" % n, col))

    dual_spikes(780, 1)
    dual_spikes(790, 2)
    dual_spikes(800, 1)
    dual_spikes(810, 3)
    dual_spikes(821, 2)
    dual_spikes(831, 1)
    b.block(841, 1)                       # mirrored protruding block, both lanes
    b.block(841, 7)
    b.audit.append(("dual", "block", 841))
    dual_spikes(851, 2)                   # last dual obstacle; landing ~858
    b.portal_stack(DUAL_OFF, 866, (1, 2), "dual-off")  # flat floor lane when this fires
    b.title(800, 11, "STACKED SELVES", CH_GLOW_VIOLET, 1.4)
    for j, col in enumerate(range(778, 866, 24)):  # sky above the dual ceiling
        b.deco(DISC, col, 12.3 + (j % 3) * 0.5, chan=CH_SLATE,
               scale=0.9 + (j % 2) * 0.4, zlayer=-3, zorder=1)
        b.deco(PULSE_STAR, col + 8, 11.2 + (j % 2) * 0.8, chan=CH_OBJECT,
               scale=0.45, zlayer=-3, zorder=1)
    # mid-lane dressing between the stacked lanes: glow-orb lanterns
    # hanging from the ceiling lane (top) and standing on the floor
    # lane (bottom), offset from spike groups
    for col in range(786, 860, 10):
        b.lamp(col, 6.4, CH_GLOW_VIOLET, mount="hang", stub_len=0.7,
               zlayer=-2, zorder=2)
        b.lamp(col, 1.15, CH_GLOW_CYAN, mount="stand", stub_len=0.4,
               zlayer=-2, zorder=2)

    # ---------- SECTION F: Umbral Drift (UFO, TIGHT) ----------
    b.gate_deco(878, CH_GLOW_CYAN)
    b.portal_stack(UFO_PORTAL, 878, (1, 2), "ufo-in")
    b.ceiling(876, 996, 8, CH_GLOW_CYAN)
    for col, kind, h in [
        (890, "F", 4), (901, "C", 5), (912, "F", 5), (923, "C", 4),
        (934, "F", 3), (945, "C", 5), (956, "F", 4), (967, "C", 3), (978, "F", 4),
    ]:
        pillar(col, kind, h, 8, CH_GLOW_CYAN)
    for col in range(895, 985, 22):
        b.mirror_pylon(col, 1, 6, CH_GLOW_ROSE)
    for col in range(906, 982, 33):       # UFO portholes (between pillars)
        b.deco(DISC, col, 4, chan=CH_BGFAR, scale=1.6, zlayer=-3, zorder=1)
        b.deco(PULSE_RING, col, 4, chan=CH_OBJECT, scale=2.9, zlayer=-3, zorder=2)
    b.portal_stack(CUBE_PORTAL, 984, (1, 3, 5, 7), "ufo-out")
    b.title(870, 12, "UMBRAL DRIFT", CH_GLOW_CYAN, 1.4)

    # ---------- SECTION G: Choir of Glass (cube, FAST, HARD) ----------
    b.title(1000, 12, "CHOIR OF GLASS", CH_GLOW_AMBER, 1.4)
    b.portal_stack(SPEED_FAST, 1006, (1, 2), "speed-fast")
    f = 1018                              # 12 cols of runway after the speed portal
    b.spikes(f, 1); f += 10
    b.spikes(f, 2); f += 11               # 1028 double
    f = b.stairs(f, CH_GLOW_AMBER, ret=25)
    b.put(YEL_PAD, f, 0, ground=True); b.spikes(f + 4, 5); f += 20
    b.spikes(f, 2); f += 11
    f = b.platform_spike(f, CH_GLOW_ROSE)
    b.spikes(f, 5); b.put(YEL_ORB, f + 2, 3); f += 17
    b.spikes(f, 2); f += 11
    b.spikes(f, 1); f += 10
    b.block(f, 0); b.spikes(f + 5, 2); f += 15
    b.spikes(f, 2); f += 11
    b.spikes(f, 1); f += 10
    b.spikes(f, 3); f += 12               # fast triple penultimate
    b.spikes(f, 2); f += 11               # finale double
    b.audit.append(("finale", "end", f))
    b.put(SECRET_COIN, 1069, 4, [(12, 3)])  # on the finale pad arc (pad col 1064)
    end_wall = f + 8
    b.solid_set([(end_wall, r) for r in range(6)], {(end_wall, 5)},
                CH_GLOW_AMBER, facing="up")
    b.add(END_TRIGGER, X(end_wall - 6), Y(6), [], styled=False)
    b.deco(PULSE_DIAMOND, end_wall, 6.6, chan=CH_SOLID_AMBER, scale=1.3, rot=90, zlayer=-1, zorder=1)

    # ---------- decoration passes (after gameplay so occupancy is known) ----------
    b.skyline(8, 176, CH_GLOW_CYAN, CH_GLOW_AMBER)
    b.skyline(296, 436, CH_GLOW_ROSE, CH_GLOW_CYAN)
    b.skyline(640, 760, CH_GLOW_CYAN, CH_GLOW_ROSE)
    b.skyline(1010, end_wall - 10, CH_GLOW_AMBER, CH_GLOW_ROSE)
    b.ground_sparkles(8, 176, CH_GLOW_CYAN)
    b.ground_sparkles(296, 436, CH_GLOW_ROSE)
    b.ground_sparkles(640, 760, CH_GLOW_CYAN)
    b.ground_sparkles(1010, end_wall - 10, CH_GLOW_AMBER)
    # floor lights: tiny glow orbs resting on the ground line in open gaps
    for (r0, r1, ch) in [(8, 176, CH_GLOW_CYAN), (296, 436, CH_GLOW_ROSE),
                         (640, 760, CH_GLOW_CYAN), (1010, end_wall - 10, CH_GLOW_AMBER)]:
        for c in range(r0 + 5, r1 + 1, 10):
            if c in b.occupied_ground or (c - 1) in b.occupied_ground or (c + 1) in b.occupied_ground:
                continue
            b.deco(GRAD_LARGE, c, 0.75, chan=ch, scale=0.9,
                   zlayer=-1, zorder=2)
            b.deco(DISC, c, 0.75, chan=ACCENT_SOLID.get(ch, ch), scale=0.3,
                   zlayer=-1, zorder=1)
    # corridor dressing (tutorial style): paneled back walls (seams,
    # rivets, junction shadows, light washes) + anchored glow-orb
    # lanterns on short stubs - no chains, no diamond shapes.
    b.wall_detail(180, 292, 9, CH_GLOW_ROSE)         # ship nave (ceiling row 9)
    for c in range(187, 291, 11):
        b.lamp(c, 7.6, CH_GLOW_ROSE, mount="hang", stub_len=0.55)
    b.wall_detail(436, 492, 8, CH_GLOW_VIOLET)       # ceiling run (ceiling row 8)
    for c in range(448, 490, 9):
        b.lamp(c, 6.6, CH_GLOW_VIOLET, mount="hang", stub_len=0.85)
    b.wall_detail(534, 633, 7, CH_GLOW_VIOLET)       # ball crypt (ceiling row 7)
    for idx, c in enumerate(range(537, 632, 10)):    # alternating ceiling/floor lanterns
        if idx % 2 == 0:
            b.lamp(c, 5.7, CH_GLOW_VIOLET, mount="hang", stub_len=0.45)
        else:
            b.lamp(c, 1.15, CH_GLOW_CYAN, mount="stand", stub_len=0.4)
    b.wall_detail(768, 874, 8, CH_GLOW_ROSE)         # dual lanes (ceiling row 8)
    for c in range(646, 756, 7):          # mirror cube: ground crystals in free gaps
        if c in b.occupied_ground or (c - 1) in b.occupied_ground or (c + 1) in b.occupied_ground:
            continue
        b.deco(PULSE_DIAMOND, c, 0, chan=CH_SOLID_CYAN, scale=0.7, rot=90,
               zlayer=-1, zorder=1)
    b.wall_detail(880, 982, 8, CH_GLOW_ROSE)         # UFO drift (ceiling row 8)
    for c in range(887, 984, 11):
        b.lamp(c, 6.6, CH_GLOW_ROSE, mount="hang", stub_len=0.85)
    # entrance arch dressing (anchored pillars + crown, cols 3-15 runway-safe)
    b.deco(PULSE_SQUARE, 5, 2.5, chan=CH_SLATE, scalex=0.8, scaley=6, zlayer=-1, zorder=1)
    b.deco(PULSE_SQUARE, 13, 2.5, chan=CH_SLATE, scalex=0.8, scaley=6, zlayer=-1, zorder=1)
    b.deco(PULSE_SQUARE, 9, 6, chan=CH_SLATE, scalex=9, scaley=1, zlayer=-1, zorder=1)
    b.deco(PULSE_DIAMOND, 9, 7.0, chan=CH_SOLID_CYAN, scale=1.3, rot=90, zlayer=-1, zorder=2)
    # start-position safety: nothing solid/hazardous before column 14

    # ---------- colour script (alien nebula palette changes) ----------
    b.palette(24, (40, 46, 116), (13, 15, 46), dur=2.0)
    b.palette(73, (26, 58, 132), (10, 20, 52), dur=2.0)
    b.palette(133, (50, 34, 114), (16, 13, 46), dur=2.0)
    b.palette(174, (18, 72, 90), (7, 30, 40), (225, 250, 248), dur=2.5)
    b.color_trigger(174, CH_GLOW_CYAN, (80, 255, 240), dur=2.0)
    b.palette(230, (44, 22, 98), (16, 10, 48), dur=2.0)      # inverted ship: violet sector
    b.palette(308, (86, 32, 80), (36, 15, 36), (255, 236, 244), dur=2.5)
    b.color_trigger(308, CH_GLOW_ROSE, (255, 120, 190), dur=2.0)
    b.palette(380, (96, 38, 94), (40, 18, 40), dur=2.0)
    b.palette(438, (58, 32, 118), (22, 15, 50), (238, 232, 255), dur=2.0)
    b.color_trigger(438, CH_GLOW_VIOLET, (170, 120, 255), dur=2.0)
    b.palette(532, (48, 22, 104), (18, 11, 46), (236, 230, 255), dur=2.5)
    b.color_trigger(532, CH_GLOW_CYAN, (150, 110, 255), dur=2.0)
    b.palette(610, (36, 17, 80), (14, 8, 36), dur=2.0)
    b.palette(640, (74, 30, 90), (28, 13, 40), (255, 240, 250), dur=2.5)   # Alien Mirror
    b.color_trigger(640, CH_GLOW_CYAN, (80, 255, 200), dur=2.0)
    b.palette(766, (20, 74, 50), (9, 32, 24), (235, 255, 240), dur=2.5)   # Stacked Dual (acid sector)
    b.color_trigger(766, CH_GLOW_ROSE, (140, 255, 170), dur=2.0)
    b.palette(878, (17, 80, 68), (9, 34, 28), (230, 255, 242), dur=2.5)
    b.color_trigger(878, CH_GLOW_ROSE, (120, 255, 190), dur=2.0)
    b.palette(936, (20, 74, 98), (9, 32, 42), dur=2.0)
    b.palette(1006, (74, 45, 118), (28, 20, 56), (255, 244, 222), dur=2.0)
    b.color_trigger(1006, CH_GLOW_AMBER, (255, 200, 90), dur=2.0)
    b.palette(1150, (86, 50, 132), (34, 24, 66), dur=2.0)
    b.palette(1200, (100, 58, 140), (40, 26, 72), dur=2.0)

    # ---------- animated decoration triggers (decor-only groups) ----------
    # GD 2.2 parallax locks ONLY where horizontal drift is harmless:
    # deep-sky layer 11 (Lock Camera X+Y, mod 0.8) and foreground rocks
    # group 8 (below the ground line, mod -0.2). Ground-anchored layers
    # (far 12 / ridge 13 / mid 14) stay world-locked: X-parallax there
    # would drift section backgrounds into flight corridors and break
    # the authored gap placement of ground crystals. Re-fired at each
    # skyline section start to bound cumulative drift.
    for col in (26, 318, 662, 1032):
        b.lock_trigger(col, 11, 0.8, 0.8)
        b.lock_trigger(col, 8, -0.2)
    present = {g for ent in b.objs for g in groups_of(ent)}
    step = 0
    for col in range(30, 1210, 55):
        g = 1 + (step % 4)
        if g not in present:
            step += 1
            continue
        dy = 30 if (step // 4) % 2 == 0 else -30
        b.move_trigger(col, g, dy=dy, dur=3.0, easing=13)
        step += 1
    # (No Rotate triggers on scattered groups: in GD a Rotate trigger orbits
    #  objects around the trigger point, which would fling sky decor.)
    for i, col in enumerate(range(130, 1200, 130)):
        b.move_trigger(col, 8, dx=(-60 if i % 2 == 0 else 60), dur=3.0, easing=13)
    # Glow pulses (tutorial beat pulses, kept gentle): slow breathing
    # on the four additive glow channels - one channel at a time on a
    # rotating cadence, alternating brightened/dimmed around the
    # section base colour from the palette script above (+20%/-18%).
    # Replaces the old lamp bob triggers (groups 6/7 retired with the
    # chain-lamp redesign; light now moves via colour, not position).
    glow_bases = {CH_GLOW_CYAN: (0, 178, 208), CH_GLOW_ROSE: (255, 120, 190),
                  CH_GLOW_AMBER: (255, 195, 95), CH_GLOW_VIOLET: (165, 120, 255)}
    glow_script = [(174, CH_GLOW_CYAN, (80, 255, 240)),
                   (308, CH_GLOW_ROSE, (255, 120, 190)),
                   (438, CH_GLOW_VIOLET, (170, 120, 255)),
                   (532, CH_GLOW_CYAN, (150, 110, 255)),
                   (640, CH_GLOW_CYAN, (80, 255, 200)),
                   (766, CH_GLOW_ROSE, (140, 255, 170)),
                   (878, CH_GLOW_ROSE, (120, 255, 190)),
                   (1006, CH_GLOW_AMBER, (255, 200, 90))]
    pulse_chans = [CH_GLOW_CYAN, CH_GLOW_ROSE, CH_GLOW_AMBER, CH_GLOW_VIOLET]
    for step_i, col in enumerate(range(40, 1205, 9)):
        ch = pulse_chans[step_i % 4]
        base = glow_bases[ch]
        for scol, sch, srgb in glow_script:
            if scol <= col and sch == ch:
                base = srgb
        f = 1.20 if (step_i // 4) % 2 == 0 else 0.82
        rgb = tuple(max(0, min(255, int(v * f))) for v in base)
        b.color_trigger(col, ch, rgb, dur=0.45)

    return b, end_wall


# ---------------------------------------------------------------- validation
def serialize(b, header):
    parts = [header]
    for ent in b.objs:
        parts.append(",".join(f"{k},{fmt(v)}" for k, v in ent))
    return ";".join(parts) + ";"

def groups_of(ent):
    for k, v in ent:
        if k == 57:
            return [int(x) for x in str(v).split(".") if x]
    return []

DECO_ONLY_IDS = {
    ROD_TALL, CHAIN_TALL, PULSE_FILL, PULSE_RING, PULSE_DIAMOND, PULSE_STAR,
    GEAR_LARGE, PULSE_SQUARE, PULSE_TRI, PULSE_CROSS, CLOUD_LARGE, TEXT_OBJ,
    GRAD_MED, GRAD_MED_CORNER, GRAD_CORNER_IN, GRAD_SMALL_CORNER, GRAD_LARGE,
    GRAD_LARGE_CORNER, DISC, RING_DISC, CLOUD_ROUND_M, CLOUD_ROUND_L, CLOUD_MED,
}
SOLID_OR_HAZARD_IDS = {BLOCK, SPIKE, COLORED_SQUARE, COLORED_TOP}

def validate(b, header, level_string):
    problems = []

    # 1. schema keys per class
    for idx, ent in enumerate(b.objs):
        oid = ent[0][1]
        allowed = ALLOWED[CLASS_OF.get(oid, "common")]
        for k, v in ent:
            if k not in allowed:
                problems.append(f"obj#{idx} id={oid} key {k} not in schema")
        keys = [k for k, _ in ent]
        if len(keys) != len(set(keys)):
            problems.append(f"obj#{idx} id={oid} duplicate keys {keys}")
        if 2 not in keys or 3 not in keys:
            problems.append(f"obj#{idx} id={oid} missing x/y")

    # 2. group references: every trigger target group exists; move/rotate
    #    target groups contain decoration only (gameplay can never be moved)
    all_groups = {}
    for ent in b.objs:
        for g in groups_of(ent):
            all_groups.setdefault(g, []).append(ent[0][1])
    for idx, ent in enumerate(b.objs):
        oid = ent[0][1]
        d = dict(ent)
        if oid in (MOVE_TRIGGER, ROTATE_TRIGGER):
            g = d.get(51)
            if g not in all_groups:
                problems.append(f"trigger obj#{idx} targets missing group {g}")
            elif any(i in SOLID_OR_HAZARD_IDS for i in all_groups[g]):
                problems.append(f"trigger obj#{idx} group {g} contains solid/hazard ids {all_groups[g]}")

    # 3. duplicates of solid objects at same position
    seen = {}
    for ent in b.objs:
        oid = ent[0][1]
        if oid in SOLID_OR_HAZARD_IDS:
            d = dict(ent)
            pos = (oid, d[2], d[3])
            if pos in seen:
                problems.append(f"duplicate solid object {pos}")
            seen[pos] = True

    # 4. portal audit
    kinds = [k for k, _, _ in b.portals]
    expect = {
        "ship-in": 2, "ship-out": 4, "ship-grav-inv": 4, "ship-grav-norm": 4,
        "ball-in": 2, "ball-out": 2,
        "ufo-in": 2, "ufo-out": 4, "grav-yellow-in": 4, "grav-blue-out": 3,
        "mirror-on": 2, "mirror-off": 2, "dual-on": 2, "dual-off": 2,
        "speed-fast": 2,
    }
    for k, n in expect.items():
        if kinds.count(k) != n:
            problems.append(f"portal {k}: expected {n}, got {kinds.count(k)}")

    # 5. header sanity
    if not header.startswith("kS38,"):
        problems.append("header does not start with kS38")
    for cid in (1000, 1001, 1004, 1009, 1013, 1014, 1015, 1016, 1017, 1018, 1019, 1020, 1021, 1022, 1023, 1024, 1025, 1026, 1028, 1029, 1030, 1031):
        if f"_6_{cid}_" not in header and f"_6_{cid}|" not in header:
            problems.append(f"channel {cid} missing from header")

    # 6. no hazards in the spawn runway (columns < 14)
    for ent in b.objs:
        if ent[0][1] == SPIKE and dict(ent)[2] < X(14):
            problems.append("spike inside spawn runway")

    return problems


# ------------------------------------------------------------------ container
def gzip_b64url(text):
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode="wb", compresslevel=9, mtime=0) as f:
        f.write(text.encode("utf-8"))
    return base64.urlsafe_b64encode(buf.getvalue()).decode("ascii")

def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

PLIST_TAIL = (
    "<k>k101</k><s>0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0</s>"
    "<k>k156</k><s>1,5,0,0,0,0,0,0,0,2254,0,0,0,0,0,0,0,4,13,1,1792297140,0,0</s>"
    "<k>kI1</k><r>227.6</r><k>kI2</k><r>159.2</r><k>kI3</k><r>0.2</r>"
    "<k>kI5</k><i>3</i>"
    "<k>kI6</k><d>" + "".join(f"<k>{i}</k><s>0</s>" for i in range(14)) + "</d>"
)

def build_plist(name, desc_b64, creator, k4, count):
    return (
        '<?xml version="1.0"?><plist version="1.0" gjver="2.0"><dict>'
        "<k>kCEK</k><i>4</i>"
        f"<k>k2</k><s>{esc(name)}</s>"
        f"<k>k3</k><s>{desc_b64}</s>"
        f"<k>k4</k><s>{k4}</s>"
        f"<k>k5</k><s>{esc(creator)}</s>"
        "<k>k8</k><i>1</i>"
        "<k>k13</k><t />"
        "<k>k21</k><i>2</i>"
        "<k>k23</k><i>4</i>"
        "<k>k50</k><i>51</i>"
        f"<k>k48</k><i>{count}</i>"
        "<k>k64</k><i>3</i>"
        "<k>k80</k><i>900</i>"
        + PLIST_TAIL +
        "</dict></plist>"
    )

# ------------------------------------------------------------------ preview
def write_preview(path, b, end_wall):
    W = X(end_wall + 10)
    H = 560
    def py(y):
        return H - (y / 480.0) * (H - 40) - 10
    els = []
    bands = [(0, "Threshold Court", "#232a5e"), (178, "The Nave — Ship + upside-down", "#0d3d47"),
             (296, "Rose Court + Gravity", "#471f3d"), (530, "Gravity Crypt — Ball", "#2a1850"),
             (640, "ALIEN MIRROR + Stacked Dual", "#3d1452"), (876, "Umbral Drift — UFO", "#0f4034"),
             (1000, "Choir of Glass — Fast", "#341a4e")]
    for bi, (col, label, colr) in enumerate(bands):
        x0 = X(col)
        nxt = bands[bi + 1][0] if bi + 1 < len(bands) else end_wall + 8
        x1 = X(nxt)
        els.append(f'<rect x="{x0}" y="20" width="{max(x1-x0,60)}" height="{H-40}" fill="{colr}" opacity="0.55"/>')
        els.append(f'<text x="{x0+8}" y="38" fill="#fff" font-size="15" font-family="sans-serif">{label}</text>')
    for ent in b.objs:
        d = dict(ent)
        oid = d[1]; x = float(d[2]); y = float(d[3])
        px, pyy = x, py(y)
        if oid == BLOCK:
            els.append(f'<rect x="{px-15}" y="{pyy-15}" width="30" height="30" fill="#cfd6ee"/>')
        elif oid == COLORED_SQUARE:
            cmap = {1021: "#5e6ca8", 1019: "#39426e", 1015: "#5ae6ff", 1016: "#ff78be",
                    1017: "#ffc85a", 1018: "#a578ff"}
            fill = cmap.get(d.get(21), "#ffb3d9")
            els.append(f'<rect x="{px-15}" y="{pyy-15}" width="30" height="30" fill="{fill}"/>')
        elif oid == SPIKE:
            flip = d.get(6) == 180
            if flip:
                els.append(f'<polygon points="{px-13},{pyy-14} {px+13},{pyy-14} {px},{pyy+13}" fill="#ff5b5b"/>')
            else:
                els.append(f'<polygon points="{px-13},{pyy+14} {px+13},{pyy+14} {px},{pyy-13}" fill="#ff5b5b"/>')
        elif oid in (CUBE_PORTAL, SHIP_PORTAL, BALL_PORTAL, UFO_PORTAL, SPEED_FAST, GRAV_BLUE, GRAV_YELLOW,
                     MIRROR_ON, MIRROR_OFF, DUAL_ON, DUAL_OFF):
            cols = {CUBE_PORTAL: "#4da3ff", SHIP_PORTAL: "#ff9d4d", BALL_PORTAL: "#c44dff",
                    UFO_PORTAL: "#ff4dd2", SPEED_FAST: "#5dff6a", GRAV_BLUE: "#4da3ff", GRAV_YELLOW: "#ffe14d",
                    MIRROR_ON: "#ff7a1a", MIRROR_OFF: "#53d7ff", DUAL_ON: "#ff9d4d", DUAL_OFF: "#4da3ff"}
            els.append(f'<rect x="{px-6}" y="{pyy-45}" width="12" height="90" fill="{cols[oid]}" opacity="0.85"/>')
        elif oid == YEL_PAD:
            els.append(f'<rect x="{px-15}" y="{pyy-4}" width="30" height="8" fill="#ffe14d"/>')
        elif oid == YEL_ORB:
            els.append(f'<circle cx="{px}" cy="{pyy}" r="11" fill="#ffe14d"/>')
        elif oid == SECRET_COIN:
            els.append(f'<circle cx="{px}" cy="{pyy}" r="13" fill="#ffd94d" stroke="#8a6d00" stroke-width="3"/>')
        elif oid in (COLOR_TRIGGER, MOVE_TRIGGER, ROTATE_TRIGGER):
            els.append(f'<line x1="{px}" y1="60" x2="{px}" y2="{H-70}" stroke="#ffffff" stroke-width="1" opacity="0.25"/>')
        elif oid in DECO_ONLY_IDS:
            sc = float(d.get(32, 1))
            if 128 in d or 129 in d:      # scaled rectangles (towers/pillars/beams)
                sx = float(d.get(128, sc)); sy = float(d.get(129, sc))
                cmap = {1020: "#1a2050", 1019: "#39426e", 1015: "#5ae6ff", 1016: "#ff78be",
                        1017: "#ffc85a", 1018: "#a578ff"}
                fill = cmap.get(d.get(21), "#8ef6ff")
                els.append(f'<rect x="{px-15*sx:.0f}" y="{pyy-15*sy:.0f}" width="{30*sx:.0f}" '
                           f'height="{30*sy:.0f}" fill="{fill}" opacity="0.85"/>')
            elif oid in (PULSE_FILL, PULSE_RING) and sc >= 1.8:
                els.append(f'<circle cx="{px}" cy="{pyy}" r="{sc*11:.0f}" fill="#8ef6ff" opacity="0.35"/>')
            else:
                els.append(f'<circle cx="{px}" cy="{pyy}" r="3" fill="#8ef6ff" opacity="0.7"/>')
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
           f'viewBox="0 0 {W} {H}">'
           f'<rect width="{W}" height="{H}" fill="#0b0e24"/>'
           + "".join(els)
           + f'<rect x="0" y="{py(0)}" width="{W}" height="4" fill="#9fb4ff"/>'
           + f'<text x="12" y="{H-8}" fill="#cdd7ff" font-size="16" font-family="sans-serif">'
             f'AETHER CHOIR — schematic map (not to exact sprite scale). Blocks/spikes/portals to grid.</text>'
           + "</svg>")
    with open(path, "w", encoding="utf-8") as f:
        f.write(svg)

# ---------------------------------------------------------------------- main
LEVEL_NAME = "Aether Choir: Alien Mirror"
CREATOR = "Arena GD Studio"
DESCRIPTION = (
    "Alien mirror odyssey: tight ship, upside-down gravity runs, a mirrored "
    "cube trial, stacked symmetrical dual, ball crypt and UFO drift under "
    "ringed planets. Demon intent. Import in GD 2.209+."
)

def main():
    here = os.path.dirname(os.path.abspath(__file__))
    root = os.path.dirname(here) if os.path.basename(here) == "tools" else here

    b, end_wall = build()

    # coin 3 sits on the finale pad arc: snap it to 5 cols past the last pad
    pads = [dict(e)[2] for e in b.objs if e[0][1] == YEL_PAD]
    finale_pad_x = max(pads)
    for ent in b.objs:
        if ent[0][1] == SECRET_COIN and dict(ent).get(12) == 3:
            d = dict(ent)
            ent[ent.index((3, d[3]))] = (3, Y(4))
            ent[ent.index((2, d[2]))] = (2, finale_pad_x + 5 * GRID)
            b.audit.append(("finale", "coin3-pad-col", int((finale_pad_x - 15) / 30)))

    header = build_header()
    level_string = serialize(b, header)
    problems = validate(b, header, level_string)
    if problems:
        print("VALIDATION FAILED:")
        for p in problems:
            print("  -", p)
        return 1

    k4 = gzip_b64url(level_string)
    desc_b64 = base64.b64encode(DESCRIPTION.encode("utf-8")).decode("ascii")
    plist = build_plist(LEVEL_NAME, desc_b64, CREATOR, k4, len(b.objs))
    gdlvl_text = gzip_b64url(plist)

    out_gdlvl = os.path.join(root, "AetherChoir.gdlvl")
    with open(out_gdlvl, "w", encoding="ascii") as f:
        f.write(gdlvl_text)
    with open(os.path.join(root, "level_string.txt"), "w", encoding="utf-8") as f:
        f.write(level_string)
    # NOTE: no schematic preview.svg any more - visual QA is done with
    # tools/render_level.py (real GD sprite atlases -> PNG crops).

    # ---- independent decode round-trip (fresh parse of what we wrote) ----
    raw = base64.urlsafe_b64decode(gdlvl_text + "=" * (-len(gdlvl_text) % 4))
    xml = gzip.decompress(raw).decode("utf-8")
    m = re.search(r"<k>k4</k><s>(.*?)</s>", xml)
    assert m, "k4 missing after round-trip"
    inner = gzip.decompress(base64.urlsafe_b64decode(m.group(1))).decode("utf-8")
    objs = [o for o in inner.split(";") if o and not o.startswith("kS38")]
    assert inner == level_string, "round-trip level string mismatch"
    assert len(objs) == len(b.objs)
    cnt = re.search(r"<k>k48</k><i>(\d+)</i>", xml)
    assert cnt and int(cnt.group(1)) == len(b.objs), "k48 mismatch"

    # duration estimate from the fast-speed portal column
    normal_cols = next(c for k, c, _r in b.portals if k == "speed-fast")
    fast_cols = max(0, (end_wall - normal_cols))
    dur = normal_cols * GRID / XSPEED_NORMAL + fast_cols * GRID / XSPEED_FAST

    print(f"OK  {LEVEL_NAME}: {len(b.objs)} objects, last col {end_wall}, "
          f"~{dur:.0f}s at 1x/2x speeds (music length depends on chosen track)")
    print(f"    portals: {len(b.portals)}  audited patterns: {len(b.audit)}")
    print(f"    .gdlvl sha256: {hashlib.sha256(gdlvl_text.encode()).hexdigest()[:16]}...")
    print(f"    wrote {out_gdlvl}")
    print("    audit trail (first 12):")
    for a in b.audit[:12]:
        print("     ", a)
    return 0

if __name__ == "__main__":
    sys.exit(main())
