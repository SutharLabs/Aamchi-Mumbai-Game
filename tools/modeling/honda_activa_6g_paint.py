"""Paint layers and panel-local UVs for the Activa 6G exterior and running gear."""

from math import atan2, pi

import numpy as np

from padmini_taxi_surfaces import _material, _save_texture_set, _surface_grid, _to_bytes, _write_png


TILE = 512
GRID = 4
PADDING = 12

# Each dab is a start and end in the panel's UV painter coordinates, brush radius,
# and opacity. Soft streaks follow real contact zones and panel edges.
PALETTE = {
    "apron": ((78, 80, 80), .49, .17, .038,
              ((.09,.27,.12,.64,.045,.50), (.91,.27,.88,.61,.046,.55)),
              ((.30,.83,.66,.86,.048,.26),),
              ((.22,.12,.72,.16,.07,.61), (.61,.27,.65,.33,.025,.21))),
    "cowl": ((81, 82, 82), .50, .14, .035,
             ((.13,.44,.30,.32,.048,.54), (.71,.31,.88,.42,.05,.50)),
             ((.40,.82,.65,.82,.048,.35), (.11,.52,.18,.57,.018,.25)),
             ((.45,.30,.57,.29,.07,.30),)),
    "fender": ((78, 79, 79), .49, .18, .040,
               ((.11,.18,.16,.84,.05,.44), (.89,.18,.85,.84,.05,.46)),
               ((.48,.34,.49,.49,.033,.34),),
               ((.12,.07,.72,.09,.09,.73), (.19,.76,.67,.89,.07,.58), (.79,.19,.85,.54,.04,.52))),
    "sides": ((77, 80, 81), .49, .17, .036,
              ((.08,.53,.18,.65,.053,.50), (.61,.84,.94,.80,.06,.39)),
              ((.34,.66,.52,.67,.032,.25), (.73,.52,.85,.50,.020,.19)),
              ((.16,.18,.76,.27,.08,.63), (.16,.30,.22,.38,.045,.46))),
    "sill": ((72, 74, 73), .58, .12, .035,
             ((.08,.26,.90,.24,.080,.55),), ((.27,.48,.41,.47,.027,.48),),
             ((.15,.43,.86,.36,.11,.62), (.73,.42,.88,.48,.055,.57))),
    "vinyl": ((37, 37, 35), .65, .00, .09,
              ((.24,.19,.75,.21,.05,.74), (.12,.35,.16,.74,.065,.36)),
              ((.33,.45,.58,.47,.15,.43), (.49,.59,.73,.62,.125,.37), (.42,.78,.60,.79,.04,.25)),
              ((.15,.85,.83,.89,.04,.27),)),
    "floor": ((43, 43, 40), .80, .00, .13,
              ((.12,.16,.88,.14,.068,.34), (.12,.85,.88,.86,.068,.36)),
              ((.28,.29,.49,.35,.06,.50), (.29,.65,.45,.69,.066,.45)),
              ((.22,.33,.64,.37,.105,.70), (.22,.65,.66,.64,.10,.72), (.70,.45,.82,.54,.075,.60))),
    "knees": ((35, 36, 35), .71, .00, .085,
              ((.14,.30,.23,.68,.06,.53), (.83,.26,.77,.78,.061,.51)),
              ((.21,.32,.30,.38,.04,.45), (.75,.33,.66,.47,.046,.41)),
              ((.24,.15,.76,.18,.096,.65),)),
    "rubber": ((34, 33, 31), .82, .00, .067,
               ((.19,.27,.35,.18,.082,.38), (.65,.18,.83,.32,.075,.37)),
               ((.30,.59,.35,.62,.034,.37),),
               ((.20,.27,.27,.58,.076,.49), (.70,.19,.79,.56,.093,.54), (.39,.81,.66,.84,.063,.43))),
    "steel": ((162, 165, 165), .40, .61, .032,
              ((.23,.33,.35,.43,.10,.53), (.66,.60,.75,.67,.08,.49)),
              ((.42,.82,.62,.82,.041,.48), (.23,.46,.28,.52,.021,.39)),
              ((.24,.25,.76,.30,.12,.58), (.62,.54,.69,.61,.065,.33))),
    "transmission": ((114, 116, 116), .47, .48, .050,
                     ((.09,.41,.16,.66,.07,.39), (.50,.18,.91,.29,.068,.56)),
                     ((.21,.53,.38,.55,.025,.52), (.66,.64,.82,.66,.030,.43)),
                     ((.13,.22,.80,.38,.11,.48), (.70,.45,.85,.61,.080,.48))),
    "controls": ((41, 42, 41), .54, .00, .070,
                 ((.14,.30,.82,.26,.07,.51),), ((.23,.58,.54,.63,.11,.49),),
                 ((.73,.39,.83,.50,.068,.46),)),
    "brightwork": ((197, 200, 200), .26, .89, .016,
                   ((.11,.22,.88,.26,.075,.48),), ((.15,.53,.78,.58,.032,.38),),
                   ((.20,.35,.38,.40,.048,.34),)),
    "clear_lens": ((143, 151, 154), .20, .32, .019,
                   ((.12,.22,.89,.23,.07,.43),), ((.26,.73,.81,.70,.07,.33),),
                   ((.20,.34,.30,.40,.026,.16),)),
    "tail_lens": ((165, 24, 24), .235, .09, .025,
                  ((.12,.22,.90,.24,.08,.54),), ((.23,.72,.77,.73,.07,.40),),
                  ((.23,.31,.42,.41,.057,.22),)),
    "indicator": ((198, 104, 30), .27, .15, .028,
                  ((.11,.31,.91,.25,.08,.47),), ((.28,.71,.73,.68,.067,.33),),
                  ((.27,.35,.46,.37,.052,.24),)),
}

FINISHES = {
    "paint": "sides", "cowl_paint": "cowl", "tire": "rubber", "cloth": "vinyl", "floor": "floor",
    "plastic": "knees", "trim": "rubber", "black_satin": "controls", "steel": "steel",
    "cast_aluminium": "transmission", "chrome": "brightwork", "clear": "clear_lens",
    "lamp": "clear_lens", "red": "tail_lens", "orange": "indicator",
}


def brush_layer(u, v, strokes):
    layer = np.zeros_like(u)
    for ax, ay, bx, by, radius, opacity in strokes:
        dx, dy = bx - ax, by - ay
        along = np.clip(((u - ax) * dx + (v - ay) * dy) / (dx * dx + dy * dy), 0, 1)
        radius_at_point = radius * (.78 + .22 * np.sin(pi * along))
        distance2 = (u - ax - along * dx)**2 + (v - ay - along * dy)**2
        layer = np.maximum(layer, opacity * np.exp(-2.3 * distance2 / radius_at_point**2))
    return layer


def paint_atlas(directory):
    directory.mkdir(parents=True, exist_ok=True)
    size = GRID * TILE
    color = np.empty((size, size, 3), dtype=np.float32)
    layout = np.empty_like(color)
    roughness, metal, height = [np.empty((size, size), dtype=np.float32) for _ in range(3)]
    for index, (key, (base, matte, metallic, grain_scale, shade, rub, deposit)) in enumerate(PALETTE.items()):
        u, v, rng = _surface_grid(TILE, 601 + index)
        dust = brush_layer(u, v, deposit)
        polish = brush_layer(u, v, rub)
        shaded = brush_layer(u, v, shade)
        grit = rng.normal(0, .72, size=u.shape)
        satin = np.sin(2 * pi * (18 * u + 10 * v)) * .26
        # RGB layout preserves each artist-placed layer independently of the fine material grain.
        row, col = divmod(index, GRID)
        window = np.s_[row*TILE:(row+1)*TILE, col*TILE:(col+1)*TILE]
        layout[window] = np.stack((shaded, polish, dust), axis=-1)
        color[window] = (np.array(base) + (grit + satin)[:, :, None] +
                         polish[:, :, None] * (10, 10, 9) + dust[:, :, None] * (13, 10, 7) -
                         shaded[:, :, None] * (9, 9, 9))
        roughness[window] = matte + .13*dust - .14*polish + .013*grit
        metal[window] = metallic * (1 - .31*dust)
        height[window] = grain_scale * (grit + satin) + .09*dust
    _write_png(directory / "activa_artist_brush_layers.png", _to_bytes(255 * layout))
    return _save_texture_set(directory, "activa_hand_painted_atlas", color, roughness, metal, height)


def atlas_materials(vehicle, directory):
    atlas = paint_atlas(directory)
    labels = {"paint": "Matte Axis Grey panels", "cowl_paint": "Matte Axis Grey cowl",
              "lamp": "Silver LED reflector", "clear": "Clear molded lenses", "trim": "Rubber trim"}
    for key, tile in FINISHES.items():
        base, rough, metallic, *_ = PALETTE[tile]
        finish = labels.get(key, tile.replace("_", " ").title())
        coat = .055 if key in {"paint", "cowl_paint"} else .15 if key in {"clear", "red", "orange"} else 0
        vehicle.finish[key] = _material("Activa | " + finish, base, rough, metallic=metallic, coat=coat, texture_set=atlas)


def paint_zone(obj, vehicle):
    mat = obj.data.materials[0]
    zone = next((tile for key, tile in FINISHES.items() if mat == vehicle.finish.get(key)), None)
    if zone == "sides":
        name = obj.name.casefold()
        if name.startswith("apron"):
            return "apron"
        if "fender" in name or "mudguard" in name:
            return "fender"
        if name.startswith("floorboard"):
            return "sill"
    return zone


def panel_uv(obj, vehicle):
    zone = paint_zone(obj, vehicle)
    if not zone:
        return
    tile_y, tile_x = divmod(tuple(PALETTE).index(zone), GRID)
    layers = obj.data.uv_layers
    for prior in list(layers):
        if prior.name != "UVMap":
            layers.remove(prior)
    uv = layers.get("UVMap") or layers.new(name="UVMap")
    layers.active = uv
    uv.active_render = True
    vertices = [obj.matrix_world @ vertex.co for vertex in obj.data.vertices]
    overall = np.array(vertices)
    low, high = overall.min(axis=0), overall.max(axis=0)
    span = np.maximum(high - low, .008)
    pad = PADDING / TILE
    for face in obj.data.polygons:
        axis = max(range(3), key=lambda i: abs(face.normal[i]))
        horizontal, vertical = ((1, 2), (0, 2), (0, 1))[axis]
        loops = list(face.loop_indices)
        for index in loops:
            x, y, z = p = vertices[obj.data.loops[index].vertex_index]
            if zone == "apron":
                u, v = .5 + y/.46, (z-.47)/.47
            elif zone == "cowl":
                u, v = .5 + y/.56, (z-.935 + .45*(.435-x))/.205
            elif zone == "fender":
                u, v = .5 + y/.16, (atan2(z-.2334, x-.630)-.18)/1.93
            elif zone in {"sides", "sill"}:
                u, v = (x+.90)/1.11, (z-.235)/.50
            elif zone == "floor":
                u, v = (x+.38)/.75, .5 + y/.48
            else:
                u = (p[horizontal] - low[horizontal]) / span[horizontal]
                v = (p[vertical] - low[vertical]) / span[vertical]
            u, v = [pad + (1 - 2*pad) * min(1., max(0., value)) for value in (u, v)]
            uv.data[index].uv = ((tile_x + u) / GRID, (GRID - 1 - tile_y + v) / GRID)
