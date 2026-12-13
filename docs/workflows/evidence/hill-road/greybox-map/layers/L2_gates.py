"""L2 gates: one consistent gate catalogue for compound walls and public open spaces (owner amg-env-art; collection
L2_Gates, objects L2_gate_*). Runs after L2_facades.py (name order); building doors stay with the facades layer.

* Every compound-wall run in scene.json comes from an OSM open-space polygon (prep_greybox: campuses, places of worship,
  cemeteries, recreation grounds and construction plots get a 1.8 m wall, pitches a 3.0 m fence). Runs are chained in
  list order and assigned to their enclosure by distance to the polygon ring (3.0 m runs only to pitches).
* Each enclosure gets a main gate on the run facing the nearest public road (secondary, tertiary, residential,
  living_street, service): gate centre <= 12 m from the carriageway edge, outward normal within 60 deg of the road,
  straight approach clear of footprints, walls and kit fences, 4 m apron clear of greybox trees, lamps and kit objects,
  leaf swing clear inside. Candidates slide along the run in 0.5 m steps; an OSM barrier=gate node within 5 m wins.
  Enclosures over 5,000 m2 or 300 m perimeter also get a service_gate on another side when one faces a road.
* The greybox wall object (boundary_walls_and_fences, merged) is superseded and rebuilt here from scene.json with the
  same 0.22 m thickness, heights, cleared spans and material, minus the openings (gap + 0.2 m between the pillars).
* Kit gates (St Peter's frontage, St Andrew's arch rebuilt in L2_Landmarks, Vaidya fence gate) are registered from the
  kit prims that built them and their enclosures get no extra main gate. Public opens with no wall get a free-standing
  pillar pair at the boundary point nearest a road; building-covered ones use a registered door when L2 facades has one.
* Gates are shared unit meshes (one per kind and pillar height) placed as instances; every gate is registered with
  C.add_access (heading = outward normal, Godot convention).
_DATA (embedded because the render-node staging copies only the greybox inputs and layers/*.py): open-space rings in game
x/z for each scene.json "opens" entry (typology/open-spaces-landmarks.json, matched on name, kind and area) and OSM
barrier=gate / entrance nodes inside the map bounds (osm/bandra-wide.osm, ODbL), both rounded to 0.01 m.
"""
import json, math, os, statistics
import bpy
import common as C

LAYER = 2
WALLED = {"school", "education", "hospital", "grave_yard", "cemetery", "recreation_ground", "place_of_worship", "studio", "construction"}
PUBLIC = {"school", "education", "hospital", "studio", "place_of_worship", "grave_yard", "cemetery", "park", "recreation_ground", "pitch"}
ROAD_HW = {"secondary", "tertiary", "residential", "living_street", "service"}
KIND_OF = {"school": "school_gate", "education": "school_gate", "hospital": "campus_gate", "studio": "campus_gate",
           "place_of_worship": "church_gate", "grave_yard": "cemetery_gate", "cemetery": "cemetery_gate",
           "recreation_ground": "playground_gate", "pitch": "playground_gate", "park": "garden_gate", "construction": "society_gate"}
MAX_ROAD, RELAXED_ROAD, APRON, STEP = 12.0, 25.0, 4.0, 0.5
KIT_ENCLOSURE = {"st_peters_frontage": "St. Peter's Church", "st_andrews_gate_and_wall": "Saint Andrew's",
                 "vaidya_ground": "General Arun Kumar Vaidya Playground"}

# bays left to right along local +x (metres); every bay gets 0.1 m clearance at the jambs, leaves = bay - 0.06
STYLE = {
    "society_gate":    dict(bays=[("slide", 4.0), ("pier", 0.45), ("wicket", 1.2)], pil=0.5, ph=2.4, lh=1.8, leaf="bars", mas="cream", iron="iron", board="wall", top="pyramid"),
    "school_gate":     dict(bays=[("double", 5.0)], pil=0.6, ph=3.0, lh=2.2, leaf="bars", mas="off_white", iron="iron", board="arch", top="slab"),
    "campus_gate":     dict(bays=[("double", 5.0)], pil=0.6, ph=3.0, lh=2.2, leaf="bars", mas="off_white", iron="iron", board="arch", top="slab"),
    "church_gate":     dict(bays=[("double", 4.0)], pil=0.55, ph=2.8, lh=2.1, leaf="bars", mas="cream", iron="iron", board=None, top="cross"),
    "playground_gate": dict(bays=[("single", 2.5), ("pier", 0.45), ("wicket", 1.2)], pil=0.45, ph=2.4, lh=2.0, leaf="mesh", mas="warm_grey", iron="rust", board=None, top="pyramid"),
    "cemetery_gate":   dict(bays=[("double", 2.5)], pil=0.5, ph=2.5, lh=1.9, leaf="bars", mas="off_white", iron="iron", board=None, top="pyramid"),
    "garden_gate":     dict(bays=[("double", 1.8)], pil=0.45, ph=2.4, lh=1.5, leaf="bars", mas="warm_grey", iron="green", board=None, top="pyramid"),
    "service_gate":    dict(bays=[("closed", 3.5)], pil=0.5, ph=2.4, lh=2.0, leaf="plain", mas="wall", iron="iron", board=None, top="slab"),
    # internal church gate 2 m in front of the church door: leaves swing outward (away from the door) and park at 90 deg
    "church_gate_inner": dict(bays=[("double", 4.0)], pil=0.55, ph=2.8, lh=2.1, leaf="bars", mas="cream", iron="iron", board=None, top="cross", swing="out"),
}
KIT_CUT_DEPTH, KIT_CUT_SIDE = 6.0, 0.3       # kit gates: no rebuilt wall within 6 m of the opening line, inside or outside
TURF_PLINTH_H = 0.6                          # D20: L3 draws the chain-link on the turf fence line; L2 keeps a plinth there
GAP_GATE_MIN, GAP_ROAD = 2.5, 12.0           # D21: unregistered wall gaps >= 2.5 m facing a road/path within 12 m get a gate
OPEN_ANGLE = math.radians(72.0)
NEW_MATS = []

def gap_of(kind): return sum(w for _, w in STYLE[kind]["bays"]) + 0.2
def half_cut(kind): return gap_of(kind) / 2 + STYLE[kind]["pil"] / 2          # wall removed up to the pillar centres
def side_margin(kind):
    st = STYLE[kind]; m = st["pil"] + 0.3
    if st["board"] == "wall": m += 2.0                                             # society board on the wall face
    if any(t == "slide" for t, _ in st["bays"]): m = max(m, st["pil"] + 0.62 * 4.0 + 0.3)   # slid leaf parks behind the wall
    return m

# ------------------------------------------------------------------ 2D helpers (game x/z)
def segd(px, pz, ax, az, bx, bz):
    dx, dz = bx - ax, bz - az; L2 = dx * dx + dz * dz
    t = 0.0 if L2 < 1e-12 else max(0.0, min(1.0, ((px - ax) * dx + (pz - az) * dz) / L2))
    qx, qz = ax + t * dx, az + t * dz
    return math.hypot(px - qx, pz - qz), qx, qz

def clip_t(p0, p1, a0, a1, b0, b1):
    """Liang-Barsky: parameter interval (t0, t1) of the local segment p0-p1 inside the rect [a0,a1]x[b0,b1], or None."""
    t0, t1 = 0.0, 1.0; dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    for p, q in ((-dx, p0[0] - a0), (dx, a1 - p0[0]), (-dy, p0[1] - b0), (dy, b1 - p0[1])):
        if abs(p) < 1e-12:
            if q < 0: return None
        else:
            r = q / p
            if p < 0: t0 = max(t0, r)
            else: t1 = min(t1, r)
            if t0 > t1: return None
    return (t0, t1)

def clip_seg(p0, p1, a0, a1, b0, b1):
    """Liang-Barsky: does the local segment p0-p1 touch the axis-aligned rect [a0,a1]x[b0,b1]?"""
    return clip_t(p0, p1, a0, a1, b0, b1) is not None

def seg_cross(a, b, c, d):
    def o(p, q, r): return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    return (o(a, b, c) * o(a, b, d) < 0) and (o(c, d, a) * o(c, d, b) < 0)

def seg_seg_d(p, q, a, b):
    if seg_cross(p, q, a, b): return 0.0
    return min(segd(*p, *a, *b)[0], segd(*q, *a, *b)[0], segd(*a, *p, *q)[0], segd(*b, *p, *q)[0])

def line_x(p, q, a, b):
    """Parameters (u on p-q, v on a-b) of the crossing of two segments, or None."""
    r = (q[0] - p[0], q[1] - p[1]); s = (b[0] - a[0], b[1] - a[1]); den = r[0] * s[1] - r[1] * s[0]
    if abs(den) < 1e-12: return None
    w = (a[0] - p[0], a[1] - p[1]); u = (w[0] * s[1] - w[1] * s[0]) / den; v = (w[0] * r[1] - w[1] * r[0]) / den
    return (u, v) if 0.0 <= u <= 1.0 and 0.0 <= v <= 1.0 else None

class Grid:
    def __init__(s, cell): s.c = cell; s.d = {}
    def add(s, item, x0, z0, x1, z1):
        for i in range(int(math.floor(x0 / s.c)), int(math.floor(x1 / s.c)) + 1):
            for j in range(int(math.floor(z0 / s.c)), int(math.floor(z1 / s.c)) + 1):
                s.d.setdefault((i, j), []).append(item)
    def query(s, x0, z0, x1, z1):
        out = set()
        for i in range(int(math.floor(x0 / s.c)), int(math.floor(x1 / s.c)) + 1):
            for j in range(int(math.floor(z0 / s.c)), int(math.floor(z1 / s.c)) + 1):
                out.update(s.d.get((i, j), ()))
        return sorted(out)

class Frame:
    """Gate frame: centre c, heading h (outward normal n = (-sin h, -cos h)), t = (cos h, -sin h) = local +x of the mesh."""
    def __init__(s, c, h):
        s.c, s.h = c, h % 360.0; r = math.radians(h); s.t = (math.cos(r), -math.sin(r)); s.n = (-math.sin(r), -math.cos(r))
    def loc(s, p): dx, dz = p[0] - s.c[0], p[1] - s.c[1]; return (dx * s.t[0] + dz * s.t[1], dx * s.n[0] + dz * s.n[1])
    def world(s, a, b): return (s.c[0] + s.t[0] * a + s.n[0] * b, s.c[1] + s.t[1] * a + s.n[1] * b)
    def bbox(s, rect, pad=0.0):
        pts = [s.world(a, b) for a in rect[:2] for b in rect[2:]]
        return (min(p[0] for p in pts) - pad, min(p[1] for p in pts) - pad, max(p[0] for p in pts) + pad, max(p[1] for p in pts) + pad)
    def hits_poly(s, pts, rect):
        """pts: closed polygon (triangle, footprint ring) in game x/z; rect = (a0, a1, b0, b1) in the frame."""
        pl = [s.loc(p) for p in pts]; a0, a1, b0, b1 = rect
        for p, q in zip(pl, pl[1:] + pl[:1]):
            if clip_seg(p, q, a0, a1, b0, b1): return True
        return C.inside(((a0 + a1) / 2, (b0 + b1) / 2), pl)
    def hits_seg(s, a, b, rect, pad=0.0):
        r = (rect[0] - pad, rect[1] + pad, rect[2] - pad, rect[3] + pad)
        return clip_seg(s.loc(a), s.loc(b), *r)

def heading_of(nx, nz): return math.degrees(math.atan2(-nx, -nz)) % 360.0
def ang_diff(a, b): d = abs(a - b) % 360.0; return min(d, 360.0 - d)

# ------------------------------------------------------------------ world model for the placement tests
class World:
    def __init__(s):
        import numpy as np
        s.fp = []; s.fp_grid = Grid(12.0)
        for b, o in C.footprints():
            if o is None: continue
            ring = [tuple(p) for p in b["fp"]]; xs = [p[0] for p in ring]; zs = [p[1] for p in ring]
            s.fp_grid.add(len(s.fp), min(xs), min(zs), max(xs), max(zs)); s.fp.append((ring, b))
        s.tri = []; s.tri_grid = Grid(6.0); s.tri_src = []        # obstacle triangles (x/z) from trees, lamps, kits, landmarks
        cols = ["Trees", "StreetLights", "Kits", "Landmarks", "L2_Landmarks"]
        for cn in cols:
            col = bpy.data.collections.get(cn)
            if col is None: continue
            src = "kit" if cn in ("Kits", "L2_Landmarks") else "tree" if cn == "Trees" else "lamp" if cn == "StreetLights" else "landmark"
            for o in col.all_objects:
                if o.type != "MESH" or o.hide_render or not len(o.data.polygons): continue
                me = o.data; me.calc_loop_triangles(); nv = len(me.vertices)
                co = np.empty(nv * 3, np.float64); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
                mw = np.array(o.matrix_world, np.float64); co = co @ mw[:3, :3].T + mw[:3, 3]
                t = np.empty(len(me.loop_triangles) * 3, np.int32); me.loop_triangles.foreach_get("vertices", t); t = t.reshape(-1, 3)
                zt = co[:, 2][t]; keep = (zt.min(1) < 2.2) & (zt.max(1) > 0.16)
                for tri in t[keep]:
                    P = co[tri]; pts = [(float(P[k, 0]), float(-P[k, 1])) for k in range(3)]
                    xs = [p[0] for p in pts]; zs = [p[1] for p in pts]
                    s.tri_grid.add(len(s.tri), min(xs), min(zs), max(xs), max(zs)); s.tri.append(pts); s.tri_src.append(src)
        s.road = []; s.road_grid = Grid(10.0)
        for ln in C.S["road_lines"]:
            pts = ln["xz"]
            for a, b in zip(pts, pts[1:]):
                s.road_grid.add(len(s.road), min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1]))
                s.road.append((tuple(a), tuple(b), ln["w"], ln["hw"], ln["name"] or ""))
        s.surf = []; s.surf_grid = Grid(6.0)                        # carriageway / footway / sidewalk triangles
        for k in ("carriageway", "footway", "sidewalk"):
            for tri in C.S["roads"][k]:
                pts = [tuple(p) for p in tri]; xs = [p[0] for p in pts]; zs = [p[1] for p in pts]
                s.surf_grid.add(len(s.surf), min(xs), min(zs), max(xs), max(zs)); s.surf.append(pts)
        s.walls = []; s.wall_grid = Grid(8.0)                       # rebuilt wall centrelines (filled by plan_walls)
        s.placed = []                                               # (Frame, body rect) of gates placed so far

    def road_near(s, x, z, radius=RELAXED_ROAD + 10, classes=ROAD_HW):
        """Nearest carriageway edge distance, centreline point and road of an allowed class."""
        best = None
        for i in s.road_grid.query(x - radius, z - radius, x + radius, z + radius):
            a, b, w, hw, nm = s.road[i]
            if classes is not None and hw not in classes: continue
            d, qx, qz = segd(x, z, a[0], a[1], b[0], b[1]); e = d - w / 2
            if best is None or e < best[0]: best = (e, (qx, qz), nm, hw, w)
        return best

    def blocked(s, F, rect, what, own_run=None, srcs=None):
        """Does rect (frame-local) touch footprints / obstacle triangles / walls / road surfaces / placed gates?"""
        x0, z0, x1, z1 = F.bbox(rect, 0.3)
        if "fp" in what:
            for i in s.fp_grid.query(x0, z0, x1, z1):
                if F.hits_poly(s.fp[i][0], rect): return "building"
        if "obs" in what:
            for i in s.tri_grid.query(x0, z0, x1, z1):
                if (srcs is None or s.tri_src[i] in srcs) and F.hits_poly(s.tri[i], rect): return s.tri_src[i]
        if "wall" in what:
            for i in s.wall_grid.query(x0, z0, x1, z1):
                w = s.walls[i]
                if own_run is not None and (w["run"] in own_run if isinstance(own_run, (set, frozenset)) else w["run"] == own_run): continue
                if F.hits_seg(w["a"], w["b"], rect, 0.11): return "wall"
        if "surf" in what:
            for i in s.surf_grid.query(x0, z0, x1, z1):
                if F.hits_poly(s.surf[i], rect): return "road"
        if "gate" in what:
            for G, r in s.placed:
                if math.hypot(G.c[0] - F.c[0], G.c[1] - F.c[1]) > 30: continue
                gx = [G.world(a, b) for a in r[:2] for b in r[2:]]
                ring = [gx[0], gx[1], gx[3], gx[2]]
                if F.hits_poly(ring, rect): return "gate"
        return None

    def approach_clear(s, F, q, own_run=None):
        p = F.world(0.0, 0.35)
        for i in s.fp_grid.query(min(p[0], q[0]) - 1, min(p[1], q[1]) - 1, max(p[0], q[0]) + 1, max(p[1], q[1]) + 1):
            ring = s.fp[i][0]
            if C.inside(q, ring) or any(seg_cross(p, q, a, b) for a, b in zip(ring, ring[1:] + ring[:1])): return "building"
        for i in s.wall_grid.query(min(p[0], q[0]) - 1, min(p[1], q[1]) - 1, max(p[0], q[0]) + 1, max(p[1], q[1]) + 1):
            w = s.walls[i]
            if seg_cross(p, q, w["a"], w["b"]): return "wall"
        for i in s.tri_grid.query(min(p[0], q[0]) - 1, min(p[1], q[1]) - 1, max(p[0], q[0]) + 1, max(p[1], q[1]) + 1):
            if s.tri_src[i] != "kit": continue
            t = s.tri[i]
            if any(seg_cross(p, q, a, b) for a, b in zip(t, t[1:] + t[:1])): return "kit"
        return None

# ------------------------------------------------------------------ zones of a gate in its frame (a along t, b along n)
def body_rect(kind):
    st = STYLE[kind]; g = gap_of(kind); return (-g / 2 - st["pil"], g / 2 + st["pil"], -st["pil"] / 2, st["pil"] / 2)

def opening_rect(kind): g = gap_of(kind); return (-g / 2, g / 2, -0.3, 0.3)

def apron_rect(kind): g = gap_of(kind); p = STYLE[kind]["pil"]; return (-g / 2 - p, g / 2 + p, max(0.15, p / 2 + 0.02), APRON)

def leaf_layout(kind):
    """[(hinge (a, b), direction (da, db), length, closed?)] in the frame; leaves swing inward (-b)."""
    st = STYLE[kind]; x = -gap_of(kind) / 2 + 0.1; out = []
    if st.get("swing") == "out": ca, sa = math.cos(math.pi / 2), -1.0               # outward, parked at 90 deg
    else: ca, sa = math.cos(OPEN_ANGLE), math.sin(OPEN_ANGLE)
    for typ, w in st["bays"]:
        if typ == "double":
            L = w / 2 - 0.04; out += [((x + 0.02, 0.0), (ca, -sa), L, False), ((x + w - 0.02, 0.0), (-ca, -sa), L, False)]
        elif typ == "single": out.append(((x + 0.03, 0.0), (ca, -sa), w - 0.06, False))
        elif typ == "wicket": out.append(((x + 0.03, 0.0), (1.0, 0.0), w - 0.06, True))
        elif typ == "closed":
            L = w / 2 - 0.04; out += [((x + 0.02, 0.0), (1.0, 0.0), L, True), ((x + w - 0.02, 0.0), (-1.0, 0.0), L, True)]
        elif typ == "slide": out.append(((x - 0.62 * w, -0.36), (1.0, 0.0), w, True))
        x += w
    return out

def inner_rect(kind):
    """Leaf swing zone: inside (-b) for inward leaves, outside (+b) for outward-swinging ones."""
    a0 = b0 = 1e9; a1 = b1 = -1e9
    for (ha, hb), (da, db), L, _ in leaf_layout(kind):
        for a, b in ((ha, hb), (ha + da * L, hb + db * L)): a0, a1, b0, b1 = min(a0, a), max(a1, a), min(b0, b), max(b1, b)
    if STYLE[kind].get("swing") == "out": return (a0 - 0.1, a1 + 0.1, 0.15, max(b1, 0.0) + 0.25)
    return (a0 - 0.1, a1 + 0.1, min(b0, 0.0) - 0.25, -0.15)

def leaf_widths(kind): return sum(L for _, _, L, _ in leaf_layout(kind) if True)

# ------------------------------------------------------------------ materials
def materials(wall_mat):
    def reuse(face_name, fb, color, rough=0.85, metal=0.0):
        m = bpy.data.materials.get("mat_L2_" + face_name)
        if m is not None: return m
        m = C.pbr("L2g_" + fb, color, rough, metal); NEW_MATS.append(m.name); return m
    def own(name, color, rough, metal=0.0):
        m = C.pbr("L2g_" + name, color, rough, metal)
        if m.name not in NEW_MATS: NEW_MATS.append(m.name)
        return m
    return {"cream": reuse("wall_cream", "pillar_cream", (1.0, 0.93, 0.78)),
            "off_white": reuse("wall_off_white", "pillar_white", (0.98, 0.97, 0.93)),
            "warm_grey": reuse("wall_warm_grey", "pillar_warm_grey", (0.84, 0.80, 0.73)),
            "wall": wall_mat,
            "iron": reuse("iron", "iron_dark", (0.09, 0.13, 0.10), 0.5, 0.6),
            "rust": own("iron_rust", (0.42, 0.20, 0.12), 0.7, 0.4),
            "green": own("iron_green", (0.16, 0.36, 0.22), 0.6, 0.4),
            "concrete": reuse("concrete_light", "threshold_concrete", (0.84, 0.83, 0.80), 0.9),
            "board": own("board_blank", (0.14, 0.24, 0.42), 0.55)}

# ------------------------------------------------------------------ unit meshes (Blender local: x along the wall, +y outward, z up)
def obox(bm, o, d, a0, a1, b0, b1, z0, z1, mi, skip=()):
    n = (-d[1], d[0])
    P = lambda a, b, z: bm.verts.new((o[0] + d[0] * a + n[0] * b, o[1] + d[1] * a + n[1] * b, z))
    v = [P(a0, b0, z0), P(a1, b0, z0), P(a1, b1, z0), P(a0, b1, z0), P(a0, b0, z1), P(a1, b0, z1), P(a1, b1, z1), P(a0, b1, z1)]
    for k, f in (("bot", (0, 3, 2, 1)), ("top", (4, 5, 6, 7)), ("s0", (0, 1, 5, 4)), ("s1", (1, 2, 6, 5)), ("s2", (2, 3, 7, 6)), ("s3", (3, 0, 4, 7))):
        if k not in skip: bm.faces.new([v[i] for i in f]).material_index = mi

def xprism(bm, prof_xz, y0, y1, mi):
    """Polygon in the local x/z plane (counter-clockwise seen from +y) extruded from y0 to y1."""
    import bmesh
    f0 = [bm.verts.new((x, y0, z)) for x, z in prof_xz]; f1 = [bm.verts.new((x, y1, z)) for x, z in prof_xz]
    fs = [bm.faces.new(list(reversed(f1))), bm.faces.new(f0)]
    n = len(prof_xz)
    for i in range(n): fs.append(bm.faces.new([f0[i], f0[(i + 1) % n], f1[(i + 1) % n], f1[i]]))
    for f in fs: f.material_index = mi
    bmesh.ops.recalc_face_normals(bm, faces=fs)

def yprism(bm, prof_yz, x0, x1, mi):
    import bmesh
    f0 = [bm.verts.new((x0, y, z)) for y, z in prof_yz]; f1 = [bm.verts.new((x1, y, z)) for y, z in prof_yz]
    fs = [bm.faces.new(list(reversed(f0))), bm.faces.new(f1)]
    n = len(prof_yz)
    for i in range(n): fs.append(bm.faces.new([f0[i], f0[(i + 1) % n], f1[(i + 1) % n], f1[i]]))
    for f in fs: f.material_index = mi
    bmesh.ops.recalc_face_normals(bm, faces=fs)

def leaf(bm, hinge, d, L, H, style, mi):
    T = 0.025; o = hinge
    obox(bm, o, d, 0.0, 0.06, -T, T, 0.10, H, mi); obox(bm, o, d, L - 0.06, L, -T, T, 0.10, H, mi)
    obox(bm, o, d, 0.06, L - 0.06, -T, T, 0.10, 0.17, mi, skip=("s1", "s3")); obox(bm, o, d, 0.06, L - 0.06, -T, T, H - 0.07, H, mi, skip=("s1", "s3"))
    if style == "mesh":
        n = max(2, int((L - 0.12) / 0.2))
        for k in range(1, n): a = 0.06 + (L - 0.12) * k / n; obox(bm, o, d, a - 0.01, a + 0.01, -0.01, 0.01, 0.17, H - 0.07, mi, skip=("bot", "top"))
        m = max(2, int((H - 0.24) / 0.2))
        for k in range(1, m): z = 0.17 + (H - 0.24) * k / m; obox(bm, o, d, 0.06, L - 0.06, -0.01, 0.01, z - 0.01, z + 0.01, mi, skip=("s1", "s3"))
        return
    z_sheet = 0.17
    if style == "plain":
        z_sheet = 0.62 * H; obox(bm, o, d, 0.06, L - 0.06, -0.012, 0.012, 0.17, z_sheet, mi, skip=("s1", "s3"))
    else:
        zm = 0.42 * H; obox(bm, o, d, 0.06, L - 0.06, -T, T, zm - 0.03, zm + 0.03, mi, skip=("s1", "s3"))
    n = max(2, int((L - 0.12) / 0.14))
    for k in range(1, n):
        a = 0.06 + (L - 0.12) * k / n; obox(bm, o, d, a - 0.012, a + 0.012, -0.012, 0.012, z_sheet, H - 0.07, mi, skip=("bot", "top"))

def pillar(bm, cx, w, ph, top, mi_m):
    h = w / 2; obox(bm, (cx, 0.0), (1.0, 0.0), -h, h, -h, h, 0.0, ph, mi_m, skip=("bot",))
    c = h + 0.06; obox(bm, (cx, 0.0), (1.0, 0.0), -c, c, -c, c, ph, ph + 0.1, mi_m)
    if top == "pyramid":
        z0, z1 = ph + 0.1, ph + 0.32; k = h * 0.85
        a = [bm.verts.new((cx - k, -k, z0)), bm.verts.new((cx + k, -k, z0)), bm.verts.new((cx + k, k, z0)), bm.verts.new((cx - k, k, z0))]
        tip = bm.verts.new((cx, 0.0, z1))
        for i in range(4): bm.faces.new([a[i], a[(i + 1) % 4], tip]).material_index = mi_m
    elif top == "cross":
        z0 = ph + 0.1; obox(bm, (cx, 0.0), (1.0, 0.0), -0.05, 0.05, -0.05, 0.05, z0, z0 + 0.75, mi_m, skip=("bot",))
        obox(bm, (cx, 0.0), (1.0, 0.0), -0.2, 0.2, -0.045, 0.045, z0 + 0.42, z0 + 0.52, mi_m)

def build_gate_mesh(kind, ph, wall_h, M):
    st = STYLE[kind]; g = gap_of(kind); pil = st["pil"]; H = st["lh"]
    order = [st["mas"], st["iron"], "concrete"] + (["board"] if st["board"] else [])
    mats = [M[k] for k in order]; MI_M, MI_I, MI_C, MI_B = 0, 1, 2, 3
    def build(bm):
        for sx in (-1, 1): pillar(bm, sx * (g / 2 + pil / 2), pil, ph, "slab" if st["board"] == "arch" else st["top"], MI_M)
        x = -g / 2 + 0.1
        for typ, w in st["bays"]:
            if typ == "pier": pillar(bm, x + w / 2, w, ph - 0.25, st["top"] if st["top"] != "cross" else "pyramid", MI_M)
            x += w
        for (ha, hb), (da, db), L, _ in leaf_layout(kind): leaf(bm, (ha, hb), (da, db), L, H, st["leaf"], MI_I)
        if wall_h > H + 0.3 and st["leaf"] == "mesh":         # pitch fences: mesh transom over the opening up to the fence top
            obox(bm, (-g / 2, 0.0), (1.0, 0.0), 0.0, g, -0.03, 0.03, wall_h - 0.08, wall_h, MI_I)
            obox(bm, (-g / 2, 0.0), (1.0, 0.0), 0.0, g, -0.03, 0.03, H + 0.12, H + 0.2, MI_I)
            n = int(g / 0.2)
            for k in range(1, n): a = g * k / n; obox(bm, (-g / 2, 0.0), (1.0, 0.0), a - 0.01, a + 0.01, -0.01, 0.01, H + 0.2, wall_h - 0.08, MI_I, skip=("bot", "top"))
        yprism(bm, [(-0.45, 0.0), (1.05, 0.0), (0.45, 0.06), (-0.45, 0.06)], -g / 2, g / 2, MI_C)
        if st["board"] == "arch":
            X = g / 2 + pil + 0.05; z0 = ph + 0.1; n = 10
            top = [(X - 2 * X * k / n, z0 + 0.6 + 0.35 * (1 - ((X - 2 * X * k / n) / X) ** 2)) for k in range(n + 1)]
            xprism(bm, [(-X, z0), (X, z0)] + top, -0.14, 0.14, MI_B)
        elif st["board"] == "wall":
            x0 = g / 2 + pil + 0.15; obox(bm, (0.0, 0.0), (1.0, 0.0), x0, x0 + 1.8, 0.112, 0.15, 0.95, 1.5, MI_B)
    name = "L2_gate_mesh_%s_h%02d" % (kind, round(ph * 10))
    me = C.unit_mesh(name, build, mats)
    if not me.uv_layers:
        uvl = me.uv_layers.new(name="UVMap"); out = [0.0] * (2 * len(me.loops))
        for f in me.polygons:
            n = f.normal; ax = max(range(3), key=lambda i: abs(n[i]))
            for li in f.loop_indices:
                co = me.vertices[me.loops[li].vertex_index].co
                u, v = ((co.y, co.z) if ax == 0 else (co.x, co.z) if ax == 1 else (co.x, co.y))
                out[2 * li], out[2 * li + 1] = u / 1.5, v / 1.5
        uvl.data.foreach_set("uv", out)
    return me

# ------------------------------------------------------------------ walls: runs, enclosures, rebuild
def plan_walls():
    clear = C.K["clear_walls"] if C.K else []
    runs = []; prev = None
    for a, b, h in C.S["walls"]:
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        if L < 0.05: prev = None; continue
        if any(C.inside(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), r) for r in clear): prev = None; continue
        if prev is not None and abs(prev[0] - a[0]) < 1e-3 and abs(prev[1] - a[1]) < 1e-3 and runs[-1]["h"] == h:
            runs[-1]["pts"].append(tuple(b))
        else:
            runs.append({"pts": [tuple(a), tuple(b)], "h": h, "cuts": []})
        prev = b
    for r in runs:
        s = [0.0]
        for p, q in zip(r["pts"], r["pts"][1:]): s.append(s[-1] + math.hypot(q[0] - p[0], q[1] - p[1]))
        r["s"] = s; r["len"] = s[-1]
    return runs

def run_point(r, s):
    pts, S_ = r["pts"], r["s"]; s = max(0.0, min(r["len"], s))
    for i in range(len(pts) - 1):
        if S_[i + 1] >= s or i == len(pts) - 2:
            L = S_[i + 1] - S_[i]; t = 0.0 if L < 1e-9 else (s - S_[i]) / L
            return (pts[i][0] + (pts[i + 1][0] - pts[i][0]) * t, pts[i][1] + (pts[i + 1][1] - pts[i][1]) * t)

def straight(r, s0, s1, tol=0.2):
    p, q = run_point(r, s0), run_point(r, s1); L = math.hypot(q[0] - p[0], q[1] - p[1])
    if L < 1e-6: return None
    for k, sv in enumerate(r["s"]):
        if s0 < sv < s1 and segd(*r["pts"][k], *p, *q)[0] > tol: return None
    return p, q

def wall_pieces(runs, fills=(), low=()):
    """Rebuilt wall pieces [(a, b, run index or -1 for fills, height, u0, u1)]: runs minus their cuts, plus fill pieces
    (a, b, h, why). Pieces lying on a `low` polyline (St Peter's turf fence line, L3 chain-link) become a plinth."""
    out = []
    def on_low(p): return min(segd(p[0], p[1], *A_, *B_)[0] for A_, B_ in low) <= 1.0
    for ri, r in enumerate(runs):
        for k in range(len(r["pts"]) - 1):
            A, B = r["pts"][k], r["pts"][k + 1]; s0, s1 = r["s"][k], r["s"][k + 1]; L = s1 - s0
            if L < 0.05: continue
            iv = [(s0, s1)]
            for c0, c1 in r["cuts"]:
                nxt = []
                for u0, u1 in iv:
                    if c1 <= u0 or c0 >= u1: nxt.append((u0, u1)); continue
                    if c0 > u0: nxt.append((u0, c0))
                    if c1 < u1: nxt.append((c1, u1))
                iv = nxt
            dx, dz = (B[0] - A[0]) / L, (B[1] - A[1]) / L
            for u0, u1 in iv:
                if u1 - u0 < 0.05: continue
                a = (A[0] + dx * (u0 - s0), A[1] + dz * (u0 - s0)); b = (A[0] + dx * (u1 - s0), A[1] + dz * (u1 - s0))
                h = r["h"]
                if low and all(on_low(p) for p in (a, b, ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2))): h = TURF_PLINTH_H
                out.append((a, b, ri, h, u0, u1))
    for f in fills:
        a, b, h = f[0], f[1], f[2]; L = math.hypot(b[0] - a[0], b[1] - a[1])
        if L >= 0.05: out.append((a, b, -1, h, 0.0, L))
    return out

def rebuild_walls(pieces, wall_mat, col):
    import bmesh
    bm = bmesh.new(); uvl = bm.loops.layers.uv.new("UVMap"); segs = []
    for a, b, ri, h, u0, u1 in pieces:
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        if L < 0.05: continue
        dx, dz = (b[0] - a[0]) / L, (b[1] - a[1]) / L; nx, nz = -dz * 0.11, dx * 0.11
        fp = [(a[0] + nx, a[1] + nz), (b[0] + nx, b[1] + nz), (b[0] - nx, b[1] - nz), (a[0] - nx, a[1] - nz)]
        v = [bm.verts.new(C.V(x, z, y)) for y in (0.0, h) for x, z in fp]
        quads = [((0, 3, 2, 1), None), ((4, 5, 6, 7), None), ((0, 1, 5, 4), (u0, u1)), ((2, 3, 7, 6), (u1, u0)),
                 ((1, 2, 6, 5), "end"), ((3, 0, 4, 7), "end")]
        for idx, mode in quads:
            f = bm.faces.new([v[i] for i in idx])
            for li, l in zip(idx, f.loops):
                co = l.vert.co
                if mode is None: l[uvl].uv = (co.x / 3.0, co.y / 3.0)
                elif mode == "end": l[uvl].uv = ((0.0 if li in (1, 2, 5, 6) else 0.22) / 3.0 + u1 / 3.0, co.z / 3.0)
                else: l[uvl].uv = (((u0 if li in (0, 4, 3, 7) else u1)) / 3.0, co.z / 3.0)
        segs.append((a, b, ri))
    bm.normal_update()
    o = C.obj_from_bm(bm, "L2_gate_walls", col, [wall_mat]); o["source"] = "scene.json walls minus gate openings"
    return o, len(segs), segs

# ------------------------------------------------------------------ kit gates (measured from the prims that built them)
def kit_gates():
    out = []
    if not C.K: return out
    G = {g["name"]: g["prims"] for g in C.K["groups"]}
    def rec(name, c, u, width, kind):
        nx, nz = u[1], -u[0]                                       # kit frames: +v = u turned left = inside
        out.append(dict(owner=name, c=(c[0], c[1]), n=(nx, nz), width=width, kind=kind))
    for p in G.get("st_peters_frontage", []):
        if p["p"] == "roof" and p.get("kind") == "gable_d" and abs(p["w"] - 5.8) < 0.05: rec("st_peters_frontage", p["c"], p["u"], 3.6, "church_gate"); break
    py = [p for p in G.get("st_andrews_gate_and_wall", []) if p["p"] == "box" and abs(p["y1"] - 5.2) < 0.01 and abs(p["w"] - 1.2) < 0.01]
    if len(py) == 2:
        c = ((py[0]["c"][0] + py[1]["c"][0]) / 2, (py[0]["c"][1] + py[1]["c"][1]) / 2); rec("st_andrews_gate_and_wall", c, py[0]["u"], 4.2, "church_gate")
    for p in G.get("vaidya_ground", []):
        if p["p"] == "box" and p["m"] == "kit_red" and abs(p["w"] - 4.8) < 0.05: rec("vaidya_ground", p["c"], p["u"], 3.8, "playground_gate"); break
    return out

# ------------------------------------------------------------------ candidate search
def try_frame(W, kind, F, own_run, free=False, road=True, cls=ROAD_HW, radius=RELAXED_ROAD + 10):
    """Returns (reason or None, road record)."""
    rd = W.road_near(*F.c, radius=radius, classes=cls)
    if rd is None and road: return "no road", None
    if rd is None: rd = (99.0, F.c, "", "", 0.0)
    e, q, nm, hw, w = rd
    v = (q[0] - F.c[0], q[1] - F.c[1]); L = math.hypot(*v) or 1.0
    if road and (v[0] * F.n[0] + v[1] * F.n[1]) / L < 0.5: return "not facing road", rd
    if W.blocked(F, opening_rect(kind) if not free else body_rect(kind), ("wall", "gate", "fp") + (("obs", "surf") if free else ()), own_run): return "opening blocked", rd
    if W.blocked(F, body_rect(kind), ("fp", "obs", "gate")): return "pillars blocked", rd
    r = W.blocked(F, apron_rect(kind), ("fp", "obs", "wall", "gate"), own_run if not free else None)
    if r: return "apron " + r, rd
    if W.blocked(F, inner_rect(kind), ("fp", "obs", "wall", "gate") + (("surf",) if free else ()), own_run if not free else None): return "leaf swing blocked", rd
    if not road: return None, rd
    edge = q if L <= w / 2 + 0.01 else (q[0] - v[0] / L * w / 2, q[1] - v[1] / L * w / 2)
    r = W.approach_clear(F, edge, own_run)
    if r: return "approach " + r, rd
    return None, rd

def wall_candidates(W, enc, kind, runs, osm, limit, avoid=None, target=None, toward=None, host_ring=None, cls=ROAD_HW, radius=RELAXED_ROAD + 10):
    """target = (x, z): gate declared by another layer (site file); search within 4 m of it, no road test.
    toward + host_ring: enclosure nested in a walled campus; the gate opens into the campus (outside point inside host_ring)
    and faces the campus gate at toward; no road test."""
    st = STYLE[kind]; hc = half_cut(kind); m = side_margin(kind); best = None; why = {}
    for ri in enc["runs"]:
        r = runs[ri]; s = hc + m
        while s <= r["len"] - hc - m + 1e-6:
            ch = straight(r, s - hc - m, s + hc + m)
            if ch is None: why["bend"] = why.get("bend", 0) + 1; s += STEP; continue
            if any(not (s + hc + 0.5 <= c0 or s - hc - 0.5 >= c1) for c0, c1 in r["cuts"]): s += STEP; continue
            p, q = ch; tx, tz = q[0] - p[0], q[1] - p[1]; L = math.hypot(tx, tz); tx, tz = tx / L, tz / L
            c = run_point(r, s); n = (-tz, tx)
            pin = (c[0] + n[0] * 1.5, c[1] + n[1] * 1.5); pout = (c[0] - n[0] * 1.5, c[1] - n[1] * 1.5)
            ins_a, ins_b = C.inside(pin, enc["ring"]), C.inside(pout, enc["ring"])
            if ins_a == ins_b: why["side"] = why.get("side", 0) + 1; s += STEP; continue
            if ins_a: n = (-n[0], -n[1])
            F = Frame(c, heading_of(*n))
            if target is not None and math.hypot(c[0] - target[0], c[1] - target[1]) > 4.0: s += STEP; continue
            if host_ring is not None:
                po = (c[0] + n[0] * 2.0, c[1] + n[1] * 2.0); vt = (toward[0] - c[0], toward[1] - c[1]); Lt = math.hypot(*vt) or 1.0
                if not C.inside(po, host_ring): why["outside host"] = why.get("outside host", 0) + 1; s += STEP; continue
                if (vt[0] * n[0] + vt[1] * n[1]) / Lt < -0.2: why["not facing host gate"] = why.get("not facing host gate", 0) + 1; s += STEP; continue
            rd = W.road_near(*c, radius=radius, classes=cls)
            if target is None and toward is None and (rd is None or rd[0] > limit): why["far"] = why.get("far", 0) + 1; s += STEP; continue
            if avoid and (ang_diff(F.h, avoid[0]) < 60 or math.hypot(c[0] - avoid[1][0], c[1] - avoid[1][1]) < 20):
                s += STEP; continue
            bad, rd = try_frame(W, kind, F, ri, road=target is None and toward is None, cls=cls, radius=radius)
            if rd is None: rd = (99.0, c, "", "", 0.0)
            if bad: why[bad] = why.get(bad, 0) + 1; s += STEP; continue
            e, qq, nm, hw, w = rd; v = (qq[0] - c[0], qq[1] - c[1]); Lv = math.hypot(*v) or 1
            face = (v[0] * F.n[0] + v[1] * F.n[1]) / Lv
            osm_d = min((math.hypot(g[0] - c[0], g[1] - c[1]) for g in osm), default=99.0)
            score = max(e, 0.0) + 4.0 * (1.0 - face) - (8.0 if osm_d < 5.0 else 0.0) + 0.001 * ri
            if target is not None: score = math.hypot(c[0] - target[0], c[1] - target[1])
            if toward is not None: score = math.hypot(c[0] - toward[0], c[1] - toward[1]) + 4.0 * (1.0 - (vt[0] * n[0] + vt[1] * n[1]) / Lt)
            if best is None or score < best[0]:
                best = (score, dict(run=ri, s=s, F=F, road=nm, hw=hw, edge=round(max(e, 0.0), 2), osm=osm_d < 5.0))
            s += STEP
    return (best[1] if best else None), why

def free_candidates(W, ring, kind, limit, osm=(), offs=(0.4, 1.0, 1.6, 2.4, 3.2)):
    """Free-standing pillar pair on the boundary of an unwalled open; offs = outward offsets (negative = inside the ring,
    for small opens whose outline already reaches the carriageway)."""
    best = None; why = {}; n_ = len(ring)
    area2 = sum(ring[i][0] * ring[(i + 1) % n_][1] - ring[(i + 1) % n_][0] * ring[i][1] for i in range(n_))
    for i in range(n_):
        A, B = ring[i], ring[(i + 1) % n_]; L = math.hypot(B[0] - A[0], B[1] - A[1])
        if L < 0.5: continue
        tx, tz = (B[0] - A[0]) / L, (B[1] - A[1]) / L
        n = (tz, -tx) if area2 > 0 else (-tz, tx)                  # outward normal of a ccw (x/z) ring
        k = 0.0
        while k <= L + 1e-6:
            for off in offs:
                c = (A[0] + tx * k + n[0] * off, A[1] + tz * k + n[1] * off)
                if (off > 0) == C.inside(c, ring): continue
                F = Frame(c, heading_of(*n)); rd = W.road_near(*c)
                if rd is None or rd[0] > limit: why["far"] = why.get("far", 0) + 1; continue
                bad, rd = try_frame(W, kind, F, None, free=True)
                if bad: why[bad] = why.get(bad, 0) + 1; continue
                e = max(rd[0], 0.0); osm_d = min((math.hypot(g[0] - c[0], g[1] - c[1]) for g in osm), default=99.0)
                score = e + 0.3 * abs(off) - (8.0 if osm_d < 5.0 else 0.0)
                if best is None or score < best[0]: best = (score, dict(F=F, road=rd[2], hw=rd[3], edge=round(e, 2), off=off, osm=osm_d < 5.0))
                break
            k += 1.0
    return (best[1] if best else None), why

# ------------------------------------------------------------------ apply
def apply(ctx):
    info = {}; col = C.coll("L2_Gates")
    D = json.loads(_DATA); rings = D["open_rings"]; osm = D["osm_gates"]
    opens = C.S["opens"]
    cw = bpy.data.objects.get("boundary_walls_and_fences")
    wall_mat = bpy.data.materials.get("mat_L2_wall_weathered_white") or (cw.data.materials[0] if cw and cw.data.materials else C.pbr("L2g_wall", (0.9, 0.88, 0.82)))
    M = materials(wall_mat)
    W = World()
    runs = plan_walls()
    for ri, r in enumerate(runs):
        for a, b in zip(r["pts"], r["pts"][1:]):
            W.wall_grid.add(len(W.walls), min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])); W.walls.append({"a": a, "b": b, "run": ri})

    # enclosures: each run -> the open whose ring it lies on (3.0 m fences only on pitches)
    def ring_d(p, ring): return min(segd(p[0], p[1], *ring[i], *ring[(i + 1) % len(ring)])[0] for i in range(len(ring)))
    walled = [i for i, o in enumerate(opens) if o["kind"] == "pitch" or (o["kind"] in WALLED and o["area"] >= 300)]
    enc = {}
    for ri, r in enumerate(runs):
        votes = {}
        for a, b in zip(r["pts"], r["pts"][1:]):
            mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            cand = [(ring_d(mid, rings[i][1]), opens[i]["area"], i) for i in walled if (r["h"] > 2.5) == (opens[i]["kind"] == "pitch")]
            d, _, i = min(cand); votes[i] = votes.get(i, 0) + 1
        oi = max(sorted(votes), key=lambda i: votes[i]); r["enc"] = oi
        e = enc.setdefault(oi, {"open": oi, "name": opens[oi]["name"] or "%s %d" % (opens[oi]["kind"], rings[oi][0]), "kind": opens[oi]["kind"],
                                "ring": [tuple(p) for p in rings[oi][1]], "area": opens[oi]["area"], "way": rings[oi][0], "runs": []})
        e["runs"].append(ri)
    for e in enc.values():
        ring = e["ring"]; e["perim"] = sum(math.hypot(ring[(i + 1) % len(ring)][0] - ring[i][0], ring[(i + 1) % len(ring)][1] - ring[i][1]) for i in range(len(ring)))
        inside_b = [b["way"] for b, o in C.footprints() if o is not None and b["type"] in ("T3", "T4", "T5") and C.inside(tuple(b["fp"][0]), ring)]
        if inside_b: e["society_buildings"] = inside_b[:6]

    gates = []                                                   # dicts: kind, F, owner, enclosure, role, source, edge, run, s
    # ---- kit gates first (registered, never duplicated)
    kit_by_enc = {}
    for kg in kit_gates():
        F = Frame(kg["c"], heading_of(*kg["n"])); rd = W.road_near(*F.c)
        fwd = W.road_near(F.c[0] + F.n[0] * 3, F.c[1] + F.n[1] * 3); back = W.road_near(F.c[0] - F.n[0] * 3, F.c[1] - F.n[1] * 3)
        if fwd and back and fwd[0] > back[0]: F = Frame(kg["c"], F.h + 180.0); kg["flipped"] = True
        oi = next((i for i, o in enumerate(opens) if o["name"] == KIT_ENCLOSURE[kg["owner"]]), None)
        gates.append(dict(kind=kg["kind"], F=F, owner=kg["owner"], enclosure=opens[oi]["name"] if oi is not None else kg["owner"], open=oi, role="main",
                          source="kit", width=kg["width"], edge=round(max(rd[0], 0.0), 2) if rd else None, road=rd[2] if rd else None))
        kit_by_enc[oi] = kg["owner"]
        W.placed.append((F, (-kg["width"] / 2 - 0.5, kg["width"] / 2 + 0.5, -0.5, 0.5)))

    # ---- D17: no rebuilt wall across a kit gate's opening band, 6 m inside and outside (covers its 4 m aprons)
    kit_cut = []
    for g in gates:
        F = g["F"]; hw = g["width"] / 2 + KIT_CUT_SIDE + 0.11
        for ri, r in enumerate(runs):
            for k in range(len(r["pts"]) - 1):
                t = clip_t(F.loc(r["pts"][k]), F.loc(r["pts"][k + 1]), -hw, hw, -KIT_CUT_DEPTH, KIT_CUT_DEPTH)
                if t is None: continue
                s0, L = r["s"][k], r["s"][k + 1] - r["s"][k]
                c = (s0 + t[0] * L - 0.05, s0 + t[1] * L + 0.05); r["cuts"].append(c)
                kit_cut.append({"gate": g["owner"], "run": ri, "cut_m": round(c[1] - c[0], 2),
                                "at": [round(v, 2) for v in run_point(r, (c[0] + c[1]) / 2)]})
    info["kit_gate_wall_cuts"] = kit_cut

    # ---- St Peter's site (written by L1_ground, optional): declared turf gate, parking yard = vehicle gate
    site_path = os.path.join(C.LAYERS, "site_st_peters.json"); site = None; forced = {}; kind_over = {}
    if os.path.exists(site_path):
        try: site = json.load(open(site_path, encoding="utf-8"))
        except ValueError: site = None
    if isinstance(site, dict):
        fg = (site.get("fence") or {}).get("gate") or {}
        to = (site.get("turf") or {}).get("osm_open")
        if fg.get("centre_xz") and to is not None: forced[int(to)] = tuple(fg["centre_xz"][:2])
        po = (site.get("parking") or {}).get("osm_open")
        if po is not None: kind_over[int(po)] = "service_gate"

    # ---- nesting: an open lying (>= 60 % of its ring) inside a larger walled or kit-gated open
    host = {}
    for i in range(len(opens)):
        ring = rings[i][1]
        hs = [j for j in range(len(opens)) if j != i and (j in enc or j in kit_by_enc) and opens[j]["area"] > opens[i]["area"]
              and sum(C.inside(tuple(p), [tuple(q) for q in rings[j][1]]) for p in ring) >= 0.6 * len(ring)]
        if hs: host[i] = min(hs, key=lambda j: opens[j]["area"])
    def host_gate(i):
        j = host.get(i)
        return next((g for g in gates if g["open"] == j and g["role"] == "main"), None) if j is not None else None

    # ---- main and service gates on the walls
    no_gate = []
    for oi in sorted(enc, key=lambda i: (-enc[i]["area"], i)):
        e = enc[oi]; kind = kind_over.get(oi, KIND_OF[e["kind"]])
        main = None
        if oi in kit_by_enc:
            main = next(g for g in gates if g["open"] == oi)
        else:
            best, why = (None, {})
            if oi in forced:
                best, why = wall_candidates(W, e, kind, runs, osm, MAX_ROAD, target=forced[oi])
                if best: best["site"] = True
            if best is None: best, why = wall_candidates(W, e, kind, runs, osm, MAX_ROAD)
            relaxed = False; hg = host_gate(oi)
            if best is None and hg is not None:                    # nested in a walled campus: open into the campus, toward its gate
                best, _ = wall_candidates(W, e, kind, runs, osm, MAX_ROAD, toward=hg["F"].c, host_ring=[tuple(p) for p in rings[host[oi]][1]])
                if best: best["edge"] = None; best["nested"] = hg["enclosure"]
            if best is None: best, _ = wall_candidates(W, e, kind, runs, osm, RELAXED_ROAD); relaxed = best is not None
            if best is None:                                       # remote: nearest road or footway of any class
                best, _ = wall_candidates(W, e, kind, runs, osm, 150.0, cls=None, radius=150.0); relaxed = best is not None
            if best is None:
                no_gate.append({"enclosure": e["name"], "reason": why}); continue
            main = place(W, runs, gates, e, kind, best, "main", relaxed)
        if e["area"] > 5000 or e["perim"] > 300:
            best, why = wall_candidates(W, e, "service_gate", runs, osm, MAX_ROAD, avoid=(main["F"].h, main["F"].c))
            if best: place(W, runs, gates, e, "service_gate", best, "service", False)
            else: e["service_reason"] = "no second road-facing side: %s" % json.dumps(why)

    # ---- public opens without a wall gate: kit, facade door, or a free-standing pillar pair
    doors = C.access_points(("building_door", "society_door", "landmark_door", "shop_stair_door"))
    have = {g["open"] for g in gates}
    no_entrance = []; via_door = []; via_host = {}
    for oi, o in enumerate(opens):
        if o["kind"] not in PUBLIC or oi in have: continue
        nm = o["name"] or "%s %d" % (o["kind"], rings[oi][0])
        if oi in enc: no_entrance.append({"open": nm, "reason": "walled, no gate position (see enclosures_without_gate)"}); continue
        if host_gate(oi) is not None: via_host[nm] = host_gate(oi)["enclosure"]; continue
        ring = [tuple(p) for p in rings[oi][1]]
        ways = {str(b["way"]) for b, ob in C.footprints() if C.inside((sum(p[0] for p in b["fp"]) / len(b["fp"]), sum(p[1] for p in b["fp"]) / len(b["fp"])), ring)}
        dr = [d for d in doors if d["owner"] in ways or C.inside((d["x"], d["z"]), ring) or ring_d((d["x"], d["z"]), ring) < 4.0]
        if dr and (not o["tris"] or o["area"] < 1500): via_door.append(nm); continue
        kind = KIND_OF[o["kind"]]
        if o["kind"] == "place_of_worship" or not o["tris"]: kind = "garden_gate"          # small or building-covered: pedestrian gate
        best, why = free_candidates(W, ring, kind, MAX_ROAD, osm)
        if best is None and kind != "garden_gate": kind = "garden_gate"; best, why = free_candidates(W, ring, kind, MAX_ROAD, osm)
        if best is None: best, why = free_candidates(W, ring, kind, RELAXED_ROAD, osm)
        if best is None: best, why = free_candidates(W, ring, kind, MAX_ROAD, osm, offs=(-0.6, -1.2, -1.8, -2.4))
        if best is None:
            if dr: via_door.append(o["name"] or o["kind"]); continue
            no_entrance.append({"open": o["name"] or "%s %d" % (o["kind"], rings[oi][0]), "reason": why}); continue
        F = best["F"]
        gates.append(dict(kind=kind, F=F, owner=rings[oi][0], enclosure=o["name"] or "%s %d" % (o["kind"], rings[oi][0]), open=oi, role="main",
                          source="free-standing" + (" osm" if best["osm"] else ""), edge=best["edge"], road=best["road"]))
        W.placed.append((F, body_rect(kind)))

    # ---- D18: St Andrew's church compound (walled, no street side): internal church gate on the arch -> church door line
    info["st_andrews_internal_gate"] = internal_church_gate(W, runs, gates, rings, opens, ring_d)

    # ---- D21: openings in walled rings that no gate or door explains
    fills = []
    info["wall_gaps"] = gap_pass(W, runs, gates, fills, rings, opens, enc, kit_by_enc, ring_d)
    kit_ed = {}                                                  # greybox kit object name -> editable L2 copy (original superseded)
    info["wall_gaps"]["shared_edges"].append(vaidya_garden_gate(gates, rings, opens, kit_ed))

    # ---- site report: turf / parking gates, the court (unfenced, inside a walled campus or open)
    info["site_st_peters"] = "absent"
    if isinstance(site, dict):
        rep = {}
        for key, oi in (("turf", (site.get("turf") or {}).get("osm_open")), ("parking", (site.get("parking") or {}).get("osm_open"))):
            g = next((g for g in gates if g["open"] == oi), None)
            rep[key] = ("%s at %s%s" % (g["kind"], [round(v, 1) for v in g["F"].c], " (site gate)" if g.get("site") else "")) if g else "no gate"
        ct = (site.get("basketball_court") or {}).get("centre_xz")
        if ct:
            host = [i for i in enc if C.inside(tuple(ct[:2]), enc[i]["ring"])]
            rep["court"] = ("unfenced slab inside %s, entered by its gate" % enc[host[0]]["name"]) if host else "unfenced slab, open from the street"
        info["site_st_peters"] = rep

    # ---- build: rebuilt walls, instanced gate meshes, access points
    if cw is not None: C.supersede(cw, LAYER)
    low = []
    if isinstance(site, dict) and (site.get("fence") or {}).get("polyline_xz"):
        P = [tuple(p[:2]) for p in site["fence"]["polyline_xz"]]
        if P[0] == P[-1]: P = P[:-1]
        low = [(P[i], P[(i + 1) % len(P)]) for i in range(len(P))]
    wpieces = wall_pieces(runs, fills, low)
    wo, pieces, wsegs = rebuild_walls(wpieces, wall_mat, col)
    info["kit_leaves_opened"] = open_kit_leaves(gates, col, kit_ed)
    info["kit_aprons_cleared"] = clear_kit_apron(gates, kit_ed)
    info["kit_objects_replaced"] = sorted(kit_ed)
    plinth = [p for p in wpieces if p[3] == TURF_PLINTH_H]
    info["turf_plinth"] = {"pieces": len(plinth), "length_m": round(sum(math.hypot(p[1][0] - p[0][0], p[1][1] - p[0][1]) for p in plinth), 1),
                           "height_m": TURF_PLINTH_H, "why": "L3_site_fence (3 m chain-link) stands on the turf fence line; L2 keeps a plinth there"}
    by_kind = {}; tris = C.tri_count(wo); dists = []
    for k, g in enumerate(gates):
        if g.get("nested"): g["source"] += " nested"
        if g["source"] == "kit":
            C.add_access(g["F"].c[0], g["F"].c[1], g["F"].h, g["width"], g["kind"], g["owner"], LAYER, enclosure=g["enclosure"], role="main", source="kit",
                         **({"gate_object": g["leaf_obj"]} if g.get("leaf_obj") else {}))
            if g.get("leaf_obj"): tris += C.tri_count(bpy.data.objects[g["leaf_obj"]])
            by_kind.setdefault(g["kind"] + " (kit)", 0); by_kind[g["kind"] + " (kit)"] += 1
            if g["edge"] is not None: dists.append(g["edge"])
            continue
        if g.get("no_model"):                                   # D21: registered opening, no gate model fits
            C.add_access(g["F"].c[0], g["F"].c[1], g["F"].h, g["width"], g["kind"], g["owner"], LAYER, enclosure=str(g["enclosure"]), role=g["role"],
                         source=g["source"], model="none")
            by_kind[g["kind"] + " (no model)"] = by_kind.get(g["kind"] + " (no model)", 0) + 1
            if g["edge"] is not None: dists.append(g["edge"])
            continue
        kind = g["kind"]; sty = g.get("style", kind); st = STYLE[sty]
        wall_h = runs[g["run"]]["h"] if g.get("run") is not None else 1.8
        ph = max(st["ph"], round(wall_h + 0.25, 1))
        me = build_gate_mesh(sty, ph, wall_h if g.get("run") is not None else 0.0, M)
        o = C.instance(me, "L2_gate_%s_%02d" % (kind, k), C.V(g["F"].c[0], g["F"].c[1], 0.0), col, rot=(0.0, 0.0, math.radians(g["F"].h)))
        o["gate_kind"] = kind; o["enclosure"] = str(g["enclosure"]); o["role"] = g["role"]; o["source"] = g["source"]
        g["obj"] = o.name; tris += C.tri_count(o)
        extra = {"internal": True} if g.get("internal") else {}
        C.add_access(g["F"].c[0], g["F"].c[1], g["F"].h, gap_of(sty), kind, g["owner"], LAYER, enclosure=str(g["enclosure"]), role=g["role"],
                     source=g["source"], gate_object=o.name, **extra)
        by_kind[kind] = by_kind.get(kind, 0) + 1
        if g["edge"] is not None: dists.append(g["edge"])

    # ---- self-check
    narrow = 0                                                   # leaves must fit their bay and the bays the clear gap
    for g in gates:
        if g["source"] == "kit" or g.get("no_model"): continue
        sty = g.get("style", g["kind"])
        bays = [b for b in STYLE[sty]["bays"] if b[0] != "pier"]
        if any(L > w + 1e-6 for (t, w), L in zip(bays, _bay_leaf_lengths(sty))): narrow += 1
        elif gap_of(sty) + 1e-6 < sum(w for _, w in STYLE[sty]["bays"]): narrow += 1
    overlap = 0; blocked = []
    for g in gates:
        if g["source"] == "kit" or g.get("no_model"): continue
        F = g["F"]; sty = g.get("style", g["kind"]); orr = opening_rect(sty)
        for a, b, ri in wsegs:
            if F.hits_seg(a, b, (orr[0] + 0.02, orr[1] - 0.02, orr[2], orr[3]), 0.11): overlap += 1
        W.placed = [(G, r) for G, r in W.placed if G is not F]
        r = W.blocked(F, apron_rect(sty), ("fp", "obs", "gate"))
        if r: blocked.append({"gate": g["obj"], "by": r})
    for g in gates:
        if g["source"] == "kit":                                   # kit aprons: report only (kit geometry is not ours to move)
            F = g["F"]; r = W.blocked(F, (-g["width"] / 2, g["width"] / 2, 0.6, APRON), ("fp", "obs"), srcs=("tree", "lamp"))
            if r: blocked.append({"gate": g["owner"], "by": r, "kit": True})
    # rays through every opening, 6 m each way: no rebuilt wall may cross them (kit gates: required, others: reported)
    wgrid = Grid(8.0)
    for i, (a, b, ri) in enumerate(wsegs): wgrid.add(i, min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1]))
    def seg_hits_wall(p, q):
        for i in wgrid.query(min(p[0], q[0]) - 0.2, min(p[1], q[1]) - 0.2, max(p[0], q[0]) + 0.2, max(p[1], q[1]) + 0.2):
            a, b, ri = wsegs[i]
            if seg_seg_d(p, q, a, b) <= 0.11: return [round(v, 2) for v in ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)]
        return None
    wall6 = []
    for g in gates:
        if g.get("no_model"): continue
        F = g["F"]; w = g["width"] if g["source"] == "kit" else gap_of(g.get("style", g["kind"])); ho = max(0.3, w / 2 - 0.35)
        hits = [h for h in (seg_hits_wall(F.world(a, -KIT_CUT_DEPTH), F.world(a, KIT_CUT_DEPTH)) for a in (-ho, -ho / 2, 0.0, ho / 2, ho)) if h]
        if hits: wall6.append({"gate": g.get("obj", g["owner"]), "kind": g["kind"], "src": g["source"], "wall_at": hits[0], "rays_hit": len(hits)})
    door_wall = []
    for d in C.access_points(("landmark_door",)):
        h = math.radians(d["heading_deg"]); n = (-math.sin(h), -math.cos(h)); t = (math.cos(h), -math.sin(h))
        for a in (-d["width"] / 2 + 0.1, 0.0, d["width"] / 2 - 0.1):
            p = (d["x"] + t[0] * a + n[0] * 0.25, d["z"] + t[1] * a + n[1] * 0.25); q = (p[0] + n[0] * 1.75, p[1] + n[1] * 1.75)
            hw_ = seg_hits_wall(p, q)
            if hw_: door_wall.append({"door": [round(d["x"], 2), round(d["z"], 2)], "owner": d["owner"], "wall_at": hw_}); break
    public = [i for i, o in enumerate(opens) if o["kind"] in PUBLIC]
    entr = {g["open"] for g in gates}
    info.update({
        "gates_by_kind": dict(sorted(by_kind.items())), "gates_total": len(gates),
        "gates": [{"obj": g.get("obj", g["owner"]), "kind": g["kind"], "enclosure": g["enclosure"], "role": g["role"], "src": g["source"],
                   "xz": [round(g["F"].c[0], 1), round(g["F"].c[1], 1)], "heading": round(g["F"].h, 1), "road": g.get("road"), "edge_m": g["edge"]}
                  for g in gates],
        "enclosures": len(enc) + sum(1 for oi in kit_by_enc if oi not in enc),
        "enclosures_without_gate": no_gate,
        "service_gate_skipped": {e["name"]: e["service_reason"] for e in enc.values() if "service_reason" in e},
        "public_opens": len(public), "public_opens_without_entrance": no_entrance, "public_opens_via_door": via_door, "public_opens_via_host_gate": via_host,
        "public_opens_with_gate": sum(1 for i in public if i in entr),
        "road_edge_m": {"min": round(min(dists), 2), "median": round(statistics.median(dists), 2), "max": round(max(dists), 2)} if dists else None,
        "openings_narrower_than_leaves": narrow, "wall_overlapping_opening": overlap, "blocked_aprons": blocked,
        "gates_wall_within_6m": wall6, "kit_gates_wall_within_6m": sum(1 for w_ in wall6 if w_["src"] == "kit"),
        "landmark_doors_facing_wall_2m": door_wall,
        "walls_superseded": 1 if cw is not None else 0, "wall_runs": len(runs), "wall_pieces_rebuilt": pieces,
        "wall_segments_source": len(C.S["walls"]), "openings_cut": sum(len(r["cuts"]) for r in runs),
        "osm_gate_nodes_used": sum(1 for g in gates if "osm" in g["source"]),
        "relaxed_road_limit": [g["obj"] for g in gates if g.get("relaxed")],
        "unit_meshes": sorted({bpy.data.objects[g["obj"]].data.name for g in gates if "obj" in g}),
        "new_materials": NEW_MATS, "triangles_L2_gates": tris,
        "access_points_total": len(C.access_points()),
    })
    return info

def _bay_leaf_lengths(kind):
    """Leaf length(s) per non-pier bay: the widest single leaf for double/closed bays counts double."""
    out = []; lay = leaf_layout(kind); i = 0
    for typ, w in STYLE[kind]["bays"]:
        if typ == "pier": continue
        if typ in ("double", "closed"): out.append(lay[i][2] + lay[i + 1][2] + 0.04); i += 2
        elif typ == "slide": out.append(w - 0.06); i += 1                  # slid leaf: the bay must pass the full leaf
        else: out.append(lay[i][2]); i += 1
    return out

def place(W, runs, gates, e, kind, best, role, relaxed):
    F = best["F"]; r = runs[best["run"]]; hc = half_cut(kind)
    r["cuts"].append((best["s"] - hc, best["s"] + hc))
    g = dict(kind=kind, F=F, owner=e["way"], enclosure=e["name"], open=e["open"], role=role,
             source=("site" if best.get("site") else "wall") + (" osm" if best["osm"] else ""), edge=best["edge"], road=best["road"], run=best["run"],
             s=best["s"], relaxed=relaxed, site=best.get("site", False), nested=best.get("nested"))
    if best.get("nested"): g["road"] = "via " + best["nested"]
    gates.append(g); W.placed.append((F, body_rect(kind)))
    return g

# ------------------------------------------------------------------ D18: internal church gate (St Andrew's)
# ------------------------------------------------------------------ kit edits (greybox kit objects are superseded, never edited)
def kit_copy(name, ed):
    """Editable copy of greybox kit object `name` (same collections and materials, named L2_<name>); the original is superseded."""
    if name in ed: return ed[name]
    o = bpy.data.objects.get(name)
    if o is None or o.type != "MESH": return None
    me = o.data.copy(); me.name = "L2_" + o.data.name
    no = bpy.data.objects.new("L2_" + name, me); no.matrix_world = o.matrix_world.copy()
    for c_ in o.users_collection: c_.objects.link(no)
    C.supersede(o, LAYER); no["replaces"] = name; ed[name] = no
    return no

def kit_names(owner, ed):
    """Greybox kit objects of a kit group still in play (not superseded, or superseded by our own editable copy)."""
    return [o.name for o in list(bpy.data.objects) if o.type == "MESH" and o.name.startswith("kit_%s_" % owner) and (o.name in ed or not o.get("superseded_by"))]

def kit_islands(o):
    """bmesh of o in world space, vertex -> island index, islands as vertex lists."""
    import bmesh
    bm = bmesh.new(); bm.from_mesh(o.data); bm.transform(o.matrix_world); bm.verts.ensure_lookup_table()
    comp, isl = {}, []
    for v in bm.verts:
        if v.index in comp: continue
        st = [v]; comp[v.index] = len(isl); mem = [v]
        while st:
            x = st.pop()
            for e in x.link_edges:
                y = e.other_vert(x)
                if y.index not in comp: comp[y.index] = len(isl); st.append(y); mem.append(y)
        isl.append(mem)
    return bm, comp, isl

def kit_commit(o, bm):
    bm.transform(o.matrix_world.inverted()); bm.to_mesh(o.data); o.data.update(); bm.free()

def isl_box(F, mem):
    """Island extent in frame F: (a0, a1, b0, b1, y0, y1)."""
    ab = [F.loc((v.co.x, -v.co.y)) for v in mem]; ys = [v.co.z for v in mem]
    return (min(q[0] for q in ab), max(q[0] for q in ab), min(q[1] for q in ab), max(q[1] for q in ab), min(ys), max(ys))

def kit_drop(name, F, keep, ed):
    """Delete the islands of kit object `name` for which keep(box) is False (box from isl_box in F). Returns the count."""
    import bmesh
    src = ed.get(name) or bpy.data.objects.get(name)
    if src is None: return 0
    bm, comp, isl = kit_islands(src); kill = [i for i, m in enumerate(isl) if not keep(isl_box(F, m))]; bm.free()
    if not kill: return 0
    o = kit_copy(name, ed); bm, comp, isl = kit_islands(o)
    bmesh.ops.delete(bm, geom=[v for i in kill for v in isl[i]], context="VERTS"); kit_commit(o, bm)
    return len(kill)

def kit_cut_band(name, F, a_half, b0, b1, ed):
    """Cut kit prism object `name` (a hedge bed) across |a| <= a_half, b0 <= b <= b1 of frame F and cap the cut ends."""
    import bmesh
    from mathutils import Vector
    src = ed.get(name) or bpy.data.objects.get(name)
    if src is None: return 0
    bm, comp, isl = kit_islands(src)
    def inband(f):
        c = f.calc_center_median(); a, b = F.loc((c.x, -c.y)); return abs(a) < a_half - 1e-3 and b0 <= b <= b1
    def seg_in(p, q):                                            # Liang-Barsky: does edge p-q (frame a, b) pass through the band?
        t0, t1 = 0.0, 1.0
        for pp, qq in ((-(q[0] - p[0]), p[0] + a_half), (q[0] - p[0], a_half - p[0]), (-(q[1] - p[1]), p[1] - b0), (q[1] - p[1], b1 - p[1])):
            if abs(pp) < 1e-12:
                if qq < 0: return False
            else:
                r = qq / pp
                if pp < 0: t0 = max(t0, r)
                else: t1 = min(t1, r)
                if t0 > t1: return False
        return True
    hit = any(inband(f) for f in bm.faces) or any(seg_in(F.loc((e.verts[0].co.x, -e.verts[0].co.y)), F.loc((e.verts[1].co.x, -e.verts[1].co.y))) for e in bm.edges)
    bm.free()
    if not hit: return 0
    o = kit_copy(name, ed); bm, comp, isl = kit_islands(o)
    tn = Vector((F.t[0], -F.t[1], 0.0))
    for s in (-1, 1):
        p = F.world(s * a_half, 0.0)
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=Vector((p[0], -p[1], 0.0)), plane_no=tn)
    kill = [f for f in bm.faces if inband(f)]
    bmesh.ops.delete(bm, geom=kill, context="FACES")
    loose = [v for v in bm.verts if not v.link_faces]
    if loose: bmesh.ops.delete(bm, geom=loose, context="VERTS")
    on_cut = lambda v: abs(abs(F.loc((v.co.x, -v.co.y))[0]) - a_half) < 2e-3
    edges = [e for e in bm.edges if e.is_boundary and on_cut(e.verts[0]) and on_cut(e.verts[1])]
    if edges: bmesh.ops.holes_fill(bm, edges=edges, sides=0)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:]); kit_commit(o, bm)
    return len(kill)

def leaf_box(bm, a0, a1, b0, b1, y0, y1):
    vs = [bm.verts.new((a, b, y)) for y in (y0, y1) for b in (b0, b1) for a in (a0, a1)]
    for q in ((0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)): bm.faces.new([vs[i] for i in q])

def open_kit_leaves(gates, col, ed):
    """D17: a kit gate modelled with one closed leaf across its opening (vaidya_ground: a 3.8 x 1.55 m iron panel on the gate line)
    reads as shut. The kit object is superseded by a copy without that leaf, and the leaf is rebuilt as two halves swung 90 deg out
    on hinges just inside the posts (object L2_gate_kit_<owner>_leaves, registered as the access point's gate_object)."""
    import bmesh
    out = []
    for g in gates:
        if g["source"] != "kit": continue
        F = g["F"]; hw = g["width"] / 2
        is_leaf = lambda bx: (bx[0] >= -hw - 0.1 and bx[1] <= hw + 0.1 and bx[1] - bx[0] >= 1.2 * hw and bx[2] >= -0.25 and bx[3] <= 0.25
                              and bx[5] <= 2.2 and bx[5] - bx[4] >= 0.5)
        for nm0 in kit_names(g["owner"], ed):
            o0 = ed.get(nm0) or bpy.data.objects[nm0]
            bm, comp, isl = kit_islands(o0); leaf = [i for i, m in enumerate(isl) if is_leaf(isl_box(F, m))]
            if not leaf: bm.free(); continue
            mats = sorted({f.material_index for f in bm.faces if comp[f.verts[0].index] in leaf})
            y0 = min(v.co.z for i in leaf for v in isl[i]); y1 = max(v.co.z for i in leaf for v in isl[i]); bm.free()
            mat = o0.material_slots[mats[0]].material if mats and len(o0.material_slots) > mats[0] else None
            n_ = kit_drop(nm0, F, lambda bx: not is_leaf(bx), ed)
            lb = bmesh.new()
            for s in (-1, 1):
                a0, a1 = sorted((s * (hw - 0.04), s * (hw - 0.12))); leaf_box(lb, a0, a1, 0.2, 0.2 + hw - 0.1, y0, y1)
            bmesh.ops.recalc_face_normals(lb, faces=lb.faces[:])
            me = bpy.data.meshes.new("L2_gate_mesh_kit_%s_leaves" % g["owner"]); lb.to_mesh(me); lb.free()
            if mat is not None: me.materials.append(mat)
            lo = bpy.data.objects.new("L2_gate_kit_%s_leaves" % g["owner"], me); col.objects.link(lo)
            lo.location = C.V(F.c[0], F.c[1], 0.0); lo.rotation_euler = (0.0, 0.0, math.radians(F.h))
            lo["gate_kind"] = g["kind"]; lo["enclosure"] = str(g["enclosure"]); lo["role"] = "main"; lo["source"] = "kit leaf, swung open"
            g["leaf_obj"] = lo.name
            out.append({"gate": g["owner"], "kit_object": nm0, "replaced_by": "L2_" + nm0, "leaf_islands": n_, "leaves": lo.name,
                        "leaf_h": [round(y0, 2), round(y1, 2)], "swing": "out, 90 deg"})
    return out

def clear_kit_apron(gates, ed):
    """Kit hedge beds standing in a kit gate's inner apron (vaidya_ground: the shrub bed 1.3 m behind the gate) are cut back."""
    out = []
    for g in gates:
        if g["source"] != "kit": continue
        F = g["F"]; hw = g["width"] / 2 + 0.3
        for nm0 in [n_ for n_ in kit_names(g["owner"], ed) if "hedge" in n_]:
            k = kit_cut_band(nm0, F, hw, -APRON - 0.5, 0.3, ed)
            if k: out.append({"gate": g["owner"], "object": nm0, "faces_cut": k, "band_m": [round(2 * hw, 2), APRON + 0.5]})
    return out

VAIDYA_PARK, VAIDYA_PLAY = 479425377, 39903051

def vaidya_garden_gate(gates, rings, opens, ed):
    """D21: the Vaidya playground / garden shared edge is the kit's continuous iron railing (0.35 m plinth, bars 0.5 m apart) with a 1.3 m
    shrub bed on the playground side: closed, though rays slip between the bars. One garden_gate is opened in it: the railing bay
    (between two posts) nearest the middle of the shared edge with no lamp pole within 2.5 m loses its rails, bars and plinth, the bed
    is cut through in front of it, and the gap is registered (access only; the two posts are its piers)."""
    R = {w: (i, [tuple(p) for p in r]) for i, (w, r) in enumerate(rings)}
    if VAIDYA_PARK not in R or VAIDYA_PLAY not in R: return {"status": "rings missing"}
    gi, gr = R[VAIDYA_PARK]; pi, pr = R[VAIDYA_PLAY]
    near_p = lambda q: min(math.hypot(q[0] - v[0], q[1] - v[1]) for v in pr) < 0.5
    edge = [(gr[k], gr[(k + 1) % len(gr)]) for k in range(len(gr)) if near_p(gr[k]) and near_p(gr[(k + 1) % len(gr)])]
    if not edge: return {"status": "no shared edge"}
    Ltot = sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in edge); acc = 0.0; tgt = edge[0][0]
    for a, b in edge:
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        if acc + L >= Ltot / 2: f = (Ltot / 2 - acc) / L; tgt = (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f); break
        acc += L
    def d_edge(q):
        best = 1e9
        for a, b in edge:
            vx, vz = b[0] - a[0], b[1] - a[1]; L2 = vx * vx + vz * vz or 1.0
            t = max(0.0, min(1.0, ((q[0] - a[0]) * vx + (q[1] - a[1]) * vz) / L2)); best = min(best, math.hypot(a[0] + vx * t - q[0], a[1] + vz * t - q[1]))
        return best
    iron = ed.get("kit_vaidya_ground_iron") or bpy.data.objects.get("kit_vaidya_ground_iron")
    if iron is None: return {"status": "kit_vaidya_ground_iron missing"}
    bm, comp, isl = kit_islands(iron); posts, lamps = [], []
    for mem in isl:
        xs = [v.co.x for v in mem]; zs = [-v.co.y for v in mem]; ys = [v.co.z for v in mem]
        c = ((min(xs) + max(xs)) / 2, (min(zs) + max(zs)) / 2)
        if d_edge(c) > 2.5: continue
        if max(ys) > 6.0: lamps.append(c)
        elif 2.0 <= max(ys) <= 2.4 and min(ys) < 0.1 and max(max(xs) - min(xs), max(zs) - min(zs)) <= 0.35: posts.append(c)
    bm.free()
    # order posts along the edge: by projection on the edge polyline
    def s_of(q):
        best, acc_ = None, 0.0
        for a, b in edge:
            vx, vz = b[0] - a[0], b[1] - a[1]; L = math.hypot(vx, vz) or 1.0
            t = max(0.0, min(L, ((q[0] - a[0]) * vx + (q[1] - a[1]) * vz) / L)); d = math.hypot(a[0] + vx / L * t - q[0], a[1] + vz / L * t - q[1])
            if best is None or d < best[0]: best = (d, acc_ + t)
            acc_ += L
        return best[1]
    posts.sort(key=s_of)
    cand = []
    for p0, p1 in zip(posts, posts[1:]):
        L = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
        if not 2.5 <= L <= 3.6: continue
        c = ((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2)
        if any(math.hypot(c[0] - q[0], c[1] - q[1]) < 2.5 for q in lamps): continue
        cand.append((math.hypot(c[0] - tgt[0], c[1] - tgt[1]), c, p0, p1, L))
    if not cand: return {"status": "no railing bay found", "posts": len(posts)}
    _, c, p0, p1, L = min(cand)
    t = ((p1[0] - p0[0]) / L, (p1[1] - p0[1]) / L); n = (-t[1], t[0])
    if not C.inside((c[0] + n[0] * 2.0, c[1] + n[1] * 2.0), pr): n = (-n[0], -n[1])      # outward of the garden = into the playground
    F = Frame(c, heading_of(*n)); half = L / 2
    k_iron = kit_drop("kit_vaidya_ground_iron", F, lambda bx: not (bx[0] >= -half - 0.12 and bx[1] <= half + 0.12 and bx[2] >= -0.35 and bx[3] <= 0.35
                                                                    and bx[5] <= 2.3 and not (bx[4] < 0.1 and abs((bx[0] + bx[1]) / 2) > half - 0.2)), ed)
    k_wall = kit_drop("kit_vaidya_ground_wall", F, lambda bx: not (bx[0] >= -half - 0.15 and bx[1] <= half + 0.15 and bx[2] >= -0.35 and bx[3] <= 0.35
                                                                    and bx[5] <= 0.4), ed)
    k_bed = kit_cut_band("kit_vaidya_ground_hedge", F, half + 0.5, -APRON, APRON, ed)        # bed cleared past the piers: apron = width + 1 m
    w = round(L - 0.2, 2)
    gates.append(dict(kind="garden_gate", F=F, owner=VAIDYA_PARK, enclosure=opens[gi]["name"] or str(VAIDYA_PARK), open=gi, role="shared edge",
                      source="gap shared", edge=None, road="via " + (opens[pi]["name"] or str(VAIDYA_PLAY)), width=w, no_model=True))
    return {"status": "placed", "xz": [round(c[0], 2), round(c[1], 2)], "heading": round(F.h, 1), "width_m": w, "posts": [[round(v, 2) for v in p0], [round(v, 2) for v in p1]],
            "railing_islands_removed": k_iron, "plinth_pieces_removed": k_wall, "bed_faces_cut": k_bed, "edge_m": round(Ltot, 1),
            "note": "rest of the shared edge stays railing; the ring-scan gaps there were rays slipping between the bars"}

ST_ANDREWS_WAY = 192598442

def internal_church_gate(W, runs, gates, rings, opens, ring_d):
    """The St Andrew's church compound has no street side: the kit arch opens into the forecourt. Cut a church gate in the
    compound wall crossed by the line arch -> church door, nearest the door, its leaves swinging away from the door."""
    oi = next((i for i, (way, _) in enumerate(rings) if way == ST_ANDREWS_WAY), None)
    arch = next((g for g in gates if g["source"] == "kit" and g["owner"] == "st_andrews_gate_and_wall"), None)
    if oi is None or arch is None: return {"status": "skipped: ring or kit arch missing"}
    ring = [tuple(p) for p in rings[oi][1]]
    ld = [d for d in C.access_points(("landmark_door",)) if C.inside((d["x"], d["z"]), ring) or ring_d((d["x"], d["z"]), ring) < 4.0]
    if not ld: return {"status": "skipped: no landmark door on the church"}
    A_ = arch["F"].c; door = min(ld, key=lambda d: math.hypot(d["x"] - A_[0], d["z"] - A_[1])); D_ = (door["x"], door["z"])
    best = None
    for ri, r in enumerate(runs):
        for k in range(len(r["pts"]) - 1):
            x = line_x(A_, D_, r["pts"][k], r["pts"][k + 1])
            if x is not None and (best is None or x[0] > best[0]): best = (x[0], ri, k, x[1])
    if best is None: return {"status": "skipped: no wall between the arch and the door"}
    u, ri, k, v = best; r = runs[ri]; sty = "church_gate_inner"; hc = half_cut(sty)
    s0, s1 = r["s"][k], r["s"][k + 1]
    if s1 - s0 < 2 * hc: return {"status": "skipped: wall segment shorter than the gate", "run": ri}
    sx = s0 + v * (s1 - s0); s = min(max(sx, s0 + hc), s1 - hc)
    P, Q = r["pts"][k], r["pts"][k + 1]; L = s1 - s0; tx, tz = (Q[0] - P[0]) / L, (Q[1] - P[1]) / L
    c = run_point(r, s); n = (-tz, tx)
    if (D_[0] - c[0]) * n[0] + (D_[1] - c[1]) * n[1] > 0: n = (-n[0], -n[1])          # outward = away from the church door
    F = Frame(c, heading_of(*n))
    r["cuts"].append((s - hc, s + hc))
    gates.append(dict(kind="church_gate", style=sty, F=F, owner=rings[oi][0], enclosure=opens[oi]["name"] or "Saint Andrew's", open=oi,
                      role="internal", source="internal", edge=None, road="via the St Andrew's arch forecourt", run=ri, s=s, internal=True))
    W.placed.append((F, body_rect(sty)))
    return {"status": "placed", "xz": [round(c[0], 2), round(c[1], 2)], "heading": round(F.h, 1), "run": ri, "wall_seg": [list(P), list(Q)],
            "line_crossing_xz": [round(v_, 2) for v_ in run_point(r, sx)], "shift_from_line_m": round(abs(s - sx), 2),
            "door": [round(D_[0], 2), round(D_[1], 2)], "door_to_gate_m": round(math.hypot(D_[0] - c[0], D_[1] - c[1]), 2),
            "why": "compound wall nearest the church door on the arch -> door line (the church ring's south wall, ~2 m before the facade)"}

# ------------------------------------------------------------------ D21: wall gaps (ring scan, as review/access_audit.py does)
SKIP_GAP_WAYS = {152632013: "St Stanislaus 73 m frontage: user decision", 511064344: "St Peter's church ring nested in the campus"}

def gap_pass(W, runs, gates, fills, rings, opens, enc, kit_by_enc, ring_d):
    clear = [[tuple(p) for p in r] for r in (C.K["clear_walls"] if C.K else [])]
    out = {"registered": [], "closed": [], "left_open": [], "shared_edges": [], "skipped": dict((str(k), v) for k, v in SKIP_GAP_WAYS.items())}

    def pieces_grid():
        P = wall_pieces(runs, fills); G = Grid(8.0)
        for i, (a, b, ri, h, u0, u1) in enumerate(P): G.add(i, min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1]))
        return P, G

    def cover(p, p0, p1, P, G):
        x0, z0, x1, z1 = min(p0[0], p1[0]), min(p0[1], p1[1]), max(p0[0], p1[0]), max(p0[1], p1[1])
        for i in G.query(x0 - 0.2, z0 - 0.2, x1 + 0.2, z1 + 0.2):
            if seg_seg_d(p0, p1, P[i][0], P[i][1]) <= 0.11: return "wall"
        for i in W.tri_grid.query(x0, z0, x1, z1):
            if W.tri_src[i] not in ("kit", "landmark"): continue
            t = W.tri[i]
            if C.inside(p0, t) or any(seg_cross(p0, p1, a, b) for a, b in zip(t, t[1:] + t[:1])): return "wall"
        for Gf, r in W.placed:
            if abs(Gf.c[0] - p[0]) < 12 and abs(Gf.c[1] - p[1]) < 12 and Gf.hits_seg(p0, p1, r): return "gate"
        for i in W.fp_grid.query(x0, z0, x1, z1):
            fr = W.fp[i][0]
            if C.inside(p, fr) or any(seg_cross(p0, p1, a, b) for a, b in zip(fr, fr[1:] + fr[:1])): return "building"
        return "open"

    def scan(ring, P, G, step=0.5):
        n_ = len(ring); area2 = sum(ring[i][0] * ring[(i + 1) % n_][1] - ring[(i + 1) % n_][0] * ring[i][1] for i in range(n_)); smp = []
        for i in range(n_):
            A, B = ring[i], ring[(i + 1) % n_]; L = math.hypot(B[0] - A[0], B[1] - A[1])
            if L < 1e-6: continue
            tx, tz = (B[0] - A[0]) / L, (B[1] - A[1]) / L; nx, nz = (tz, -tx) if area2 > 0 else (-tz, tx)
            for k in range(int(L / step) + 1):
                x, z = A[0] + tx * k * step, A[1] + tz * k * step
                smp.append((x, z, tx, tz, nx, nz, cover((x, z), (x + nx * 2.5, z + nz * 2.5), (x - nx * 2.5, z - nz * 2.5), P, G)))
        return smp

    def gaps_of(smp, step=0.5):
        if not smp or all(s[6] == "open" for s in smp): return []
        k0 = next(i for i, s in enumerate(smp) if s[6] != "open"); seq = smp[k0:] + smp[:k0]; out_, cur = [], []
        for s in seq + [seq[0]]:
            if s[6] == "open": cur.append(s)
            elif cur:
                if step * len(cur) >= 1.0: out_.append(cur)
                cur = []
        return out_

    def registered(c, w):
        # the access point must stand in the gap (its centre within w/2 + 1.5 m), not merely near it: a 3 m service gate at the end of a
        # 7 m road entrance (Holy Family) does not register the road entrance
        if any(math.hypot(g["F"].c[0] - c[0], g["F"].c[1] - c[1]) < 1.5 + w / 2 for g in gates): return True
        # a gap inside a kit gate's apron (width + 1 m, APRON + 1 m deep each side) is that gate's own approach (St Andrew's arch)
        for g in gates:
            if g["source"] != "kit": continue
            a_, b_ = g["F"].loc(c)
            if abs(a_) <= g["width"] / 2 + 1.0 and abs(b_) <= APRON + 1.0: return True
        return any(math.hypot(a["x"] - c[0], a["z"] - c[1]) < 1.5 + w / 2 for a in C.access_points())

    def crosses_solid(p, q, roads=True):
        """Footprint / kit / (road surface) crossed by the segment p-q?"""
        x0, z0, x1, z1 = min(p[0], q[0]), min(p[1], q[1]), max(p[0], q[0]), max(p[1], q[1])
        for i in W.fp_grid.query(x0, z0, x1, z1):
            fr = W.fp[i][0]
            if C.inside(p, fr) or C.inside(q, fr) or any(seg_cross(p, q, a, b) for a, b in zip(fr, fr[1:] + fr[:1])): return "building"
        for i in W.tri_grid.query(x0, z0, x1, z1):
            if W.tri_src[i] != "kit": continue
            t = W.tri[i]
            if any(seg_cross(p, q, a, b) for a, b in zip(t, t[1:] + t[:1])): return "kit"
        if roads:
            for i in W.surf_grid.query(x0, z0, x1, z1):
                t = W.surf[i]
                if C.inside(p, t) or C.inside(q, t) or any(seg_cross(p, q, a, b) for a, b in zip(t, t[1:] + t[:1])): return "road"
        return None

    def road_for(c, n, ring, P, G):
        rd = W.road_near(c[0], c[1], radius=GAP_ROAD + 10, classes=None)
        if rd is None or rd[0] > GAP_ROAD: return None, "no road or path within %g m" % GAP_ROAD
        e, q, nm, hw, w = rd; v = (q[0] - c[0], q[1] - c[1]); Lv = math.hypot(*v)
        if e > 0 and Lv > 1e-6 and (v[0] * n[0] + v[1] * n[1]) / Lv < 0.3: return None, "nearest road/path (%s) not in front" % (nm or hw)
        if e <= 0: return rd, None                                                   # the road runs through the opening
        edge = (q[0] - v[0] / Lv * w / 2, q[1] - v[1] / Lv * w / 2); p = (c[0] + n[0] * 0.3, c[1] + n[1] * 0.3)
        if any(seg_cross(p, edge, ring[i], ring[(i + 1) % len(ring)]) for i in range(len(ring))): return None, "approach crosses its own ring"
        why = crosses_solid(p, edge, roads=False)
        if why: return None, "approach crosses a " + why
        for i in G.query(min(p[0], edge[0]) - 0.2, min(p[1], edge[1]) - 0.2, max(p[0], edge[0]) + 0.2, max(p[1], edge[1]) + 0.2):
            if seg_cross(p, edge, P[i][0], P[i][1]): return None, "approach crosses a wall"
        return rd, None

    def end_near(E, P, G, lim=2.0, skip=None):
        best = None
        for i in G.query(E[0] - lim, E[1] - lim, E[0] + lim, E[1] + lim):
            for j in (0, 1):
                if skip == (i, j): continue
                d = math.hypot(P[i][j][0] - E[0], P[i][j][1] - E[1])
                if d <= lim and (best is None or d < best[0]): best = (d, i, j)
        return best

    def try_model(kind, gp, n, P, G):
        """Gate model between the two wall ends bounding the gap (cut back or filled to the gate's pillars)."""
        E0, E1 = gp["E0"], gp["E1"]; m0 = end_near(E0, P, G); m1 = end_near(E1, P, G, skip=(m0[1], m0[2]) if m0 else None)
        if not m0 or not m1 or m0[1] == m1[1]: return None, "no wall end on both sides"
        X0, X1 = P[m0[1]][m0[2]], P[m1[1]][m1[2]]; L = math.hypot(X1[0] - X0[0], X1[1] - X0[1])
        if L < 1.0: return None, "wall ends too close"
        t = ((X1[0] - X0[0]) / L, (X1[1] - X0[1]) / L)
        for m in (m0, m1):
            a, b = P[m[1]][0], P[m[1]][1]; Lp = math.hypot(b[0] - a[0], b[1] - a[1]) or 1.0
            if abs(t[0] * (b[1] - a[1]) / Lp - t[1] * (b[0] - a[0]) / Lp) > 0.26: return None, "wall ends not in line"
        hc = half_cut(kind); c = ((X0[0] + X1[0]) / 2, (X0[1] + X1[1]) / 2); nn = (-t[1], t[0])
        if nn[0] * n[0] + nn[1] * n[1] < 0: nn = (-nn[0], -nn[1])
        F = Frame(c, heading_of(*nn)); ext = hc - L / 2; cuts = []; add = []
        if ext > 0:
            for m in (m0, m1):
                a, b, ri, h, u0, u1 = P[m[1]]
                if ri < 0 or u1 - u0 < ext + 0.5: return None, "wall too short to widen the opening"
                cuts.append((ri, (u1 - ext - 0.02, u1 + 0.02) if m[2] == 1 else (u0 - 0.02, u0 + ext + 0.02)))
        else:
            h = runs[P[m0[1]][2]]["h"] if P[m0[1]][2] >= 0 else P[m0[1]][3]
            for X, sg in ((X0, -1), (X1, 1)):
                Y = (c[0] + t[0] * hc * sg, c[1] + t[1] * hc * sg)
                if math.hypot(Y[0] - X[0], Y[1] - X[1]) > 0.05: add.append((X, Y, h, "gap remainder beside a gate"))
        for rect, what in ((body_rect(kind), ("fp", "obs", "gate")), (apron_rect(kind), ("fp", "obs", "gate")), (inner_rect(kind), ("fp", "obs", "gate"))):
            r_ = W.blocked(F, rect, what)
            if r_: return None, "gate model blocked by " + r_
        for ri, cut in cuts: runs[ri]["cuts"].append(cut)
        fills.extend(add)
        run = P[m0[1]][2] if P[m0[1]][2] >= 0 else (P[m1[1]][2] if P[m1[1]][2] >= 0 else None)
        return dict(F=F, run=run, span=round(L, 2)), None

    def close(gp, P, G, ri_h):
        E0, E1 = gp["E0"], gp["E1"]; m0 = end_near(E0, P, G, 1.5); m1 = end_near(E1, P, G, 1.5, skip=(m0[1], m0[2]) if m0 else None)
        if not m0 and not m1: return "no wall end beside the gap"
        X0 = P[m0[1]][m0[2]] if m0 else E0; X1 = P[m1[1]][m1[2]] if m1 else E1
        L = math.hypot(X1[0] - X0[0], X1[1] - X0[1])
        if L < 0.05 or L > gp["w"] + 2.0: return "wall ends do not bridge the gap (%.1f m)" % L
        mid = ((X0[0] + X1[0]) / 2, (X0[1] + X1[1]) / 2)
        if any(C.inside(mid, r) for r in clear): return "inside a kit's own wall area (kits.json clear_walls)"
        why = crosses_solid(X0, X1)
        if why: return "closing wall would cross a " + why
        for Gf, r in W.placed:
            if math.hypot(Gf.c[0] - mid[0], Gf.c[1] - mid[1]) < 20 and Gf.hits_seg(X0, X1, (r[0] - 0.3, r[1] + 0.3, -APRON, APRON)): return "gate opening or apron"
        for a in C.access_points():
            if math.hypot(a["x"] - mid[0], a["z"] - mid[1]) < a["width"] / 2 + 2.0: return "access point within 2 m"
        if any(math.hypot((f[0][0] + f[1][0]) / 2 - mid[0], (f[0][1] + f[1][1]) / 2 - mid[1]) < 0.5 for f in fills): return "already closed"
        m = m0 or m1; h = P[m[1]][3]
        fills.append((X0, X1, h, "closed %.1f m gap" % gp["w"])); return None

    walled = set(enc) | {i for i in kit_by_enc if i is not None}
    todo = [i for i in range(len(opens)) if i in walled or opens[i]["kind"] in PUBLIC]
    shared = {}
    for oi in todo:
        way = rings[oi][0]
        if way in SKIP_GAP_WAYS: continue
        ring = [tuple(p) for p in rings[oi][1]]; P, G = pieces_grid(); smp = scan(ring, P, G)
        wall_frac = sum(1 for s in smp if s[6] == "wall") / max(1, len(smp))
        if oi not in walled and wall_frac < 0.3: continue
        name = opens[oi]["name"] or "%s %d" % (opens[oi]["kind"], way)
        for run_ in gaps_of(smp):
            w = 0.5 * len(run_); c = (sum(s[0] for s in run_) / len(run_), sum(s[1] for s in run_) / len(run_))
            mid = run_[len(run_) // 2]; n = (mid[4], mid[5])
            gp = dict(w=w, c=c, E0=(run_[0][0] - run_[0][2] * 0.25, run_[0][1] - run_[0][3] * 0.25), E1=(run_[-1][0] + run_[-1][2] * 0.25, run_[-1][1] + run_[-1][3] * 0.25))
            rec = {"enclosure": name, "way": way, "xz": [round(c[0], 1), round(c[1], 1)], "width_m": w}
            if registered(c, w): continue
            po = (c[0] + n[0] * 1.5, c[1] + n[1] * 1.5)
            oj = next((j for j in todo if j != oi and opens[j]["kind"] in PUBLIC and C.inside(po, [tuple(p) for p in rings[j][1]])), None)
            if oj is not None:                                             # edge shared with another public open: may stay open
                shared.setdefault(tuple(sorted((oi, oj))), []).append((w, c, n, oi)); continue
            if w >= GAP_GATE_MIN:
                rd, why = road_for(c, n, ring, P, G)
                if rd is not None:
                    kind = KIND_OF.get(opens[oi]["kind"], "garden_gate")
                    mdl, mwhy = try_model(kind, gp, n, P, G) if oi in walled else (None, "unwalled open")
                    e, q, nm, hw, rw = rd
                    if mdl:
                        g = dict(kind=kind, F=mdl["F"], owner=way, enclosure=name, open=oi, role="gap", source="gap", edge=round(max(e, 0.0), 2),
                                 road=nm or hw, run=mdl["run"]); gates.append(g); W.placed.append((mdl["F"], body_rect(kind)))
                        rec.update(kind=kind, model=True, span_m=mdl["span"], road=nm or hw, edge_m=round(max(e, 0.0), 2))
                    else:
                        F = Frame(c, heading_of(*n))
                        g = dict(kind=kind, F=F, owner=way, enclosure=name, open=oi, role="gap", source="gap", edge=round(max(e, 0.0), 2), road=nm or hw,
                                 width=round(min(w, 8.0), 1), no_model=True); gates.append(g)
                        rec.update(kind=kind, model=False, why_no_model=mwhy, road=nm or hw, edge_m=round(max(e, 0.0), 2))
                    out["registered"].append(rec); continue
                if w > GAP_GATE_MIN: rec["why"] = why; out["left_open"].append(rec); continue
            if oi not in walled: rec["why"] = "unwalled open: register only"; out["left_open"].append(rec); continue
            why = close(gp, P, G, None)
            if why: rec["why"] = why; out["left_open"].append(rec)
            else: out["closed"].append(rec)
    for (a, b), lst in sorted(shared.items()):
        w, c, n, oi = max(lst, key=lambda q: (q[0], -q[1][0]))
        oj = b if oi == a else a; park = next((k for k in (oi, oj) if opens[k]["kind"] == "park"), oi)
        nm_ = " / ".join(opens[k]["name"] or str(rings[k][0]) for k in (a, b))
        F = Frame(c, heading_of(*n))
        gates.append(dict(kind="garden_gate", F=F, owner=rings[park][0], enclosure=opens[park]["name"] or str(rings[park][0]), open=park, role="shared edge",
                          source="gap shared", edge=None, road="via " + (opens[oj if park == oi else oi]["name"] or ""), width=round(min(w, 6.0), 1), no_model=True))
        out["shared_edges"].append({"edge": nm_, "gaps": len(lst), "garden_gate_xz": [round(c[0], 1), round(c[1], 1)], "width_m": w,
                                    "note": "shared playground/garden edge left open; one garden_gate registered at its widest gap"})
    # residual scan after closing / registering
    left = 0
    for oi in todo:
        if rings[oi][0] in SKIP_GAP_WAYS: continue
        ring = [tuple(p) for p in rings[oi][1]]; P, G = pieces_grid(); smp = scan(ring, P, G)
        if oi not in walled and sum(1 for s in smp if s[6] == "wall") / max(1, len(smp)) < 0.3: continue
        for run_ in gaps_of(smp):
            w = 0.5 * len(run_); c = (sum(s[0] for s in run_) / len(run_), sum(s[1] for s in run_) / len(run_))
            if not registered(c, w): left += 1
    out["unregistered_after"] = left
    return out

_DATA = r'''{"open_rings":[[31213763,[[-144.52,-91.91],[-137.8,-167.51],[-6.61,-155.48],[-7.46,-146.15],[-9.78,-122.33],[-10.56,-114.71],[-74.36,-121.2],[-77.9,-86.44],[-102.63,-88.95],[-130.02,-90.89]]],[152632013,[[16.27,-359.85],[15.08,-380.52],[13.45,-388.63],[12.86,-405.92],[12.92,-408.24],[13.84,-439.01],[21.67,-436.44],[34.31,-490.83],[109.64,-474.13],[118.24,-472.12],[117.86,-446.58],[130.48,-444.1],[129.61,-428.2],[134.48,-427.11],[134.57,-422.54],[138.31,-421.82],[136.18,-406.21],[149.17,-403.66],[147.09,-392.71],[110.48,-399.42],[104.56,-368.52],[141.56,-361.64],[135.01,-341.78],[123.07,-344.07],[98.64,-357.02],[96.63,-349.71],[117.48,-338.01],[131.14,-334.38],[98.68,-274.55],[63.4,-277.55],[46.4,-242.23],[20.59,-251.67]]],[192598440,[[383.58,-243.83],[360.82,-239.82],[329.55,-232.68],[286.05,-327.84],[306.82,-334.05],[348.56,-351.35],[350.87,-344.36],[370.0,-297.32]]],[192598442,[[-79.22,169.78],[-79.13,169.15],[-79.06,168.5],[-73.22,122.68],[-53.49,125.19],[-51.45,109.09],[-36.42,111.01],[-44.2,174.0],[-50.15,173.36],[-56.59,172.61],[-58.91,172.31],[-65.2,171.53],[-71.62,170.73]]],[237025763,[[-12.52,-439.17],[-25.78,-428.15],[-163.37,-426.57],[-232.72,-425.78],[-232.94,-446.82],[-245.12,-447.71],[-243.77,-524.06],[-94.44,-514.0],[-91.82,-494.08],[-21.81,-500.76]]],[511064344,[[21.73,-341.97],[22.08,-384.45],[50.22,-383.84],[48.86,-357.4],[54.26,-357.2],[53.51,-340.27]]],[899160203,[[-29.52,-453.37],[-28.19,-461.64],[-21.93,-460.75],[-24.03,-452.17]]],[1225441925,[[147.82,-601.88],[149.13,-614.84],[154.98,-614.24],[154.75,-612.04],[158.5,-611.65],[158.24,-609.14],[169.4,-608.01],[168.56,-599.77]]],[1225441926,[[148.16,-625.97],[149.42,-632.78],[165.98,-629.91],[164.83,-622.98]]],[1382543527,[[237.44,230.4],[237.98,161.72],[183.89,163.77],[184.12,113.15],[183.74,51.76],[223.22,51.2],[223.15,57.36],[316.07,52.84],[303.69,159.09],[296.23,179.46],[280.1,193.01],[256.1,235.12]]],[1421889446,[[129.78,-233.75],[114.17,-238.78],[118.31,-251.6],[133.92,-246.58]]],[202919075,[[-266.98,-102.78],[-252.35,-267.52],[-251.13,-281.24],[-248.08,-315.63],[-217.34,-312.9],[-220.9,-272.78],[-184.9,-269.58],[-188.94,-224.12],[-177.82,-223.13],[-179.86,-200.16],[-202.99,-202.21],[-203.37,-197.92],[-142.39,-192.5],[-136.17,-185.23],[-137.8,-167.51],[-144.52,-91.91]]],[360291634,[[-115.25,-331.46],[-113.22,-368.71],[-112.38,-399.1],[-89.9,-397.63],[-91.35,-365.7],[-95.27,-365.7],[-96.65,-329.93]]],[356414949,[[342.36,-624.32],[312.87,-612.7],[302.05,-640.14],[331.55,-651.76]]],[544807216,[[217.21,32.87],[193.91,32.97],[193.87,22.39],[217.16,22.27]]],[1412316693,[[44.38,147.29],[20.67,139.4],[23.92,114.72],[45.02,119.19]]],[192598445,[[-44.35,166.31],[-36.42,111.01],[-51.45,109.09],[-56.29,94.56],[-50.51,83.39],[-41.14,78.77],[-27.28,77.59],[-13.46,79.58],[-13.38,107.29],[-9.86,127.16],[-2.33,149.22],[5.56,155.51],[13.89,159.93],[25.43,172.39],[18.59,213.72],[-8.26,207.37],[-19.62,209.03],[-39.08,181.81],[-40.05,180.46],[-44.73,178.86],[-44.2,174.0]]],[511068768,[[47.41,-390.3],[34.67,-390.44],[19.45,-390.62],[19.61,-405.43],[35.37,-405.25],[47.58,-405.11]]],[479425377,[[232.74,-432.82],[219.25,-483.77],[284.33,-512.04],[305.18,-455.44],[250.93,-436.71],[235.44,-431.36]]],[1414318016,[[184.62,-44.01],[184.87,-50.58],[185.27,-60.51],[185.36,-62.83],[218.24,-61.54],[217.49,-42.72]]],[39903051,[[305.18,-455.44],[338.23,-380.09],[347.29,-351.81],[285.71,-329.12],[260.01,-363.72],[241.27,-401.89],[240.63,-419.41],[235.44,-431.36],[250.93,-436.71]]],[553178708,[[81.41,-285.51],[59.5,-286.66],[25.76,-298.49],[27.26,-334.07],[53.5,-333.85],[72.51,-332.51],[99.88,-317.08]]],[553178709,[[54.26,-357.2],[54.58,-379.72],[52.91,-389.66],[57.25,-428.18],[96.62,-419.02],[79.36,-356.32]]],[553215524,[[78.22,-497.56],[82.36,-514.6],[112.43,-507.3],[108.3,-490.26]]],[39903050,[[310.46,-343.01],[302.2,-363.5],[332.21,-375.59],[340.47,-355.1]]],[255362235,[[21.67,-436.44],[34.31,-490.83],[109.64,-474.13],[96.62,-419.02],[57.25,-428.18]]],[511074894,[[21.06,-410.57],[21.28,-426.85],[45.83,-426.53],[45.64,-410.26]]],[553178707,[[24.54,-259.86],[36.29,-286.61],[50.23,-280.5],[38.49,-253.75]]],[237025762,[[-203.37,-197.92],[-142.39,-192.5],[-149.11,-111.81],[-156.45,-112.41],[-210.46,-116.92]]],[255362234,[[-183.58,32.67],[-177.6,-29.57],[-125.31,-24.56],[-131.29,37.7]]]],"osm_gates":[[-9.78,-122.33,2449734759],[-7.46,-146.15,2449734760],[-102.63,-88.95,2449734777],[356.51,-40.43,2610566220],[-184.55,-101.33,5340424730],[-130.02,-90.89,10242737058],[5.38,59.12,10938707102],[382.16,-240.25,10938888582],[348.14,-349.75,10938888583],[-0.95,-211.74,11057893496],[96.35,66.58,11057906722],[195.88,-209.52,12079845571],[-117.56,-203.38,12330560456],[-102.49,-202.75,12330560457],[5.12,63.94,12330566420],[-163.37,-426.57,12715439169],[-13.57,2.74,13064131461],[-13.37,-13.0,13064131462],[135.54,-336.11,13064902229],[-81.99,-196.84,13082053972],[-137.95,-200.7,13082053973],[276.46,-571.45,13506992771],[241.58,-249.98,13507076610],[247.92,-248.08,13507076611],[107.09,-274.57,13507198317],[117.34,-293.53,13507198318],[257.96,-610.68,13507214379],[269.32,-632.2,13507214380],[359.16,-369.73,13508497781],[-139.51,157.14,13508901650],[-147.59,156.64,13508901651],[-154.7,155.78,13508901672],[-104.14,89.74,13508905800],[-125.5,94.52,13508907813],[-182.31,159.5,13509268723],[-3.35,-190.31,13518537525],[-1.7,-202.52,13518537526],[353.59,-382.37,13518640925],[-164.41,-677.84,13520970134],[-132.88,-657.79,13520970135],[0.44,-217.83,13523326232],[3.76,-237.93,13523326235],[-190.18,-676.27,13523474815],[-186.1,-675.65,13528305940],[-169.67,-677.31,13528305941],[23.47,-230.07,13713210042],[279.27,-634.51,13713758748],[296.89,-641.45,13713758749],[159.9,-224.01,13713773076],[193.76,-211.44,13713773077],[275.46,-238.37,13713810769],[261.71,-244.02,13713810770],[6.02,-544.85,13713841812],[30.05,-574.22,13713841813],[27.2,-506.95,13713841820],[5.44,-539.97,13713841821],[128.88,-311.74,13713857432],[133.3,-322.77,13713857433],[374.45,44.12,13715544916]]}'''
