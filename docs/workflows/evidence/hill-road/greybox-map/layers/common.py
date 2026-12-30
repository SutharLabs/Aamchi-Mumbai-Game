"""Shared helpers for the layer pass (L1..L5) on top of the Ranwar greybox.

Every layer module defines apply(ctx) and only:
  * creates objects in its own collections (coll("L<n>_<Thing>")), names prefixed "L<n>_", or
  * swaps materials on existing greybox objects (never deletes or moves greybox geometry),
  * hides greybox placeholder objects it supersedes (o.hide_render = o.hide_viewport = True, and o["superseded_by"]),
    which the driver drops from the .glb export.
Determinism: use rng(tag) only. No network, no cloud generators. Textures come from tex/ (CC0 copies of the game's
prototype/world/textures, see tex/SOURCES.md) or are generated here from seeded noise (gen_texture).
glTF rule: Base Color must be a constant, an Image Texture (on the UV map) or Image x constant (Mix Multiply),
so the .glb that Unreal/Godot import carries the look. Procedural detail may feed Roughness/Bump for Cycles only.
"""
import bpy, bmesh, json, math, os, random, zlib
from mathutils import Vector, Matrix

LAYERS = os.path.dirname(os.path.abspath(__file__))
MAP = os.path.dirname(LAYERS)
TEX = os.path.join(LAYERS, "tex")
SEED = 20261127
V = lambda x, z, y=0.0: Vector((x, -z, y))          # game (x, z, y-up) -> Blender (x, -z, z-up)

def _load(name):
    p = os.path.join(MAP, name)
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else None
S, K, GR = _load("scene.json"), _load("kits.json"), _load("grass.json")

def rng(tag):
    return random.Random(SEED ^ zlib.crc32(tag.encode()))

def coll(name, parent=None):
    c = bpy.data.collections.get(name)
    if c is None:
        c = bpy.data.collections.new(name); (parent or bpy.context.scene.collection).children.link(c)
    return c

def objs(prefix=None, collection=None, mesh_only=True):
    src = bpy.data.collections[collection].all_objects if collection else bpy.data.objects
    return [o for o in src if (prefix is None or o.name.startswith(prefix)) and (not mesh_only or o.type == "MESH")]

def obj_from_bm(bm, name, collection, mats):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for m in mats: me.materials.append(m)
    o = bpy.data.objects.new(name, me); collection.objects.link(o); return o

def instance(me, name, loc, collection, scale=(1, 1, 1), rot=(0, 0, 0)):
    o = bpy.data.objects.new(name, me); o.location = loc; o.scale = scale; o.rotation_euler = rot
    collection.objects.link(o); return o

def unit_mesh(name, build, mats=()):
    """Shared mesh data (instances keep draw calls and memory low)."""
    me = bpy.data.meshes.get(name)
    if me: return me
    bm = bmesh.new(); build(bm); me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for m in mats: me.materials.append(m)
    return me

def supersede(o, layer):
    o.hide_render = True; o.hide_viewport = True; o["superseded_by"] = layer

# ------------------------------------------------------------------ textures
def image(fname, non_color=False):
    im = bpy.data.images.get(fname)
    if im is None:
        im = bpy.data.images.load(os.path.join(TEX, fname), check_existing=True)
    if non_color: im.colorspace_settings.name = "Non-Color"
    return im

def gen_texture(fname, size, fn, non_color=False):
    """Write an own seeded texture to tex/<fname> (PNG). fn(np, size, rng) -> float array [size, size, 3] in 0..1 (sRGB)."""
    import numpy as np
    path = os.path.join(TEX, fname)
    if not os.path.exists(path):
        arr = np.clip(fn(np, size, np.random.default_rng(SEED ^ zlib.crc32(fname.encode()))), 0, 1).astype(np.float32)
        im = bpy.data.images.new(fname, size, size, alpha=False)
        if non_color: im.colorspace_settings.name = "Non-Color"
        rgba = np.ones((size, size, 4), dtype=np.float32); rgba[..., :3] = arr[::-1]
        im.pixels.foreach_set(rgba.ravel()); im.filepath_raw = path; im.file_format = "PNG"; im.save()
        bpy.data.images.remove(im)
    return image(fname, non_color)

def value_noise(np, size, rng, cells, octaves=4):
    """Tileable fractal value noise in 0..1, shape [size, size]."""
    out = np.zeros((size, size), np.float32); amp, tot = 1.0, 0.0
    for o in range(octaves):
        n = cells * 2 ** o; g = rng.random((n, n)).astype(np.float32)
        t = np.arange(size) * n / size; i0 = t.astype(int) % n; i1 = (i0 + 1) % n; f = t - np.floor(t); f = f * f * (3 - 2 * f)
        a = g[i0][:, i0] * (1 - f)[None, :] + g[i0][:, i1] * f[None, :]
        b = g[i1][:, i0] * (1 - f)[None, :] + g[i1][:, i1] * f[None, :]
        out += amp * (a * (1 - f)[:, None] + b * f[:, None]); tot += amp; amp *= 0.5
    return out / tot

# ------------------------------------------------------------------ materials
_M = {}
def pbr(name, color=(0.5, 0.5, 0.5), rough=0.8, metal=0.0, tex=None, normal=None, normal_strength=0.6,
        bump_noise=0.0, emit=None, emit_strength=0.0, alpha=None, roughness_texture=None):
    """Principled material named mat_<name>. color is sRGB 0..1 (converted to linear). tex: image file in tex/
    multiplied by color. normal: GL normal map in tex/. bump_noise: Cycles-only micro relief scale (0 = off)."""
    key = "mat_" + name
    if key in _M: return _M[key]
    m = bpy.data.materials.get(key) or bpy.data.materials.new(key); m.use_nodes = True
    nt = m.node_tree; N = nt.nodes; L = nt.links
    for n in list(N):
        if n.type not in ("BSDF_PRINCIPLED", "OUTPUT_MATERIAL"): N.remove(n)
    p = N["Principled BSDF"]; lin = tuple(c ** 2.2 for c in color)
    p.inputs["Base Color"].default_value = (*lin, 1); p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal; m.diffuse_color = (*lin, 1)
    uv = None
    if tex or normal or roughness_texture:
        uv = N.new("ShaderNodeUVMap"); uv.uv_map = "UVMap"; uv.location = (-900, 0)
    if tex:
        t = N.new("ShaderNodeTexImage"); t.image = image(tex); t.location = (-650, 200); L.new(uv.outputs[0], t.inputs["Vector"])
        mx = N.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.blend_type = "MULTIPLY"; mx.location = (-350, 200)
        mx.inputs["Factor"].default_value = 1.0; mx.inputs[7].default_value = (*lin, 1)
        L.new(t.outputs["Color"], mx.inputs[6]); L.new(mx.outputs[2], p.inputs["Base Color"])
    if roughness_texture:
        texture = N.new("ShaderNodeTexImage")
        texture.image = image(roughness_texture, non_color=True)
        channels = N.new("ShaderNodeSeparateColor")
        L.new(uv.outputs[0], texture.inputs["Vector"])
        L.new(texture.outputs["Color"], channels.inputs["Color"])
        L.new(channels.outputs["Green"], p.inputs["Roughness"])
    if normal:
        t = N.new("ShaderNodeTexImage"); t.image = image(normal, non_color=True); t.location = (-650, -250); L.new(uv.outputs[0], t.inputs["Vector"])
        nm = N.new("ShaderNodeNormalMap"); nm.inputs["Strength"].default_value = normal_strength; nm.location = (-350, -250)
        L.new(t.outputs["Color"], nm.inputs["Color"]); L.new(nm.outputs[0], p.inputs["Normal"])
    elif bump_noise:
        nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = bump_noise; nz.location = (-650, -250)
        bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.25; bp.location = (-350, -250)
        L.new(nz.outputs["Fac"], bp.inputs["Height"]); L.new(bp.outputs[0], p.inputs["Normal"])
    if emit:
        p.inputs["Emission Color"].default_value = (*[c ** 2.2 for c in emit], 1); p.inputs["Emission Strength"].default_value = emit_strength
    if alpha is not None:
        p.inputs["Alpha"].default_value = alpha
    _M[key] = m; return m

def box_uv(o, size=2.0, uv_name="UVMap"):
    """World-space box-projection UVs (size metres per tile) so image textures tile at true scale and export to glTF.
    For shared instance meshes UV the unit mesh with o=None semantics: pass a temporary object at the origin."""
    me = o.data; mw = o.matrix_world; R = mw.to_3x3(); bm = bmesh.new(); bm.from_mesh(me)
    uvl = bm.loops.layers.uv.get(uv_name) or bm.loops.layers.uv.new(uv_name)
    for f in bm.faces:
        n = R @ f.normal; ax = max(range(3), key=lambda i: abs(n[i]))
        for l in f.loops:
            w = mw @ l.vert.co
            u, v = ((w.y, w.z) if ax == 0 else (w.x, w.z) if ax == 1 else (w.x, w.y))
            l[uvl].uv = (u / size, v / size)
    bm.to_mesh(me); bm.free()
    me.uv_layers[uv_name].active = True; me.uv_layers[uv_name].active_render = True

def set_material(o, m, slot=0):
    me = o.data
    while len(me.materials) <= slot: me.materials.append(m)
    me.materials[slot] = m

def tri_count(o):
    me = o.data; me.calc_loop_triangles(); return len(me.loop_triangles)

def inside(pt, ring):
    x, z = pt; c = False
    for (ax, az), (bx, bz) in zip(ring, ring[1:] + ring[:1]):
        if (az > z) != (bz > z) and x < ax + (z - az) * (bx - ax) / (bz - az): c = not c
    return c

def footprints():
    """[(building dict from scene.json, greybox object or None)] for every OSM building (None = replaced by a kit)."""
    by_way = {o.get("osm_way"): o for o in bpy.data.objects if o.get("osm_way") is not None}
    return [(b, by_way.get(b["way"])) for b in S["buildings"]]

# ------------------------------------------------------------------ access points (entrances and gates)
ACCESS_KINDS = ("building_door", "society_door", "shop_stair_door", "landmark_door",
                "society_gate", "campus_gate", "church_gate", "school_gate", "playground_gate", "cemetery_gate", "garden_gate",
                "service_gate")

def add_access(x, z, heading_deg, width, kind, owner, layer, **extra):
    """Record an entrance at game (x, z) whose outward normal faces heading_deg (Godot convention: 0 = -Z, 90 = -X).
    Kept as JSON on the scene (exported as glTF scene extras), so later layers keep it clear (props, parked cars,
    spawns) and the game can use it for navigation targets. owner = OSM way id, opens index or kit name."""
    scn = bpy.context.scene
    pts = json.loads(scn.get("access_points", "[]"))
    pts.append(dict(x=round(x, 2), z=round(z, 2), heading_deg=round(heading_deg % 360, 1), width=round(width, 2),
                    kind=kind, owner=str(owner), layer=layer, **extra))
    scn["access_points"] = json.dumps(pts)

def access_points(kinds=None):
    pts = json.loads(bpy.context.scene.get("access_points", "[]"))
    return [p for p in pts if kinds is None or p["kind"] in kinds]

def near_access(x, z, clear=3.0):
    """True if (x, z) lies within `clear` metres of an entrance or of the 4 m apron in front of it."""
    for p in access_points():
        h = math.radians(p["heading_deg"]); nx, nz = -math.sin(h), -math.cos(h)
        for d in (0.0, 2.0, 4.0):
            if math.hypot(x - (p["x"] + nx * d), z - (p["z"] + nz * d)) < clear + p["width"] / 2: return True
    return False
