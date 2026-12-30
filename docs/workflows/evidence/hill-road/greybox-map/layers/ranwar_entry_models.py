"""Shared street-facing door models for the inherited Ranwar entrance openings."""

import math


PAINT = {
    "walnut": (0.19, 0.105, 0.069),
    "teak": (0.34, 0.205, 0.122),
    "sage": (0.285, 0.353, 0.257),
    "blue": (0.168, 0.280, 0.367),
    "oxblood": (0.335, 0.137, 0.126),
    "cream": (0.595, 0.526, 0.407),
    "charcoal": (0.139, 0.156, 0.160),
    "green": (0.168, 0.277, 0.226),
    "grey": (0.347, 0.369, 0.356),
}
PALETTES = tuple(PAINT)
STYLES = ("panel", "fanlight", "louvre", "grille", "lobby", "steel", "civic")

# Reference-fitted finishes are kept outside the district's randomized palette.
BAZAR_PAINT = {
    "laxmi_timber": (0.163, 0.077, 0.053),
    "bandra_red": (0.38, 0.17, 0.15),
    "bandra_slats": (0.45, 0.205, 0.177),
    "stair_brown": (0.146, 0.103, 0.075),
    "variety_iron": (0.154, 0.146, 0.125),
}


def entry_buckets():
    """Share finishes and mesh buckets district-wide, independent of parcel count."""
    from L2_facades import Bucket, M

    finishes = {
        "reveal": ((0.058, 0.056, 0.051), 0.91, 0.0),
        "iron": ((0.126, 0.145, 0.146), 0.69, 0.34),
        "brass": ((0.415, 0.298, 0.161), 0.57, 0.58),
        "alloy": ((0.39, 0.418, 0.416), 0.53, 0.47),
        "glass": ((0.195, 0.267, 0.280), 0.30, 0.0),
        "frosted": ((0.301, 0.365, 0.364), 0.53, 0.0),
    }
    for name, tone in (PAINT | BAZAR_PAINT).items():
        finishes[name] = (tone, 0.79, 0.0)
        finishes[f"{name}_worn"] = (tuple(channel * 0.91 + 0.057 for channel in tone), 0.86, 0.0)
    return {
        name: Bucket(f"entry_{name}", M(f"entry_{name}", color, roughness, metal=metal))
        for name, (color, roughness, metal) in finishes.items()
    }


class _Entry:
    """Convert normalized leaf proportions to the existing surveyed opening frame."""

    def __init__(self, frame, width, bottom, top, palette, materials):
        self.frame = frame
        self.width = width
        self.bottom = bottom
        self.height = top - bottom
        self.palette = palette
        self.worn = f"{palette}_worn"
        self.materials = materials

    def height_at(self, fraction):
        return self.bottom + self.height * fraction

    def face(self, material, left, right, low, high, depth):
        self.frame.quad(self.materials[material], left * self.width, right * self.width,
                        self.height_at(low), self.height_at(high), depth)

    def box(self, material, left, right, low, high, back, front):
        self.frame.box(self.materials[material], left * self.width, right * self.width,
                       self.height_at(low), self.height_at(high), back, front)

    def polygon(self, material, outline, depth):
        points = [self.frame.p(x * self.width, self.height_at(y), depth) for x, y in outline]
        self.materials[material].face(points, self.frame.nb)

    def bevel(self, material, left, right, low, high, back, front):
        # Four real slopes catch light around the pressed or carved field.
        dx = min((right - left) * 0.20, 0.019 / self.width)
        dy = min((high - low) * 0.20, 0.019 / self.height)
        outside = ((left, low), (right, low), (right, high), (left, high))
        inside = ((left + dx, low + dy), (right - dx, low + dy),
                  (right - dx, high - dy), (left + dx, high - dy))
        for index in range(4):
            nxt = (index + 1) % 4
            corners = ((outside[index], back), (outside[nxt], back), (inside[nxt], front), (inside[index], front))
            points = [self.frame.p(x * self.width, self.height_at(y), depth) for (x, y), depth in corners]
            self.materials[material].face(points, self.frame.nb)
        self.polygon(material, inside, front)

    def pane(self, left, right, low, high, *, frosted=False, far=0.027):
        dx = min((right - left) * 0.17, 0.017 / self.width)
        dy = min((high - low) * 0.17, 0.017 / self.height)
        self.face("reveal", left, right, low, high, far - 0.004)
        self.face("frosted" if frosted else "glass", left + dx, right - dx, low + dy, high - dy, far)
        self.box(self.palette, left, left + dx, low, high, far, far + 0.011)
        self.box(self.palette, right - dx, right, low, high, far, far + 0.011)
        for edge in (low, high - dy):
            self.box(self.palette, left + dx, right - dx, edge, edge + dy, far, far + 0.011)

    def handle(self, center, metal, *, pull=False):
        x = min(0.046, 0.043 / self.width)
        y = min(0.057, 0.102 / self.height)
        level = 0.464
        self.box("iron", center - x / 2, center + x / 2, level - y, level + y, 0.033, 0.043)
        if pull:
            for end in (level - y * 0.8, level + y * 0.75):
                self.box(metal, center - x / 3, center + x / 3, end - y / 8, end + y / 8, 0.043, 0.058)
            self.box(metal, center - x / 5, center + x / 5, level - y * 0.91, level + y * 0.85, 0.054, 0.062)
        else:
            handedness = -1.0 if center > 0.5 else 1.0
            end = center + min(0.105, 0.111 / self.width) * handedness
            self.box(metal, center - x / 4, center + x / 4, level - y / 7, level + y / 7, 0.043, 0.060)
            self.box(metal, min(center, end), max(center, end), level - y / 9, level + y / 9, 0.054, 0.062)
        self.face("reveal", center - x / 9, center + x / 9, level - y * 0.58, level - y * 0.43, 0.044)


def _panels(door, left, right, bands):
    for low, high in bands:
        door.bevel(door.palette, left, right, low, high, 0.023, 0.035)


def _panel(door):
    for left, right in ((0.16, 0.436), (0.479, 0.755)):
        _panels(door, left, right, ((0.105, 0.312), (0.389, 0.637), (0.703, 0.880)))
    door.handle(0.865, "brass")


def _fanlight(door):
    _panels(door, 0.15, 0.80, ((0.110, 0.31), (0.38, 0.625)))
    center, spring = 0.50, 0.734
    horizontal = 0.335
    vertical = min(0.151, horizontal * door.width / door.height)
    arcs = ((horizontal, vertical), (horizontal - 0.018 / door.width, vertical - 0.018 / door.height))
    samples = [math.pi * index / 10 for index in range(11)]
    outer, inner = [
        [(center + width * math.cos(angle), spring + height * math.sin(angle)) for angle in samples]
        for width, height in arcs
    ]
    door.polygon("reveal", outer, 0.030)
    pane_center = (center, spring)
    for index, (first, second) in enumerate(zip(inner, inner[1:])):
        door.polygon("frosted" if index < 4 else "glass", (pane_center, first, second), 0.033)
    for index, (first, second) in enumerate(zip(outer, outer[1:])):
        door.polygon(door.palette, (first, second, inner[index + 1], inner[index]), 0.047)
    for index in (2, 4, 6, 8):
        tip = inner[index]
        door.polygon(door.palette, ((center - 0.009, spring), (center + 0.009, spring),
                                     (tip[0] + 0.009, tip[1]), (tip[0] - 0.009, tip[1])), 0.046)
    door.box(door.palette, center - horizontal, center + horizontal, spring - 0.014, spring + 0.005, 0.029, 0.050)
    door.handle(0.868, "brass")


def _louvre(door):
    _panels(door, 0.15, 0.80, ((0.113, 0.355),))
    left, right = 0.157, 0.798
    low, high = 0.50, 0.875
    door.face("reveal", left, right, low, high, 0.022)
    pitch = (high - low) / 9
    # Thin angled timber blades are confined to the ventilation opening.
    for index in range(9):
        start = low + index * pitch + 0.005
        stop = start + pitch * 0.70
        a, b = left + 0.022, right - 0.022
        corners = ((a, start, 0.044), (b, start, 0.044), (b, stop, 0.029), (a, stop, 0.029))
        points = [door.frame.p(x * door.width, door.height_at(y), depth) for x, y, depth in corners]
        door.materials[door.palette].face(points, door.frame.nb)
    for edge in (left, right - 0.022):
        door.box(door.palette, edge, edge + 0.022, low, high, 0.023, 0.048)
    for edge in (low, high - 0.015):
        door.box(door.palette, left + 0.022, right - 0.022, edge, edge + 0.015, 0.022, 0.048)
    door.handle(0.867, "brass")


def _grille(door):
    _panels(door, 0.15, 0.80, ((0.105, 0.357),))
    door.pane(0.153, 0.798, 0.460, 0.879, frosted=True)
    for index in range(5):
        x = 0.195 + index * 0.14
        door.box("iron", x - 0.009, x + 0.009, 0.481, 0.858, 0.036, 0.048)
    for level in (0.580, 0.743):
        door.box("iron", 0.177, 0.775, level, level + 0.008, 0.042, 0.052)
    door.handle(0.867, "alloy", pull=True)


def _lobby(door):
    door.box("iron", 0.047, 0.953, 0.053, 0.946, 0.027, 0.030)
    for lo, hi in ((0.078, 0.488), (0.513, 0.923)):
        door.pane(lo, hi, 0.267, 0.831, far=0.037)
        door.pane(lo, hi, 0.850, 0.925, frosted=True, far=0.035)
        door.bevel(door.palette, lo, hi, 0.079, 0.239, 0.031, 0.041)
        door.box("alloy", lo + 0.009, hi - 0.009, 0.388, 0.400, 0.038, 0.050)
    door.handle(0.451, "alloy", pull=True)
    door.handle(0.550, "alloy", pull=True)


def _steel(door):
    for low, high in ((0.123, 0.313), (0.347, 0.564), (0.601, 0.715)):
        door.bevel(door.palette, 0.145, 0.795, low, high, 0.023, 0.030)
    door.pane(0.182, 0.754, 0.755, 0.865, frosted=True)
    for index in (1, 2, 3):
        x = 0.182 + (0.754 - 0.182) * index / 4
        door.box("iron", x - 0.006, x + 0.006, 0.767, 0.851, 0.031, 0.043)
    door.handle(0.858, "alloy")


def _civic(door):
    for left, right in ((0.13, 0.468), (0.532, 0.87)):
        _panels(door, left, right, ((0.118, 0.339), (0.405, 0.782)))
        door.bevel(door.palette, left, right, 0.817, 0.908, 0.025, 0.041)
    door.box("reveal", 0.49, 0.51, 0.044, 0.942, 0.023, 0.028)
    door.handle(0.449, "brass", pull=True)
    door.handle(0.552, "brass", pull=True)


def _laxmi_timber(door):
    # The narrow entrance in the close-up sits in shadow between orange-red jambs.
    door.face("reveal", 0.075, 0.924, 0.063, 0.948, 0.022)
    for i in range(6):
        left = 0.097 + i * 0.134
        door.box(door.palette, left, left + 0.130, 0.069, 0.942, 0.023, 0.030)
    for y in (0.091, 0.775):
        door.box(door.palette, 0.098, 0.893, y, y + 0.032, 0.030, 0.036)
    door.handle(0.818, "iron")


def _bandra_service(door):
    # Preserve the service entrance within the closed red shutter frontage.
    door.face(door.palette, 0.086, 0.91, 0.057, 0.95, 0.023)
    # Continue the adjacent maroon shutter's horizontal pitch across the leaf.
    for index in range(30):
        low = (0.162 + index * 0.075 - door.bottom) / door.height
        ridge = low + .018 / door.height
        end = ridge + .009 / door.height
        if low < .057 or end > .95:
            continue
        points = ((0.095, low, .024), (0.906, low, .024),
                  (0.906, ridge, .037), (0.095, ridge, .037))
        back = tuple(door.frame.p(x * door.width, door.height_at(y), depth) for x, y, depth in points)
        door.materials["bandra_slats"].face(back, door.frame.nb)
        points = ((0.095, ridge, .037), (0.906, ridge, .037),
                  (0.906, end, .024), (0.095, end, .024))
        front = tuple(door.frame.p(x * door.width, door.height_at(y), depth) for x, y, depth in points)
        door.materials[door.palette].face(front, door.frame.nb)
    door.box("iron", 0.736, 0.869, 0.421, 0.512, 0.032, 0.040)
    door.handle(0.794, "alloy", pull=True)


def _bazar_stair_gate(door):
    door.face("reveal", 0.079, 0.924, 0.051, 0.951, 0.020)
    for level in (0.188, 0.629, 0.900):
        door.box(door.palette, 0.087, 0.913, level, level + 0.015, 0.023, 0.046)
    for i in range(12):
        center = 0.110 + 0.071 * i
        door.box(door.palette, center - 0.010, center + 0.010, 0.137, 0.918, 0.024, 0.050)
    door.box(door.palette, 0.089, 0.920, 0.063, 0.144, 0.023, 0.038)
    door.handle(0.824, "iron", pull=True)


def _variety_gate(door):
    door.face("reveal", 0.080, 0.920, 0.152, 0.936, 0.020)
    door.bevel(door.palette, 0.091, 0.902, 0.061, 0.152, 0.023, 0.034)
    for i in range(-4, 8):
        left, right = 0.093, 0.904
        left_y = 0.245 + i * 0.110
        rise_per_width = 0.43
        left = max(left, left + (0.161 - left_y) / rise_per_width)
        right = min(right, 0.093 + (0.911 - left_y) / rise_per_width)
        if right - left < 0.025:
            continue
        first_y = left_y + (left - 0.093) * rise_per_width
        last_y = left_y + (right - 0.093) * rise_per_width
        door.polygon(door.palette, ((left, first_y), (right, last_y),
                                    (right, last_y + 0.012), (left, first_y + 0.012)), 0.045)
    for level in (0.152, 0.500, 0.930):
        door.box(door.palette, 0.085, 0.914, level, level + 0.014, 0.027, 0.052)
    door.handle(0.860, "alloy", pull=True)


def _salon_glass(door):
    door.pane(0.084, 0.910, 0.223, 0.949, far=0.026)
    door.bevel(door.palette, 0.092, 0.906, 0.065, 0.211, 0.022, 0.036)
    door.box("alloy", 0.089, 0.908, 0.215, 0.231, 0.025, 0.043)
    door.handle(0.827, "alloy", pull=True)


def _weathered_edges(door, base):
    # A thin run of rubbed paint on the kick edge and asymmetric stile chips.
    phase = math.sin(door.frame.o[0] * 3.6 - door.frame.o[1] * 5.3) * 0.5 + 0.5
    left = 0.106 + 0.062 * phase
    end = 0.69 + phase * 0.13
    for index in range(6):
        step = (end - left) / 6
        x = left + step * index
        y = 0.037 + (0.004 if index % 3 == 1 else 0.0)
        door.polygon(door.worn, ((x, y), (x + step * 0.78, y + 0.001), (x + step * 0.56, y + 0.004)), base)
    for index in range(3):
        x = 0.043 + 0.007 * phase + 0.004 * index
        y = 0.095 + (0.043 + 0.015 * phase) * index
        door.polygon(door.worn, ((x, y), (x + 0.010, y + 0.009), (x + 0.004, y + 0.034)), base)


RECIPES = {
    "panel": _panel,
    "fanlight": _fanlight,
    "louvre": _louvre,
    "grille": _grille,
    "lobby": _lobby,
    "steel": _steel,
    "civic": _civic,
    "laxmi_timber": _laxmi_timber,
    "bandra_service": _bandra_service,
    "bazar_stair_gate": _bazar_stair_gate,
    "variety_gate": _variety_gate,
    "salon_glass": _salon_glass,
}


def build_entry(frame, width, bottom, top, style, palette, materials):
    """Dress an existing closed opening without adding a step or extending its footprint."""
    if width <= 0.25 or top - bottom <= 0.45:
        raise ValueError("The Ranwar door opening needs positive, human-sized dimensions.")
    if not isinstance(palette, str):
        palette = PALETTES[palette % len(PALETTES)]
    door = _Entry(frame, width, bottom, top, palette, materials)
    backing = 0.027 if style == "lobby" else 0.006
    face = 0.029 if style == "lobby" else 0.017
    door.face("reveal", 0.0, 1.0, 0.0, 1.0, backing)
    door.box(palette, 0.023, 0.977, 0.018, 0.983, backing, face)
    if style != "lobby":
        for edge in (0.029, 0.925):
            door.box(palette, edge, edge + 0.046, 0.023, 0.978, face, 0.033)
        for edge in (0.030, 0.953):
            door.box(palette, 0.075, 0.925, edge, edge + 0.019, face, 0.034)
        _weathered_edges(door, 0.0345)
    RECIPES[style](door)


def build_movable_leaf(width, height, style, palette):
    """Export the same modeled leaves in hinge-local along, up, outward coordinates."""
    from L2_facades import Frame

    buckets = entry_buckets()
    build_entry(Frame((0.0, 0.0), (1.0, 0.0), (0.0, 1.0)), width, 0.0, height, style, palette, buckets)
    return export_movable_sections(buckets.values())


def export_movable_sections(buckets):
    from mathutils import Vector
    from mathutils.geometry import normal as polygon_normal, tessellate_polygon

    sections = []
    for bucket in buckets:
        if not bucket.f:
            continue
        positions = [(x, y, -z) for x, z, y in bucket.v]
        normals = [None] * len(positions)
        indices = []
        for face in bucket.f:
            polygon = [Vector(positions[i]) for i in face]
            triangles = tessellate_polygon([polygon])
            if not triangles:
                raise ValueError(f"No triangles in movable entry material {bucket.name}.")
            normal = polygon_normal(polygon)
            for index in face:
                normals[index] = tuple(normal)
            for a, b, c in triangles:
                if (polygon[b] - polygon[a]).cross(polygon[c] - polygon[a]).dot(normal) < 0.0:
                    b, c = c, b
                indices.extend((face[a], face[b], face[c]))
        shader = bucket.mat.node_tree.nodes.get("Principled BSDF")
        sections.append({"material": bucket.mat.name, "color": list(shader.inputs["Base Color"].default_value),
                         "roughness": shader.inputs["Roughness"].default_value,
                         "metallic": shader.inputs["Metallic"].default_value,
                         "vertices": positions, "normals": normals,
                         "uvs": [(u, 1.0 - v) for u, v in bucket.l], "triangles": indices})
    return sections
