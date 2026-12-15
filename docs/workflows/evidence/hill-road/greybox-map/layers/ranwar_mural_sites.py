"""Surveyed Ranwar street-art walls: painted canvases, host buildings and their surround.

`ranwar_mural_sites.json` owns every site: the host wall (an OSM building edge or a
compound-wall run), the painted canvas, the openings the painting wraps around, the
fixtures fixed over it and, where photographs show the host differs from the
greybox estimate, the host's real eave height and roof. Each canvas texture covers
the whole surveyed wall face, so the painting and the plaster, plinth and weathering
around it share one surface. `generate_ranwar_mural_textures.py` reads the same
registry to size and lay out those textures.

The geometry helpers at module level are plain Python so the texture generator can
use them without Blender.
"""

import json
import math
import os
from pathlib import Path
import re


# RANWAR_MURAL_REGISTRY lets review renders try a candidate registry without
# touching the one the game build reads.
REGISTRY = Path(os.environ.get("RANWAR_MURAL_REGISTRY") or Path(__file__).with_name("ranwar_mural_sites.json"))
SCENE = Path(__file__).resolve().parent.parent / "scene.json"
PAINT_DEPTH = 0.014
WALL_HALF_THICKNESS = 0.11
MASK_DEPTH = (-0.13, 1.26)
SHELL_RE = re.compile(r"^T\d+_\d+(?:_|$)")


def load_registry(path=REGISTRY):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def load_scene(path=SCENE):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _ring(building):
    ring = [tuple(point) for point in building["fp"]]
    return ring[:-1] if len(ring) > 3 and ring[0] == ring[-1] else ring


def _signed_area(ring):
    return 0.5 * sum(ring[i][0] * ring[(i + 1) % len(ring)][1] - ring[(i + 1) % len(ring)][0] * ring[i][1]
                     for i in range(len(ring)))


def _outward_sign(ring):
    return -1.0 if _signed_area(ring) > 0 else 1.0


class Face:
    """One planar wall face in game x/z metres: `origin + tangent * a + normal * d` at height y."""

    def __init__(self, start, finish, normal_sign, offset, span, label, profile=None, top=None):
        self.start = tuple(start)
        self.finish = tuple(finish)
        self.length = math.dist(start, finish)
        if self.length < 0.3:
            raise ValueError(f"{label}: wall face is shorter than 0.3 m.")
        self.tangent = tuple((b - a) / self.length for a, b in zip(start, finish))
        self.normal = (-self.tangent[1] * normal_sign, self.tangent[0] * normal_sign)
        self.origin = tuple(p + n * offset for p, n in zip(start, self.normal))
        lo, hi = span if span is not None else (0.0, self.length)
        if not 0.0 <= lo < hi <= self.length + 1e-6:
            raise ValueError(f"{label}: painted span {lo}..{hi} falls outside the {self.length:.2f} m face.")
        self.span = (lo, min(hi, self.length))
        self.label = label
        self.profile = sorted(tuple(p) for p in profile) if profile else None
        self.top = top

    @property
    def painted_length(self):
        return self.span[1] - self.span[0]

    def point(self, a, d=0.0):
        return (self.origin[0] + self.tangent[0] * a + self.normal[0] * d,
                self.origin[1] + self.tangent[1] * a + self.normal[1] * d)

    def top_at(self, a, default):
        """Canvas top at along-position `a` (gable faces follow their roof profile, eaves cap others)."""
        if not self.profile:
            return default if self.top is None else min(default, self.top)
        pts = self.profile
        if a <= pts[0][0]:
            return pts[0][1]
        for (a0, y0), (a1, y1) in zip(pts, pts[1:]):
            if a <= a1:
                return y0 + (y1 - y0) * (a - a0) / max(1e-9, a1 - a0)
        return pts[-1][1]


def resolve_faces(site, scene):
    """Return the ordered faces a canvas wraps, validated against the pinned scene."""
    host = site["host"]
    faces = []
    if "way" in host:
        building = next((b for b in scene["buildings"] if b["way"] == host["way"]), None)
        if building is None:
            raise ValueError(f"{site['id']}: OSM way {host['way']} is not in scene.json.")
        ring = _ring(building)
        sign = _outward_sign(ring)
        for item in host["faces"]:
            index = item["edge"]
            start, finish = ring[index], ring[(index + 1) % len(ring)]
            expected = item.get("check")
            if expected is not None:
                for pinned, actual in zip(expected, (start, finish)):
                    if math.dist(pinned, actual) > 0.03:
                        raise ValueError(f"{site['id']}: edge {index} of way {host['way']} moved from its survey anchor.")
            faces.append(Face(start, finish, sign, 0.0, item.get("span"), f"{site['id']} edge {index}",
                              item.get("profile"), item.get("top")))
    else:
        for index, item in enumerate(host["faces"]):
            offset = item.get("offset", WALL_HALF_THICKNESS)
            faces.append(Face(item["a"], item["b"], item.get("side", 1.0), offset, item.get("span"),
                              f"{site['id']} run {index}", item.get("profile"), item.get("top")))
    return faces


def canvas_size(site, scene):
    """Physical canvas extent (metres) and the texture pixel size implied by its density."""
    faces = resolve_faces(site, scene)
    canvas = site["canvas"]
    width = sum(face.painted_length for face in faces)
    height = canvas["top"] - canvas["bottom"]
    density = canvas.get("px_per_m", 150)
    px_w = min(4096, int(round(width * density / 8.0)) * 8)
    px_h = min(4096, int(round(height * density / 8.0)) * 8)
    return width, height, (px_w, px_h), faces


def site_masks(registry, scene):
    """(face, bottom, top) for every surveyed canvas; used by the facade mask and reserved-wall tests."""
    masks = []
    for site in registry["sites"]:
        for face in resolve_faces(site, scene):
            top = site["canvas"]["top"]
            masks.append((face, site["canvas"]["bottom"], top if face.top is None else min(top, face.top)))
    return masks


def remassed_hosts(registry, scene):
    """(ring, eave) for every host or context building whose surveyed eave replaces the greybox estimate."""
    hosts = {}
    for site in registry["sites"]:
        items = [site["host"]] + list(site.get("context", []))
        for item in items:
            remass = item.get("remass")
            if remass and "way" in item:
                building = next(b for b in scene["buildings"] if b["way"] == item["way"])
                hosts[item["way"]] = (_ring(building), remass["eave"])
    return list(hosts.values())


_MASKS = None
_HOSTS = None


def _cached_masks():
    global _MASKS
    if _MASKS is None:
        _MASKS = site_masks(load_registry(), load_scene())
    return _MASKS


def _cached_hosts():
    global _HOSTS
    if _HOSTS is None:
        _HOSTS = remassed_hosts(load_registry(), load_scene())
    return _HOSTS


def host_ways():
    return {site["host"]["way"] for site in load_registry()["sites"] if "way" in site["host"]}


def reserved_wall(a_xz, b_xz, tolerance=0.08):
    """True when a footprint edge or wall run lies on a surveyed canvas face.

    Generic kits use this to keep their random windows, awnings, pots and murals off
    the documented painting while still decorating the host building's other walls.
    """
    for face, _, _ in _cached_masks():
        rel = [(p[0] - face.start[0], p[1] - face.start[1]) for p in (a_xz, b_xz)]
        across = [abs(x * face.normal[0] + z * face.normal[1]) for x, z in rel]
        if max(across) > tolerance + abs(math.dist(face.start, face.origin)):
            continue
        along = sorted(x * face.tangent[0] + z * face.tangent[1] for x, z in rel)
        overlap = min(along[1], face.span[1]) - max(along[0], face.span[0])
        if overlap > 0.3:
            return True
    return False


def reserved_point(x, z, height=None, margin=0.35):
    """True when a facade element at game (x, z) sits on a surveyed canvas."""
    for face, bottom, top in _cached_masks():
        dx, dz = x - face.start[0], z - face.start[1]
        along = dx * face.tangent[0] + dz * face.tangent[1]
        out = dx * face.normal[0] + dz * face.normal[1]
        if face.span[0] - margin <= along <= face.span[1] + margin and -0.6 <= out <= 1.4:
            if height is None or bottom - 0.2 <= height <= top + 0.2:
                return True
    return False


def facade_mask(vertices_xz, heights):
    """Select generated L2 facade details that would cover a surveyed canvas or sit above a surveyed eave."""
    import numpy as np

    centers = vertices_xz.mean(axis=1)
    low = heights.min(axis=1)
    covered = np.zeros(len(centers), dtype=bool)
    for face, bottom, top in _cached_masks():
        delta = centers - np.asarray(face.start)
        along = delta @ np.asarray(face.tangent)
        distance = delta @ np.asarray(face.normal)
        covered |= ((along >= face.span[0] + 0.01) & (along <= face.span[1] - 0.01)
                    & (distance >= MASK_DEPTH[0]) & (distance <= MASK_DEPTH[1])
                    & (low <= top - 0.16) & (heights.max(axis=1) >= bottom))
    for ring, eave in _cached_hosts():
        sign = _outward_sign(ring)
        for start, finish in zip(ring, ring[1:] + ring[:1]):
            length = math.dist(start, finish)
            tangent = np.asarray(finish) - np.asarray(start)
            tangent /= max(1e-9, length)
            normal = np.asarray((-tangent[1] * sign, tangent[0] * sign))
            delta = centers - np.asarray(start)
            along = delta @ tangent
            distance = delta @ normal
            covered |= ((along >= -0.3) & (along <= length + 0.3) & (distance >= -0.2)
                        & (distance <= 1.6) & (low >= eave - 0.15))
    return covered


# ---------------------------------------------------------------- Blender geometry

def _frame(face):
    from L2_facades import Frame

    return Frame(face.origin, face.tangent, face.normal)


def _miters(faces, depth):
    """Extend or trim consecutive paint planes so they meet at each wrapped corner."""
    ends = [[0.0, 0.0] for _ in faces]
    for index, (left, right) in enumerate(zip(faces, faces[1:])):
        if math.dist(left.point(left.span[1]), right.point(right.span[0])) > 0.05:
            continue
        p = left.point(left.span[1], depth)
        q = right.point(right.span[0], depth)
        denominator = left.tangent[0] * right.tangent[1] - left.tangent[1] * right.tangent[0]
        if abs(denominator) < 1e-6:
            continue
        wx, wz = q[0] - p[0], q[1] - p[1]
        s = (wx * right.tangent[1] - wz * right.tangent[0]) / denominator
        r = (wx * left.tangent[1] - wz * left.tangent[0]) / denominator
        ends[index][1] = s
        ends[index + 1][0] = r
    return ends


def _paint(frame, bucket, face, extents, bottom, top, u_range, holes):
    """Lay one face of the continuous canvas, leaving the surveyed openings unpainted.

    UV v always spans the site's full canvas height so every face samples the same
    texture rows; gable faces add a sloped trapezoid above their eave.
    """
    left, right = face.span[0] + extents[0], face.span[1] + extents[1]
    u0, u1 = u_range
    span = face.painted_length
    breaks = {left, right, *(min(right, max(left, x)) for hole in holes for x in hole[:2])}
    if face.profile:
        breaks |= {min(right, max(left, a)) for a, _ in face.profile}
    columns = sorted(breaks)

    def uv(a, h):
        return (u0 + min(1.0, max(0.0, (a - face.span[0]) / span)) * (u1 - u0), (h - bottom) / (top - bottom))

    for a, b in zip(columns, columns[1:]):
        if b - a < 1e-4:
            continue
        top_a, top_b = face.top_at(a, top), face.top_at(b, top)
        eave = min(top_a, top_b)
        rows = sorted({bottom, eave, *(min(eave, max(bottom, y)) for hole in holes for y in hole[2:])})
        mid_a = (a + b) / 2
        for c, d in zip(rows, rows[1:]):
            if d - c < 1e-4:
                continue
            mid_y = (c + d) / 2
            if any(lo < mid_a < hi and y0 < mid_y < y1 for lo, hi, y0, y1 in holes):
                continue
            frame.quad(bucket, a, b, c, d, PAINT_DEPTH, uv=[uv(a, c), uv(b, c), uv(b, d), uv(a, d)])
        if max(top_a, top_b) - eave > 1e-4:
            pts = [frame.p(a, eave, PAINT_DEPTH), frame.p(b, eave, PAINT_DEPTH)]
            uvs = [uv(a, eave), uv(b, eave)]
            for x, h in ((b, top_b), (a, top_a)):
                if h - eave > 1e-4:
                    pts.append(frame.p(x, h, PAINT_DEPTH))
                    uvs.append(uv(x, h))
            bucket.face(pts, frame.nb, uvs)


# Openings are built forward of the wall plane because the host shells are solid
# behind each canvas: a dark backing at the plaster, then the leaf, glazing or
# shutter and a reveal trim that stands proud of the 14 mm paint layer.

def _door(frame, kit, a0, a1, y0, y1, spec):
    leaf = kit.colour(spec.get("leaf", "#6a4a32"), spec.get("leaf_tex", "timber.jpg"))
    frame.quad(kit["recess"], a0, a1, y0, y1, 0.004)
    frame.box(leaf, a0 + 0.015, a1 - 0.015, y0 + 0.01, y1 - 0.02, 0.012, 0.045)
    if spec.get("panels", True):
        mid = (y0 + y1) / 2
        for low, high in ((y0 + 0.16, mid - 0.06), (mid + 0.06, y1 - 0.16)):
            frame.box(leaf, a0 + 0.11, a1 - 0.11, low, high, 0.045, 0.058)
    handle = a1 - 0.12 if spec.get("hinge", "left") == "left" else a0 + 0.12
    frame.box(kit["iron"], handle - 0.015, handle + 0.015, y0 + 0.95, y0 + 1.10, 0.045, 0.085)
    trim = spec.get("trim", 0.06)
    if trim:
        bucket = kit.colour(spec["frame"]) if spec.get("frame") else kit["trim"]
        frame.box(bucket, a0 - trim, a0, y0, y1 + trim, 0.0, 0.065)
        frame.box(bucket, a1, a1 + trim, y0, y1 + trim, 0.0, 0.065)
        frame.box(bucket, a0, a1, y1, y1 + trim, 0.0, 0.065)


def _window(frame, kit, a0, a1, y0, y1, spec):
    curtain = spec.get("curtain")
    frame.quad(kit["recess"], a0, a1, y0, y1, 0.004)
    if curtain:
        cover = spec.get("curtain_cover", 1.0)
        cut = a0 + (a1 - a0) * cover
        cloth = kit.colour(curtain, "weathered_paint.jpg")
        for k in range(6):
            x0 = a0 + (cut - a0) * k / 6
            x1 = a0 + (cut - a0) * (k + 1) / 6
            frame.quad(cloth, x0, x1, y0 + 0.04, y1 - 0.02, 0.012 + 0.012 * (k % 2))
    closed = spec.get("closed")
    if closed:
        leaf = kit.colour(closed, "weathered_paint.jpg")
        mid = (a0 + a1) / 2
        for x0, x1 in ((a0 + 0.02, mid - 0.008), (mid + 0.008, a1 - 0.02)):
            frame.box(leaf, x0, x1, y0 + 0.02, y1 - 0.02, 0.008, 0.03)
            frame.box(kit.colour(closed, "timber.jpg"), x0 + 0.06, x1 - 0.06, (y0 + y1) / 2 - 0.02, (y0 + y1) / 2 + 0.02, 0.03, 0.04)
    if spec.get("film"):
        # Authentic deeply recessed weathered Bandra lower-window warm-teak louver shutters
        # using bright neutral weathered_paint.jpg grain so the warm ochre-brown timber matches
        # the left lower window's exact warmth (RGB ~62,41,30) with warm dark gaps & deep masonry reveal!
        cover = spec.get("film_cover", 1.0)
        slat_col = kit.colour("#df8232", "weathered_paint.jpg")
        slat_stile = kit.colour("#c06824", "weathered_paint.jpg")
        slat_back = kit.colour("#6e3914", "weathered_paint.jpg")
        # Deep warm interior shadow recess + recessed louvered teak slats
        frame.quad(slat_back, a0 + 0.015, a1 - 0.015, y0 + 0.015, y1 - 0.015, 0.008)
        frame.box(slat_stile, a0 + 0.015, a0 + 0.062, y0 + 0.015, y1 - 0.015, 0.008, 0.048)
        frame.box(slat_stile, a1 - 0.062, a1 - 0.015, y0 + 0.015, y1 - 0.015, 0.008, 0.048)
        n_slats = max(8, int((y1 - y0) / 0.11))
        for si in range(n_slats):
            sy0 = y0 + 0.032 + (y1 - y0 - 0.064) * si / n_slats
            sy1 = sy0 + 0.068
            frame.box(slat_col, a0 + 0.052, a1 - 0.052, sy0, sy1, 0.018, 0.046)
        if cover >= 0.95:
            mid_a = 0.5 * (a0 + a1)
            frame.box(slat_stile, mid_a - 0.026, mid_a + 0.026, y0 + 0.02, y1 - 0.02, 0.016, 0.052)
    elif spec.get("glass", True) and not closed:
        frame.quad(kit["glass"], a0 + 0.03, a1 - 0.03, y0 + 0.03, y1 - 0.03, 0.012)
    trim = kit.colour(spec["frame"], "weathered_paint.jpg") if spec.get("frame") else kit["trim"]
    reveal_d = 0.115 if spec.get("film") else 0.05
    sill_d = 0.145 if spec.get("film") else 0.09
    frame.box(trim, a0 - 0.055, a1 + 0.055, y0 - 0.065, y0, 0.0, sill_d)
    frame.box(trim, a0 - 0.055, a1 + 0.055, y1, y1 + 0.055, 0.0, reveal_d)
    for x0, x1 in ((a0 - 0.055, a0), (a1, a1 + 0.055)):
        frame.box(trim, x0, x1, y0, y1, 0.0, reveal_d)
    bars = spec.get("grille", 0)
    if bars and spec.get("grille_dir") == "h":
        for k in range(1, bars + 1):
            y = y0 + (y1 - y0) * k / (bars + 1)
            frame.box(kit["iron"], a0 + 0.02, a1 - 0.02, y - 0.01, y + 0.01, 0.02, 0.04)
        for x in (a0 + (a1 - a0) / 3, a0 + 2 * (a1 - a0) / 3):
            frame.box(kit["iron"], x - 0.009, x + 0.009, y0 + 0.02, y1 - 0.02, 0.012, 0.022)
    elif bars:
        for k in range(1, bars + 1):
            x = a0 + (a1 - a0) * k / (bars + 1)
            frame.box(kit["iron"], x - 0.011, x + 0.011, y0 + 0.02, y1 - 0.02, 0.020, 0.040)
        for y in (y0 + (y1 - y0) * 0.33, y0 + (y1 - y0) * 0.66):
            frame.box(kit["iron"], a0 + 0.02, a1 - 0.02, y - 0.011, y + 0.011, 0.040, 0.055)
    if spec.get("fanlight"):
        frame.box(trim, a0, a1, y1 - spec["fanlight"] - 0.03, y1 - spec["fanlight"], 0.0, 0.05)
    cage = spec.get("cage")
    if cage:
        depth = cage.get("depth", 0.28)
        for k in range(cage.get("bays", 7) + 1):
            x = a0 - 0.04 + (a1 - a0 + 0.08) * k / cage.get("bays", 7)
            frame.box(kit["iron"], x - 0.01, x + 0.01, y0 - 0.05, y1 + 0.08, depth - 0.02, depth)
        for y in (y0 - 0.05, y0 + (y1 - y0) * 0.5, y1 + 0.06):
            frame.box(kit["iron"], a0 - 0.05, a1 + 0.05, y - 0.012, y + 0.012, 0.0, depth)
        frame.box(kit["iron"], a0 - 0.05, a1 + 0.05, y0 - 0.07, y0 - 0.05, 0.0, depth)
    shutters = spec.get("shutters")
    if shutters:
        leaf = kit.colour(shutters.get("colour", "#d9d6cc"), "weathered_paint.jpg")
        thick = shutters.get("thickness", 0.03)
        width = (a1 - a0) / 2
        reach = width * math.sin(math.radians(shutters.get("open_deg", 95)))
        lean = width * math.cos(math.radians(shutters.get("open_deg", 95)))
        top = y1 - (spec.get("fanlight") or 0) - 0.02
        for hinge, sign in ((a0 - 0.05, -1), (a1 + 0.05, 1)):
            tip = hinge + sign * max(0.0, -lean)
            lo, hi = sorted((hinge, tip))
            frame.box(leaf, lo - thick / 2, hi + thick / 2, y0 + 0.02, top, 0.05, 0.05 + reach)
            for level in range(1, 4):
                y = y0 + 0.02 + (top - y0 - 0.02) * level / 4
                frame.box(kit["recess"], lo - thick / 2 - 0.002, hi + thick / 2 + 0.002, y - 0.01, y + 0.01, 0.08, 0.02 + reach)
    if spec.get("chajja"):
        frame.box(trim, a0 - 0.18, a1 + 0.18, y1 + 0.12, y1 + 0.2, 0.0, spec["chajja"])


def _gate(frame, kit, a0, a1, y0, y1, spec):
    if spec.get("existing"):
        return
    frame.quad(kit["recess"], a0, a1, y0, y1, 0.004)
    for y in (y0 + 0.12, y0 + (y1 - y0) * 0.5, y1 - 0.08):
        frame.box(kit["iron"], a0, a1, y - 0.025, y + 0.025, 0.03, 0.07)
    count = max(3, int((a1 - a0) / 0.12))
    for k in range(count + 1):
        x = a0 + 0.02 + (a1 - a0 - 0.04) * k / count
        frame.box(kit["iron"], x - 0.01, x + 0.01, y0 + 0.04, y1 + 0.06, 0.04, 0.06)


def _shutter(frame, kit, a0, a1, y0, y1, spec):
    frame.quad(kit["shutter"], a0, a1, y0, y1, 0.02,
               uv=[(0, 0), (a1 - a0, 0), (a1 - a0, y1 - y0), (0, y1 - y0)])
    frame.box(kit["iron"], a0 - 0.04, a1 + 0.04, y1, y1 + 0.32, 0.0, 0.2)
    for x0, x1 in ((a0 - 0.05, a0), (a1, a1 + 0.05)):
        frame.box(kit["iron"], x0, x1, y0, y1, 0.0, 0.05)


def _recess(frame, kit, a0, a1, y0, y1, spec):
    """A deep porch or stair opening: dark back wall and plain reveals."""
    frame.quad(kit["recess"], a0, a1, y0, y1, 0.004)
    side = kit.colour(spec.get("reveal", "#8d8a82"), spec.get("tex", "concrete.jpg"))
    for x0, x1 in ((a0 - 0.12, a0), (a1, a1 + 0.12)):
        frame.box(side, x0, x1, y0, y1, 0.0, 0.06)


def _hole(frame, kit, a0, a1, y0, y1, spec):
    """A broken service penetration: dark cavity, chipped inner rim and a raised mortar repair collar."""
    import random
    rng = random.Random(spec.get("seed", 1))
    ca, cy = (a0 + a1) / 2, (y0 + y1) / 2
    r = spec.get("radius", 0.08)
    collar = kit.colour(spec.get("collar", "#9e9c95"), "concrete.jpg")
    frame.quad(kit["recess"], a0 - 0.01, a1 + 0.01, y0 - 0.01, y1 + 0.01, 0.002)
    n = 15
    inner = [r * rng.uniform(0.82, 1.15) for _ in range(n)]
    outer = [r * rng.uniform(1.25, 1.62) for _ in range(n)]
    for k in range(n):
        if rng.random() < 0.35:
            continue
        t0, t1 = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
        j = (k + 1) % n
        p_in0 = (ca + inner[k] * math.cos(t0), cy + inner[k] * math.sin(t0))
        p_in1 = (ca + inner[j] * math.cos(t1), cy + inner[j] * math.sin(t1))
        p_out0 = (ca + outer[k] * math.cos(t0), cy + outer[k] * math.sin(t0))
        p_out1 = (ca + outer[j] * math.cos(t1), cy + outer[j] * math.sin(t1))
        lift = PAINT_DEPTH + rng.uniform(0.001, 0.005)
        collar.face([frame.p(*p_in0, lift), frame.p(*p_out0, PAINT_DEPTH + 0.002), frame.p(*p_out1, PAINT_DEPTH + 0.002),
                     frame.p(*p_in1, lift)], frame.nb)
        kit["recess"].face([frame.p(*p_in0, 0.002), frame.p(*p_in1, 0.002), frame.p(*p_in1, lift), frame.p(*p_in0, lift)],
                           (-math.cos((t0 + t1) / 2) * frame.tb[0], -math.cos((t0 + t1) / 2) * frame.tb[1], -math.sin((t0 + t1) / 2)))


OPENINGS = {"door": _door, "window": _window, "gate": _gate, "shutter": _shutter, "recess": _recess, "hole": _hole}


def _fixture(frame, kit, spec, face_top):
    kind = spec["kind"]
    a = spec.get("a", 0.0)
    if kind == "planters":
        return
    if kind == "pipe":
        r = spec.get("radius", 0.05)
        bucket = kit.colour(spec["colour"]) if spec.get("colour") else kit["pipe"]
        y1 = spec.get("y1", face_top(a) - 0.1)
        frame.box(bucket, a - r, a + r, spec.get("y0", 0.05), y1, 0.03, 0.03 + 2 * r)
        for k in range(1, int(y1 / 1.6) + 1):
            frame.box(kit["iron"], a - r - 0.015, a + r + 0.015, k * 1.6 - 0.025, k * 1.6 + 0.025, 0.012, 0.04 + 2 * r)
    elif kind == "meter_box":
        w, h, y = spec.get("w", 0.42), spec.get("h", 0.55), spec.get("y", 1.75)
        bucket = kit.colour(spec["colour"]) if spec.get("colour") else kit["meter"]
        frame.box(bucket, a - w / 2, a + w / 2, y, y + h, 0.012, 0.012 + spec.get("d", 0.16))
        frame.box(kit["iron"], a - w / 2 + 0.03, a + w / 2 - 0.03, y + h * 0.62, y + h * 0.66, 0.012, 0.18)
        frame.box(kit["pipe"], a - 0.02, a + 0.02, y + h, spec.get("conduit_to", y + h + 0.6), 0.03, 0.07)
    elif kind == "plinth":
        bucket = kit.colour(spec["colour"], "concrete.jpg") if spec.get("colour") else kit["plinth"]
        frame.box(bucket, spec["a"], spec["b"], spec.get("y0", 0.0), spec.get("h", 0.3), 0.0, spec.get("d", 0.035))
    elif kind == "band":
        bucket = kit.colour(spec["colour"], spec.get("tex", "weathered_paint.jpg")) if spec.get("colour") else kit["trim"]
        frame.box(bucket, spec["a"], spec["b"], spec["y0"], spec["y1"], 0.0, spec.get("d", 0.04))
    elif kind == "board":
        w, h, y = spec["w"], spec["h"], spec["y"]
        bucket = kit.colour(spec["colour"]) if spec.get("colour") else kit["board"]
        d0 = spec.get("d0", 0.012)
        frame.box(bucket, a - w / 2, a + w / 2, y, y + h, d0, d0 + spec.get("t", 0.033))
    elif kind == "cable":
        frame.box(kit["iron"], spec["a"], spec["b"], spec["y"] - 0.008, spec["y"] + 0.008, 0.03, 0.046)
    elif kind == "balcony":
        a0, a1, y, depth = spec["a"], spec["b"], spec["y"], spec["depth"]
        slab = kit.colour(spec.get("slab", "#9c978c"), "concrete.jpg")
        wall = kit.colour(spec.get("colour", "#e3c04a"), "weathered_paint.jpg")
        frame.box(slab, a0, a1, y - 0.14, y, 0.0, depth)
        height = spec.get("parapet", 0.95)
        frame.box(wall, a0, a1, y, y + height, depth - 0.11, depth)
        for x0, x1 in ((a0, a0 + 0.11), (a1 - 0.11, a1)):
            frame.box(wall, x0, x1, y, y + height, 0.0, depth - 0.11)
        frame.box(slab, a0 - 0.02, a1 + 0.02, y + height, y + height + 0.05, -0.0, depth + 0.02)
    elif kind == "steps":
        a0, a1 = spec["a"], spec["b"]
        bucket = kit.colour(spec.get("colour", "#5f7c74"), "concrete.jpg")
        for k in range(spec.get("count", 2)):
            frame.box(bucket, a0, a1, 0.0, spec.get("rise", 0.17) * (k + 1), 0.0,
                      spec.get("tread", 0.3) * (spec.get("count", 2) - k))
    elif kind == "post":
        r = spec.get("radius", 0.08)
        frame.box(kit.colour(spec.get("colour", "#c0392b")), a - r, a + r, 0.0, spec.get("h", 0.6),
                  spec.get("d", 0.35), spec.get("d", 0.35) + 2 * r)
    elif kind == "canopy":
        a0, a1, y, depth = spec["a"], spec["b"], spec["y"], spec["depth"]
        bucket = kit.colour(spec.get("colour", "#8c8f8f"), spec.get("tex", "gen_L2_shutter.png"))
        drop = spec.get("drop", 0.25)
        bucket.face([frame.p(a0, y, 0.0), frame.p(a1, y, 0.0), frame.p(a1, y - drop, depth), frame.p(a0, y - drop, depth)],
                    (0.0, 0.0, 1.0))
        kit["recess"].face([frame.p(a0, y - drop, depth), frame.p(a1, y - drop, depth), frame.p(a1, y - 0.02, 0.0),
                            frame.p(a0, y - 0.02, 0.0)], (0.0, 0.0, -1.0))
        for x in [a0 + 0.1 + k * (a1 - a0 - 0.2) / max(1, spec.get("supports", 2) - 1) for k in range(spec.get("supports", 2))]:
            frame.box(kit["iron"], x - 0.015, x + 0.015, y - drop - 0.02, y, depth - 0.04, depth)
            strut = (frame.nb[0] * 0.6, frame.nb[1] * 0.6, -(depth - 0.03))
            kit["iron"].face([frame.p(x - 0.012, y - drop - 0.6, 0.0), frame.p(x + 0.012, y - drop - 0.6, 0.0),
                              frame.p(x + 0.012, y - drop, depth - 0.03), frame.p(x - 0.012, y - drop, depth - 0.03)], strut)
    elif kind == "sheet":
        # A hanging tarp or laundry: folded quads whose hem varies along the run.
        import random
        rng = random.Random(spec.get("seed", 1))
        a0, a1, y, d = spec["a"], spec["b"], spec["y"], spec.get("d", 0.05)
        lo, hi = spec.get("drop", (0.4, 0.8))
        bucket = kit.colour(spec.get("colour", "#2266aa"), spec.get("tex"))
        cols = max(3, int((a1 - a0) / spec.get("cell", 0.07)))
        xs = [a0 + (a1 - a0) * k / cols for k in range(cols + 1)]
        depths = [d + spec.get("fold", 0.045) * math.sin(k * 0.9 + rng.uniform(0, 0.6)) for k in range(cols + 1)]
        base = rng.uniform(lo, hi)
        hems = [y - (base + (hi - lo) * 0.35 * math.sin(k * 0.45 + rng.uniform(0, 0.3)) + rng.uniform(-0.03, 0.03))
                for k in range(cols + 1)]
        for k in range(cols):
            quad = [frame.p(xs[k], hems[k], depths[k]), frame.p(xs[k + 1], hems[k + 1], depths[k + 1]),
                    frame.p(xs[k + 1], y, depths[k + 1]), frame.p(xs[k], y, depths[k])]
            u0, u1 = (xs[k] - a0) / 0.6, (xs[k + 1] - a0) / 0.6
            uv = [(u0, (hems[k] - y) / 0.6), (u1, (hems[k + 1] - y) / 0.6), (u1, 0.0), (u0, 0.0)]
            bucket.face(quad, frame.nb, uv)
            bucket.face(quad[::-1], (-frame.nb[0], -frame.nb[1], 0.0), uv[::-1])
    elif kind == "posts":
        bucket = kit.colour(spec.get("colour", "#4a3426"), spec.get("tex", "timber.jpg"))
        w = spec.get("w", 0.09)
        for x in spec["at"]:
            frame.box(bucket, x - w / 2, x + w / 2, spec["y0"], spec["y1"], spec["d"] - w, spec["d"])
    elif kind == "wire":
        (a0, y0), (a1, y1) = spec["from"], spec["to"]
        d, sag, r = spec.get("d", 0.35), spec.get("sag", 0.25), 0.009
        pts = [(a0 + (a1 - a0) * k / 8, y0 + (y1 - y0) * k / 8 - sag * 4 * (k / 8) * (1 - k / 8)) for k in range(9)]
        for (pa, py), (qa, qy) in zip(pts, pts[1:]):
            kit["iron"].face([frame.p(pa, py - r, d), frame.p(qa, qy - r, d), frame.p(qa, qy + r, d), frame.p(pa, py + r, d)], frame.nb)
            kit["iron"].face([frame.p(pa, py, d - r), frame.p(qa, qy, d - r), frame.p(qa, qy, d + r), frame.p(pa, py, d + r)], (0.0, 0.0, 1.0))
    elif kind == "railing":
        a0, a1, y0, y1, d = spec["a"], spec["b"], spec["y0"], spec["y1"], spec.get("d", 0.06)
        bays = spec.get("bays", 8)
        for k in range(bays + 1):
            x = a0 + (a1 - a0) * k / bays
            frame.box(kit["iron"], x - 0.018, x + 0.018, y0, y1, d - 0.036, d)
        for y in spec.get("rails", (y0 + 0.08, (y0 + y1) / 2, y1 - 0.03)):
            frame.box(kit["iron"], a0, a1, y - 0.015, y + 0.015, d - 0.03, d)
        for k in range(bays * spec.get("pickets", 3)):
            x = a0 + (a1 - a0) * (k + 0.5) / (bays * spec.get("pickets", 3))
            frame.box(kit["iron"], x - 0.007, x + 0.007, y0 + 0.08, y1 - 0.03, d - 0.022, d - 0.008)
    elif kind == "column":
        r, y0, y1, d = spec.get("radius", 0.2), spec.get("y0", 0.0), spec["y1"], spec.get("d", 0.25)
        bucket = kit.colour(spec.get("colour", "#e2d29b"), spec.get("tex", "plaster.jpg"))
        sides = 12
        ring = [(a + r * math.cos(2 * math.pi * k / sides), d + r * math.sin(2 * math.pi * k / sides)) for k in range(sides)]
        for (pa, pd), (qa, qd) in zip(ring, ring[1:] + ring[:1]):
            mid = ((pa + qa) / 2 - a, (pd + qd) / 2 - d)
            outward = (frame.tb[0] * mid[0] + frame.nb[0] * mid[1], frame.tb[1] * mid[0] + frame.nb[1] * mid[1], 0.0)
            bucket.face([frame.p(pa, y0, pd), frame.p(qa, y0, qd), frame.p(qa, y1, qd), frame.p(pa, y1, pd)], outward)
        for y, h in ((y0, 0.18), (y1 - 0.22, 0.22)):
            frame.box(bucket, a - r - 0.06, a + r + 0.06, y, y + h, d - r - 0.06, d + r + 0.06)
    elif kind == "patch":
        # Irregular decal: peeled plaster, damp or rust stain, with an optional flaky rim.
        import random
        rng = random.Random(spec.get("seed", 1))
        a, y, w, h, d = spec["a"], spec["y"], spec["w"], spec["h"], spec.get("d", 0.02)
        n = 14
        radii = [rng.uniform(0.62, 1.0) for _ in range(n)]
        for layer, (colour, grow, dd) in enumerate(((spec.get("rim"), 1.12, 0.0), (spec["colour"], 1.0, 0.0012))):
            if not colour:
                continue
            bucket = kit.colour(colour, "weathered_paint.jpg")
            ring = [frame.p(a + w / 2 * grow * radii[k] * math.cos(2 * math.pi * k / n),
                            y + h / 2 * grow * radii[k] * math.sin(2 * math.pi * k / n) * rng.uniform(0.9, 1.05),
                            d + dd) for k in range(n)]
            centre = frame.p(a, y, d + dd)
            for k in range(n):
                bucket.face([centre, ring[k], ring[(k + 1) % n]], frame.nb)
    elif kind == "streaks":
        import random
        rng = random.Random(spec.get("seed", 1))
        bucket = kit.colour(spec["colour"], "weathered_paint.jpg")
        lo, hi = spec.get("drop", (0.25, 0.6))
        for _ in range(spec.get("count", 6)):
            x = rng.uniform(spec["a"], spec["b"])
            w = rng.uniform(0.03, 0.1)
            length = rng.uniform(lo, hi)
            y0 = spec["y"]
            y1 = y0 + length if spec.get("up") else y0 - length
            tip = w * 0.25
            bucket.face([frame.p(x - w / 2, y0, spec["d"]), frame.p(x + w / 2, y0, spec["d"]),
                         frame.p(x + tip, y1, spec["d"]), frame.p(x - tip, y1, spec["d"])], frame.nb)
    elif kind == "ivy":
        return
    else:
        raise ValueError(f"Unknown mural-site fixture {kind}")


def _planters(site, faces, collection):
    """Terracotta pots with the project's alpha foliage cards (window cages, terrace railings)."""
    import bmesh
    import bpy
    from bandra_roads_and_shoreline_kit import append_foliage_card_shrub, make_alpha_card_mat
    from common import pbr

    import random
    rows = [f for f in site.get("fixtures", []) if f["kind"] in ("planters", "ivy")]
    if not rows:
        return []
    expanded = []
    for row in rows:
        if row["kind"] == "ivy":
            rng = random.Random(row.get("seed", 1))
            points = []
            while len(points) < row["count"]:
                a, y = rng.uniform(row["a"], row["b"]), rng.uniform(row["y0"], row["y1"])
                if any(x0 <= a <= x1 and y0 <= y <= y1 for x0, x1, y0, y1 in row.get("avoid", [])):
                    continue
                points.append((a, y))
            for a, y in points:
                expanded.append({"face": row.get("face", 0), "at": [a], "y": y, "d": rng.uniform(*row["d"]), "size": 0.0,
                                 "pot": False, "spread": rng.uniform(*row["spread"]), "height": rng.uniform(-0.45, 0.35),
                                 "cards": 3, "seed": rng.randrange(1 << 20)})
        else:
            expanded.append(row)
    rows = expanded
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    pot = pbr("V1_mural_site_pot", (0.62, 0.30, 0.19), 0.9, tex="plaster.jpg")
    leaf = make_alpha_card_mat("V1_mat_alley_plant_leaf", "bandra_foliage_shrub_rgba.png")
    seed = 0
    for row in rows:
        face = faces[row.get("face", 0)]
        vary = random.Random(row.get("seed", 0))
        lo, hi = row.get("vary", (1.0, 1.0))
        for a in row["at"]:
            seed += 1
            k = vary.uniform(lo, hi)
            x, z = face.point(a, row.get("d", 0.15))
            y = row["y"]
            s = row.get("size", 0.13) * (0.75 + 0.25 * k)
            if row.get("pot", True) and s > 0:
                verts = [bm.verts.new((x + dx * k, -(z + dz * k), y + dy)) for dy, k in ((0.0, 0.72), (s * 1.3, 1.0))
                         for dx, dz in ((-s, -s), (s, -s), (s, s), (-s, s))]
                for quad in ((0, 1, 2, 3), (4, 7, 6, 5), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)):
                    f = bm.faces.new([verts[i] for i in quad])
                    f.material_index = 0
                    for loop, c in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
                        loop[uv].uv = c
            append_foliage_card_shrub(bm, uv, (x, -z, y + s * 1.2), row.get("spread", 0.28) * (0.8 + 0.2 * k),
                                      row.get("height", 0.45) * k, seed * 17 + int(a * 100) + row.get("seed", 0), 1,
                                      card_count=row.get("cards", 4))
    mesh = bpy.data.meshes.new(f"V1_MuralSite_planters_{site['id']}")
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(pot)
    mesh.materials.append(leaf)
    obj = bpy.data.objects.new(mesh.name, mesh)
    collection.objects.link(obj)
    obj["village_section"] = "props"
    obj["mural_site"] = site["id"]
    return [obj]


class _Kit(dict):
    """Shared fixture buckets plus one bucket per surveyed paint colour."""

    def __init__(self):
        from L2_facades import Bucket, M

        self.Bucket, self.M = Bucket, M
        super().__init__({
            "recess": Bucket("V1_MuralSite_recess", M("mural_site_recess", (0.075, 0.07, 0.065), 0.85)),
            "trim": Bucket("V1_MuralSite_trim", M("mural_site_trim", (0.80, 0.77, 0.70), 0.88, tex="plaster.jpg")),
            "iron": Bucket("V1_MuralSite_iron", M("mural_site_iron", (0.13, 0.13, 0.13), 0.62, metal=0.35)),
            "glass": Bucket("V1_MuralSite_glass", M("mural_site_glass", (0.14, 0.18, 0.2), 0.18)),
            "film": Bucket("V1_MuralSite_film", M("mural_site_plastic_film", (0.66, 0.70, 0.72), 0.18, alpha=0.55)),
            "shutter": Bucket("V1_MuralSite_shutter", M("mural_site_shutter", (0.86, 0.87, 0.88), 0.5, metal=0.45,
                                                       tex="gen_L2_shutter.png"), uv=1.0),
            "pipe": Bucket("V1_MuralSite_pipe", M("mural_site_pipe", (0.30, 0.31, 0.31), 0.7)),
            "meter": Bucket("V1_MuralSite_meter", M("mural_site_meter", (0.66, 0.67, 0.64), 0.7)),
            "plinth": Bucket("V1_MuralSite_plinth", M("mural_site_plinth", (0.38, 0.37, 0.35), 0.92, tex="concrete.jpg",
                                                     normal="concrete_normal.png", normal_strength=0.5)),
            "board": Bucket("V1_MuralSite_board", M("mural_site_board", (0.92, 0.9, 0.84), 0.7)),
        })

    def colour(self, value, tex=None):
        key = f"paint_{value.lstrip('#')}_{(tex or 'flat').split('.')[0]}"
        if key not in self:
            rgb = tuple(int(value.lstrip("#")[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
            options = {"tex": tex} if tex else {}
            self[key] = self.Bucket(f"V1_MuralSite_{key}", self.M(f"mural_site_{key}", rgb, 0.84, **options), uv=1.5)
        return self[key]


# ---------------------------------------------------------------- host re-massing and roofs

def _remass_host(site, scene):
    """Lower a greybox shell to the photographed eave and retire props that sat on its old roof."""
    import bpy

    remass = site["host"].get("remass")
    way = site["host"].get("way")
    if not remass or way is None:
        return
    eave = remass["eave"]
    building = next(b for b in scene["buildings"] if b["way"] == way)
    for obj in bpy.data.objects:
        if obj.type != "MESH":
            continue
        if obj.name.startswith(f"L3_tank_{way}_"):
            obj.hide_render = obj.hide_viewport = True
            obj["superseded_by"] = "ranwar_mural_sites"
            continue
        if str(obj.get("osm_way")) != str(way) or not SHELL_RE.match(obj.name):
            continue
        mesh = obj.data
        world = obj.matrix_world
        inverse = world.inverted()
        levels = sorted({round((world @ v.co).z, 3) for v in mesh.vertices if (world @ v.co).z > 0.01})
        roof, top = levels[0], levels[-1]
        for vertex in mesh.vertices:
            position = world @ vertex.co
            if position.z <= 0.01:
                continue
            if position.z >= roof - 1e-3:
                fraction = (position.z - roof) / max(1e-6, top - roof)
                position.z = eave - 0.04 + 0.04 * fraction
            else:
                position.z = position.z * (eave - 0.04) / roof
            vertex.co = inverse @ position
        mesh.update()
        if remass.get("roof_material"):
            clay = bpy.data.materials.get(remass["roof_material"])
            for index, material in enumerate(mesh.materials):
                if clay is not None and material is not None and "roof" in material.name:
                    mesh.materials[index] = clay
        obj["height_m"] = eave
    building["h"] = eave
    building["roof"] = remass.get("roof", building.get("roof"))


def _roof_slopes(kind, length, width, eave, pitch, over):
    """Slopes as eave/ridge segments in roof-local (s along a->b, t along a->d, height)."""
    e0 = eave - over * pitch
    if kind == "gable":
        ridge = eave + width / 2 * pitch
        return ridge, {
            "side0": {"E": ((-over, -over, e0), (length + over, -over, e0)),
                      "R": ((-over, width / 2, ridge), (length + over, width / 2, ridge)), "clip": 0},
            "side1": {"E": ((length + over, width + over, e0), (-over, width + over, e0)),
                      "R": ((length + over, width / 2, ridge), (-over, width / 2, ridge)), "clip": 0},
        }
    if kind == "hip":
        half = width / 2
        ridge = eave + half * pitch
        r0, r1 = (half, half, ridge), (max(half, length - half), half, ridge)
        return ridge, {
            "side0": {"E": ((-over, -over, e0), (length + over, -over, e0)), "R": (r0, r1), "clip": 0},
            "side1": {"E": ((length + over, width + over, e0), (-over, width + over, e0)), "R": (r1, r0), "clip": 0},
            "start": {"E": ((-over, width + over, e0), (-over, -over, e0)), "R": (r0, r0), "clip": 1},
            "end": {"E": ((length + over, -over, e0), (length + over, width + over, e0)), "R": (r1, r1), "clip": 1},
        }
    ridge = eave + width * pitch
    high = ridge + over * pitch
    return ridge, {
        "side0": {"E": ((-over, width + over, e0), (length + over, width + over, e0)),
                  "R": ((-over, -over, high), (length + over, -over, high)), "clip": 0},
    }


def _lerp(p, q, f):
    return tuple(p[i] + (q[i] - p[i]) * f for i in range(len(p)))


def _slope_point(slope, u, f):
    (e0, e1), (r0, r1) = slope["E"], slope["R"]
    return _lerp(_lerp(r0, r1, u), _lerp(e0, e1, u), f)


def _roof(spec, kit, scene_tint):
    """A gable, hip or lean-to roof over a surveyed rectangle, tiled or sheeted, with optional tarps."""
    from L2_facades import Bucket, M
    import random

    a, b, _c, d = [tuple(p) for p in spec["corners"]]
    eave = spec["eave"]
    pitch = math.tan(math.radians(spec.get("pitch", 22.0)))
    over = spec.get("overhang", 0.45)
    ridge_dir = [(b[i] - a[i]) / math.dist(a, b) for i in (0, 1)]
    across_dir = [(d[i] - a[i]) / math.dist(a, d) for i in (0, 1)]
    length, width = math.dist(a, b), math.dist(a, d)
    kind = spec.get("kind", "gable")
    ridge, slopes = _roof_slopes(kind, length, width, eave, pitch, over)

    def P(s, t, h):
        return (a[0] + ridge_dir[0] * s + across_dir[0] * t, -(a[1] + ridge_dir[1] * s + across_dir[1] * t), h)

    def plan(ds, dt):
        return (ridge_dir[0] * ds + across_dir[0] * dt, -(ridge_dir[1] * ds + across_dir[1] * dt), 0.0)

    tint = tuple(spec.get("tint", (0.55, 0.42, 0.36)))
    cover = spec.get("cover", "tile")
    key = f"roof_{cover}_" + "_".join(f"{c:.2f}" for c in tint)
    covering = kit.get(key)
    if covering is None:
        if cover == "sheet":
            material = M(f"mural_site_{key}", tint, 0.62, metal=0.25, tex="gen_L2_shutter.png")
        else:
            material = M(f"mural_site_{key}", tint, 0.86, tex="clay_tile.jpg")
        covering = kit[key] = Bucket(f"V1_MuralSite_{key}", material, uv=2.2)
    thickness = 0.07
    only_tarp = spec.get("only_tarp", False)
    if not only_tarp:
        for slope in slopes.values():
            (e0, e1), (r0, r1) = slope["E"], slope["R"]
            ring = [e0, e1, r1] if r0 == r1 else [e0, e1, r1, r0]
            top = [P(s, t, h + thickness) for s, t, h in ring]
            uv = None
            if cover == "sheet":
                ex, ey = e1[0] - e0[0], e1[1] - e0[1]
                el = math.hypot(ex, ey)
                ex, ey = ex / el, ey / el
                uv = [(((s - e0[0]) * -ey + (t - e0[1]) * ex) / 1.6, ((s - e0[0]) * ex + (t - e0[1]) * ey) / 1.6)
                      for s, t, _ in ring]
            covering.face(top, (0.0, 0.0, 1.0), uv)
            kit["recess"].face([P(s, t, h) for s, t, h in ring][::-1], (0.0, 0.0, -1.0))
            mid_e = _lerp(e0, e1, 0.5)
            mid_r = _lerp(r0, r1, 0.5)
            out = plan(mid_e[0] - mid_r[0], mid_e[1] - mid_r[1])
            fascia = kit.colour(spec.get("barge", "#4a3426"), "timber.jpg")
            drop = spec.get("fascia", 0.16)
            fascia.face([P(e0[0], e0[1], e0[2] - drop), P(e1[0], e1[1], e1[2] - drop),
                         P(e1[0], e1[1], e1[2] + thickness), P(e0[0], e0[1], e0[2] + thickness)], out)
    barge = kit.colour(spec.get("barge", "#4a3426"), "timber.jpg")
    if kind == "gable" and not only_tarp:
        start_out = plan(-1.0, 0.0)
        end_out = plan(1.0, 0.0)
        e_low = eave - over * pitch
        for s0, s1 in ((-over - 0.035, -over), (length + over, length + over + 0.035)):
            for t0, h0, t1, h1 in ((-over, e_low, width / 2, ridge), (width / 2, ridge, width + over, e_low)):
                barge.face([P(s0, t0, h0 - 0.18), P(s0, t1, h1 - 0.18), P(s0, t1, h1 + 0.1), P(s0, t0, h0 + 0.1)], start_out)
                barge.face([P(s1, t1, h1 - 0.18), P(s1, t0, h0 - 0.18), P(s1, t0, h0 + 0.1), P(s1, t1, h1 + 0.1)], end_out)
        gable_wall = kit.colour(spec.get("gable_colour", "#cfc6b2"), "plaster.jpg")
        for s, skip, out in ((0.0, "start", start_out), (length, "end", end_out)):
            if spec.get("painted_gable") == skip:
                continue
            gable_wall.face([P(s, 0.0, eave), P(s, width, eave), P(s, width / 2, ridge)], out)
    tarps = list(spec.get("tarps", []))
    if spec.get("tarp"):
        old = spec["tarp"]
        tarps.append({**old, "slope": "side1" if old.get("side") else "side0", "range": old["s"]})
    for layer, tarp in enumerate(tarps):
        _tarp(tarp, layer, slopes[tarp.get("slope", "side0")], kit, P, thickness, kind, random.Random(tarp.get("seed", 7 + layer)))


def _tarp(tarp, layer, slope, kit, P, thickness, kind, rng):
    """A tarpaulin laid over part of one roof slope, rucked, then hanging past the eave."""
    from L2_facades import Bucket, M

    colour = tarp.get("colour", "#1f5cb8")
    key = "tarp_" + colour.lstrip("#")
    sheet = kit.get(key)
    if sheet is None:
        rgb = tuple(int(colour.lstrip("#")[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
        sheet = kit[key] = Bucket(f"V1_MuralSite_{key}", M(f"mural_site_{key}", rgb, 0.42), uv=1.0)
    c0, c1 = sorted(tarp["range"])
    axis = slope["clip"]
    cell = tarp.get("cell", 0.6)
    fall = math.dist(_lerp(slope["R"][0], slope["R"][1], 0.5)[:2], _lerp(slope["E"][0], slope["E"][1], 0.5)[:2])
    rows = tarp.get("rows", max(6, int(fall * (1.0 - tarp.get("from", 0.0)) / cell)))
    w0, w1 = tarp.get("wrinkle", (0.0, 0.0))
    phases = [(rng.uniform(5, 14), rng.uniform(5, 14), rng.uniform(0, 6.3)) for _ in range(3)]
    sags = [(rng.uniform(0.15, 0.85), rng.uniform(0.2, 0.8), rng.uniform(0.04, 0.08), rng.uniform(0.25, 0.5))
            for _ in range(tarp.get("sags", 0))]
    f0 = tarp.get("from", 0.0)
    lift = thickness + 0.04 + 0.06 * tarp.get("layer", layer)
    grid = []
    for i in range(rows + 1):
        f = f0 + (1.0 - f0) * i / rows
        cs = _lerp(slope["R"][0], slope["E"][0], f)[axis]
        ce = _lerp(slope["R"][1], slope["E"][1], f)[axis]
        if abs(ce - cs) < 1e-6:
            lo, hi = 0.0, 1.0
        else:
            lo, hi = sorted(((c0 - cs) / (ce - cs), (c1 - cs) / (ce - cs)))
            lo, hi = max(0.0, lo), min(1.0, hi)
        grid.append((f, lo, hi))
    span = max(abs(c1 - c0), 0.5)
    cols = max(4, int(span / cell))
    points = []
    for i, (f, lo, hi) in enumerate(grid):
        row = []
        for j in range(cols + 1):
            s, t, h = _slope_point(slope, lo + (hi - lo) * j / cols, f)
            u, v = j / cols, i / rows
            if w1 > 0:
                wave = sum(math.sin(u * fu * span + v * fv + ph) for fu, fv, ph in phases) / 3
                bump = w0 + (w1 - w0) * (0.5 + 0.5 * wave) + rng.uniform(-0.006, 0.006)
                for su, sv, depth, radius in sags:
                    bump -= depth * math.exp(-((u - su) ** 2 + (v - sv) ** 2) / (radius * radius * 0.25))
                bump = max(bump, -0.01)
            else:
                bump = rng.uniform(-0.02, 0.1) if 0 < i < rows and 0 < j < cols else rng.uniform(0.0, 0.03)
            row.append(P(s, t, h + lift + bump + (0.05 if w1 > 0 else 0.0)))
        points.append(row)
    lo_drop, hi_drop = tarp.get("drop", (0.25, 0.6)) if isinstance(tarp.get("drop"), (list, tuple)) else \
        (tarp.get("drop", 0.5) * 0.55, tarp.get("drop", 0.5) * 1.2)
    out = _lerp(slope["E"][0], slope["E"][1], 0.5)
    inn = _lerp(slope["R"][0], slope["R"][1], 0.5)
    ox, oy = out[0] - inn[0], out[1] - inn[1]
    norm = math.hypot(ox, oy) or 1.0
    reach = tarp.get("reach", 0.06)
    skirt = []
    raw = [rng.uniform(lo_drop, hi_drop) for _ in points[-1]]
    smooth = [sum(raw[max(0, j - 2):j + 3]) / len(raw[max(0, j - 2):j + 3]) for j in range(len(raw))]
    for j, (x, y, h) in enumerate(points[-1]):
        dx, dy, _ = P(ox / norm * reach, oy / norm * reach, 0.0)
        bx, by, _ = P(0.0, 0.0, 0.0)
        skirt.append((x + dx - bx, y + dy - by, h - smooth[j] - 0.02 * math.sin(j * 1.3)))
    points.append(skirt)
    for i in range(len(points) - 1):
        for j in range(cols):
            quad = [points[i][j], points[i][j + 1], points[i + 1][j + 1], points[i + 1][j]]
            uv = [(j, i), (j + 1, i), (j + 1, i + 1), (j, i + 1)]
            sheet.face(quad, (0.0, 0.0, 1.0), uv)
            sheet.face(quad[::-1], (0.0, 0.0, -1.0), uv[::-1])
    if tarp.get("gable_drape") and kind == "gable":
        edge = [row[0] for row in points[:-1]]
        hang = [(x, y, h - tarp["gable_drape"] * rng.uniform(0.5, 1.1)) for x, y, h in edge]
        for i in range(len(edge) - 1):
            quad = [edge[i], edge[i + 1], hang[i + 1], hang[i]]
            sheet.face(quad, (0.0, 0.0, 1.0), [(0, i), (1, i), (1, i + 1), (0, i + 1)])
            sheet.face(quad[::-1], (0.0, 0.0, -1.0), [(0, i + 1), (1, i + 1), (1, i), (0, i)])


def _tint_host(site):
    """Paint the host building's other walls in the surveyed surround colour."""
    import bpy

    tint = site.get("host_tint")
    way = site["host"].get("way")
    if tint is None or way is None:
        return
    if isinstance(tint, str):
        tint = tuple(int(tint.lstrip("#")[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    name = f"mat_L2_mural_host_{site['id']}"
    for obj in bpy.data.objects:
        if str(obj.get("osm_way")) != str(way) or not SHELL_RE.match(obj.name):
            continue
        for index, material in enumerate(obj.data.materials):
            if material is None or not material.name.startswith("mat_L2_wall_"):
                continue
            tinted = bpy.data.materials.get(name)
            if tinted is None:
                tinted = material.copy()
                tinted.name = name
                rgba = (*(c ** 2.2 for c in tint), 1.0)
                for node in tinted.node_tree.nodes:
                    if node.type == "MIX" and node.blend_type == "MULTIPLY":
                        node.inputs[7].default_value = rgba
                    elif node.type == "BSDF_PRINCIPLED" and not node.inputs["Base Color"].is_linked:
                        node.inputs["Base Color"].default_value = rgba
                tinted.diffuse_color = rgba
            obj.data.materials[index] = tinted


def _host_wall(site, faces, collection):
    """Build a surveyed free-standing compound wall behind its canvas, solid for gameplay."""
    from L2_facades import Bucket, M

    spec = site["host"].get("build_wall")
    if not spec:
        return []
    body = Bucket(f"V1_MuralWall_{site['id']}", M(f"mural_wall_{site['id']}", tuple(
        int(spec.get("colour", "#6b6258").lstrip("#")[i:i + 2], 16) / 255.0 for i in (0, 2, 4)), 0.95,
        tex="concrete.jpg", normal="concrete_normal.png", normal_strength=0.6), uv=1.2)
    coping = Bucket(f"V1_MuralWallCoping_{site['id']}", M(f"mural_wall_coping_{site['id']}", tuple(
        int(spec.get("coping_colour", "#77706a").lstrip("#")[i:i + 2], 16) / 255.0 for i in (0, 2, 4)), 0.95,
        tex="concrete.jpg", normal="concrete_normal.png", normal_strength=0.8), uv=1.0)
    height, thickness = spec["height"], spec["thickness"]
    cap, over = spec.get("coping", (0.08, 0.04))
    rough = spec.get("rough_top")
    import random
    rng = random.Random(site["id"])
    for face in faces:
        frame = _frame(face)
        a0, a1 = face.span
        frame.box(body, a0, a1, 0.0, height, -thickness, 0.0, faces="KLRT")
        if not rough:
            frame.box(coping, a0 - over, a1 + over, height, height + cap, -thickness - over, over)
            continue
        # Uncoursed rubble crest: unequal breaks every 0.10-0.35 m, a smoothly wandering top, rough faces.
        stations = [a0 - over]
        while stations[-1] < a1 + over - 1e-3:
            stations.append(min(a1 + over, stations[-1] + rng.uniform(0.1, 0.35)))
        tops, fronts, backs = [], [], []
        level = 0.0
        for _ in stations:
            level = 0.6 * level + rng.uniform(-rough[1], rough[1])
            tops.append(height + cap + level - (rng.uniform(0.02, rough[1]) if rng.random() < 0.12 else 0.0))
            fronts.append(over * rng.uniform(0.0, 1.0))
            backs.append(-thickness - over * rng.uniform(0.0, 1.0))
        base = height - 0.05
        for k in range(len(stations) - 1):
            sa, sb = stations[k], stations[k + 1]
            coping.face([frame.p(sa, base, fronts[k]), frame.p(sb, base, fronts[k + 1]),
                         frame.p(sb, tops[k + 1], fronts[k + 1]), frame.p(sa, tops[k], fronts[k])], frame.nb)
            coping.face([frame.p(sb, base, backs[k + 1]), frame.p(sa, base, backs[k]),
                         frame.p(sa, tops[k], backs[k]), frame.p(sb, tops[k + 1], backs[k + 1])],
                        (-frame.nb[0], -frame.nb[1], 0.0))
            mid_k = (tops[k] + tops[k + 1]) / 2
            crown = mid_k + rng.uniform(0.0, rough[0])
            coping.face([frame.p(sa, tops[k], fronts[k]), frame.p(sb, tops[k + 1], fronts[k + 1]),
                         frame.p((sa + sb) / 2, crown, (fronts[k] + backs[k]) / 2)], (0.0, 0.0, 1.0))
            coping.face([frame.p(sb, tops[k + 1], backs[k + 1]), frame.p(sa, tops[k], backs[k]),
                         frame.p((sa + sb) / 2, crown, (fronts[k] + backs[k]) / 2)], (0.0, 0.0, 1.0))
            coping.face([frame.p(sa, tops[k], backs[k]), frame.p(sa, tops[k], fronts[k]),
                         frame.p((sa + sb) / 2, crown, (fronts[k] + backs[k]) / 2)], (0.0, 0.0, 1.0))
            coping.face([frame.p(sb, tops[k + 1], fronts[k + 1]), frame.p(sb, tops[k + 1], backs[k + 1]),
                         frame.p((sa + sb) / 2, crown, (fronts[k] + backs[k]) / 2)], (0.0, 0.0, 1.0))
        for s, f, b, t in ((stations[0], fronts[0], backs[0], tops[0]), (stations[-1], fronts[-1], backs[-1], tops[-1])):
            out = (-frame.tb[0], -frame.tb[1], 0.0) if s == stations[0] else frame.tb
            coping.face([frame.p(s, base, b), frame.p(s, base, f), frame.p(s, t, f), frame.p(s, t, b)], out)
    made = []
    for bucket in (body, coping):
        obj = bucket.build(collection)
        if obj is not None:
            obj["village_section"] = "architecture"
            obj["mural_site"] = site["id"]
            if bucket is body:
                obj["bandra_collision"] = True
            made.append(obj)
    return made


def build(collection, scene, registry=None):
    """Build every surveyed site. Mutates `scene` so later kits see re-massed host heights."""
    from L2_facades import Bucket, M

    registry = registry or load_registry()
    if not registry["sites"]:
        return []
    kit = _Kit()
    result = []
    for site in registry["sites"]:
        _remass_host(site, scene)
        for index, item in enumerate(site.get("context", [])):
            context = {"id": f"{site['id']}_context_{index}", "host": item, "host_tint": item.get("tint")}
            _remass_host(context, scene)
            _tint_host(context)
            for roof in item.get("roofs", []):
                _roof(roof, kit, item.get("tint"))
    for site in registry["sites"]:
        faces = resolve_faces(site, scene)
        result.extend(_host_wall(site, faces, collection))
        canvas = site["canvas"]
        bottom, top = canvas["bottom"], canvas["top"]
        material = M(f"mural_{site['id']}", (1.0, 1.0, 1.0), canvas.get("roughness", 0.93),
                     tex=canvas["texture"], normal=canvas.get("normal", "plaster_normal.png"),
                     normal_strength=canvas.get("normal_strength", 0.3))
        painting = Bucket(f"V1_Mural_{site['id']}", material)
        total = sum(face.painted_length for face in faces)
        extents = _miters(faces, PAINT_DEPTH)
        cursor = 0.0
        holes_by_face = [[] for _ in faces]
        for opening in site.get("openings", []):
            holes_by_face[opening.get("face", 0)].append(
                (opening["a0"], opening["a1"], opening["y0"], opening["y1"]))
        for index, face in enumerate(faces):
            frame = _frame(face)
            u_range = (cursor / total, (cursor + face.painted_length) / total)
            _paint(frame, painting, face, extents[index], bottom, top, u_range, holes_by_face[index])
            cursor += face.painted_length
        for opening in site.get("openings", []):
            frame = _frame(faces[opening.get("face", 0)])
            OPENINGS[opening["kind"]](frame, kit, opening["a0"], opening["a1"], opening["y0"], opening["y1"], opening)
        for fixture in site.get("fixtures", []):
            face = faces[fixture.get("face", 0)]
            _fixture(_frame(face), kit, fixture, lambda a, face=face: face.top_at(a, top))
        for roof in site.get("roofs", []):
            _roof(roof, kit, site.get("host_tint"))
        result.extend(_planters(site, faces, collection))
        obj = painting.build(collection)
        if obj is not None:
            obj["village_section"] = "architecture"
            obj["mural_site"] = site["id"]
            result.append(obj)
        _tint_host(site)
    for bucket in kit.values():
        obj = bucket.build(collection)
        if obj is not None:
            obj["village_section"] = "architecture"
            obj["mural_site"] = "fixtures"
            result.append(obj)
    return result
