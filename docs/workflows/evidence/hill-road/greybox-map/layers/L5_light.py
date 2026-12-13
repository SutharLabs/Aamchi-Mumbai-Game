"""L5 lighting and atmosphere: physical Mumbai daylight (or a dusk preset), multiple-scattering sky, coastal haze,
AgX exposure, lamp emission and Cycles settings for the render nodes. Creates/edits lights, world, view and render
settings only (no geometry, no greybox materials). Runs last; works with or without L1..L4.

Args (after "--" on the driver command line):
  --night              dusk preset (sun below the horizon, warm horizon band and sky glow, lamp heads glow and bloom,
                       a warm 3500 K pool on every lamp sized against the automatic exposure)
  --l5-date=YYYY-MM-DD --l5-time=HH:MM   local IST date/time (default 2026-02-01 16:30 day, 19:00 night)
  --l5-ev=<stops>      exposure override (camera only: lamp and pool power stay fixed)
  --l5-haze=<1/m>      ground-level haze extinction override (0 = off); thinned with camera height (HAZE_H)
  --l5-pools=<n>       cap on street-light pools in the dusk preset (default 1000 = every lamp, 0 = none)
  --samples=<n>        keep the driver's sample count instead of L5's final setting
Sky radiometry: SKY_TABLE was probed once from Blender 5.3's MULTIPLE_SCATTERING sky with AEROSOL below (equirect
cosine-weighted sky irradiance at Background strength 1, and the sun disc's normal irradiance from a 1.6 degree
crop); the sun lamp and the sky therefore keep the sky model's own sun/sky ratio and colours. Re-probe if AEROSOL
changes.
"""
import bpy, math, os, sys
from mathutils import Vector
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C

LAT, LON, TZ = 19.05, 72.83, 5.5            # Ranwar / Hill Road, Bandra West; IST
DAY = ("2026-02-01", "16:30")               # dry season, late afternoon: long warm shadows on west-facing facades
DUSK = ("2026-02-01", "19:00")              # ~30 min after sunset, end of civil twilight (blue hour)
AEROSOL = 5.0                               # sky aerosol density (1 = clear): light coastal haze
K = 0.04                                    # scene units per sky-model unit (sun lamp ~4 at the hero time)
HAZE = 0.00025                              # ground-level aerial-perspective extinction 1/m (visibility ~16 km)
HAZE_H = 250.0                              # haze scale height (m): low coastal/urban layer, aerial cameras see through less
MIST_D = 5000.0                             # mist pass depth (m); sky pixels read 1.0
SKY_Z = 20000.0                             # one-sample depth beyond which a pixel is sky (map + overview reach < 5 km)
ADAPT = 0.55                                # fraction of the light drop the exposure compensates at dusk
WB_DUSK_K = 7500.0                          # dusk white point: takes some of the blue-hour cast off without killing it
LAMP_K = 3500                               # street-lamp colour temperature (warm LED / sodium mix)
LAMP_RGB = (1.0, 0.552, 0.25)               # linear sRGB of a 3500 K blackbody, normalised
BAND_RGB = (1.0, 0.42, 0.16)                # afterglow colour of the low western sky after sunset
BAND_GAIN = 3.5                             # afterglow band peak radiance relative to the mean horizon radiance
BAND_FLOOR = 0.35                           # band strength away from the sun: Mumbai's sodium/LED sky glow rings the horizon
POOL_V = 0.35                               # dusk road radiance under a lamp 8.5 m up, after exposure (AgX mid grey = 0.18)
ROAD_ALB = 0.15                             # asphalt/paver albedo used to size the pools
LENS_V = 12.0                               # dusk lens radiance after exposure: a glowing head that AgX rolls to warm white
BLOOM_T = 3.0                               # dusk bloom threshold after exposure: only lamp heads and the nearest pools bloom
EV_BASE = 0.5                               # base exposure: greybox mid-tones match the L0 review light
LOOK = "AgX - Base Contrast"
WB_K = 5800.0                               # mild daylight white balance (keeps the low sun warm)
# el(deg): (sky horizontal irradiance rgb, sun disc normal irradiance rgb, mean horizon radiance rgb) at aerosol 5
SKY_TABLE = [
    (-12, (0.001, 0.006, 0.023), (0, 0, 0), (0.003, 0.007, 0.017)),
    (-9, (0.003, 0.015, 0.058), (0, 0, 0), (0.007, 0.018, 0.042)),
    (-8, (0.004, 0.021, 0.079), (0, 0, 0), (0.010, 0.024, 0.056)),
    (-7, (0.006, 0.028, 0.108), (0, 0, 0), (0.014, 0.033, 0.077)),
    (-6, (0.010, 0.039, 0.148), (0, 0, 0), (0.022, 0.046, 0.104)),
    (-3, (0.137, 0.191, 0.485), (0, 0, 0), (0.125, 0.141, 0.258)),
    (0, (1.125, 1.198, 1.853), (0, 0, 0), (1.700, 0.721, 0.595)),
    (3, (3.146, 3.456, 4.588), (18.02, 5.91, 0.15), (8.686, 4.490, 1.825)),
    (6, (5.196, 6.063, 8.080), (50.55, 25.39, 5.77), (15.297, 9.954, 4.907)),
    (10, (7.501, 9.165, 12.495), (82.14, 51.62, 20.66), (18.669, 14.382, 9.053)),
    (15, (9.698, 12.152, 16.706), (105.93, 75.18, 39.52), (17.622, 15.224, 11.439)),
    (20, (11.352, 14.417, 19.887), (120.40, 90.91, 54.65), (15.459, 14.342, 11.992)),
    (25, (12.646, 16.218, 22.474), (129.94, 101.81, 66.27), (13.800, 13.440, 12.051)),
    (30, (13.695, 17.701, 24.661), (136.60, 109.67, 75.21), (12.749, 12.840, 12.064)),
    (40, (15.309, 20.023, 28.188), (145.16, 120.04, 87.70), (11.814, 12.360, 12.239)),
    (55, (16.963, 22.444, 31.969), (151.95, 128.50, 98.48), (11.643, 12.432, 12.694)),
    (75, (18.180, 24.245, 34.832), (155.85, 133.44, 105.00), (11.886, 12.753, 13.163)),
]
LUM = (0.2126, 0.7152, 0.0722)
lum = lambda c: sum(a * b for a, b in zip(c, LUM))


def solar_position(date, hhmm, lat=LAT, lon=LON, tz=TZ):
    """NOAA general solar position (Spencer series). Returns (azimuth deg clockwise from true north, elevation deg
    incl. refraction, UTC hour). Accurate to ~0.1 deg, ample for lighting."""
    y, mo, d = (int(v) for v in date.split("-")); h, mi = (int(v) for v in hhmm.split(":"))
    leap = y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)
    doy = sum([31, 29 if leap else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][:mo - 1]) + d
    hour = h + mi / 60.0
    g = 2 * math.pi / (366 if leap else 365) * (doy - 1 + (hour - tz - 12) / 24.0)
    eqt = 229.18 * (0.000075 + 0.001868 * math.cos(g) - 0.032077 * math.sin(g) - 0.014615 * math.cos(2 * g) - 0.040849 * math.sin(2 * g))
    dec = (0.006918 - 0.399912 * math.cos(g) + 0.070257 * math.sin(g) - 0.006758 * math.cos(2 * g) + 0.000907 * math.sin(2 * g)
           - 0.002697 * math.cos(3 * g) + 0.00148 * math.sin(3 * g))
    tst = hour * 60 + eqt + 4 * lon - 60 * tz                       # true solar time, minutes
    ha = math.radians(tst / 4.0 - 180.0); phi = math.radians(lat)
    cz = max(-1.0, min(1.0, math.sin(phi) * math.sin(dec) + math.cos(phi) * math.cos(dec) * math.cos(ha)))
    el = 90.0 - math.degrees(math.acos(cz))
    az = (math.degrees(math.atan2(math.sin(ha), math.cos(ha) * math.sin(phi) - math.tan(dec) * math.cos(phi))) + 180.0) % 360.0
    if el > -0.575:                                                  # Saemundsson refraction (degrees)
        el += 1.02 / math.tan(math.radians(el + 10.3 / (el + 5.11))) / 60.0
    return az, el, hour - tz


def sky_at(el):
    """Linear interpolation of SKY_TABLE at elevation el (deg)."""
    T = SKY_TABLE; el = max(T[0][0], min(T[-1][0], el))
    for a, b in zip(T, T[1:]):
        if a[0] <= el <= b[0]:
            f = (el - a[0]) / (b[0] - a[0])
            return [tuple(x + (y - x) * f for x, y in zip(a[i], b[i])) for i in (1, 2, 3)]


def scene_frame():
    """Blender-space unit vectors (north, east) on the ground plane from scene.json north_xz."""
    n = C.V(*C.S["north_xz"]); n.z = 0; n.normalize()
    return n, Vector((n.y, -n.x, 0.0))                               # east = north rotated clockwise seen from +Z


def arg(args, k, d=None):
    return next((a.split("=", 1)[1] for a in args if a.startswith("--" + k + "=")), d)


def set_sun(scn, d, sun_n):
    so = bpy.data.objects.get("sun")
    if so is None or so.type != "LIGHT" or so.data.type != "SUN":
        so = bpy.data.objects.new("L5_sun", bpy.data.lights.new("L5_sun", "SUN")); scn.collection.objects.link(so)
    so.rotation_mode = "QUATERNION"; so.rotation_quaternion = d.to_track_quat("Z", "Y")   # light shines along -Z = -d
    e = lum(sun_n) * K; li = so.data
    li.energy = e; li.color = tuple(c / max(sun_n) for c in sun_n) if e > 0 else (1, 1, 1)
    li.angle = math.radians(0.53); so.hide_render = e <= 0
    try: li.cycles.max_bounces = 1024
    except Exception: pass
    return so


def set_world(scn, az_rot, el, band=0.0, sun_h=None):
    """Physical sky (+ for dusk an afterglow band low on the horizon, strongest towards the set sun; `band` is its peak
    radiance in sky-model units). The band also lights the scene, which warms the ambient."""
    w = scn.world or bpy.data.worlds.new("world"); scn.world = w; w.use_nodes = True
    N = w.node_tree.nodes; L = w.node_tree.links
    for n in list(N): N.remove(n)
    out = N.new("ShaderNodeOutputWorld"); bg = N.new("ShaderNodeBackground"); sky = N.new("ShaderNodeTexSky")
    out.location, bg.location, sky.location = (300, 0), (100, 0), (-200, 0)
    # below the horizon the physical sky is a dark ground; aerial views see that past the map edge, so fold every
    # downward ray onto a direction ~2 degrees above the horizon (the hazy horizon band), as a real distant city would read
    tc = N.new("ShaderNodeTexCoord"); sep = N.new("ShaderNodeSeparateXYZ"); mx = N.new("ShaderNodeMath"); cmb = N.new("ShaderNodeCombineXYZ")
    nrm = N.new("ShaderNodeVectorMath"); mx.operation = "MAXIMUM"; mx.inputs[1].default_value = 0.035; nrm.operation = "NORMALIZE"
    L.new(tc.outputs["Generated"], sep.inputs[0]); L.new(sep.outputs[0], cmb.inputs[0]); L.new(sep.outputs[1], cmb.inputs[1])
    L.new(sep.outputs[2], mx.inputs[0]); L.new(mx.outputs[0], cmb.inputs[2]); L.new(cmb.outputs[0], nrm.inputs[0]); L.new(nrm.outputs[0], sky.inputs[0])
    types = [e.identifier for e in sky.bl_rna.properties["sky_type"].enum_items]
    stype = next(t for t in ("MULTIPLE_SCATTERING", "NISHITA", "SINGLE_SCATTERING", "HOSEK_WILKIE", "PREETHAM") if t in types)
    sky.sky_type = stype
    if stype in ("MULTIPLE_SCATTERING", "SINGLE_SCATTERING", "NISHITA"):
        sky.sun_disc = False                                         # the sun lamp carries the direct light (no double count)
        sky.sun_elevation = math.radians(el); sky.sun_rotation = az_rot
        sky.altitude = 30.0; sky.air_density = 1.0; sky.aerosol_density = AEROSOL; sky.ozone_density = 1.0
        strength = K
    else:                                                            # analytic fallback: unit-less, rough match
        sky.sun_direction = (math.sin(az_rot) * math.cos(math.radians(el)), math.cos(az_rot) * math.cos(math.radians(el)), math.sin(math.radians(el)))
        sky.turbidity = 5.0; sky.ground_albedo = 0.3; strength = 0.12
    bg.inputs["Strength"].default_value = strength
    col = sky.outputs[0]
    if band > 0 and sun_h is not None:
        s2 = N.new("ShaderNodeSeparateXYZ"); L.new(nrm.outputs[0], s2.inputs[0])
        mr = N.new("ShaderNodeMapRange"); mr.interpolation_type = "SMOOTHSTEP"; L.new(s2.outputs[2], mr.inputs["Value"])
        mr.inputs["From Min"].default_value, mr.inputs["From Max"].default_value = 0.0, 0.22
        mr.inputs["To Min"].default_value, mr.inputs["To Max"].default_value = 1.0, 0.0
        dot = N.new("ShaderNodeVectorMath"); dot.operation = "DOT_PRODUCT"; L.new(nrm.outputs[0], dot.inputs[0])
        dot.inputs[1].default_value = (sun_h.x, sun_h.y, 0.0)
        def m(op, a, b):
            n = N.new("ShaderNodeMath"); n.operation = op
            for i, v in enumerate((a, b)):
                if isinstance(v, (int, float)): n.inputs[i].default_value = v
                else: L.new(v, n.inputs[i])
            return n.outputs[0]
        az_f = m("ADD", m("MULTIPLY", m("POWER", m("MAXIMUM", dot.outputs["Value"], 0.0), 2.0), 1.0 - BAND_FLOOR), BAND_FLOOR)   # floor opposite .. 1 towards the sun
        fac = m("MULTIPLY", m("MULTIPLY", mr.outputs["Result"], az_f), band)
        mix = N.new("ShaderNodeMix"); mix.data_type = "RGBA"; mix.blend_type = "ADD"
        mix.inputs[7].default_value = (*BAND_RGB, 1.0)
        L.new(fac, mix.inputs[0]); L.new(sky.outputs[0], mix.inputs[6])      # Factor_Float, A_Color, B_Color (by index)
        col = mix.outputs[2]
    L.new(col, bg.inputs[0]); L.new(bg.outputs[0], out.inputs[0])
    return w, stype, strength


def set_haze(scn, sigma, color, bloom=0.0):
    """Aerial perspective in the compositor: L = L0*T + Lhaze*(1-T), T = exp(-sigma*d). d = min(anti-aliased mist,
    one-sample depth): at a silhouette against the sky the mist blends in the sky's 1.0 and would draw a haze halo, the
    depth sample does not. Sky pixels (depth beyond SKY_Z) are left to the sky model. Same model as Godot/Unreal
    exponential fog. bloom > 0 adds a Bloom glare above that scene-linear threshold (dusk lamp heads)."""
    vl = scn.view_layers[0]; vl.use_pass_mist = True; vl.use_pass_z = True
    ms = scn.world.mist_settings; ms.start = 0.0; ms.depth = MIST_D; ms.falloff = "LINEAR"
    ng = bpy.data.node_groups.get("L5_haze") or bpy.data.node_groups.new("L5_haze", "CompositorNodeTree")
    for n in list(ng.nodes): ng.nodes.remove(n)
    if not any(i.name == "Image" for i in ng.interface.items_tree):
        ng.interface.new_socket(name="Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    N, L = ng.nodes, ng.links
    rl = N.new("CompositorNodeRLayers"); rl.scene = scn; rl.layer = vl.name
    def math_node(op, a, b=None, clamp=False):
        m = N.new("ShaderNodeMath"); m.operation = op; m.use_clamp = clamp
        for i, v in enumerate((a, b)):
            if v is None: continue
            if isinstance(v, (int, float)): m.inputs[i].default_value = v
            else: L.new(v, m.inputs[i])
        return m.outputs[0]
    dist = math_node("MINIMUM", rl.outputs["Mist"], math_node("DIVIDE", rl.outputs["Depth"], MIST_D))
    od = math_node("MULTIPLY", dist, -sigma * MIST_D); od.node.name = "L5_sigma"   # set per camera by haze_pre
    t = math_node("EXPONENT", od)
    fog = math_node("SUBTRACT", 1.0, t)
    mr = N.new("ShaderNodeMapRange"); mr.clamp = True; L.new(rl.outputs["Depth"], mr.inputs["Value"])
    mr.inputs["From Min"].default_value, mr.inputs["From Max"].default_value = SKY_Z, SKY_Z * 1.1
    mr.inputs["To Min"].default_value, mr.inputs["To Max"].default_value = 1.0, 0.0
    fac = math_node("MULTIPLY", fog, mr.outputs["Result"], clamp=True)
    rgb = N.new("CompositorNodeRGB"); rgb.outputs[0].default_value = (*color, 1.0)
    mix = N.new("ShaderNodeMix"); mix.data_type = "RGBA"; mix.blend_type = "MIX"
    L.new(fac, mix.inputs[0]); L.new(rl.outputs["Image"], mix.inputs[6]); L.new(rgb.outputs[0], mix.inputs[7])   # Factor_Float, A_Color, B_Color
    img = mix.outputs[2]
    if bloom > 0:
        g = N.new("CompositorNodeGlare"); L.new(img, g.inputs["Image"])
        for k, v in (("Type", "Bloom"), ("Quality", "Medium"), ("Threshold", bloom), ("Smoothness", 0.5), ("Strength", 0.6), ("Size", 0.35)):
            g.inputs[k].default_value = v
        img = g.outputs["Image"]
    go = N.new("NodeGroupOutput"); L.new(img, go.inputs[0])
    scn.compositing_node_group = ng; scn.render.use_compositing = True
    scn["l5_haze_sigma0"] = sigma
    for h in [h for h in bpy.app.handlers.render_pre if getattr(h, "__name__", "") == "l5_haze_pre"]:
        bpy.app.handlers.render_pre.remove(h)
    bpy.app.handlers.render_pre.append(l5_haze_pre)
    return ng


def haze_factor(h):
    """Mean density along a ray from camera height h (m) down to street level, relative to street level, for an
    exponential haze layer of scale height HAZE_H: (H/h)(1 - exp(-h/H)). 1 at the ground, ~0.48 for the 430 m overview."""
    h = max(h, 1.0); return HAZE_H / h * (1.0 - math.exp(-h / HAZE_H))


def l5_haze_pre(scene, *_):
    """render_pre: scale the compositor haze by the active camera's height (drivers do not re-evaluate when the driver
    switches scene.camera between renders, a handler does - probed). Not saved with the .blend; the saved value is the
    street-level one."""
    ng = bpy.data.node_groups.get("L5_haze"); n = ng.nodes.get("L5_sigma") if ng else None
    if n is None or scene.camera is None or "l5_haze_sigma0" not in scene: return
    n.inputs[1].default_value = -scene["l5_haze_sigma0"] * haze_factor(scene.camera.matrix_world[2][3]) * MIST_D


def set_render(scn, args, night):
    c = scn.cycles; scn.render.engine = "CYCLES"; c.device = "CPU"
    if arg(args, "samples") is None: c.samples = 96 if night else 64
    c.use_adaptive_sampling = True; c.adaptive_threshold = 0.02; c.adaptive_min_samples = 16
    c.use_light_tree = True; c.use_guiding = False
    c.max_bounces = 6; c.diffuse_bounces = 3; c.glossy_bounces = 2; c.transmission_bounces = 4; c.transparent_max_bounces = 8
    c.volume_bounces = 0; c.caustics_reflective = False; c.caustics_refractive = False; c.blur_glossy = 1.0
    c.sample_clamp_direct = 0.0; c.sample_clamp_indirect = 6.0
    c.use_denoising = True
    for k, v in (("denoiser", "OPENIMAGEDENOISE"), ("denoising_prefilter", "ACCURATE"), ("denoising_quality", "HIGH")):
        try: setattr(c, k, v)
        except Exception: pass
    scn.render.film_transparent = False; scn.render.threads_mode = "AUTO"
    return {k: getattr(c, k) for k in ("samples", "adaptive_threshold", "adaptive_min_samples", "use_light_tree", "max_bounces",
                                       "diffuse_bounces", "glossy_bounces", "sample_clamp_direct", "sample_clamp_indirect")}


def lamp_emitters():
    """L3 (or any) lamp lens/emitter materials and the world-space centroids of their faces on visible objects."""
    mats = [m for m in bpy.data.materials if "lamp" in m.name.lower() and any(t in m.name.lower() for t in ("lens", "emit", "light", "glow", "bulb"))]
    pts = []
    for o in bpy.data.objects:
        if o.type != "MESH" or o.hide_render or not any(m in mats for m in o.data.materials): continue
        slots = {i for i, m in enumerate(o.data.materials) if m in mats}
        ps = [p.center for p in o.data.polygons if p.material_index in slots][:4096]
        if ps: pts.append(o.matrix_world @ (sum(ps, Vector()) / len(ps)))
    return mats, pts


def set_emission(mats, strength, color=None):
    for m in mats:
        if not m.use_nodes: continue
        p = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if p is not None:
            if color is not None: p.inputs["Emission Color"].default_value = (*color, 1)
            elif strength > 0 and max(p.inputs["Emission Color"].default_value[:3]) < 0.05:
                p.inputs["Emission Color"].default_value = (1.0, 0.72, 0.42, 1)
            p.inputs["Emission Strength"].default_value = strength
        for n in m.node_tree.nodes:
            if n.type == "EMISSION":
                n.inputs["Strength"].default_value = strength
                if color is not None: n.inputs["Color"].default_value = (*color, 1)


def lamp_heads():
    """Lamp-head positions (Blender) of every visible greybox street light (fallback when L3 has no lens emitters)."""
    heads = []
    for i, l in enumerate(C.S["lights"]):
        o = next((o for o in C.objs("lamp_%03d_" % i, "StreetLights")), None) if "StreetLights" in bpy.data.collections else None
        if o is None or o.hide_render: continue
        x, z = l["xz"]; ax, az = l["arm_dir"]; dv = C.V(ax, az); rz = math.atan2(dv.y, dv.x)
        reach, drop = (1.55, 0.26) if l["kind"] == "pole" else (0.85, 0.22)
        heads.append(C.V(x, z) + Vector((math.cos(rz) * reach, math.sin(rz) * reach, l["h"] - drop)))
    return heads


def set_pools(scn, cap, emitters, power):
    """One warm downward spot per lamp (L3 lens centroids, else greybox heads), all sharing one light datablock.
    Each pool is limited to 2 bounces so 240+ lamps stay cheap with the light tree."""
    col = C.coll("L5_Lights")
    for o in list(col.objects): bpy.data.objects.remove(o)
    pos = [(p - Vector((0, 0, 0.08)), "L3") for p in emitters] if emitters else [(h, "greybox") for h in lamp_heads()]
    if cap <= 0 or not pos: return 0, "none"
    pos.sort(key=lambda t: (round(t[0].x, 1), round(t[0].y, 1)))
    step = max(1.0, len(pos) / cap); pick = [pos[int(i * step)] for i in range(min(cap, len(pos)))]
    li = bpy.data.lights.get("L5_pool") or bpy.data.lights.new("L5_pool", "SPOT")
    li.energy = power; li.color = LAMP_RGB; li.spot_size = math.radians(120); li.spot_blend = 0.7
    li.shadow_soft_size = 0.15; li.use_shadow = True
    try: li.cycles.max_bounces = 2
    except Exception: pass
    for i, (p, _) in enumerate(pick):
        o = bpy.data.objects.new("L5_pool_%03d" % i, li); o.location = p; col.objects.link(o)   # spot points down (-Z)
    return len(pick), "+".join(sorted({s for _, s in pick}))


def apply(ctx):
    scn, args = ctx["scene"], ctx.get("args", [])
    night = "--night" in args
    date = arg(args, "l5-date", (DUSK if night else DAY)[0]); hhmm = arg(args, "l5-time", (DUSK if night else DAY)[1])
    az, el, utc = solar_position(date, hhmm)
    north, east = scene_frame()
    h = (north * math.cos(math.radians(az)) + east * math.sin(math.radians(az))).normalized()
    d = Vector((h.x * math.cos(math.radians(el)), h.y * math.cos(math.radians(el)), math.sin(math.radians(el))))
    az_rot = math.atan2(d.x, d.y)                                    # sky node: clockwise from Blender +Y (probed)
    sky_e, sun_n, hz = sky_at(el)
    sun = set_sun(scn, d, sun_n)
    band = BAND_GAIN * lum(hz) * max(0.0, min(1.0, (2.0 - el) / 6.0))   # afterglow fades in as the sun sets
    w, stype, strength = set_world(scn, az_rot, el, band, h)

    # exposure: AgX, white balance, and partial adaptation to the light level relative to the hero time
    e_now = lum(sky_e) + lum(sun_n) * max(0.0, math.sin(math.radians(el)))
    s_ref, n_ref, _ = sky_at(25.0); e_ref = lum(s_ref) + lum(n_ref) * math.sin(math.radians(25.0))
    auto_ev = EV_BASE + (ADAPT * math.log2(e_ref / max(e_now, 1e-4)) if e_now < e_ref else 0.0)
    ev = float(arg(args, "l5-ev", round(auto_ev, 2)))
    vs = scn.view_settings; vs.view_transform = "AgX"
    try: vs.look = LOOK
    except Exception: vs.look = "None"
    vs.exposure = ev; vs.gamma = 1.0; vs.use_curve_mapping = False
    try: vs.use_white_balance = True; vs.white_balance_temperature = WB_DUSK_K if night else WB_K; vs.white_balance_tint = 0.0
    except Exception: pass

    sigma = float(arg(args, "l5-haze", HAZE)); haze_rgb = tuple((c + 0.35 * band * b) * strength for c, b in zip(hz, BAND_RGB)); haze = "off"
    bloom = round(BLOOM_T / 2 ** ev, 5) if night else 0.0               # compositor is scene-linear (before the view exposure)
    if sigma > 0 or bloom > 0:
        try: set_haze(scn, max(sigma, 0.0), haze_rgb, bloom); haze = "compositor mist-pass exponential fog" if sigma > 0 else "off"
        except Exception as ex: haze = "sky aerosol only (compositor: %s)" % ex
    else:
        scn.compositing_node_group = None
    cyc = set_render(scn, args, night)

    # lamps: L3 lens emitters glow (warm at dusk); dusk adds one warm pool per lamp. Both are sized in display terms
    # against the automatic exposure, so --l5-ev acts as a camera exposure on fixed lights.
    mats, emitters = lamp_emitters()
    sky_k = lum(sky_e) * K
    emit = round(LENS_V / 2 ** auto_ev, 4) if night else 0.05
    set_emission(mats, emit, LAMP_RGB if night else None)
    pools, pool_src, power = 0, "day", 0.0
    if night:
        # Blender point/spot (probed): E = P/(4 pi d^2); road radiance E*albedo/pi reads POOL_V after exposure at 8.5 m
        power = round(POOL_V * math.pi / (ROAD_ALB * 2 ** auto_ev) * 4 * math.pi * 8.5 ** 2, 2)
        pools, pool_src = set_pools(scn, int(arg(args, "l5-pools", 1000)), emitters, power)
    else:
        col = bpy.data.collections.get("L5_Lights")
        if col:
            for o in list(col.objects): bpy.data.objects.remove(o)

    return {"preset": "dusk" if night else "day", "date": date, "time_ist": hhmm, "lat": LAT, "lon": LON,
            "sun_azimuth_deg": round(az, 2), "sun_elevation_deg": round(el, 2),
            "sun_dir_blender": [round(v, 4) for v in d], "north_blender": [round(v, 4) for v in north],
            "sun_object": sun.name, "sun_energy": round(sun.data.energy, 3), "sun_color_linear": [round(c, 3) for c in sun.data.color],
            "sun_angle_deg": 0.53, "sky_type": stype, "sky_aerosol": AEROSOL, "sky_strength": strength, "sky_rotation_deg": round(math.degrees(az_rot), 2),
            "sky_irradiance_h": [round(c * K, 3) for c in sky_e], "sun_irradiance_h": round(lum(sun_n) * K * max(0, math.sin(math.radians(el))), 3),
            "view": "AgX", "look": vs.look, "exposure_ev": ev, "white_balance_K": WB_DUSK_K if night else WB_K, "horizon_band": round(band * K, 4),
            "haze": haze, "haze_sigma_per_m": sigma, "haze_scale_height_m": HAZE_H, "haze_factor_overview_430m": round(haze_factor(430.0), 3), "haze_color_linear": [round(c, 4) for c in haze_rgb],
            "cycles": cyc, "lamp_emit_materials": [m.name for m in mats], "lamp_emitters": len(emitters), "lamp_emission": emit,
            "pool_lights": pools, "pool_source": pool_src, "pool_color_K": LAMP_K if night else None, "pool_power_W": power,
            "bloom_threshold_linear": bloom,
            "game_port": {"sun_az_from_north_deg": round(az, 1), "sun_el_deg": round(el, 1), "sun_lux_ratio_sun_to_sky": round(
                lum(sun_n) * max(0, math.sin(math.radians(el))) / max(lum(sky_e), 1e-6), 2), "fog_exp_density_per_m": sigma, "fog_height_scale_m": HAZE_H}}
