#!/usr/bin/env python3
"""
render_level.py - render a .gdlvl / level_string.txt to PNG using the real
Geometry Dash UHD sprite atlases (TexturePacker plists), channel tinting,
blending, scale/rotation/flips and z-order - the same model as the
gdlvl.js browser editor renderer, ported to PIL so levels can be visually
QA'd headlessly.

Sprite sheets are NOT bundled (game assets). Point --sheets at a directory
containing GJ_GameSheet*-uhd.png/.plist (e.g. a gdlvl.js clone's
data/spritesheets/). Object-ID -> frame mapping: uses /tmp/objectids.yml
(the community GD mapping gist, via api.github.com) if present, else the
built-in subset below. Unmapped decorative shapes (pulsing objects) are
drawn as tinted vector shapes. Text objects are skipped.

Usage:
  python3 tools/render_level.py --cols 0-48,165-300,1090-1225 --zoom 1.4
  python3 tools/render_level.py --cols 990-1225 --outdir renders/
Output: one PNG per crop named crop_<c0>-<c1>.png, plus a contact strip.
"""

import argparse
import base64
import gzip
import io
import os
import re
import sys
import xml.etree.ElementTree as ET

from PIL import Image, ImageChops, ImageDraw

# ---------------------------------------------------------------- mapping
BUILTIN = {
    1: "square_01_001.png", 2: "square_02_001.png", 3: "square_03_001.png",
    4: "square_04_001.png", 5: "square_05_001.png", 6: "square_06_001.png",
    7: "square_07_001.png", 8: "spike_01_001.png", 39: "spike_02_001.png",
    103: "spike_03_001.png", 10: "portal_01_front_001.png",
    11: "portal_02_front_001.png", 12: "portal_03_front_001.png",
    13: "portal_04_front_001.png", 45: "portal_05_front_001.png",
    46: "portal_06_front_001.png", 47: "portal_07_front_001.png",
    111: "portal_10_front_001.png", 286: "portal_11_front_001.png",
    287: "portal_12_front_001.png", 202: "boost_03_001.png",
    201: "boost_02_001.png", 200: "boost_01_001.png", 203: "boost_04_001.png",
    35: "bump_01_001.png", 36: "ring_01_001.png", 140: "bump_03_001.png",
    141: "ring_03_001.png", 15: "rod_01_001.png", 16: "rod_02_001.png",
    17: "rod_03_001.png", 41: "chain_01_001.png", 48: "d_cloud_01_001.png",
    49: "d_cloud_02_001.png", 85: "d_cogwheel_01_001.png",
    86: "d_cogwheel_02_001.png", 87: "d_cogwheel_03_001.png",
    1329: "secretCoin_2_01_001.png", 142: "secretCoin_01_001.png",
    207: "lightsquare_01_01_001.png", 208: "lightsquare_01_02_001.png",
    211: "lightsquare_01_05_color_001.png",
    209: "lightsquare_01_03_001.png", 210: "lightsquare_01_04_001.png",
    212: "lightsquare_01_06_001.png", 213: "lightsquare_01_07_001.png",
    279: "d_square_01_001.png", 280: "d_square_02_001.png",
    281: "d_square_03_01_001.png", 282: "d_square_04_001.png",
    3636: "d_circle_01_001.png", 3637: "d_circle_02_001.png",
    129: "d_cloud_03_001.png", 222: "d_roundCloud_01_001.png",
    223: "d_roundCloud_02_001.png", 503: "d_gradient_01_001.png",
    504: "d_gradient_02_001.png", 505: "d_gradient_03_001.png",
    1009: "d_gradient_b_02_001.png", 1010: "d_gradient_b_03_001.png",
    1011: "d_gradient_c_01_001.png", 1012: "d_gradient_c_02_001.png",
    3638: "d_largeSquare_01_001.png", 3639: "d_largeSquare_02_001.png",
    3621: "d_ball_01_001.png", 3622: "d_ball_02_001.png",
    740: "blade_01_001.png", 741: "blade_02_001.png",
}
TRIGGER_IDS = {899, 901, 1006, 1007, 1049, 1268, 1346, 1520, 3600, 1931}
LIGHTSQUARE_IDS = {207, 208, 209, 210, 211, 212, 213, 247, 248, 249, 250,
                    252, 253, 254, 255, 256, 257, 258, 260, 261, 267, 268,
                    269, 270, 271, 272, 274, 275}
SHAPE_KIND = {50: "fillcircle", 51: "ring", 53: "diamond", 54: "star",
              148: "square", 149: "triangle", 150: "cross", 52: "heart"}


def load_mapping():
    m = dict(BUILTIN)
    for path in ("/tmp/objectids.yml", os.environ.get("GD_OBJECTIDS", "")):
        if path and os.path.exists(path):
            for line in open(path):
                mm = re.match(r"\s*\|?\s*([^:#]+?\.png)\s*:\s*(\d+)\s*$", line, re.I)
                if mm:
                    m[int(mm.group(2))] = mm.group(1).strip()
            break
    return m


# ------------------------------------------------------------------- atlas
def parse_nums(s):
    return [float(x) for x in re.findall(r"-?\d+(?:\.\d+)?", s or "")]


class Atlas:
    def __init__(self, sheets_dir):
        self.frames = {}   # name -> PIL image (source-size canvas, UHD px)
        self.dir = sheets_dir
        if not sheets_dir or not os.path.isdir(sheets_dir):
            return
        for fn in sorted(os.listdir(sheets_dir)):
            if fn.endswith(".plist"):
                self.load_sheet(fn[:-6])

    def load_sheet(self, base):
        png = os.path.join(self.dir, base + ".png")
        plist = os.path.join(self.dir, base + ".plist")
        if not os.path.exists(png):
            return
        img = Image.open(png).convert("RGBA")
        root = ET.parse(plist).getroot()
        d = root.find("dict")
        frames_dict = None
        kids = list(d)
        for i, ch in enumerate(kids):
            if ch.tag == "key" and ch.text == "frames":
                frames_dict = kids[i + 1]
                break
        if frames_dict is None:
            return
        fk = list(frames_dict)
        for i in range(0, len(fk) - 1, 2):
            name = fk[i].text
            fd = fk[i + 1]
            vals = {}
            rotated = False
            dfk = list(fd)
            for j in range(0, len(dfk) - 1, 2):
                k, v = dfk[j].text, dfk[j + 1]
                if k == "textureRotated":
                    rotated = (v.tag == "true")
                else:
                    vals[k] = v.text or ""
            rect = parse_nums(vals.get("textureRect", ""))
            src = parse_nums(vals.get("spriteSourceSize", ""))
            off = parse_nums(vals.get("spriteOffset", ""))
            if len(rect) < 4 or len(src) < 2 or len(off) < 2 or name in self.frames:
                continue
            x, y, pw, ph = [int(v) for v in rect[:4]]
            if rotated:
                crop = img.crop((x, y, x + ph, y + pw))
                crop = crop.rotate(-90, expand=True)  # canvas rotate(-90deg) port
            else:
                crop = img.crop((x, y, x + pw, y + ph))
            real_w, real_h = int(src[0]), int(src[1])
            canvas = Image.new("RGBA", (max(1, real_w), max(1, real_h)), (0, 0, 0, 0))
            ox = int(round((real_w - crop.width) / 2 + off[0]))
            oy = int(round((real_h - crop.height) / 2 + off[1]))
            canvas.alpha_composite(crop, (ox, oy))
            self.frames[name] = canvas

    def frame(self, name):
        return self.frames.get(name)


# ------------------------------------------------------------------- level
def read_level_string(path):
    if path.endswith(".txt"):
        return open(path).read()
    txt = open(path).read().strip()
    xml = gzip.decompress(base64.urlsafe_b64decode(txt + "=" * (-len(txt) % 4))).decode()
    k4 = re.search(r"<k>k4</k><s>(.*?)</s>", xml).group(1)
    return gzip.decompress(base64.urlsafe_b64decode(k4 + "=" * (-len(k4) % 4))).decode()


def parse_objects(level_string):
    segs = [s for s in level_string.split(";") if s]
    header = segs[0].split(",")
    chans = {}
    if len(header) > 1:
        for ch in header[1].split("|"):
            if not ch:
                continue
            p = ch.split("_")
            ent = dict(zip(p[::2], p[1::2]))
            if "6" in ent:
                chans[int(ent["6"])] = {
                    "r": int(ent.get("1", 255)), "g": int(ent.get("2", 255)),
                    "b": int(ent.get("3", 255)),
                    "a": float(ent.get("7", 1)), "add": ent.get("5") == "1",
                }
    objs = []
    for idx, o in enumerate(segs[1:]):
        kv = o.split(",")
        d = dict(zip(kv[::2], kv[1::2]))
        objs.append((idx, d))
    return chans, objs


WHITE = {"r": 255, "g": 255, "b": 255, "a": 1.0, "add": False}


def colour_triggers(objs):
    """(x, channel, (r,g,b)) sorted by x, from Color triggers (899)."""
    out = []
    for _i, d in objs:
        if d.get("1") == "899" and "23" in d:
            out.append((float(d.get("2", 0)), int(d["23"]),
                        (int(d.get("7", 255)), int(d.get("8", 255)), int(d.get("9", 255)))))
    return sorted(out)


def chan_rgb_at(chans, triggers, chan, x):
    c = chans.get(chan, WHITE)
    rgb = (c["r"], c["g"], c["b"])
    for tx, tc, trgb in triggers:
        if tc == chan and tx <= x:
            rgb = trgb
    return rgb


# ------------------------------------------------------------------ sprites
def tint(img, rgb, alpha=1.0):
    if rgb == (255, 255, 255) and alpha == 1.0:
        return img
    solid = Image.new("RGBA", img.size, rgb + (255,))
    mult = ImageChops.multiply(img.convert("RGB"), solid.convert("RGB"))
    a = img.split()[3]
    if alpha != 1.0:
        a = a.point(lambda v: int(v * alpha))
    out = mult.convert("RGBA")
    out.putalpha(a)
    return out


def shape_sprite(kind, px=120):
    """Vector fallback for unmapped pulsing deco shapes (120px = 30 units)."""
    img = Image.new("RGBA", (px, px), (0, 0, 0, 0))
    dr = ImageDraw.Draw(img)
    c = px / 2
    # shapes are drawn FULL-BLEED (v7 fix): the old inset versions made
    # scaled shapes shrink toward centre in renders (tower caps looked
    # detached) - a renderer artifact, not level data.
    if kind == "fillcircle":
        dr.ellipse([1, 1, px - 2, px - 2], fill=(255, 255, 255, 255))
    elif kind == "ring":
        dr.ellipse([3, 3, px - 4, px - 4], outline=(255, 255, 255, 255), width=6)
    elif kind == "diamond":
        dr.polygon([(c, 6), (px - 6, c), (c, px - 6), (6, c)], fill=(255, 255, 255, 255))
    elif kind == "square":
        dr.rectangle([0, 0, px - 1, px - 1], fill=(255, 255, 255, 255))
    elif kind == "triangle":
        dr.polygon([(c, 2), (px - 2, px - 2), (2, px - 2)], fill=(255, 255, 255, 255))
    elif kind == "cross":
        t, m = 14, 24
        dr.polygon([(m, t), (px - m, t), (px - m, m), (px - t, m), (px - t, px - m),
                    (px - m, px - m), (px - m, px - t), (m, px - t), (m, px - m),
                    (t, px - m), (t, m), (m, m)], fill=(255, 255, 255, 255))
    elif kind == "star":
        pts = []
        for i in range(10):
            import math
            ang = -math.pi / 2 + i * math.pi / 5
            rad = px * 0.46 if i % 2 == 0 else px * 0.2
            pts.append((c + rad * math.cos(ang), c + rad * math.sin(ang)))
        dr.polygon(pts, fill=(255, 255, 255, 255))
    elif kind == "heart":
        dr.ellipse([14, 22, c, 66], fill=(255, 255, 255, 255))
        dr.ellipse([c, 22, px - 14, 66], fill=(255, 255, 255, 255))
        dr.polygon([(16, 44), (px - 16, 44), (c, px - 10)], fill=(255, 255, 255, 255))
    else:
        dr.rectangle([10, 10, px - 10, px - 10], fill=(255, 255, 255, 255))
    return img


def lock_triggers(objs):
    """GD 2.2 parallax locks: [(trig_x, group, mod_x)] from Move triggers
    with key141 (lock-to-camera X). Used to approximate screen positions."""
    out = []
    for _i, d in objs:
        if d.get("1") == "901" and d.get("141") == "1" and "51" in d:
            out.append((float(d.get("2", 0)), int(d["51"]),
                        float(d.get("143", 1))))
    return sorted(out)


class Renderer:
    def __init__(self, atlas, mapping, chans, triggers, locks=()):
        self.atlas = atlas
        self.mapping = mapping
        self.chans = chans
        self.triggers = triggers
        self.locks = locks
        self.sprite_cache = {}

    def eff_x(self, d, x, cam_x):
        """Apparent world x at camera cam_x for parallax-locked objects:
        authored + mod*(cam_x - last trigger x passed). Static otherwise."""
        if not self.locks:
            return x
        gs = d.get("57", "")
        if not gs:
            return x
        best = None
        for g in (int(v) for v in gs.split(".") if v):
            for tx, lg, mod in self.locks:
                if lg == g and tx <= cam_x and (best is None or tx >= best[0]):
                    best = (tx, mod)
        if best is None:
            return x
        return x + best[1] * (cam_x - best[0])

    def chan(self, cid):
        return self.chans.get(cid, WHITE) if cid else WHITE

    def layers_for(self, oid):
        """[(image, tint_kind 'c1'|'c2'|None, w_units, h_units)]"""
        if oid in self.sprite_cache:
            return self.sprite_cache[oid]
        layers = []
        frame_name = self.mapping.get(oid)
        img = self.atlas.frame(frame_name) if frame_name else None
        if img is not None:
            root = re.sub(r"_001\.png$", "", frame_name, flags=re.I)
            layers.append((img, "c1"))
            detail = self.atlas.frame(root + "_color_001.png")
            if detail is not None:
                layers.append((detail, "c2"))
            if oid in LIGHTSQUARE_IDS and len(layers) == 2:
                layers.reverse()  # coloured-square sets: fill under frame
            wu, hu = img.width / 4, img.height / 4
        elif oid in SHAPE_KIND:
            layers.append((shape_sprite(SHAPE_KIND[oid]), "c1"))
            wu = hu = 30.0
        else:
            wu = hu = 30.0
        result = (layers, wu, hu)
        self.sprite_cache[oid] = result
        return result

    def draw_object(self, canvas, d, x0, ytop, zoom, eff_x=None):
        oid = int(d.get("1", 0))
        if oid in TRIGGER_IDS or oid == 914:
            return
        x = eff_x if eff_x is not None else float(d.get("2", 0))
        y = float(d.get("3", 0))
        layers, wu, hu = self.layers_for(oid)
        if not layers:
            return
        sc = float(d.get("32", 1) or 1)
        sx = float(d.get("128", 1) or 1) * sc
        sy = float(d.get("129", 1) or 1) * sc
        rot = float(d.get("6", 0) or 0)
        fh, fv = d.get("4") == "1", d.get("5") == "1"
        c1id = int(d["21"]) if d.get("21", "").lstrip("-").isdigit() else 0
        c2id = int(d["22"]) if d.get("22", "").lstrip("-").isdigit() else 0
        cx = (x - x0) * zoom
        cy = (ytop - y) * zoom
        for img, tint_kind in layers:
            chan_id = c1id if tint_kind == "c1" else (c2id or c1id)
            cid = chan_id if chan_id else 1004
            ch = self.chan(cid)
            rgb = chan_rgb_at(self.chans, self.triggers, cid, x)
            sp = tint(img, rgb, ch["a"])
            dw = max(1, int(round(wu * (sx if tint_kind == "c1" else sx) * zoom)))
            dh = max(1, int(round(hu * sy * zoom)))
            if tint_kind == "c2":
                # detail frames share the base frame's canvas size in atlas
                dw = max(1, int(round(wu * sx * zoom)))
                dh = max(1, int(round(hu * sy * zoom)))
                sp = sp.resize((sp.width, sp.height), Image.LANCZOS)
                # detail canvas may differ in source size: scale to base display
                sp = sp.resize((dw, dh), Image.LANCZOS) if (sp.width, sp.height) != (dw, dh) else sp
            else:
                sp = sp.resize((dw, dh), Image.LANCZOS)
            if fh:
                sp = sp.transpose(Image.FLIP_LEFT_RIGHT)
            if fv:
                sp = sp.transpose(Image.FLIP_TOP_BOTTOM)
            if rot:
                sp = sp.rotate(-rot, expand=True, resample=Image.BICUBIC)
            bx, by = int(round(cx - sp.width / 2)), int(round(cy - sp.height / 2))
            if ch["add"]:
                region = canvas.crop((bx, by, bx + sp.width, by + sp.height))
                canvas.paste(ImageChops.add(region.convert("RGB"), sp.convert("RGB")).convert("RGBA"),
                             (bx, by), sp.split()[3])
            else:
                canvas.alpha_composite(sp, (bx, by))

    def render_crop(self, objs, x0, x1, ybot, ytop, zoom):
        W = int(round((x1 - x0) * zoom))
        H = int(round((ytop - ybot) * zoom))
        midx = (x0 + x1) / 2
        bg = chan_rgb_at(self.chans, self.triggers, 1000, midx)
        gr = chan_rgb_at(self.chans, self.triggers, 1001, midx)
        line_chan = 1009 if 1009 in self.chans else 1002
        line = chan_rgb_at(self.chans, self.triggers, line_chan, midx)
        canvas = Image.new("RGBA", (W, H), bg + (255,))
        gy = int(round((ytop - 0) * zoom))
        if 0 <= gy <= H:
            canvas.paste(Image.new("RGBA", (W, H - gy), gr + (255,)), (0, gy))
            dr = ImageDraw.Draw(canvas)
            dr.line([(0, gy), (W, gy)], fill=line + (255,), width=max(2, int(zoom)))
        sel = []
        cam_x = (x0 + x1) / 2
        for idx, d in objs:
            x, y = float(d.get("2", 0)), float(d.get("3", 0))
            oid = int(d.get("1", 0))
            if oid in TRIGGER_IDS or oid == 914:
                continue
            ex = self.eff_x(d, x, cam_x)
            # generous cull: sprite reach ~4 blocks at large scales
            if ex < x0 - 400 or ex > x1 + 400 or y < ybot - 400 or y > ytop + 400:
                continue
            zl = int(d.get("24", 0) or 0)
            zo = int(d.get("25", 0) or 0)
            sel.append((zl, zo, idx, d, ex))
        sel.sort(key=lambda t: (t[0], t[1], t[2]))
        for _zl, _zo, _i, d, ex in sel:
            self.draw_object(canvas, d, x0, ytop, zoom, eff_x=ex)
        return canvas.convert("RGB")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("level", nargs="?", default="level_string.txt")
    ap.add_argument("--sheets", default="/tmp/gdlvl.js/data/spritesheets")
    ap.add_argument("--cols", default="0-48")
    ap.add_argument("--zoom", type=float, default=1.4)
    ap.add_argument("--outdir", default="renders")
    ap.add_argument("--ybot", type=float, default=-90)
    ap.add_argument("--ytop", type=float, default=430)
    args = ap.parse_args()

    if not os.path.isdir(args.sheets):
        print(f"WARNING: sheets dir not found: {args.sheets} (shapes-only render)", file=sys.stderr)
    atlas = Atlas(args.sheets)
    print(f"atlas frames: {len(atlas.frames)}")
    mapping = load_mapping()
    chans, objs = parse_objects(read_level_string(args.level))
    triggers = colour_triggers(objs)
    r = Renderer(atlas, mapping, chans, triggers, locks=lock_triggers(objs))
    os.makedirs(args.outdir, exist_ok=True)
    for spec in args.cols.split(","):
        a, b = spec.split("-")
        ca, cb = int(a), int(b)
        x0, x1 = 15 + 30 * ca - 450, 15 + 30 * cb + 450
        # world x from col centres minus padding (cols are centres at 15+30n)
        x0u, x1u = 30 * ca, 30 * (cb + 1)
        img = r.render_crop(objs, x0u, x1u, args.ybot, args.ytop, args.zoom)
        out = os.path.join(args.outdir, f"crop_{ca}-{cb}.png")
        img.save(out)
        print("wrote", out, img.size)


if __name__ == "__main__":
    main()
