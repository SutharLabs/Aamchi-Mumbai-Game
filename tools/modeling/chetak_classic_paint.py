"""Hand-placed paint, abrasion and patina layers for the classic Chetak."""
from math import atan2, hypot, pi
from pathlib import Path

import numpy as np

from padmini_taxi_surfaces import _brush, _material, _noise, _save_texture_set, _surface_grid, _to_bytes, _write_png


TILE = 512
GRID = 4
MARGIN = 14 / TILE

# Each stroke is (u, v, width, height, slant, opacity). Coordinate choices
# are authored per visible panel so weathering follows the scooter's use.
ENAMEL_WASHES = {
    "apron": ((.23,.69,.16,.26,-.06,.39),(.73,.72,.18,.19,.10,.50),(.49,.89,.25,.07,.00,.47)),
    "inner": ((.23,.47,.10,.24,.10,.30),(.72,.43,.12,.17,-.15,.35),(.51,.89,.32,.08,.02,.40)),
    "right_cowl": ((.58,.79,.29,.12,.11,.54),(.79,.56,.12,.19,.08,.31),(.34,.34,.19,.11,-.06,.20)),
    "left_cowl": ((.42,.74,.27,.16,.05,.56),(.79,.73,.13,.13,.12,.26),(.28,.51,.14,.12,-.11,.23)),
    "backbone": ((.62,.70,.34,.25,.10,.44),(.78,.25,.12,.21,-.24,.29),(.26,.60,.17,.23,-.13,.32)),
    "fender": ((.48,.36,.29,.27,-.08,.51),(.58,.72,.32,.27,.06,.33)),
    "deck": ((.61,.34,.26,.16,.12,.26),(.64,.65,.31,.15,.21,.22),(.29,.45,.10,.25,-.10,.35)),
    "headset": ((.49,.82,.35,.14,.09,.50),(.64,.59,.27,.20,-.16,.31),(.33,.37,.14,.17,.11,.24)),
    "backbone_top": ((.56,.63,.38,.24,.07,.48),(.29,.50,.20,.12,.12,.30)),
}

ROAD_DEPOSITS = {
    "apron": ((.18,.11,.14,.16,.12,.54),(.78,.14,.12,.13,-.15,.45),(.48,.23,.05,.14,.12,.39)),
    "inner": ((.27,.12,.18,.17,.05,.62),(.69,.20,.12,.21,-.14,.47)),
    "right_cowl": ((.42,.20,.30,.12,.00,.63),(.59,.34,.14,.17,.32,.47),(.75,.26,.12,.08,-.10,.59)),
    "left_cowl": ((.56,.12,.30,.15,.16,.57),(.26,.23,.11,.15,-.07,.46),(.62,.46,.11,.08,.06,.37)),
    "backbone": ((.77,.20,.27,.12,.07,.57),(.20,.14,.17,.17,.03,.39)),
    "fender": ((.16,.31,.12,.37,.08,.56),(.83,.51,.13,.32,-.06,.48),(.44,.89,.25,.11,.00,.49)),
    "deck": ((.36,.18,.37,.10,.08,.73),(.40,.83,.37,.10,-.06,.64),(.83,.51,.15,.26,.09,.38)),
    "headset": ((.51,.23,.33,.07,.12,.25),(.11,.47,.13,.12,.18,.29)),
    "backbone_top": ((.44,.63,.22,.10,.16,.25),(.84,.46,.15,.13,-.11,.27)),
    "vinyl": ((.49,.23,.26,.14,-.11,.32),(.26,.72,.10,.17,.14,.43),(.62,.79,.19,.10,.05,.34)),
    "mat": ((.34,.21,.22,.11,.07,.57),(.54,.73,.34,.10,.05,.56),(.76,.23,.12,.08,.12,.52)),
    "tire": ((.23,.18,.14,.13,-.06,.40),(.72,.22,.23,.15,.02,.53),(.47,.79,.35,.16,.06,.52)),
    "metal": ((.18,.35,.09,.24,-.05,.55),(.57,.25,.34,.11,.13,.60),(.78,.68,.18,.31,.10,.38)),
    "wheel_metal": ((.24,.24,.17,.12,-.12,.61),(.72,.23,.21,.13,.13,.68),(.79,.73,.11,.19,.10,.47)),
    "exhaust": ((.18,.53,.17,.40,.11,.72),(.62,.29,.37,.25,-.14,.64),(.86,.79,.13,.23,.03,.58)),
    "rubber": ((.42,.60,.35,.19,.31,.35),(.73,.20,.20,.20,.05,.43)),
}

CHIPS = {
    "apron": ((.126,.33,.026,.005,.20,.93),(.138,.312,.010,.007,.14,.86),
              (.833,.224,.016,.008,-.18,.89),(.819,.216,.008,.004,.23,.74),
              (.288,.493,.027,.005,-.15,.83),(.314,.484,.013,.003,-.07,.70),
              (.659,.291,.009,.007,.11,.81)),
    "inner": ((.231,.28,.038,.005,.23,.72),(.694,.355,.013,.005,.24,.82)),
    "right_cowl": ((.346,.194,.024,.004,.18,.93),(.438,.213,.018,.006,-.22,.84),
                   (.639,.393,.036,.004,-.06,.82),(.655,.404,.012,.003,.13,.80)),
    "left_cowl": ((.479,.459,.029,.006,.12,.90),(.513,.463,.012,.004,.11,.86),
                  (.222,.238,.020,.004,.08,.91),(.788,.378,.012,.005,-.28,.81)),
    "backbone": ((.727,.227,.041,.004,.14,.82),(.697,.206,.016,.005,.15,.85)),
    "fender": ((.286,.17,.030,.010,-.19,.94),(.303,.154,.014,.006,.08,.92),
               (.729,.25,.021,.008,.04,.90),(.755,.274,.013,.003,.19,.82),
               (.885,.63,.012,.009,.27,.84),(.549,.33,.025,.004,.06,.87)),
    "deck": ((.461,.124,.050,.005,.12,.87),(.491,.127,.023,.004,.02,.80),
             (.617,.879,.041,.006,-.05,.91),(.775,.499,.017,.007,.04,.71)),
    "headset": ((.297,.42,.018,.006,.12,.81),(.714,.70,.026,.005,.11,.82)),
    "backbone_top": ((.466,.53,.020,.007,-.20,.80),(.579,.45,.028,.004,.10,.84)),
}

HARD_WEAR = {
    "vinyl": ((.54,.42,.31,.14,.04,.49),(.25,.51,.12,.21,-.11,.43),(.66,.23,.18,.08,.32,.27)),
    "mat": ((.49,.29,.24,.10,-.19,.57),(.42,.71,.28,.08,.09,.68),(.59,.65,.10,.09,.08,.35)),
    "tire": ((.39,.44,.40,.12,.00,.49),(.66,.65,.31,.09,-.08,.48)),
    "metal": ((.48,.37,.17,.19,.11,.33),(.73,.63,.22,.12,.13,.51)),
    "wheel_metal": ((.53,.53,.13,.14,.11,.36),(.22,.59,.11,.17,-.22,.40),(.66,.31,.17,.08,.22,.33)),
    "exhaust": ((.58,.47,.23,.14,.25,.33),(.34,.68,.29,.17,.25,.42)),
    "rubber": ((.38,.49,.32,.15,.07,.47),(.65,.68,.21,.18,-.16,.34)),
}

PIGMENTS = {
    **{name: ((53, 83, 94), .50, .11) for name in ENAMEL_WASHES},
    "vinyl": ((35, 34, 31), .64, 0.0),
    "mat": ((41, 39, 35), .80, 0.0),
    "tire": ((36, 36, 34), .81, 0.0),
    "metal": ((133, 130, 117), .49, .62),
    "wheel_metal": ((116, 111, 99), .57, .55),
    "exhaust": ((57, 49, 43), .73, .37),
    "rubber": ((39, 37, 33), .75, 0.0),
}


def dab_mask(u, v, strokes):
    paint = np.zeros_like(u)
    for x, y, width, height, slant, opacity in strokes:
        paint = np.maximum(paint, opacity * _brush(u, v, x, y, width, height, slant))
    return paint


def texture_set(directory, stage):
    directory.mkdir(parents=True, exist_ok=True)
    size = TILE * GRID
    color = np.zeros((size, size, 3), dtype=np.float32)
    guide = color.copy()
    rough, metal, relief = (np.zeros((size, size), dtype=np.float32) for _ in range(3))
    for index, (name, (base, matte, metallic)) in enumerate(PIGMENTS.items()):
        u, v, rng = _surface_grid(TILE, 3506 + index)
        dust = np.zeros_like(u)
        chips = np.zeros_like(u)
        oxidation = np.zeros_like(u)
        polish = dab_mask(u, v, HARD_WEAR.get(name, ())) if stage >= 3 else np.zeros_like(u)
        wash = dab_mask(u, v, ENAMEL_WASHES.get(name, ()))
        grain = rng.normal(0, .82, size=u.shape).astype(np.float32)
        cloud = _noise(u, v, rng, ((5, .67), (19, .38), (96, .19)))
        if stage >= 2 and (name in ENAMEL_WASHES or stage >= 3):
            dust = dab_mask(u, v, ROAD_DEPOSITS[name]) * np.clip(.75 + .60 * cloud, .30, 1.0)
            if name == "wheel_metal":
                dish = np.hypot(u - .50, v - .50)
                dust = np.maximum(dust, .32 * np.exp(-((dish - .36) / .07) ** 2))
            chip_field = dab_mask(u, v, CHIPS.get(name, ()))
            chips = np.clip((chip_field + .13 * cloud - .30) * 2.2, 0, 1)
            oxidation = np.clip((chip_field + .17 * cloud - .16) * 1.40, 0, .60)
        if name == "tire":
            seam_falloff = np.minimum(1.0, 10 * np.minimum(u, 1 - u))
            cloud *= seam_falloff
            dust *= seam_falloff
            polish *= seam_falloff
        row, col = divmod(index, GRID)
        area = np.s_[row*TILE:(row+1)*TILE, col*TILE:(col+1)*TILE]
        out = (np.array(base, dtype=np.float32) + (grain + 6.6 * cloud)[:,:,None]
               + wash[:,:,None] * (31, 32, 29) + polish[:,:,None] * (25, 20, 13)
               + dust[:,:,None] * (45, 31, 13))
        primer = np.array((155, 150, 131), dtype=np.float32)
        rust = np.array((106, 67, 41), dtype=np.float32)
        out += (rust - out) * oxidation[:,:,None] * .46
        out += (primer - out) * chips[:,:,None] * .62
        color[area] = out
        guide[area] = np.stack((oxidation, polish + wash, dust), axis=-1)
        rough[area] = np.clip(matte + .049 * cloud + .16 * dust + .11 * oxidation
                              + .095 * wash - .20 * polish, .20, .93)
        metal[area] = np.clip(metallic * (1 - .58 * dust) + .13 * chips, 0, 1)
        relief[area] = .045 * cloud + .016 * grain + .050 * dust - .072 * chips
    _write_png(directory / "chetak_brush_layers.png", _to_bytes(255 * guide))
    return _save_texture_set(directory, "chetak_antique_enamel", color, rough, metal, relief)


def part_zone(name, material):
    name = name.casefold()
    if ("glaze" in material or "lens" in material or "glass" in material
            or "reflector" in name or "headlamp retaining ring" in name):
        return None
    if name.startswith("cast handlebar wing"):
        return "headset"
    if material.endswith("petrolblueenamel"):
        if name.startswith("curved steel leg shield"):
            return "apron"
        if name.startswith("right pressed side") or name.startswith(("pressed engine cooling", "pressed cooling louvre")):
            return "right_cowl"
        if name.startswith("left pressed side") or "tool compartment door" in name:
            return "left_cowl"
        if name.startswith(("step-through floor", "raised frame tunnel")):
            return "deck"
        if name.startswith("steel backbone"):
            return "backbone"
        if "mudguard shell" in name or "front pressed skirt" in name:
            return "fender"
        if "nacelle" in name or "handlebar" in name:
            return "headset"
        if "horncast" in name or "steering bearing" in name or "indicator carrier" in name:
            return "apron"
        return "backbone_top"
    if material.endswith("blackvinyl"):
        return "vinyl"
    if "tire" in name:
        return "tire"
    if "exhaust" in name or "muffler" in name:
        return "exhaust"
    if name.startswith(("fitted rubber floor mat", "shallow floor mat tread")):
        return "mat"
    if any(part in name for part in ("pressed rim", "rim lip", "dished wheel cover", "centre cover cap",
                                     "stepped brake drum", "drum fastener", "cover flange fastener", "spare pressed backing")):
        return "wheel_metal"
    if material.endswith(("chrome", "polishedtrim", "pressedsteel", "darkstandsteel")):
        return "metal"
    if material.endswith(("rubber", "seatframeblackenamel")):
        return "rubber"
    return None


def chart(zone, name, bounds, vertex, normal, fallback):
    x, y, z = vertex
    basis = ((1, 2), (0, 2), (0, 1))
    low, high = bounds
    if zone in {"apron", "inner"} and abs(normal.x) > .18:
        if name.startswith("Curved steel leg shield") and normal.x < -.18:
            zone = "inner"
        return zone, .5 + y / .520, (z - .37) / .60
    if zone in {"right_cowl", "left_cowl"} and abs(normal.y) > .19:
        return zone, (x + .875) / .66, (z - .305) / .375
    if zone == "backbone" and normal.z > .65:
        return "backbone_top", (x + .89) / .85, .5 + y / .43
    if zone == "backbone":
        return zone, (x + .89) / .85, (z - .26) / .56
    if zone == "fender" and abs(normal.y) < .86:
        return zone, .5 + y / .206, (atan2(z - .216, x - .615) - .30) / 1.94
    if zone in {"deck", "mat"}:
        if normal.z > -.85 and abs(normal.z) > .26:
            return zone, (x + .31) / .78, .5 + y / .477
        if zone == "deck" and abs(normal.y) > .24:
            return zone, (x + .31) / .78, .5 + y / .477 + normal.y * (z - .30) * .27
    if zone == "headset" and abs(normal.x) > .26:
        return zone, .5 + y / .65, (z - .98) / .215
    if zone == "tire":
        center = (low + high) / 2
        dx, dy, dz = vertex - center
        spare = "spare" in name.casefold()
        side = dy if spare else dx
        across = dx if spare else dy
        u = ((atan2(dz, side) / (2 * pi)) + .5) % 1
        # V follows a continuous section around the tire. Changing projection
        # from face to face would place a visible boundary across the sidewall.
        v = .12 + .76 * (hypot(side, dz) - .118) / .11 + .065 * across / .052
        return zone, u, v
    a, b = basis[fallback]
    return zone, (vertex[a] - low[a]) / max(.001, high[a] - low[a]), (vertex[b] - low[b]) / max(.001, high[b] - low[b])


def map_surface(obj, base_zone):
    if obj.get("preserve_optical_uv"):
        return
    data = obj.data
    molded_tire_chart = data.uv_layers.get("TireProfile") if base_zone == "tire" else None
    tire_corners = [tuple(corner.uv) for corner in molded_tire_chart.data] if molded_tire_chart else None
    for prior in list(data.uv_layers):
        if prior.name != "Surface":
            data.uv_layers.remove(prior)
    uv = data.uv_layers.get("Surface") or data.uv_layers.new(name="Surface")
    data.uv_layers.active = uv
    uv.active_render = True
    points = np.array([vertex.co for vertex in data.vertices])
    bounds = points.min(axis=0), points.max(axis=0)
    for face in data.polygons:
        fallback = max(range(3), key=lambda axis: abs(face.normal[axis]))
        corners = ([(base_zone, *tire_corners[i]) for i in face.loop_indices] if tire_corners is not None else
                   [chart(base_zone, obj.name, bounds, points[data.loops[i].vertex_index],
                          face.normal, fallback) for i in face.loop_indices])
        us = [u for _, u, _ in corners]
        seam = base_zone == "tire" and tire_corners is None and max(us) - min(us) > .5
        if seam:
            corners = [(tile, 1.0 if u < .5 else u, v) for tile, u, v in corners]
        double_area = sum(a[1] * b[2] - a[2] * b[1] for a, b in zip(corners, corners[1:] + corners[:1]))
        if abs(double_area) < 1e-8:
            projected = (points[data.loops[i].vertex_index] for i in face.loop_indices)
            corners = [(base_zone, u, v) for _, u, v in
                       (chart(None, obj.name, bounds, vertex, face.normal, fallback) for vertex in projected)]
        for index, (tile, u, v) in zip(face.loop_indices, corners, strict=True):
            if tile is None:
                uv.data[index].uv = (u, v)
                continue
            tile_y, tile_x = divmod(tuple(PIGMENTS).index(tile), GRID)
            u = MARGIN + (1 - 2 * MARGIN) * min(1.0, max(0.0, u))
            v = MARGIN + (1 - 2 * MARGIN) * min(1.0, max(0.0, v))
            uv.data[index].uv = ((tile_x + u) / GRID, (GRID - 1 - tile_y + v) / GRID)


def apply_paint(scene_objects, directory, stage=3):
    """Apply and pack the artist-authored texture set. Stage 3 is the release finish."""
    source = texture_set(Path(directory).resolve(), stage)
    materials = {}
    enamel = "Chetak_Antique_Petrol_Enamel"
    for obj in scene_objects:
        if obj.type != "MESH" or not obj.data.materials or not obj.data.polygons:
            continue
        zone = part_zone(obj.name, obj.data.materials[0].name.casefold())
        if stage < 3 and zone not in ENAMEL_WASHES:
            zone = None
        map_surface(obj, zone)
        if zone is None:
            continue
        name = enamel if zone in ENAMEL_WASHES else "Chetak_Antique_" + zone.title()
        if name not in materials:
            base, rough, metallic = PIGMENTS[zone]
            mat = _material(name, base, rough, metallic=metallic, texture_set=source)
            nodes = mat.node_tree.nodes
            nodes.active = next(node for node in nodes if node.label == "Painted color")
            for node in nodes:
                if node.type == "TEX_IMAGE" and not node.image.packed_file:
                    node.image.pack()
            materials[name] = mat
        obj.data.materials[0] = materials[name]
    return source
