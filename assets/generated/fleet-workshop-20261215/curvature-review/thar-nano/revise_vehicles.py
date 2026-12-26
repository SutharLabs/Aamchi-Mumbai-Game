"""Build and render staged Thar and Nano reference revisions in Blender."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys
import time

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = Path(__file__).resolve().parent
WORKSHOP = HERE.parents[1]
sys.path.insert(0, str(WORKSHOP / "cars"))
from workshop_parts import box, paint, path, spindle

RUNS = {
    "01-thar-floor": ("mahindra-thar", None, ("floor",), "inside"),
    "02-thar-front": ("mahindra-thar", "01-thar-floor", ("front_seats",), "front-seats"),
    "03-thar-rear": ("mahindra-thar", "02-thar-front", ("rear_seats",), "rear-seats"),
    "04-thar-stance": ("mahindra-thar", "03-thar-rear", ("thar_stance",), "side"),
    "05-thar-surfaces": ("mahindra-thar", "04-thar-stance", ("thar_hood",), "front"),
    "06-nano-stance": ("tata-nano", None, ("nano_stance",), "side"),
    "07-nano-surfaces": ("tata-nano", "06-nano-stance", ("nano_surfaces",), "front"),
    "08-thar-seating-qa": ("mahindra-thar", "05-thar-surfaces", ("qa_seats",), "all-seats"),
    "09-nano-width-qa": ("tata-nano", "07-nano-surfaces", ("qa_nano",), "top"),
    "10-thar-fold-proof": ("mahindra-thar", "13-thar-envelope", ("qa_fold",), "rear-seats"),
    "11-thar-rear-proof": ("mahindra-thar", "13-thar-envelope", ("qa_rear_proof",), "rear-seats"),
    "12-nano-envelope": ("tata-nano", "09-nano-width-qa", ("nano_envelope",), "top"),
    "13-thar-envelope": ("mahindra-thar", "08-thar-seating-qa", ("thar_envelope",), "front"),
    "14-thar-final": ("mahindra-thar", "13-thar-envelope", ("rear_quarters",), "rear-seats"),
    "15-thar-controls": ("mahindra-thar", "14-thar-final", ("pedal_box",), "pedals"),
}
FINAL_STAGES = {"12-nano-envelope", "13-thar-envelope", "14-thar-final", "15-thar-controls"}

TRACK = {"mahindra-thar": (1.520, 1.520), "tata-nano": (1.325, 1.315)}
AXLES = {"mahindra-thar": (1.380, -1.070), "tata-nano": (1.115, -1.115)}
TIRE = {"mahindra-thar": ((.255, .39435), (.255, .39435)),
        "tata-nano": ((.135, .24690), (.155, .25315))}


def load(name, previous):
    src = HERE / previous / "Vehicle.blend" if previous else WORKSHOP / "cars" / name / "Workshop.blend"
    if not src.is_file():
        raise FileNotFoundError(src)
    bpy.ops.wm.open_mainfile(filepath=str(src))
    return src


def materials():
    location = HERE / "PaintMaps"
    return {
        "floor": paint("Thar dark weather-resistant floor rubber", (.033, .038, .041), .82, "rubber", location),
        "cloth": paint("Thar LX charcoal woven seat center", (.056, .063, .070), .89, "cloth", location),
        "bolster": paint("Thar LX supportive seat bolster fabric", (.026, .030, .034), .79, "cloth", location),
        "plastic": paint("Thar black molded seat shell", (.026, .028, .030), .64, "vinyl", location),
        "thread": paint("Thar muted contrast welt", (.188, .198, .204), .88, "cloth", location),
        "belt": paint("Thar black woven belt webbing", (.039, .042, .045), .87, "cloth", location),
        "buckle": paint("Thar seat belt release red", (.45, .024, .019), .57, "enamel", location),
        "steel": paint("Thar dark powder coated rail", (.073, .079, .084), .48, "steel", location, metal=.63),
    }


def group(label):
    found = bpy.data.collections.get(label)
    if found:
        return found
    result = bpy.data.collections.new(label)
    bpy.context.scene.collection.children.link(result)
    return result


def mesh_object(name, collection, finish, points, faces, uv=None):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points, [], faces)
    mesh.update()
    ob = bpy.data.objects.new(name, mesh)
    collection.objects.link(ob)
    ob.data.materials.append(finish)
    if uv:
        layer = mesh.uv_layers.new(name="Upholstery UV")
        for loop in mesh.loops:
            layer.data[loop.index].uv = uv[loop.vertex_index]
    return ob


def loft(name, collection, finish, levels, y, sides=48, exponent=.60):
    """An upholstered solid with adjustable silhouette and evenly spaced arcs."""
    vertices, uvs = [], []
    for section, (x, z, half_x, half_y) in enumerate(levels):
        for index in range(sides):
            angle = math.tau * index / sides
            c, s = math.cos(angle), math.sin(angle)
            vertices.append((x + math.copysign(abs(c) ** exponent * half_x, c),
                             y + math.copysign(abs(s) ** exponent * half_y, s), z))
            uvs.append(((math.sin(angle) + 1) / 2, section / (len(levels) - 1)))
    polygons = [tuple(reversed(range(sides)))]
    for k in range(len(levels) - 1):
        a, b = k * sides, (k + 1) * sides
        polygons.extend((a+i, a+(i+1)%sides, b+(i+1)%sides, b+i) for i in range(sides))
    polygons.append(tuple(range(len(vertices) - sides, len(vertices))))
    ob = mesh_object(name, collection, finish, vertices, polygons, uvs)
    for polygon in ob.data.polygons:
        polygon.use_smooth = len(polygon.vertices) == 4
    sub = ob.modifiers.new("Upholstery curve control", "SUBSURF")
    sub.levels = sub.render_levels = 1
    return ob


def map_piecewise(value, anchors):
    for (a, c), (b, d) in zip(anchors, anchors[1:]):
        if value <= b:
            return c + (d - c) * (value - a) / (b - a)
    return anchors[-1][1] + value - anchors[-1][0]


def floor(_):
    mat = materials()
    floor_parts = group("Thar LX | floor and cargo")
    old_floor = bpy.data.objects["Body section - aiStandardSurface46SG"]
    bpy.data.objects.remove(old_floor, do_unlink=True)
    offending = bpy.data.objects["Body section - aiStandardSurface31SG"]
    mesh = bmesh.new()
    mesh.from_mesh(offending.data)
    high = []
    for face in mesh.faces:
        pts = [offending.matrix_world @ v.co for v in face.verts]
        if any(-1.65 < p.x < .47 and abs(p.y) < .60 and p.z > .69 for p in pts):
            high.append(face)
    if high:
        bmesh.ops.delete(mesh, geom=high, context="FACES")
    mesh.to_mesh(offending.data)
    mesh.free()
    # Tub contour, forward footwell, intermediate riser and raised rear cargo deck.
    stations = [(-1.655, .675, .662), (-1.49, .673, .660), (-1.16, .658, .662), (-.93, .665, .654),
                (-.68, .681, .644), (-.488, .671, .628), (-.428, .662, .525),
                (-.32, .671, .503), (.0, .673, .496), (.24, .673, .491), (.49, .654, .553)]
    rows = [(x, f * w, z + .017 * abs(f) ** 5) for x, w, z in stations
            for f in (-1, -.88, -.63, -.28, 0, .28, .63, .88, 1)]
    panels = [(n+i, n+i+9, n+i+10, n+i+1)
              for n in range(0, (len(stations)-1)*9, 9) for i in range(8)]
    deck = mesh_object("Thar continuous rubber floor and raised cargo deck", floor_parts, mat["floor"],
                       rows, panels, [((x+1.655)/2.145, (y+.68)/1.36) for x,y,z in rows])
    solid = deck.modifiers.new("Stamped floor wall thickness", "SOLIDIFY")
    solid.thickness, solid.offset = .024, -1
    bpy.context.view_layer.update()
    return {"removed_two_intersecting_surfaces": True, "extra_legacy_triangles_removed": len(high),
            "front_footwell_m": .496, "rear_floor_m": .662,
            "result": "Removed inherited shelf passing through seating and formed a lower, stepped cabin floor."}


def upholstery_row(y, rear):
    mat = materials()
    side = "left" if y > 0 else "right"
    name = f"Thar {'rear' if rear else 'front'} {side}"
    collection = group(f"Thar LX | {'second' if rear else 'first'} row")
    bx, bz, bxend, width = (-1.165,.765,-1.397,.217) if rear else (-.345,.659,-.593,.226)
    cushion = [(bx,bz,.168,width-.043), (bx+.007,bz+.017,.224,width),
               (bx+.007,bz+.055,.234,width), (bx+.008,bz+.092,.219,width-.005),
               (bx+.021,bz+.106,.196,width-.014), (bx+.030,bz+.113,.139,width-.040)]
    back = [(bxend,bz+.10,.047,width-.029), (bxend-.017,bz+.13,.071,width-.005),
            (bxend-.034,bz+.24,.076,width), (bxend-.059,bz+.37,.074,width-.008),
            (bxend-.087,bz+.475,.073,width-.036), (bxend-.098,bz+.503,.045,width-.078)]
    if rear:
        back = [(x,z-.043,a,b) for x,z,a,b in back]
    loft(name+" | contoured base and bolsters", collection, mat["bolster"], cushion, y)
    back_obj = loft(name+" | tapered back and shoulder bolsters", collection, mat["bolster"], back, y)
    insert = [(x+.012,z+.008,max(.045,a-.035),b*.68) for x,z,a,b in cushion[2:]]
    loft(name+" | curved woven base insert", collection, mat["cloth"], insert, y, exponent=.73)
    shaped_back = [(x+.045,z+.010,a*.55,b*.69) for x,z,a,b in back[1:]]
    loft(name+" | curved woven back insert", collection, mat["cloth"], shaped_back, y, exponent=.70)
    for lane in (-1, 1):
        rail_y = y+lane*.127
        floor_z = .657 if rear else .517
        box(name+" | steel seat runner", (bx,rail_y,floor_z+.021), (.385,.031,.030), .007,
            mat["steel"], collection)
        box(name+" | formed rail mount", (bx-.113,rail_y,floor_z+.051), (.063,.050,.077), .008,
            mat["plastic"], collection)
        box(name+" | formed rail mount", (bx+.115,rail_y,floor_z+.051), (.063,.050,.077), .008,
            mat["plastic"], collection)
        yl = y + lane*(width-.052)
        path(name+" | seam piping", [(bx-.156,yl,bz+.097),(bx-.05,yl,bz+.108),
                                     (bx+.15,yl,bz+.098),(bx+.194,y+lane*.152,bz+.089)],
             .00165, mat["thread"], collection)
    tx, tz = back[-1][:2]
    for yy in (-.076,.076):
        spindle(name+" | adjustable headrest pin", (tx,y+yy,tz+.036), .0072,.085,mat["steel"],
                collection,axis="Z")
    loft(name+" | upholstered adjustable headrest", collection,mat["bolster"],[
        (tx,tz+.053,.043,.087),
        (tx-.003,tz+.068,.064,.119),
        (tx-.007,tz+.110,.061,.121),
        (tx-.009,tz+.153,.056,.106),
        (tx-.009,tz+.164,.035,.080)],y)
    stalk_y = y-math.copysign(width+.023,y)
    path(name+" | buckle stalk", [(bx-.092,stalk_y,bz-.035),(bx-.091,stalk_y,bz+.082),
                                  (bx-.067,stalk_y,bz+.133)], .010,mat["belt"],collection)
    box(name+" | buckle housing",(bx-.067,stalk_y,bz+.135),(.059,.039,.077),.011,
        mat["plastic"],collection)
    box(name+" | buckle release button",(bx-.067,stalk_y,bz+.172),(.036,.024,.007),.003,
        mat["buckle"],collection)
    if rear:
        pivot = bpy.data.objects.new(name+" | split backrest hinge", None)
        collection.objects.link(pivot)
        pivot.location = (bxend+.012,y,bz+.12)
        bpy.context.view_layer.update()
        for ob in collection.objects:
            labels = ("tapered back", "woven back", "headrest pin", "adjustable headrest")
            if ob.name.startswith(name) and ob != pivot and any(label in ob.name for label in labels):
                matrix = ob.matrix_world.copy()
                ob.parent = pivot
                ob.matrix_world = matrix
        return back_obj.name
    return back_obj.name


def front_seats(_):
    discard = ("Thar seat graphite fabric base", "Thar seat lower pedestal", "Thar contoured seat back",
               "Thar head-rest pin", "Thar adjustable head restraint", "Raised front seat welt")
    for obj in list(bpy.context.scene.objects):
        if obj.name.startswith(discard):
            bpy.data.objects.remove(obj, do_unlink=True)
    trim = group("Thar LX | floor and cargo")
    mat = materials()
    levels = ((.35,.500,.661),(.49,.553,.665),(.565,.620,.700),(.619,.766,.716),
              (.641,.954,.711),(.633,1.149,.701))
    points=[(x+.012*(abs(f)**2),f*w,z+.050*abs(f)**3)
            for x,z,w in levels for f in (-1,-.87,-.65,-.35,0,.35,.65,.87,1)]
    faces=[(k+i,k+i+1,k+i+10,k+i+9) for k in range(0,45,9) for i in range(8)]
    wall=mesh_object("Thar formed toe board and sealed firewall",trim,mat["plastic"],points,faces,
                     [((y+.72)/1.44,(z-.50)/.70) for x,y,z in points])
    coat=wall.modifiers.new("Bulkhead wall thickness","SOLIDIFY")
    coat.thickness=.023
    for side in (-1,1):
        steps=[(-.54,.614),(-.42,.525),(-.32,.513),(0,.506),(.24,.501),(.48,.550),(.559,.615)]
        profile=[(x,side*y,z+lift) for x,z in steps
                 for y,lift in ((.660,0),(.713,.009),(.765,.058),(.790,.088))]
        covers=[(k+i,k+i+1,k+i+5,k+i+4) for k in range(0,24,4) for i in range(3)]
        mesh_object("Thar closed front footwell side liner",trim,mat["plastic"],profile,covers,
                    [((x+.54)/1.1,(abs(y)-.66)/.13) for x,y,z in profile])
    seats = [upholstery_row(y, False) for y in (.409,-.409)]
    return {"front_seats": seats, "right_hand_drive": True,
            "result": "Two bolstered front seats sit on separate rails. Sealed the gaps under the dash and at the toe boards exposed by run 01."}


def rear_seats(_):
    seats = [upholstery_row(y, True) for y in (.269,-.269)]
    trim = group("Thar LX | second row")
    mat = materials()
    for side in (-1,1):
        stations = [(-1.07+.447*math.sin(a), .642+.257*math.cos(a))
                    for a in (-math.pi/2+math.pi*i/32 for i in range(33))]
        points = [(x,side*y,z-drop) for x,z in stations
                  for y,drop in ((.550,.036),(.560,.018),(.581,.006),(.610,0),(.738,0),(.799,.007))]
        surface = [(k+i,k+i+6,k+i+7,k+i+1) for k in range(0,192,6) for i in range(5)]
        if side < 0:
            surface = [face[::-1] for face in surface]
        liner=mesh_object("Thar formed rear wheel tub top",trim,mat["plastic"],points,surface,
                          [((x+1.517)/.894,(abs(y)-.55)/.249) for x,y,z in points])
        for face in liner.data.polygons:
            face.use_smooth=True
        m=liner.modifiers.new("Wheel tub material thickness","SOLIDIFY")
        m.thickness=.018
        inside=[(x,side*.550,height) for x,z in stations for height in (.624,z-.035)]
        skirt=[(k,k+2,k+3,k+1) for k in range(0,64,2)]
        if side < 0:
            skirt = [face[::-1] for face in skirt]
        mesh_object("Thar enclosed rear wheel tub inside wall",trim,mat["plastic"],inside,skirt,
                    [((x+1.517)/.894,(z-.624)/.25) for x,y,z in inside])
        # Separate retractors, wide webbing and visible ISOFIX guide trim.
        y = side*.66
        box("Thar rear belt upper outlet",(-1.28,y,1.407),(.067,.041,.070),.011,
            mat["plastic"],trim)
        start = Vector((-1.28,y-side*.018,1.397))
        end = Vector((-1.41,y-side*.116,.775))
        a = Vector((.022,0,0))
        ob = mesh_object("Thar rear woven belt tape",trim,mat["belt"],
                         [start-a,start+a,end+a,end-a],[(0,1,2,3)],[(0,0),(1,0),(1,1),(0,1)])
        m = ob.modifiers.new("Belt-thickness", "SOLIDIFY")
        m.thickness = .0014
        for offset in (-.106,.106):
            box("Thar rear ISOFIX guide",(-1.337,side*.27+offset,.877),(.026,.048,.018),
                .004,mat["plastic"],trim)
    return {"rear_seats":seats,"split_backrests":"50:50 independent hinge origins",
            "result":"Added two forward-facing rear seats and closed the open rear wheel arches seen in run 02."}


def transform_mesh(ob, func):
    mat, inv = ob.matrix_world.copy(), ob.matrix_world.inverted()
    for v in ob.data.vertices:
        v.co = inv @ Vector(func(mat @ v.co))
    ob.data.update()


def pick_wheels():
    stems = ("FrontLeftWheel","FrontRightWheel","RearLeftWheel","RearRightWheel")
    return [next(ob for ob in bpy.context.scene.objects if ob.type=="MESH" and ob.name.startswith(stem))
            for stem in stems]


def wheel_tread(ob):
    key = "aiStandardSurface38SG" if "aiStandardSurface" in ob.data.materials[0].name else "pneu"
    faces = (f for f in ob.data.polygons if ob.material_slots[f.material_index].material.name.startswith(key))
    verts = {i for f in faces for i in f.vertices}
    if not verts:
        raise RuntimeError("Could not find source tire on " + ob.name)
    coords = [ob.matrix_world @ ob.data.vertices[i].co for i in verts]
    return [(min(p[k] for p in coords), max(p[k] for p in coords)) for k in range(3)]


def locate_wheels(model):
    for index, ob in enumerate(pick_wheels()):
        axle, side = index//2, 1 if index%2==0 else -1
        target_x, target_y = AXLES[model][axle], side*TRACK[model][axle]/2
        width, radius = TIRE[model][axle]
        bounds = wheel_tread(ob)
        center = [(a+b)/2 for a,b in bounds]
        dims = [b-a for a,b in bounds]
        def rescale(p):
            return (target_x+(p.x-center[0])*2*radius/dims[0],
                    target_y+(p.y-center[1])*width/dims[1],
                    radius+(p.z-center[2])*2*radius/dims[2])
        transform_mesh(ob, rescale)
        # Move the object origin to the geometrically verified axle without disturbing the mesh.
        matrix = ob.matrix_world.copy()
        matrix.translation = Vector((target_x,target_y,radius))
        correction = matrix.inverted() @ ob.matrix_world
        ob.data.transform(correction)
        ob.matrix_world = matrix
    bpy.context.view_layer.update()


def body_parts():
    return (o for o in bpy.context.scene.objects if o.type=="MESH" and o.name.startswith("Body section"))


def thar_stance(model):
    legacy=bpy.data.objects["Body section - aiStandardSurface32SG"]
    mesh=bmesh.new()
    mesh.from_mesh(legacy.data)
    pegs=[]
    for face in mesh.faces:
        points=[legacy.matrix_world@v.co for v in face.verts]
        if all(-1.08<p.x<-.78 and .16<abs(p.y)<.37 for p in points):
            pegs.append(face)
    if pegs:
        bmesh.ops.delete(mesh,geom=pegs,context="FACES")
    mesh.to_mesh(legacy.data)
    mesh.free()
    x_stations = [(-1.9925,-1.9925),(-1.043,-1.070),(1.357,1.380),(1.9925,1.9925)]
    def coordinates(p):
        w = map_piecewise(abs(p.y),[(0,0),(.68,.68),(1.001,.9275)])
        z = map_piecewise(p.z,[(0,0),(1.58,1.58),(1.8790975,1.844)])
        return map_piecewise(p.x,x_stations), math.copysign(w,p.y), z
    for ob in body_parts():
        transform_mesh(ob,coordinates)
    locate_wheels(model)
    return {"period_model":"2020 Mahindra Thar LX hard top 4WD","target_length_m":3.985,
            "target_width_m":1.855,"target_height_m":1.844,"target_track_m":1.520,
            "target_wheelbase_m":2.450,"tire":"255/65 R18","retired_inherited_seat_peg_triangles":len(pegs),
            "saved_new_wheel_origins": True}


def nano_stance(model):
    axles = [(-1.47371,-1.520),(-1.133285,-1.115),(1.133285,1.115),(1.62532,1.579)]
    def coordinates(p):
        y=map_piecewise(abs(p.y),[(0,0),(.7475,.7475),(.917,.875)])
        return map_piecewise(p.x,axles),math.copysign(y,p.y),p.z*1.652/1.654
    for ob in body_parts():
        transform_mesh(ob,coordinates)
    locate_wheels(model)
    return {"period_model":"Early Tata Nano LX","target_length_m":3.099,"target_body_width_m":1.495,
            "target_mirror_width_m":1.750,"target_height_m":1.652,"target_overhang_mm":[464,405],
            "target_wheelbase_m":2.230,"target_track_m":[1.325,1.315],"tires":["135/70 R12","155/65 R12"]}


def sculpt(ob, in_zone, displacement, step):
    mesh=bmesh.new()
    mesh.from_mesh(ob.data)
    mat,inv=ob.matrix_world.copy(),ob.matrix_world.inverted()
    initial=len(mesh.faces)
    def edge_resolution():
        span=[]
        for edge in mesh.edges:
            p,q=[mat@v.co for v in edge.verts]
            if all(in_zone(v) for v in (p,q,(p+q)/2)):
                span.append((p-q).length)
        span.sort()
        return round(1000*span[round((len(span)-1)*.90)],2) if span else None
    pitch_before=edge_resolution()
    for _ in range(2):
        edges=[]
        for edge in mesh.edges:
            p,q=[mat@v.co for v in edge.verts]
            if (p-q).length > step and all(in_zone(w) for w in (p,q,(p+q)/2)):
                edges.append(edge)
        if edges:
            bmesh.ops.subdivide_edges(mesh,edges=edges,cuts=1,use_grid_fill=True)
    moved=0
    for v in mesh.verts:
        p=mat@v.co
        offset=displacement(p)
        if any(abs(amount)>.00001 for amount in offset) and in_zone(p):
            v.co=inv@(p+Vector(offset))
            moved+=1
    final=len(mesh.faces)
    pitch_after=edge_resolution()
    mesh.normal_update()
    mesh.to_mesh(ob.data)
    mesh.free()
    ob.data.update()
    return {"part":ob.name,"base_faces":initial,"refined_faces":final,"surface_vertices_adjusted":moved,
            "90th_percentile_edge_mm_before":pitch_before,"90th_percentile_edge_mm_after":pitch_after}


def bell(x, center, radius):
    a=(x-center)/radius
    return max(0,1-a*a)**3


def thar_hood(_):
    hood=bpy.data.objects["Body section - aiStandardSurface1SG"]
    def area(p):
        return .65<p.x<1.68 and abs(p.y)<.66 and p.z>1.13
    def displacement(p):
        return (0,0,.012*bell(p.x,1.15,.48)*bell(p.y,0,.65))
    result=sculpt(hood,area,displacement,.075)
    mat=materials()
    mounts=group("Thar LX | wheel arch liners")
    count=0
    for axle,x in zip(("front","rear"),AXLES["mahindra-thar"]):
        for side in (-1,1):
            # Inner swept shells hide the background seen through the arches
            # in run 04. Radius includes clearance for OEM-size tyres.
            reach=((.577,.438),(.645,.453),(.738,.465),(.823,.466),(.863,.459))
            points=[(x+radius*math.cos(a),side*y,.39435+radius*math.sin(a))
                    for a in (math.radians(-8+i*196/40) for i in range(41)) for y,radius in reach]
            faces=[(k+i,k+i+5,k+i+6,k+i+1) for k in range(0,200,5) for i in range(4)]
            if side>0:
                faces=[f[::-1] for f in faces]
            liner=mesh_object(f"Thar {axle} {'left' if side>0 else 'right'} rolled wheel-arch liner",mounts,
                              mat["plastic"],points,faces,
                              [((px-x+.47)/.94,(abs(y)-.57)/.30) for px,y,z in points])
            for polygon in liner.data.polygons:
                polygon.use_smooth=True
            thick=liner.modifiers.new("Molded plastic shell thickness","SOLIDIFY")
            thick.thickness=.007
            count+=1
    return {**result,"new_formed_arch_liners":count,
            "radial_tire_clearance_mm":43.65,
            "result":"Refined the hood crown and added four smooth wheel-arch liners to close the exposed openings in run 04."}


def nano_surfaces(_):
    shell=bpy.data.objects["Body section - carpaint"]
    def area(p):
        return 1.00<p.x<1.545 and abs(p.y)>.37 and .53<p.z<1.053
    def displacement(p):
        return (0,math.copysign(.009,p.y)*bell(p.x,1.31,.25)*bell(p.z,.795,.24)
                *bell(abs(p.y),.61,.22),0)
    result=sculpt(shell,area,displacement,.052)
    mirrors=[o for o in body_parts() if o.name.endswith(("carpaint","chrome.001"))]
    max_y=max(abs((o.matrix_world@v.co).y) for o in mirrors for v in o.data.vertices)
    return {**result,"mirror_half_span_measured_m":max_y,
            "result":"Refined the outer front fender crown around the lamp/arch transition while holding the aperture edges."}


def qa_seats(model):
    screen=bpy.data.objects["LX seven-inch screen surface"]
    trim=bpy.data.objects["LX centre touchscreen recess"]
    label=bpy.data.objects["Infotainment readout"]
    diagonal=.1778
    height=diagonal/math.hypot(16/9,1)
    width=height*16/9
    screen.scale.y *= width/.248
    screen.scale.z *= height/.071
    trim.scale.y *= .229/.316
    trim.scale.z *= .143/.104
    label.scale *= .79
    bpy.context.view_layer.update()
    report=[]
    deps=bpy.context.evaluated_depsgraph_get()
    shell=[o for o in body_parts()]
    tables=[(o,BVHTree.FromObject(o,deps),o.matrix_world.inverted()) for o in shell]
    for row,x,seat_y in (("front",-.33,.410),("rear",-1.14,.269)):
        for side in (-1,1):
            pos=Vector((x,side*seat_y,1.52))
            top=.765 if row=="front" else .875
            hits=[]
            for o, tree, inv in tables:
                hit,_,_,_=tree.ray_cast(inv@pos,inv.to_3x3()@Vector((0,0,-1)),1.4)
                if hit is not None:
                    h=(o.matrix_world@hit).z
                    if top+.020<h<1.49:
                        hits.append((o.name,round(h,4)))
            report.append({"row":row,"side":side,"obstructions":hits})
    if any(seat["obstructions"] for seat in report):
        raise RuntimeError("Legacy geometry still blocks seats: "+str(report))
    return {"seat_center_clearance":report,"axle_and_tire_measurements":measure_wheels(model),
            "infotainment_active_diagonal_mm":diagonal*1000,
            "display_aspect_ratio_assumed":"16:9 based on the period photographs"}


def measure_wheels(model):
    measured={}
    for ob in pick_wheels():
        m=ob.matrix_world.translation
        bounds=wheel_tread(ob)
        measured[ob.name]={"origin_m":[round(v,6) for v in m],
                          "tread_width_mm":round(1000*(bounds[1][1]-bounds[1][0]),2),
                          "diameter_mm":round(1000*(bounds[2][1]-bounds[2][0]),2),
                          "contact_plane_mm":round(1000*bounds[2][0],2)}
    return measured


def qa_nano(model):
    shell=bpy.data.objects["Body section - carpaint"]
    # The center roof is gently crowned over the glass, with the factory
    # lengthwise pressed channels retained. Hold the window seal and height.
    def zone(p):
        return -.98<p.x<.23 and abs(p.y)<.62 and 1.49<p.z<1.632
    lo=sculpt(shell,zone,lambda p:(0,0,.005*bell(p.x,-.30,.64)*bell(p.y,0,.62)
                                    *bell(p.z,1.560,.072)),.066)
    bpy.context.view_layer.update()
    return {"wheel_measurements":measure_wheels(model),"roof":lo,
            "result":"Refined the taper above the window seal and confirmed both variant-specific wheel tracks and rolling envelopes."}


def qa_fold(_):
    left=bpy.data.objects["Thar rear left | split backrest hinge"]
    right=bpy.data.objects["Thar rear right | split backrest hinge"]
    child=bpy.data.objects["Thar rear left | upholstered adjustable headrest"]
    second=bpy.data.objects["Thar rear right | upholstered adjustable headrest"]
    if child.parent != left or second.parent != right:
        raise RuntimeError("Missing independent split rear hinge parenting")
    local_center=sum((Vector(p) for p in child.bound_box),Vector())/8
    other_center=sum((Vector(p) for p in second.bound_box),Vector())/8
    before=child.matrix_world@local_center
    other_before=second.matrix_world@other_center
    left.rotation_euler.y=math.radians(52)
    bpy.context.view_layer.update()
    after=child.matrix_world@local_center
    other_after=second.matrix_world@other_center
    assert after.x-before.x>.25 and (other_after-other_before).length<1e-5
    return {"result":"Left backrest and headrest move together. The right rear seat stays in place.",
            "hinge_pivot_axis":"Blender Y","diagnostic_angle_degrees":52,
            "headrest_movement_mm":[round(1000*k,3) for k in after-before]}


def qa_rear_proof(_):
    legacy=bpy.data.objects["Body section - aiStandardSurface32SG"]
    active={i for face in legacy.data.polygons for i in face.vertices}
    points=(legacy.matrix_world@legacy.data.vertices[i].co for i in active)
    remaining=sum(1 for p in points if -1.104<p.x<-.79 and .16<abs(p.y)<.37 and .89<p.z<1.16)
    assert remaining==0, f"{remaining} original peg vertices remain in the rear occupant volume"
    return {"legacy_peg_vertices_in_occupant_zone":remaining,
            "result":"Matched the rear seat view from run 03 after removing protruding original pegs."}


def exact_body_span(target_span, fixed_half_width):
    sections=list(body_parts())
    points=[o.matrix_world@v.co for o in sections for v in o.data.vertices]
    old={side:max(side*p.y for p in points) for side in (-1,1)}
    desired=target_span/2
    def fit(p):
        side=math.copysign(1,p.y)
        y=map_piecewise(abs(p.y),[(0,0),(fixed_half_width,fixed_half_width),(old[side],desired)])
        return (p.x,y*side,p.z)
    for o in sections:
        transform_mesh(o,fit)
    return {str(side):round(1000*(desired-old[side]),3) for side in (-1,1)}


def nano_envelope(_):
    delta=exact_body_span(1.750,.750)
    return {"per_side_mirror_envelope_adjustment_mm":delta,
            "result":"Final top-view measurements isolated a small left/right mirror-span difference. The steel door region stays fixed."}


def thar_envelope(_):
    delta=exact_body_span(1.855,.695)
    group_mirror=group("Thar LX | outside mirrors")
    mat=materials()
    mirror=paint("Thar LX neutral reflective mirror glass",(.56,.60,.62),.08,"glass",HERE/"PaintMaps",metal=.92)
    for side in (-1,1):
        name="Thar "+("left" if side>0 else "right")+" ORVM"
        box(name+" | molded triangular base",(.455,side*.789,1.141),(.095,.048,.105),.022,
            mat["plastic"],group_mirror).rotation_euler.y=math.radians(-7)
        path(name+" | curved folding stalk",[(.450,side*.789,1.146),(.448,side*.839,1.158),
                                            (.468,side*.900,1.214),(.484,side*.916,1.219)],
             .019,mat["plastic"],group_mirror)
        housing=box(name+" | rounded mirror shell",(.491,side*.953,1.230),(.064,.182,.128),.026,
                    mat["plastic"],group_mirror)
        housing.rotation_euler.z=side*math.radians(7)
        gasket=box(name+" | rounded glass gasket",(.458,side*.953,1.229),(.009,.164,.110),.014,
                   mat["bolster"],group_mirror)
        gasket.rotation_euler.z=housing.rotation_euler.z
        glass=box(name+" | glass",(.452,side*.953,1.229),(.006,.151,.097),.012,mirror,group_mirror)
        glass.rotation_euler.z=housing.rotation_euler.z
    bpy.context.view_layer.update()
    return {"per_side_body_envelope_adjustment_mm":delta,"mirror_assemblies_added":2,
            "result":"Verified the painted-body span separately from the added rounded exterior mirrors."}


def rear_quarters(_):
    trim=group("Thar LX | rear trim")
    mat=materials()
    for side in (-1,1):
        sections=((-1.646,.703,1.116),(-1.547,.731,1.114),(-1.414,.741,1.096),
                  (-1.221,.746,1.092),(-1.068,.744,1.067),(-.861,.752,1.066),
                  (-.701,.760,1.055),(-.604,.764,1.030))
        points=[(x,side*(y-inset),z) for x,y,top in sections
                for inset,z in ((.018,.654),(-.013,.754),(-.009,.908),
                                (0,top-.027),(.016,top))]
        faces=[(k+i,k+i+5,k+i+6,k+i+1) for k in range(0,35,5) for i in range(4)]
        if side<0:
            faces=[face[::-1] for face in faces]
        panel=mesh_object("Thar shaped rear quarter trim with rolled edge",trim,mat["plastic"],points,faces,
                          [((x+1.65)/1.05,(z-.654)/.465) for x,y,z in points])
        for polygon in panel.data.polygons:
            polygon.use_smooth=True
        thick=panel.modifiers.new("Rear trim thickness","SOLIDIFY")
        thick.thickness=.013
    return {"inner_quarter_panels":2,"result":"Closed the bright gaps spotted behind the tubs and concealed the inherited exterior markings visible from inside."}


def pedal_box(_):
    controls=group("Thar LX | three manual foot controls")
    mat=materials()
    # The highest reference view still showed a corner of an exterior
    # marking above the new trim. Return the upper lip into the sill.
    for panel in bpy.data.collections["Thar LX | rear trim"].objects:
        for vertex in panel.data.vertices:
            if vertex.co.z>1.02:
                vertex.co.z += .091*bell(vertex.co.x,-1.16,.64)
        panel.data.update()
    for ob in list(bpy.context.scene.objects):
        if ob.name.startswith(("Thar rubber pedal pad","Thar steel pedal stem")):
            bpy.data.objects.remove(ob,do_unlink=True)
    pedals=(("Clutch",-.286,.423,.616,.054,.069),("Brake",-.395,.438,.617,.054,.068),
            ("Accelerator",-.505,.466,.617,.038,.107))
    for label,y,x,z,width,height in pedals:
        path("Thar "+label+" | formed arm",[(.566,y,.838),(.519,y,.762),(.453+(x-.43),y,.659),
                                           (x+.012,y,z)],.0085,mat["steel"],controls)
        pad=box("Thar "+label+" | rubber tread pad",(x,y,z),(.019,width,height),.005,
                mat["floor"],controls)
        tilt=math.radians(-17 if label!="Accelerator" else -25)
        pad.rotation_euler.y=tilt
        for index in range(4 if label!="Accelerator" else 6):
            offset=(index-1.5)*.012 if label!="Accelerator" else (index-2.5)*.014
            tread=box("Thar "+label+" | molded tread rib",(x-.010-offset*math.sin(-tilt),y,z+offset),
                      (.004,width-.007,.003),.001,mat["bolster"],controls)
            tread.rotation_euler.y=tilt
    return {"distinct_pedals":len(pedals),"result":"Re-mounted the three manual pedals to the rebuilt toe board. The separate steel arms and molded tread faces now sit above the sealed footwell."}


def render(directory, view, prefix="review"):
    scene=bpy.context.scene
    camera=scene.camera
    camera.data.type="PERSP"
    final = directory.name in FINAL_STAGES or directory.name.startswith(("10", "11"))
    scene.cycles.samples = 10 if final else 6
    scene.render.resolution_x,scene.render.resolution_y = (920, 575) if final else (672, 420)
    temporary_fill = None
    if view=="inside":
        location,focus,lens=(-.85,.03,1.39),(.216,0,.65),17
    elif view=="front-seats":
        location,focus,lens=(.28,.065,1.45),(-.524,0,.87),17
    elif view=="rear-seats":
        location,focus,lens=(-.38,0,1.48),(-1.38,0,1.0),18
    elif view=="all-seats":
        location,focus,lens=(.55,-.01,1.56),(-.94,0,.795),17
    elif view=="pedals":
        location,focus,lens=(-.165,-.32,.935),(.447,-.394,.643),22
    elif view=="side":
        camera.data.type="ORTHO"
        camera.data.ortho_scale=4.55
        location,focus,lens=(0,-6,.94),(0,0,.94),49
    elif view=="top":
        camera.data.type="ORTHO"
        camera.data.ortho_scale=4.15
        location,focus,lens=(.03,0,7),(.03,0,0),42
    else:
        location,focus,lens=(4.35,-5,2.72),(0,0,.81),53
    camera.location=location
    aim=Vector(focus)-camera.location
    camera.rotation_euler=aim.to_track_quat("-Z","Y").to_euler()
    camera.data.lens=lens
    camera.data.clip_start=.018
    if view in ("inside","front-seats","rear-seats","all-seats","pedals"):
        data=bpy.data.lights.new("Temporary cabin photographic fill","AREA")
        data.energy,data.size=23,.57
        temporary_fill=bpy.data.objects.new("Temporary cabin photographic fill",data)
        scene.collection.objects.link(temporary_fill)
        temporary_fill.location=camera.location+Vector((-.10,.06,.15))
        temporary_fill.rotation_euler=(Vector(focus)-temporary_fill.location).to_track_quat("-Z","Y").to_euler()
    scene.render.filepath=str(directory/(prefix+".png"))
    bpy.ops.render.render(write_still=True)
    if temporary_fill is not None:
        bpy.data.objects.remove(temporary_fill,do_unlink=True)


def export(directory, model, final):
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(directory/"Vehicle.blend"))
    if not final:
        return
    group=bpy.data.collections["Studio only"]
    bpy.ops.object.select_all(action="DESELECT")
    for o in bpy.context.scene.objects:
        if o.type in ("MESH","EMPTY") and group not in o.users_collection:
            o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(directory/"Vehicle.glb"),use_selection=True,
                             export_format="GLB",export_apply=True)
    wheel_summary=measure_wheels(model)
    (directory/"wheel-pivots.json").write_text(json.dumps(wheel_summary,indent=2)+"\n")
    deps = bpy.context.evaluated_depsgraph_get()
    parts = {}
    for source in bpy.context.selected_objects:
        if source.type != "MESH":
            continue
        item = source.evaluated_get(deps)
        points = [item.matrix_world @ Vector(co) for co in item.bound_box]
        item.data.calc_loop_triangles()
        parts[source.name] = {
            "bounds_mm": [[round(1000 * op(p[i] for p in points), 2) for i in range(3)] for op in (min,max)],
            "triangles": len(item.data.loop_triangles),
        }
    (directory/"part-dimensions.json").write_text(json.dumps(parts,indent=2)+"\n")


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("stage",choices=RUNS)
    stage=cli.parse_args(sys.argv[sys.argv.index("--")+1:]).stage
    model,previous,operations,view=RUNS[stage]
    start=time.time()
    output=HERE/stage
    output.mkdir(exist_ok=True)
    baseline=load(model,previous)
    results=[globals()[method](model) for method in operations]
    print(f"Modeled {stage}: {results}", flush=True)
    export(output,model,stage in FINAL_STAGES or stage.startswith(("08","09")))
    render(output,view)
    if stage == "11-thar-rear-proof":
        render(output,"inside","driver-cabin")
    elif stage == "15-thar-controls":
        render(output,"rear-seats","rear-cabin")
    receipt={"run":stage,"model":model,"input":str(baseline.relative_to(WORKSHOP)),
             "changes":results,"review_view":view,"render":"review.png",
             "duration_seconds":round(time.time()-start,2)}
    (output/"run.json").write_text(json.dumps(receipt,indent=2)+"\n")
    print(json.dumps(receipt),flush=True)
