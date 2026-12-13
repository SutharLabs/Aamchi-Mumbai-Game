"""L4 life: population placeholders (parked and moving vehicles, pedestrians, cricketers, vendors) as spawn markers.

Ten low-poly shapes (hatchback, sedan, auto-rickshaw, BEST bus, scooter, motorbike, vendor cart, man, woman in a sari,
batsman) are built once each. Colour variants are copies of a shape whose UVs point at other cells of one generated
palette atlas (tex/gen_L4_palette.png), so every object is a single-material instance (one draw) and the glTF base
colour is image x constant. Two materials: matte (people, carts) and gloss (motor vehicles).

Placement is pure 2-D in game x/z. Every footprint is an oriented rectangle (taken from the shape's vertices below
1.3 m) tested against building footprints, boundary walls, landmark-kit prims near the ground, shrines, tree trunks and
lamps (>= 0.8 m), street-level review cameras (2.5 m) and every earlier placement, and it must sit on the right surface
(carriageway for vehicles, sidewalk/footway/open ground for people). Spawns also clear L3_* props (low bounding box
+ 0.3 m) and L2 entrances (C.near_access: 3 m for parked vehicles and carts, 0.5 m for people). The greybox is never
moved or edited.

Custom props on every object: npc_role (parked_car, rickshaw, bus, scooter, pedestrian, cricketer, vendor, and with
layers/site_st_peters.json hockey_player, basketball_player), spawn=True,
heading_deg (game yaw about +Y, Godot convention: 0 faces -Z, 90 faces -X), facing_xz, moving, variant, l4_group.
"""
import bisect, json, math, os
import bpy, bmesh
from mathutils import Matrix, Vector
import common as C

G = 8.0                                # spatial grid cell (m)
PEOPLE_ROLES = ("pedestrian", "cricketer", "hockey_player", "basketball_player")
GATES = {"st_peters_gate": (12.24, -410.34), "st_andrews_gate": (-54.84, 88.85)}
PITCH_C, PITCH_U = (292.24, -389.13), (-0.40168, -0.91578)

# ------------------------------------------------------------------ palette atlas (8 x 8 flat cells, sRGB)
PALETTE = [
    ("car_white", (0.90, 0.90, 0.88)), ("car_silver", (0.70, 0.71, 0.73)), ("car_grey", (0.40, 0.41, 0.43)), ("car_red", (0.62, 0.09, 0.08)),
    ("car_blue", (0.14, 0.25, 0.52)), ("glass", (0.07, 0.09, 0.11)), ("tyre", (0.04, 0.04, 0.04)), ("light_f", (0.96, 0.94, 0.82)),
    ("light_r", (0.72, 0.06, 0.05)), ("trim", (0.16, 0.16, 0.17)), ("auto_yellow", (0.95, 0.76, 0.10)), ("auto_black", (0.06, 0.06, 0.06)),
    ("best_red", (0.74, 0.10, 0.08)), ("cream", (0.90, 0.85, 0.70)), ("scoot_maroon", (0.45, 0.08, 0.12)), ("scoot_white", (0.86, 0.86, 0.84)),
    ("scoot_blue", (0.18, 0.32, 0.60)), ("bike_black", (0.09, 0.09, 0.10)), ("bike_red", (0.70, 0.12, 0.10)), ("seat", (0.10, 0.08, 0.07)),
    ("skin_1", (0.58, 0.40, 0.29)), ("skin_2", (0.47, 0.31, 0.21)), ("skin_3", (0.67, 0.48, 0.36)), ("skin_4", (0.37, 0.25, 0.17)),
    ("hair_black", (0.05, 0.045, 0.04)), ("hair_grey", (0.52, 0.51, 0.50)), ("shirt_white", (0.90, 0.90, 0.87)), ("shirt_sky", (0.47, 0.63, 0.80)),
    ("shirt_maroon", (0.50, 0.12, 0.16)), ("shirt_olive", (0.46, 0.45, 0.26)), ("shirt_yellow", (0.90, 0.80, 0.48)), ("shirt_navy", (0.13, 0.16, 0.32)),
    ("shirt_pink", (0.86, 0.52, 0.60)), ("shirt_green", (0.20, 0.50, 0.32)), ("pants_navy", (0.10, 0.12, 0.20)), ("pants_khaki", (0.60, 0.52, 0.38)),
    ("pants_black", (0.09, 0.09, 0.10)), ("pants_grey", (0.35, 0.35, 0.37)), ("pants_denim", (0.24, 0.31, 0.45)), ("sari_magenta", (0.74, 0.14, 0.44)),
    ("sari_saffron", (0.94, 0.55, 0.13)), ("sari_teal", (0.08, 0.48, 0.48)), ("sari_red", (0.74, 0.10, 0.12)), ("sari_green", (0.40, 0.68, 0.22)),
    ("sari_purple", (0.44, 0.20, 0.58)), ("sari_yellow", (0.94, 0.80, 0.22)), ("gold", (0.78, 0.62, 0.26)), ("shoes", (0.14, 0.10, 0.08)),
    ("wood", (0.50, 0.35, 0.20)), ("fruit_yellow", (0.95, 0.84, 0.20)), ("fruit_orange", (0.94, 0.50, 0.10)), ("veg_green", (0.28, 0.56, 0.20)),
    ("fruit_red", (0.72, 0.10, 0.10)), ("tarp_blue", (0.14, 0.34, 0.70)), ("tarp_orange", (0.90, 0.45, 0.12)), ("whites", (0.95, 0.94, 0.90)),
    ("bat", (0.80, 0.66, 0.42)), ("chrome", (0.62, 0.63, 0.65)), ("led", (0.98, 0.62, 0.10)), ("sari_pink", (0.92, 0.45, 0.62)),
]
CELL = {n: i for i, (n, _) in enumerate(PALETTE)}
PN = 8

def _palette(np, size, rng):
    a = np.zeros((size, size, 3), np.float32); c = size // PN
    for i, (_, rgb) in enumerate(PALETTE):
        r, k = divmod(i, PN); a[r * c:(r + 1) * c, k * c:(k + 1) * c] = rgb
    return a

def cell_uv(name):
    r, k = divmod(CELL[name], PN); return ((k + 0.5) / PN, 1 - (r + 0.5) / PN)

# ------------------------------------------------------------------ mesh builder
class MB:
    """Low-poly part builder; every face gets the UV of its part's palette cell (var maps part -> palette name)."""
    def __init__(self, bm, var):
        self.bm, self.var = bm, var; self.uv = bm.loops.layers.uv.new("UVMap")

    def paint(self, faces, part):
        u, v = cell_uv(self.var.get(part, part))
        for f in faces:
            for l in f.loops: l[self.uv].uv = (u, v)

    def box(self, x0, x1, y0, y1, z0, z1, part, t=None):
        """Box from (x0..x1, y0..y1, z0..z1); t = (x0, x1, y0, y1) of the top face for tapers. part: name or
        {"*": default, "top"|"bottom"|"px"|"nx"|"py"|"ny": name}."""
        tx0, tx1, ty0, ty1 = t or (x0, x1, y0, y1); bm = self.bm
        b = [bm.verts.new(p) for p in ((x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0))]
        u = [bm.verts.new(p) for p in ((tx0, ty0, z1), (tx1, ty0, z1), (tx1, ty1, z1), (tx0, ty1, z1))]
        quads = {"bottom": (b[0], b[3], b[2], b[1]), "top": (u[0], u[1], u[2], u[3]), "ny": (b[0], b[1], u[1], u[0]),
                 "px": (b[1], b[2], u[2], u[1]), "py": (b[2], b[3], u[3], u[2]), "nx": (b[3], b[0], u[0], u[3])}
        for k, q in quads.items():
            f = bm.faces.new(q)
            self.paint([f], part if isinstance(part, str) else part.get(k, part["*"]))

    def _faces(self, verts):
        return {f for v in verts for f in v.link_faces}

    def cyl_y(self, x, y, z, r, width, part, seg=8):
        res = bmesh.ops.create_cone(self.bm, cap_ends=True, segments=seg, radius1=r, radius2=r, depth=width,
                                    matrix=Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.pi / 2, 4, "X"))
        self.paint(self._faces(res["verts"]), part)

    def cone_z(self, x, y, z0, z1, r0, r1, part, seg=8):
        res = bmesh.ops.create_cone(self.bm, cap_ends=True, segments=seg, radius1=r0, radius2=r1, depth=z1 - z0,
                                    matrix=Matrix.Translation((x, y, (z0 + z1) / 2)))
        self.paint(self._faces(res["verts"]), part)

    def ellipsoid(self, c, s, part, u=8, v=6, cut_below=None):
        res = bmesh.ops.create_uvsphere(self.bm, u_segments=u, v_segments=v, radius=1.0,
                                        matrix=Matrix.Translation(c) @ Matrix.Diagonal((s[0], s[1], s[2], 1)))
        vs = res["verts"]
        if cut_below is not None:
            bmesh.ops.delete(self.bm, geom=[q for q in vs if q.co.z < cut_below], context="VERTS"); vs = [q for q in vs if q.is_valid]
        self.paint(self._faces(vs), part)

# ------------------------------------------------------------------ shapes (local: +X forward, +Y left, Z up, origin on the ground)
def car(mb, L, W, Hb, H, cb, ct):
    hl, hw = L / 2, W / 2
    mb.box(-hl, hl, -hw, hw, 0.30, Hb, "paint", t=(-hl + 0.06, hl - 0.14, -hw + 0.04, hw - 0.04))
    mb.box(cb[0], cb[1], -hw + 0.06, hw - 0.06, Hb, H, {"*": "glass", "top": "paint"}, t=(ct[0], ct[1], -hw + 0.2, hw - 0.2))
    for sx in (hl - 0.74, -hl + 0.70):
        for sy in (1, -1): mb.cyl_y(sx, sy * (hw - 0.10), 0.31, 0.31, 0.22, "tyre")
    for sy in (1, -1):
        yc = sy * (hw - 0.36)
        mb.box(hl - 0.04, hl + 0.01, yc - 0.15, yc + 0.15, Hb - 0.20, Hb - 0.08, "light_f")
        mb.box(-hl - 0.01, -hl + 0.04, yc - 0.13, yc + 0.13, Hb - 0.18, Hb - 0.06, "light_r")
    mb.box(hl - 0.03, hl + 0.04, -hw + 0.06, hw - 0.06, 0.30, 0.44, "trim")
    mb.box(-hl - 0.04, -hl + 0.03, -hw + 0.06, hw - 0.06, 0.30, 0.44, "trim")

def hatch(mb): car(mb, 3.75, 1.66, 0.80, 1.52, (-1.80, 0.55), (-1.62, -0.15))
def sedan(mb): car(mb, 4.40, 1.72, 0.78, 1.45, (-1.45, 0.95), (-1.00, 0.25))

def rickshaw(mb):     # Mumbai auto: yellow lower body, black canopy (sv01)
    mb.box(-1.05, 0.70, -0.62, 0.62, 0.28, 0.80, "auto_yellow", t=(-1.05, 0.70, -0.64, 0.64))
    mb.box(0.70, 1.25, -0.32, 0.32, 0.30, 1.05, "auto_yellow", t=(0.70, 0.95, -0.42, 0.42))
    mb.box(1.10, 1.19, -0.07, 0.07, 0.56, 0.66, "light_f")
    mb.box(0.84, 0.90, -0.58, 0.58, 1.02, 1.45, "glass")
    mb.box(-1.12, 0.95, -0.66, 0.66, 1.45, 1.74, "auto_black", t=(-1.04, 0.86, -0.60, 0.60))
    mb.box(-1.12, -1.02, -0.62, 0.62, 0.80, 1.45, "auto_black")
    for sy in (1, -1): mb.box(0.80, 0.85, sy * 0.60 - 0.025, sy * 0.60 + 0.025, 0.80, 1.45, "trim")
    mb.box(-1.00, -0.45, -0.58, 0.58, 0.80, 1.05, "seat"); mb.box(0.20, 0.55, -0.20, 0.20, 0.80, 1.00, "seat")
    # body drawn 2.37 x 1.74 m; stretch to Bajaj RE proportions (~2.65 L x 1.80 H, width kept 1.32), wheels stay round
    kx, kz, xc = 2.65 / 2.37, 1.80 / 1.74, 0.065
    for v in mb.bm.verts: v.co.x = (v.co.x - xc) * kx; v.co.z *= kz
    mb.cyl_y((1.02 - xc) * kx, 0.0, 0.23, 0.23, 0.12, "tyre")
    for sy in (1, -1): mb.cyl_y((-0.72 - xc) * kx, sy * 0.57, 0.23, 0.23, 0.14, "tyre")

def bus(mb):          # BEST single-decker, doors on the left
    hl, hw = 5.5, 1.275
    mb.box(-hl, hl, -hw, hw, 0.38, 3.05, {"*": "best_red", "top": "cream"}, t=(-hl + 0.05, hl - 0.05, -hw + 0.05, hw - 0.05))
    for sy in (1, -1):
        y0, y1 = (hw - 0.01, hw + 0.02) if sy > 0 else (-hw - 0.02, -hw + 0.01)
        mb.box(-4.9, 3.5, y0, y1, 1.55, 2.45, "glass"); mb.box(-hl + 0.05, hl - 0.05, y0, y1, 1.36, 1.48, "cream")
        mb.cyl_y(3.7, sy * 1.14, 0.50, 0.50, 0.28, "tyre"); mb.cyl_y(-3.2, sy * 1.14, 0.50, 0.50, 0.28, "tyre")
        mb.box(hl - 0.01, hl + 0.03, sy * 0.85 - 0.16, sy * 0.85 + 0.16, 0.65, 0.80, "light_f")
        mb.box(-hl - 0.03, -hl + 0.01, sy * 0.95 - 0.12, sy * 0.95 + 0.12, 0.70, 0.90, "light_r")
    mb.box(3.75, 4.75, hw - 0.01, hw + 0.03, 0.45, 2.45, "glass")
    mb.box(hl - 0.01, hl + 0.02, -1.15, 1.15, 1.25, 2.60, "glass"); mb.box(hl - 0.01, hl + 0.03, -0.9, 0.9, 2.66, 2.92, "led")
    mb.box(-hl - 0.02, -hl + 0.01, -1.0, 1.0, 1.70, 2.50, "glass")

def scooter(mb):
    mb.cyl_y(0.62, 0, 0.24, 0.24, 0.10, "tyre"); mb.cyl_y(-0.60, 0, 0.24, 0.24, 0.12, "tyre")
    mb.box(-0.85, -0.05, -0.20, 0.20, 0.30, 0.72, "paint", t=(-0.80, -0.15, -0.17, 0.17))
    mb.box(-0.80, -0.12, -0.15, 0.15, 0.72, 0.82, "seat")
    mb.box(-0.10, 0.42, -0.16, 0.16, 0.26, 0.36, "trim")
    mb.box(0.40, 0.58, -0.22, 0.22, 0.28, 1.00, "paint", t=(0.42, 0.56, -0.18, 0.18))
    mb.box(0.48, 0.56, -0.34, 0.34, 1.00, 1.06, "trim"); mb.box(0.56, 0.61, -0.06, 0.06, 0.90, 0.99, "light_f")
    mb.box(0.50, 0.76, -0.07, 0.07, 0.40, 0.48, "paint")

def motorbike(mb):
    mb.cyl_y(0.68, 0, 0.30, 0.30, 0.10, "tyre"); mb.cyl_y(-0.68, 0, 0.30, 0.30, 0.12, "tyre")
    mb.box(-0.25, 0.30, -0.16, 0.16, 0.25, 0.58, "trim")
    mb.box(0.00, 0.45, -0.16, 0.16, 0.62, 0.86, "paint", t=(0.05, 0.40, -0.13, 0.13))
    mb.box(-0.65, 0.02, -0.14, 0.14, 0.70, 0.82, "seat")
    mb.box(-0.95, -0.60, -0.09, 0.09, 0.55, 0.66, "paint")
    mb.box(0.62, 0.70, -0.05, 0.05, 0.30, 0.95, "chrome", t=(0.48, 0.56, -0.05, 0.05))
    mb.box(0.45, 0.52, -0.38, 0.38, 0.98, 1.04, "trim"); mb.box(0.58, 0.66, -0.08, 0.08, 0.82, 0.95, "light_f")
    mb.box(-0.60, 0.10, -0.22, -0.16, 0.25, 0.33, "chrome")

def cart(mb):         # hand cart with produce heaps and a parasol; handles at -X
    mb.box(-0.95, 0.95, -0.50, 0.50, 0.72, 0.82, "wood")
    for sy in (1, -1):
        mb.cyl_y(0.10, sy * 0.56, 0.36, 0.36, 0.06, "tyre", seg=10)
        mb.box(0.80, 0.88, sy * 0.41 - 0.04, sy * 0.41 + 0.04, 0.0, 0.72, "wood")
        mb.box(-1.45, -0.95, sy * 0.43 - 0.03, sy * 0.43 + 0.03, 0.76, 0.82, "wood")
    for i, (a, b) in enumerate(((-0.85, -0.30), (-0.25, 0.30), (0.35, 0.90))):
        mb.box(a, b, -0.44, 0.44, 0.82, 1.02, "goods%d" % (i + 1), t=(a + 0.06, b - 0.06, -0.34, 0.34))
    mb.box(-0.02, 0.02, -0.02, 0.02, 1.02, 2.20, "trim")
    mb.cone_z(0, 0, 2.15, 2.50, 1.0, 0.05, "tarp")

def _head(mb, z, r, bun=False):
    mb.box(-0.04, 0.04, -0.04, 0.04, z - 0.17, z - 0.08, "skin")
    mb.ellipsoid((0.01, 0, z), (r, r * 0.95, r * 1.15), "skin")
    mb.ellipsoid((-0.012, 0, z + 0.022), (r * 1.07, r * 1.04, r * 1.08), "hair", cut_below=z - 0.01)
    if bun: mb.ellipsoid((-r - 0.03, 0, z - 0.02), (0.06, 0.06, 0.06), "hair", u=6, v=4)

def _arms(mb, sleeve_z, hand_z, top_z, half):
    for sy in (1, -1):
        y0, y1 = sorted((sy * half, sy * (half + 0.08)))
        mb.box(-0.045, 0.045, y0, y1, sleeve_z, top_z, "shirt"); mb.box(-0.04, 0.04, y0, y1, hand_z, sleeve_z, "skin")

def man(mb, bat=False):
    for sy in (1, -1):
        y0, y1 = sorted((sy * 0.03, sy * 0.15))
        mb.box(-0.06, 0.16, y0, y1, 0.0, 0.07, "shoes"); mb.box(-0.08, 0.08, y0, y1, 0.07, 0.88, "pants", t=(-0.085, 0.085, *sorted((sy * 0.015, sy * 0.165))))
    mb.box(-0.10, 0.10, -0.17, 0.17, 0.84, 0.96, "pants")
    mb.box(-0.11, 0.11, -0.17, 0.17, 0.96, 1.43, "shirt", t=(-0.10, 0.10, -0.21, 0.21))
    _arms(mb, 1.14, 0.80, 1.41, 0.21)
    _head(mb, 1.60, 0.105)
    if bat: mb.box(0.10, 0.16, -0.31, -0.23, 0.10, 0.88, "bat", t=(0.03, 0.09, -0.31, -0.23))

def batsman(mb): man(mb, bat=True)

def woman(mb):        # sari: long skirt, pallu across the torso, blouse sleeves, hair bun
    for sy in (1, -1):
        y0, y1 = sorted((sy * 0.03, sy * 0.13)); mb.box(0.0, 0.16, y0, y1, 0.0, 0.05, "skin")
    mb.cone_z(0, 0, 0.03, 0.96, 0.25, 0.17, "sari", seg=10)
    mb.box(-0.10, 0.10, -0.16, 0.16, 0.94, 1.37, "sari", t=(-0.095, 0.095, -0.19, 0.19))
    mb.box(0.10, 0.125, -0.17, 0.03, 0.95, 1.37, "pallu", t=(0.095, 0.12, 0.05, 0.21))
    _arms(mb, 1.24, 0.82, 1.36, 0.19)
    _head(mb, 1.53, 0.10, bun=True)

SHAPES = {"hatch": hatch, "sedan": sedan, "rickshaw": rickshaw, "bus": bus, "scooter": scooter, "motorbike": motorbike,
          "cart": cart, "man": man, "woman": woman, "batsman": batsman}

CAR_COLOURS = [("white", 0.35), ("silver", 0.25), ("grey", 0.18), ("red", 0.10), ("blue", 0.12)]
MEN = [("a", "shirt_white", "pants_navy", "skin_1", "hair_black"), ("b", "shirt_sky", "pants_khaki", "skin_2", "hair_black"),
       ("c", "shirt_maroon", "pants_black", "skin_3", "hair_black"), ("d", "shirt_olive", "pants_grey", "skin_4", "hair_black"),
       ("e", "shirt_yellow", "pants_denim", "skin_1", "hair_grey"), ("f", "shirt_navy", "pants_khaki", "skin_2", "hair_black"),
       ("g", "shirt_pink", "pants_denim", "skin_3", "hair_black"), ("h", "shirt_green", "pants_black", "skin_1", "hair_grey")]
WHITES = [("w1", "whites", "whites", "skin_2", "hair_black"), ("w2", "whites", "whites", "skin_3", "hair_black")]
WOMEN = [("a", "sari_magenta", "gold", "skin_1", "hair_black"), ("b", "sari_saffron", "sari_red", "skin_2", "hair_black"),
         ("c", "sari_teal", "gold", "skin_3", "hair_black"), ("d", "sari_red", "gold", "skin_4", "hair_grey"),
         ("e", "sari_green", "sari_yellow", "skin_1", "hair_black"), ("f", "sari_purple", "gold", "skin_2", "hair_black"),
         ("g", "sari_pink", "sari_magenta", "skin_3", "hair_black")]

def variants():
    """name -> (shape, part->palette map, material key)."""
    v = {}
    for k in ("hatch", "sedan"):
        for c, _ in CAR_COLOURS: v["%s_%s" % (k, c)] = (k, {"paint": "car_" + c}, "gloss")
    v["rickshaw"] = ("rickshaw", {}, "gloss"); v["bus"] = ("bus", {}, "gloss")
    for c in ("scoot_maroon", "scoot_white", "scoot_blue"): v["scooter_" + c[6:]] = ("scooter", {"paint": c}, "gloss")
    for c in ("bike_black", "bike_red"): v["motorbike_" + c[5:]] = ("motorbike", {"paint": c}, "gloss")
    v["cart_fruit"] = ("cart", {"goods1": "fruit_yellow", "goods2": "fruit_orange", "goods3": "fruit_red", "tarp": "tarp_blue"}, "matte")
    v["cart_veg"] = ("cart", {"goods1": "veg_green", "goods2": "fruit_red", "goods3": "veg_green", "tarp": "tarp_orange"}, "matte")
    for n, sh, pa, sk, ha in MEN + WHITES: v["man_" + n] = ("man", {"shirt": sh, "pants": pa, "skin": sk, "hair": ha}, "matte")
    for n, sh, pa, sk, ha in (WHITES[0], MEN[1]): v["batsman_" + n] = ("batsman", {"shirt": sh, "pants": pa, "skin": sk, "hair": ha}, "matte")
    for n, sa, pl, sk, ha in WOMEN: v["woman_" + n] = ("woman", {"sari": sa, "pallu": pl, "shirt": "gold" if pl != "gold" else sa, "skin": sk, "hair": ha}, "matte")
    return v

# ------------------------------------------------------------------ 2-D geometry (game x/z)
def cells(b):
    for i in range(int(math.floor(b[0] / G)), int(math.floor(b[2] / G)) + 1):
        for j in range(int(math.floor(b[1] / G)), int(math.floor(b[3] / G)) + 1): yield (i, j)

def bbox(pts, pad=0.0):
    xs = [p[0] for p in pts]; zs = [p[1] for p in pts]; return (min(xs) - pad, min(zs) - pad, max(xs) + pad, max(zs) + pad)

class Grid:
    def __init__(self): self.d, self.items = {}, []
    def add(self, b, item):
        self.items.append((b, item)); k = len(self.items) - 1
        for c in cells(b): self.d.setdefault(c, []).append(k)
        return k
    def query(self, b):
        out = set()
        for c in cells(b): out.update(self.d.get(c, ()))
        return [self.items[k] for k in sorted(out) if not (self.items[k][0][0] > b[2] or self.items[k][0][2] < b[0] or self.items[k][0][1] > b[3] or self.items[k][0][3] < b[1])]

def in_tri(p, t):
    (ax, az), (bx, bz), (cx, cz) = t; x, z = p
    d1 = (x - bx) * (az - bz) - (ax - bx) * (z - bz); d2 = (x - cx) * (bz - cz) - (bx - cx) * (z - cz); d3 = (x - ax) * (cz - az) - (cx - ax) * (z - az)
    return not ((d1 < 0 or d2 < 0 or d3 < 0) and (d1 > 0 or d2 > 0 or d3 > 0))

def seg_x(a, b, c, d):
    def o(p, q, r): return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    d1, d2, d3, d4 = o(c, d, a), o(c, d, b), o(a, b, c), o(a, b, d)
    return ((d1 > 0) != (d2 > 0)) and ((d3 > 0) != (d4 > 0))

def seg_dist(p, a, b):
    dx, dz = b[0] - a[0], b[1] - a[1]; L2 = dx * dx + dz * dz
    t = 0.0 if L2 < 1e-12 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dz) / L2))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dz)

def poly_hit(A, B):
    for a, b in zip(A, A[1:] + A[:1]):
        for c, d in zip(B, B[1:] + B[:1]):
            if seg_x(a, b, c, d): return True
    return C.inside(A[0], B) or C.inside(B[0], A)

def circ_hit(c, r, P):
    return C.inside(c, P) or min(seg_dist(c, a, b) for a, b in zip(P, P[1:] + P[:1])) < r

def rect_pts(cx, cz, f, fp, s=1.0, grow=0.0):
    """Footprint corners: fp = (x0, x1, y0, y1) in shape-local metres (+X forward, +Y left)."""
    fx, fz = f; lx, lz = fz, -fx
    x0, x1, y0, y1 = fp
    return [(cx + fx * (a * s) + lx * (b * s), cz + fz * (a * s) + lz * (b * s))
            for a, b in ((x0 - grow, y0 - grow), (x1 + grow, y0 - grow), (x1 + grow, y1 + grow), (x0 - grow, y1 + grow))]

def frame4(p):
    (cx, cz), (ux, uz) = p["c"], p["u"]; vx, vz = -uz, ux; hw, hd = p["w"] / 2, p["d"] / 2
    return [(cx + ux * su * hw + vx * sv * hd, cz + uz * su * hw + vz * sv * hd) for su, sv in ((-1, -1), (1, -1), (1, 1), (-1, 1))]

def thick_seg(a, b, t):
    dx, dz = b[0] - a[0], b[1] - a[1]; L = math.hypot(dx, dz)
    if L < 1e-3: return [(a[0] - t, a[1] - t), (a[0] + t, a[1] - t), (a[0] + t, a[1] + t), (a[0] - t, a[1] + t)]
    nx, nz = -dz / L * t, dx / L * t
    return [(a[0] + nx, a[1] + nz), (b[0] + nx, b[1] + nz), (b[0] - nx, b[1] - nz), (a[0] - nx, a[1] - nz)]

class Line:
    def __init__(self, i, l):
        self.i, self.name, self.hw, self.w, self.P = i, l["name"] or "", l["hw"], float(l["w"]), l["xz"]
        self.cum = [0.0]
        for a, b in zip(self.P, self.P[1:]): self.cum.append(self.cum[-1] + math.dist(a, b))
        self.L = self.cum[-1]
    def at(self, s):
        k = max(0, min(len(self.P) - 2, bisect.bisect_right(self.cum, s) - 1))
        a, b = self.P[k], self.P[k + 1]; L = max(1e-9, self.cum[k + 1] - self.cum[k]); t = (s - self.cum[k]) / L
        return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t), ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
    def project(self, p):
        best = (1e18, 0.0)
        for k, (a, b) in enumerate(zip(self.P, self.P[1:])):
            dx, dz = b[0] - a[0], b[1] - a[1]; L2 = dx * dx + dz * dz
            if L2 < 1e-12: continue
            t = max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dz) / L2)); d = math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dz)
            if d < best[0]: best = (d, self.cum[k] + t * math.sqrt(L2))
        return best

def left(f): return (f[1], -f[0])

# ------------------------------------------------------------------ world model
class World:
    def __init__(self, cam_pts):
        S, K = C.S, C.K
        self.lines = [Line(i, l) for i, l in enumerate(S["road_lines"])]
        self.segs = Grid()
        for ln in self.lines:
            for a, b in zip(ln.P, ln.P[1:]): self.segs.add(bbox([a, b]), (ln.i, a, b))
        self.surf = {}
        for k in ("carriageway", "sidewalk", "footway"): self.surf[k] = self._tris(S["roads"][k])
        gr = next(o for o in S["opens"] if o["name"] == "General Arun Kumar Vaidya Playground")
        self.surf["playground"] = self._tris(gr["tris"])
        self.walk_tris = [(t, k) for k in ("sidewalk", "footway") for t in S["roads"][k]]
        self.obst = Grid(); self.build_polys = []
        for b in S["buildings"]:
            fp = [tuple(c) for c in b["fp"]]; self.obst.add(bbox(fp), ("poly", fp, "building")); self.build_polys.append(fp)
        for a, b, h in S["walls"]:
            P = thick_seg(a, b, 0.11); self.obst.add(bbox(P), ("poly", P, "wall"))
        for e in S["landmark_extras"]:
            if any(e["name"].startswith(d) for d in K["drop_extras"]): continue
            r = e["size"] / 2 * 1.45; self.obst.add(bbox([e["xz"]], r), ("circ", tuple(e["xz"]), r, "landmark"))
        for s_ in S["shrines"]:
            x, z = s_["xz"]; hx, hz = (0.7, 0.7) if s_["kind"] == "cross" else (1.0, 0.8)
            P = [(x - hx, z - hz), (x + hx, z - hz), (x + hx, z + hz), (x - hx, z + hz)]; self.obst.add(bbox(P), ("poly", P, "shrine"))
        self.trees = [(tuple(t["xz"]), 0.8) for t in S["trees"]] + [(tuple(l["xz"]), 0.8) for l in S["lights"]]
        for t in K["trees"]:
            self.trees.append((tuple(t["xz"]), t["crown_r"] if t["kind"] == "bush" else 0.8))
        for c, r in self.trees: self.obst.add(bbox([c], r), ("circ", c, r, "tree_or_lamp"))
        for c in cam_pts: self.obst.add(bbox([c], 2.5), ("circ", c, 2.5, "camera"))
        self.floors = []
        for g in K["groups"]:
            for p in g["prims"]:
                P = None
                if p["p"] == "box" and p["y0"] < 1.8: P = frame4(p)
                elif p["p"] == "poly":
                    ring = [tuple(q) for q in p["ring"]]
                    if p["y1"] <= 0.1: self.floors.append((ring, p["y1"])); continue
                    P = ring
                elif p["p"] == "cyl" and p["y0"] < 1.8:
                    r = max(p["r0"], p["r1"]); self.obst.add(bbox([p["c"]], r), ("circ", tuple(p["c"]), r, "kit")); continue
                elif p["p"] in ("beam", "cylax") and min(p["a"][1], p["b"][1]) < 1.8:
                    P = thick_seg((p["a"][0], p["a"][2]), (p["b"][0], p["b"][2]), p.get("t", 2 * p.get("r", 0.05)) / 2)
                if P:
                    if p["p"] == "box" and p["y1"] <= 0.1: self.floors.append((P, p["y1"])); continue
                    self.obst.add(bbox(P), ("poly", P, "kit"))
        self.placed = Grid(); self.rej = {}
        self.acc = Grid(); self.acc_n = 0; self.acc_wmax = 0.0      # L2 entrances/gates: door point + 2 m and 4 m apron points
        for a in C.access_points():
            h = math.radians(a["heading_deg"]); nx, nz = -math.sin(h), -math.cos(h); self.acc_n += 1
            self.acc_wmax = max(self.acc_wmax, a["width"])
            for d in (0.0, 2.0, 4.0):
                q = (a["x"] + nx * d, a["z"] + nz * d); self.acc.add((q[0], q[1], q[0], q[1]), (q, a["width"] / 2))
        self.l3 = Grid(); self.l3_raw = []; self.views = {}
        cr = [s_["xz"] for s_ in S["shrines"] if s_["kind"] == "cross"] or [[0.0, 0.0]]
        self.core = (sum(c[0] for c in cr) / len(cr), sum(c[1] for c in cr) / len(cr))   # Ranwar core, as build_greybox

    def add_l3(self, rects, pad=0.3):
        """L3 props/vegetation as oriented rects (game x/z) from their vertices below 1.8 m, grown by pad."""
        for P in rects:
            self.l3_raw.append(P)
            (a, b, c, d) = P; e1, e2 = (b[0] - a[0], b[1] - a[1]), (d[0] - a[0], d[1] - a[1])
            l1, l2 = math.hypot(*e1) or 1.0, math.hypot(*e2) or 1.0
            u = (e1[0] / l1 * pad, e1[1] / l1 * pad); v = (e2[0] / l2 * pad, e2[1] / l2 * pad)
            G_ = [(a[0] - u[0] - v[0], a[1] - u[1] - v[1]), (b[0] + u[0] - v[0], b[1] + u[1] - v[1]),
                  (c[0] + u[0] + v[0], c[1] + u[1] + v[1]), (d[0] - u[0] + v[0], d[1] - u[1] + v[1])]
            self.l3.add(bbox(G_), G_)

    def near_access(self, p, clear):
        """Same test as C.near_access(x, z, clear), on a spatial grid of the apron points."""
        R = clear + self.acc_wmax / 2
        return any(math.dist(p, q) < clear + hw for _, (q, hw) in self.acc.query((p[0] - R, p[1] - R, p[0] + R, p[1] + R)))

    def hits_l3(self, P):
        return any(poly_hit(P, Q) for _, Q in self.l3.query(bbox(P)))

    def _tris(self, tris):
        g = Grid()
        for t in tris: g.add(bbox(t), [tuple(c) for c in t])
        return g

    def on(self, k, p):
        return any(in_tri(p, t) for _, t in self.surf[k].query((p[0], p[1], p[0], p[1])))

    def height(self, p):
        if self.on("sidewalk", p): return 0.15
        for P, y in self.floors:
            if C.inside(p, P): return y
        if self.on("footway", p): return 0.05
        if self.on("carriageway", p): return 0.04
        return 0.03

    def other_line_dist(self, p, li, R, same_name_ok=False):
        nm = self.lines[li].name; best = 1e9
        for _, (j, a, b) in self.segs.query((p[0] - R, p[1] - R, p[0] + R, p[1] + R)):
            if j == li or (same_name_ok and nm and self.lines[j].name == nm): continue
            best = min(best, seg_dist(p, a, b))
        return best

    def nearest_tangent(self, p, R=16.0):
        best = (1e9, (1.0, 0.0))
        for _, (j, a, b) in self.segs.query((p[0] - R, p[1] - R, p[0] + R, p[1] + R)):
            d = seg_dist(p, a, b); L = math.dist(a, b)
            if d < best[0] and L > 1e-6: best = (d, ((b[0] - a[0]) / L, (b[1] - a[1]) / L))
        return best[1]

    def free(self, P, grow_P, ignore_people=False):
        b = bbox(P)
        for _, o in self.obst.query(b):
            if o[0] == "poly" and poly_hit(P, o[1]): return o[-1]
            if o[0] == "circ" and circ_hit(o[1], o[2], P): return o[-1]
        for _, (Q, role) in self.placed.query(bbox(grow_P)):
            if ignore_people and role in ("pedestrian", "cricketer", "vendor"): continue
            if poly_hit(grow_P, Q): return "placed"
        return None

# ------------------------------------------------------------------ placement
def access_clear(role, var, moving):
    """Entrance clearance radius for C.near_access: parked vehicles and vendor carts keep 3 m off entrances and their
    aprons; standing people may gather at gates but not in the opening (0.5 m). Moving traffic and the bus pass by."""
    if var.startswith("cart") or (role in ("parked_car", "scooter", "rickshaw") and not moving): return 3.0
    if role in ("pedestrian", "cricketer", "vendor", "hockey_player", "basketball_player"): return 0.5
    return None

STAND_C, STAND_R = (13.0, -437.0), 24.0    # St Peter's auto stand (sv01): only the stand's own autos inside this radius

class Planner:
    def __init__(self, world, foot):
        self.w, self.foot, self.out = world, foot, []

    def put(self, var, role, p, f, need=None, s=1.0, grow=0.3, moving=False, group="", y=None):
        P = rect_pts(p[0], p[1], f, self.foot[var], s); Pg = rect_pts(p[0], p[1], f, self.foot[var], s, grow)
        if need and not need(P, p):
            self.w.rej["surface"] = self.w.rej.get("surface", 0) + 1; return False
        if role == "rickshaw" and group != "hill_road_stand" and math.dist(p, STAND_C) < STAND_R:
            self.w.rej["st_peters_stand_cap"] = self.w.rej.get("st_peters_stand_cap", 0) + 1; return False
        clr = access_clear(role, var, moving)
        if clr is not None and self.w.near_access(p, clr):
            k = "access_vehicle" if clr >= 3.0 else "access_people"; self.w.rej[k] = self.w.rej.get(k, 0) + 1; return False
        if self.w.hits_l3(P):
            self.w.rej["l3_prop"] = self.w.rej.get("l3_prop", 0) + 1; return False
        why = self.w.free(P, Pg)
        if why:
            self.w.rej[why] = self.w.rej.get(why, 0) + 1; return False
        self.w.placed.add(bbox(P), (P, role))
        self.out.append({"var": var, "role": role, "xz": p, "f": f, "s": s, "moving": moving, "group": group,
                         "y": self.w.height(p) if y is None else y})
        return True

def on_road(w):
    return lambda P, p: all(w.on("carriageway", q) for q in P) and not any(w.on("sidewalk", q) for q in P + [p])

def on_walk(w):
    return lambda P, p: all(w.on("sidewalk", q) or w.on("footway", q) for q in P)

def off_road(w):
    return lambda P, p: not any(w.on("carriageway", q) for q in P + [p])

def pick(r, weighted):
    x = r.random() * sum(wt for _, wt in weighted)
    for k, wt in weighted:
        x -= wt
        if x <= 0: return k
    return weighted[-1][0]

def man_var(r, whites=False): return "man_" + r.choice([m[0] for m in (WHITES if whites else MEN)])
def person_var(r, p_woman=0.4):
    return ("woman_" + r.choice([m[0] for m in WOMEN])) if r.random() < p_woman else man_var(r)
def person_scale(var, r): return r.uniform(0.94, 1.02) if var.startswith("woman") else r.uniform(0.90, 1.01)

def facing_to(a, b):
    dx, dz = b[0] - a[0], b[1] - a[1]; L = math.hypot(dx, dz) or 1.0; return (dx / L, dz / L)

def rot(f, deg):
    a = math.radians(deg); c, s = math.cos(a), math.sin(a); return (f[0] * c - f[1] * s, f[0] * s + f[1] * c)

def plan(w, foot):
    pl = Planner(w, foot); road = on_road(w); walk = on_walk(w); offr = off_road(w)
    hill = [ln for ln in w.lines if ln.name == "Hill Road"]
    def nearest_line(lines, p): return min(((ln.project(p), ln) for ln in lines), key=lambda t: t[0][0])

    # --- BEST bus: left lane of the northbound Hill Road carriageway south of St Peter's
    (d, s0), ln = nearest_line(hill, (-8.0, -472.0)); r = C.rng("L4_bus")
    for k in range(40):
        p, t = ln.at(s0 + (k // 2) * 3.0 * (1 if k % 2 == 0 else -1)); L = left(t); off = ln.w / 2 - 1.75
        if pl.put("bus", "bus", (p[0] + L[0] * off, p[1] + L[1] * off), t, road, moving=True, group="hill_road_bus"): break

    # --- auto-rickshaw stand along the green hall frontage (sv01): left kerb of the Hill Road carriageway beside it
    (d, s0), ln = nearest_line(hill, (13.0, -437.0)); r = C.rng("L4_stand"); n_stand = 0
    p0, t0 = ln.at(s0); dirn = 1 if t0[1] > 0 else -1     # walk towards the Manuel Gonsalves junction
    s = s0 - dirn * 14.0
    while n_stand < 3 and abs(s - s0) <= 18.0:
        p, t = ln.at(s); L = left(t); off = ln.w / 2 - 0.80
        if pl.put("rickshaw", "rickshaw", (p[0] + L[0] * off, p[1] + L[1] * off), t, road, group="hill_road_stand"): n_stand += 1
        s += dirn * r.uniform(3.3, 3.9)        # 2.65 m autos: 0.65-1.25 m nose-to-tail gaps

    # --- street vendors with hand carts at the Hill Road kerb, vendor beside the cart, a customer or two
    r = C.rng("L4_vendors")
    for vi, tgt in enumerate(((10.0, -392.0), (-13.0, -478.0), (12.0, -262.0))):
        (d, s0), ln = nearest_line(hill, tgt); done = False
        for k in range(60):
            s = s0 + (k // 2) * 1.5 * (1 if k % 2 == 0 else -1)
            p, t = ln.at(s); L = left(t); off = ln.w / 2 - 0.62; cp = (p[0] + L[0] * off, p[1] + L[1] * off)
            fc = (-t[0], -t[1]) if r.random() < 0.5 else t
            if not pl.put(r.choice(["cart_fruit", "cart_veg"]), "vendor", cp, fc, road, grow=0.2, group="vendor_%d" % vi): continue
            vp = None
            for dx, dl in ((0.0, 1.25), (-1.0, 1.25), (1.0, 1.25), (-1.95, 0.0)):
                q = (cp[0] + fc[0] * dx + L[0] * dl, cp[1] + fc[1] * dx + L[1] * dl)
                if pl.put(man_var(r), "vendor", q, (-L[0], -L[1]) if dl else fc, grow=0.05, group="vendor_%d" % vi, s=person_scale("man", r)):
                    vp = q; break
            for c in range(r.randint(1, 2)):
                for _ in range(8):
                    q = (cp[0] + t[0] * r.uniform(-1.8, 1.8) + L[0] * r.uniform(1.6, 2.4), cp[1] + t[1] * r.uniform(-1.8, 1.8) + L[1] * r.uniform(1.6, 2.4))
                    v = person_var(r, 0.6)
                    if pl.put(v, "pedestrian", q, facing_to(q, cp), offr, grow=0.1, s=person_scale(v, r), group="vendor_%d_customers" % vi): break
            done = True; break

    # --- moving auto-rickshaws in lanes (Hill Road one-way carriageways and the tertiary roads)
    r = C.rng("L4_moving"); lanes = [ln for ln in w.lines if ln.hw in ("secondary", "tertiary") and ln.w >= 5.5]
    tot = sum(ln.L for ln in lanes); n_mov = 0; tries = 0
    while n_mov < 19 and tries < 400:
        tries += 1; x = r.random() * tot
        for ln in lanes:
            x -= ln.L
            if x <= 0: break
        s = r.uniform(8, max(8.5, ln.L - 8)); p, t = ln.at(s)
        if ln.hw == "secondary": f = t; off = ln.w / 4 * r.choice([1, -1])
        else: f = t if r.random() < 0.5 else (-t[0], -t[1]); off = ln.w / 4 if f == t else -ln.w / 4
        L = left(t)
        if pl.put("rickshaw", "rickshaw", (p[0] + L[0] * off, p[1] + L[1] * off), f, road, grow=1.0, moving=True, group="traffic"): n_mov += 1

    # --- parked cars (with the odd parked auto) along residential and tertiary kerbs
    r = C.rng("L4_parking"); n_car = 0
    for ln in w.lines:
        if ln.hw not in ("residential", "tertiary") or ln.w < 4.5: continue
        sides = [1, -1] if ln.w >= 7 else ([1, -1] if r.random() < 0.15 else [r.choice([1, -1])])
        for side in sides:
            s = r.uniform(2, 10); parking = r.random() < 0.45
            while s < ln.L:
                if not parking:
                    s += r.uniform(12, 40); parking = True; continue
                kind = pick(r, [("sedan", 0.45), ("hatch", 0.47), ("rickshaw", 0.08)])
                var = kind if kind == "rickshaw" else "%s_%s" % (kind, pick(r, CAR_COLOURS))
                p, t = ln.at(s); L = left(t); off = side * (ln.w / 2 - (0.85 if kind == "rickshaw" else 1.1))
                c = (p[0] + L[0] * off, p[1] + L[1] * off); f = t if side == 1 else (-t[0], -t[1])
                hl = 2.3 if kind != "rickshaw" else 1.4
                ok_j = w.other_line_dist(c, ln.i, 10.0 + hl + 1) >= 10.0 + hl
                ok_g = all(math.dist(c, g) >= 12.0 for g in GATES.values())
                if ok_j and ok_g and pl.put(var, "rickshaw" if kind == "rickshaw" else "parked_car", c, f, road, grow=0.25, group="parking"):
                    n_car += kind != "rickshaw"
                s += r.uniform(6, 12)
                if r.random() < 0.35: parking = False

    # --- scooter / motorbike clusters, rear to the kerb
    r = C.rng("L4_scooters"); cands = []
    for ln in w.lines:
        if ln.hw not in ("residential", "tertiary", "secondary") or ln.w < 4.5: continue
        s = 6.0
        while s < ln.L - 6:
            cands.append((ln, s)); s += 14.0
    r.shuffle(cands); clusters = 0
    for ln, s in cands:
        if clusters >= 6: break
        p, t = ln.at(s)
        if w.other_line_dist(p, ln.i, 9.0, same_name_ok=True) < 8.0 or any(math.dist(p, g) < 12 for g in GATES.values()): continue
        L = left(t); off = ln.w / 2 - 0.95; n = r.randint(3, 7); got = 0
        for k in range(n):
            q = ln.at(s + (k - n / 2) * 0.9)[0]; c = (q[0] + L[0] * off, q[1] + L[1] * off)
            var = r.choice(["scooter_maroon", "scooter_white", "scooter_blue", "scooter_white"]) if r.random() < 0.7 else r.choice(["motorbike_black", "motorbike_red"])
            got += pl.put(var, "scooter", c, rot((-L[0], -L[1]), r.uniform(-12, 12)), road, grow=0.05, group="scooters_%d" % clusters)
        clusters += got >= 2

    # --- church groups (St Peter's forecourt + gate, St Andrew's forecourt + apron)
    r = C.rng("L4_church")
    def groups(tag, centre, R, n_groups, size):
        for g in range(n_groups):
            for _ in range(30):
                a = r.uniform(0, 2 * math.pi); d = R * math.sqrt(r.random()); gc = (centre[0] + math.cos(a) * d, centre[1] + math.sin(a) * d)
                if w.free([gc], [gc]) is None and not w.on("carriageway", gc): break
            n = r.randint(*size); a0 = r.uniform(0, 2 * math.pi)
            for k in range(n):
                for tr in range(6):
                    a = a0 + 2 * math.pi * k / n + r.uniform(-0.3, 0.3) + tr * 0.4; rr = r.uniform(0.6, 0.95)
                    q = (gc[0] + math.cos(a) * rr, gc[1] + math.sin(a) * rr); v = person_var(r, 0.55)
                    if pl.put(v, "pedestrian", q, rot(facing_to(q, gc), r.uniform(-20, 20)), offr, grow=0.08, s=person_scale(v, r), group=tag): break
    groups("st_peters_forecourt", (25.3, -397.3), 10.0, 5, (2, 5))
    groups("st_peters_gate", (14.6, -409.2), 2.5, 1, (2, 3))
    groups("st_andrews_forecourt", (-55.4, 108.7), 9.0, 4, (2, 5))
    groups("st_andrews_apron", (-55.6, 84.6), 3.0, 1, (2, 4))

    # --- cricket at the Vaidya playground: main game on the pitch strip, a smaller game and spectators
    r = C.rng("L4_cricket"); ground = lambda P, p: w.on("playground", p)
    c, u = PITCH_C, PITCH_U; at = lambda a, b=0.0: (c[0] + u[0] * a - u[1] * b, c[1] + u[1] * a + u[0] * b)
    nu = (-u[0], -u[1])
    def game(tag, c0, u0, n_field, R):
        at0 = lambda a, b=0.0: (c0[0] + u0[0] * a - u0[1] * b, c0[1] + u0[1] * a + u0[0] * b); nu0 = (-u0[0], -u0[1])
        roles = [("batsman", at0(8.9), nu0), ("batsman", at0(-9.3, 1.0), u0), ("man", at0(-13.5, 0.4), u0), ("man", at0(12.2), nu0)]
        for v, q, f in roles:
            var = ("batsman_" + r.choice(["w1", "b"])) if v == "batsman" else man_var(r, whites=r.random() < 0.4)
            pl.put(var, "cricketer", q, f, ground, grow=0.1, s=r.uniform(0.9, 1.0), group=tag)
        got, tries = 0, 0
        while got < n_field and tries < 200:
            tries += 1; a = r.uniform(0, 2 * math.pi); d = r.uniform(*R); q = (c0[0] + math.cos(a) * d, c0[1] + math.sin(a) * d)
            got += pl.put(man_var(r, whites=r.random() < 0.3), "cricketer", q, rot(facing_to(q, c0), r.uniform(-15, 15)), ground, grow=0.5, s=r.uniform(0.88, 1.0), group=tag)
    game("vaidya_main_game", c, u, 7, (14, 34))
    for _ in range(50):          # second, smaller game well clear of the first
        q = (r.uniform(240, 345), r.uniform(-450, -335))
        if math.dist(q, c) > 42 and w.on("playground", q) and all(w.on("playground", (q[0] + dx, q[1] + dz)) for dx, dz in ((14, 0), (-14, 0), (0, 14), (0, -14))):
            a = r.uniform(0, math.pi); game("vaidya_second_game", q, (math.cos(a), math.sin(a)), 3, (8, 16)); break
    got, tries = 0, 0
    while got < 12 and tries < 400:
        tries += 1; a = r.uniform(0, 2 * math.pi); d = r.uniform(36, 60); gc = (c[0] + math.cos(a) * d, c[1] + math.sin(a) * d)
        if not w.on("playground", gc): continue
        for k in range(r.randint(1, 3)):
            q = (gc[0] + k * 0.75 * -math.sin(a), gc[1] + k * 0.75 * math.cos(a)); v = person_var(r, 0.3)
            got += pl.put(v, "pedestrian", q, rot(facing_to(q, c), r.uniform(-10, 10)), ground, grow=0.1, s=person_scale(v, r), group="vaidya_spectators")

    # --- pedestrians on sidewalks and footways (area-weighted), some in pairs
    r = C.rng("L4_walkers"); tris = w.walk_tris
    acc = []; tot = 0.0
    for t, _ in tris:
        (ax, az), (bx, bz), (cx, cz) = t; tot += abs((bx - ax) * (cz - az) - (cx - ax) * (bz - az)) / 2; acc.append(tot)
    got, tries = 0, 0
    while got < 105 and tries < 6000:
        tries += 1; t = tris[min(len(tris) - 1, bisect.bisect_left(acc, r.random() * tot))][0]
        a, b = r.random(), r.random()
        if a + b > 1: a, b = 1 - a, 1 - b
        q = (t[0][0] + a * (t[1][0] - t[0][0]) + b * (t[2][0] - t[0][0]), t[0][1] + a * (t[1][1] - t[0][1]) + b * (t[2][1] - t[0][1]))
        tg = w.nearest_tangent(q); f = tg if r.random() < 0.5 else (-tg[0], -tg[1]); v = person_var(r, 0.4)
        if pl.put(v, "pedestrian", q, rot(f, r.uniform(-8, 8)), walk, grow=0.25, s=person_scale(v, r), group="sidewalk"):
            got += 1
            if r.random() < 0.3:
                L = left(f); q2 = (q[0] + L[0] * 0.7, q[1] + L[1] * 0.7); v2 = person_var(r, 0.5)
                got += pl.put(v2, "pedestrian", q2, f, walk, grow=0.05, s=person_scale(v2, r), group="sidewalk")

    # --- people walking along the kerb of the Ranwar lanes (no sidewalks there)
    r = C.rng("L4_lanes"); lanes = [ln for ln in w.lines if ln.hw in ("residential", "living_street", "service") and ln.L > 10]
    tot = sum(ln.L for ln in lanes); got, tries = 0, 0
    lane_ok = lambda P, p: all(w.on("carriageway", q) or w.on("footway", q) or w.on("sidewalk", q) for q in P)
    while got < 45 and tries < 2000:
        tries += 1; x = r.random() * tot
        for ln in lanes:
            x -= ln.L
            if x <= 0: break
        s = r.uniform(3, ln.L - 3); p, t = ln.at(s); side = r.choice([1, -1]); L = left(t); off = side * (ln.w / 2 - 0.45)
        q = (p[0] + L[0] * off, p[1] + L[1] * off); f = t if r.random() < 0.5 else (-t[0], -t[1]); v = person_var(r, 0.45)
        got += pl.put(v, "pedestrian", q, rot(f, r.uniform(-6, 6)), lane_ok, grow=0.35, s=person_scale(v, r), group="lane")

    # --- two-wheelers against the walls of the narrow lanes (< 4.5 m), Ranwar first; >= 1.8 m of the lane kept clear
    core = w.core; r = C.rng("L4_lane_bikes"); cands = []
    narrow = [ln for ln in w.lines if ln.hw in ("residential", "living_street", "service", "tertiary") and ln.w < 4.5 and ln.L > 12]
    for ln in narrow:
        side = r.choice([1, -1]); s = 5.0
        while s < ln.L - 5:
            cands.append((r.random() * (1 + math.dist(ln.at(s)[0], core) / 120.0), ln.i, s, side)); s += 9.0
    w.cam_lane_w = None
    if "ranwar_core" in w.views and narrow:      # the lane the ranwar_core view looks down gets its clusters first
        eye, fwd = w.views["ranwar_core"]; (dv, s_e), ln = nearest_line(narrow, eye)
        if dv < 4.0:
            w.cam_lane_w = round(ln.w, 2); t_e = ln.at(s_e)[1]; sg = 1 if t_e[0] * fwd[0] + t_e[1] * fwd[1] > 0 else -1
            cands += [(-1.0 + k * 0.01, ln.i, s_e + sg * d, (1, -1)[k % 2]) for k, d in enumerate((9.0, 15.0, 23.0, 31.0))]
    cands.sort(); n_lb = 0; n_cl = 0; lane_surf = lambda P, p: all(w.on("carriageway", q) or w.on("footway", q) for q in P)
    for _, li, s, side in cands:
        if n_lb >= 30: break
        ln = w.lines[li]
        if not 5.0 <= s <= ln.L - 5.0: continue
        if w.other_line_dist(ln.at(s)[0], li, 8.0) < 7.0: continue
        n = r.randint(2, 4); ang = r.uniform(28, 40) if ln.w >= 3.8 else r.uniform(0, 8); step = 1.05 if ang > 20 else 2.1; got = 0
        for k in range(n):
            p, t = ln.at(s + (k - (n - 1) / 2) * step); L = left(t); f = rot(t, side * ang + r.uniform(-4, 4))
            var = r.choice(["scooter_maroon", "scooter_white", "scooter_blue", "scooter_white"]) if r.random() < 0.7 else r.choice(["motorbike_black", "motorbike_red"])
            lat = [(q[0] - p[0]) * L[0] + (q[1] - p[1]) * L[1] for q in rect_pts(p[0], p[1], f, pl.foot[var])]
            h_out, h_in = max(side * l for l in lat), min(side * l for l in lat)
            if ln.w - 0.1 - (h_out - h_in) < 1.8: continue
            off = side * (ln.w / 2 - 0.1 - h_out)
            got += pl.put(var, "scooter", (p[0] + L[0] * off, p[1] + L[1] * off), f, lane_surf, grow=0.05, group="lane_bikes_%d" % n_cl)
        n_lb += got; n_cl += got > 0

    # --- walkers in the Ranwar lanes round the cross shrines, a few up the lane the ranwar_core view looks along
    r = C.rng("L4_ranwar"); pts = []
    rl = [ln for ln in w.lines if ln.hw in ("residential", "living_street", "service", "footway") and ln.L > 8]
    for ln in rl:
        s = 2.0
        while s < ln.L - 2:
            if math.dist(ln.at(s)[0], core) < 130.0: pts.append((ln.i, s))
            s += 4.0
    spots = []
    if "ranwar_core" in w.views:
        eye, fwd = w.views["ranwar_core"]; (_, s_e), ln = nearest_line(rl, eye); sg = 1 if ln.at(s_e)[1][0] * fwd[0] + ln.at(s_e)[1][1] * fwd[1] > 0 else -1
        spots += [(ln.i, s_e + sg * r.uniform(8, 45)) for _ in range(12)]
    spots += [pts[int(r.random() * len(pts))] for _ in range(60)] if pts else []
    got, n_cam = 0, 0
    for k, (li, s) in enumerate(spots):
        if got >= 16: break
        if k < 12 and n_cam >= 4: continue
        ln = w.lines[li]
        if not 1.0 < s < ln.L - 1.0: continue
        p, t = ln.at(s); L = left(t); off = r.uniform(-0.3, 0.3) if ln.hw == "footway" else r.choice([1, -1]) * (ln.w / 2 - r.uniform(0.45, 0.9))
        q = (p[0] + L[0] * off, p[1] + L[1] * off); f = t if r.random() < 0.5 else (-t[0], -t[1]); v = person_var(r, 0.45)
        ok = pl.put(v, "pedestrian", q, rot(f, r.uniform(-6, 6)), lane_ok, grow=0.35, s=person_scale(v, r), group="ranwar_lane")
        got += ok; n_cam += ok and k < 12

    # --- two or three people strolling along the Vaidya garden edge (sv06 view)
    if "sv06_vaidya_garden_edge" in w.views:
        r = C.rng("L4_garden_edge"); eye, fwd = w.views["sv06_vaidya_garden_edge"]; got = 0
        pg = lambda P, p: all(w.on("playground", q) for q in P) and not any(w.on("carriageway", q) for q in P)
        for _ in range(200):
            if got >= 3: break
            d = r.uniform(7, 20); g = rot(fwd, r.uniform(-35, 35)); q = (eye[0] + g[0] * d, eye[1] + g[1] * d); v = person_var(r, 0.5)
            got += pl.put(v, "pedestrian", q, rot(fwd, r.choice([1, -1]) * r.uniform(65, 115)), pg, grow=0.6, s=person_scale(v, r), group="vaidya_garden_edge")

    # --- St Peter's playground block (only when L1 wrote layers/site_st_peters.json): hockey, parked cars, basketball
    site = getattr(w, "site", None)
    if site:
        def inside_poly(ring): return lambda P, p: all(C.inside(q, ring) for q in P + [p])
        def frame_at(c, ax, rt): return lambda u, v: (c[0] + rt[0] * u + ax[0] * v, c[1] + rt[1] * u + ax[1] * v)
        T = site["turf"]; tf = frame_at(T["centre_xz"], T["axis_xz"], T["right_xz"]); turf_ok = inside_poly([tuple(q) for q in T["corners_xz"]])
        r = C.rng("L4_hockey"); hu, hv = T["field"]["width"] / 2 - 3.0, T["field"]["length"] / 2 - 4.0
        ball = tf(r.uniform(-8, 8), r.uniform(-12, 12)); got, tries = 0, 0
        while got < 6 and tries < 300:
            tries += 1; p = tf(r.uniform(-hu, hu), r.uniform(-hv, hv)); q = (p[0] + (ball[0] - p[0]) * 0.35, p[1] + (ball[1] - p[1]) * 0.35)
            v = man_var(r, whites=got % 2 == 0)          # two sides: whites and coloured shirts
            got += pl.put(v, "hockey_player", q, rot(facing_to(q, ball), r.uniform(-25, 25)), turf_ok,
                          grow=0.8, s=r.uniform(0.9, 1.0), group="st_peters_hockey", y=T["surface_y"])
        PK = site["parking"]; pk_ok = inside_poly([tuple(q) for q in PK["polygon_xz"]]); ax = tuple(PK["axis_xz"])
        r = C.rng("L4_st_peters_parking"); slots = [tuple(s_["centre_xz"]) for s_ in PK["slots"]]; r.shuffle(slots); n_pk = 0
        for c in slots:
            if n_pk >= 3: break
            kind = pick(r, [("sedan", 0.5), ("hatch", 0.5)]); f = ax if r.random() < 0.5 else (-ax[0], -ax[1])
            n_pk += pl.put("%s_%s" % (kind, pick(r, CAR_COLOURS)), "parked_car", c, f, pk_ok, grow=0.2, group="st_peters_parking", y=PK["surface_y"])
        BC = site["basketball_court"]; bf = frame_at(BC["centre_xz"], BC["axis_xz"], BC["right_xz"])
        lw, ll = BC["lines"]["width"] / 2, BC["lines"]["length"] / 2
        court_ok = inside_poly([bf(-lw, -ll), bf(lw, -ll), bf(lw, ll), bf(-lw, ll)])
        r = C.rng("L4_basketball"); hoop = max(BC["hoops"], key=lambda h: h["in_image"]); bk = tuple(hoop["basket_xz"]); got, tries = 0, 0
        while got < 3 and tries < 200:
            tries += 1; d = r.uniform(2.5, 7.0); a = r.uniform(-70, 70)
            g = rot(tuple(hoop["facing_xz"]), a); q = (bk[0] + g[0] * d, bk[1] + g[1] * d); v = man_var(r)
            got += pl.put(v, "basketball_player", q, rot(facing_to(q, bk), r.uniform(-20, 20)), court_ok, grow=0.5,
                          s=r.uniform(0.92, 1.02), group="st_peters_basketball", y=BC["slab"]["top_y"])
    return pl.out

# ------------------------------------------------------------------ apply
def heading_deg(f): return round(math.degrees(math.atan2(-f[0], -f[1])) % 360.0, 2)

def in_view(w, view, o, R=45.0, half_deg=32.0):
    (ex, ez), (fx, fz) = w.views[view]; dx, dz = o.location.x - ex, -o.location.y - ez; d = math.hypot(dx, dz)
    return 0.5 < d < R and (dx * fx + dz * fz) / d > math.cos(math.radians(half_deg))

def l3_rects(zmax=1.8):
    """Oriented footprint (game x/z) of every L3_* mesh from its vertices below zmax: bench and bin bodies, trunks,
    lamp bases, bush masses; crowns, roof tanks and awnings are above head height and ignored."""
    import numpy as np
    bpy.context.view_layer.update()       # L3 objects were just created; matrix_world is stale until the depsgraph runs
    rects = []
    for o in bpy.data.objects:
        if o.type != "MESH" or not o.name.startswith("L3_") or not len(o.data.vertices): continue
        n = len(o.data.vertices); co = np.empty(n * 3, np.float64); o.data.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
        M = np.array(o.matrix_world); lo = co[co @ M[2, :3] + M[2, 3] < zmax]
        if not len(lo): continue
        x0, y0, x1, y1 = lo[:, 0].min(), lo[:, 1].min(), lo[:, 0].max(), lo[:, 1].max()
        P = []
        for a, b in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
            q = M[:3, :3] @ np.array((a, b, 0.0)) + M[:3, 3]; P.append((float(q[0]), float(-q[1])))
        rects.append(P)
    return rects

def apply(ctx):
    C.gen_texture("gen_L4_palette.png", 128, _palette)
    mats = {"matte": C.pbr("L4_palette", color=(1, 1, 1), rough=0.62, tex="gen_L4_palette.png"),
            "gloss": C.pbr("L4_palette_gloss", color=(1, 1, 1), rough=0.30, tex="gen_L4_palette.png")}
    for m in mats.values():
        for n in m.node_tree.nodes:
            if n.type == "TEX_IMAGE": n.interpolation = "Closest"
    meshes, foot = {}, {}
    for name, (shape, var, mk) in variants().items():
        me = C.unit_mesh("L4_" + name, lambda bm, sh=shape, v=var: SHAPES[sh](MB(bm, v)), [mats[mk]])
        lo = [v.co for v in me.vertices if v.co.z < 1.3]
        meshes[name] = me; foot[name] = (min(c.x for c in lo), max(c.x for c in lo), min(c.y for c in lo), max(c.y for c in lo))

    cams = [(o.location.x, -o.location.y) for o in bpy.data.collections["Cameras"].objects if o.location.z < 6]
    w = World(cams)
    for o in bpy.data.collections["Cameras"].objects:
        d = o.matrix_world.to_3x3() @ Vector((0, 0, -1)); n = math.hypot(d.x, d.y) or 1.0
        w.views[o.name] = ((o.location.x, -o.location.y), (d.x / n, -d.y / n))
    w.add_l3(l3_rects())
    sp = os.path.join(C.LAYERS, "site_st_peters.json")
    w.site = json.load(open(sp, encoding="utf-8")) if os.path.exists(sp) else None
    out = plan(w, foot)

    cv, cp = C.coll("L4_Vehicles"), C.coll("L4_People"); counts, objs_ = {}, []
    for k, it in enumerate(out):
        role, (x, z), f, s = it["role"], it["xz"], it["f"], it["s"]
        col = cp if role in PEOPLE_ROLES or (role == "vendor" and not it["var"].startswith("cart")) else cv
        o = C.instance(meshes[it["var"]], "L4_%s_%04d" % (role, k), C.V(x, z, it["y"]), col, scale=(s, s, s), rot=(0, 0, math.atan2(-f[1], f[0])))
        o["npc_role"] = role; o["spawn"] = True; o["heading_deg"] = heading_deg(f); o["facing_xz"] = [round(f[0], 4), round(f[1], 4)]
        o["moving"] = it["moving"]; o["variant"] = it["var"]; o["l4_group"] = it["group"]
        counts[role] = counts.get(role, 0) + 1; objs_.append(o)
    bpy.context.view_layer.update()

    # self-check from the objects as built: low footprints (z < 1.3 m) in game x/z vs buildings, each other, trunks/lamps
    sc = {"overlap_building": 0, "overlap_each_other": 0, "near_tree_or_lamp": 0, "off_surface_vehicles": 0, "overlap_l3_props": 0}
    bgrid = Grid(); l3g = Grid()
    for P in w.build_polys: bgrid.add(bbox(P), P)
    for P in w.l3_raw: l3g.add(bbox(P), P)
    pg = Grid(); polys = []
    for o in objs_:
        x0, x1, y0, y1 = foot[o["variant"]]; M = o.matrix_world
        P = [(q.x, -q.y) for q in (M @ Vector((a, b, 0)) for a, b in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)))]
        polys.append(P); pg.add(bbox(P), len(polys) - 1)
        sc["overlap_building"] += any(poly_hit(P, B) for _, B in bgrid.query(bbox(P)))
        sc["overlap_l3_props"] += any(poly_hit(P, B) for _, B in l3g.query(bbox(P)))
        sc["near_tree_or_lamp"] += any(circ_hit(c, 0.8, P) for c, _ in w.trees if abs(c[0] - P[0][0]) < 12 and abs(c[1] - P[0][1]) < 12)
        if o.users_collection[0] == cv and o["npc_role"] != "vendor" and o["l4_group"] != "st_peters_parking":
            sc["off_surface_vehicles"] += not all(w.on("carriageway", q) for q in P)
    for i, P in enumerate(polys):
        sc["overlap_each_other"] += any(j > i and poly_hit(P, polys[j]) for _, j in pg.query(bbox(P)))
    # independent check: L4 footprints vs world AABBs (+0.3 m) of L3 street furniture
    fur = []
    for o in bpy.data.objects:
        if o.type == "MESH" and o.name.startswith("L3_") and any(k in o.name for k in ("bench", "bin", "feeder", "bollard")):
            cs = [o.matrix_world @ Vector(c) for c in o.bound_box]
            fur.append((min(c.x for c in cs) - 0.3, min(-c.y for c in cs) - 0.3, max(c.x for c in cs) + 0.3, max(-c.y for c in cs) + 0.3))
    sc["in_l3_furniture_aabb"] = sum(any(poly_hit(P, [(b[0], b[1]), (b[2], b[1]), (b[2], b[3]), (b[0], b[3])]) for b in fur
                                         if b[0] < max(q[0] for q in P) and b[2] > min(q[0] for q in P) and b[1] < max(q[1] for q in P) and b[3] > min(q[1] for q in P))
                                     for P in polys)
    sc["l3_furniture_objects"] = len(fur)
    # entrance clearance re-tested with the shared C.near_access on the objects as built
    sc["access_points_seen"] = w.acc_n; sc["in_access_clearance"] = 0
    for o in objs_:
        clr = access_clear(o["npc_role"], o["variant"], o["moving"])
        if clr is not None and w.acc_n and C.near_access(o.location.x, -o.location.y, clr): sc["in_access_clearance"] += 1
    autos = [o for o in objs_ if o["variant"] == "rickshaw"]
    if autos:
        me = autos[0].data; xs = [v.co.x for v in me.vertices]; zs = [v.co.z for v in me.vertices]
        sc["auto_size_m"] = [round(max(xs) - min(xs), 2), round(max(zs) - min(zs), 2)]
        gaps = [min((math.dist((a.location.x, a.location.y), (b.location.x, b.location.y)) for b in autos if b is not a), default=99) for a in autos]
        sc["auto_min_centre_spacing_m"] = round(min(gaps), 2)
    sc["autos_at_st_peters_stand"] = sum(1 for o in autos if math.dist((o.location.x, -o.location.y), STAND_C) < STAND_R)
    shapes = sorted({variants()[n][0] for n in {o["variant"] for o in objs_}})
    return {"counts": counts, "vehicles": len([o for o in objs_ if o.users_collection[0] == cv]),
            "people": len([o for o in objs_ if o.users_collection[0] == cp]), "shapes": len(shapes), "mesh_variants": len(meshes),
            "materials": sorted(m.name for m in mats.values()), "self_check": sc, "rejections": w.rej,
            "l3_obstacles": len(w.l3_raw), "rejected_by_l3_props": w.rej.get("l3_prop", 0),
            "rejected_by_access": {"vehicles_3m": w.rej.get("access_vehicle", 0), "people_0.5m": w.rej.get("access_people", 0)},
            "groups": {g: sum(1 for o in objs_ if o["l4_group"].startswith(g)) for g in ("hill_road_stand", "lane_bikes", "ranwar_lane", "vaidya_garden_edge",
                                                                                         "st_peters_hockey", "st_peters_parking", "st_peters_basketball")},
            "st_peters_site_json": bool(w.site),
            "ranwar_core_lane_width_m": getattr(w, "cam_lane_w", None),
            "in_view_45m": {v: dict(sorted({o["npc_role"]: sum(1 for q in objs_ if q["npc_role"] == o["npc_role"] and in_view(w, v, q)) for o in objs_ if in_view(w, v, o)}.items()))
                            for v in ("ranwar_core", "sv01_st_peters", "sv06_vaidya_garden_edge") if v in w.views},
            "heading_convention": "game yaw about +Y, 0 = facing -Z, 90 = facing -X (Godot)"}
