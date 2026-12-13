"""L1 ground and road surfaces for the Ranwar greybox (Bandra West street ground).

Material swaps on greybox ground objects (box-projected UVs at true scale) plus merged road-detail geometry:
  carriageway  -> asphalt on secondary/tertiary faces, weathered lane asphalt on residential/service lanes (per-face slots)
  sidewalks    -> Hill Road pavers on top, black/yellow painted kerb bands on the 0.15 m kerb faces
  footways     -> concrete; ground -> dry earth/gravel; open spaces by kind; grass classes; landmark kit paving/pitch strip
  L1_Markings  -> dashed centre lines (secondary/tertiary), Hill Road edge lines, zebra crossings at major junctions
  L1_RoadDetail-> repair patches (the other asphalt: weathered lane on main roads, dark asphalt on lanes), trench scars, manholes
  L1_Site      -> St Peter's playground (SITE constants, also written to site_st_peters.json for L3/L4): synthetic hockey
                  turf (open #25 + its grass faces, axis-aligned roll stripes), full hockey markings, parking lot (#26) asphalt
                  and bay lines, raised acrylic basketball court with lines, concrete cemetery paths with earth grave plots
Decals (markings, patches, manholes, grave plots) share one plane DECAL_Y: 3 cm above the carriageway (0.04) and 2 cm above the footway
tops (0.05). They are clipped off footway, sidewalk and kit paving footprints and never overlap one another, so no two
coplanar surfaces meet (engine depth-buffer safe). Objects carry decal=True and cast no Cycles shadows.
External sources (all CC0, copies in tex/ of the game's prototype/world/textures, licences in its SOURCES.md):
  asphalt, rainwear_asphalt, concrete, hill_road_pavers (+normal maps) - Poly Haven / ambientCG, CC0.
Every other texture is generated here from seeded numpy noise (gen_L1_*.png). Determinism: rng()/gen_texture seeds only.
"""
import bpy, bmesh, math
from mathutils import Vector
import common as C
from common import V

CARRIAGE_Y, FOOTWAY_Y = 0.04, 0.05
DECAL_Y = 0.07           # >= 2 cm above both the carriageway and the footway tops
PATCH_Y = MANHOLE_Y = PAINT_Y = DECAL_Y
MAJOR = ("secondary", "tertiary")
SOURCES = {
    "asphalt.jpg": "Poly Haven/ambientCG CC0 (game prototype/world/textures)", "asphalt_normal.png": "CC0, same set",
    "rainwear_asphalt.jpg": "CC0, same set", "rainwear_asphalt_normal.png": "CC0, same set",
    "concrete.jpg": "CC0, same set", "concrete_normal.png": "CC0, same set",
    "hill_road_pavers.jpg": "CC0, same set", "hill_road_pavers_normal.png": "CC0, same set",
}


# ------------------------------------------------------------------ generated textures (own, seeded)
def _aniso(np, size, rng, cu, cv, octaves=3):
    """Tileable value noise with different cell counts along u (columns) and v (rows)."""
    out = np.zeros((size, size), np.float32); amp, tot = 1.0, 0.0
    def axis(n):
        t = np.arange(size) * n / size; i0 = t.astype(int) % n; f = t - np.floor(t); return i0, (i0 + 1) % n, f * f * (3 - 2 * f)
    for o in range(octaves):
        nu, nv = cu * 2 ** o, cv * 2 ** o; g = rng.random((nv, nu)).astype(np.float32)
        r0, r1, fr = axis(nv); c0, c1, fc = axis(nu)
        a = g[r0][:, c0] * (1 - fc)[None, :] + g[r0][:, c1] * fc[None, :]
        b = g[r1][:, c0] * (1 - fc)[None, :] + g[r1][:, c1] * fc[None, :]
        out += amp * (a * (1 - fr)[:, None] + b * fr[:, None]); tot += amp; amp *= 0.5
    return out / tot

def _mix(np, a, b, t):
    t = t[..., None]; return np.asarray(a, np.float32) * (1 - t) + np.asarray(b, np.float32) * t

def _speckle(np, size, rng, density):
    """Sparse 1-3 px grains (stones, seeds), tileable via np.roll."""
    m = (rng.random((size, size)) < density).astype(np.float32)
    return np.clip(m + np.roll(m, 1, 0) * 0.6 + np.roll(m, 1, 1) * 0.6, 0, 1)

def tex_dirt(np, size, rng):         # dry compacted earth with gravel, the open ground between plots
    n = C.value_noise(np, size, rng, 12, 4); f = C.value_noise(np, size, rng, 48, 2)
    col = _mix(np, (0.50, 0.44, 0.36), (0.60, 0.53, 0.44), np.clip(n * 1.4 - 0.2, 0, 1))
    col *= (0.88 + 0.24 * f)[..., None]
    st = _speckle(np, size, rng, 0.012); col = _mix(np, col, (0.74, 0.71, 0.66), st * 0.7)
    dk = _speckle(np, size, rng, 0.006); return _mix(np, col, (0.25, 0.22, 0.19), dk * 0.6)

def tex_maidan(np, size, rng):       # bare reddish-brown maidan earth: scuffs, worn streaks, footprints
    n = C.value_noise(np, size, rng, 10, 4); s = _aniso(np, size, rng, 4, 32, 3); f = C.value_noise(np, size, rng, 64, 2)
    col = _mix(np, (0.60, 0.44, 0.30), (0.70, 0.54, 0.38), np.clip(n * 1.4 - 0.2, 0, 1))
    col = _mix(np, col, (0.54, 0.39, 0.27), np.clip((s - 0.55) * 3.0, 0, 1) * 0.3)
    col *= (0.9 + 0.2 * f)[..., None]
    pits = _speckle(np, size, rng, 0.004); col = _mix(np, col, (0.36, 0.24, 0.15), pits * 0.5)
    return _mix(np, col, (0.80, 0.66, 0.50), _speckle(np, size, rng, 0.004) * 0.5)

def tex_pitch(np, size, rng):        # worn sports turf: green with bald earth patches
    n = C.value_noise(np, size, rng, 5, 5); b = C.value_noise(np, size, rng, 96, 2)
    grass = _mix(np, (0.22, 0.34, 0.13), (0.36, 0.46, 0.19), b)
    worn = np.clip((n - 0.52) * 4.0, 0, 1); return _mix(np, grass, (0.56, 0.43, 0.29), worn * 0.85)

def _grass(np, size, rng, dark, light, dry, dry_amt, bare, bare_amt, cells):
    n = C.value_noise(np, size, rng, cells, 5); blades = _aniso(np, size, rng, 192, 48, 2)
    col = _mix(np, dark, light, np.clip(blades * 1.3 - 0.15, 0, 1))
    col = _mix(np, col, dry, np.clip((n - 0.5) * 3.0, 0, 1) * dry_amt)
    m = C.value_noise(np, size, rng, cells * 2, 4)
    return _mix(np, col, bare, np.clip((m - 0.62) * 5.0, 0, 1) * bare_amt)

tex_turf = lambda np, size, rng: _grass(np, size, rng, (0.12, 0.25, 0.07), (0.22, 0.38, 0.12), (0.30, 0.38, 0.14), 0.4, (0.40, 0.33, 0.22), 0.15, 5)
tex_lawn = lambda np, size, rng: _grass(np, size, rng, (0.21, 0.29, 0.11), (0.38, 0.44, 0.20), (0.54, 0.52, 0.28), 0.65, (0.50, 0.41, 0.29), 0.35, 4)
tex_rough = lambda np, size, rng: _grass(np, size, rng, (0.30, 0.36, 0.13), (0.55, 0.56, 0.26), (0.66, 0.60, 0.33), 0.85, (0.55, 0.44, 0.30), 0.65, 3)

def tex_kerb(np, size, rng):         # Mumbai kerb: alternating black and yellow bands (2 per tile), chipped and dusty
    u = np.arange(size) / size; wob = (_aniso(np, size, rng, 2, 16, 2) - 0.5) * 0.03
    band = ((u[None, :] + wob) % 1.0) < 0.5
    col = np.where(band[..., None], np.array((0.86, 0.68, 0.10), np.float32), np.array((0.07, 0.07, 0.07), np.float32))
    chip = np.clip((C.value_noise(np, size, rng, 24, 3) - 0.68) * 6.0, 0, 1)
    col = _mix(np, col, (0.56, 0.54, 0.50), chip)
    dust = C.value_noise(np, size, rng, 8, 3); return col * (0.82 + 0.22 * dust)[..., None]

def tex_manhole(np, size, rng):      # cast-iron cover: rim, ring, diamond tread, rust in the grooves
    y, x = np.mgrid[0:size, 0:size].astype(np.float32); x = x / size * 2 - 1; y = y / size * 2 - 1; r = np.sqrt(x * x + y * y)
    tread = ((np.sin((x + y) * 38) > 0.55) | (np.sin((x - y) * 38) > 0.55)).astype(np.float32)
    col = _mix(np, np.full((size, size, 3), (0.18, 0.17, 0.16), np.float32), (0.30, 0.28, 0.26), tread)
    ring = (np.abs(r - 0.62) < 0.035) | (np.abs(r - 0.9) < 0.04)
    col[ring] = (0.11, 0.10, 0.10)
    rust = C.value_noise(np, size, rng, 8, 3); col = _mix(np, col, (0.36, 0.22, 0.13), np.clip((rust - 0.55) * 2.5, 0, 1) * (1 - tread) * 0.7)
    col[r > 0.95] = (0.42, 0.41, 0.38); return col


# ------------------------------------------------------------------ geometry helpers (game x/z)
class TriGrid:
    """Point-in-triangle lookup over the carriageway triangles."""
    def __init__(self, tris, cell=5.0):
        self.c = cell; self.g = {}; self.t = tris
        for i, t in enumerate(tris):
            xs = [p[0] for p in t]; zs = [p[1] for p in t]
            for gx in range(int(math.floor(min(xs) / cell)), int(math.floor(max(xs) / cell)) + 1):
                for gz in range(int(math.floor(min(zs) / cell)), int(math.floor(max(zs) / cell)) + 1):
                    self.g.setdefault((gx, gz), []).append(i)
    def inside(self, x, z):
        for i in self.g.get((int(math.floor(x / self.c)), int(math.floor(z / self.c))), ()):
            (ax, az), (bx, bz), (cx, cz) = self.t[i]
            d1 = (x - bx) * (az - bz) - (ax - bx) * (z - bz); d2 = (x - cx) * (bz - cz) - (bx - cx) * (z - cz); d3 = (x - ax) * (cz - az) - (cx - ax) * (z - az)
            if not ((d1 < -1e-9 or d2 < -1e-9 or d3 < -1e-9) and (d1 > 1e-9 or d2 > 1e-9 or d3 > 1e-9)): return True
        return False
    def all_in(self, pts): return all(self.inside(x, z) for x, z in pts)

def convex_overlap(A, B, eps=1e-4):
    """Separating-axis test for two convex polygons (game x/z); touching edges do not count."""
    for P in (A, B):
        for i in range(len(P)):
            (ax, az), (bx, bz) = P[i], P[(i + 1) % len(P)]; nx, nz = az - bz, bx - ax
            pa = [x * nx + z * nz for x, z in A]; pb = [x * nx + z * nz for x, z in B]
            L = math.hypot(nx, nz) or 1.0
            if (max(pa) - min(pb)) / L <= eps or (max(pb) - min(pa)) / L <= eps: return False
    return True

class PolyGrid:
    """Exact overlap queries against a growing set of convex polygons (keep-out zones and placed decals)."""
    def __init__(self, polys=(), cell=5.0):
        self.c = cell; self.g = {}; self.p = []
        for p in polys: self.add(p)
    def _cells(self, p):
        xs = [q[0] for q in p]; zs = [q[1] for q in p]; c = self.c
        for gx in range(int(math.floor(min(xs) / c)), int(math.floor(max(xs) / c)) + 1):
            for gz in range(int(math.floor(min(zs) / c)), int(math.floor(max(zs) / c)) + 1): yield gx, gz
    def add(self, p):
        i = len(self.p); self.p.append(p)
        for k in self._cells(p): self.g.setdefault(k, []).append(i)
    def hits(self, p):
        seen = set()
        for k in self._cells(p):
            for i in self.g.get(k, ()):
                if i not in seen:
                    seen.add(i)
                    if convex_overlap(p, self.p[i]): return True
        return False

def cumlen(P):
    s = [0.0]
    for a, b in zip(P, P[1:]): s.append(s[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    return s

def at(P, S, s):
    """Point and unit tangent at arc length s."""
    s = max(0.0, min(S[-1], s))
    for i in range(len(P) - 1):
        if S[i + 1] >= s and S[i + 1] > S[i]:
            f = (s - S[i]) / (S[i + 1] - S[i]); (ax, az), (bx, bz) = P[i], P[i + 1]; L = S[i + 1] - S[i]
            return (ax + (bx - ax) * f, az + (bz - az) * f), ((bx - ax) / L, (bz - az) / L)
    (ax, az), (bx, bz) = P[-2], P[-1]; L = max(1e-6, math.hypot(bx - ax, bz - az))
    return (bx, bz), ((bx - ax) / L, (bz - az) / L)

def pieces(P, S, s0, s1):
    """Straight sub-segments of the polyline between arc lengths s0 and s1."""
    out = []
    for i in range(len(P) - 1):
        a, b = max(s0, S[i]), min(s1, S[i + 1])
        if b - a > 0.05: out.append((at(P, S, a)[0], at(P, S, b)[0]))
    return out

def strip(a, b, off, half):
    """Quad (game x/z) along a->b, offset laterally by off, half width half."""
    dx, dz = b[0] - a[0], b[1] - a[1]; L = math.hypot(dx, dz) or 1e-6; nx, nz = -dz / L, dx / L
    return [(a[0] + nx * (off - half), a[1] + nz * (off - half)), (b[0] + nx * (off - half), b[1] + nz * (off - half)),
            (b[0] + nx * (off + half), b[1] + nz * (off + half)), (a[0] + nx * (off + half), a[1] + nz * (off + half))]

def rect(c, t, along, across):
    nx, nz = -t[1], t[0]; hu, hv = along / 2, across / 2
    return [(c[0] + t[0] * su * hu + nx * sv * hv, c[1] + t[1] * su * hu + nz * sv * hv) for su, sv in ((-1, -1), (1, -1), (1, 1), (-1, 1))]

def tex_synturf(np, size, rng):     # hockey synthetic turf: saturated green, 2 roll stripes per tile, fibre streaks, rubber infill
    x = np.arange(size) / size; tone = 0.5 + 0.5 * np.tanh(np.sin(2 * np.pi * 2 * x) * 5.0)
    fib = _aniso(np, size, rng, 256, 48, 2); n = C.value_noise(np, size, rng, 6, 4)
    col = _mix(np, (0.11, 0.37, 0.17), (0.15, 0.45, 0.21), np.clip(tone[None, :] * 0.7 + fib * 0.3, 0, 1))
    col *= (0.93 + 0.12 * n)[..., None]
    return _mix(np, col, (0.10, 0.11, 0.09), _speckle(np, size, rng, 0.008) * 0.3)


# ------------------------------------------------------------------ St Peter's playground site (EN metres, see site_st_peters.json)
# Measured from the user's satellite capture (study only) fitted to the OSM turf corners; E/N = east/north metres in the
# scene.json projection (E = x*e_x + z*e_z, N = x*n_x + z*n_z with n = north_xz). Local frames: v along the heading
# (degrees east of north), u to the right of it.
SITE = {
    "turf": {"c": (459.55, -14.90), "h": 6.5, "length": 77.1, "width": 56.2},
    "field": {"length": 73.0, "width": 52.0, "quarter_from_backline": 16.5, "circle_r": 14.63, "post_half": 1.83,
              "mid_lines": (-0.9, 0.0, 0.9), "spot_from_backline": 6.475, "goal": (3.66, 2.14, 1.2)},
    "parking": {"c": (419.70, 12.98), "h": -5.6, "length": 24.5, "width": 16.3,
                "bay_line_u": (-5.15, -2.65, -0.15, 2.35, 4.85, 7.35), "bay_line_v": (-11.25, 11.25), "slot": (2.5, 5.0)},
    "court": {"c": (418.0, -76.4), "h": 4.0, "slab": (17.0, 26.0, 0.10), "lines": (14.0, 24.0), "key": (4.9, 5.8),
              "circle_r": 1.8, "three_r": 6.0, "basket_from_baseline": 1.575, "board_from_baseline": 1.2},
    "cemetery": {"c": (399.1, 10.6), "h": -5.5, "length": 27.9, "width": 14.8, "col_u": (-5.1, -2.3, 2.3, 5.1),
                 "rows": 16, "row_pitch": 1.6, "plot": (2.2, 1.0)},
}
LINE_W = 0.10
COURT_LINE_Y = 0.12      # 2 cm above the 0.10 m court slab

def en_basis():
    n = C.S["north_xz"]; L = math.hypot(*n); nx, nz = n[0] / L, n[1] / L
    return (-nz, nx), (nx, nz)

def frame(c, hdeg):
    """Local (u, v) -> game (x, z) for a site rectangle centred at EN c with heading hdeg."""
    (ex, ez), (nx, nz) = en_basis(); h = math.radians(hdeg); ch, sh = math.cos(h), math.sin(h)
    def f(u, v):
        E = c[0] + u * ch + v * sh; N = c[1] - u * sh + v * ch
        return (E * ex + N * nx, E * ez + N * nz)
    return f

def to_local(c, hdeg):
    """Game (x, z) -> local (u, v), the inverse of frame()."""
    (ex, ez), (nx, nz) = en_basis(); h = math.radians(hdeg); ch, sh = math.cos(h), math.sin(h)
    def g(x, z):
        dE = x * ex + z * ez - c[0]; dN = x * nx + z * nz - c[1]
        return (dE * ch - dN * sh, dE * sh + dN * ch)
    return g

def lseg(F, a, b, w=LINE_W):
    return strip(F(*a), F(*b), 0.0, w / 2)

def larc(F, c, r, t0, t1, n, w=LINE_W):
    pts = [(c[0] + r * math.cos(t0 + (t1 - t0) * i / n), c[1] + r * math.sin(t0 + (t1 - t0) * i / n)) for i in range(n + 1)]
    return [lseg(F, a, b, w) for a, b in zip(pts, pts[1:])]

def lrect(F, u0, v0, u1, v1):
    return [F(u0, v0), F(u1, v0), F(u1, v1), F(u0, v1)]

def add_poly(bm, pts, y, uvs=None, uvl=None):
    vs = [bm.verts.new(V(x, z, y)) for x, z in pts]
    try: f = bm.faces.new(vs)
    except ValueError: return None
    f.normal_update()
    if f.normal.z < 0:
        f.normal_flip()
    if uvs is not None:
        for l in f.loops: l[uvl].uv = uvs[vs.index(l.vert)]
    return f


# ------------------------------------------------------------------ shared site description (read by L3 props and L4 people)
def write_site_json(graves):
    import json, os
    R = lambda p: [round(p[0], 3), round(p[1], 3)]
    def axis(F, du, dv):
        a, b = F(0, 0), F(du, dv); L = math.hypot(b[0] - a[0], b[1] - a[1]); return [round((b[0] - a[0]) / L, 5), round((b[1] - a[1]) / L, 5)]
    T, fd, PK, CT, CM = SITE["turf"], SITE["field"], SITE["parking"], SITE["court"], SITE["cemetery"]
    F, Pf, Cf, Mf = frame(T["c"], T["h"]), frame(PK["c"], PK["h"]), frame(CT["c"], CT["h"]), frame(CM["c"], CM["h"])
    tl, tw, hl = T["length"] / 2, T["width"] / 2, fd["length"] / 2
    gw, gh, gd = fd["goal"]; v0, v1 = PK["bay_line_v"]; bu = PK["bay_line_u"]; chl = CT["lines"][1] / 2
    site = {
        "note": ("St Peter's Church playground block (Hill Road / St Peters Rd), written by L1_ground.py from its SITE constants "
                 "(single source; do not hand-edit). All points are game x/z metres in the scene.json projection "
                 "(Blender = (x, -z, y)). heading_deg is the long axis in degrees east of north; axis_xz is that axis as a game "
                 "x/z unit vector (it points north-ish); right_xz is the across axis (east-ish). Surfaces: L0 open spaces at "
                 "y 0.012-0.032, grass 0.038-0.042, L1 paint decals 0.07, court slab top 0.10 with lines at 0.12. Geometry was "
                 "measured from the user's satellite capture (study only) fitted to the OSM turf corners. Consumers: L3 goals, "
                 "nets, chain-link fence, floodlight poles, graves, hoops; L4 players."),
        "frame": {"north_xz": C.S["north_xz"], "north_unit_xz": [round(c, 5) for c in en_basis()[1]], "east_xz": [round(c, 5) for c in en_basis()[0]],
                  "en_from_xz": "E = x*east_xz[0] + z*east_xz[1]; N = x*north_unit_xz[0] + z*north_unit_xz[1]"},
        "turf": {"osm_open": 25, "name": "Astro Turf (hockey)", "centre_xz": R(F(0, 0)), "centre_en": list(T["c"]), "heading_deg": T["h"],
                 "axis_xz": axis(F, 0, 1), "right_xz": axis(F, 1, 0), "length": T["length"], "width": T["width"],
                 "corners_xz": [R(F(u, v)) for u, v in ((-tw, -tl), (tw, -tl), (tw, tl), (-tw, tl))], "surface_y": 0.042,
                 "field": {"length": fd["length"], "width": fd["width"], "line_width": LINE_W, "quarter_lines_from_backline": fd["quarter_from_backline"],
                           "shooting_circle_r": fd["circle_r"], "midfield_lines_v": list(fd["mid_lines"]), "long_centre_line": True,
                           "penalty_spot_from_backline": fd["spot_from_backline"], "paint_y": DECAL_Y}},
        "goals": [{"end": "north" if s > 0 else "south", "goal_line_centre_xz": R(F(0, s * hl)), "back_centre_xz": R(F(0, s * (hl + gd))),
                   "facing_xz": axis(F, 0, -s), "width": gw, "height": gh, "depth": gd,
                   "posts_xz": [R(F(-gw / 2, s * hl)), R(F(gw / 2, s * hl))]} for s in (1, -1)],
        "fence": {"polyline_xz": [R(F(u, v)) for u, v in ((-tw, -tl), (tw, -tl), (tw, tl), (-tw, tl), (-tw, -tl))], "height": 3.0,
                  "type": "green chain-link on steel posts every 3 m", "gate": {"centre_xz": R(F(-tw, 18.0)), "width": 3.0, "side": "west, facing the parking yard"},
                  "note": "L0 already builds 3.0 m greybox walls on the OSM turf outline (same line); L3 should dress or replace them, not double them."},
        "floodlights": [R(F(su * (tw - 0.8), v)) for su in (-1, 1) for v in (-(tl - 0.8), 0.0, tl - 0.8)],
        "trees_west_edge": {"from_xz": R(F(-tw - 2.5, -tl)), "to_xz": R(F(-tw - 2.5, tl)), "note": "row of mature trees along the west fence (image)"},
        "parking": {"osm_open": 26, "polygon_xz": [R(Pf(u, v)) for u, v in ((-8.15, -12.25), (8.15, -12.25), (8.15, 12.25), (-8.15, 12.25))],
                    "heading_deg": PK["h"], "axis_xz": axis(Pf, 0, 1), "surface_y": 0.032,
                    "bay_lines_xz": [[R(Pf(u, v0)), R(Pf(u, v1))] for u in bu] + [[R(Pf(bu[0], v0)), R(Pf(bu[-1], v0))]],
                    "slots": [{"centre_xz": R(Pf((bu[i] + bu[i + 1]) / 2, v0 + 2.5 + 5.0 * j)), "size": list(PK["slot"])}
                              for i in range(len(bu) - 1) for j in range(4)],
                    "note": "OSM tags #26 as a pitch and L0 fences it with 3 m walls; it is the paved church/school parking lot. Drop that fence in L0/L3."},
        "basketball_court": {"centre_xz": R(Cf(0, 0)), "heading_deg": CT["h"], "axis_xz": axis(Cf, 0, 1), "right_xz": axis(Cf, 1, 0),
                             "slab": {"width": CT["slab"][0], "length": CT["slab"][1], "top_y": CT["slab"][2]},
                             "lines": {"width": CT["lines"][0], "length": CT["lines"][1], "paint_y": COURT_LINE_Y},
                             "hoops": [{"end": "north" if s > 0 else "south", "basket_xz": R(Cf(0, s * (chl - CT["basket_from_baseline"]))),
                                        "backboard_xz": R(Cf(0, s * (chl - CT["board_from_baseline"]))), "facing_xz": axis(Cf, 0, -s),
                                        "rim_height": 3.05, "in_image": s > 0} for s in (1, -1)],
                             "note": "Not in OSM; placed from the image south of the long school wing, inside the campus walls."},
        "cemetery": {"osm_open": 17, "area_xz": [R(Mf(u, v)) for u, v in ((-7.4, -13.95), (7.4, -13.95), (7.4, 13.95), (-7.4, 13.95))],
                     "heading_deg": CM["h"], "axis_xz": axis(Mf, 0, 1), "rows": CM["rows"], "cols": len(CM["col_u"]),
                     "row_pitch": CM["row_pitch"], "col_u": list(CM["col_u"]), "plot_size": {"across": CM["plot"][0], "along": CM["plot"][1]},
                     "head": "west", "surface_y": 0.020, "plot_y": DECAL_Y,
                     "graves": [{"xz": R(c), "head_xz": R(h)} for c, h in graves]},
        "mismatches": [
            "Turf: user estimate 60 x 90 m; the image and OSM agree on about 56 x 77 m, long axis 6.5 deg east of north.",
            "OSM #26 is tagged pitch with a 3 m L0 fence; the image shows a paved parking lot that also runs about 10 m further west.",
            "The basketball court is missing from OSM; it is modelled from the image.",
            "The St Peter's hall kit wing (E 440-452, N 20-39) reaches about 6 m into the turf's north end; the image shows open turf there.",
            "The image graveyard sits about 5 m further north (towards Hill Road) than OSM #17; OSM is kept.",
        ],
    }
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "site_st_peters.json")
    with open(path, "w", encoding="utf-8", newline="\n") as fh: json.dump(site, fh, indent=1)
    return {"path": "layers/site_st_peters.json", "graves": len(graves), "slots": len(site["parking"]["slots"])}


# ------------------------------------------------------------------ layer
def apply(ctx):
    info = {"swapped": {}, "sources": SOURCES, "generated": []}
    gen = lambda fn, f, size=1024: (info["generated"].append(f), C.gen_texture(f, size, fn))[1]
    for f, fn, sz in (("gen_L1_dirt.png", tex_dirt, 1024), ("gen_L1_maidan.png", tex_maidan, 1024), ("gen_L1_pitch.png", tex_pitch, 1024),
                      ("gen_L1_turf.png", tex_turf, 1024), ("gen_L1_lawn.png", tex_lawn, 1024), ("gen_L1_rough.png", tex_rough, 1024),
                      ("gen_L1_kerb.png", tex_kerb, 512), ("gen_L1_manhole.png", tex_manhole, 256), ("gen_L1_synturf.png", tex_synturf, 1024)):
        gen(fn, f, sz)

    M = {
        "asphalt": C.pbr("L1_asphalt", (0.80, 0.80, 0.80), 0.86, tex="asphalt.jpg", normal="asphalt_normal.png", normal_strength=0.5),
        "lane": C.pbr("L1_asphalt_lane", (0.92, 0.90, 0.86), 0.9, tex="rainwear_asphalt.jpg", normal="rainwear_asphalt_normal.png", normal_strength=0.5),
        "pavers": C.pbr("L1_pavers", (0.95, 0.92, 0.90), 0.82, tex="hill_road_pavers.jpg", normal="hill_road_pavers_normal.png", normal_strength=0.7),
        "kerb": C.pbr("L1_kerb", (1, 1, 1), 0.7, tex="gen_L1_kerb.png", bump_noise=60),
        "concrete": C.pbr("L1_concrete", (1.0, 1.0, 1.0), 0.86, tex="concrete.jpg", normal="concrete_normal.png", normal_strength=0.5),
        "dirt": C.pbr("L1_dirt", (1, 1, 1), 0.95, tex="gen_L1_dirt.png", bump_noise=40),
        "maidan": C.pbr("L1_maidan", (1, 1, 1), 0.97, tex="gen_L1_maidan.png", bump_noise=30),
        "pitch": C.pbr("L1_pitch", (1, 1, 1), 0.92, tex="gen_L1_pitch.png", bump_noise=80),
        "synturf": C.pbr("L1_synthetic_turf", (1, 1, 1), 0.75, tex="gen_L1_synturf.png", bump_noise=250),
        "court": C.pbr("L1_court_acrylic", (0.36, 0.45, 0.55), 0.55, bump_noise=300),
        "turf": C.pbr("L1_grass_turf", (1, 1, 1), 0.9, tex="gen_L1_turf.png", bump_noise=120),
        "lawn": C.pbr("L1_grass_lawn", (1, 1, 1), 0.92, tex="gen_L1_lawn.png", bump_noise=120),
        "rough": C.pbr("L1_grass_rough", (1, 1, 1), 0.95, tex="gen_L1_rough.png", bump_noise=90),
        "paint": C.pbr("L1_road_paint", (0.90, 0.90, 0.87), 0.6, bump_noise=200),
        "manhole": C.pbr("L1_manhole", (1, 1, 1), 0.55, metal=0.35, tex="gen_L1_manhole.png", bump_noise=150),
    }
    sw = info["swapped"]
    def swap(o, key, size, slot=0):
        C.set_material(o, M[key], slot); C.box_uv(o, size); sw[key] = sw.get(key, 0) + 1

    # ---- ground plane, open spaces, grass, footways, kit paving
    g = bpy.data.objects.get("ground")
    if g: swap(g, "dirt", 8.0)
    open_map = {"earth": ("maidan", 14.0), "pitch": ("pitch", 8.0), "green": ("lawn", 5.0), "cemetery": ("concrete", 2.0),
                "campus": ("concrete", 2.0), "site": ("dirt", 6.0)}
    site_open = {"open_25_": ("synturf", 8.0), "open_26_": ("lane", 2.8)}     # Astro Turf; #26 is the St Peter's parking lot
    for o in C.objs("open_"):
        k = o.name.split("_")[2]; sk_ = next((v for p, v in site_open.items() if o.name.startswith(p)), None)
        if sk_: swap(o, *sk_)
        elif k in open_map: swap(o, open_map[k][0], open_map[k][1])
    for o in C.objs("grass_"):
        cls = o.get("grass_class") or o.name.split("_")[1]
        if cls in ("turf", "lawn", "rough"): swap(o, cls, {"turf": 4.0, "lawn": 5.0, "rough": 6.0}[cls])

    # ---- synthetic hockey turf: roll stripes aligned with the pitch axis (local-frame UVs, 8 m tile = 2 rolls of 4 m)
    T = SITE["turf"]; tl = to_local(T["c"], T["h"])
    def in_turf(x, z, m=1.0):
        u, v = tl(x, z); return abs(u) <= T["width"] / 2 + m and abs(v) <= T["length"] / 2 + m
    def turf_uvs(o, faces):
        uvl = o.data.uv_layers.get("UVMap") or o.data.uv_layers.active
        for p in faces:
            for li in p.loop_indices:
                co = o.matrix_world @ o.data.vertices[o.data.loops[li].vertex_index].co; u, v = tl(co.x, -co.y)
                uvl.data[li].uv = (u / 8.0, v / 8.0)
    n_synturf = 0
    o25 = next(iter(C.objs("open_25_")), None)
    if o25: turf_uvs(o25, o25.data.polygons); n_synturf += len(o25.data.polygons)
    gt = bpy.data.objects.get("grass_turf_osm")
    if gt:
        C.set_material(gt, M["synturf"], 1); faces = []
        for p in gt.data.polygons:
            c = gt.matrix_world @ p.center
            if in_turf(c.x, -c.y): p.material_index = 1; faces.append(p)
        turf_uvs(gt, faces); n_synturf += len(faces)
    fw = bpy.data.objects.get("footways")
    if fw: swap(fw, "concrete", 2.0)
    for o in C.objs("kit_"):
        if o.name.endswith("_paving"): swap(o, "pavers", 1.3)
        elif o.name.endswith("_pitchstrip"): swap(o, "dirt", 3.0)

    # ---- sidewalks: pavers on top, painted kerb bands on the kerb faces
    sk = bpy.data.objects.get("sidewalks")
    n_kerb = 0
    if sk:
        C.set_material(sk, M["pavers"], 0); C.set_material(sk, M["kerb"], 1)
        for p in sk.data.polygons:
            side = abs(p.normal.z) < 0.5; p.material_index = 1 if side else 0; n_kerb += side
        C.box_uv(sk, 1.3); sw["pavers"] = sw.get("pavers", 0) + 1; sw["kerb"] = 1

    # ---- carriageway: main asphalt on secondary/tertiary faces, weathered lanes elsewhere (nearest centreline)
    segs = []             # (a, b, major, line index, width) for every carriageway centreline segment
    for li, l in enumerate(C.S["road_lines"]):
        if l["hw"] == "footway": continue
        major = l["hw"] in MAJOR and float(l["w"]) >= 5.5
        for a, b in zip(l["xz"], l["xz"][1:]): segs.append((a, b, major, li, float(l["w"])))
    SC = 20.0; sgrid = {}
    for i, (a, b, *_) in enumerate(segs):
        for gx in range(int(math.floor(min(a[0], b[0]) / SC)) - 1, int(math.floor(max(a[0], b[0]) / SC)) + 2):
            for gz in range(int(math.floor(min(a[1], b[1]) / SC)) - 1, int(math.floor(max(a[1], b[1]) / SC)) + 2):
                sgrid.setdefault((gx, gz), []).append(i)
    def nearest_major(x, z):
        best, maj = 1e9, False
        for i in sgrid.get((int(math.floor(x / SC)), int(math.floor(z / SC))), ()):
            (ax, az), (bx, bz), m = segs[i][:3]; dx, dz = bx - ax, bz - az; L2 = dx * dx + dz * dz or 1e-9
            t = max(0, min(1, ((x - ax) * dx + (z - az) * dz) / L2)); d = math.hypot(x - ax - t * dx, z - az - t * dz)
            if d < best: best, maj = d, m
        return maj
    def crosses_other(q, li, tan):
        """True if the marking quad q reaches into the corridor of another, non-parallel road (side roads, connectors)."""
        for x, z in q + [((q[0][0] + q[2][0]) / 2, (q[0][1] + q[2][1]) / 2)]:
            for i in sgrid.get((int(math.floor(x / SC)), int(math.floor(z / SC))), ()):
                (ax, az), (bx, bz), _, lj, w = segs[i]
                if lj == li: continue
                dx, dz = bx - ax, bz - az; L2 = dx * dx + dz * dz
                if L2 < 1e-6 or abs(dx * tan[0] + dz * tan[1]) / math.sqrt(L2) > 0.9: continue
                t = max(0, min(1, ((x - ax) * dx + (z - az) * dz) / L2))
                if math.hypot(x - ax - t * dx, z - az - t * dz) < w / 2 + 0.4: return True
        return False
    cw = bpy.data.objects.get("carriageway"); n_lane = 0
    if cw:
        C.set_material(cw, M["asphalt"], 0); C.set_material(cw, M["lane"], 1)
        for p in cw.data.polygons:
            c = p.center; lane = not nearest_major(c.x, -c.y); p.material_index = 1 if lane else 0; n_lane += lane
        C.box_uv(cw, 2.8); sw["asphalt"] = 1; sw["lane"] = 1

    # ---- road markings
    grid = TriGrid(C.S["roads"]["carriageway"])
    keep_tris = [list(map(tuple, t)) for k in ("footway", "sidewalk") for t in C.S["roads"].get(k, [])]
    for o in C.objs("kit_"):
        if o.type == "MESH" and (o.name.endswith("_paving") or o.name.endswith("_pitchstrip")):
            me = o.data; me.calc_loop_triangles(); mw = o.matrix_world
            for lt in me.loop_triangles:
                if lt.normal.z > 0.5:
                    ws = [mw @ me.vertices[v].co for v in lt.vertices]; keep_tris.append([(w.x, -w.y) for w in ws])
    keep = PolyGrid(keep_tris)                    # footway / sidewalk / kit paving footprints: no decal may overlap
    placed = PolyGrid()                           # decals placed so far: patches and manholes may not overlap them
    n_clipped = 0
    def paint(q):
        nonlocal n_clipped
        if keep.hits(q): n_clipped += 1; return False
        add_poly(bp, q, PAINT_Y); placed.add(q); return True
    from collections import defaultdict
    key = lambda p: (round(p[0] * 2) / 2, round(p[1] * 2) / 2)
    RL = C.S["road_lines"]; nodes = defaultdict(list)
    for i, l in enumerate(RL):
        P = l["xz"]
        for j, p in enumerate(P):
            if j > 0: nodes[key(p)].append((i, j, -1))
            if j < len(P) - 1: nodes[key(p)].append((i, j, 1))
    junctions = []        # (x, z, clear radius) where a centre line must stop
    for k, arms in nodes.items():
        if len(arms) >= 3:
            junctions.append((k[0], k[1], max(float(RL[i]["w"]) for i, _, _ in arms) / 2 + 1.5))
    JC = 25.0; jgrid = {}
    for jx, jz, r in junctions: jgrid.setdefault((int(math.floor(jx / JC)), int(math.floor(jz / JC))), []).append((jx, jz, r))
    def near_junction(x, z, extra=0.0):
        gx, gz = int(math.floor(x / JC)), int(math.floor(z / JC))
        for dx in (-1, 0, 1):
            for dz in (-1, 0, 1):
                for jx, jz, r in jgrid.get((gx + dx, gz + dz), ()):
                    if math.hypot(x - jx, z - jz) < r + extra: return True
        return False

    # zebra crossings: nodes where two differently named major roads meet; clusters within 15 m count once
    cands = []
    for k, arms in nodes.items():
        names = {RL[i]["name"] for i, _, _ in arms if RL[i]["name"]}
        maj = [a for a in arms if RL[a[0]]["hw"] in MAJOR and float(RL[a[0]]["w"]) >= 5.5]
        if len(arms) >= 3 and len(names) >= 2 and len(maj) >= 2:
            score = len(maj) + len(names) + 2 * any(RL[a[0]]["hw"] == "secondary" for a in arms)
            cands.append((score, k, arms))
    cands.sort(key=lambda c: (-c[0], c[1]))
    chosen = []
    for sc, k, arms in cands:
        if all(math.hypot(k[0] - c[1][0], k[1] - c[1][1]) > 15 for c in chosen) and len(chosen) < 9: chosen.append((sc, k, arms))
    chosen_nodes = [c[1] for c in chosen]
    zebra_zone = []        # (x, z, radius) where centre dashes give way to the crossing
    bp = bmesh.new(); n_zebra = n_stripes = n_dash = n_edge = 0
    for sc, k, arms in chosen:
        R = max(float(RL[i]["w"]) for i, _, _ in arms) / 2
        made = False
        for i, j, d in arms:
            l = RL[i]
            if l["hw"] not in MAJOR or float(l["w"]) < 5.5: continue
            P = l["xz"][j:] if d > 0 else l["xz"][:j + 1][::-1]
            S_ = cumlen(P); dist = R + 2.2
            if S_[-1] < dist + 2.0: continue
            (cx, cz), t = at(P, S_, dist)
            if any(math.hypot(cx - n[0], cz - n[1]) < R + 1.0 for n in chosen_nodes if n != k): continue
            W = float(l["w"]); nx, nz = -t[1], t[0]; s = -W / 2 + 0.35; got = 0
            while s + 0.5 <= W / 2 - 0.3:
                m = s + 0.25; q = rect((cx + nx * m, cz + nz * m), t, 3.0, 0.5)
                if grid.all_in(q) and paint(q): got += 1
                s += 1.0
            if got >= 2:
                n_zebra += 1; n_stripes += got; made = True; zebra_zone.append((cx, cz, 3.5))
                sl = rect((cx + t[0] * 2.4, cz + t[1] * 2.4), t, 0.3, W - 0.7)        # stop line
                if grid.all_in(sl): paint(sl)
        if not made: chosen_nodes.remove(k)
    in_zebra = lambda x, z: any(math.hypot(x - a, z - b) < r for a, b, r in zebra_zone)

    # dashed centre lines (3 m dash / 4.5 m gap) on secondary/tertiary, edge lines on Hill Road
    tang = lambda a, b: ((b[0] - a[0]) / (math.hypot(b[0] - a[0], b[1] - a[1]) or 1), (b[1] - a[1]) / (math.hypot(b[0] - a[0], b[1] - a[1]) or 1))
    for li, l in enumerate(RL):
        if l["hw"] not in MAJOR or float(l["w"]) < 5.5: continue
        P = l["xz"]; S_ = cumlen(P); s = 1.5
        if S_[-1] < 20 and not l["name"]: continue          # short unnamed connectors inside junctions
        while s + 3.0 <= S_[-1]:
            for a, b in pieces(P, S_, s, s + 3.0):
                m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
                if near_junction(*m) or in_zebra(*m): continue
                q = strip(a, b, 0.0, 0.06)
                if grid.all_in(q) and not crosses_other(q, li, tang(a, b)) and paint(q): n_dash += 1
            s += 7.5
        if "Hill Road" in (l["name"] or "") and S_[-1] >= 20:
            off = float(l["w"]) / 2 - 0.3; s = 0.0
            while s < S_[-1] - 0.2:
                for a, b in pieces(P, S_, s, min(S_[-1], s + 2.5)):
                    for side in (-1, 1):
                        q = strip(a, b, side * off, 0.075)
                        mx, mz = (q[0][0] + q[2][0]) / 2, (q[0][1] + q[2][1]) / 2
                        if near_junction(mx, mz, -0.5) or in_zebra(mx, mz): continue
                        if grid.all_in(q) and not crosses_other(q, li, tang(a, b)) and paint(q): n_edge += 1
                s += 2.5
    # ---- St Peter's playground (SITE): hockey markings, parking bays, basketball court lines - same paint material
    site_n = {"hockey_lines": 0, "bay_lines": 0, "court_lines": 0, "clipped": 0}
    def spaint(q, kind, y=PAINT_Y):
        if keep.hits(q): site_n["clipped"] += 1; return
        add_poly(bp, q, y); site_n[kind] += 1
    F = frame(T["c"], T["h"]); fd = SITE["field"]; hl, hw, e = fd["length"] / 2, fd["width"] / 2, LINE_W / 2
    ph, cr = fd["post_half"], fd["circle_r"]
    hq = [lseg(F, (0, -hl), (0, hl))] + [lseg(F, (-hw, v), (hw, v)) for v in fd["mid_lines"]]
    for s in (-1, 1):
        bl = s * hl; qv = s * (hl - fd["quarter_from_backline"]); sv = bl - s * fd["spot_from_backline"]
        hq += [lseg(F, (s * hw, -hl - e), (s * hw, hl + e)), lseg(F, (-hw - e, bl), (hw + e, bl)), lseg(F, (-hw, qv), (hw, qv)),
               lseg(F, (-ph, bl - s * cr), (ph, bl - s * cr)), lrect(F, -0.075, sv - 0.075, 0.075, sv + 0.075)]
        hq += larc(F, (ph, bl), cr, 0.0, -s * math.pi / 2, 24) + larc(F, (-ph, bl), cr, math.pi, math.pi + s * math.pi / 2, 24)
    for q in hq: spaint(q, "hockey_lines")
    PK = SITE["parking"]; Pf = frame(PK["c"], PK["h"]); v0, v1 = PK["bay_line_v"]; bu = PK["bay_line_u"]
    for q in [lseg(Pf, (u, v0), (u, v1)) for u in bu] + [lseg(Pf, (bu[0] - e, v0), (bu[-1] + e, v0))]: spaint(q, "bay_lines")
    CT = SITE["court"]; Cf = frame(CT["c"], CT["h"]); cw_, cl_ = CT["lines"]; chw, chl = cw_ / 2, cl_ / 2; kh = CT["key"][0] / 2
    cq = [lseg(Cf, (-chw, 0), (chw, 0))] + larc(Cf, (0, 0), CT["circle_r"], 0, math.tau, 32)
    for s in (-1, 1):
        bl = s * chl; ft = bl - s * CT["key"][1]; bv = bl - s * CT["basket_from_baseline"]; r3 = CT["three_r"]
        cq += [lseg(Cf, (s * chw, -chl - e), (s * chw, chl + e)), lseg(Cf, (-chw - e, bl), (chw + e, bl)),
               lseg(Cf, (-kh, bl), (-kh, ft)), lseg(Cf, (kh, bl), (kh, ft)), lseg(Cf, (-kh, ft), (kh, ft)),
               lseg(Cf, (-r3, bl), (-r3, bv)), lseg(Cf, (r3, bl), (r3, bv))]
        cq += larc(Cf, (0, ft), CT["circle_r"], 0, math.tau, 32) + larc(Cf, (0, bv), r3, 0.0, -s * math.pi, 32)
    for q in cq: spaint(q, "court_lines", COURT_LINE_Y)

    mk = C.coll("L1_Markings")
    o_paint = C.obj_from_bm(bp, "L1_road_markings", mk, [M["paint"]])

    # ---- road detail: repair patches, trench scars, manholes (seeded along carriageway roads)
    road = [l for l in RL if l["hw"] in ("secondary", "tertiary", "residential", "living_street", "service")]
    lens = [cumlen(l["xz"])[-1] for l in road]; tot = sum(lens)
    def pick(r):
        u = r.random() * tot
        for l, L in zip(road, lens):
            if u <= L: return l, L
            u -= L
        return road[-1], lens[-1]
    r = C.rng("L1_patches"); bd = bmesh.new(); n_patch = n_trench = 0
    for kind, want in (("patch", 150), ("trench", 24)):
        tries = 0; got = 0
        while got < want and tries < want * 8:
            tries += 1; l, L = pick(r); P = l["xz"]; S_ = cumlen(P); w = float(l["w"])
            c, t = at(P, S_, r.random() * L)
            if kind == "patch":
                al, ac = r.uniform(0.8, 3.8), r.uniform(0.7, min(2.6, w - 0.6)); off = r.uniform(-1, 1) * max(0.0, w / 2 - ac / 2 - 0.2)
                ang = math.radians(r.uniform(-10, 10))
            else:
                al, ac = r.uniform(6, 16), r.uniform(0.45, 0.8); off = r.choice((-1, 1)) * max(0.0, w / 2 - 0.9); ang = 0.0
            ca, sa = math.cos(ang), math.sin(ang); tt = (t[0] * ca - t[1] * sa, t[0] * sa + t[1] * ca)
            q = rect((c[0] - t[1] * off, c[1] + t[0] * off), tt, al, ac)
            if grid.all_in(q + [((q[0][0] + q[2][0]) / 2, (q[0][1] + q[2][1]) / 2)]) and not keep.hits(q) and not placed.hits(q):
                add_poly(bd, q, PATCH_Y); placed.add(q); got += 1
        if kind == "patch": n_patch = got
        else: n_trench = got
    rd = C.coll("L1_RoadDetail")
    o_patch = C.obj_from_bm(bd, "L1_asphalt_patches", rd, [M["lane"], M["asphalt"]]); C.box_uv(o_patch, 3.0)
    for p in o_patch.data.polygons:      # repairs read as the other asphalt: weathered on main roads, fresh-dark on lanes
        c = p.center; p.material_index = 0 if nearest_major(c.x, -c.y) else 1

    r = C.rng("L1_manholes"); bm = bmesh.new(); uvl = bm.loops.layers.uv.new("UVMap"); n_mh = 0; tries = 0
    while n_mh < 80 and tries < 600:
        tries += 1; l, L = pick(r); P = l["xz"]; S_ = cumlen(P); w = float(l["w"])
        c, t = at(P, S_, r.random() * L); off = r.uniform(-1, 1) * max(0.0, w / 4)
        cx, cz = c[0] - t[1] * off, c[1] + t[0] * off; rad = r.choice((0.3, 0.3, 0.35, 0.45))
        if near_junction(cx, cz, -1.0) or not grid.all_in([(cx + rad, cz), (cx - rad, cz), (cx, cz + rad), (cx, cz - rad)]): continue
        a0 = r.random() * math.tau; ring = [(math.cos(a0 + math.tau * i / 16), math.sin(a0 + math.tau * i / 16)) for i in range(16)]
        poly = [(cx + rad * u, cz + rad * v) for u, v in ring]
        if keep.hits(poly) or placed.hits(poly): continue
        add_poly(bm, poly, MANHOLE_Y, [((u + 1) / 2, (v + 1) / 2) for u, v in ring], uvl); placed.add(poly)
        n_mh += 1
    o_mh = C.obj_from_bm(bm, "L1_manhole_covers", rd, [M["manhole"]])

    # ---- St Peter's cemetery grave plots (earth decals between concrete paths) and the raised basketball court slab
    CM = SITE["cemetery"]; Mf = frame(CM["c"], CM["h"]); pu, pv = CM["plot"][0] / 2, CM["plot"][1] / 2
    rows_v = [(i - (CM["rows"] - 1) / 2) * CM["row_pitch"] for i in range(CM["rows"])]
    bpl = bmesh.new(); graves = []
    for v in rows_v:
        for u in CM["col_u"]:
            q = lrect(Mf, u - pu, v - pv, u + pu, v + pv)
            if keep.hits(q): site_n["clipped"] += 1; continue
            add_poly(bpl, q, DECAL_Y); graves.append((Mf(u, v), Mf(u - pu + 0.3, v)))
    st = C.coll("L1_Site")
    o_plots = C.obj_from_bm(bpl, "L1_cemetery_plots", st, [M["dirt"]]); C.box_uv(o_plots, 3.0)
    sx, sl_, sh_ = CT["slab"]; corners = [Cf(-sx / 2, -sl_ / 2), Cf(sx / 2, -sl_ / 2), Cf(sx / 2, sl_ / 2), Cf(-sx / 2, sl_ / 2)]
    bs = bmesh.new(); bot = [bs.verts.new(V(x, z, 0.0)) for x, z in corners]; top = [bs.verts.new(V(x, z, sh_)) for x, z in corners]
    ftop = bs.faces.new(top); ftop.material_index = 0; ftop.normal_update()
    if ftop.normal.z < 0: ftop.normal_flip()
    ctr = sum((v.co for v in top), Vector()) / 4
    for i in range(4):
        f = bs.faces.new([bot[i], bot[(i + 1) % 4], top[(i + 1) % 4], top[i]]); f.material_index = 1; f.normal_update()
        if f.normal.dot(f.calc_center_median() - ctr) < 0: f.normal_flip()
    o_slab = C.obj_from_bm(bs, "L1_basketball_court", st, [M["court"], M["concrete"]]); C.box_uv(o_slab, 2.0)
    o_slab["layer"] = "L1"; o_plots["layer"] = "L1"; o_plots["decal"] = True; o_plots.visible_shadow = False
    for o in (o_paint, o_patch, o_mh):
        o["layer"] = "L1"; o["decal"] = True
        o.visible_shadow = False          # a lifted decal must not cast a visible offset shadow

    # ---- self-check: decal height over the carriageway and gap to footway / sidewalk / paving surfaces
    from mathutils.bvhtree import BVHTree
    def bvh(objs):
        vs, fs = [], []
        for o in objs:
            if not o or o.type != "MESH": continue
            mw = o.matrix_world; base = len(vs)
            vs += [mw @ v.co for v in o.data.vertices]; fs += [[base + i for i in p.vertices] for p in o.data.polygons]
        return BVHTree.FromPolygons(vs, fs) if fs else None
    t_cw = bvh([cw]); t_keep = bvh([fw, sk] + [o for o in C.objs("kit_") if o.name.endswith(("_paving", "_pitchstrip"))])
    t_all = bvh([g, cw, fw, sk, o_slab] + C.objs("open_") + C.objs("grass_") + [o for o in C.objs("kit_") if o.name.endswith(("_paving", "_pitchstrip"))])
    up, dn = Vector((0, 0, 1)), Vector((0, 0, -1))
    offs, gaps, n_close, below, n_below = [], [], 0, [], 0
    for o in (o_paint, o_patch, o_mh, o_plots):
        mw = o.matrix_world
        for p in o.data.polygons:
            ctr = mw @ p.center
            for pt in [ctr] + [ctr.lerp(mw @ o.data.vertices[v].co, 0.98) for v in p.vertices]:
                if t_all:
                    h = t_all.ray_cast(pt, dn, 1.0)
                    if h[0] is not None: below.append(pt.z - h[0].z); n_below += below[-1] < 0.0199
                if t_cw:
                    h = t_cw.ray_cast(pt + up * 0.001, dn, 1.0)
                    if h[0] is not None: offs.append(pt.z - h[0].z)
                if t_keep:
                    d = [abs(pt.z - h[0].z) for h in (t_keep.ray_cast(pt, dn, 0.5), t_keep.ray_cast(pt, up, 0.5)) if h[0] is not None]
                    if d:
                        gaps.append(min(d)); n_close += min(d) < 0.02
    info["decal_check"] = {"over_carriageway_min_m": round(min(offs), 4) if offs else None, "over_carriageway_max_m": round(max(offs), 4) if offs else None,
                           "samples": len(offs), "keepout_hits": len(gaps), "min_gap_to_footway_sidewalk_m": round(min(gaps), 4) if gaps else None,
                           "faces_within_2cm": n_close, "markings_clipped_off_footways": n_clipped,
                           "min_gap_to_surface_below_m": round(min(below), 4) if below else None,
                           "max_gap_to_surface_below_m": round(max(below), 4) if below else None, "samples_below_lt_2cm": n_below}

    site_info = write_site_json(graves)
    info.update({"st_peters_site": {**site_n, "synturf_faces": n_synturf, "graves": len(graves), "json": site_info,
                                    "tris": {o.name: C.tri_count(o) for o in (o_plots, o_slab)}}})
    info.update({"materials_new": len(M), "kerb_faces": n_kerb, "lane_faces": n_lane, "zebra_crossings": n_zebra, "zebra_stripes": n_stripes,
                 "zebra_junctions": [list(k) for k in chosen_nodes], "centre_dashes": n_dash, "edge_line_pieces": n_edge,
                 "patches": n_patch, "trenches": n_trench, "manholes": n_mh,
                 "tris": {o.name: C.tri_count(o) for o in (o_paint, o_patch, o_mh)}})
    return info
