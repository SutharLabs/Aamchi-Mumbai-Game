"""Build the four reference-checked rickshaw workshop copies and render matched views."""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
import re
import shutil
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
import numpy as np

BASE = Path(__file__).resolve().parents[4]
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE / "tools/modeling"))
from mumbai_street_vehicles import Vehicle, material  # noqa: E402

GENERATED = BASE / "assets/generated"
VEHICLES = {
    "bajaj-re-v1": GENERATED / "mumbai-bajaj-re-v001/Rickshaw.glb",
    "bajaj-re-deluxe-v2": GENERATED / "mumbai-bajaj-re-v002/MumbaiBajajRE_v2.glb",
    "bhushan-mumbai-auto": GENERATED / "licensed-ranwar-vehicles/bhushan-rickshaw/Body.glb",
    "green-cargo-maxima-c": GENERATED / "mumbai-cargo-rickshaw-v001/CargoRickshaw.blend",
}

# Brush positions, widths, lengths and signed dab strengths authored per finish.
BRUSHES = {
    "enamel": ((.06,.13,.16,.018,-.7),(.75,.12,.20,.021,-.8),(.41,.21,.28,.045,.26),
               (.11,.74,.12,.013,.65),(.84,.61,.13,.017,-.34),(.40,.06,.20,.022,-.59)),
    "rubber": ((.3,.12,.30,.10,.51),(.84,.31,.25,.09,.35),(.22,.69,.22,.095,-.34),
               (.51,.82,.35,.065,-.3),(.12,.43,.12,.07,.41)),
    "vinyl": ((.33,.32,.22,.10,.35),(.7,.25,.25,.14,.33),(.42,.68,.18,.09,-.36),
              (.17,.76,.16,.09,.26),(.85,.71,.11,.12,-.33)),
    "bed": ((.10,.11,.18,.042,.6),(.65,.18,.24,.032,.47),(.24,.43,.26,.021,.58),
            (.68,.55,.21,.015,.63),(.69,.77,.19,.025,.48),(.22,.80,.21,.015,.62),
            (.48,.38,.18,.013,-.7),(.82,.84,.12,.041,-.6)),
    "fabric": ((.18,.17,.23,.08,.34),(.7,.2,.23,.055,.5),(.18,.73,.24,.055,-.5),
               (.72,.72,.19,.095,.56)),
    "metal": ((.2,.16,.18,.019,-.55),(.74,.38,.19,.033,.44),(.45,.73,.26,.024,.53),
              (.85,.85,.13,.027,-.49)),
}

PALETTE = {
    "enamel": ((.028,.035,.033), .39, .24),
    "rubber": ((.041,.046,.041), .83, .0),
    "vinyl": ((.063,.061,.056), .58, .0),
    "bed": ((.035,.135,.077), .65, .28),
    "fabric": ((.058,.059,.054), .84, .0),
    "metal": ((.34,.37,.36), .46, .62),
}


def painted_finish(folder, key, base=None, name=None, size=256):
    texture_key = name or key
    rgb, rough, metal = PALETTE[key]
    color = base or rgb
    mat = material(f"Painted {texture_key}", (*color, 1.0), rough, metal)
    n = size
    xs, ys = np.meshgrid(np.linspace(0, 1, n, endpoint=False), np.linspace(0, 1, n, endpoint=False))
    strokes = np.zeros((n, n), dtype=np.float32)
    for x, y, length, width, pressure in BRUSHES[key]:
        dx = ((xs-x+.5) % 1)-.5
        dy = ((ys-y+.5) % 1)-.5
        slant = .09 if key == "bed" else .20
        longitudinal, transverse = dx + slant*dy, dy - slant*dx
        stroke = np.exp(-((longitudinal/length)**2 + (transverse/width)**2)*2.3)
        feather = 0.8 + 0.2*np.sin(160*longitudinal+31*transverse)
        strokes += stroke * pressure * feather
    if key == "fabric":
        relief = np.sin(xs*171*np.pi)*np.sin(ys*183*np.pi) * .031
    elif key == "metal":
        relief = np.sin(ys*181*np.pi) * .018
    else:
        relief = (np.sin(xs*173*np.pi+ys*127*np.pi)*np.sin(xs*103*np.pi-ys*87*np.pi)) * .018
    painted_linear = np.clip(np.array(color, dtype=np.float32)[None,None,:]*(1+strokes[:,:,None]*.39+relief[:,:,None]),0,1)
    srgb = np.where(painted_linear < .0031308, 12.92*painted_linear, 1.055*painted_linear**(1/2.4)-.055)
    rgba = np.ones((n,n,4), dtype=np.float32)
    rgba[:,:,:3]=srgb
    image = bpy.data.images.new(f"{texture_key}-brush-color", n, n, alpha=True)
    image.pixels.foreach_set(rgba.ravel())
    image.filepath_raw = str(folder / f"{texture_key}-paint.png")
    image.file_format = "PNG"
    image.save()
    image.pack()
    tree = mat.node_tree
    tex = tree.nodes.new("ShaderNodeTexImage")
    tex.image = image
    tex.label = f"{key.title()} brush layer"
    tree.links.new(tex.outputs["Color"], tree.nodes["Principled BSDF"].inputs["Base Color"])
    return mat


def file_hash(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def source_files(model, source):
    if model == "green-cargo-maxima-c":
        return sorted(p for p in source.parent.iterdir() if p.suffix in {".blend",".glb",".json",".md"})
    if model == "bhushan-mumbai-auto":
        return sorted(p for p in source.parent.iterdir() if p.suffix in {".glb",".json"})
    if model == "bajaj-re-deluxe-v2":
        rig = GENERATED / "licensed-ranwar-vehicles/bajaj-re-v2"
        return [source, *sorted(p for p in rig.iterdir() if p.suffix in {".glb",".json"})]
    return sorted(p for p in source.parent.iterdir() if p.suffix in {".glb",".md",".json"})


def import_glb(path):
    for obj in bpy.context.selected_objects:
        obj.select_set(False)
    result=bpy.ops.import_scene.gltf(filepath=str(path))
    if "FINISHED" not in result:
        raise RuntimeError(f"Could not read {path}")
    return list(bpy.context.selected_objects)


def body_parts(model, source):
    if source.suffix == ".blend":
        bpy.ops.wm.open_mainfile(filepath=str(source), load_ui=False)
        model_types = {"MESH", "CURVE", "FONT"}
        return [o for o in bpy.context.scene.objects if o.type in model_types]
    original = import_glb(source)
    if model == "bhushan-mumbai-auto":
        metadata = json.loads(source.with_name("vehicle.json").read_text(encoding="utf-8"))
        for name, part in metadata["parts"].items():
            if name == "Body":
                continue
            assembly = import_glb(source.with_name(part["file"]))
            parent = next(o for o in assembly if o.parent is None)
            gx, gy, gz = part["pivot_gltf_m"]
            parent.location = (gx, -gz, gy)
            parent.name = name
            original.extend(assembly)
    return [o for o in original if o.type in {"MESH", "CURVE", "FONT"}]


def render_count(objects):
    bpy.context.view_layer.update()
    graph = bpy.context.evaluated_depsgraph_get()
    count=0
    for obj in objects:
        evaluated=obj.evaluated_get(graph)
        mesh=evaluated.to_mesh()
        mesh.calc_loop_triangles()
        count+=len(mesh.loop_triangles)
        evaluated.to_mesh_clear()
    return count


def collection(name):
    existing=bpy.data.collections.get(name)
    if existing is None:
        existing=bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(existing)
    return existing


def move_to(obj, target):
    if target not in obj.users_collection:
        target.objects.link(obj)
    for origin in list(obj.users_collection):
        if origin != target:
            origin.objects.unlink(obj)


def separate_materials(obj):
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active=obj
    obj.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.separate(type="MATERIAL")
    bpy.ops.object.mode_set(mode="OBJECT")
    parts=list(bpy.context.selected_objects)
    for part in parts:
        if part.data.polygons:
            index=part.data.polygons[0].material_index
            if index<len(part.material_slots) and part.material_slots[index].material:
                part.name=part.material_slots[index].material.name
    return parts


def group_objects(objects, model):
    if model == "green-cargo-maxima-c":
        return
    for obj in objects:
        title=obj.name.casefold()
        label="Bodywork"
        if re.search(r"wheel|tyre|tread|lug|hub|fork|finish_28",title):
            label="Wheels and running gear"
        if re.search(r"wiper|windshield|pane|spindle|gasket|mirror|glass",title):
            label="Glazing and exterior fittings"
        if re.search(r"roof|canvas|curtain|gable|finish_04",title):
            label="Canopy"
        if re.search(r"meter|cab[n i]|dashboard|seat|bench|steering|finish_(06|16|17|18|19|20|21|22|23|24)",title):
            label="Driver and passenger compartment"
        move_to(obj,collection(label))


def replace_finish(obj, old, recipe):
    for slot in obj.material_slots:
        if slot.material and old in slot.material.name:
            slot.material = recipe


def uv_projection(obj, scale=3.0):
    data=obj.data
    layer=data.uv_layers.active or data.uv_layers.new(name="Paint UV")
    for face in data.polygons:
        drop=max(range(3),key=lambda axis:abs(face.normal[axis]))
        u,v=((1,2),(0,2),(0,1))[drop]
        for index in face.loop_indices:
            w=obj.matrix_world @ data.vertices[data.loops[index].vertex_index].co
            layer.data[index].uv=(w[u]*scale,w[v]*scale)


def rickshaw_meter(v,meter_x,left,z):
    v.group="Fare meter and mount"
    v.box("Moulded electronic fare meter", (meter_x,left,z), (.064,.154,.136),"rubber",.008)
    v.box("Recessed red-display face", (meter_x-.033,left,z+.005), (.006,.138,.112),"screen",.004)
    for y,level,width,height in ((left,z+.027,.092,.028),(left-.036,z-.018,.054,.019),(left+.036,z-.018,.054,.019)):
        v.box("Separate meter window inset",(meter_x-.037,y,level),(.005,width,height),"inset",.002)
    v.label("FARE", (meter_x-.042,left,z+.050),(-1,0,0),.010,"ink")
    v.label("TIME", (meter_x-.041,left+.034,z-.037),(-1,0,0),.009,"ink")
    v.label("KM", (meter_x-.041,left-.034,z-.037),(-1,0,0),.009,"ink")
    v.label("0.00", (meter_x-.041,left,z+.026),(-1,0,0),.020,"amber")
    for side in (-1,1):
        y=left+side*.049
        v.box("Meter scuttle mounting foot",(meter_x+.025,y,z-.091),(.063,.017,.010),"metal",.002)
        v.box("Meter bracket to the scuttle",(meter_x+.035,y,z-.066),(.012,.017,.063),"enamel",.002)
    v.tube("Meter harness behind case",[(meter_x+.034,left,z-.041),(meter_x+.059,left,z-.079),
           (meter_x+.069,left,z-.12),(meter_x+.099,left,z-.13)],"rubber",.0045)


def controls(v, x,z, width):
    v.group="Handlebar and driver fittings"
    for side in (-1,1):
        y=side*width
        v.tube("Moulded twist grip",[(x,y*.80,z),(x-.018,y*1.13,z+.008)],"rubber",.0185)
        for i in range(7):
            center=y*(.83+i*.043)
            v.tube("Raised transverse grip rib",[(x+.001,center,z+.013),(x-.012,center,z+.026),
                                                 (x-.025,center,z+.014)],"rubber",.002)
        v.box("Handlebar switch block",(x+.013,y*.72,z+.019),(.048,.041,.038),"enamel",.006)
        v.box("Thumb switch",(x-.012,y*.72,z+.023),(.007,.018,.014),"amber" if side < 0 else "metal",.003)
        if side < 0:
            v.tube("Left clutch lever",[(x+.021,y*.70,z),(x+.039,y*.81,z-.002),
                                       (x+.043,y*.99,z-.011),(x+.030,y*1.115,z-.017)],"metal",.005)
        v.tube("Sleeved wiring under handlebar",[(x+.034,y*.73,z-.018),(x+.095,y*.53,z-.071),
             (x+.129,y*.40,z-.115),(x+.125,y*.29,z-.148)],"rubber",.0045)


def right_guard(v, start,end,y,z):
    v.group="Passenger side guard"
    v.box("Right passenger opening pressed guard",((start+end)/2,y,z),(end-start,.034,.072),"enamel",.012)
    v.box("Rounded guard edge",((start+end)/2,y+.011,z+.034),(end-start-.03,.016,.014),"rubber",.006)
    for x in (start+.052,end-.047):
        v.box("Top and bottom guard mounting face",(x,y-.012,z),(.070,.022,.090),"enamel",.009)
        for dz in (-.024,.024):
            v.box("Pressed guard fastener",(x,y+.010,z+dz),(.010,.009,.010),"metal",.003)


def bench(v, x,z, width):
    v.group="Passenger upholstery"
    v.tube("Passenger bench front-edge sewn welt",[(x-.026,-width,z-.028),(x,-width+.029,z),
           (x+.004,0,z+.003),(x,width-.029,z),(x-.026,width,z-.028)],"vinyl",.007)
    for y in (-width*.64,0,width*.64):
        for i in range(9):
            v.box("Upholstery stitched line",(x-.007*(i+1),y,z-.002+.001*i),(.005,.0028,.003),"stitch",.0006)


def press_cargo_door_crease(obj):
    """Local dent in the photo-facing right door skin. Retain the frame and rest of the pressing."""
    world = obj.matrix_world
    original = obj.data
    if not all((world @ vertex.co).y < 0 for vertex in original.vertices):
        return False

    original.calc_loop_triangles()
    reference_shape = BVHTree.FromPolygons(
        [world @ vertex.co for vertex in original.vertices],
        [tuple(triangle.vertices) for triangle in original.loop_triangles],
        all_triangles=True,
    )
    mesh = bmesh.new()
    mesh.from_mesh(original)
    bmesh.ops.triangulate(mesh, faces=list(mesh.faces))
    bmesh.ops.subdivide_edges(mesh, edges=list(mesh.edges), cuts=28, use_grid_fill=True)
    inverse = world.inverted_safe()
    maximum_depth = 0.0
    for vertex in mesh.verts:
        point = world @ vertex.co
        baseline, _, _, _ = reference_shape.ray_cast(Vector((point.x,-2,point.z)), Vector((0,1,0)), 3)
        if baseline is not None:
            point.y = baseline.y
        along = point.x - .570
        across = point.z - (.879 + .15 * along)
        centerline = (along / .126)**2 + (across / .022)**2
        soft_shoulder = (along / .154)**2 + ((across + .022) / .049)**2
        depth = .0059 * math.exp(-centerline) + .00115 * math.exp(-soft_shoulder)
        point.y += depth
        maximum_depth = max(depth, maximum_depth)
        vertex.co = inverse @ point

    for face in mesh.faces:
        face.smooth = True
    mesh.normal_update()
    mesh.to_mesh(original)
    mesh.free()
    original.update()
    obj.name = "Right pressed door with shallow impact crease"
    obj["modeled_crease_maximum_mm"] = round(maximum_depth * 1000, 2)
    print(f"RIGHT CARGO DOOR depression {maximum_depth*1000:.2f} mm",flush=True)
    return True

def replace_bhushan_handlebar(v, originals):
    """Replace only handlebar faces in the imported steering unit."""
    fork = next(obj for obj in originals if obj.name == "Fork")
    obsolete = {"Material.009", "Material.010", "Material.011", "Material.039"}
    indices = {index for index, slot in enumerate(fork.material_slots) if slot.name in obsolete}
    mesh = bmesh.new()
    mesh.from_mesh(fork.data)
    removed = [face for face in mesh.faces if face.material_index in indices]
    if not removed:
        mesh.free()
        raise ValueError("The original Bhushan handlebar sections were not found.")
    bmesh.ops.delete(mesh, geom=removed, context="FACES")
    mesh.to_mesh(fork.data)
    mesh.free()
    fork.data.update()

    v.group="Handlebar and driver fittings"
    v.tube("Swept steel steering bar",[(.562,-.318,.821),(.588,-.254,.816),
           (.638,-.110,.790),(.674,0,.794),(.638,.110,.790),(.588,.254,.816),
           (.562,.318,.821)],"enamel",.015)
    v.box("Formed steering neck cover",(.684,0,.793),(.126,.137,.073),"rubber",.012)
    v.box("Handlebar fastener seal",(.678,0,.834),(.038,.038,.012),"metal",.006)
    controls(v,.592,.819,.274)

def add_details(model, originals, folder):
    v=Vehicle((.03,.034,.031))
    colors={
        "enamel":(.008,.139,.060) if model=="green-cargo-maxima-c" else None,
        "fabric":(.010,.011,.010) if model=="bajaj-re-deluxe-v2" else (.034,.035,.031),
    }
    for key in PALETTE:
        v.finish[key]=painted_finish(folder,key,colors.get(key),
                                     size=512 if model=="green-cargo-maxima-c" else 256)
    v.finish["screen"]=material("Meter front fascia",(0.08,0.083,0.077,1),.53)
    v.finish["inset"]=material("Tinted meter display",(0.047,.017,.014,1),.32)
    v.finish["amber"]=material("Red meter segments and orange controls",(.65,.027,.013,1),.28)
    v.finish["stitch"]=material("Grey piping thread",(.19,.18,.15,1),.79)
    if model=="bajaj-re-v1":
        # Keep the existing playback windows free for the live fare display.
        v.group="Fare meter and mount"
        for y in (-.397,-.315):
            v.box("Stamped original meter foot",(.817,y,1.010),(.048,.017,.016),"metal",.002)
        v.tube("New meter lead",[(.806,-.328,1.038),(.831,-.333,1.015),
             (.854,-.345,.983),(.864,-.379,.961)],"rubber",.0045)
        v.group="Rolled driver opening seals"
        for side in (-1,1):
            v.tube("Driver step rubber edge",[(.328,side*.560,.337),(.454,side*.551,.343),
                 (.579,side*.522,.364),(.653,side*.503,.395)],"rubber",.010)
        bench(v,-.614,.699,.47)
    elif model=="bajaj-re-deluxe-v2":
        obsolete = {"Mumbai fare meter", "Fare meter flag", "Front dashboard pod", "Black headlamp mask"}
        for obj in list(originals):
            if obj.name.startswith("Doorway safety bar") or obj.name in obsolete:
                originals.remove(obj)
                bpy.data.objects.remove(obj,do_unlink=True)
        right_guard(v,-.432,.445,.592,.554)
        rickshaw_meter(v,.759,-.421,.977)
        controls(v,.650,.882,.252)
        v.group="Formed scuttle and speedometer"
        v.box("Moulded lower instrument shelf",(.932,0,.825),(.200,.849,.083),"enamel",.023,tilt=-.15)
        v.box("Folded dash return lip",(.837,0,.859),(.030,.840,.033),"rubber",.007)
        v.box("Analog instrument surround",(.829,0,.933),(.116,.221,.117),"rubber",.020,tilt=-.10)
        v.box("Recessed instrument face",(.768,0,.933),(.009,.174,.087),"screen",.013)
        v.label("km/h",(.761,0,.907),(-1,0,0),.012,"ink")
        v.label("0   20   40   60",(.761,0,.957),(-1,0,0),.016,"ink")
        v.tube("Speedometer pointer",[(.760,0,.930),(.759,-.051,.948)],"amber",.0021)
        v.box("Odometer window",(.762,0,.919),(.007,.046,.011),"inset",.002)
        v.box("Ignition housing",(.848,.192,.889),(.023,.040,.031),"metal",.006)
        v.box("Choke button",(.843,.260,.885),(.025,.020,.016),"rubber",.004)
        v.group="Front headlamp surround and cowl"
        for side in (-1,1):
            v.box("Face-contoured lamp surround",(1.270,side*.218,.691),(.087,.204,.169),"rubber",.026)
            v.box("Inset rectangular indicator gasket",(1.245,side*.401,.689),(.052,.093,.083),"rubber",.012)
            v.tube("Paint-panel rolled vertical seam",[(.479,side*.574,1.007),(.482,side*.590,.813),
                   (.481,side*.588,.555),(.486,side*.578,.329)],"enamel",.0045)
        v.box("Nose centre bridging trim",(1.270,0,.687),(.076,.295,.068),"rubber",.021)
        v.group="Canopy stitching and edge fittings"
        for side in (-1,1):
            v.tube("Welt along sewn roof edge",[(.806,side*.516,1.550),(.466,side*.567,1.616),
                (-.170,side*.595,1.637),(-.671,side*.594,1.637),(-1.046,side*.591,1.632),
                (-1.210,side*.571,1.590),(-1.273,side*.554,1.528),(-1.296,side*.541,1.475)],"rubber",.0055)
        bench(v,-.520,.628,.552)
        for obj in originals:
            if any(key in obj.name for key in ("Taut canvas roof","Canvas side curtain","Rear canvas arched gable","Rear canvas lower")):
                replace_finish(obj,"Black rexine",v.finish["fabric"])
                uv_projection(obj)
    elif model=="bhushan-mumbai-auto":
        v.group="Dashboard and instrument cluster"
        v.box("Deep scuttle with a rolled upper edge",(.701,0,.875),(.137,.738,.099),"enamel",.023)
        v.box("Separate speedometer cowl",(.635,0,.943),(.086,.186,.100),"rubber",.016)
        v.box("Speedometer instrument face",(.589,0,.947),(.008,.126,.063),"screen",.013)
        v.label("km/h",(.582,0,.932),(-1,0,0),.010,"ink")
        v.label("0  20  40  60",(.580,0,.962),(-1,0,0),.014,"ink")
        v.tube("Speedometer needle",[(.578,0,.946),(.577,-.033,.957)],"amber",.0018)
        rickshaw_meter(v,.689,-.409,1.017)
        replace_bhushan_handlebar(v, originals)
        right_guard(v,-.809,-.075,.575,.548)
        # Replace the flat foot surface with narrow formed anti-slip strips.
        v.group="Passenger footwell"
        for y in (-.42,-.28,-.14,0,.14,.28,.42):
            v.box("Raised tread strip",(-.492,y,.269),(.62,.032,.009),"rubber",.005)
    else:
        cargo_repaints = {
            "CargoRickshaw_paint": v.finish["enamel"],
            "CargoRickshaw_green_light": painted_finish(folder,"metal",(.017,.185,.083),"rib enamel",512),
            "CargoRickshaw_rack": painted_finish(folder,"enamel",(.029,.022,.016),"weathered cage",512),
        }
        applied = set()
        for obj in originals:
            mapped = False
            for slot in obj.material_slots:
                if slot.material and slot.material.name in cargo_repaints:
                    applied.add(slot.material.name)
                    slot.material = cargo_repaints[slot.material.name]
                    mapped = True
            if obj.name.startswith("Pressed lower cab door"):
                press_cargo_door_crease(obj)
            if mapped and obj.type=="MESH":
                uv_projection(obj,1.75)
            if obj.name.startswith(("Loading deck","Deck anti-slip stamped channel")):
                for slot in obj.material_slots:
                    slot.material=v.finish["bed"]
                if obj.type=="MESH":
                    uv_projection(obj)
        if applied != set(cargo_repaints):
            raise ValueError(f"Missing expected cargo paint surfaces: {set(cargo_repaints) - applied}")
        v.group="Cargo bed tie-down eyes and rear sill"
        for side in (-1,1):
            y=side*.674
            for x in (-1.439,-.860,-.244):
                v.box("Welded tie-eye backing tab",(x,y,.713),(.070,.044,.019),"metal",.007)
                v.tube("Recessed tie-down eye",[(x-.022,y,.721),(x-.019,y,.741),(x+.015,y,.741),
                      (x+.022,y,.721)],"metal",.0045)
            v.box("Fixed inner corner scuff plate",(-1.527,y,.724),(.079,.074,.019),"metal",.008)
        v.group="Cargo cab fittings"
        for side in (-1,1):
            y=side*.489
            for i in range(7):
                v.box("Pressed entry step anti-slip pad",(.266+i*.021,y,.398),(.011,.122,.007),"rubber",.003)
            v.box("Cab step end cap",(.415,y,.398),(.020,.122,.009),"metal",.003)
        # Release pin detail and glare pad use separate physical pieces.
        v.group="Cab switches and gauge trim"
        for y in (-.320,.309):
            v.box("Dash retainment washer",(1.132,y,1.109),(.009,.020,.020),"metal",.005)
            v.box("Recessed dash screw",(1.125,y,1.109),(.005,.010,.010),"enamel",.002)
        v.box("Gauge glare brow",(1.119,0,1.202),(.058,.254,.021),"rubber",.009)

    for obj in v.parts:
        if obj.type == "CURVE" or obj.type == "FONT":
            bpy.ops.object.select_all(action="DESELECT")
            obj.select_set(True)
            bpy.context.view_layer.objects.active=obj
            bpy.ops.object.convert(target="MESH")
        if obj.type == "MESH":
            uv_projection(obj,3.5)
    return v.parts


def export(path, objects):
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        if obj.type in {"CURVE","FONT"}:
            bpy.ops.object.select_all(action="DESELECT")
            obj.select_set(True)
            bpy.context.view_layer.objects.active=obj
            bpy.ops.object.convert(target="MESH")
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        obj.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(path),export_format="GLB",use_selection=True,
                              export_apply=True,export_yup=True)


def set_studio():
    scene=bpy.context.scene
    scene.render.engine="CYCLES"
    scene.cycles.device="CPU"
    scene.cycles.samples=14
    scene.cycles.use_denoising=True
    scene.cycles.max_bounces=4
    scene.render.threads_mode="FIXED"
    scene.render.threads=2
    scene.render.resolution_x=820
    scene.render.resolution_y=560
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format="PNG"
    scene.view_settings.view_transform="AgX"
    scene.view_settings.exposure=.35
    if not scene.world:
        scene.world=bpy.data.worlds.new("Workshop ambient")
    scene.world.use_nodes=True
    scene.world.node_tree.nodes["Background"].inputs["Color"].default_value=(.21,.26,.33,1)
    scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value=.35
    studio=collection("Render studio")
    bpy.ops.mesh.primitive_plane_add(size=200,location=(0,0,-.004))
    mat=material("Studio warm greys",(.19,.205,.215,1),.93)
    bpy.context.object.data.materials.append(mat)
    move_to(bpy.context.object,studio)
    for pos,mult,size,color in (((3.8,4.2,5.2),1150,4.7,(1,.92,.82)),((4,-2.8,3.5),590,3.8,(.81,.91,1)),
                                ((-3.2,1.5,4.7),1300,4.4,(.99,.95,.83))):
        lamp=bpy.data.lights.new("Studio softbox","AREA")
        lamp.energy=mult
        lamp.shape="DISK"
        lamp.size=size
        lamp.color=color
        ob=bpy.data.objects.new(lamp.name,lamp)
        studio.objects.link(ob)
        ob.location=pos
        ob.rotation_euler=(Vector((0,0,.8))-ob.location).to_track_quat("-Z","Y").to_euler()
    point=bpy.data.lights.new("Driver compartment fill","POINT")
    point.energy=11
    point.shadow_soft_size=.14
    cabin=bpy.data.objects.new(point.name,point)
    studio.objects.link(cabin)
    camera_data=bpy.data.cameras.new("Matched comparison camera")
    camera=bpy.data.objects.new(camera_data.name,camera_data)
    studio.objects.link(camera)
    camera_data.clip_start=.02
    scene.camera=camera
    return scene,studio,camera,cabin


def capture(studio_data, directory, model, state, view=None):
    scene, _, camera, cabin=studio_data
    is_cargo=model=="green-cargo-maxima-c"
    is_bhushan=model=="bhushan-mumbai-auto"
    cabin.location=(.66,.31,1.50) if is_cargo else (.29,.22,1.39)
    views=[
        ("exterior",(5.30,5.0,2.62),(.03,0,1.35),56) if is_cargo else
        ("exterior",(4.58,4.45,2.34),(.015,0,.85),58),
        ("cabin",(.546,.431,1.420),(.964,-.068,1.03),18) if is_cargo else
        ("cabin",(.160,.101,1.264),(.669,.009,1.050),15) if is_bhushan else
        ("cabin",(-.287,.430,1.190),(.648,.025,.911),26),
        ("rear-tray",(-4.68,4.31,3.16),(-.476,.03,1.45),55) if is_cargo else
        ("right-entry",(-1.86,-3.15,1.74),(-.33,-.16,.82),50)
    ]
    if is_cargo and view=="cargo-loading":
        views=[("cargo-loading",(-3.73,-3.10,2.98),(-.84,0,1.20),47)]
        for obj in bpy.data.collections["CargoRickshawLoad"].objects:
            obj.hide_render = True
        pivot = Vector((-1.621, 0, .685))
        motion = Matrix.Translation(pivot) @ Matrix.Rotation(-math.pi/2,4,"Y") @ Matrix.Translation(-pivot)
        for obj in bpy.data.collections["CargoRickshawTailgate"].objects:
            obj.matrix_world = motion @ obj.matrix_world
    if is_cargo and view=="door-metal":
        views=[("door-metal",(.79,-2.28,1.11),(.641,-.529,.804),58)]
        for obj in studio_data[1].objects:
            if obj.type=="LIGHT":
                obj.data.energy*=.23
        lamp=bpy.data.lights.new("Raking light across door skin","AREA")
        lamp.energy=40
        lamp.shape="RECTANGLE"
        lamp.size=.095
        lamp.size_y=.78
        light_obj=bpy.data.objects.new(lamp.name,lamp)
        studio_data[1].objects.link(light_obj)
        light_obj.location=(1.50,-.82,.948)
        light_obj.rotation_euler=(Vector((.568,-.56,.87))-light_obj.location).to_track_quat("-Z","Y").to_euler()
    for label,eye,aim,lens in views:
        if view is not None and view != label:
            continue
        camera.location=eye
        camera.rotation_euler=(Vector(aim)-camera.location).to_track_quat("-Z","Y").to_euler()
        camera.data.lens=lens
        output=directory/f"{state}-{label}.png"
        scene.render.filepath=str(output)
        bpy.ops.render.render(write_still=True)
        print(f"RENDER {model} {output.name}",flush=True)


def build_one(model, source, options):
    target=ROOT/model
    target.mkdir(exist_ok=True)
    original_dir=target/"original"
    original_dir.mkdir(exist_ok=True)
    copy_card={}
    for p in source_files(model,source):
        out=original_dir/p.name
        if out.exists() and file_hash(out)!=file_hash(p):
            raise ValueError(f"Existing workshop copy differs from source: {out}")
        if not out.exists():
            shutil.copy2(p,out)
        copy_card[p.name]={"source":str(p.relative_to(BASE)),"sha256":file_hash(out)}
    bpy.ops.wm.read_factory_settings(use_empty=True)
    orig=body_parts(model,original_dir/source.name)
    bpy.context.view_layer.update()
    count_before=render_count(orig)
    if options.render and not options.after_only:
        studio=set_studio()
        capture(studio,target,model,"before")
        bpy.data.collections.remove(studio[1],do_unlink=True)
        for obj in list(bpy.data.objects):
            if not obj.users_collection:
                bpy.data.objects.remove(obj,do_unlink=True)
    if model=="bajaj-re-v1":
        orig=separate_materials(orig[0])
    elif model=="bhushan-mumbai-auto":
        body=orig.pop(0)
        orig.extend(separate_materials(body))
    group_objects(orig,model)
    details=add_details(model,orig,target)
    revised=[*orig,*details]
    bpy.context.preferences.filepaths.save_version=0
    count_after=render_count(revised)
    bpy.ops.wm.save_as_mainfile(filepath=str(target/"revised.blend"))
    export(target/"Reassembled.glb",revised)

    parts_dir=target/"parts"
    parts_dir.mkdir(exist_ok=True)
    names=[]
    for group in bpy.data.collections:
        parts=[o for o in group.objects if o in revised]
        if not parts:
            continue
        path=parts_dir/(re.sub(r"[^a-zA-Z0-9]+","-",group.name).strip("-")+".glb")
        export(path,parts)
        names.append({"collection":group.name,"file":path.name,"parts":len(parts),
                      "triangles":render_count(parts),"sha256":file_hash(path)})
    manifest={
        "vehicle":model,
        "sources":copy_card,
        "before_triangles":count_before,
        "after_triangles":count_after,
        "added_detail_objects":[o.name for o in details],
        "assembly_parts":names,
        "output_sha256":file_hash(target/"Reassembled.glb"),
        "axes_gltf":"+X forward, +Y up, +Z right, metres",
        "part_exports":"Assembled vehicle-space coordinates. Source rig pieces and original pivots retained in original.",
        "material_work":"Original maps are retained where present. Finish maps for new pieces use manually positioned brush marks rendered to embedded PBR base-color textures."
    }
    (target/"assembly-audit.json").write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
    print(f"ASSEMBLED {model} | {count_before} -> {count_after} triangles | {len(names)} part groups",flush=True)
    if options.render:
        capture(set_studio(),target,model,"after")


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("--model",choices=VEHICLES)
    parser.add_argument("--render",action="store_true")
    parser.add_argument("--after-only",action="store_true")
    parser.add_argument("--recapture",choices=("exterior","cabin","right-entry","rear-tray","door-metal","cargo-loading","all"))
    config=parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    for name,source in VEHICLES.items():
        if config.model is None or config.model==name:
            if config.recapture:
                if not config.model:
                    parser.error("--recapture requires --model")
                target = ROOT / name
                view = None if config.recapture=="all" else config.recapture
                if not config.after_only:
                    bpy.ops.wm.read_factory_settings(use_empty=True)
                    body_parts(name, target / "original" / source.name)
                    capture(set_studio(), target, name, "before", view)
                bpy.ops.wm.open_mainfile(filepath=str(target / "revised.blend"), load_ui=False)
                capture(set_studio(), target, name, "after", view)
            else:
                build_one(name,source,config)
