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

    def __init__(self, start, finish, normal_sign, offset, span, label, profile=None):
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

    @property
    def painted_length(self):
        return self.span[1] - self.span[0]

    def point(self, a, d=0.0):
        return (self.origin[0] + self.tangent[0] * a + self.normal[0] * d,
                self.origin[1] + self.tangent[1] * a + self.normal[1] * d)

    def top_at(self, a, default):
        """Canvas top at along-position `a` (gable faces follow their roof profile)."""
        if not self.profile:
            return default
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
                              item.get("profile")))
    else:
        for index, item in enumerate(host["faces"]):
            offset = item.get("offset", WALL_HALF_THICKNESS)
            faces.append(Face(item["a"], item["b"], item.get("side", 1.0), offset, item.get("span"),
                              f"{site['id']} run {index}", item.get("profile")))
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
            masks.append((face, site["canvas"]["bottom"], site["canvas"]["top"]))
    return masks


def remassed_hosts(registry, scene):
    """(ring, eave) for every host whose surveyed eave replaces the greybox height estimate."""
    hosts = {}
    for site in registry["sites"]:
        remass = site["host"].get("remass")
        if remass and "way" in site["host"]:
            building = next(b for b in scene["buildings"] if b["way"] == site["host"]["way"])
            hosts[site["host"]["way"]] = (_ring(building), remass["eave"])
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
    leaf = kit.colour(spec.get("leaf", "#6a4a32"), "timber.jpg")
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
    frame.quad(kit["recess"], a0, a1, y0, y1, 0.004)
    if spec.get("film"):
        frame.quad(kit["film"], a0 - 0.02, a1 + 0.02, y0 - 0.02, y1 + 0.02, 0.07)
    elif spec.get("glass", True):
        frame.quad(kit["glass"], a0 + 0.03, a1 - 0.03, y0 + 0.03, y1 - 0.03, 0.012)
    trim = kit.colour(spec["frame"]) if spec.get("frame") else kit["trim"]
    frame.box(trim, a0 - 0.05, a1 + 0.05, y0 - 0.06, y0, 0.0, 0.09)
    frame.box(trim, a0 - 0.05, a1 + 0.05, y1, y1 + 0.05, 0.0, 0.05)
    for x0, x1 in ((a0 - 0.05, a0), (a1, a1 + 0.05)):
        frame.box(trim, x0, x1, y0, y1, 0.0, 0.05)
    bars = spec.get("grille", 0)
    if bars:
        for k in range(1, bars + 1):
            x = a0 + (a1 - a0) * k / (bars + 1)
            frame.box(kit["iron"], x - 0.011, x + 0.011, y0 + 0.02, y1 - 0.02, 0.020, 0.040)
        for y in (y0 + (y1 - y0) * 0.33, y0 + (y1 - y0) * 0.66):
            frame.box(kit["iron"], a0 + 0.02, a1 - 0.02, y - 0.011, y + 0.011, 0.040, 0.055)
    if spec.get("fanlight"):
        frame.box(trim, a0, a1, y1 - spec["fanlight"] - 0.03, y1 - spec["fanlight"], 0.0, 0.05)
    shutters = spec.get("shutters")
    if shutters:
        leaf = kit.colour(shutters.get("colour", "#d9d6cc"), "weathered_paint.jpg")
        width = (a1 - a0) / 2
        reach = width * math.sin(math.radians(shutters.get("open_deg", 95)))
        lean = width * math.cos(math.radians(shutters.get("open_deg", 95)))
        for hinge, sign in ((a0 - 0.05, -1), (a1 + 0.05, 1)):
            tip = hinge + sign * max(0.02, -lean)
            lo, hi = sorted((hinge, tip))
            frame.box(leaf, lo - 0.012, hi + 0.012, y0 + 0.02, y1 - (spec.get("fanlight") or 0) - 0.02, 0.05, 0.05 + reach)
            if shutters.get("louvres"):
                for level in range(1, 7):
                    y = y0 + (y1 - y0) * level / 7
                    frame.box(kit["recess"], lo - 0.016, hi + 0.016, y - 0.008, y + 0.008, 0.07, 0.03 + reach)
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
    side = kit.colour(spec.get("reveal", "#8d8a82"), "concrete.jpg")
    for x0, x1 in ((a0 - 0.12, a0), (a1, a1 + 0.12)):
        frame.box(side, x0, x1, y0, y1, 0.0, 0.06)


OPENINGS = {"door": _door, "window": _window, "gate": _gate, "shutter": _shutter, "recess": _recess}


def _fixture(frame, kit, spec, face_top):
    kind = spec["kind"]
    a = spec.get("a", 0.0)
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
        bucket = kit.colour(spec["colour"]) if spec.get("colour") else kit["trim"]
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
        bucket.face([frame.p(a0, y - drop, depth), frame.p(a1, y - drop, depth), frame.p(a1, y, 0.0), frame.p(a0, y, 0.0)],
                    (0.0, 0.0, -1.0))
        for x in (a0 + 0.1, a1 - 0.1):
            frame.box(kit["iron"], x - 0.02, x + 0.02, y - drop - 0.02, y, depth - 0.05, depth)
    else:
        raise ValueError(f"Unknown mural-site fixture {kind}")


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
            "film": Bucket("V1_MuralSite_film", M("mural_site_plastic_film", (0.80, 0.80, 0.76), 0.35)),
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


def _roof(spec, kit, scene_tint):
    """A tiled gable or lean-to roof over a surveyed rectangle, with barge boards and an optional tarp."""
    from L2_facades import Bucket, M
    import random

    corners = [tuple(p) for p in spec["corners"]]
    eave = spec["eave"]
    pitch = math.tan(math.radians(spec.get("pitch", 22.0)))
    over = spec.get("overhang", 0.45)
    a, b, c, d = corners
    ridge_dir = [(b[i] - a[i]) / math.dist(a, b) for i in (0, 1)]
    across_dir = [(d[i] - a[i]) / math.dist(a, d) for i in (0, 1)]
    length = math.dist(a, b)
    width = math.dist(a, d)
    kind = spec.get("kind", "gable")

    def P(s, t, h):
        x = a[0] + ridge_dir[0] * s + across_dir[0] * t
        z = a[1] + ridge_dir[1] * s + across_dir[1] * t
        return (x, -z, h)

    if kind == "gable":
        half = width / 2
        ridge = eave + half * pitch
        slopes = [((-over, -over, eave - over * pitch), (length + over, -over, eave - over * pitch),
                   (length + over, half, ridge), (-over, half, ridge)),
                  ((length + over, width + over, eave - over * pitch), (-over, width + over, eave - over * pitch),
                   (-over, half, ridge), (length + over, half, ridge))]
    else:
        ridge = eave + width * pitch
        slopes = [((-over, -over, ridge + over * pitch), (length + over, -over, ridge + over * pitch),
                   (length + over, width + over, eave - over * pitch), (-over, width + over, eave - over * pitch))]
    tiles = kit.get("roof_tiles")
    if tiles is None:
        tiles = kit["roof_tiles"] = Bucket("V1_MuralSite_roof_tiles", M("mural_site_roof_tiles", spec.get("tint", (0.55, 0.42, 0.36)),
                                                                         0.86, tex="clay_tile.jpg"), uv=2.2)
    thickness = 0.07
    only_tarp = spec.get("only_tarp", False)
    for quad in ([] if only_tarp else slopes):
        top = [P(s, t, h + thickness) for s, t, h in quad]
        under = [P(s, t, h) for s, t, h in quad]
        normal = (0.0, 0.0, 1.0)
        tiles.face(top, normal)
        kit["recess"].face(under[::-1], (0.0, 0.0, -1.0))
    barge = kit.colour(spec.get("barge", "#4a3426"), "timber.jpg")
    if kind == "gable" and not only_tarp:
        start_out = (-ridge_dir[0], ridge_dir[1], 0.0)
        end_out = (ridge_dir[0], -ridge_dir[1], 0.0)
        for s0, s1 in ((-over - 0.035, -over), (length + over, length + over + 0.035)):
            for t0, h0, t1, h1 in ((-over, eave - over * pitch, width / 2, ridge), (width / 2, ridge, width + over, eave - over * pitch)):
                barge.face([P(s0, t0, h0 - 0.18), P(s0, t1, h1 - 0.18), P(s0, t1, h1 + 0.1), P(s0, t0, h0 + 0.1)], start_out)
                barge.face([P(s1, t1, h1 - 0.18), P(s1, t0, h0 - 0.18), P(s1, t0, h0 + 0.1), P(s1, t1, h1 + 0.1)], end_out)
        gable_wall = kit.colour(spec.get("gable_colour", "#cfc6b2"), "plaster.jpg")
        for s, skip, out in ((0.0, "start", start_out), (length, "end", end_out)):
            if spec.get("painted_gable") == skip:
                continue
            gable_wall.face([P(s, 0.0, eave), P(s, width, eave), P(s, width / 2, ridge)], out)
    tarp = spec.get("tarp")
    if tarp:
        rng = random.Random(tarp.get("seed", 7))
        colour = tarp.get("colour", "#1f5cb8")
        sheet = kit.get("tarp")
        if sheet is None:
            rgb = tuple(int(colour.lstrip("#")[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
            sheet = kit["tarp"] = Bucket("V1_MuralSite_tarp", M("mural_site_tarp", rgb, 0.42), uv=1.0)
        s0, s1 = tarp["s"]
        side = tarp.get("side", 0)
        t_eave, t_ridge = (-over, width / 2) if side == 0 else (width + over, width / 2)
        rows, cols = 6, max(4, int((s1 - s0) / 0.7))
        grid = []
        for i in range(rows + 1):
            f = i / rows
            t = t_ridge + (t_eave - t_ridge) * f
            h = ridge + (eave - over * pitch - ridge) * f + thickness + 0.05
            grid.append([P(s0 + (s1 - s0) * j / cols, t, h + rng.uniform(-0.02, 0.09) * (0 < i < rows)) for j in range(cols + 1)])
        drop = tarp.get("drop", 0.5)
        skirt = []
        for j in range(cols + 1):
            x, y, h = grid[-1][j]
            skirt.append((x, y, h - drop * rng.uniform(0.55, 1.2)))
        grid.append(skirt)
        for i in range(len(grid) - 1):
            for j in range(cols):
                quad = [grid[i][j], grid[i][j + 1], grid[i + 1][j + 1], grid[i + 1][j]]
                sheet.face(quad, (0.0, 0.0, 1.0), [(j, i), (j + 1, i), (j + 1, i + 1), (j, i + 1)])
                sheet.face(quad[::-1], (0.0, 0.0, -1.0), [(j, i + 1), (j + 1, i + 1), (j + 1, i), (j, i)])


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
    for site in registry["sites"]:
        faces = resolve_faces(site, scene)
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
