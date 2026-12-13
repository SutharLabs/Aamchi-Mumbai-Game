"""Layer driver: opens the L0 greybox and stacks layers L1..N, then saves, exports, measures and renders.

Run from evidence\\hill-road (or on a render node from the staging project root):
  blender -b --factory-startup --python greybox-map/layers/build_layers.py -- --upto=3 [--no-render] [--no-export]
          [--layers=3] [--tag=test_L3] [--only=cam1,cam2] [--samples=48] [--pct=60] [--top-pct=40] [--out=greybox-map/layers/out]
--layers applies only the listed layers (isolated tests); --tag renames every output (default L<upto>).
Writes out/ranwar-L<N>.blend, out/ranwar-L<N>.glb, out/stats-L<N>.json and out/L<N>/render-<camera>.png.
--upto=0 renders the untouched greybox in colour as the baseline.
"""
import bpy, glob, importlib.util, json, math, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import common as C

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
arg = lambda k, d=None: next((a.split("=", 1)[1] for a in ARGS if a.startswith("--" + k + "=")), d)
UPTO = int(arg("upto", 5)); OUT = os.path.abspath(arg("out", os.path.join(HERE, "out")))
ONLY_LAYERS = [int(x) for x in arg("layers").split(",")] if arg("layers") else list(range(1, UPTO + 1))
TAG = arg("tag", "L%d" % UPTO)       # output names: ranwar-<TAG>.blend/.glb, stats-<TAG>.json, <TAG>/render-*.png
T0 = time.time()
LAYER_NAMES = {1: "ground surfaces", 2: "facades and roofs", 3: "props and vegetation", 4: "life (population placeholders)", 5: "lighting and atmosphere"}

bpy.ops.wm.open_mainfile(filepath=os.path.join(C.MAP, "ranwar-greybox.blend"))
scn = bpy.context.scene

# ------------------------------------------------------------------ neutral review lighting (L5 replaces it)
scn.render.engine = "CYCLES"
scn.cycles.device = "CPU"; scn.cycles.samples = int(arg("samples", 48)); scn.cycles.use_denoising = True
try: scn.cycles.denoiser = "OPENIMAGEDENOISE"
except Exception: pass
scn.cycles.max_bounces = 6; scn.cycles.use_adaptive_sampling = True
scn.view_settings.view_transform = "AgX"; scn.view_settings.look = "AgX - Base Contrast" if "AgX - Base Contrast" in [l.identifier for l in type(scn.view_settings).bl_rna.properties["look"].enum_items] else "None"
scn.render.image_settings.file_format = "PNG"; scn.render.image_settings.color_mode = "RGB"
sun = bpy.data.objects.get("sun")
if sun: sun.data.energy = 4.0; sun.data.color = (1.0, 0.96, 0.9)
w = scn.world; bg = w.node_tree.nodes["Background"]; bg.inputs[0].default_value = (0.55, 0.68, 0.9, 1); bg.inputs[1].default_value = 0.9

# ------------------------------------------------------------------ stats
def stats():
    cols = {}; tris = 0; draws = 0; mats = set(); meshes = set(); inst = 0
    for o in scn.objects:
        if o.type != "MESH" or o.hide_render: continue
        n = C.tri_count(o); tris += n; meshes.add(o.data.name)
        used = {m.name for m in o.data.materials if m}; mats |= used; draws += max(1, len(used))
        if o.data.users > 1: inst += 1
        top = o.users_collection[0].name if o.users_collection else "-"
        c = cols.setdefault(top, [0, 0]); c[0] += 1; c[1] += n
    imgs = [i for i in bpy.data.images if i.users and i.size[0]]
    tex_mb = sum(i.size[0] * i.size[1] * 4 * 1.33 for i in imgs) / 2 ** 20
    return {"objects": sum(v[0] for v in cols.values()), "instanced_objects": inst, "unique_meshes": len(meshes), "triangles": tris,
            "materials": len(mats), "draw_call_proxy": draws, "images": len(imgs), "texture_mem_mb_rgba8_mips": round(tex_mb, 1),
            "by_collection": {k: {"objects": v[0], "triangles": v[1]} for k, v in sorted(cols.items())}}

report = {"upto": UPTO, "tag": TAG, "applied": ONLY_LAYERS, "layers": [], "base": stats()}
for n in ONLY_LAYERS:
    files = sorted(glob.glob(os.path.join(HERE, "L%d_*.py" % n)))  # several modules per layer run in name order
    if not files: print("LAYER L%d missing, skipped" % n); report["layers"].append({"layer": n, "missing": True}); continue
    for f in files:
        spec = importlib.util.spec_from_file_location("layer%d_%s" % (n, os.path.basename(f)[:-3]), f)
        mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
        t = time.time(); before = stats()
        info = mod.apply({"scene": scn, "args": ARGS, "layer": n}) or {}
        after = stats()
        rec = {"layer": n, "name": LAYER_NAMES[n], "module": os.path.basename(f), "seconds": round(time.time() - t, 1), "info": info,
               "delta": {k: after[k] - before[k] for k in ("objects", "triangles", "materials", "draw_call_proxy", "images")}}
        report["layers"].append(rec); print("LAYER", json.dumps(rec))
report["access_points"] = len(json.loads(scn.get("access_points", "[]")))
report["final"] = stats()
os.makedirs(os.path.join(OUT, TAG), exist_ok=True)

blend = os.path.join(OUT, "ranwar-%s.blend" % TAG)
bpy.context.view_layer.update()  # refresh matrix_world of objects moved or hidden by layers before saving
for im in bpy.data.images:  # pack textures so the saved .blend opens on any machine (render-node paths are absolute)
    if im.source == "FILE" and not im.packed_file and os.path.exists(bpy.path.abspath(im.filepath)): im.pack()
bpy.ops.wm.save_as_mainfile(filepath=blend, relative_remap=True, copy=True)
if "--no-export" not in ARGS:
    for o in bpy.data.collections["Cameras"].objects: o.hide_render = True
    bpy.ops.object.select_all(action="DESELECT")
    t = time.time()
    bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, "ranwar-%s.glb" % TAG), export_format="GLB", export_cameras=False, export_lights=False,
                              export_yup=True, export_extras=True, use_visible=True, export_image_format="AUTO")
    report["glb_mb"] = round(os.path.getsize(os.path.join(OUT, "ranwar-%s.glb" % TAG)) / 2 ** 20, 1); report["export_s"] = round(time.time() - t, 1)
    print("EXPORTED", report["glb_mb"], "MB")

# ------------------------------------------------------------------ renders
RES = {"top_down": tuple(json.load(open(os.path.join(C.MAP, "cameras.json")))["top_down"]["res"]), "oblique_overview": (3000, 1800)}
RES.update({c["name"]: tuple(c["res"]) for c in C.K["cameras"]})
report["renders"] = {}
if "--no-render" not in ARGS:
    only = arg("only"); only = only.split(",") if only else None
    pct, top_pct, sv_pct = int(arg("pct", 60)), int(arg("top-pct", 40)), int(arg("sv-pct", 100))
    for o in sorted(bpy.data.collections["Cameras"].objects, key=lambda o: o.name):
        if only and o.name not in only: continue
        res = RES.get(o.name, (2400, 1350)); scn.camera = o
        scn.render.resolution_x, scn.render.resolution_y = res
        scn.render.resolution_percentage = top_pct if o.name == "top_down" else sv_pct if o.name.startswith("sv") else pct
        scn.render.filepath = os.path.join(OUT, TAG, "render-%s.png" % o.name)
        t = time.time(); bpy.ops.render.render(write_still=True)
        report["renders"][o.name] = round(time.time() - t, 1); print("RENDERED", o.name, report["renders"][o.name], "s", flush=True)
report["total_s"] = round(time.time() - T0, 1); report["host"] = os.uname().nodename if hasattr(os, "uname") else os.environ.get("COMPUTERNAME")
json.dump(report, open(os.path.join(OUT, "stats-%s.json" % TAG), "w"), indent=1)
print("DONE %s in %.0f s" % (TAG, report["total_s"]))
