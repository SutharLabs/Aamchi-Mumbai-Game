"""Unreal 5.8 import check for a layer-pass .glb (runs in a scratch project OUTSIDE the game repo).

  UnrealEditor-Cmd.exe C:\\Suresh\\Software\\AMG-UE-Scratch\\AMGScratch.uproject -run=pythonscript -script="<this file>"
      -unattended -nullrhi -nosplash -nosound -stdout     with env AMG_GLB, AMG_TAG, AMG_REPORT
Imports the glTF as a scene through Interchange (meshes, materials, textures and one actor per node) into
/Game/Ranwar/<tag>, saves a level, and writes a JSON report: asset counts by class, actor count, material and
texture bindings, triangles, bounds, and any import errors from the log.
"""
import json, os, time
import unreal

glb = os.environ["AMG_GLB"]; tag = os.environ.get("AMG_TAG", "L0"); report_path = os.environ["AMG_REPORT"]
dest = "/Game/Ranwar/" + tag
t0 = time.time(); rep = {"glb": glb, "tag": tag, "dest": dest, "engine": unreal.SystemLibrary.get_engine_version()}

eal = unreal.EditorAssetLibrary
if eal.does_directory_exist(dest): eal.delete_directory(dest)
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
level_path = dest + "/Map_" + tag
les.new_level(level_path)

mode = "scene"
try:
    mgr = unreal.InterchangeManager.get_interchange_manager_scripted()
    src = unreal.InterchangeManager.create_source_data(glb)
    params = unreal.ImportAssetParameters(); params.is_automated = True
    ok = mgr.import_scene(dest, src, params)
    rep["import_scene_returned"] = bool(ok)
except Exception as ex:
    rep["import_scene_error"] = str(ex); mode = "assets"
    task = unreal.AssetImportTask(); task.filename = glb; task.destination_path = dest
    task.automated = True; task.save = True; task.replace_existing = True
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
rep["mode"] = mode; rep["import_s"] = round(time.time() - t0, 1)

reg = unreal.AssetRegistryHelpers.get_asset_registry()
assets = reg.get_assets_by_path(dest, recursive=True)
by_class = {}
for a in assets:
    c = str(a.asset_class_path.asset_name); by_class[c] = by_class.get(c, 0) + 1
rep["assets_by_class"] = by_class

tris = 0; untextured = 0; mesh_n = 0; mat_names = set(); nanite_on = 0
for a in assets:
    if str(a.asset_class_path.asset_name) != "StaticMesh": continue
    sm = unreal.load_asset(str(a.package_name)); mesh_n += 1
    try: nanite_on += bool(sm.get_editor_property("nanite_settings").get_editor_property("enabled"))
    except Exception: pass
    try: tris += sm.get_num_triangles(0)
    except Exception:
        try: tris += unreal.EditorStaticMeshLibrary.get_number_triangles(sm, 0)
        except Exception: pass
    for sl in sm.static_materials:
        if sl.material_interface: mat_names.add(sl.material_interface.get_name())
rep["static_meshes"] = mesh_n; rep["mesh_triangles_unique"] = tris; rep["materials_bound"] = len(mat_names)
# Interchange enables Nanite by default; get_num_triangles(0) then returns the Nanite fallback mesh, not the source.
rep["nanite_enabled_meshes"] = nanite_on
if nanite_on: rep["mesh_triangles_note"] = "Nanite fallback-mesh triangles; source triangles are in the Blender stats JSON"

tex_bound = 0
for a in assets:
    if str(a.asset_class_path.asset_name) not in ("MaterialInstanceConstant",): continue
    mi = unreal.load_asset(str(a.package_name))
    try:
        if any(p.parameter_value for p in mi.texture_parameter_values): tex_bound += 1
    except Exception: pass
rep["material_instances_with_textures"] = tex_bound

eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
actors = eas.get_all_level_actors()
smas = [a for a in actors if isinstance(a, unreal.StaticMeshActor)]
rep["actors_total"] = len(actors); rep["static_mesh_actors"] = len(smas)
if smas:
    mn = [1e18] * 3; mx = [-1e18] * 3
    for a in smas:
        o, e = a.get_actor_bounds(False)
        for i, k in enumerate("xyz"):
            mn[i] = min(mn[i], getattr(o, k) - getattr(e, k)); mx[i] = max(mx[i], getattr(o, k) + getattr(e, k))
    rep["bounds_cm"] = {"min": [round(v) for v in mn], "max": [round(v) for v in mx]}
    rep["extent_m"] = [round((mx[i] - mn[i]) / 100, 1) for i in range(3)]
try:
    les.save_current_level(); rep["level"] = level_path
except Exception as ex: rep["level_save_error"] = str(ex)
unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
rep["total_s"] = round(time.time() - t0, 1)
json.dump(rep, open(report_path, "w"), indent=1)
print("AMG_UE_REPORT", json.dumps(rep))
