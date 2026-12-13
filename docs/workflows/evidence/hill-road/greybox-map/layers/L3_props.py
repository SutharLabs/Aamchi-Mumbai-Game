"""L3 props and vegetation for the Ranwar greybox.

* Vegetation: every greybox tree_/palm_/kitflora_ object is superseded and replaced at the same position by one instanced
  plant (crown radius and crown centre height kept, so the layout and review IoU stay valid). Six Mumbai street-tree
  variants (rain tree, gulmohar, peepal, banyan, mango, badam) x four crown-height buckets, two coconut palms, a tiered
  araucaria and two bougainvillea bushes. Crowns are lumpy low-poly leaf clumps plus opaque leaf flakes seated on the
  clump surface (no alpha cards, no free-floating shards); every plant mesh is fitted so an instance's plan half-extent
  is ~crown_r (review D9).
* Street lights: every greybox lamp_ is superseded by a tapered octagonal pole + curved outreach arm + LED head (emissive
  lens, modest strength so L5 can drive it) or a slim footway bracket post, at the identical transform.
* Props (L3_Props): Sintex-style rooftop water tanks, blue tarpaulins (cottage gables and a few low flat roofs), traffic
  signal poles at Hill Road junctions without a kit signal, BMC green/blue bins, electricity feeder pillars, benches and
  bollards at the churches and the Vaidya ground. Props avoid building footprints and the carriageway, and are rejected
  when their box + 0.3 m meets a greybox kit, landmark or compound wall/fence (BVH; superseded/hidden objects skipped, the
  L2_Gates wall runs and gate leaves used instead so gate openings stay open; L2 facade relief + 0.05 m when stacked);
  props on thin kit paving stand on it. Every prop except street lamps also keeps clear of the access points (C.near_access).
* Lane dressing (Ranwar core, one atlas material): potted plants and blue/black water drums against lane walls (beside L2
  door steps when stacked), clotheslines across lanes (cloth >= 2.45 m up) and marigold strings on the wayside shrines;
  1.8 m walking strip kept clear in front of every pot/drum.
* St Peter's block (L3_StPetersSite, from L1's site_st_peters.json): hockey goals with nets, green chain-link fence just
  inside the turf outline with gaps at the gates, floodlight masts, basketball hoops, grave slabs with crosses or
  headstones, and a row of mature trees on the west edge. L2's walls and gates are left untouched.

Sources: geometry is procedural (this file). Textures: own seeded noise tex/gen_L3_*.png (bark, leaves, fronds,
bougainvillea, lane atlas), plus tex/concrete.jpg (Poly Haven Concrete Floor Worn 02, CC0 1.0, see tex/SOURCES.md).
"""
import bpy, bmesh, collections, math, os, re
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
import common as C
from common import V, S, K, rng, coll, unit_mesh, instance, supersede, pbr, gen_texture, inside

TAU = 2 * math.pi
UVN = "UVMap"

# ================================================================== textures (own, seeded)
def _norm(np, a, lo=3, hi=97):
    p0, p1 = np.percentile(a, lo), np.percentile(a, hi)
    return np.clip((a - p0) / max(1e-6, p1 - p0), 0, 1)

def _ss(np, x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)

def _leaf_fn(light, dark, accent=None, amount=0.0):
    def fn(np, n, r):
        L, D = np.array(light, np.float32), np.array(dark, np.float32)
        big = C.value_noise(np, n, r, 2, 2); mid = C.value_noise(np, n, r, 9, 3); fine = C.value_noise(np, n, r, 44, 2)
        t = _ss(np, _norm(np, 0.45 * big + 0.4 * mid + 0.15 * fine), 0.05, 0.95)
        col = D + (L - D) * t[..., None]
        fn_ = _norm(np, fine)
        col = col * (1 - 0.5 * _ss(np, fn_, 0.35, 0.1))[..., None]            # shadowed gaps between leaves
        col = col * (1 + 0.18 * _ss(np, fn_, 0.75, 0.95))[..., None]           # sunlit leaf tips
        if accent:
            m = _norm(np, C.value_noise(np, n, r, 7, 3)); q = np.percentile(m, 100 * (1 - amount))
            m = _ss(np, m, q - 0.04, q + 0.04) * _ss(np, fn_, 0.3, 0.55)
            A = np.array(accent, np.float32) * (0.8 + 0.3 * fn_)[..., None]
            col = col * (1 - m[..., None]) + A * m[..., None]
        return col
    return fn

def _bark_fn(np, n, r):
    row = _norm(np, C.value_noise(np, n, r, 28, 3)[0])
    warp = C.value_noise(np, n, r, 3, 2)
    x = (np.arange(n)[None, :] + (warp - 0.5) * n * 0.15) % n
    i0 = np.floor(x).astype(int); f = x - i0; s = row[i0] * (1 - f) + row[(i0 + 1) % n] * f
    det = C.value_noise(np, n, r, 48, 2)
    t = np.clip(0.7 * s + 0.3 * _norm(np, det), 0, 1)
    D, L = np.array((0.22, 0.19, 0.16), np.float32), np.array((0.50, 0.47, 0.42), np.float32)
    col = D + (L - D) * _ss(np, t, 0.15, 0.85)[..., None]
    lich = _ss(np, _norm(np, C.value_noise(np, n, r, 5, 3)), 0.7, 0.9)          # pale lichen / dust patches
    return col * (1 - 0.35 * lich[..., None]) + np.array((0.62, 0.62, 0.55)) * 0.35 * lich[..., None]

def _frond_fn(np, n, r):
    stripes = _norm(np, C.value_noise(np, n, r, 64, 2)[:, :1]) * np.ones((1, n), np.float32)
    big = _norm(np, C.value_noise(np, n, r, 3, 2))
    t = np.clip(0.55 * big + 0.45 * stripes, 0, 1)
    D, L = np.array((0.16, 0.22, 0.06), np.float32), np.array((0.52, 0.55, 0.20), np.float32)
    col = D + (L - D) * t[..., None]
    v = np.linspace(0, 1, n, dtype=np.float32)[None, :, None]                   # yellowing towards the leaflet tips (u)
    return col * (1 - 0.25 * v) + np.array((0.6, 0.52, 0.25)) * 0.25 * v

# lane-dressing atlas: v 0.5-1 = 8 cloth colour columns, lower half = 8 solid regions (u0, v0, u1, v1)
LANE_REG = {"terracotta": (0, .25, .25, .5), "marigold": (.25, .25, .5, .5), "leaf": (.5, .25, .75, .5), "drum_blue": (.75, .25, 1, .5),
            "wire": (0, 0, .25, .25), "drum_black": (.25, 0, .5, .25), "soil": (.5, 0, .75, .25), "tulsi": (.75, 0, 1, .25)}
LANE_COL = {"terracotta": ((0.66, 0.33, 0.19), 0.12, 0), "marigold": ((0.98, 0.56, 0.05), 0.25, 1), "leaf": ((0.24, 0.44, 0.13), 0.35, 1),
            "drum_blue": ((0.08, 0.30, 0.72), 0.06, 0), "wire": ((0.09, 0.09, 0.09), 0.05, 0), "drum_black": ((0.07, 0.07, 0.075), 0.08, 0),
            "soil": ((0.27, 0.18, 0.11), 0.3, 1), "tulsi": ((0.17, 0.30, 0.10), 0.35, 1)}
CLOTH = ((0.86, 0.22, 0.42), (0.96, 0.82, 0.22), (0.45, 0.68, 0.88), (0.93, 0.92, 0.88),
         (0.52, 0.10, 0.14), (0.20, 0.52, 0.30), (0.95, 0.47, 0.12), (0.42, 0.24, 0.58))

def _lane_fn(np, n, r):
    B = np.zeros((n, n, 3), np.float32)                                        # row j = v j/n (bottom-up)
    nz = [_norm(np, C.value_noise(np, n, r, 32, 3)), _norm(np, C.value_noise(np, n, r, 96, 2))]
    for k, (u0, v0, u1, v1) in LANE_REG.items():
        col, var, which = LANE_COL[k]; i0, i1, j0, j1 = int(v0 * n), int(v1 * n), int(u0 * n), int(u1 * n)
        B[i0:i1, j0:j1] = np.array(col, np.float32) * (1 - var + 2 * var * nz[which][i0:i1, j0:j1])[..., None]
    w = n // 8; vv = np.arange(n // 2)[:, None] / (n / 2)
    for k, col in enumerate(CLOTH):                                            # cloth: woven noise + a border band
        acc = np.array(CLOTH[(k + 3) % 8], np.float32); blk = B[n // 2:, k * w:(k + 1) * w]
        blk[:] = np.array(col, np.float32) * (0.9 + 0.12 * nz[1][n // 2:, k * w:(k + 1) * w])[..., None]
        band = ((vv > 0.08) & (vv < 0.16)) | ((vv > 0.84) & (vv < 0.88)) if k % 2 == 0 else ((vv * 10) % 1 < 0.18)
        blk[:] = np.where(band[..., None], acc[None, None, :] * np.ones_like(blk), blk)
    return B[::-1]

TEX = {
    "bark": ("gen_L3_bark.png", 512, _bark_fn),
    "leaf_dark": ("gen_L3_leaf_dark.png", 512, _leaf_fn((0.30, 0.40, 0.13), (0.05, 0.10, 0.04))),
    "leaf_light": ("gen_L3_leaf_light.png", 512, _leaf_fn((0.40, 0.50, 0.17), (0.08, 0.15, 0.05))),
    "leaf_gulmohar": ("gen_L3_leaf_gulmohar.png", 512, _leaf_fn((0.50, 0.58, 0.20), (0.11, 0.18, 0.05), (0.86, 0.26, 0.07), 0.2)),
    "bougainvillea": ("gen_L3_bougainvillea.png", 512, _leaf_fn((0.34, 0.46, 0.14), (0.06, 0.12, 0.04), (0.80, 0.12, 0.48), 0.5)),
    "frond": ("gen_L3_frond.png", 512, _frond_fn),
    "lane": ("gen_L3_lane.png", 512, _lane_fn),
}

def materials():
    for k, (f, n, fn) in TEX.items(): gen_texture(f, n, fn)
    M = {
        "bark": pbr("L3_bark", (0.95, 0.92, 0.88), 0.92, tex=TEX["bark"][0], bump_noise=35),
        "palm_trunk": pbr("L3_palm_trunk", (0.98, 0.95, 0.9), 0.9, tex=TEX["bark"][0], bump_noise=60),
        "leaf_dark": pbr("L3_leaf_dark", (1, 1, 1), 0.7, tex=TEX["leaf_dark"][0], bump_noise=90),
        "leaf_light": pbr("L3_leaf_light", (1, 1, 1), 0.7, tex=TEX["leaf_light"][0], bump_noise=90),
        "leaf_gulmohar": pbr("L3_leaf_gulmohar", (1, 1, 1), 0.7, tex=TEX["leaf_gulmohar"][0], bump_noise=90),
        "bougainvillea": pbr("L3_bougainvillea", (1, 1, 1), 0.7, tex=TEX["bougainvillea"][0], bump_noise=90),
        "frond": pbr("L3_frond", (1, 1, 1), 0.65, tex=TEX["frond"][0]),
        "lamp_metal": pbr("L3_lamp_metal", (0.62, 0.63, 0.62), 0.45, metal=0.7),
        "lamp_housing": pbr("L3_lamp_housing", (0.16, 0.17, 0.18), 0.5, metal=0.3),
        "lamp_lens": pbr("L3_lamp_lens", (0.92, 0.92, 0.9), 0.2, emit=(1.0, 0.93, 0.82), emit_strength=2.5),
        "tank": pbr("L3_tank", (0.06, 0.06, 0.065), 0.55, bump_noise=8),
        "blue_poly": pbr("L3_blue_poly", (0.10, 0.34, 0.72), 0.55, bump_noise=6),
        "signal_red": pbr("L3_signal_red", (0.6, 0.05, 0.03), 0.3, emit=(1.0, 0.12, 0.05), emit_strength=3.0),
        "signal_green": pbr("L3_signal_green", (0.05, 0.5, 0.3), 0.3, emit=(0.15, 1.0, 0.55), emit_strength=3.0),
        "bin_green": pbr("L3_bin_green", (0.12, 0.42, 0.18), 0.55),
        "feeder": pbr("L3_feeder", (0.52, 0.58, 0.52), 0.6, metal=0.2, bump_noise=12),
        "concrete": pbr("L3_concrete", (0.86, 0.85, 0.82), 0.9, tex="concrete.jpg"),
        "lane": pbr("L3_lane", (1, 1, 1), 0.75, tex=TEX["lane"][0]),
        "chainlink": pbr("L3_chainlink", (0.20, 0.42, 0.24), 0.6, metal=0.3, alpha=0.42),
        "white_paint": pbr("L3_white_paint", (0.93, 0.93, 0.90), 0.5),
    }
    if hasattr(M["chainlink"], "surface_render_method"): M["chainlink"].surface_render_method = "BLENDED"
    return M

# ================================================================== bmesh helpers (unit meshes)
def _uvl(bm): return bm.loops.layers.uv.get(UVN) or bm.loops.layers.uv.new(UVN)

def _faces_of(verts):
    fs = set()
    for v in verts: fs.update(v.link_faces)
    return fs

def _boxuv(faces, uvl, size=1.0, off=(0.0, 0.0)):
    for f in faces:
        f.normal_update(); n = f.normal; ax = max(range(3), key=lambda i: abs(n[i]))
        for l in f.loops:
            c = l.vert.co; u, v = (c.y, c.z) if ax == 0 else (c.x, c.z) if ax == 1 else (c.x, c.y)
            l[uvl].uv = (u / size + off[0], v / size + off[1])

def _set(faces, mi, smooth=False):
    for f in faces: f.material_index = mi; f.smooth = smooth

def tube(bm, uvl, pts, radii, seg, mi, vlen=1.0, smooth=True, cap_top=False):
    n = len(pts); rings = []; side = None
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized()
        if side is None:
            ref = Vector((0, 0, 1)) if abs(d.z) < 0.9 else Vector((1, 0, 0)); side = d.cross(ref).normalized()
        else:
            side = (side - d * side.dot(d)).normalized()
        up = d.cross(side); r = max(radii[i], 0.002)
        rings.append([bm.verts.new(p + (side * math.cos(TAU * j / seg) + up * math.sin(TAU * j / seg)) * r) for j in range(seg)])
    acc = [0.0]
    for i in range(1, n): acc.append(acc[-1] + (pts[i] - pts[i - 1]).length)
    fs = []
    for i in range(n - 1):
        for j in range(seg):
            j1 = (j + 1) % seg
            f = bm.faces.new((rings[i][j], rings[i][j1], rings[i + 1][j1], rings[i + 1][j])); f.material_index = mi; f.smooth = smooth
            for l, uv in zip(f.loops, ((j / seg, acc[i] / vlen), ((j + 1) / seg, acc[i] / vlen), ((j + 1) / seg, acc[i + 1] / vlen), (j / seg, acc[i + 1] / vlen))):
                l[uvl].uv = uv
            fs.append(f)
    if cap_top:
        f = bm.faces.new(rings[-1]); f.material_index = mi; fs.append(f)
    return fs

def box(bm, uvl, center, size, mi, taper_top=None, uvsize=1.0):
    vs = bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation(center) @ Matrix.Diagonal((*size, 1)))["verts"]
    if taper_top:
        for v in vs:
            if v.co.z > center.z:
                v.co.x = center.x + (v.co.x - center.x) * taper_top[0]; v.co.y = center.y + (v.co.y - center.y) * taper_top[1]
    fs = _faces_of(vs); _set(fs, mi); _boxuv(fs, uvl, uvsize); return fs

def cyl(bm, uvl, c, r, h, seg, mi, axis="Z"):
    rot = {"Z": Matrix.Identity(4), "X": Matrix.Rotation(math.pi / 2, 4, "Y"), "Y": Matrix.Rotation(math.pi / 2, 4, "X")}[axis]
    vs = bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r, depth=h, matrix=Matrix.Translation(c) @ rot)["verts"]
    fs = _faces_of(vs); _set(fs, mi); _boxuv(fs, uvl, 1.0); return fs

def disc(bm, c, r, normal, seg, mi):
    n = normal.normalized(); a = n.orthogonal().normalized(); b = n.cross(a)
    f = bm.faces.new([bm.verts.new(c + (a * math.cos(TAU * k / seg) + b * math.sin(TAU * k / seg)) * r) for k in range(seg)])
    f.normal_update()
    if f.normal.dot(n) < 0: f.normal_flip()
    f.material_index = mi; return f

def blob(bm, uvl, R, c, rad, mi, jit=0.2, flat=0.4, uvsize=0.6):
    vs = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)["verts"]
    for v in vs:
        k = 1 + R.uniform(-jit, jit); x, y, z = v.co * k
        if z < -flat: z = -flat + (z + flat) * 0.3
        v.co = Vector((c.x + x * rad.x, c.y + y * rad.y, c.z + z * rad.z))
    fs = _faces_of(vs); _set(fs, mi, True); _boxuv(fs, uvl, uvsize, (R.random(), R.random())); return fs

def flakes(bm, uvl, R, c, rad, n, size, mi, flat=0.4):
    """Leaf scales seated on the clump surface (centre just inside the hull, plane near-tangent) - no free-floating shards."""
    for _ in range(n):
        q = Vector((R.gauss(0, 1), R.gauss(0, 1), R.gauss(0.35, 0.6))).normalized() * R.uniform(0.8, 0.92)
        if q.z < -flat: q.z = -flat + (q.z + flat) * 0.3
        p = Vector((c.x + q.x * rad.x, c.y + q.y * rad.y, c.z + q.z * rad.z))
        nrm = Vector((q.x / rad.x, q.y / rad.y, q.z / rad.z)).normalized()
        t1 = nrm.cross(Vector((0, 0, 1)) if abs(nrm.z) < 0.9 else Vector((1, 0, 0))).normalized(); t2 = nrm.cross(t1)
        a0 = R.random() * TAU; e1 = t1 * math.cos(a0) + t2 * math.sin(a0); e2 = (nrm.cross(e1) * 0.85 + nrm * 0.35).normalized()
        sz = min(size * R.uniform(0.7, 1.1), 0.3 * min(rad.x, rad.z))
        f = bm.faces.new([bm.verts.new(p + (e1 * math.cos(a) + e2 * math.sin(a)) * sz) for a in (0.0, 2.1, 4.2)])
        f.material_index = mi; f.smooth = True
        u0, v0 = R.random(), R.random()
        for l, uv in zip(f.loops, ((u0, v0), (u0 + 0.12, v0), (u0 + 0.06, v0 + 0.12))): l[uvl].uv = uv

def fit_radius(bm, target):
    """Scale the plant horizontally (about its trunk base) so its plan half-extents in x and y are both target: with
    quarter-turn instance rotations the world half-extent is then exactly crown_r (review D9: within +-10%)."""
    xs = [v.co.x for v in bm.verts]; ys = [v.co.y for v in bm.verts]
    kx = 2 * target / max(max(xs) - min(xs), 1e-6); ky = 2 * target / max(max(ys) - min(ys), 1e-6)
    for v in bm.verts: v.co.x *= kx; v.co.y *= ky

# ================================================================== broadleaf trees
CR = 0.72                                    # crown vertical radius / crown radius (scene.json: constant 0.72)
BUCKETS = (1.65, 1.85, 2.05, 2.25)           # crown centre height / crown radius
VARIANTS = ("raintree", "gulmohar", "peepal", "banyan", "mango", "badam")
LEAF = {"raintree": "leaf_light", "gulmohar": "leaf_gulmohar", "peepal": "leaf_light", "banyan": "leaf_dark", "mango": "leaf_dark", "badam": "leaf_light"}

def crown_layout(var, b, R):
    B = []
    def add(x, y, z, rh, rv): B.append((Vector((x, y, z)), Vector((rh, rh * R.uniform(0.9, 1.1), rv))))
    if var in ("raintree", "gulmohar"):                       # spreading umbrella
        n = 10 if var == "raintree" else 9; a0 = R.random() * TAU
        for k in range(n):
            a = a0 + TAU * k / n + R.uniform(-0.25, 0.25); rr = R.uniform(0.40, 0.56)
            z = b - 0.14 + 0.42 * math.sqrt(max(0.0, 1 - (rr / 0.9) ** 2)) + R.uniform(-0.05, 0.05)
            add(rr * math.cos(a), rr * math.sin(a), z, R.uniform(0.36, 0.44), R.uniform(0.22, 0.28))
        add(R.uniform(-0.1, 0.1), R.uniform(-0.1, 0.1), b + 0.42, 0.46, 0.27)
    elif var == "banyan":                                     # wide dense dome
        a0 = R.random() * TAU
        for k in range(12):
            a = a0 + TAU * k / 9 + R.uniform(-0.3, 0.3); rr = 0.55 if k < 9 else 0.2
            add(rr * math.cos(a) * R.uniform(0.85, 1.05), rr * math.sin(a) * R.uniform(0.85, 1.05),
                b - 0.12 + (0.38 if k >= 9 else R.uniform(0.0, 0.22)), R.uniform(0.38, 0.45), R.uniform(0.28, 0.34))
    elif var in ("peepal", "mango"):                          # rounded / compact dome
        n, ex, rh, rv = (10, (0.56, 0.42), 0.4, 0.34) if var == "peepal" else (8, (0.46, 0.3), 0.5, 0.42)
        k = 0
        while len(B) < n and k < 400:
            k += 1; p = Vector((R.uniform(-1, 1), R.uniform(-1, 1), R.uniform(-1, 1)))
            if p.length > 1: continue
            q = Vector((p.x * ex[0], p.y * ex[0], b + 0.04 + p.z * ex[1]))
            if any((q - c).length < rh * 0.75 for c, _ in B): continue
            add(q.x, q.y, q.z, rh * R.uniform(0.9, 1.08), rv * R.uniform(0.9, 1.08))
    else:                                                     # badam: pagoda tiers
        for z, rr, n, rh in ((b - 0.38, 0.6, 5, 0.4), (b + 0.05, 0.46, 4, 0.37), (b + 0.45, 0.2, 2, 0.3)):
            a0 = R.random() * TAU
            for k in range(n):
                a = a0 + TAU * k / n; add(rr * math.cos(a), rr * math.sin(a), z + R.uniform(-0.04, 0.04), rh, 0.2)
    # fit the clump cloud to the greybox crown ellipsoid (radius 1, vertical CR) so silhouettes keep their volume
    hx = max(math.hypot(c.x, c.y) + r.x for c, r in B)
    z0, z1 = min(c.z - r.z for c, r in B), max(c.z + r.z for c, r in B)
    lo, hi = b - CR * 0.85, b + CR
    sh, sv = 0.97 / hx, (hi - lo) / (z1 - z0)
    return [(Vector((c.x * sh, c.y * sh, lo + (c.z - z0) * sv)), Vector((r.x * sh, r.y * sh, r.z * sv))) for c, r in B]

def build_broadleaf(bm, var, b, R):
    uvl = _uvl(bm); tr = 0.075 * (1.2 if var in ("banyan", "raintree") else 1.0)
    blobs = crown_layout(var, b, R)
    low = min(c.z - r.z * 0.5 for c, r in blobs)
    fork = {"raintree": 0.5, "gulmohar": 0.6, "banyan": 0.55, "peepal": 0.75, "mango": 0.55, "badam": 0.85}[var] * low
    lean = Vector((R.uniform(-0.05, 0.05), R.uniform(-0.05, 0.05), 0)); F = Vector((0, 0, fork)) + lean
    w = Vector((R.uniform(-0.02, 0.02), R.uniform(-0.02, 0.02), 0))
    tube(bm, uvl, [Vector((0, 0, 0)), Vector((0, 0, fork * 0.35)) + lean * 0.25 + w, Vector((0, 0, fork * 0.7)) + lean * 0.65, F],
         [tr * 1.4, tr * 1.05, tr * 0.95, tr * 0.85], 7, 0, vlen=0.5)
    if var == "banyan":                                       # fused secondary stems
        for k in range(2):
            a = R.random() * TAU; o = Vector((math.cos(a), math.sin(a), 0)) * tr * 1.3
            tube(bm, uvl, [o, o * 0.6 + Vector((0, 0, fork * 0.6)), F * 0.95], [tr * 0.7, tr * 0.55, tr * 0.4], 5, 0, vlen=0.5)
    if var in ("peepal", "badam", "mango"):
        tube(bm, uvl, [F, Vector((lean.x, lean.y, b + 0.25))], [tr * 0.75, tr * 0.2], 6, 0, vlen=0.5)
    order = sorted(range(len(blobs)), key=lambda i: math.atan2(blobs[i][0].y, blobs[i][0].x))
    nb = 4 if var != "badam" else 5
    mains = [order[int(k * len(order) / nb)] for k in range(nb)]
    mids = []
    for i in mains:
        c = blobs[i][0]; T = Vector((c.x * 0.85, c.y * 0.85, c.z - 0.08)); M = F + (T - F) * 0.5 + Vector((0, 0, 0.1))
        tube(bm, uvl, [F, M, T], [tr * 0.65, tr * 0.42, tr * 0.14], 6, 0, vlen=0.5); mids.append(M)
    for i, (c, r) in enumerate(blobs):
        if i in mains: continue
        M = min(mids, key=lambda m: (m - c).length)
        tube(bm, uvl, [M, c * 0.92 + Vector((0, 0, -0.04))], [tr * 0.28, tr * 0.07], 4, 0, vlen=0.5)
    mi = 1; nfl = 12 if var == "gulmohar" else 8
    for c, r in blobs:
        blob(bm, uvl, R, c, r, mi, jit=0.16 if var != "mango" else 0.12)
        flakes(bm, uvl, R, c, r, nfl, 0.09 if var != "gulmohar" else 0.075, mi)
    if var == "banyan":                                       # aerial prop roots
        for k in range(7):
            a = R.random() * TAU; rr = R.uniform(0.25, 0.6); x, y = rr * math.cos(a), rr * math.sin(a); z0 = low + 0.06
            tube(bm, uvl, [Vector((x, y, z0)), Vector((x + R.uniform(-0.02, 0.02), y + R.uniform(-0.02, 0.02), z0 * 0.5)), Vector((x, y, 0.0))],
                 [0.012, 0.016, 0.026], 4, 0, vlen=0.5)
    fit_radius(bm, 1.0)

# ================================================================== palms, araucaria, bushes
PALM_H, PALM_R = 10.0, 2.4

def build_palm(bm, var, R):
    uvl = _uvl(bm); lean = (0.4, 0.9)[var]; pts, rad = [], []
    for k in range(9):
        t = k / 8; pts.append(Vector((lean * t * t + 0.06 * math.sin(t * 7 + var), 0, PALM_H * t)))
        rad.append(0.17 - 0.045 * t + max(0.0, 0.09 * (1 - t * 5)))
    tube(bm, uvl, pts, rad, 7, 0, vlen=1.0)
    top = pts[-1]; d = (pts[-1] - pts[-2]).normalized()
    tube(bm, uvl, [top - d * 0.6, top + d * 0.3], [0.15, 0.1], 7, 1, vlen=1.0, cap_top=True)
    for k in range(6):                                        # coconut cluster
        a = TAU * k / 6 + R.uniform(-0.3, 0.3)
        c = top + Vector((math.cos(a) * 0.2, math.sin(a) * 0.2, -0.35 + R.uniform(-0.1, 0.1)))
        vs = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.12, matrix=Matrix.Translation(c))["verts"]
        fs = _faces_of(vs); _set(fs, 1, True); _boxuv(fs, uvl, 0.5, (0.5, 0.5))
    nf = 18; a0 = R.random() * TAU
    for k in range(nf):
        az = a0 + TAU * k / nf + R.uniform(-0.15, 0.15); elev = R.uniform(-0.5, 0.8) if k % 3 else R.uniform(-0.9, -0.2)
        L = R.uniform(2.2, 2.75); hd = Vector((math.cos(az), math.sin(az), 0)); sv = Vector((-math.sin(az), math.cos(az), 0))
        ts = [i / 10 for i in range(11)]
        spine = [bm.verts.new(top + hd * (L * t * math.cos(elev)) + Vector((0, 0, L * t * math.sin(elev) - 0.5 * L * t * t)))
                 for t in ts]
        for i in range(10):
            t = (i + 0.5) / 10; ll = (0.12 + 0.8 * math.sin(math.pi * min(1.0, t * 1.1)) ** 0.8) * R.uniform(0.9, 1.05)
            a, bv = spine[i], spine[i + 1]; mid = (a.co + bv.co) / 2; fd = (bv.co - a.co).normalized()
            for s in (-1, 1):
                tip = bm.verts.new(mid + sv * s * ll * 0.8 + fd * ll * 0.35 + Vector((0, 0, -ll * 0.45)))
                f = bm.faces.new((a, bv, tip) if s > 0 else (bv, a, tip)); f.material_index = 1; f.smooth = True
                for l, uv in zip(f.loops, ((0.0, t), (0.0, t + 0.1), (1.0, t + 0.05)) if s > 0 else ((0.0, t + 0.1), (0.0, t), (1.0, t + 0.05))):
                    l[uvl].uv = uv
    fit_radius(bm, PALM_R)

ARAU_H, ARAU_R = 17.0, 2.6

def build_araucaria(bm, R):
    uvl = _uvl(bm)
    tube(bm, uvl, [Vector((0, 0, z)) for z in (0, 4, 8, 12, 15, ARAU_H + 0.4)], [0.26, 0.21, 0.16, 0.1, 0.06, 0.02], 6, 0, vlen=1.0)
    z, tier = 2.6, 0
    while z < ARAU_H - 0.5:
        u = (ARAU_H - z) / (ARAU_H - 2.6); Lb = ARAU_R * (0.22 + 0.78 * u ** 0.75)
        for k in range(5):
            a = TAU * k / 5 + tier * 0.63 + R.uniform(-0.15, 0.15); hd = Vector((math.cos(a), math.sin(a), 0)); l = Lb * R.uniform(0.85, 1.05)
            P = Vector((0, 0, z))
            tube(bm, uvl, [P, P + hd * l * 0.55 + Vector((0, 0, -0.08)), P + hd * l + Vector((0, 0, 0.18))], [0.2, 0.16, 0.05], 4, 1, vlen=0.6)
        z += 0.85 + R.uniform(-0.08, 0.08); tier += 1
    fit_radius(bm, ARAU_R)

def build_bush(bm, var, R):
    uvl = _uvl(bm); B = []
    n = 6 if var == 0 else 8
    for k in range(n):
        a = TAU * k / n + R.uniform(-0.3, 0.3); rr = R.uniform(0.3, 0.5) if var == 0 else R.uniform(0.35, 0.55)
        z = R.uniform(0.45, 0.6) if var == 0 else R.uniform(0.3, 0.65)
        B.append((Vector((rr * math.cos(a), rr * math.sin(a), z)), Vector((0.5, 0.5, 0.42 if var == 0 else 0.36))))
    B.append((Vector((0, 0, 0.62)), Vector((0.45, 0.45, 0.38))))
    for c, r in B:
        blob(bm, uvl, R, c, r, 0, jit=0.18, flat=0.9, uvsize=0.5); flakes(bm, uvl, R, c, r, 10, 0.08, 0, flat=0.9)
    fit_radius(bm, 1.0)

# ================================================================== street lights, signals
def build_lamp(bm, kind, h):
    uvl = _uvl(bm)
    if kind == "pole":
        rb, rt, reach, hl, hw, ht, arm_r = 0.11, 0.06, 1.7, 0.72, 0.32, 0.1, 0.045
        tube(bm, uvl, [Vector((0, 0, 0)), Vector((0, 0, 0.55))], [0.16, 0.15], 8, 0, smooth=False, cap_top=True)
    else:
        rb, rt, reach, hl, hw, ht, arm_r = 0.065, 0.048, 0.95, 0.46, 0.22, 0.08, 0.032
    tube(bm, uvl, [Vector((0, 0, 0)), Vector((0, 0, h * 0.5)), Vector((0, 0, h - 0.2))], [rb, (rb + rt) / 2, rt], 8, 0, smooth=False, cap_top=True)
    P0, P1, P2, P3 = Vector((0, 0, h - 0.7)), Vector((0, 0, h + 0.15)), Vector((reach * 0.55, 0, h + 0.2)), Vector((reach, 0, h + 0.12))
    bz = lambda t: P0 * (1 - t) ** 3 + P1 * 3 * t * (1 - t) ** 2 + P2 * 3 * t * t * (1 - t) + P3 * t ** 3
    tube(bm, uvl, [bz(i / 7) for i in range(8)], [arm_r * (1 - 0.25 * i / 7) for i in range(8)], 6, 0, vlen=1.0)
    hc = P3 + Vector((hl * 0.42, 0, -0.01))
    fs = box(bm, uvl, hc, (hl, hw, ht), 1)
    for v in {v for f in fs for v in f.verts}:                # taper the head towards its nose
        if v.co.x > hc.x + 0.1: v.co.y *= 0.82; v.co.z += 0.01
    z = hc.z - ht / 2 - 0.004
    q = [bm.verts.new(Vector((hc.x + sx * hl * 0.38, sy * hw * 0.36, z))) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    f = bm.faces.new(q); f.normal_update()
    if f.normal.z > 0: f.normal_flip()
    f.material_index = 2

def build_signal(bm, lit):
    uvl = _uvl(bm)
    tube(bm, uvl, [Vector((0, 0, 0)), Vector((0, 0, 4.3))], [0.075, 0.065], 8, 0, smooth=False, cap_top=True)
    for s in (1, -1):
        hc = Vector((s * 0.24, 0, 3.55)); box(bm, uvl, hc, (0.28, 0.34, 1.02), 0)
        for k, z in enumerate((3.87, 3.55, 3.23)):
            mi = 1 if (lit == "red" and k == 0) else 2 if (lit == "green" and k == 2) else 0
            disc(bm, Vector((s * (0.24 + 0.145), 0, z)), 0.1, Vector((s, 0, 0)), 10, mi)
            box(bm, uvl, Vector((s * (0.24 + 0.2), 0, z + 0.11)), (0.13, 0.24, 0.02), 0)   # visor

# ================================================================== props
def build_tank(bm, r, h, stand):
    uvl = _uvl(bm); z0 = 0.6 if stand else 0.0; seg = 12
    prof = [(r * 0.92, 0), (r, 0.06), (r, 0.32 * h), (r * 0.96, 0.34 * h), (r, 0.36 * h), (r, 0.66 * h), (r * 0.96, 0.68 * h), (r, 0.7 * h),
            (r, 0.88 * h), (r * 0.76, 0.98 * h), (r * 0.36, h), (r * 0.36, h + 0.07)]
    rings = [[bm.verts.new(Vector((pr * math.cos(TAU * j / seg), pr * math.sin(TAU * j / seg), z0 + pz))) for j in range(seg)] for pr, pz in prof]
    bot, top = bm.verts.new(Vector((0, 0, z0))), bm.verts.new(Vector((0, 0, z0 + h + 0.09)))
    for i in range(len(rings) - 1):
        for j in range(seg):
            bm.faces.new((rings[i][j], rings[i][(j + 1) % seg], rings[i + 1][(j + 1) % seg], rings[i + 1][j]))
    for j in range(seg):
        bm.faces.new((rings[0][(j + 1) % seg], rings[0][j], bot)); bm.faces.new((rings[-1][j], rings[-1][(j + 1) % seg], top))
    for f in bm.faces: f.material_index = 0; f.smooth = True
    if stand:
        box(bm, uvl, Vector((0, 0, 0.56)), (2 * r + 0.15, 2 * r + 0.15, 0.08), 1)
        for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            box(bm, uvl, Vector((sx * r * 0.85, sy * r * 0.85, 0.26)), (0.07, 0.07, 0.52), 1)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

def build_tarp(bm):
    uvl = _uvl(bm); nx, ny = 8, 6
    vs = [[bm.verts.new(Vector((-0.5 + i / nx, j / ny, 0.03 + 0.035 * math.sin(7.0 * i / nx + 3.0 * j / ny) * math.sin(5.0 * j / ny + 1.0))))
           for i in range(nx + 1)] for j in range(ny + 1)]
    for j in range(ny):
        for i in range(nx):
            f = bm.faces.new((vs[j][i], vs[j][i + 1], vs[j + 1][i + 1], vs[j + 1][i])); f.material_index = 0; f.smooth = True
    _boxuv(bm.faces, uvl, 1.0)

def build_bin(bm):
    uvl = _uvl(bm)
    box(bm, uvl, Vector((0, 0, 0.49)), (0.5, 0.6, 0.86), 0, taper_top=(1.14, 1.18))
    box(bm, uvl, Vector((0, -0.02, 0.95)), (0.62, 0.78, 0.06), 0)
    for sx in (-1, 1): cyl(bm, uvl, Vector((sx * 0.23, -0.3, 0.1)), 0.1, 0.05, 8, 0, axis="X")

def build_feeder(bm):
    uvl = _uvl(bm)
    box(bm, uvl, Vector((0, 0, 0.12)), (1.15, 0.58, 0.24), 1)
    box(bm, uvl, Vector((0, 0, 0.86)), (1.0, 0.45, 1.24), 0)
    box(bm, uvl, Vector((0, 0, 1.51)), (1.1, 0.55, 0.06), 0)
    box(bm, uvl, Vector((0, 0.232, 0.88)), (0.02, 0.01, 0.9), 0)               # door split

def build_bench(bm):
    uvl = _uvl(bm)
    for sx in (-1, 1):
        box(bm, uvl, Vector((sx * 0.68, 0.02, 0.21)), (0.1, 0.42, 0.42), 0)
        box(bm, uvl, Vector((sx * 0.68, -0.2, 0.68)), (0.1, 0.07, 0.5), 0)
    box(bm, uvl, Vector((0, 0.02, 0.455)), (1.75, 0.44, 0.07), 0)
    box(bm, uvl, Vector((0, -0.22, 0.8)), (1.75, 0.06, 0.26), 0)

def build_bollard(bm):
    uvl = _uvl(bm)
    tube(bm, uvl, [Vector((0, 0, 0)), Vector((0, 0, 0.8)), Vector((0, 0, 0.9)), Vector((0, 0, 0.95))], [0.12, 0.11, 0.08, 0.02], 8, 0, smooth=True)

# ---------------------------------------------------------------- lane dressing (one atlas material, gen_L3_lane.png)
def _reg(faces, uvl, reg, ins=0.012):
    """Map each face (planar-projected, aspect kept) into an atlas region."""
    u0, v0, u1, v1 = reg if isinstance(reg, tuple) else LANE_REG[reg]
    for f in faces:
        f.normal_update(); n = f.normal; ax = max(range(3), key=lambda i: abs(n[i]))
        pts = [(l.vert.co.y, l.vert.co.z) if ax == 0 else (l.vert.co.x, l.vert.co.z) if ax == 1 else (l.vert.co.x, l.vert.co.y) for l in f.loops]
        a0, b0 = min(p[0] for p in pts), min(p[1] for p in pts)
        sp = max(max(p[0] for p in pts) - a0, max(p[1] for p in pts) - b0, 1e-6)
        for l, (a, b) in zip(f.loops, pts):
            l[uvl].uv = (u0 + ins + (a - a0) / sp * (u1 - u0 - 2 * ins), v0 + ins + (b - b0) / sp * (v1 - v0 - 2 * ins))

def _pot(bm, uvl, R, c, s, plant):
    prof = ((0.12, 0.0), (0.16, 0.22), (0.19, 0.25), (0.18, 0.29))
    _reg(tube(bm, uvl, [c + Vector((0, 0, z * s)) for _, z in prof], [r * s for r, _ in prof], 8, 0), uvl, "terracotta")
    _reg([disc(bm, c + Vector((0, 0, 0.26 * s)), 0.17 * s, Vector((0, 0, 1)), 8, 0)], uvl, "soil")
    top = c + Vector((0, 0, 0.27 * s))
    if plant == "tulsi":
        _reg(blob(bm, uvl, R, top + Vector((0, 0, 0.24 * s)), Vector((0.16, 0.16, 0.27)) * s, 0, jit=0.18, flat=0.7), uvl, "tulsi")
    elif plant == "leaf":
        _reg(blob(bm, uvl, R, top + Vector((0, 0, 0.17 * s)), Vector((0.27, 0.27, 0.2)) * s, 0, jit=0.2, flat=0.6), uvl, "leaf")
    else:                                                     # marigold: leafy mound with orange heads
        _reg(blob(bm, uvl, R, top + Vector((0, 0, 0.13 * s)), Vector((0.2, 0.2, 0.15)) * s, 0, jit=0.18, flat=0.6), uvl, "leaf")
        for k in range(6):
            a = TAU * k / 6 + R.uniform(-0.3, 0.3); rr = R.uniform(0.05, 0.13) * s
            p = top + Vector((rr * math.cos(a), rr * math.sin(a), (0.26 - rr * 0.6) * s))
            _reg(_faces_of(bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.045 * s, matrix=Matrix.Translation(p))["verts"]), uvl, "marigold")

POTS = (((0.0, 1.25),), ((-0.2, 1.0), (0.22, 0.85)), ((-0.38, 0.8), (0.02, 1.1), (0.4, 0.75)), ((-0.18, 1.2), (0.24, 0.95)))
POT_HW = (0.26, 0.42, 0.6, 0.44)

def build_pots(bm, var, R):
    uvl = _uvl(bm)
    for x, s in POTS[var]: _pot(bm, uvl, R, Vector((x, R.uniform(-0.03, 0.03), 0)), s, R.choice(("leaf", "tulsi", "marigold")))

def _drum(bm, uvl, c, r, h, reg):
    zs = (0, .03, .3, .33, .36, .64, .67, .7, .97, 1.0); ks = (0.96, 1, 1, 1.035, 1, 1, 1.035, 1, 1, 0.95)
    _reg(tube(bm, uvl, [c + Vector((0, 0, z * h)) for z in zs], [r * k for k in ks], 12, 0, smooth=True, cap_top=True), uvl, reg)
    _reg(cyl(bm, uvl, c + Vector((r * 0.45, r * 0.2, h + 0.015)), 0.035, 0.03, 6, 0), uvl, reg)

DRUM_HW = (0.3, 0.62)

def build_drums(bm, var):
    uvl = _uvl(bm)
    if var == 0: _drum(bm, uvl, Vector((0, 0, 0)), 0.29, 0.88, "drum_blue")
    else: _drum(bm, uvl, Vector((-0.31, 0, 0)), 0.29, 0.88, "drum_blue"); _drum(bm, uvl, Vector((0.32, 0.02, 0)), 0.27, 0.78, "drum_black")

LINE_L = (3.0, 4.5, 6.0, 7.5, 9.0)
def line_sag(L): return 0.025 * L + 0.05
CLOTH_DROP = 0.9

def build_line(bm, L, R):
    """Clothesline along local +X from 0 to L at z=0 (attachment height), sagging wire + hanging cloths (bottom >= -(sag+0.92))."""
    uvl = _uvl(bm); sag = line_sag(L)
    y = lambda x: -sag * (1 - (2 * x / L - 1) ** 2)
    _reg(tube(bm, uvl, [Vector((L * i / 12, 0, y(L * i / 12))) for i in range(13)], [0.009] * 13, 3, 0, smooth=False), uvl, "wire")
    x = R.uniform(0.3, 0.7)
    while True:
        w = R.uniform(0.35, 0.95)
        if x + w > L - 0.3: break
        if R.random() < 0.82:
            d = R.uniform(0.4, CLOTH_DROP); k = R.randrange(8); bow = R.uniform(-0.06, 0.06)
            u0, v0, u1, v1 = k / 8 + 0.008, 0.5 + 0.008, (k + 1) / 8 - 0.008, 1.0 - 0.008
            rows = []
            for q in (0.0, 0.5, 1.0):
                rows.append([bm.verts.new(Vector((xx, bow * math.sin(math.pi * q) * (1.0 if q < 1 else 0.6), y(xx) - 0.01 - d * q))) for xx in (x, x + w)])
            for q in range(2):
                f = bm.faces.new((rows[q][0], rows[q + 1][0], rows[q + 1][1], rows[q][1]))
                for l, (a, b) in zip(f.loops, ((0, q), (0, q + 1), (1, q + 1), (1, q))):
                    l[uvl].uv = (u0 + a * (u1 - u0), v1 - b * 0.5 * (v1 - v0))
        x += w + R.uniform(0.04, 0.35)

def _beads(bm, uvl, pts, r):
    for i, p in enumerate(pts):
        _reg(_faces_of(bmesh.ops.create_icosphere(bm, subdivisions=1, radius=r, matrix=Matrix.Translation(p))["verts"]), uvl,
             "leaf" if i % 9 == 4 else "marigold")

def _swag(a, b, sag, step=0.05):
    n = max(2, int((a - b).length * 1.3 / step))
    return [a + (b - a) * (i / n) + Vector((0, 0, -sag * (1 - (2 * i / n - 1) ** 2))) for i in range(n + 1)]

def build_garland(bm, kind):
    """Marigold strings for a wayside cross (front = local +Y) or a box shrine's front face."""
    uvl = _uvl(bm); pts = []
    if kind == "cross":
        y, z = 0.15, 2.78
        pts += _swag(Vector((-0.56, y, z)), Vector((0.56, y, z)), 0.42)
        for sx in (-1, 1): pts += [Vector((sx * 0.56, y, z - 0.05 * k)) for k in range(1, 8)]
        pts += [Vector((0.2 * math.cos(TAU * k / 26), 0.2 * math.sin(TAU * k / 26), 1.62 + 0.04 * math.sin(TAU * k / 26))) for k in range(26)]
        pts += [Vector((-0.4 + 0.1 * k, 0.5, 1.14)) for k in range(9)]           # loose heads on the plinth front edge
    else:
        y, z = 0.745, 2.28
        pts += _swag(Vector((-0.84, y, z)), Vector((0.0, y, z)), 0.3) + _swag(Vector((0.0, y, z)), Vector((0.84, y, z)), 0.3)[1:]
        for sx in (-1, 1): pts += [Vector((sx * 0.84, y, z - 0.05 * k)) for k in range(1, 11)]
    _beads(bm, uvl, pts, 0.034)

# ================================================================== placement helpers (game x/z)
class _Grid:
    def __init__(s, cell=8.0): s.c = cell; s.d = {}
    def add(s, item, xs, zs):
        for i in range(int(min(xs) // s.c), int(max(xs) // s.c) + 1):
            for j in range(int(min(zs) // s.c), int(max(zs) // s.c) + 1): s.d.setdefault((i, j), []).append(item)
    def at(s, x, z): return s.d.get((int(x // s.c), int(z // s.c)), ())

def _in_tri(x, z, t):
    (ax, az), (bx, bz), (cx, cz) = t
    d1 = (x - bx) * (az - bz) - (ax - bx) * (z - bz); d2 = (x - cx) * (bz - cz) - (bx - cx) * (z - cz); d3 = (x - ax) * (cz - az) - (cx - ax) * (z - az)
    return not ((d1 < 0 or d2 < 0 or d3 < 0) and (d1 > 0 or d2 > 0 or d3 > 0))

_BOX_F = ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7))

class Obstacles:
    """Greybox kits, landmarks (shrines, churches) and compound walls/fences as world BVHs, plus L2 facade relief when
    stacked. Thin (<= 0.16 m) kit slabs are walkable ground that props stand on (ground_y)."""
    def __init__(s):
        import numpy as np
        s.solid, s.ground, s.facade = [], [], []
        for o in bpy.data.objects:
            if o.type != "MESH" or not len(o.data.polygons): continue
            if o.hide_render or "superseded_by" in o: continue           # e.g. greybox walls rebuilt by L2_gates with openings
            cols = {c.name for c in o.users_collection}
            if "L2_Facades" in cols:
                s.facade.append(s._entry(o, np)); continue
            if "L2_Gates" in cols:                                      # rebuilt wall runs + gate leaves (openings stay open)
                s.solid.append(s._entry(o, np)); continue
            if re.match(r"^L\d_", o.name): continue
            if not (o.name.startswith("kit_") or cols & {"Kits", "Landmarks"} or re.search(r"wall|fence", o.name, re.I)): continue
            e = s._entry(o, np)
            (s.ground if e[1].z - e[0].z <= 0.16 else s.solid).append(e)
    @staticmethod
    def _entry(o, np):
        me = o.data; co = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", co)
        mw = np.array(o.matrix_world, np.float64); co = co.reshape(-1, 3).astype(np.float64) @ mw[:3, :3].T + mw[:3, 3]
        if hasattr(me, "calc_loop_triangles"): me.calc_loop_triangles()
        t = np.empty(len(me.loop_triangles) * 3, np.int32); me.loop_triangles.foreach_get("vertices", t)
        lo, hi = Vector(co.min(0)), Vector(co.max(0))
        return (lo, hi, BVHTree.FromPolygons(co.tolist(), t.reshape(-1, 3).tolist()), (hi.x - lo.x) * (hi.y - lo.y), o.name)
    def hit(s, x, z, hx, hy=None, y0=0.0, h=2.2, rz=0.0, margin=0.3):
        """Name of the first obstacle met by the prop box (game centre x,z; half sizes hx along local X, hy; Blender
        rotation rz) grown by `margin` (0.05 against L2 facades), else None."""
        hy = hx if hy is None else hy; c = V(x, z, 0); cs, sn = math.cos(rz), math.sin(rz)
        def query(m):
            ax, ay = hx + m, hy + m; ex, ey = abs(cs) * ax + abs(sn) * ay, abs(sn) * ax + abs(cs) * ay
            z0, z1 = y0 + 0.02, y0 + h + m
            P = [Vector((c.x + cs * sx * ax - sn * sy * ay, c.y + sn * sx * ax + cs * sy * ay, zz)) for zz in (z0, z1)
                 for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            return Vector((c.x - ex, c.y - ey, z0)), Vector((c.x + ex, c.y + ey, z1)), P
        for ents, m in ((s.solid, margin), (s.facade, min(margin, 0.05))):
            lo, hi, P = query(m); qb = None
            for elo, ehi, bvh, area, nm in ents:
                if ehi.x < lo.x or elo.x > hi.x or ehi.y < lo.y or elo.y > hi.y or ehi.z < lo.z or elo.z > hi.z: continue
                if ents is s.solid and area <= 30: return nm
                if qb is None: qb = BVHTree.FromPolygons(P, _BOX_F)
                if qb.overlap(bvh): return nm
                if ents is s.solid:
                    p = Vector((c.x, c.y, (lo.z + hi.z) / 2))
                    if bvh.ray_cast(p, Vector((0, 0, 1)))[0] is not None:
                        q = bvh.find_nearest(p)
                        if q[0] is not None and (p - q[0]).dot(q[1]) < 0: return nm
        return None
    def ground_y(s, x, z, r=0.0):
        y = 0.0
        for px, pz in [(x, z)] + [(x + r * math.cos(a), z + r * math.sin(a)) for a in (0, 1.571, 3.142, 4.712)]:
            c = V(px, pz, 0)
            for lo, hi, bvh, a, nm in s.ground:
                if lo.x <= c.x <= hi.x and lo.y <= c.y <= hi.y:
                    loc = bvh.ray_cast(Vector((c.x, c.y, hi.z + 1.0)), Vector((0, 0, -1)))[0]
                    if loc is not None: y = max(y, loc.z + 0.005)
        return y

class Site:
    """Spatial checks: carriageway, building footprints, clearance to trunks/lamps/placed props, kit/landmark/wall BVHs."""
    def __init__(s, obs):
        s.obs = obs; s.road = _Grid(); s.bld = _Grid(); s.pts = _Grid(4.0)
        for t in S["roads"]["carriageway"]: s.road.add(t, [p[0] for p in t], [p[1] for p in t])
        for b in S["buildings"]: s.bld.add(b["fp"], [p[0] for p in b["fp"]], [p[1] for p in b["fp"]])
        for t in S["trees"] + K["trees"]: s.occupy(t["xz"][0], t["xz"][1], 0.6)
        for l in S["lights"]: s.occupy(l["xz"][0], l["xz"][1], 0.3)
        s.acc = _Grid(8.0); s.rejected_near_access = 0             # entrances/gates registered by L2 (C.add_access)
        for p in C.access_points():
            h = math.radians(p["heading_deg"]); nx, nz = -math.sin(h), -math.cos(h); e = p["width"] / 2 + 4.0
            for d in (0.0, 2.0, 4.0):
                ax, az = p["x"] + nx * d, p["z"] + nz * d; s.acc.add(1, [ax - e, ax + e], [az - e, az + e])
    def near_access(s, x, z, clear=1.5):
        """C.near_access (entrance + its 4 m apron), grid-prefiltered so props far from any access point skip the scan."""
        return bool(s.acc.at(x, z)) and C.near_access(x, z, clear)
    def keep_clear(s, x, z, r=0.0):
        if s.near_access(x, z, 1.5 + min(r, 1.0)): s.rejected_near_access += 1; return False
        return True
    def occupy(s, x, z, r): s.pts.add((x, z, r), [x - r, x + r], [z - r, z + r])
    def _probe(s, x, z, r): return [(x, z)] + [(x + r * math.cos(a), z + r * math.sin(a)) for a in (0, 1.571, 3.142, 4.712)]
    def on_road(s, x, z, r=0.0): return any(_in_tri(px, pz, t) for px, pz in s._probe(x, z, r) for t in s.road.at(px, pz))
    def in_bld(s, x, z, r=0.0): return any(inside((px, pz), fp) for px, pz in s._probe(x, z, r) for fp in s.bld.at(px, pz))
    def crowded(s, x, z, r, gap=0.3):
        return any(math.hypot(x - a, z - b) < r + c + gap for a, b, c in {q for i in (-1, 0, 1) for j in (-1, 0, 1) for q in s.pts.at(x + 4 * i, z + 4 * j)})
    def free(s, x, z, r, gap=0.3, h=2.2):
        return (not s.on_road(x, z, r) and not s.in_bld(x, z, r) and not s.crowded(x, z, r, gap) and not s.obs.hit(x, z, r, h=h)
                and s.keep_clear(x, z, r))

def rz_front(fx, fz):
    """Z rotation that turns the prop's local +Y (front) to face game direction (fx, fz)."""
    return math.atan2(-fz, fx) - math.pi / 2

def _area(fp): return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(fp, fp[1:] + fp[:1]))) / 2

# ================================================================== lane dressing placement (Ranwar core)
LANE_HW = ("residential", "living_street", "service", "footway", "pedestrian", "path", "unclassified", "steps")
MAIN_HW = ("primary", "secondary", "tertiary")
LANE_R, LANE_CAP, LINE_CAP, WALK = 240.0, 320, 36, 1.8

def _seg_d(x, z, a, b):
    dx, dz = b[0] - a[0], b[1] - a[1]; L2 = dx * dx + dz * dz or 1e-9
    t = max(0.0, min(1.0, ((x - a[0]) * dx + (z - a[1]) * dz) / L2)); return math.hypot(x - a[0] - t * dx, z - a[1] - t * dz)

class _SegIdx:
    """Gap from a point to the edge of the nearest road of the given kinds (exact within ~8 m, else 99)."""
    def __init__(s, hws):
        s.g = _Grid(16.0)
        for l in S["road_lines"]:
            if l["hw"] not in hws: continue
            for a, b in zip(l["xz"], l["xz"][1:]):
                s.g.add((tuple(a), tuple(b), l["w"]), [min(a[0], b[0]) - 8, max(a[0], b[0]) + 8], [min(a[1], b[1]) - 8, max(a[1], b[1]) + 8])
    def gap(s, x, z): return min((_seg_d(x, z, a, b) - w / 2 for a, b, w in set(s.g.at(x, z))), default=99.0)

def lane_dressing(M, site, obs, put, info):
    """Seeded Ranwar lane clutter: potted plants / water drums against walls (beside L2 door steps when stacked), clotheslines
    across lanes, marigold strings on the wayside shrines. Keeps a 1.8 m walking strip, out of footprints and kits."""
    R = rng("L3_lane"); B = S["buildings"]
    cross = [s_ for s_ in S["shrines"] if s_["kind"] == "cross"]
    core = (sum(s_["xz"][0] for s_ in cross) / len(cross), sum(s_["xz"][1] for s_ in cross) / len(cross))
    lanes, mains = _SegIdx(LANE_HW), _SegIdx(MAIN_HW)
    bg = _Grid()
    for i, b in enumerate(B): bg.add(i, [p[0] for p in b["fp"]], [p[1] for p in b["fp"]])
    def bld_at(x, z):
        for i in bg.at(x, z):
            if inside((x, z), B[i]["fp"]): return i
        return None
    lm = (M["lane"],); out = {"pots": 0, "drums": 0, "clotheslines": 0, "garlands": 0, "door_sites": 0}

    # marigold strings on the shrines, facing the nearer street side
    gm = {k: unit_mesh("L3_garland_%s" % k, lambda bm, k=k: build_garland(bm, k), lm) for k in ("cross", "box")}
    for i, sh in enumerate(S["shrines"]):
        x, z = sh["xz"]; g = [min(lanes.gap(x, z + sg * 2.5), mains.gap(x, z + sg * 2.5)) for sg in (-1, 1)]
        put(gm["cross" if sh["kind"] == "cross" else "box"], "L3_garland_%02d" % i, x, z, 0.0, rz_front(0, -1 if g[0] <= g[1] else 1), kind="garland")
        out["garlands"] += 1

    # building entrances registered by L2 (stacked builds): pots/drums go beside them, nudged past the access clearance
    doors = []
    for p in C.access_points(("building_door", "shop_stair_door")):
        gx, gz, w = p["x"], p["z"], p["width"]
        if math.hypot(gx - core[0], gz - core[1]) > LANE_R + 20: continue
        h = math.radians(p["heading_deg"]); nx, nz = -math.sin(h), -math.cos(h); tx, tz = -nz, nx
        doors.append((gx, gz, tx, tz, nx, nz, w))
        for k in (-0.5, 0.0, 0.5): site.occupy(gx + tx * k * w + nx * 0.3, gz + tz * k * w + nz * 0.3, 0.35)
    out["door_sites"] = len(doors)

    # lane-facing building edges around the Ranwar core
    edges = []
    for i, b in enumerate(B):
        fp = b["fp"]
        if math.hypot(sum(p[0] for p in fp) / len(fp) - core[0], sum(p[1] for p in fp) / len(fp) - core[1]) > LANE_R: continue
        for a, q in zip(fp, fp[1:] + fp[:1]):
            L = math.dist(a, q)
            if L < 2.2: continue
            tx, tz = (q[0] - a[0]) / L, (q[1] - a[1]) / L; nx, nz = tz, -tx; mx, mz = (a[0] + q[0]) / 2, (a[1] + q[1]) / 2
            if inside((mx + nx * 0.3, mz + nz * 0.3), fp): nx, nz = -nx, -nz
            if bld_at(mx + nx * 0.5, mz + nz * 0.5) is not None or lanes.gap(mx + nx * 1.5, mz + nz * 1.5) > 3.0: continue
            edges.append((i, a, L, tx, tz, nx, nz))

    why = collections.Counter()
    pot_me = [unit_mesh("L3_pots_v%d" % v, lambda bm, v=v: build_pots(bm, v, rng("L3_potmesh_%d" % v)), lm) for v in range(4)]
    drum_me = [unit_mesh("L3_drums_v%d" % v, lambda bm, v=v: build_drums(bm, v), lm) for v in range(2)]
    def try_prop(Wx, Wz, tx, tz, nx, nz, along, b0):
        drum = R.random() < 0.3; var = R.randrange(2 if drum else 4)
        hw = (DRUM_HW if drum else POT_HW)[var]; hd = 0.3 if drum else 0.25
        off = along * (b0 + hw)
        cx, cz = Wx + tx * off + nx * (0.12 + hd), Wz + tz * off + nz * (0.12 + hd)
        if any(bld_at(cx + tx * sx * hw + nx * sy * hd, cz + tz * sx * hw + nz * sy * hd) is not None for sx in (-1, 1) for sy in (-1, 1)): return "in_building"
        if mains.gap(cx, cz) < max(hw, hd) + 0.5 or lanes.gap(cx + nx * 1.2, cz + nz * 1.2) > 3.5: return "road"
        e = hw - hd; centres = [(cx + tx * k, cz + tz * k) for k in ((-e, 0.0, e) if e > 0.05 else (0.0,))]
        if any(site.crowded(px, pz, hd, 0.1) for px, pz in centres): return "crowded"
        for dd in (0.5, 1.15, WALK):                          # walking strip in front of the prop
            for lat in (-hw, 0.0, hw):
                px, pz = cx + nx * (hd + dd) + tx * lat, cz + nz * (hd + dd) + tz * lat
                if bld_at(px, pz) is not None or site.crowded(px, pz, 0.05, 0.0): return "walk_strip"
        rz = rz_front(nx, nz)
        if obs.hit(cx, cz, hw, hd, h=1.0, rz=rz): return "obstacle"
        if obs.hit(cx + nx * (hd + WALK / 2 + 0.02), cz + nz * (hd + WALK / 2 + 0.02), hw, WALK / 2, h=2.0, rz=rz, margin=0.0): return "walk_obstacle"
        if not site.keep_clear(cx, cz, hw): return "access"
        k = "drums" if drum else "pots"
        put((drum_me if drum else pot_me)[var], "L3_%s_%03d" % (k, out["pots"] + out["drums"]), cx, cz, None, rz, kind="lane_" + k, r=hw)
        for px, pz in centres: site.occupy(px, pz, hd)
        out[k] += 1
    # 1.5 m access clearance + the prop's own reach (Site.keep_clear) + 0.15 m, measured from the door edge
    cd = [("d", gx, gz, tx, tz, nx, nz, R.choice((-1, 1)), w / 2 + 1.5 + 0.15) for gx, gz, tx, tz, nx, nz, w in doors if R.random() < 0.6]
    ce = []
    for i, a, L, tx, tz, nx, nz in edges:
        m = max(1, int(L / 5))
        for k in range(m):
            if R.random() < 0.35:
                u = min(max((k + R.uniform(0.2, 0.8)) * L / m, 0.8), L - 0.8)
                ce.append(("e", a[0] + tx * u, a[1] + tz * u, tx, tz, nx, nz, 0, 0.0))
    R.shuffle(cd); R.shuffle(ce)
    for _, Wx, Wz, tx, tz, nx, nz, along, b0 in cd + ce:
        if out["pots"] + out["drums"] >= LANE_CAP: break
        why[try_prop(Wx, Wz, tx, tz, nx, nz, along, b0) or "placed"] += 1
    out["prop_tries"] = dict(why)

    # clotheslines strung across lanes between facing buildings (cloth bottoms >= 2.45 m)
    line_me = {L: unit_mesh("L3_clothesline_%g" % L, lambda bm, L=L: build_line(bm, L, rng("L3_linemesh_%g" % L)), lm) for L in LINE_L}
    tg, lg = _Grid(8.0), _Grid(8.0)
    for t in S["trees"]:
        (x, z), cr = t["xz"], t["crown_r"]
        bot = t["h"] - 2.6 if t["kind"] == "palm" else t["crown_y"] - t.get("crown_vr", CR * cr)
        tg.add((x, z, cr, bot), [x - cr, x + cr], [z - cr, z + cr])
    for t in K["trees"]:
        (x, z), cr, h = t["xz"], t["crown_r"], t["h"]
        bot = h - 2.6 if t["kind"] == "palm" else 2.0 if t["kind"] == "araucaria" else h if t["kind"] == "bush" else h - 2 * min(0.8 * cr, 0.4 * h)
        tg.add((x, z, cr, bot), [x - cr, x + cr], [z - cr, z + cr])
    for l in S["lights"]:
        (x, z), rch = l["xz"], (2.1 if l["kind"] == "pole" else 1.3)
        lg.add((x, z, rch, l["h"]), [x - rch, x + rch], [z - rch, z + rch])
    lines = []; ec = [e for e in edges if B[e[0]]["h"] >= 5]; R.shuffle(ec)
    for i, a, L, tx, tz, nx, nz in ec:
        if len(lines) >= LINE_CAP: break
        u = R.uniform(1.0, L - 1.0) if L > 2.6 else L / 2
        Wx, Wz = a[0] + tx * u + nx * 0.05, a[1] + tz * u + nz * 0.05
        s_, j = 0.25, None
        while s_ <= 9.5:
            j = bld_at(Wx + nx * s_, Wz + nz * s_)
            if j is not None: break
            s_ += 0.25
        if j is None or j == i or B[j]["h"] < 5 or s_ < 2.6: continue
        lo_, hi_ = s_ - 0.25, s_
        for _ in range(7):
            md = (lo_ + hi_) / 2
            if bld_at(Wx + nx * md, Wz + nz * md) is not None: hi_ = md
            else: lo_ = md
        d = lo_ - 0.05; Lb = min(LINE_L, key=lambda q: abs(q - d)); sx = d / Lb
        if not 0.75 <= sx <= 1.3: continue
        sag = line_sag(Lb); Hmin = 2.45 + sag + CLOTH_DROP + 0.02; Hmax = min(B[i]["h"], B[j]["h"]) - 0.6
        mx, mz = Wx + nx * d / 2, Wz + nz * d / 2
        if Hmax < Hmin or lanes.gap(mx, mz) > 1.5 or any(math.hypot(mx - p[0], mz - p[1]) < 6 for p in lines): continue
        if any(mains.gap(Wx + nx * d * k / 6, Wz + nz * d * k / 6) < 1.0 for k in range(7)): continue
        rz = math.atan2(-nz, nx); ok = None
        for H in sorted({round(R.uniform(Hmin, min(Hmax, Hmin + 0.6)), 2) for _ in range(3)}):
            bad = False
            for k in range(9):
                px, pz = Wx + nx * d * k / 8, Wz + nz * d * k / 8
                if any(math.hypot(px - x, pz - z) < 0.6 or (math.hypot(px - x, pz - z) < cr + 0.3 and bot < H + 0.5) for x, z, cr, bot in set(tg.at(px, pz))) \
                   or any(math.hypot(px - x, pz - z) < rch and lh > H - 1.5 for x, z, rch, lh in set(lg.at(px, pz))):
                    bad = True; break
            if bad: continue
            if obs.hit(mx, mz, d / 2 - 0.35, 0.35, y0=H - sag - CLOTH_DROP - 0.1, h=CLOTH_DROP + sag + 0.15, rz=rz): continue
            ok = H; break
        if ok is None: continue
        put(line_me[Lb], "L3_clothesline_%02d" % len(lines), Wx, Wz, ok, rz, scale=(sx, 1, 1), kind="clothesline")
        lines.append((mx, mz))
    out["clotheslines"] = len(lines)
    info["lane"] = out

# ================================================================== St Peter's playground block (site_st_peters.json, L1)
SITE_JSON = os.path.join(os.path.dirname(os.path.abspath(__file__)), "site_st_peters.json")
FL_H = 16.0                                  # floodlight mast height (lamp rows at the top)

def _rod(bm, uvl, a, b, r, mi, seg=4):
    return tube(bm, uvl, [Vector(a), Vector(b)], [r, r], seg, mi, smooth=False)

def _rbox(bm, uvl, c, size, mi, tilt, pivot):
    fs = box(bm, uvl, Vector(c), size, mi); vs = list({v for f in fs for v in f.verts})
    bmesh.ops.rotate(bm, verts=vs, cent=Vector(pivot), matrix=Matrix.Rotation(tilt, 3, "X"))

def build_hockey_goal(bm, w=3.66, h=2.14, d=1.2):
    """Goal mouth on local y=0 (the goal line), net box behind it (-Y), white frame (0), dark back/side boards (1)."""
    uvl = _uvl(bm); hw, bh, nd = w / 2, 0.46, d - 0.15
    for sx in (-1, 1):
        box(bm, uvl, Vector((sx * (hw + 0.025), 0, h / 2)), (0.05, 0.05, h), 0)
        box(bm, uvl, Vector((sx * (hw + 0.015), -d / 2, bh / 2)), (0.03, d, bh), 1)                     # side board
        _rod(bm, uvl, (sx * hw, 0, h), (sx * hw, -nd, h - 0.12), 0.015, 0)                               # top stays
        _rod(bm, uvl, (sx * hw, -nd, h - 0.12), (sx * hw, -d, bh), 0.015, 0)
    box(bm, uvl, Vector((0, 0, h + 0.025)), (w + 0.1, 0.05, 0.05), 0)
    box(bm, uvl, Vector((0, -d - 0.015, bh / 2)), (w + 0.06, 0.03, bh), 1)                              # backboard
    _rod(bm, uvl, (-hw, -nd, h - 0.12), (hw, -nd, h - 0.12), 0.015, 0)
    st, r = 0.22, 0.006                                                                                 # net mesh strings
    for k in range(1, int(w / st)):
        x = -hw + k * w / int(w / st)
        _rod(bm, uvl, (x, 0, h), (x, -nd, h - 0.12), r, 0, 3); _rod(bm, uvl, (x, -nd, h - 0.12), (x, -d, bh), r, 0, 3)
    for k in range(1, int(nd / st) + 1):
        t = k / (int(nd / st) + 1); _rod(bm, uvl, (-hw, -nd * t, h - 0.12 * t), (hw, -nd * t, h - 0.12 * t), r, 0, 3)
    for k in range(1, int((h - bh) / st)):
        t = k / int((h - bh) / st); y, z = -nd - (d - nd) * t, h - 0.12 + (bh - h + 0.12) * t
        _rod(bm, uvl, (-hw, y, z), (hw, y, z), r, 0, 3)
        for sx in (-1, 1): _rod(bm, uvl, (sx * hw, 0, z), (sx * hw, y, z), r, 0, 3)                    # side nets
    for k in range(1, int(d / st)):
        y = -d * k / int(d / st); top = h - 0.12 * min(1.0, -y / nd) if -y <= nd else h - 0.12 + (bh - h + 0.12) * (-y - nd) / (d - nd)
        for sx in (-1, 1): _rod(bm, uvl, (sx * hw, y, bh), (sx * hw, y, top), r, 0, 3)

def build_floodlight(bm):
    """Mast with a 2 x 3 lamp head aimed down at the pitch along +Y. Mats: metal 0, housing 1, lens 2, concrete 3."""
    uvl = _uvl(bm)
    box(bm, uvl, Vector((0, 0, 0.15)), (0.8, 0.8, 0.3), 3)
    tube(bm, uvl, [Vector((0, 0, 0.3)), Vector((0, 0, FL_H + 0.7))], [0.17, 0.09], 8, 0, cap_top=True)
    for zz in (FL_H - 0.35, FL_H + 0.45): box(bm, uvl, Vector((0, 0.3, zz)), (2.4, 0.1, 0.1), 0)
    box(bm, uvl, Vector((0, 0.15, FL_H + 0.05)), (0.12, 0.3, 0.9), 0)
    for zz in (FL_H - 0.1, FL_H + 0.7):
        for xx in (-0.8, 0.0, 0.8):
            c = (xx, 0.55, zz)
            _rbox(bm, uvl, c, (0.62, 0.3, 0.46), 1, -0.55, c)
            _rbox(bm, uvl, (xx, 0.71, zz), (0.54, 0.03, 0.38), 2, -0.55, c)

def build_hoop(bm, off=1.2, board=0.375, rim=3.05):
    """Basket centre at local origin, backboard `board` behind it (-Y), post `off` further back. Mats: post 0, white 1."""
    uvl = _uvl(bm); py = -board - off
    box(bm, uvl, Vector((0, py, 0.02)), (0.5, 0.5, 0.04), 0)
    tube(bm, uvl, [Vector((0, py, 0.0)), Vector((0, py, rim + 0.35))], [0.09, 0.08], 8, 0, cap_top=True)
    box(bm, uvl, Vector((0, (py - board) / 2, rim + 0.25)), (0.08, off, 0.08), 0)
    box(bm, uvl, Vector((0, (py - board) / 2, rim - 0.1)), (0.06, off, 0.06), 0)
    box(bm, uvl, Vector((0, -board - 0.015, rim + 0.38)), (1.8, 0.03, 1.05), 1)
    ring = [Vector((0.23 * math.cos(TAU * k / 14), 0.23 * math.sin(TAU * k / 14), rim)) for k in range(15)]
    tube(bm, uvl, ring, [0.012] * 15, 4, 0)
    _rod(bm, uvl, (0, -0.23, rim), (0, -board, rim), 0.015, 0)
    for k in range(10):                                                                            # net cords
        a = TAU * k / 10; _rod(bm, uvl, (0.23 * math.cos(a), 0.23 * math.sin(a), rim), (0.14 * math.cos(a + 0.3), 0.14 * math.sin(a + 0.3), rim - 0.42), 0.006, 1, 3)

def st_peters_site(M, site, obs, broadleaf, info):
    """Furniture from L1's site_st_peters.json: hockey goals with nets, a green chain-link fence just inside the turf
    outline (gaps at every gate L2 registered on it plus the JSON gate), floodlight masts, basketball hoops, grave slabs
    with crosses on the cemetery grid and a row of mature trees on the west edge. Every object is compact or oriented
    along its own run (L4 reads L3 mesh boxes as spawn obstacles)."""
    if not os.path.exists(SITE_JSON):
        info["st_peters_site"] = "site_st_peters.json missing"; return
    import json
    J = json.load(open(SITE_JSON, encoding="utf-8")); cS = coll("L3_StPetersSite"); R = rng("L3_stpeters"); out = {}
    def place(me, name, x, z, y, rz): instance(me, name, V(x, z, y), cS, rot=(0, 0, rz))

    # hockey goals on the goal lines, mouth facing the field
    T = J["turf"]; ty = T.get("surface_y", 0.04)
    goal_me = unit_mesh("L3_hockey_goal", build_hockey_goal, (M["white_paint"], M["lamp_housing"]))
    for k, g in enumerate(J.get("goals", [])):
        place(goal_me, "L3_site_goal_%s" % g["end"], *g["goal_line_centre_xz"], ty, rz_front(*g["facing_xz"]))
    out["goals"] = len(J.get("goals", []))

    # chain-link fence 0.3 m inside the turf outline, open at the gates on it
    F = J["fence"]; P = [tuple(p) for p in F["polyline_xz"]]
    if P[0] == P[-1]: P = P[:-1]
    cx, cz = T["centre_xz"]; n = len(P); fh = F.get("height", 3.0)
    def inward(a, b):
        L = math.dist(a, b); nx, nz = -(b[1] - a[1]) / L, (b[0] - a[0]) / L
        return (nx, nz) if (cx - a[0]) * nx + (cz - a[1]) * nz > 0 else (-nx, -nz)
    ns = [inward(P[i], P[(i + 1) % n]) for i in range(n)]; off = 0.3
    Q = [(P[i][0] + (ns[i][0] + ns[i - 1][0]) * off, P[i][1] + (ns[i][1] + ns[i - 1][1]) * off) for i in range(n)]
    gates = [(F["gate"]["centre_xz"][0], F["gate"]["centre_xz"][1], F["gate"]["width"], "json")]
    for p in C.access_points():
        if "gate" in p["kind"]: gates.append((p["x"], p["z"], p["width"], p["kind"]))
    pieces = []; gaps = []
    for i in range(n):
        a, b = Q[i], Q[(i + 1) % n]; L = math.dist(a, b); tx, tz = (b[0] - a[0]) / L, (b[1] - a[1]) / L; cut = []
        for gx, gz, gw, gk in gates:
            u = (gx - a[0]) * tx + (gz - a[1]) * tz; d = abs((gx - a[0]) * -tz + (gz - a[1]) * tx)
            if d < 2.0 and -gw / 2 < u < L + gw / 2: cut.append((u - gw / 2 - 0.3, u + gw / 2 + 0.3)); gaps.append(gk)
        cut.sort(); runs, u0 = [], 0.0
        for c0, c1 in cut:
            if c0 > u0 + 0.5: runs.append((u0, c0))
            u0 = max(u0, c1)
        if L > u0 + 0.5: runs.append((u0, L))
        for r0, r1 in runs: pieces.append((a[0] + tx * r0, a[1] + tz * r0, tx, tz, r1 - r0))
    for k, (x0, z0, tx, tz, L) in enumerate(pieces):
        bm = bmesh.new(); uvl = _uvl(bm); nb = max(1, math.ceil(L / 3.0))
        for j in range(nb + 1):
            _rod(bm, uvl, (L * j / nb, 0, 0), (L * j / nb, 0, fh), 0.04, 0, 6)
        for zz in (0.08, fh / 2, fh - 0.03): _rod(bm, uvl, (0, 0, zz), (L, 0, zz), 0.022, 0, 4)
        f = bm.faces.new([bm.verts.new(Vector(q)) for q in ((0, 0, 0.05), (L, 0, 0.05), (L, 0, fh - 0.03), (0, 0, fh - 0.03))])
        f.material_index = 1
        for l, uv in zip(f.loops, ((0, 0), (L / 2, 0), (L / 2, fh / 2), (0, fh / 2))): l[uvl].uv = uv
        o = C.obj_from_bm(bm, "L3_site_fence_%02d" % k, cS, [M["bin_green"], M["chainlink"]])
        o.location = V(x0, z0, 0.0); o.rotation_euler = (0, 0, math.atan2(-tz, tx))
    out["fence_pieces"] = len(pieces); out["fence_length_m"] = round(sum(p[4] for p in pieces), 1); out["fence_gaps"] = sorted(set(gaps))

    # floodlight masts aimed at the pitch centre
    fl_me = unit_mesh("L3_floodlight", build_floodlight, (M["lamp_metal"], M["lamp_housing"], M["lamp_lens"], M["concrete"]))
    nf, skipped, nudged = 0, [], {}
    for k, (x0, z0) in enumerate(J.get("floodlights", [])):
        dx, dz = cx - x0, cz - z0; dl = math.hypot(dx, dz) or 1.0
        for push in (0.0, 0.3, 0.6, 0.9, 1.2):                    # JSON spots sit ~0.8 m off the wall line: step inward
            x, z = x0 + dx / dl * push, z0 + dz / dl * push
            if not (site.in_bld(x, z, 0.5) or site.on_road(x, z, 0.5) or obs.hit(x, z, 0.4, h=3.0, margin=0.1)): break
        else:
            skipped.append(k); continue
        if not site.keep_clear(x, z, 0.4): skipped.append(k); continue
        if push: nudged[k] = push
        site.occupy(x, z, 0.45); place(fl_me, "L3_site_floodlight_%d" % k, x, z, ty, rz_front(cx - x, cz - z)); nf += 1
    out["floodlights"] = nf; out["floodlights_skipped"] = skipped; out["floodlights_nudged_m"] = nudged

    # basketball hoops on the school court slab
    BC = J.get("basketball_court"); out["hoops"] = 0
    if BC:
        hoop_me = unit_mesh("L3_hoop", build_hoop, (M["lamp_housing"], M["white_paint"]))
        for hp in BC.get("hoops", []):
            (bx, bz), (fx, fz) = hp["basket_xz"], hp["facing_xz"]
            place(hoop_me, "L3_site_hoop_%s" % hp["end"], bx, bz, BC["slab"]["top_y"], rz_front(fx, fz)); out["hoops"] += 1

    # cemetery: one oriented object per grave column (slab + white cross or headstone at the head end)
    CM = J.get("cemetery"); out["graves"] = 0; out["graves_in_json"] = len(CM["graves"]) if CM else 0
    if CM:
        ax, az = CM["axis_xz"]; cols = {}; key = -1; last = None
        for g in sorted(CM["graves"], key=lambda g: g["xz"][0] * -az + g["xz"][1] * ax):
            (x, z), (hx, hz) = g["xz"], g["head_xz"]; pv = x * -az + z * ax
            if last is None or pv - last > 1.0: key += 1
            last = pv; cols.setdefault(key, []).append((x, z, hx, hz))
        for ci, key in enumerate(sorted(cols)):
            gs = cols[key]; ox, oz = sum(g[0] for g in gs) / len(gs), sum(g[1] for g in gs) / len(gs)
            rz = math.atan2(-az, ax); cs, sn = math.cos(rz), math.sin(rz)
            def loc(x, z, y=0.0):
                b = V(x, z, y) - V(ox, oz, 0.0); return Vector((cs * b.x + sn * b.y, -sn * b.x + cs * b.y, y))
            bm = bmesh.new(); uvl = _uvl(bm); placed = 0
            for x, z, hx, hz in gs:
                if not site.keep_clear(x, z, 0.5): continue
                Rg = rng("L3_grave_%.2f_%.2f" % (x, z)); c = loc(x, z); hd = loc(hx, hz) - c; hd.z = 0; L = hd.length or 1.0; hd /= L
                ang = math.atan2(hd.y, hd.x) - math.pi / 2; mrot = Matrix.Rotation(ang, 3, "Z")
                def gbox(cc, sz, mi):
                    fs = box(bm, uvl, Vector((0, 0, 0)), sz, mi); vs = list({v for f in fs for v in f.verts})
                    for v in vs: v.co = mrot @ (v.co + Vector(cc)) + Vector((c.x, c.y, 0))
                ht = Rg.uniform(0.15, 0.3); gbox((0, -0.05, ht / 2), (0.92, 2.0, ht), 0)
                if Rg.random() < 0.7:
                    gbox((0, 0.82, ht + 0.5), (0.08, 0.08, 1.0), 1); gbox((0, 0.82, ht + 0.72), (0.46, 0.08, 0.08), 1)
                else:
                    gbox((0, 0.86, ht + 0.35), (0.7, 0.12, 0.7), 0)
                placed += 1
            if not placed: bm.free(); continue
            o = C.obj_from_bm(bm, "L3_site_graves_col%d" % ci, cS, [M["concrete"], M["white_paint"]])
            o.location = V(ox, oz, CM.get("surface_y", 0.02)); o.rotation_euler = (0, 0, rz); out["graves"] += placed

    # mature trees along the west edge between the turf and the parking (skipped near existing trees, gates, walls)
    TW = J.get("trees_west_edge"); out["west_trees"] = 0
    if TW:
        (x0, z0), (x1, z1) = TW["from_xz"], TW["to_xz"]; L = math.dist((x0, z0), (x1, z1))
        old = [(t["xz"][0], t["xz"][1]) for t in S["trees"] + K["trees"]]; u = 3.0; got = []
        while u <= L - 3.0:
            Rt = rng("L3_site_tree_%d" % int(u * 10)); uu = u + Rt.uniform(-1.0, 1.0)
            x, z = x0 + (x1 - x0) * uu / L, z0 + (z1 - z0) * uu / L
            if all(math.hypot(x - a, z - b) >= 6.0 for a, b in old + got) and site.free(x, z, 0.5, 0.5, h=3.0):
                r = Rt.uniform(3.0, 3.6)
                broadleaf("L3_site_tree_%02d_%%s" % len(got), 0, x, z, r, r * Rt.uniform(1.85, 2.05), Rt, col=cS)
                site.occupy(x, z, 0.6); got.append((x, z))
            u += 7.0
        out["west_trees"] = len(got)
    out["parking_fence"] = "kept: L2_gate_walls already opens parking #26 with a 3.7 m service gate; no L3 supersede"
    info["st_peters_site"] = out

# ================================================================== apply
def apply(ctx):
    M = materials()
    cT, cL, cP = coll("L3_Trees"), coll("L3_StreetLights"), coll("L3_Props")
    info = {}

    # ---------------------------------------------------------- vegetation
    def tree_me(var, bi):
        return unit_mesh("L3_tree_%s_b%d" % (var, bi), lambda bm: build_broadleaf(bm, var, BUCKETS[bi], rng("L3_treemesh_%s_%d" % (var, bi))),
                         (M["bark"], M[LEAF[var]]))
    palm_me = [unit_mesh("L3_palm_v%d" % v, lambda bm, v=v: build_palm(bm, v, rng("L3_palmmesh_%d" % v)), (M["palm_trunk"], M["frond"])) for v in (0, 1)]
    arau_me = unit_mesh("L3_araucaria", lambda bm: build_araucaria(bm, rng("L3_arau")), (M["bark"], M["leaf_dark"]))
    bush_me = [unit_mesh("L3_bush_v%d" % v, lambda bm, v=v: build_bush(bm, v, rng("L3_bushmesh_%d" % v)), (M["bougainvillea"],)) for v in (0, 1)]

    # quarter turns only: the world AABB of a plant then equals its fitted local extent (review D9 measures bbox / crown_r)
    QUARTER = lambda R: R.randrange(4) * TAU / 4
    def broadleaf(name, i, x, z, r, cy, R, var=None, col=None):
        if var is None:
            w = (0.3, 0.12, 0.16, 0.1, 0.2, 0.12) if r < 4.5 else (0.45, 0.08, 0.12, 0.25, 0.05, 0.05)
            var = R.choices(VARIANTS, weights=w)[0]
        bi = min(range(len(BUCKETS)), key=lambda k: abs(BUCKETS[k] - cy / r))
        instance(tree_me(var, bi), name % var, V(x, z), col or cT, scale=(r, r, cy / BUCKETS[bi]), rot=(0, 0, QUARTER(R)))
        return var

    groups = {}
    for o in C.objs(collection="Trees"):
        m = re.match(r"^(tree|palm)_(\d+)_(trunk|crown)$", o.name); km = re.match(r"^kitflora_(\d+)_([a-z]+)_(trunk|crown)$", o.name)
        if m: groups.setdefault(("s", int(m.group(2))), []).append(o)
        elif km: groups.setdefault(("k", int(km.group(1))), []).append(o)
    # gate aprons (L2 gates + kit gates, not doors): gate width + 1 m, 3 m deep on both sides. A tree standing in one is
    # shifted sideways along the wall by the smallest amount (<= 4 m) that clears every apron; the greybox tree stays superseded.
    gate_ap = []
    for p in C.access_points():
        if "gate" not in p["kind"]: continue
        h = math.radians(p["heading_deg"]); gate_ap.append((p["x"], p["z"], math.cos(h), -math.sin(h), -math.sin(h), -math.cos(h), (p["width"] + 1.0) / 2, p))
    def in_apron(x, z):
        for gx, gz, tx, tz, nx, nz, half, p in gate_ap:
            if abs(x - gx) > 9 or abs(z - gz) > 9: continue
            a = (x - gx) * tx + (z - gz) * tz; b = (x - gx) * nx + (z - gz) * nz
            if abs(a) <= half and abs(b) <= 3.0: return (gx, gz, tx, tz, half, a, p)
        return None
    def clear_apron(x, z):
        hit = in_apron(x, z)
        if hit is None: return x, z, None
        gx, gz, tx, tz, half, a, p = hit
        for target in sorted((half + 0.3, -half - 0.3), key=lambda v: abs(v - a)):
            d = target - a
            if abs(d) > 4.0: continue
            nx_, nz_ = x + tx * d, z + tz * d
            if in_apron(nx_, nz_) is None: return nx_, nz_, (p, round(d, 2))
        return x, z, (p, None)
    moved = []
    def note_move(label, x0, z0, x, z, mv, before):
        p, d = mv
        rec = {"tree": label, "gate": p["kind"], "gate_xz": [round(p["x"], 2), round(p["z"], 2)], "from_xz": [round(x0, 2), round(z0, 2)]}
        if d is None: rec["moved"] = False; rec["why"] = "no position within 4 m clears the apron"; moved.append(rec); return
        new = [o for o in cT.objects if o.name not in before]
        for o in new: o["orig_xy"] = [round(x0, 3), round(z0, 3)]; o["moved_from_access"] = "%s %s" % (p["kind"], p["owner"])
        rec.update(moved=True, to_xz=[round(x, 2), round(z, 2)], shift_m=d, objects=[o.name for o in new]); moved.append(rec)
    sup_obj = 0; kinds = {}
    for (src, i) in sorted(groups):
        parts = groups[(src, i)]
        for o in parts: supersede(o, "L3"); sup_obj += 1
        R = rng("L3_tree_%s_%d" % (src, i))
        t = S["trees"][i] if src == "s" else K["trees"][i]
        x0, z0 = t["xz"]; x, z, mv = clear_apron(x0, z0)
        before = {o.name for o in cT.objects} if mv else None
        if src == "s":
            if t["kind"] == "palm":
                v = R.randrange(2); r = t["crown_r"]
                instance(palm_me[v], "L3_palm_%03d" % i, V(x, z), cT, scale=(r / PALM_R, r / PALM_R, t["h"] / PALM_H), rot=(0, 0, QUARTER(R))); k = "palm"
            else:
                k = broadleaf("L3_tree_%03d_%%s" % i, i, x, z, t["crown_r"], t["crown_y"], R)
        else:
            h, r = t["h"], t["crown_r"]; nm = "L3_kitflora_%02d_%s" % (i, t["kind"])
            if t["kind"] == "palm":
                v = R.randrange(2); instance(palm_me[v], nm, V(x, z), cT, scale=(r / PALM_R, r / PALM_R, h / PALM_H), rot=(0, 0, QUARTER(R))); k = "palm"
            elif t["kind"] == "araucaria":
                instance(arau_me, nm, V(x, z), cT, scale=(r / ARAU_R, r / ARAU_R, h / ARAU_H), rot=(0, 0, QUARTER(R))); k = "araucaria"
            elif t["kind"] == "bush":
                instance(bush_me[R.randrange(2)], nm, V(x, z), cT, scale=(r, r, h), rot=(0, 0, QUARTER(R))); k = "bush"
            else:
                why = t.get("why", "").lower(); vr = min(r * 0.8, h * 0.4)
                var = "raintree" if "rain tree" in why else "banyan" if "banyan" in why else None
                k = broadleaf(nm + "_%s", i, x, z, r, h - vr, R, var)
        if mv: note_move("%s_%d" % ("scene_tree" if src == "s" else "kit_tree", i), x0, z0, x, z, mv, before)
        kinds[k] = kinds.get(k, 0) + 1
    placed = len(C.objs("L3_", "L3_Trees"))
    info["trees"] = {"greybox_plants_superseded": len(groups), "greybox_objects_superseded": sup_obj, "placed": placed, "by_kind": kinds,
                     "moved_from_access": moved}

    # ---------------------------------------------------------- street lights
    lamp_cache = {}
    def lamp_me(kind, h):
        if (kind, h) not in lamp_cache:
            lamp_cache[(kind, h)] = unit_mesh("L3_lamp_%s_%g" % (kind, h), lambda bm: build_lamp(bm, kind, h), (M["lamp_metal"], M["lamp_housing"], M["lamp_lens"]))
        return lamp_cache[(kind, h)]
    n_lamp_sup = 0
    for o in C.objs("lamp_", "StreetLights"):
        m = re.match(r"^lamp_(\d+)_", o.name)
        if not m: continue
        l = S["lights"][int(m.group(1))]
        instance(lamp_me(l["kind"], l["h"]), "L3_" + o.name, o.location.copy(), cL, scale=tuple(o.scale), rot=tuple(o.rotation_euler))
        supersede(o, "L3"); n_lamp_sup += 1
    info["lamps"] = {"greybox_superseded": n_lamp_sup, "placed": len(C.objs("L3_lamp_", "L3_StreetLights")),
                     "by_kind": {"pole": sum(1 for l in S["lights"] if l["kind"] == "pole"), "bracket": sum(1 for l in S["lights"] if l["kind"] == "bracket")}}

    # ---------------------------------------------------------- props
    bpy.context.view_layer.update()                       # earlier layers' matrix_world may still be stale
    obs = Obstacles(); site = Site(obs); cnt = {}
    def put(me, name, x, z, y=None, rz=0.0, scale=(1, 1, 1), kind=None, r=0.3):
        if y is None: y = obs.ground_y(x, z, r)                  # stand on kit paving instead of sinking into it
        instance(me, name, V(x, z, y), cP, scale=scale, rot=(0, 0, rz)); cnt[kind] = cnt.get(kind, 0) + 1

    # rooftop water tanks
    TANKS = [(0.55, 1.25), (0.72, 1.55), (0.95, 2.05)]
    tank_me = {(s, st): unit_mesh("L3_tank_%d%s" % (s, "_stand" if st else ""), lambda bm, s=s, st=st: build_tank(bm, *TANKS[s], st),
                                 (M["tank"], M["lamp_metal"]) if st else (M["tank"],)) for s in range(3) for st in (0, 1)}
    tarp_me = unit_mesh("L3_tarp", build_tarp, (M["blue_poly"],))
    n_tank_bld = 0
    for b, o in C.footprints():
        if o is None or b["roof"] != "flat" or b["type"] not in ("T3", "T4", "T5", "T6"): continue
        R = rng("L3_tank_%d" % b["way"])
        if R.random() > 0.6: continue
        fp = b["fp"]; A = _area(fp)
        if A < 25: continue
        roof = b["h"] - (b["parapet"] if b.get("parapet", 0) > 0 and A > 30 else 0.0)
        n = 3 if b["type"] == "T5" else R.choice((1, 1, 2, 2, 3)); big = b["type"] in ("T5", "T6") or A > 400
        xs, zs = [p[0] for p in fp], [p[1] for p in fp]; got = []
        for _ in range(60):
            if len(got) >= n: break
            s = R.choice((1, 2, 2)) if big else R.choice((0, 0, 1)); r = TANKS[s][0]
            x, z = R.uniform(min(xs), max(xs)), R.uniform(min(zs), max(zs))
            if not all(inside((x + (r + 0.55) * math.cos(a), z + (r + 0.55) * math.sin(a)), fp) for a in [k * TAU / 8 for k in range(8)] + [0]): continue
            if not inside((x, z), fp) or any(math.hypot(x - gx, z - gz) < r + gr + 0.35 for gx, gz, gr in got): continue
            st = 1 if R.random() < 0.3 else 0
            put(tank_me[(s, st)], "L3_tank_%d_%d" % (b["way"], len(got)), x, z, roof, R.random() * TAU, kind="water_tank"); got.append((x, z, r))
        n_tank_bld += bool(got)
    info["tank_buildings"] = n_tank_bld

    # blue tarpaulins: gable cottages (on one slope) and a few low flat roofs
    for b, o in C.footprints():
        if o is None: continue
        R = rng("L3_tarp_%d" % b["way"])
        if b["type"] == "T1" and b["roof"] == "gable" and R.random() < 0.3 and b.get("mrr"):
            c = [Vector((p[0], p[1])) for p in b["mrr"]]; cen = sum(c, Vector((0, 0))) / 4
            u, v = c[1] - c[0], c[3] - c[0]; hu, hv = u.length / 2 + 0.45, v.length / 2 + 0.45; u.normalize(); v.normalize()
            d, half, e, run = (u, hu, v, hv) if b["ridge_along_01"] else (v, hv, u, hu)
            e = e * R.choice((-1, 1)); rh = b["roof_h"]; th = math.atan2(rh, run)
            ln = R.uniform(0.35, 0.7) * 2 * half; off = R.uniform(-(half - ln / 2), half - ln / 2); fr = R.uniform(0.6, 0.92) * run
            db, eb = Vector((d.x, -d.y)), Vector((e.x, -e.y))
            if Vector((-db.y, db.x)).dot(eb) < 0: db = -db
            p = cen + d * off
            instance(tarp_me, "L3_tarp_%d" % b["way"], V(p.x, p.y, b["h"] + rh + 0.03), cP, scale=(ln, fr / math.cos(th), 1),
                     rot=(-th, 0, math.atan2(db.y, db.x))); cnt["tarp"] = cnt.get("tarp", 0) + 1
        elif b["type"] == "T2" and b["roof"] == "flat" and R.random() < 0.08:
            fp = b["fp"]; xs, zs = [p[0] for p in fp], [p[1] for p in fp]
            roof = b["h"] - (b["parapet"] if b.get("parapet", 0) > 0 and _area(fp) > 30 else 0.0)
            for _ in range(30):
                cx, cz = R.uniform(min(xs), max(xs)), R.uniform(min(zs), max(zs)); a = R.random() * math.pi; lx, ly = R.uniform(3, 5), R.uniform(2.5, 4)
                ax, az, bx, bz = math.cos(a), math.sin(a), -math.sin(a), math.cos(a)
                corners = [(cx + ax * sx * lx / 2 + bx * sy * ly / 2, cz + az * sx * lx / 2 + bz * sy * ly / 2) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
                if not all(inside(q, fp) for q in corners): continue
                ox, oz = cx - bx * ly / 2, cz - bz * ly / 2                    # unit tarp origin sits on its y=0 edge
                instance(tarp_me, "L3_tarp_%d" % b["way"], V(ox, oz, roof - 0.01), cP, scale=(lx, ly, 0.6), rot=(0, 0, math.atan2(-bz, bx) - math.pi / 2))
                cnt["tarp"] = cnt.get("tarp", 0) + 1; break

    # traffic signals at Hill Road junctions that have no kit signal yet
    sig_me = {s: unit_mesh("L3_signal_%s" % s, lambda bm, s=s: build_signal(bm, s), (M["lamp_housing"], M["signal_red"], M["signal_green"])) for s in ("red", "green")}
    kit_sig = [p["c"] if p["p"] == "box" else (p["a"][0], p["a"][2]) for g in K["groups"] for p in g["prims"] if p["m"] == "kit_signal"]
    hill = [l for l in S["road_lines"] if l["name"] == "Hill Road"]
    def near_hill(pt):
        best = None
        for l in hill:
            for a, b in zip(l["xz"], l["xz"][1:]):
                ax, az, bx, bz = *a, *b; dx, dz = bx - ax, bz - az; L2 = dx * dx + dz * dz
                if L2 < 1e-6: continue
                t = max(0, min(1, ((pt[0] - ax) * dx + (pt[1] - az) * dz) / L2)); qx, qz = ax + t * dx, az + t * dz
                dd = math.hypot(pt[0] - qx, pt[1] - qz)
                if best is None or dd < best[0]: L = math.sqrt(L2); best = (dd, (qx, qz), (dx / L, dz / L), l["w"])
        return best
    junctions = []
    for l in S["road_lines"]:
        if l["name"] == "Hill Road" or l["hw"] not in ("secondary", "tertiary"): continue
        for e, nx_ in ((l["xz"][0], l["xz"][1]), (l["xz"][-1], l["xz"][-2])):
            nh = near_hill(e)
            if not nh or nh[0] > 5: continue
            q = nh[1]
            if any(math.hypot(q[0] - j[0][0], q[1] - j[0][1]) < 15 for j in junctions): continue
            if any(math.hypot(q[0] - k[0], q[1] - k[1]) < 22 for k in kit_sig): continue
            sd = (nx_[0] - e[0], nx_[1] - e[1]); sl = math.hypot(*sd) or 1
            junctions.append((q, nh[2], nh[3], (sd[0] / sl, sd[1] / sl), l["w"], l["name"]))
    sig_j = []
    for ji, (q, t, w, sdir, ws, nm) in enumerate(junctions):
        n = (-t[1], t[0])
        if n[0] * sdir[0] + n[1] * sdir[1] < 0: n = (-n[0], -n[1])
        placed_here = 0
        for k, (sn, st, face) in enumerate(((1, 1, -1), (1, -1, 1), (-1, -1, 1))):
            for push in range(8):
                dn = sn * (w / 2 + 1.0 + push * 0.8); dt = st * (ws / 2 + 1.8)
                x, z = q[0] + n[0] * dn + t[0] * dt, q[1] + n[1] * dn + t[1] * dt
                if site.free(x, z, 0.35, h=4.4):
                    site.occupy(x, z, 0.35); f = (t[0] * face, t[1] * face)
                    put(sig_me["green" if k < 2 else "red"], "L3_signal_%d_%d" % (ji, k), x, z, None, math.atan2(-f[1], f[0]), kind="traffic_signal")
                    placed_here += 1; break
        sig_j.append({"junction": nm or "unnamed", "xz": [round(q[0], 1), round(q[1], 1)], "poles": placed_here})
    info["signal_junctions"] = sig_j

    # roadside furniture: BMC bins (green + blue pairs) and electricity feeder pillars
    def roadside(tag, hws, n, off, r, gap=0.6):
        R = rng(tag); segs = []
        for l in S["road_lines"]:
            if l["hw"] not in hws: continue
            for a, b in zip(l["xz"], l["xz"][1:]):
                L = math.dist(a, b)
                if L > 6: segs.append((a, b, L, l["w"]))
        tot = sum(s[2] for s in segs); out = []
        for _ in range(n * 120):
            if len(out) >= n: break
            u = R.random() * tot
            for a, b, L, w in segs:
                if u <= L: break
                u -= L
            t = R.uniform(0.15, 0.85); side = R.choice((-1, 1)); tx, tz = (b[0] - a[0]) / L, (b[1] - a[1]) / L; nx, nz = -tz * side, tx * side
            d = w / 2 + off + R.uniform(0, 0.5); x, z = a[0] + (b[0] - a[0]) * t + nx * d, a[1] + (b[1] - a[1]) * t + nz * d
            if not site.free(x, z, r, gap): continue
            site.occupy(x, z, r); out.append((x, z, (tx, tz), (-nx, -nz)))
        return out
    bin_me = {c: unit_mesh("L3_bin_%s" % c, build_bin, (M["bin_green"] if c == "green" else M["blue_poly"],)) for c in ("green", "blue")}
    for k, (x, z, t, f) in enumerate(roadside("L3_bins", ("residential", "tertiary", "living_street"), 14, 0.9, 1.1)):
        rz = rz_front(*f)
        for j, c in enumerate(("green", "blue")):
            s = (j - 0.5) * 0.8                                   # lids are 0.62 wide: keep a gap between the pair
            put(bin_me[c], "L3_bin_%02d_%s" % (k, c), x + t[0] * s, z + t[1] * s, None, rz + rng("L3_bin_%d_%d" % (k, j)).uniform(-0.15, 0.15), kind="bin", r=0.4)
    feeder_me = unit_mesh("L3_feeder", build_feeder, (M["feeder"], M["concrete"]))
    for k, (x, z, t, f) in enumerate(roadside("L3_feeders", ("residential", "tertiary", "secondary"), 18, 1.2, 0.7)):
        put(feeder_me, "L3_feeder_%02d" % k, x, z, None, rz_front(*f), kind="feeder_pillar", r=0.6)

    # benches and gate bollards at the churches and the Vaidya ground
    bench_me = unit_mesh("L3_bench", build_bench, (M["concrete"],)); bollard_me = unit_mesh("L3_bollard", build_bollard, (M["concrete"],))
    TARGETS = {"St. Peter's Church": 3, "Saint Andrew's": 3, "General Arun Kumar Vaidya Garden": 6, "General Arun Kumar Vaidya Playground": 4}
    roads = [l for l in S["road_lines"] if l["hw"] in ("secondary", "tertiary", "residential", "living_street")]
    def road_dist(x, z):
        best = 1e9
        for l in roads:
            for a, b in zip(l["xz"], l["xz"][1:]):
                dx, dz = b[0] - a[0], b[1] - a[1]; L2 = dx * dx + dz * dz or 1e-6
                t = max(0, min(1, ((x - a[0]) * dx + (z - a[1]) * dz) / L2)); best = min(best, math.hypot(x - a[0] - t * dx, z - a[1] - t * dz))
        return best
    for oi, op in enumerate(S["opens"]):
        if op["name"] not in TARGETS or not op["tris"]: continue
        R = rng("L3_open_%d" % oi); tris = op["tris"]
        ec = {}
        for tr in tris:
            for a, b in zip(tr, tr[1:] + tr[:1]):
                k = tuple(sorted((tuple(round(c, 2) for c in a), tuple(round(c, 2) for c in b)))); ec[k] = ec.get(k, 0) + 1
        edges = [k for k, v in ec.items() if v == 1]
        def near_edge(x, z):
            best = (1e9, None)
            for a, b in edges:
                dx, dz = b[0] - a[0], b[1] - a[1]; L2 = dx * dx + dz * dz or 1e-6
                t = max(0, min(1, ((x - a[0]) * dx + (z - a[1]) * dz) / L2)); qx, qz = a[0] + t * dx, a[1] + t * dz
                dd = math.hypot(x - qx, z - qz)
                if dd < best[0]: best = (dd, (qx, qz))
            return best
        areas = [abs((t[1][0] - t[0][0]) * (t[2][1] - t[0][1]) - (t[2][0] - t[0][0]) * (t[1][1] - t[0][1])) / 2 for t in tris]; tot = sum(areas)
        nb = 0; benches = []
        for _ in range(600):
            if nb >= TARGETS[op["name"]]: break
            u = R.random() * tot
            for tr, ar in zip(tris, areas):
                if u <= ar: break
                u -= ar
            a1, a2 = R.random(), R.random()
            if a1 + a2 > 1: a1, a2 = 1 - a1, 1 - a2
            x = tr[0][0] + a1 * (tr[1][0] - tr[0][0]) + a2 * (tr[2][0] - tr[0][0]); z = tr[0][1] + a1 * (tr[1][1] - tr[0][1]) + a2 * (tr[2][1] - tr[0][1])
            dd, q = near_edge(x, z)
            if not (1.6 <= dd <= 3.2) or not site.free(x, z, 1.0, 0.4) or any(math.hypot(x - bx, z - bz) < 7 for bx, bz in benches): continue
            site.occupy(x, z, 1.0); benches.append((x, z)); put(bench_me, "L3_bench_%d_%d" % (oi, nb), x, z, None, rz_front(x - q[0], z - q[1]), kind="bench", r=0.9); nb += 1
        # gate bollards: boundary point closest to a street, row of 4 just outside the boundary
        mids = [((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, a, b) for a, b in edges if math.dist(a, b) > 2.0]
        if not mids: continue
        gx, gz, a, b = min(mids, key=lambda m: road_dist(m[0], m[1]))
        ex, ez = (b[0] - a[0]) / math.dist(a, b), (b[1] - a[1]) / math.dist(a, b); nx, nz = -ez, ex
        inner = any(_in_tri(gx - nx * 1.0, gz - nz * 1.0, tr) for tr in tris)
        if not inner: nx, nz = -nx, -nz                          # (nx, nz) now points out of the open space
        k = 0
        for j in range(4):
            s = (j - 1.5) * 1.3; x, z = gx + ex * s + nx * 0.9, gz + ez * s + nz * 0.9
            if site.free(x, z, 0.15, 0.2):
                site.occupy(x, z, 0.15); put(bollard_me, "L3_bollard_%d_%d" % (oi, j), x, z, kind="bollard", r=0.12); k += 1
    lane_dressing(M, site, obs, put, info)
    st_peters_site(M, site, obs, broadleaf, info)
    # trees keep their exact greybox transforms (layout/IoU contract); only reported against the access rule
    info["access"] = {"points": len(C.access_points()), "rejected_near_access": site.rejected_near_access,
                      "trees_near_access_kept": sum(1 for t in S["trees"] + K["trees"] if site.near_access(t["xz"][0], t["xz"][1], 1.5))}
    info["props"] = cnt
    info["materials_L3"] = sorted(m.name for m in M.values())
    info["generated_textures"] = [v[0] for v in TEX.values()]
    return info
