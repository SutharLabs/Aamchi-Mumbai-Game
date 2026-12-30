"""L2 facades and roofs (layer on top of the Ranwar greybox; see common.py for the layer rules).

What it does:
  * wall materials: a seeded palette per typology (Bandra pastels / weathered whites, saturated Ranwar cottages,
    grey concrete towers), plaster or weathered-paint texture x tint, planar UVs at 3 m per tile;
    gable roof slot -> terracotta clay tile variants, flat roof tops (slot 1, top faces only) -> stained concrete;
  * facade geometry built per footprint edge (outward normal from the ring, shared walls skipped), merged per
    material and per ~100 m culling tile into objects L2_<category>_t<ix>_<iz> in collection L2_Facades (glass, frames,
    sills/chajjas, frames and balconies (one off-white object), iron grilles and railings, rolling shutters, shop
    fascias, doors, painted wooden shutters; tiles with < 4 facade buildings join the nearest dense tile; object origin
    = tile centre). Each tile also gets one LOD1 card object L2_facades_t<ix>_<iz>_LOD1 (one textured quad per
    window/door/shop unit, one material) in L2_Facades_LOD1 with hide_render only: it stays out of renders and stats
    but is viewport-visible, so the use_visible GLB exports it as a node with extras lod=1, tile, lod0 (comma list of
    its LOD0 objects) and lod_switch_m=120; LOD0 objects carry lod=0, tile, lod1, lod_switch_m. Godot import: set
    visibility_range_end=120 on lod=0 nodes and visibility_range_begin=120 on lod=1 nodes; Unreal: an import script
    reads the same extras into an HLOD/LOD group;
  * entrances: one main entrance per painted building on the free (unshared) edge facing the nearest public road,
    else the longest free edge; one style per kind: shop_stair_door (shop-front rows, replaces the end shop unit),
    society_door (T4/T5: glazed double door, 2-3 steps, canopy), building_door (T1/T2/T3/T6-T8/T10: timber leaf,
    step, hood), landmark_door (T9: three steps, timber double door, surround, hood). Perimeter > 120 m adds a
    second entrance; a free wall within SIDE_GAP of another public road or lane (facing a different way) gets one
    side entrance of the same style, as Ranwar houses open onto their lanes. Landmark kit doorways (St Peter's, St Andrew's) are registered as they are; the St Peter's hall
    gets a landmark_door on its end face toward the church. Every entrance is registered with common.add_access
    (heading outward, Godot convention); info: entrances_by_kind, buildings_without_entrance (with reasons);
  * landmark kits / T9 / extras / shrines / compound walls recoloured to the photo-observed look; St Andrew's gate
    rebuilt in L2_Landmarks (arch, blank name board, saltire, jali band on the red walls; see st_andrews_gate);
    St Peter's hall: dark-green PLA plaster, and the hall's gable-end triangles (in the roof_metal kit) take the
    hall wall material (D11); Vaidya playground iron split by island height: rust fence, dark-iron gate frame (3-6 m),
    light-grey floodlight masts (> 6 m) (D13);
  * materials: <= 32 new (15 walls + shared trims; no per-kit duplicates) to stay inside the L2 budget share;
Never moves or deletes greybox geometry: only material slots, face material indices (flat roof tops, hall gables, Vaidya iron) and UVs change.
External sources: tex/plaster.jpg (+normal), weathered_paint.jpg (+normals), clay_tile.jpg, timber.jpg (CC0, see tex/SOURCES.md).
Own generated textures: tex/gen_L2_plaster_soft.png (plaster.jpg, contrast reduced), gen_L2_roof_concrete.png, gen_L2_shutter.png, gen_L2_fascia.png, gen_L2_lod1_atlas.png (seeded numpy).
"""
import math
import bpy
import common as C
from waroda_junction_wall_finishes import FINISHES as WARODA_WALL_FINISHES, relief_filenames

FLOOR = 3.05
SIDE_GAP = 5.0          # m from wall to road edge for a side entrance on a second street / lane
NEW_MATS = []

# ------------------------------------------------------------------ textures (own, seeded)
def _plaster_soft(np, n, r):
    """CC0 plaster.jpg with its stain contrast cut to a third (the raw scan reads as camouflage at 3 m), plus a faint
    large-scale wash so neighbouring tiles do not repeat visibly."""
    im = C.image("plaster.jpg"); w, h = im.size
    a = np.array(im.pixels[:], np.float32).reshape(h, w, 4)[::-1, :, :3]
    if (w, h) != (n, n): a = a[np.arange(n) * h // n][:, np.arange(n) * w // n]
    wash = 0.04 * (C.value_noise(np, n, r, 2, 3) - 0.5)
    out = 0.60 + 0.30 * a + wash[..., None]
    if im.users == 0: bpy.data.images.remove(im)
    return out

def _lod1_atlas(np, n, r):
    """LOD1 facade card atlas: left half a framed window (white frame, dark glass, mullion and transom),
    right half a shop unit (sign band over a part-rolled shutter and a dark opening)."""
    img = np.empty((n, n, 3), np.float32); h = n // 2; b = max(2, n // 24)
    yy = np.arange(n)[:, None] / n
    img[:, :h] = (0.93, 0.92, 0.88)
    glass = np.array((0.16, 0.20, 0.24)) + 0.10 * (1 - yy)[..., None] * np.array((0.6, 0.8, 1.0))
    img[b:n - b, b:h - b] = glass[b:n - b]
    img[:, h // 2 - b // 2:h // 2 + b // 2 + 1] = (0.93, 0.92, 0.88); t0 = int(n * 0.28); img[t0:t0 + b, :h] = (0.93, 0.92, 0.88)
    s = img[:, h:]
    s[:] = (0.10, 0.10, 0.11)                                          # opening (image row 0 = texture top)
    s[:int(n * 0.22)] = (0.78, 0.30, 0.18); s[int(n * 0.07):int(n * 0.15), b * 2:h - b * 2] = (0.97, 0.95, 0.90)
    slats = 0.72 + 0.10 * np.sin(np.arange(n) * 1.3)[:, None]
    s[int(n * 0.22):int(n * 0.55)] = np.repeat(slats[int(n * 0.22):int(n * 0.55)], h, 1)[..., None] * np.array((1.0, 1.0, 1.02))
    return img

def _roof_concrete(np, n, r):
    base = 0.60 + 0.10 * (C.value_noise(np, n, r, 4, 5) - 0.5)
    blot = C.value_noise(np, n, r, 6, 4)
    stain = np.clip((blot - 0.55) * 3.0, 0, 1) ** 1.5           # monsoon algae / soot patches
    grain = 0.05 * (r.random((n, n)) - 0.5)
    v = base * (1 - 0.35 * stain) + grain
    return np.stack([v * 1.02, v * 1.0, v * 0.96], -1)

def _shutter(np, n, r):
    y = np.arange(n)[:, None] / n * 12.0                         # 12 slats per tile (tile = 1 m)
    f = y - np.floor(y)
    prof = 0.72 + 0.16 * np.sin(f * math.pi) - 0.30 * (f > 0.9)
    dirt = 0.12 * C.value_noise(np, n, r, 4, 3)
    v = np.broadcast_to(prof, (n, n)) - dirt + 0.03 * (r.random((n, n)) - 0.5)
    return np.stack([v, v * 0.99, v * 0.97], -1)

def _fascia(np, n, r):
    """8 sign boards side by side (u = column); abstract lettering, no real text. Column texels are stretched to
    a ~4 x 0.65 m board, so 'glyphs' are drawn tall and narrow."""
    cols = [(0.80, 0.12, 0.10), (0.10, 0.28, 0.62), (0.98, 0.78, 0.12), (0.10, 0.48, 0.26),
            (0.95, 0.95, 0.92), (0.92, 0.45, 0.10), (0.55, 0.10, 0.30), (0.12, 0.55, 0.62)]
    img = np.zeros((n, n, 3), np.float32); w = n // 8
    for k, c in enumerate(cols):
        img[:, k * w:(k + 1) * w] = c
        ink = (0.08, 0.08, 0.08) if sum(c) > 2.0 else (0.97, 0.96, 0.90)
        img[:int(n * 0.06), k * w:(k + 1) * w] = ink; img[-int(n * 0.06):, k * w:(k + 1) * w] = ink
        x = k * w + 6
        while x < (k + 1) * w - 7:
            gw = int(r.integers(2, 5)); y0 = int(n * r.uniform(0.25, 0.33)); y1 = int(n * r.uniform(0.67, 0.75))
            img[y0:y1, x:x + gw] = ink; x += gw + int(r.integers(1, 4))
            if r.random() < 0.15: x += 4
    return img * (0.92 + 0.08 * C.value_noise(np, n, r, 8, 3))[..., None]

# ------------------------------------------------------------------ materials
def M(name, color=(0.5, 0.5, 0.5), *a, **k):
    finish = WARODA_WALL_FINISHES.get("mat_L2_" + name)
    if finish is not None:
        texture, tint = finish
        color = tuple(channel ** (1.0 / 2.2) for channel in tint)
        k["tex"] = texture
        k["normal"], k["roughness_texture"] = relief_filenames(texture)
        k["normal_strength"] = 1.0
    m = C.pbr("L2_" + name, color, *a, **k)
    if m not in NEW_MATS: NEW_MATS.append(m)
    return m

PLA = dict(tex="gen_L2_plaster_soft.png", normal="plaster_normal.png", normal_strength=0.35)
WEA = dict(tex="weathered_paint.jpg", normal="weathered_paint_normal.png", normal_strength=0.6)
WALLS = {   # sRGB tints (the textures average ~0.87)
    "cream": ((1.0, 0.93, 0.78), PLA), "pale_yellow": ((1.0, 0.91, 0.62), WEA), "sky_blue": ((0.70, 0.85, 0.98), WEA),
    "pink": ((1.0, 0.80, 0.80), PLA), "mint": ((0.74, 0.93, 0.80), WEA), "ochre": ((0.95, 0.74, 0.44), WEA),
    "off_white": ((0.98, 0.97, 0.93), PLA), "peach": ((1.0, 0.82, 0.66), PLA), "weathered_white": ((0.90, 0.88, 0.82), WEA),
    "grey_concrete": ((0.74, 0.74, 0.73), PLA), "warm_grey": ((0.84, 0.80, 0.73), PLA),
    "cobalt": ((0.38, 0.58, 0.88), WEA), "turquoise": ((0.42, 0.80, 0.77), WEA), "lemon": ((1.0, 0.86, 0.32), WEA),
    "leaf_green": ((0.56, 0.79, 0.46), WEA),
}
PALETTE = {
    "T1": ["cobalt", "turquoise", "lemon", "pink", "leaf_green", "sky_blue", "off_white", "pale_yellow"],
    "T2": ["pale_yellow", "sky_blue", "pink", "mint", "ochre", "cream", "peach", "weathered_white", "turquoise", "lemon", "leaf_green"],
    "T3": ["cream", "off_white", "pale_yellow", "peach", "mint", "sky_blue", "weathered_white", "pink"],
    "T4": ["cream", "off_white", "pale_yellow", "peach", "pink", "sky_blue", "weathered_white", "warm_grey", "mint", "ochre"],
    "T5": ["grey_concrete", "off_white", "warm_grey", "cream"],
    "T6": ["ochre", "pale_yellow", "sky_blue", "cream", "weathered_white", "peach", "mint"],
    "T7": ["grey_concrete", "weathered_white", "sky_blue", "ochre"],
    "T8": ["grey_concrete", "sky_blue", "weathered_white"],
    "T9": ["off_white", "cream"],
    "T10": ["grey_concrete"],
}
T9_NAMED = {"Stanislaus": "pale_yellow", "mosque": "off_white", "Grotto": "off_white", "Adani": "grey_concrete",
            "International": "cream", "convent": "cream"}

def wall(name):
    c, k = WALLS[name]; return M("wall_" + name, c, 0.88, **k)

def mats():
    """Budget: <= 32 new materials, so window frames share the off-white balcony plaster (one bucket per tile) and the
    roof clay has a single tint."""
    m = {"glass": M("glass", (0.16, 0.20, 0.24), 0.12),
         "concrete": M("concrete_light", (0.84, 0.83, 0.80), 0.85, **PLA),
         "iron": M("iron", (0.09, 0.13, 0.10), 0.5, metal=0.6),
         "shutter": M("shutter_metal", (0.92, 0.93, 0.95), 0.45, metal=0.5, tex="gen_L2_shutter.png"),
         "fascia": M("shop_fascia", (1.0, 1.0, 1.0), 0.6, tex="gen_L2_fascia.png"),
         "door": M("door_timber", (1.0, 0.92, 0.85), 0.7, tex="timber.jpg"),
         "wood": M("shutter_wood_green", (0.36, 0.62, 0.46), 0.75, **WEA),
         "balcony": wall("off_white"),
         "roof_flat": M("roof_concrete", (1.0, 1.0, 1.0), 0.9, tex="gen_L2_roof_concrete.png", bump_noise=40.0),
         "clay": [M("roof_clay", (0.98, 0.76, 0.64), 0.75, tex="clay_tile.jpg")]}
    m["frame"] = m["balcony"]
    return m

# ------------------------------------------------------------------ geometry buckets (merged per material)
def _planar(pts, n, size):
    if abs(n[2]) > 0.9: r, s = (1.0, 0.0, 0.0), (0.0, 1.0, 0.0)
    else:
        L = math.hypot(n[0], n[1]); r = (n[1] / L, -n[0] / L, 0.0)
        s = (r[1] * n[2] - r[2] * n[1], r[2] * n[0] - r[0] * n[2], r[0] * n[1] - r[1] * n[0])
    return [((p[0] * r[0] + p[1] * r[1] + p[2] * r[2]) / size, (p[0] * s[0] + p[1] * s[1] + p[2] * s[2]) / size) for p in pts]

class Bucket:
    def __init__(s, name, mat, uv=3.0):
        s.name, s.mat, s.uv = name, mat, uv; s.v = []; s.f = []; s.l = []
    def face(s, pts, n, uv=None):
        a, b, c = pts[0], pts[1], pts[2]
        ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]; vx, vy, vz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
        if (uy * vz - uz * vy) * n[0] + (uz * vx - ux * vz) * n[1] + (ux * vy - uy * vx) * n[2] < 0:
            pts = pts[::-1]; uv = uv[::-1] if uv else None
        i = len(s.v); s.v.extend(pts); s.f.append(tuple(range(i, i + len(pts)))); s.l.extend(uv or _planar(pts, n, s.uv))
    def build(s, col, origin=None):
        if not s.f: return None
        v = s.v if origin is None else [(p[0] - origin[0], p[1] - origin[1], p[2] - origin[2]) for p in s.v]
        me = bpy.data.meshes.new("L2_" + s.name); me.from_pydata(v, [], s.f)
        uvl = me.uv_layers.new(name="UVMap"); uvl.data.foreach_set("uv", [c for p in s.l for c in p])
        me.materials.append(s.mat); me.validate(); me.update()
        o = bpy.data.objects.new("L2_" + s.name, me); col.objects.link(o)
        if origin is not None: o.location = origin
        return o

class Frame:
    """Local frame on a footprint edge: a = along the edge from its start, y = up, d = outward."""
    def __init__(s, o, t, n):
        s.o, s.t, s.n = o, t, n
        s.tb = (t[0], -t[1], 0.0); s.nb = (n[0], -n[1], 0.0)
    def p(s, a, y, d):
        x = s.o[0] + s.t[0] * a + s.n[0] * d; z = s.o[1] + s.t[1] * a + s.n[1] * d
        return (x, -z, y)
    def box(s, bk, a0, a1, y0, y1, d0, d1, faces="FLRTB", uv_front=None):
        p = s.p; nb, tb = s.nb, s.tb
        if "F" in faces: bk.face([p(a0, y0, d1), p(a1, y0, d1), p(a1, y1, d1), p(a0, y1, d1)], nb, uv_front)
        if "K" in faces: bk.face([p(a0, y0, d0), p(a1, y0, d0), p(a1, y1, d0), p(a0, y1, d0)], (-nb[0], -nb[1], 0.0))
        if "L" in faces: bk.face([p(a0, y0, d0), p(a0, y0, d1), p(a0, y1, d1), p(a0, y1, d0)], (-tb[0], -tb[1], 0.0))
        if "R" in faces: bk.face([p(a1, y0, d0), p(a1, y0, d1), p(a1, y1, d1), p(a1, y1, d0)], tb)
        if "T" in faces: bk.face([p(a0, y1, d0), p(a1, y1, d0), p(a1, y1, d1), p(a0, y1, d1)], (0.0, 0.0, 1.0))
        if "B" in faces: bk.face([p(a0, y0, d0), p(a1, y0, d0), p(a1, y0, d1), p(a0, y0, d1)], (0.0, 0.0, -1.0))
    def quad(s, bk, a0, a1, y0, y1, d, uv=None):
        p = s.p; bk.face([p(a0, y0, d), p(a1, y0, d), p(a1, y1, d), p(a0, y1, d)], s.nb, uv)
    def prism(s, bk, poly, d0, d1, skip=()):
        """Convex polygon [(a, y), ...] extruded from d0 to d1; side faces face away from the polygon centre."""
        p = s.p; sg = 1.0 if d1 >= d0 else -1.0; nb = (s.nb[0] * sg, s.nb[1] * sg, 0.0)
        ca = sum(q[0] for q in poly) / len(poly); cy = sum(q[1] for q in poly) / len(poly)
        bk.face([p(a, y, d1) for a, y in poly], nb); bk.face([p(a, y, d0) for a, y in poly], (-nb[0], -nb[1], 0.0))
        for k in range(len(poly)):
            if k in skip: continue
            (a0, y0), (a1, y1) = poly[k], poly[(k + 1) % len(poly)]
            ea, ey = (a0 + a1) / 2 - ca, (y0 + y1) / 2 - cy
            na, ny = y1 - y0, -(a1 - a0)
            if na * ea + ny * ey < 0: na, ny = -na, -ny
            ln = math.hypot(na, ny) or 1.0; na, ny = na / ln, ny / ln
            bk.face([p(a0, y0, d0), p(a1, y1, d0), p(a1, y1, d1), p(a0, y0, d1)],
                    (s.tb[0] * na, s.tb[1] * na, ny))

def clip_rect(poly, a0, a1, y0, y1):
    """Sutherland-Hodgman clip of a convex polygon to an axis-aligned rectangle in (a, y)."""
    for ax, lim, keep in ((0, a0, 1), (0, a1, -1), (1, y0, 1), (1, y1, -1)):
        out = []
        for k in range(len(poly)):
            P, Q = poly[k], poly[(k + 1) % len(poly)]
            pin, qin = (P[ax] - lim) * keep >= 0, (Q[ax] - lim) * keep >= 0
            if pin: out.append(P)
            if pin != qin:
                f = (lim - P[ax]) / (Q[ax] - P[ax]); out.append((P[0] + (Q[0] - P[0]) * f, P[1] + (Q[1] - P[1]) * f))
        poly = out
        if len(poly) < 3: return []
    return poly

# ------------------------------------------------------------------ spatial helpers
class Grid:
    def __init__(s, cell=20.0): s.c = cell; s.d = {}
    def add(s, item, x0, z0, x1, z1):
        c = s.c
        for i in range(int(math.floor(x0 / c)), int(math.floor(x1 / c)) + 1):
            for j in range(int(math.floor(z0 / c)), int(math.floor(z1 / c)) + 1): s.d.setdefault((i, j), []).append(item)
    def near(s, x, z, r=0.0):
        c = s.c; out = []
        for i in range(int(math.floor((x - r) / c)), int(math.floor((x + r) / c)) + 1):
            for j in range(int(math.floor((z - r) / c)), int(math.floor((z + r) / c)) + 1): out.extend(s.d.get((i, j), ()))
        return out

def ring_of(b):
    fp = [tuple(p) for p in b["fp"]]
    return fp[:-1] if len(fp) > 3 and fp[0] == fp[-1] else fp

def area(r):
    return 0.5 * sum(r[i][0] * r[(i + 1) % len(r)][1] - r[(i + 1) % len(r)][0] * r[i][1] for i in range(len(r)))

def seg_dist(px, pz, ax, az, bx, bz):
    dx, dz = bx - ax, bz - az; L2 = dx * dx + dz * dz
    t = 0.0 if L2 < 1e-9 else max(0.0, min(1.0, ((px - ax) * dx + (pz - az) * dz) / L2))
    qx, qz = ax + t * dx, az + t * dz
    return math.hypot(px - qx, pz - qz), qx, qz

# ------------------------------------------------------------------ type recipes
#           bay   win w  win h  sill  chajja grille  sill_box
SPEC = {"T1": (2.8, 0.85, 1.15, 0.95, False, 0.5, True),
        "T2": (2.6, 1.00, 1.20, 0.85, True, 1.0, True),
        "T3": (3.0, 1.10, 1.35, 0.85, True, 0.5, True),
        "T4": (3.0, 1.30, 1.30, 0.85, True, 0.25, False),
        "T5": (3.2, 1.50, 1.45, 0.80, True, 0.0, False),
        "T6": (3.0, 1.15, 1.25, 0.85, True, 0.6, True),
        "T7": (2.4, 0.75, 0.90, 1.00, False, 1.0, True),
        "T9": (3.6, 1.20, 2.10, 0.90, True, 0.0, True)}

def apply(ctx):
    S = C.S
    gen = {"plaster": C.gen_texture("gen_L2_plaster_soft.png", 512, _plaster_soft),
           "roof": C.gen_texture("gen_L2_roof_concrete.png", 1024, _roof_concrete),
           "shutter": C.gen_texture("gen_L2_shutter.png", 256, _shutter),
           "fascia": C.gen_texture("gen_L2_fascia.png", 512, _fascia),
           "lod1": C.gen_texture("gen_L2_lod1_atlas.png", 128, _lod1_atlas)}
    m = mats()
    m["lod1"] = M("facade_lod1_card", (1.0, 1.0, 1.0), 0.6, tex="gen_L2_lod1_atlas.png")
    col = C.coll("L2_Facades"); col_lod = C.coll("L2_Facades_LOD1")
    CATS = {"glass": ("window_glass", m["glass"]), "frame": ("frames_and_balconies", m["frame"], 3.0),
            "chajja": ("sills_and_chajjas", m["concrete"], 3.0),
            "iron": ("grilles_and_railings", m["iron"]), "shutter": ("rolling_shutters", m["shutter"], 1.0),
            "fascia": ("shop_fascias", m["fascia"]), "door": ("doors", m["door"], 2.0),
            "wood": ("wooden_shutters", m["wood"], 2.0)}
    tiles = {}
    def tile_bk(tk):
        if tk not in tiles:
            sfx = "t%d_%d" % tk
            d = {k: Bucket("%s_%s" % (v[0], sfx), *v[1:]) for k, v in CATS.items()}
            d["balc"] = d["frame"]                   # same off-white plaster: one object, one draw
            d["lod"] = Bucket("facades_%s_LOD1" % sfx, m["lod1"]); tiles[tk] = d
        return tiles[tk]
    info = {"buildings_painted": 0, "flat_roofs": 0, "gable_roofs": 0, "windows": 0, "balconies": 0, "shop_units": 0,
            "doors": 0, "edges_skipped_shared": 0, "kits_recoloured": 0}
    ent = {"by_kind": {}, "without": [], "second": 0, "side": 0, "fallback_longest": 0, "partly_shared_edge": 0}

    # ---------------- neighbours and roads
    B = S["buildings"]; rings = [ring_of(b) for b in B]; bg = Grid(20.0)
    for i, r in enumerate(rings):
        xs = [p[0] for p in r]; zs = [p[1] for p in r]; bg.add(i, min(xs), min(zs), max(xs), max(zs))
    def blocked(x, z, me):
        return any(j != me and C.inside((x, z), rings[j]) for j in set(bg.near(x, z)))
    rg = Grid(25.0); segs = []
    for l in S["road_lines"]:
        for a, b_ in zip(l["xz"], l["xz"][1:]):
            k = len(segs); segs.append((a[0], a[1], b_[0], b_[1], l["hw"], l.get("w", 5.0)))
            rg.add(k, min(a[0], b_[0]) - 12, min(a[1], b_[1]) - 12, max(a[0], b_[0]) + 12, max(a[1], b_[1]) + 12)
    def road_near(x, z, nx, nz, kinds=None, gap=6.0):
        """Smallest gap (edge to road edge) to a road in front of the wall, else None."""
        best = None
        for k in set(rg.near(x, z)):
            ax, az, bx, bz, hw, w = segs[k]
            if kinds and hw not in kinds: continue
            d, qx, qz = seg_dist(x, z, ax, az, bx, bz)
            if d < 0.3 or ((qx - x) * nx + (qz - z) * nz) / d < 0.45: continue
            g = d - w / 2
            if g <= gap and (best is None or g < best): best = g
        return best

    by_way = {o.get("osm_way"): o for o in bpy.data.objects if o.get("osm_way") is not None}
    # ---------------- ~100 m culling tiles by footprint centroid; tiles with < 4 facade buildings join the nearest dense tile
    TILE = 100.0
    def has_facade(b):
        return by_way.get(b["way"]) is not None and b["type"] in SPEC and "Grotto" not in b["name"] and "Adani" not in b["name"]
    raw = {}
    for i, b in enumerate(B):
        cx = sum(p[0] for p in rings[i]) / len(rings[i]); cz = sum(p[1] for p in rings[i]) / len(rings[i])
        raw[i] = (int(math.floor(cx / TILE)), int(math.floor(cz / TILE)))
    cnt = {}
    for i, b in enumerate(B):
        if has_facade(b): cnt[raw[i]] = cnt.get(raw[i], 0) + 1
    dense = sorted(k for k, v in cnt.items() if v >= 4)
    host = {k: (k if k in dense else min(dense, key=lambda d: ((d[0] - k[0]) ** 2 + (d[1] - k[1]) ** 2, d))) for k in cnt}
    def road_front(x, z, nx, nz, maxd=80.0):
        """Gap from a wall point to the nearest public road (any OSM highway line) in front of it, else None."""
        best = None
        for k in set(rg.near(x, z, maxd)):
            ax, az, bx, bz, hw, w = segs[k]
            d, qx, qz = seg_dist(x, z, ax, az, bx, bz)
            if d < 0.3 or ((qx - x) * nx + (qz - z) * nz) / d < 0.3: continue
            g = max(0.0, d - w / 2)
            if g <= maxd and (best is None or g < best): best = g
        return best
    def host_of(k):
        return host.get(k) or min(dense, key=lambda d: ((d[0] - k[0]) ** 2 + (d[1] - k[1]) ** 2, d))
    def register(F, c, kind, owner, width, **extra):
        x, z = _wpt(F, c, 0.0)
        C.add_access(x, z, math.degrees(math.atan2(-F.n[0], -F.n[1])), width, kind, owner=owner, layer=2, **extra)
        ent["by_kind"][kind] = ent["by_kind"].get(kind, 0) + 1

    for i, b in enumerate(B):
        o = by_way.get(b["way"])
        if o is None: continue                      # replaced by a landmark kit (its doorway is registered below)
        t = b["type"]; R = C.rng("L2_%s" % b["way"])
        # ---------------- materials on the greybox prism
        wname = next((v for k, v in T9_NAMED.items() if t == "T9" and k.lower() in b["name"].lower()), None) or R.choice(PALETTE[t])
        C.set_material(o, wall(wname), 0)
        if b["roof"] == "gable":
            C.set_material(o, R.choice(m["clay"]), 1); info["gable_roofs"] += 1
        else:
            C.set_material(o, m["roof_flat"], 1); info["flat_roofs"] += 1
            for f in o.data.polygons:
                if f.normal.z > 0.7: f.material_index = 1
        planar_uv(o, {0: 3.0, 1: 2.5 if b["roof"] == "gable" else 10.0})
        info["buildings_painted"] += 1
        fac = has_facade(b)
        bk = tile_bk(host_of(raw[i]))

        # ---------------- edges (shared walls skipped)
        bay, ww, wh, sill, chajja, grille_p, sill_box = SPEC.get(t, (3.0, 1.0, 1.2, 0.9, False, 0.0, False))
        r = rings[i]; sg = 1.0 if area(r) > 0 else -1.0
        h = b["h"]; par = b["parapet"] if b["roof"] == "flat" else 0.0
        if t == "T9": floors = max(1, round(h / 4.0)); fh = (h - par * 0.6) / floors
        elif t in ("T1", "T8"): floors = 1; fh = h
        else: floors = max(1, round(h / FLOOR)); fh = min(3.2, (h - par * 0.6) / floors)
        if fac:
            grilles = R.random() < grille_p
            balc_k = R.choice((2, 3)) if t in ("T4", "T5") else (3 if t == "T3" and R.random() < 0.4 else 0)
            balc_solid = R.random() < 0.6
        edges, part = [], []
        for k in range(len(r)):
            (ax, az), (bx, bz) = r[k], r[(k + 1) % len(r)]
            dx, dz = bx - ax, bz - az; L = math.hypot(dx, dz)
            if L < 1.8: continue
            tx, tz = dx / L, dz / L; nx, nz = sg * tz, -sg * tx
            mx, mz = (ax + bx) / 2, (az + bz) / 2
            if C.inside((mx + nx * 0.05, mz + nz * 0.05), r): nx, nz = -nx, -nz
            nblk = sum(blocked(ax + dx * f + nx * 0.8, az + dz * f + nz * 0.8, i) for f in (0.2, 0.5, 0.8))
            e = {"k": k, "a0": (ax, az), "t": (tx, tz), "n": (nx, nz), "L": L, "shop": False, "facade": False,
                 "road": road_front(mx, mz, nx, nz)}
            if nblk >= 2:
                if L >= 2.5: info["edges_skipped_shared"] += 1
                if nblk == 2: part.append(e)
                continue
            if fac and L >= 2.5:
                e["facade"] = True
                shop_g = road_near(mx, mz, nx, nz, ("secondary", "tertiary"), 6.0)
                any_g = road_near(mx, mz, nx, nz, None, 12.0)
                shop = t in ("T2", "T4", "T5", "T6") and shop_g is not None and floors >= 2 and L >= 3.5
                if t == "T6" and any_g is not None and any_g < 6.0 and floors >= 2 and L >= 3.5: shop = True
                if t == "T2" and not shop and any_g is not None and any_g < 4.0 and floors >= 2 and L >= 3.5 and R.random() < 0.2: shop = True
                e["shop"] = shop
            edges.append(e)

        # ---------------- entrances: one style per kind, on the free edge facing the nearest public road
        shopfront = any(e["shop"] for e in edges)
        kind = ("landmark_door" if t == "T9" else "shop_stair_door" if shopfront else
                "society_door" if t in ("T4", "T5") else "building_door")
        half = DOOR_HALF[kind]
        cands = edges if edges else part
        if not edges and part: ent["partly_shared_edge"] += 1
        def fits(e, c):
            return min(c, e["L"] - c) >= half + 0.1 and not blocked(*_wpt(_frame(e), c, 0.7), i) and not blocked(*_wpt(_frame(e), c, 2.0), i)
        def door_pos(e, avoid=None):
            """Shop rows: the end unit (far end first). Else the bay centre nearest the middle of the edge."""
            if e["shop"]:
                for end in (1, 0):
                    if avoid is not None and avoid == end: continue
                    c = shop_layout(e["L"], (end,))[1][end]
                    if fits(e, c): return c, end
                return None, None
            cs, pitch = bay_centres(e["L"], bay)
            for j in sorted(range(len(cs)), key=lambda j: (abs(cs[j] - e["L"] / 2), j)):
                if avoid is not None and abs(cs[j] - avoid) < max(pitch, 2 * half + 0.6): continue
                if fits(e, cs[j]): return cs[j], None
            return None, None
        rank = sorted(cands, key=lambda e: ((0 if e["shop"] else 1) if shopfront else 0,
                                            e["road"] if e["road"] is not None else 999.0, -e["L"], e["k"]))
        if cands and all(e["road"] is None for e in cands):
            rank = sorted(cands, key=lambda e: (-e["L"], e["k"])); ent["fallback_longest"] += 1
        plan = []
        for e in rank:
            c, end = door_pos(e)
            if c is not None: plan.append({"e": e, "c": c, "end": end}); break
        perim = sum(math.hypot(r[(k + 1) % len(r)][0] - r[k][0], r[(k + 1) % len(r)][1] - r[k][1]) for k in range(len(r)))
        if plan and perim > 120.0:
            first = plan[0]["e"]
            for e in [e for e in rank if e is not first] + [first]:
                c, end = door_pos(e, (plan[0]["end"] if e["shop"] else plan[0]["c"]) if e is first else None)
                if c is not None: plan.append({"e": e, "c": c, "end": end}); ent["second"] += 1; break
        if plan and t != "T9":              # a free wall standing right on a second public road / lane gets a side door too
            for e in sorted(cands, key=lambda e: (e["road"] if e["road"] is not None else 999.0, -e["L"], e["k"])):
                if e["road"] is None or e["road"] > SIDE_GAP: break
                if any(e["n"][0] * p["e"]["n"][0] + e["n"][1] * p["e"]["n"][1] > 0.5 for p in plan): continue
                c, end = door_pos(e)
                if c is not None: plan.append({"e": e, "c": c, "end": end, "side": True}); ent["side"] += 1; break
        if "Grotto" in b["name"]:
            plan = []; ent["without"].append({"way": b["way"], "type": t, "name": b["name"],
                                              "reason": "open-air shrine (Marian grotto): no door by rule"})
        elif not plan:
            enc = next((B[j]["way"] for j in sorted(set(bg.near(r[0][0], r[0][1]))) if j != i and all(C.inside(q, rings[j]) for q in r)), None)
            ent["without"].append({"way": b["way"], "type": t, "name": b["name"], "reason":
                                   "footprint lies inside way %s (OSM overlap, hidden in its volume)" % enc if enc else
                                   "no free edge long enough for a %s" % kind if cands else "every edge is shared"})
        door_at = {}
        for p in plan: door_at.setdefault(p["e"]["k"], []).append(p)

        # ---------------- facade per edge
        for e in edges:
            if not e["facade"]: continue
            k, L, shop = e["k"], e["L"], e["shop"]; F = _frame(e)
            cs, pitch = bay_centres(L, bay)
            w = min(ww, pitch - 0.45)
            if w < 0.5: continue
            dcs = [p["c"] for p in door_at.get(k, ())]
            if shop:
                ends = tuple(p["end"] for p in door_at.get(k, ()) if p["end"] is not None)
                info["shop_units"] += shop_front(F, bk, L, fh, R, ends)
            for fl in range(floors):
                fy = fl * fh
                if fl == 0 and shop: continue
                for j, c in enumerate(cs):
                    if blocked(*_wpt(F, c, 0.7), i): continue
                    if fl == 0 and any(abs(c - dc) < pitch * 0.5 + half for dc in dcs): continue
                    is_balc = balc_k and fl >= 1 and j % balc_k == 1 and pitch >= 2.4
                    if is_balc:
                        balcony(F, bk, c, min(pitch - 0.2, 3.2), fy, fh, balc_solid, fl == floors - 1); info["balconies"] += 1
                        window(F, bk, c, min(w + 0.3, pitch - 0.5), fy + 0.05, min(2.2, fh - 0.55), False, False, False, False, t)
                    else:
                        window(F, bk, c, w, fy + sill, min(wh, fh - sill - 0.35), chajja, grilles or (fl == 0 and t in ("T3", "T4")),
                               sill_box, t == "T1" or (t == "T3" and grille_p and R.random() < 0.3), t)
                    info["windows"] += 1
        for n_, p in enumerate(plan):
            e = p["e"]; F = _frame(e)
            balc_above = fac and balc_k and floors > 1 and any(abs(p["c"] - c) < 0.3 and j % balc_k == 1 for j, c in enumerate(bay_centres(e["L"], bay)[0]))
            DOORS[kind](F, bk, p["c"], h, canopy=not balc_above, steps=3 if t == "T5" else 2)
            info["doors"] += 1
            register(F, p["c"], kind, b["way"], DOOR_W[kind], entrance="main" if n_ == 0 else "side" if p.get("side") else "second")
    # ---------------- landmark entrances: kit doorways are registered as they are; the St Peter's hall gets a door
    groups = C.K["groups"]; groups = groups if isinstance(groups, list) else [dict(g, name=k) for k, g in groups.items()]
    KIT_OWNER = {"st_peters_church": 511064344}
    for g in groups:
        if bpy.data.objects.get("kit_%s_dark" % g["name"]) is None: continue
        body = [p for p in g["prims"] if p.get("p") == "box" and p.get("y0", 1) == 0 and "dark" not in p.get("m", "")]
        for p in g["prims"]:
            if p.get("p") != "box" or p.get("y0") != 0 or "dark" not in p.get("m", "") or p["w"] > 0.3 or p["d"] < 1.8: continue
            gx = sum(q["c"][0] for q in body) / len(body); gz = sum(q["c"][1] for q in body) / len(body)
            u = p["u"]; sg = 1.0 if (p["c"][0] - gx) * u[0] + (p["c"][1] - gz) * u[1] > 0 else -1.0
            nx, nz = u[0] * sg, u[1] * sg; x, z = p["c"][0] + nx * p["w"] / 2, p["c"][1] + nz * p["w"] / 2
            C.add_access(x, z, math.degrees(math.atan2(-nx, -nz)), p["d"], "landmark_door",
                         owner=KIT_OWNER.get(g["name"], "kit_" + g["name"]), layer=2, entrance="main", source="kit")
            ent["by_kind"]["landmark_door"] = ent["by_kind"].get("landmark_door", 0) + 1; ent["kit_doorways"] = ent.get("kit_doorways", 0) + 1
    hall = next((g for g in groups if g["name"] == "st_peters_hall"), None)
    if hall is not None and bpy.data.objects.get("kit_st_peters_hall_hall") is not None:
        p = hall["prims"][0]; u = p["u"]; v = (-u[1], u[0]); n = (-u[0], -u[1])           # end face toward the church
        fc = (p["c"][0] - u[0] * p["w"] / 2, p["c"][1] - u[1] * p["w"] / 2)
        F = Frame((fc[0] - v[0] * p["d"] / 2, fc[1] - v[1] * p["d"] / 2), v, n)
        hbk = tile_bk(host_of((int(math.floor(fc[0] / TILE)), int(math.floor(fc[1] / TILE)))))
        landmark_door(F, hbk, p["d"] / 2, p["y1"]); info["doors"] += 1
        register(F, p["d"] / 2, "landmark_door", "kit_st_peters_hall", DOOR_W["landmark_door"], entrance="main", source="L2")
    built, lods, tile_tris, lod_tris, cat_tris = [], [], [], [], {}
    for tk in sorted(tiles):
        d = tiles[tk]; org = (tk[0] * TILE + TILE / 2, -(tk[1] * TILE + TILE / 2), 0.0)
        objs0 = [o for o in (d[k].build(col, org) for k in CATS) if o]
        lo = d["lod"].build(col_lod, org)
        for o in objs0:
            o["lod"] = 0; o["tile"] = list(tk); o["lod_switch_m"] = 120.0
            if lo: o["lod1"] = lo.name
            cat = o.name[3:o.name.rindex("_t")]; cat_tris[cat] = cat_tris.get(cat, 0) + C.tri_count(o)
        if lo:
            lo["lod"] = 1; lo["tile"] = list(tk); lo["lod0"] = ",".join(o.name for o in objs0); lo["lod_switch_m"] = 120.0
            lo.hide_render = True                # out of renders and stats; viewport-visible so the use_visible GLB carries it
            lods.append(lo); lod_tris.append(C.tri_count(lo))
        built += objs0; tile_tris.append(sum(C.tri_count(o) for o in objs0))

    # ---------------- landmarks, kits, extras, shrines, compound walls
    kit_map = {"st_peters_church_cream": wall("cream"), "st_peters_church_trim": m["frame"],
               "st_peters_church_dome": M("dome_grey_blue", (0.52, 0.60, 0.68), 0.45, metal=0.3),
               "st_peters_church_roof": m["concrete"],
               "st_peters_church_dark": m["glass"], "st_peters_church_iron": m["iron"],
               "st_peters_hall_hall": M("hall_green", (0.11, 0.25, 0.16), 0.85, **PLA),
               "st_peters_hall_trim": wall("cream"), "st_peters_hall_dark": m["glass"],
               "st_peters_hall_roof_metal": M("roof_corrugated_brown", (0.68, 0.47, 0.35), 0.6, metal=0.3, tex="gen_L2_shutter.png"),
               "st_peters_frontage_trim": wall("cream"), "st_peters_frontage_iron": m["iron"],
               "st_andrews_church_white": wall("off_white"), "st_andrews_church_trim": m["frame"],
               "st_andrews_church_roof": m["clay"][0], "st_andrews_church_dark": m["glass"], "st_andrews_church_iron": m["iron"],
               "st_andrews_gate_and_wall_white": wall("off_white"), "st_andrews_gate_and_wall_iron": m["iron"],
               "st_andrews_gate_and_wall_redwall": M("brick_red", (0.72, 0.32, 0.26), 0.85, **PLA),
               "vaidya_ground_wall": wall("warm_grey"),
               "vaidya_ground_iron": M("iron_rust", (0.40, 0.22, 0.13), 0.7, metal=0.3),
               "vaidya_ground_red": M("red_paint", (0.80, 0.16, 0.13), 0.55),
               "vaidya_ground_hedge": M("hedge", (0.22, 0.40, 0.16), 0.9, bump_noise=25.0)}
    for k, mt in kit_map.items():
        o = bpy.data.objects.get("kit_" + k)
        if o is None: continue
        C.set_material(o, mt, 0); planar_uv(o, {0: 2.5 if "roof" in k else 3.0}); info["kits_recoloured"] += 1
    vi = bpy.data.objects.get("kit_vaidya_ground_iron")
    if vi is not None:                     # rust is for the fence only: floodlight masts (> 3 m islands) keep dark iron
        import bmesh
        bm = bmesh.new(); bm.from_mesh(vi.data); bm.verts.ensure_lookup_table(); seen = {}; isl = []
        for v in bm.verts:
            if v.index in seen: continue
            st = [v]; seen[v.index] = len(isl); top = v.co.z
            while st:
                x = st.pop(); top = max(top, x.co.z)
                for e in x.link_edges:
                    y = e.other_vert(x)
                    if y.index not in seen: seen[y.index] = len(isl); st.append(y)
            isl.append(top)
        sc = vi.matrix_world.to_scale()[2]
        for f in bm.faces:
            top = isl[seen[f.verts[0].index]] * sc
            f.material_index = 2 if top > 6.0 else 1 if top > 3.0 else 0
        bm.to_mesh(vi.data); bm.free(); C.set_material(vi, m["iron"], 1); C.set_material(vi, m["concrete"], 2)
        info["vaidya_iron_split"] = "rust fence, dark-iron gate frame (3-6 m), light-grey floodlight masts (> 6 m)"
    rm = bpy.data.objects.get("kit_st_peters_hall_roof_metal")
    if rm is not None:                     # D11: gable-end triangles are hall wall, not roof sheet
        C.set_material(rm, kit_map["st_peters_hall_hall"], 1); ng = 0
        for f in rm.data.polygons:
            if abs(f.normal.z) < 0.2: f.material_index = 1; ng += 1
        info["hall_gable_faces"] = ng
    for o in C.objs(collection="Landmarks"):
        if o.get("osm_way") is not None: continue
        nm = "ochre" if "Mandir" in o.name else "off_white"
        C.set_material(o, wall(nm), 0); planar_uv(o, {0: 3.0})
    cw = bpy.data.objects.get("boundary_walls_and_fences")
    if cw: C.set_material(cw, wall("weathered_white"), 0); planar_uv(cw, {0: 3.0})
    lm_tris = st_andrews_gate(wall("off_white"), wall("cream"), info)

    tris = sum(tile_tris); st = sorted(tile_tris)
    info["triangles_by_category"] = cat_tris
    info.update({"facade_objects": len(built), "facade_triangles": tris, "tiles": len(tiles), "tile_m": TILE,
                 "tile_tris_max": st[-1], "tile_tris_median": st[len(st) // 2], "tile_tris_min": st[0],
                 "lod1_objects": len(lods), "lod1_triangles": sum(lod_tris), "lod1_tile_tris_max": max(lod_tris),
                 "landmark_detail_triangles": lm_tris, "new_materials": len(NEW_MATS),
                 "entrances_by_kind": dict(sorted(ent["by_kind"].items())), "entrances_total": sum(ent["by_kind"].values()),
                 "entrances_second": ent["second"], "entrances_side": ent["side"], "entrances_kit_doorways": ent.get("kit_doorways", 0),
                 "entrances_fallback_longest_edge": ent["fallback_longest"], "entrances_on_partly_shared_edge": ent["partly_shared_edge"],
                 "buildings_without_entrance": ent["without"], "access_points_l2": sum(1 for p in C.access_points() if p.get("layer") == 2),
                 "generated_textures": sorted(i.name for i in gen.values())})
    print("L2 info", info)
    return info

def _wpt(F, a, d):
    x = F.o[0] + F.t[0] * a + F.n[0] * d; z = F.o[1] + F.t[1] * a + F.n[1] * d
    return x, z

UV_WIN = [(0.0, 0.0), (0.5, 0.0), (0.5, 1.0), (0.0, 1.0)]
UV_SHOP = [(0.5, 0.0), (1.0, 0.0), (1.0, 1.0), (0.5, 1.0)]

def window(F, bk, c, w, ys, wh, chajja, grille, sill_box, wood, t):
    a0, a1 = c - w / 2, c + w / 2
    F.quad(bk["lod"], a0 - 0.08, a1 + 0.08, ys - 0.08, ys + wh + 0.08, 0.03, UV_WIN)
    F.box(bk["frame"], a0 - 0.08, a1 + 0.08, ys - 0.08, ys + wh + 0.08, 0.0, 0.06, "F")
    F.quad(bk["glass"], a0, a1, ys, ys + wh, 0.065)
    F.box(bk["frame"], c - 0.03, c + 0.03, ys, ys + wh, 0.06, 0.08, "F")                       # mullion
    if t in ("T4", "T5"): F.box(bk["frame"], a0, a1, ys + wh * 0.72, ys + wh * 0.72 + 0.05, 0.06, 0.08, "F")
    if sill_box: F.box(bk["chajja"], a0 - 0.14, a1 + 0.14, ys - 0.16, ys - 0.08, 0.0, 0.14, "FLRTB")
    if chajja:
        dep = 0.6 if t in ("T4", "T5") else 0.45
        F.box(bk["chajja"], a0 - 0.3, a1 + 0.3, ys + wh + 0.16, ys + wh + 0.26, 0.0, dep, "FLRTB")
    if grille:       # flat box grille 0.12 m proud: 3 verticals, 2 horizontals
        g = bk["iron"]; d0, d1 = 0.10, 0.13
        for q in (0.25, 0.5, 0.75): ax = a0 + w * q; F.box(g, ax - 0.015, ax + 0.015, ys - 0.02, ys + wh + 0.02, d0, d1, "F")
        for q in (0.0, 1.0): yy = ys - 0.02 + (wh + 0.04) * q; F.box(g, a0 - 0.03, a1 + 0.03, yy - 0.015, yy + 0.015, d0, d1, "FT")
        F.box(g, a0 - 0.05, a0 - 0.02, ys - 0.02, ys + wh + 0.02, 0.0, d1, "FL"); F.box(g, a1 + 0.02, a1 + 0.05, ys - 0.02, ys + wh + 0.02, 0.0, d1, "FR")
    if wood:         # painted timber leaves opened flat against the wall
        lw = w / 2
        F.box(bk["wood"], a0 - 0.1 - lw, a0 - 0.1, ys, ys + wh, 0.0, 0.04, "FLRT")
        F.box(bk["wood"], a1 + 0.1, a1 + 0.1 + lw, ys, ys + wh, 0.0, 0.04, "FLRT")

def _frame(e):
    return Frame(e["a0"], e["t"], e["n"])

def bay_centres(L, bay):
    nb = max(1, int((L - 1.0) / bay)); pitch = (L - 1.0) / nb
    return [0.5 + (j + 0.5) * pitch for j in range(nb)], pitch

def shop_layout(L, ends=()):
    """Shop units along an edge; each door end (0 = edge start, 1 = edge end) gives up its end unit to a stair door.
    Returns (unit spans, {end: door centre})."""
    n = max(1, int((L - 0.4) / 3.6)); pw = (L - 0.4) / n
    spans = [(0.2 + j * pw, 0.2 + (j + 1) * pw) for j in range(n)]; doors = {}
    for end in ends:
        if n >= 2:
            u = spans[-1] if end == 1 else spans[0]; doors[end] = (u[0] + u[1]) / 2
            spans = [s for s in spans if s != u]
        elif L >= 5.0 and spans:
            doors[end] = L - 1.0 if end == 1 else 1.0
            s0, s1 = spans[0]; spans = [(s0, L - 1.8) if end == 1 else (1.8, s1)]
        else:
            doors[end] = L / 2; spans = []
    return spans, doors

# One entrance style per kind. y = 0 is the greybox ground; d is outward from the wall.
def _steps(F, bk, c, n, rise, tread, width):
    for k in range(n):
        F.box(bk["chajja"], c - width / 2, c + width / 2, 0.0, (k + 1) * rise, 0.0, (n - k) * tread, "FLRT")
    return n * rise

def building_door(F, bk, c, h, canopy=True, steps=1):
    """Cottage / chawl / small block: timber leaf, one step, jambs and head proud of the wall, small hood."""
    yf = _steps(F, bk, c, 1, 0.16, 0.45, 1.5); top = yf + 2.15
    F.quad(bk["lod"], c - 0.65, c + 0.65, 0.0, top + 0.12, 0.03, UV_WIN)
    F.box(bk["frame"], c - 0.62, c - 0.5, yf, top, 0.0, 0.08, "FLR"); F.box(bk["frame"], c + 0.5, c + 0.62, yf, top, 0.0, 0.08, "FLR")
    F.box(bk["frame"], c - 0.62, c + 0.62, top, top + 0.12, 0.0, 0.08, "FTB")
    F.box(bk["door"], c - 0.5, c + 0.5, yf, top, 0.0, 0.03, "F")
    hy = max(top + 0.15, min(top + 0.3, h - 0.25))
    F.box(bk["chajja"], c - 0.8, c + 0.8, hy, hy + 0.1, 0.0, 0.55, "FLRTB")

def society_door(F, bk, c, h, canopy=True, steps=2):
    """T4/T5 society lobby: glazed double door with a mullion and timber kick rail, 2-3 steps, canopy slab."""
    yf = _steps(F, bk, c, steps, 0.15, 0.32, 2.6); top = yf + 2.4
    F.quad(bk["lod"], c - 1.0, c + 1.0, 0.0, top + 0.12, 0.03, UV_WIN)
    F.box(bk["frame"], c - 1.0, c - 0.9, yf, top, 0.0, 0.08, "FLR"); F.box(bk["frame"], c + 0.9, c + 1.0, yf, top, 0.0, 0.08, "FLR")
    F.box(bk["frame"], c - 1.0, c + 1.0, top, top + 0.12, 0.0, 0.08, "FTB")
    F.quad(bk["glass"], c - 0.9, c + 0.9, yf, top, 0.03)
    F.box(bk["frame"], c - 0.03, c + 0.03, yf, top, 0.03, 0.07, "F")
    F.box(bk["door"], c - 0.9, c + 0.9, yf, yf + 0.3, 0.03, 0.05, "FT")
    if canopy: F.box(bk["chajja"], c - 1.5, c + 1.5, yf + 2.75, yf + 2.9, 0.0, 1.4, "FLRTB")

def shop_stair_door(F, bk, c, h, canopy=True, steps=1):
    """The narrow stair door at one end of a shop row (the shop canopy runs over it)."""
    yf = _steps(F, bk, c, 1, 0.16, 0.4, 1.4); top = yf + 2.2
    F.quad(bk["lod"], c - 0.65, c + 0.65, 0.0, top + 0.1, 0.03, UV_WIN)
    F.box(bk["frame"], c - 0.65, c - 0.55, yf, top, 0.0, 0.08, "FLR"); F.box(bk["frame"], c + 0.55, c + 0.65, yf, top, 0.0, 0.08, "FLR")
    F.box(bk["frame"], c - 0.65, c + 0.65, top, top + 0.1, 0.0, 0.08, "FTB")
    F.box(bk["door"], c - 0.55, c + 0.55, yf, top, 0.0, 0.03, "F")

def landmark_door(F, bk, c, h, canopy=True, steps=3):
    """T9 / landmark: three broad steps, timber double door in a deep plaster surround, hood moulding."""
    yf = _steps(F, bk, c, 3, 0.15, 0.45, 3.4); top = yf + 2.9
    F.quad(bk["lod"], c - 1.25, c + 1.25, 0.0, top + 0.35, 0.03, UV_WIN)
    F.box(bk["frame"], c - 1.25, c - 1.0, yf, top, 0.0, 0.12, "FLR"); F.box(bk["frame"], c + 1.0, c + 1.25, yf, top, 0.0, 0.12, "FLR")
    F.box(bk["frame"], c - 1.25, c + 1.25, top, top + 0.35, 0.0, 0.12, "FTB")
    F.box(bk["door"], c - 1.0, c + 1.0, yf, top, 0.0, 0.03, "F")
    F.box(bk["frame"], c - 0.03, c + 0.03, yf, top, 0.03, 0.06, "F")
    hy = top + 0.45
    F.box(bk["chajja"], c - 1.6, c + 1.6, hy, hy + 0.15, 0.0, 0.7, "FLRTB")

DOORS = {"building_door": building_door, "society_door": society_door, "shop_stair_door": shop_stair_door,
         "landmark_door": landmark_door}
DOOR_HALF = {"building_door": 0.8, "society_door": 1.3, "shop_stair_door": 0.7, "landmark_door": 1.7}    # incl. steps/hood
DOOR_W = {"building_door": 1.0, "society_door": 1.8, "shop_stair_door": 1.1, "landmark_door": 2.0}      # clear opening

def balcony(F, bk, c, bw, fy, fh, solid, top):
    a0, a1 = c - bw / 2, c + bw / 2; dep = 1.1
    F.box(bk["balc"], a0, a1, fy - 0.15, fy + 0.02, 0.0, dep, "FLRTB")
    if solid:
        F.box(bk["balc"], a0, a1, fy + 0.02, fy + 1.0, dep - 0.1, dep, "FLRT")
        F.box(bk["balc"], a0, a0 + 0.1, fy + 0.02, fy + 1.0, 0.0, dep - 0.1, "LRT")
        F.box(bk["balc"], a1 - 0.1, a1, fy + 0.02, fy + 1.0, 0.0, dep - 0.1, "LRT")
        F.box(bk["iron"], a0, a1, fy + 1.0, fy + 1.05, dep - 0.08, dep - 0.02, "FT")
    else:
        g = bk["iron"]
        F.box(bk["balc"], a0, a1, fy + 0.02, fy + 0.35, dep - 0.1, dep, "FLRT")
        # Close left and right side dwarf walls & vertical side balusters back to the building wall!
        F.box(bk["balc"], a0, a0 + 0.1, fy + 0.02, fy + 0.35, 0.0, dep - 0.1, "LRT")
        F.box(bk["balc"], a1 - 0.1, a1, fy + 0.02, fy + 0.35, 0.0, dep - 0.1, "LRT")
        F.box(g, a0, a1, fy + 0.98, fy + 1.03, dep - 0.08, dep - 0.03, "FTB")
        for sx in (a0 + 0.02, a1 - 0.07):
            F.box(g, sx, sx + 0.05, fy + 0.98, fy + 1.03, 0.0, dep - 0.03, "LRT")
            for sd in (0.28, 0.56, 0.84):
                F.box(g, sx + 0.01, sx + 0.04, fy + 0.35, fy + 0.98, sd - 0.015, sd + 0.015, "LRFK")
        n = max(3, int(bw / 0.35))
        for q in range(1, n): ax = a0 + bw * q / n; F.box(g, ax - 0.015, ax + 0.015, fy + 0.35, fy + 0.98, dep - 0.07, dep - 0.04, "F")
    if top: F.box(bk["chajja"], a0 - 0.1, a1 + 0.1, fy + fh - 0.3, fy + fh - 0.2, 0.0, dep + 0.1, "FLRTB")

def shop_front(F, bk, L, fh, R, ends=()):
    """Ground floor shop units along the edge (minus stair-door ends): dark opening, partly rolled shutter, box, fascia, canopy."""
    spans = shop_layout(L, ends)[0]; top = min(2.75, fh - 0.3); fa0, fa1 = top + 0.05, min(fh + 0.55, top + 0.75)
    for u0, u1 in spans:
        s0 = u0 + 0.12; s1 = u1 - 0.12
        F.quad(bk["lod"], s0 - 0.12, s1 + 0.12, 0.0, fa1, 0.03, UV_SHOP)
        F.quad(bk["glass"], s0, s1, 0.12, top, 0.02)
        roll = R.choice((0.12, top - 0.9, top - 0.6, top - 0.35, top - 0.35, top - 0.25))
        F.box(bk["shutter"], s0, s1, roll, top, 0.0, 0.06, "FLRB")
        F.box(bk["shutter"], s0 - 0.05, s1 + 0.05, top, top + 0.22, 0.0, 0.22, "FLRB")
        col = R.randrange(8); u0, u1 = col / 8 + 0.004, (col + 1) / 8 - 0.004
        F.box(bk["fascia"], s0 - 0.08, s1 + 0.08, fa0, fa1, 0.0, 0.18, "F", uv_front=[(u0, 0), (u1, 0), (u1, 1), (u0, 1)])
        F.box(bk["chajja"], s0 - 0.08, s1 + 0.08, fa0, fa1, 0.0, 0.18, "LRTB")
        F.box(bk["frame"], s0 - 0.12, s0 + 0.0, 0.0, top, 0.0, 0.08, "FLR")
        F.box(bk["frame"], s1, s1 + 0.12, 0.0, top, 0.0, 0.08, "FLR")
    F.box(bk["chajja"], 0.1, L - 0.1, fa1, fa1 + 0.1, 0.0, 1.0, "FLRTB")
    return len(spans)

def _components(o):
    """Connected vertex islands of a mesh object in world space: [(verts, faces)] with faces as (pts, normal)."""
    import bmesh
    bm = bmesh.new(); bm.from_mesh(o.data); bm.transform(o.matrix_world); bm.verts.ensure_lookup_table(); bm.normal_update()
    comp = {}; out = []
    for v in bm.verts:
        if v.index in comp: continue
        k = len(out); st = [v]; comp[v.index] = k; vs = []
        while st:
            x = st.pop(); vs.append(tuple(x.co))
            for e in x.link_edges:
                y = e.other_vert(x)
                if y.index not in comp: comp[y.index] = k; st.append(y)
        out.append((vs, []))
    for f in bm.faces:
        out[comp[f.verts[0].index]][1].append(([tuple(v.co) for v in f.verts], tuple(f.normal)))
    bm.free(); return out

def _axis(vs):
    """Centre, unit long axis, length and thickness (Blender XY) of a box-like island."""
    cx = sum(v[0] for v in vs) / len(vs); cy = sum(v[1] for v in vs) / len(vs)
    sxx = sum((v[0] - cx) ** 2 for v in vs); syy = sum((v[1] - cy) ** 2 for v in vs); sxy = sum((v[0] - cx) * (v[1] - cy) for v in vs)
    ang = 0.5 * math.atan2(2 * sxy, sxx - syy); t = (math.cos(ang), math.sin(ang)); n = (-t[1], t[0])
    pa = [(v[0] - cx) * t[0] + (v[1] - cy) * t[1] for v in vs]; pn = [(v[0] - cx) * n[0] + (v[1] - cy) * n[1] for v in vs]
    return (cx, cy), t, n, max(pa) - min(pa), max(pn) - min(pn)

def _gframe(c, t, n, a_off=0.0):
    """Frame from Blender-space centre/axes (game z = -Blender y), origin shifted a_off along t."""
    return Frame((c[0] + t[0] * a_off, -(c[1] + t[1] * a_off)), (t[0], -t[1]), (n[0], -n[1]))

def jali(F, bk, a0, a1, y0, y1, d, pitch=0.17, bar=0.03):
    """Perforated lattice screen: two diagonal bar families clipped to the panel plus a border, front faces only."""
    p = F.p; nb = F.nb; hw = bar * math.sqrt(2) / 2; hgt = y1 - y0
    for fam, dd in ((1, d), (-1, d + 0.002)):
        c = a0 - hgt
        while c < a1 + hgt:
            poly = [(c - hw, y0), (c + hw, y0), (c + hw + fam * hgt, y1), (c - hw + fam * hgt, y1)]
            poly = clip_rect(poly, a0, a1, y0, y1)
            if poly: bk.face([p(a, y, dd) for a, y in poly], nb)
            c += pitch
    e = 0.05; dd = d + 0.004
    for (q0, q1, r0, r1) in ((a0, a1, y0, y0 + e), (a0, a1, y1 - e, y1), (a0, a0 + e, y0, y1), (a1 - e, a1, y0, y1)):
        F.quad(bk, q0, q1, r0, r1, dd)

def st_andrews_gate(white, board_mat, info):
    """D16/D13: the L0 gate kit's arch stands 90 degrees off the gate line, so the white gate kit is superseded by an
    L2 copy of its pylons and caps (same vertices, untouched kit) plus a segmental arch spanning the inner pylons
    with a blank name board on both faces and a saltire cross; a white jali band runs along the red compound walls."""
    ko = bpy.data.objects.get("kit_st_andrews_gate_and_wall_white"); rw = bpy.data.objects.get("kit_st_andrews_gate_and_wall_redwall")
    if ko is None: return 0
    col = C.coll("L2_Landmarks"); g = Bucket("st_andrews_gate", white, 3.0); bd = Bucket("st_andrews_name_board", board_mat, 3.0)
    comps = _components(ko); pyl = []
    for vs, fs in comps:
        if min(v[2] for v in vs) > 4.0: continue                 # misoriented L0 arch ring and cross
        for pts, nrm in fs: g.face(pts, nrm)
        if min(v[2] for v in vs) < 0.5 and max(v[2] for v in vs) >= 5.0: pyl.append(vs)
    if len(pyl) == 2:
        A, B = sorted(pyl, key=lambda vs: sum(v[0] for v in vs))
        cA = (sum(v[0] for v in A) / len(A), sum(v[1] for v in A) / len(A)); cB = (sum(v[0] for v in B) / len(B), sum(v[1] for v in B) / len(B))
        L = math.hypot(cB[0] - cA[0], cB[1] - cA[1]); t = ((cB[0] - cA[0]) / L, (cB[1] - cA[1]) / L); n = (-t[1], t[0])
        hw = max(abs((v[0] - cA[0]) * t[0] + (v[1] - cA[1]) * t[1]) for v in A)
        hd = max(abs((v[0] - cA[0]) * n[0] + (v[1] - cA[1]) * n[1]) for v in A)
        top = max(v[2] for v in A); si, S = L / 2 - hw, L / 2 + hw; D = hd * 0.85
        F = _gframe(cA, t, n, L / 2)                               # a = 0 at the gate centre
        bot = lambda s: top - 0.5 + (0.75 * (1 - (s / si) ** 2) if abs(s) < si else 0.0)
        upp = lambda s: top + 0.7 + 0.8 * (1 - (s / S) ** 2)
        ss = [-S + (S - si) * k / 2 for k in range(2)] + [-si + 2 * si * k / 12 for k in range(12)] + [si + (S - si) * k / 2 for k in range(3)]
        for k in range(len(ss) - 1):
            s0, s1 = ss[k], ss[k + 1]
            skip = ([] if k == len(ss) - 2 else [1]) + ([] if k == 0 else [3])
            F.prism(g, [(s0, bot(s0)), (s1, bot(s1)), (s1, upp(s1)), (s0, upp(s0))], -D, D, skip)
            if -si - 1e-6 <= s0 and s1 <= si + 1e-6:
                for sg in (1, -1):
                    poly = [(s0, bot(s0) + 0.12), (s1, bot(s1) + 0.12), (s1, upp(s1) - 0.14), (s0, upp(s0) - 0.14)]
                    F.prism(bd, poly, sg * D, sg * (D + 0.03), ([] if abs(s1 - si) < 1e-6 else [1]) + ([] if abs(s0 + si) < 1e-6 else [3]))
        cy = upp(0.0) + 0.7
        for ang in (0.62, -0.62):                                 # St Andrew's saltire on the crown
            ca, sa = math.cos(ang), math.sin(ang); hl, hb = 0.8, 0.07
            F.prism(g, [(sa * dy + ca * dx, cy + ca * dy - sa * dx) for dx, dy in ((-hb, -hl), (hb, -hl), (hb, hl), (-hb, hl))], -0.07, 0.07)
        info["st_andrews_arch"] = True
    nj = 0
    if rw is not None:
        for vs, fs in _components(rw):
            c, t, n, L, w = _axis(vs); zt = max(v[2] for v in vs)
            if L < 1.0 or zt < 0.7: continue
            for sg in (1, -1):
                nn = (n[0] * sg, n[1] * sg); F = _gframe(c, t, nn, -L / 2)
                jali(F, g, 0.12, L - 0.12, 0.36, zt - 0.1, w / 2 + 0.012); nj += 1
    info["jali_panels"] = nj
    objs = [o for o in (g.build(col), bd.build(col)) if o]
    C.supersede(ko, "L2")
    return sum(C.tri_count(o) for o in objs)

def planar_uv(o, sizes):
    """Per-face planar UVs: walls run u along the wall and v up, slopes u along the eave and v up the slope, flat faces
    world x/y. sizes: material slot -> metres per texture tile. Replaces any UVMap; geometry untouched."""
    me = o.data; mw = o.matrix_world; R3 = mw.to_3x3()
    uvl = me.uv_layers.get("UVMap") or me.uv_layers.new(name="UVMap")
    co = [mw @ v.co for v in me.vertices]; out = [0.0] * (2 * len(me.loops))
    for f in me.polygons:
        n = (R3 @ f.normal).normalized(); sz = sizes.get(f.material_index, 3.0)
        pts = [co[me.loops[li].vertex_index] for li in f.loop_indices]
        for li, uv in zip(f.loop_indices, _planar([tuple(p) for p in pts], tuple(n), sz)):
            out[2 * li], out[2 * li + 1] = uv
    uvl.data.foreach_set("uv", out); uvl.active = True; uvl.active_render = True
