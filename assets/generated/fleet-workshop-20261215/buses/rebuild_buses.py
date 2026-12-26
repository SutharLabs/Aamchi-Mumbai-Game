"""Component-level BEST modeling and original painted finishes."""
import json
import math
import re
from collections import defaultdict
import bpy
import numpy as np
from mathutils import Vector
from workshop_buses import add_collection, copy_references, import_glb, mat_plain, relocate, render, sha, stats
from coach_panel_wear import SINGLE_DECKER, apply_dent

# Strokes are painted directly into UV maps as (u, v, width, height, tone).
# Separate palettes and stroke placement keep wheel dust, touched fittings and seat wear distinct.
PALETTE={
    "red": ((.57,.031,.033),.34,.08,[(.11,.10,.35,.11,-.12),(.72,.18,.38,.18,-.11),(.56,.70,.42,.22,.085)]),
    "green enamel": ((.26,.38,.29),.52,.12,[(.05,.24,.13,.15,-.11),(.84,.78,.21,.15,.09),(.47,.53,.15,.20,.04)]),
    "cab yellow": ((.66,.40,.052),.47,.07,[(.76,.25,.38,.17,-.15),(.25,.48,.13,.20,.07),(.21,.78,.31,.19,.07)]),
    "silver roof": ((.57,.58,.56),.49,.37,[(.80,.13,.25,.10,-.13),(.23,.60,.25,.28,-.075),(.65,.84,.14,.13,.095)]),
    "dark vinyl": ((.030,.070,.070),.53,0,[(.50,.45,.33,.20,.26),(.50,.14,.40,.18,.115),(.94,.68,.06,.28,-.13)]),
    "blue textile": ((.049,.115,.255),.75,0,[(.52,.38,.34,.35,.18),(.50,.86,.26,.19,.12),(.08,.53,.088,.27,-.15)]),
    "pressed steel": ((.37,.39,.39),.36,.71,[(.24,.25,.16,.22,-.09),(.66,.75,.19,.20,-.11),(.49,.52,.12,.50,.14)]),
    "safety yellow": ((.72,.477,.062),.44,.12,[(.08,.44,.16,.28,-.09),(.63,.50,.18,.28,.12),(.96,.28,.12,.21,-.14)]),
    "black grip": ((.040,.045,.050),.63,.01,[(.25,.37,.28,.40,.13),(.72,.55,.17,.19,.12),(.32,.20,.13,.15,-.13)]),
    "instrument legend": ((.28,.65,.72),.44,0,[(.40,.45,.28,.30,.16)]),
    "mirror glass": ((.34,.42,.46),.12,.94,[(.35,.15,.29,.08,-.04),(.73,.82,.08,.12,.07)]),
    "tire sidewall": ((.019,.021,.022),.76,0,[(.58,.14,.30,.12,.24),(.16,.29,.22,.20,.17),(.83,.84,.061,.10,-.15)]),
    "steel stair": ((.355,.375,.36),.47,.58,[(.55,.50,.32,.20,.115),(.14,.58,.14,.15,-.14),(.72,.16,.27,.12,-.10)]),
    "sky liner": ((.69,.72,.72),.51,.08,[(.29,.30,.34,.28,-.105),(.73,.71,.13,.17,.065),(.63,.12,.14,.15,-.05)]),
}
PAINT_SEED={"classic-single":31,"classic-double":43,"electric-ac":53}

class Finishes:
    def __init__(self, model, directory):
        self.model=model; self.directory=directory; self.done={}
        directory.mkdir(exist_ok=True)
    def material(self, name):
        if name in self.done:
            return self.done[name]
        rgb, rough, metal, strokes=PALETTE[name]
        size=512
        y,x=np.mgrid[0:size,0:size].astype(np.float32)/size
        rng=np.random.default_rng(PAINT_SEED[self.model]+len(self.done))
        tone=np.ones_like(x)
        for u,v,sx,sy,value in strokes:
            tone+=value*np.exp(-((x-u)/sx)**2-((y-v)/sy)**2)
        texture=(rng.random(x.shape,dtype=np.float32)-.5)*.018
        if name in ("dark vinyl","blue textile","black grip","tire sidewall"):
            texture+=.017*np.cos(2*np.pi*x*120)*np.sin(2*np.pi*y*98)
        if name in ("pressed steel","silver roof","steel stair"):
            texture+=.012*np.sin(2*np.pi*x*84)
        tone+=texture
        base=np.clip(tone[:,:,None]*np.asarray(rgb,dtype=np.float32),0,1)
        roughness=np.clip(rough+(1-tone)*.24+texture,0,1)
        dy,dx=np.gradient(texture)
        normal=np.stack((-2*dx,-2*dy,np.ones_like(x)),axis=-1)
        normal/=np.linalg.norm(normal,axis=2,keepdims=True)
        slug=name.replace(" ","-")
        def paint(suffix,pixels,space):
            ident=f"{self.model}-{slug}-{suffix}"
            target=self.directory/f"{slug}-{suffix}.png"
            im=bpy.data.images.new(ident,size,size,alpha=False)
            im.colorspace_settings.name=space
            rgba=np.ones((size,size,4),dtype=np.float32); rgba[:,:,:3]=pixels
            im.pixels.foreach_set(rgba.ravel()); im.filepath_raw=str(target); im.file_format="PNG"; im.save(); im.pack()
            return im
        m=mat_plain(f"{self.model} / {name}",rgb,rough,metal)
        nt=m.node_tree; bsdf=nt.nodes.get("Principled BSDF")
        albedo=nt.nodes.new("ShaderNodeTexImage"); albedo.image=paint("albedo",base,"sRGB")
        nt.links.new(albedo.outputs["Color"],bsdf.inputs["Base Color"])
        rough_node=nt.nodes.new("ShaderNodeTexImage")
        rough_node.image=paint("roughness",np.repeat(roughness[:,:,None],3,axis=2),"Non-Color")
        nt.links.new(rough_node.outputs["Color"],bsdf.inputs["Roughness"])
        n=nt.nodes.new("ShaderNodeTexImage"); n.image=paint("normal",normal*.5+.5,"Non-Color")
        map_node=nt.nodes.new("ShaderNodeNormalMap"); map_node.inputs["Strength"].default_value=.40
        nt.links.new(n.outputs["Color"],map_node.inputs["Color"]); nt.links.new(map_node.outputs["Normal"],bsdf.inputs["Normal"])
        self.done[name]=m
        return m

class Pieces:
    def __init__(self, collection, anchor, finishes):
        self.collection=collection; self.anchor=anchor; self.finishes=finishes
    def add(self,o,name,finish):
        o.name=name; relocate(o,self.collection); o.data.materials.append(self.finishes.material(finish)); o.parent=self.anchor
        return o
    def box(self,name,at,size,finish,rounding=.006):
        bpy.ops.mesh.primitive_cube_add(size=1,location=at)
        o=bpy.context.object; o.dimensions=size; bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
        self.add(o,name,finish)
        if rounding:
            b=o.modifiers.new("Soft tooling edges","BEVEL")
            b.width=rounding;b.segments=3;b.limit_method="ANGLE"
        return o
    def tube(self,name,points,radius,finish,closed=False):
        data=bpy.data.curves.new(name,"CURVE");data.dimensions="3D";data.bevel_depth=radius
        data.bevel_resolution=3; data.resolution_u=2; data.use_fill_caps=True
        spline=data.splines.new("POLY");spline.points.add(len(points)-1)
        for slot,point in zip(spline.points,points):
            slot.co=(*point,1)
        spline.use_cyclic_u=closed
        o=bpy.data.objects.new(name,data); self.collection.objects.link(o);o.data.materials.append(self.finishes.material(finish));o.parent=self.anchor
        bpy.ops.object.select_all(action="DESELECT");o.select_set(True);bpy.context.view_layer.objects.active=o
        bpy.ops.object.convert(target="MESH")
        if not o.data.uv_layers:
            uv=o.data.uv_layers.new(name="Paint UV")
            for poly in o.data.polygons:
                for li in poly.loop_indices:
                    p=o.data.vertices[o.data.loops[li].vertex_index].co
                    uv.data[li].uv=(p.x*.74+p.y*.31,p.z*.66+p.y*.27)
        for poly in o.data.polygons:poly.use_smooth=True
        return o
    def fastener(self,name,at,radius,axis,finish="pressed steel"):
        orient=(math.pi/2,0,0) if axis=="Y" else (0,math.pi/2,0) if axis=="X" else (0,0,0)
        bpy.ops.mesh.primitive_cylinder_add(vertices=12,radius=radius,depth=radius*.4,location=at,rotation=orient)
        return self.add(bpy.context.object,name,finish)
    def ring(self,name,at,radius,tube_width,axis,finish):
        x,y,z=at; circle=[]
        for i in range(48):
            a=math.tau*i/48;c=radius*math.cos(a);s=radius*math.sin(a)
            circle.append((x,y+c,z+s) if axis=="X" else (x+c,y+s,z))
        return self.tube(name,circle,tube_width,finish,True)

def original_paint(model,parts):
    rewrite={
        "classic-single": {"00":"red","01":"red","02":"silver roof","03":"silver roof","05":"red","19":"red",
                           "22":"red","51":"green enamel","55":"cab yellow","56":"cab yellow"},
        "classic-double": {"00":"silver roof","01":"red","02":"green enamel","34":"green enamel","35":"steel stair",
                           "43":"green enamel"},
        "electric-ac": {"BEST Electric Crimson":"red","Gloss Black FRP Mask":"black grip",
                        "HVAC Fairing White":"sky liner","Cabin charcoal polypropylene":"black grip",
                        "Textured charcoal bumper":"black grip","BEST Brushed Silver":"silver roof",
                        "Deep Black Bus Tyre":"tire sidewall","Deep Black Bus Tread":"tire sidewall",
                        "Interior rubber and carpet":"black grip"},
    }[model]
    edits=defaultdict(set)
    for group,p in parts.items():
        for obj in p.collection.objects:
            if obj.type!="MESH":continue
            for slot in obj.material_slots:
                if not slot.material:continue
                name=slot.material.name
                # Importers suffix equivalent material names on subsequent pivot-part loads.
                name=re.sub(r"\.\d{3}$","",name)
                key=name if model=="electric-ac" else name.rpartition("_")[2]
                chosen=rewrite.get(key)
                if chosen:
                    slot.material=p.finishes.material(chosen);edits[group].add(chosen)
    return {k:sorted(v) for k,v in edits.items()}

def classic_single(p):
    for side in (-1,1):
        # Pressed metal return and hatch end rivets on the maintenance skirts.
        for at in (-1.55,-.40,.74):
            p.box("Stamped lower saloon skirt joint",(at,side*1.259,.72),(.012,.021,.66),"red",.003)
            for height in (.44,1.00):
                p.fastener("Skirt return rivet",(at+.030,side*1.274,height),.008,"Y")
        # Visible tab and screws below movable sash. Keep the sliding opening and glass.
        for x in (-3.36,-2.49,-1.6,-.70,.18,1.07,1.95):
            p.box("Stamped window catch plate",(x,side*1.205,1.92),(.085,.035,.027),"pressed steel",.008)
            p.fastener("Window catch screw",(x-.026,side*1.185,1.923),.0065,"Y")
            p.fastener("Window catch screw",(x+.026,side*1.185,1.923),.0065,"Y")
        for x in (-2.86,-1.99,-1.10,-.21,.68,1.57):
            y=side*.83
            p.tube("Bench cover raised welt",[(x+.20,y-.235,1.274),(x+.20,y+.23,1.274)],.0053,"dark vinyl")
    for x,z in ((3.49,.319),(3.39,.56),(3.23,.81)):
        p.box("Stippled boarding tread nose",(x,1.13,z),(.61,.024,.018),"steel stair",.004)
        for dx in (-.27,.25):p.fastener("Tread nose fastener",(x+dx,1.124,z+.011),.006,"Z")
    for y in (-.66,.66):
        p.box("Rear lower panel pressed pull",(-4.515,y,.57),(.035,.154,.038),"pressed steel",.007)
        for d in (-.059,.059):p.fastener("Rear panel latch rivet",(-4.534,y+d,.571),.006,"X")

def classic_double(p):
    # Original stair coordinates from best_double_decker_interior.gd, in Blender axes.
    stair_y=-.67
    for index in range(10):
        near=3.55-(index+1)*.25
        z=.78+(index+1)*.199
        p.box("Rolled anti-slip stair nose",(-near-.014,stair_y,z+.004),(.027,.99,.011),"steel stair",.004)
        for offset in (-.43,.43):
            p.fastener("Stair nosing screw",(-near-.016,stair_y+offset,z+.011),.007,"Z")
    for x in (-3.12,-2.28,-1.45,-.62,.23,1.09,1.94,2.80,3.66):
        for side in (-1,1):
            p.box("Upper sliding sash lever",(x,side*1.19,3.64),(.090,.026,.032),"pressed steel",.008)
            p.fastener("Upper sash plate screw",(x+.027,side*1.173,3.643),.0055,"Y")
    for side in (-1,1):
        for z in (1.05,2.98):
            for x in (-3.72,-2.2,-.4,1.2,2.40):
                p.fastener("Riveted side angle", (x,side*1.279,z),.009,"Y")
    p.box("Open-platform rubbed kick plate",(-4.406,0.40,.782),(.29,.76,.014),"steel stair",.005)
    for y in (.08,.72):p.fastener("Open-platform kickplate fixing",(-4.436,y,.794),.013,"Z")
    for side in (-1,1):
        p.box("Enclosed twin-tyre housing over rear axle",(-2.37,side*.935,.831),(.81,.63,.24),"green enamel",.029)
        p.box("Ribbed wheel housing top plate",(-2.37,side*.935,.951),(.66,.54,.012),"steel stair",.008)
    for side in (-1,1):
        for x in (-2.96,-2.13,-1.30,-.47,.37,1.21,2.05,2.88):
            if side==1 and x<-1.05:continue
            p.tube("Upper seat back welt",[(x-.185,side*.87-.26,3.415),(x-.185,side*.87+.26,3.415)],.0045,"dark vinyl")

def electric_ac(p):
    # The original outer red paint was visible on the passenger side of the roof.
    # Put the cabin trim in its own shell and keep the outer coach profile.
    lining_section=[(-1.11,2.40),(-.84,2.50),(-.49,2.59),(0,2.61),(.49,2.59),(.84,2.50),(1.11,2.40)]
    spans=(-4.28,-3.4,-2.5,-1.6,-.7,.2,1.1,2.0,2.9,3.78)
    count=len(lining_section)
    coordinates=[(x,y,z) for x in spans for y,z in lining_section]
    faces=[(a+i,a+i+1,a+i+count+1,a+i+count)
           for a in range(0,(len(spans)-1)*count,count) for i in range(count-1)]
    mesh=bpy.data.meshes.new("Curved headlining mesh")
    mesh.from_pydata(coordinates,[],faces)
    mesh.update()
    uv=mesh.uv_layers.new(name="Liner UV")
    for poly in mesh.polygons:
        for i in poly.loop_indices:
            x,y,z=mesh.vertices[mesh.loops[i].vertex_index].co
            uv.data[i].uv=((x+4.28)/8.06,(y+1.11)/2.22)
        poly.use_smooth=True
    liner=bpy.data.objects.new("Formed passenger headlining",mesh)
    p.collection.objects.link(liner)
    liner.parent=p.anchor
    mesh.materials.append(p.finishes.material("sky liner"))
    shell=liner.modifiers.new("Cabin panel thickness","SOLIDIFY"); shell.thickness=.009
    for x in spans[1:-1]:
        p.tube("Headlining panel join",[(x,y,z-.010) for y,z in lining_section],.004,"pressed steel")
    p.box("Central floor service hatch",(1.55,0,.304),(.46,.47,.018),"black grip",.009)
    for side in (-1,1):
        p.box("Entry tread anti-slip nosing",(3.25,side*1.14,.358),(.62,.029,.022),"safety yellow",.003)
        mirror_y=side*1.45
        housing=p.box("Radiused coach mirror housing",(4.64,mirror_y,1.91),(.146,.194,.379),"black grip",.055)
        p.box("Inset coach mirror gasket",(4.564,mirror_y,1.91),(.018,.160,.322),"black grip",.008)
        p.box("Rearward-facing coach mirror lens",(4.552,mirror_y,1.918),(.015,.139,.287),"mirror glass",.007)
        swivel=p.box("Mirror arm swivel shoulder",(4.639,mirror_y,2.106),(.098,.111,.054),"pressed steel",.016)
        for moulding in (housing,swivel):
            bevel=moulding.modifiers.get("Soft tooling edges")
            bevel.segments=8
            bevel.harden_normals=True
            for face in moulding.data.polygons:
                face.use_smooth=True
            weighting=moulding.modifiers.new("Continuous molded-panel highlights","WEIGHTED_NORMAL")
            weighting.keep_sharp=True
    # Put the feed poles outside the useful aisle or passenger door openings.
    for y in (-.45,.45):
        p.tube("Yellow grab rail / roof",[(x,y,2.35) for x in (-3.45,-2.3,-.70,.42,2.0,3.0)],.023,"safety yellow")
        for x in (-3.25,-1.73,-.11,1.62,2.89):
            if y>0 and -.53<x<.87:continue
            p.tube("Grab pole with floor foot",[(x,y,.36),(x,y,1.98),(x+.09,y,2.34)],.021,"safety yellow")
            p.box("Rubber pole boot",(x,y,.40),(.105,.097,.076),"black grip",.013)
        for x in (-2.96,-2.3,-1.64,-.98,-.32,.34,1.0,1.66,2.32,2.9):
            p.tube("Flexible overhead grip",[(x-.045,y,2.34),(x+.038,y,2.26),(x+.058,y,2.14),(x-.038,y,2.14),(x-.050,y,2.22)],.010,"black grip",True)
    # Four separated plastic seat pans per row with independent soft padding and headrest detail.
    for x in (-3.60,-2.75,-1.90,-1.05,1.45,2.30):
        for side in (-1,1):
            for offset in (-.17,.17):
                y=side*.82+offset
                p.box("Injection moulded seat pan",(x,y,.775),(.39,.321,.106),"black grip",.043)
                p.box("Seamed woven seat cushion",(x+.020,y,.835),(.343,.287,.066),"blue textile",.029)
                shell=p.box("Curved polypropylene seat back",(x-.175,y,1.10),(.104,.32,.55),"black grip",.041)
                shell.rotation_euler.y=-.08
                cushion=p.box("Seamed woven seat back",(x-.114,y,1.11),(.078,.272,.442),"blue textile",.033)
                cushion.rotation_euler.y=-.08
                p.box("Wear strip on upper grab edge",(x-.19,y,1.392),(.068,.218,.030),"safety yellow",.013)
            y=side*.82
            p.tube("Seat pedestal frame",[(x-.13,y,.36),(x-.09,y,.70),(x+.06,y,.75),(x+.14,y,.36)],.026,"pressed steel")
    p.box("Operator adjustable seat base",(3.23,-.66,.94),(.47,.48,.22),"black grip",.06)
    p.box("Operator padded seat",(3.21,-.66,1.08),(.47,.47,.12),"blue textile",.045)
    chair=p.box("Operator seat back and headrest",(3.005,-.66,1.39),(.13,.44,.65),"blue textile",.057)
    chair.rotation_euler.y=-.13
    p.box("Operator instrument pod",(3.97,-.66,1.02),(.60,.82,.40),"black grip",.083)
    p.box("Recessed digital instrument binnacle",(3.72,-.67,1.29),(.16,.40,.10),"black grip",.016)
    p.box("Recessed dark instrument display",(3.72,-.67,1.344),(.122,.324,.012),"black grip",.005)
    for digit in (-.020,.020):
        y=-.67+digit
        for x in (3.685,3.748):
            p.box("LCD speed digit end",(x,y,1.352),(.003,.024,.002),"instrument legend",0)
        for side in (-1,1):
            p.box("LCD speed digit side",(3.7165,y+side*.012,1.352),(.061,.003,.002),"instrument legend",0)
    for y in (-.805,-.786,-.563,-.544):
        p.box("Cluster telltale",(3.747,y,1.351),(.008,.009,.002),"instrument legend",.001)
    for x in (3.79,3.852,3.914):
        for y in (-.36,-.31):
            p.box("Dash rocker switch body",(x,y,1.227),(.039,.033,.020),"black grip",.004)
            p.box("Rocker switch face stripe",(x,y,1.238),(.011,.018,.003),"pressed steel",.001)
    p.box("Parking control bezel",(3.87,-.42,1.232),(.094,.072,.026),"pressed steel",.009)
    p.box("Parking control handle",(3.87,-.42,1.255),(.045,.041,.039),"safety yellow",.008)
    p.tube("Steering column",[(3.70,-.66,1.00),(3.60,-.66,1.27)],.047,"black grip")
    p.ring("Steering wheel rim",(3.57,-.66,1.31),.216,.020,"Z","black grip")
    for dy in (-.15,.15):
        p.tube("Steering wheel spoke",[(3.42,-.66+dy,1.311),(3.57,-.66,1.311)],.024,"black grip")
    p.tube("Steering wheel upper spoke",[(3.57,-.66,1.311),(3.78,-.66,1.311)],.024,"black grip")
    p.box("Steering wheel hub cover",(3.57,-.66,1.324),(.109,.114,.038),"black grip",.021)
    for x in (-2.4,-1.45,-.5,.45,1.4,2.35):
        for y in (-.67,.67):
            p.box("Overhead passenger duct service panel",(x,y,2.43),(.72,.32,.080),"sky liner",.017)
            for slat in range(6):
                p.box("Air distribution slot",(x-.235+slat*.093,y,2.379),(.048,.212,.012),"black grip",.003)
    for side in (-1,1):
        for x in (-1.65,.45):
            for k in range(13):
                p.box("Roof HVAC service louvre",(x-.371+k*.062,side*1.08,3.03),(.032,.019,.078),"pressed steel",.003)

def setup_part(name, location, finishes, parent=None):
    col=add_collection(name)
    pivot=bpy.data.objects.new(name+" pivot",None); col.objects.link(pivot)
    pivot.parent=parent; pivot.location=location
    return Pieces(col,pivot,finishes)

def export_glb(path, objects):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objects: o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(path),export_format="GLB",use_selection=True,export_apply=True,export_extras=True)

def build(model,views=None,review_wear=False):
    out,parked=copy_references(model)
    required=out/"revised-parts"; required.mkdir(exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    f=Finishes(model,out/"painted-finishes")
    body=setup_part("Body",(0,0,0),f)
    pieces={"Body":body}
    original=parked.parent
    stem=parked.stem
    if model=="electric-ac":
        rig=original/"DrivingParts"
        data=json.loads((rig/"vehicle.json").read_text())
        wheel_start=("DualRear","Bearing hub","Pressed wheel edge","Raised tread relief","Wheel lug","Wheel vent","WheelFront","WheelRear")
        stripped=[]
        for o in import_glb(parked,body.collection):
            name=o.name
            if name.startswith(wheel_start) or name.startswith(("AC passenger seat", "Driver console","Bus steering wheel","Aerodynamic mirror pod")) or "radial rubber" in name or "steel rim" in name:
                stripped.append(name); bpy.data.objects.remove(o,do_unlink=True)
            else:o.parent=body.anchor
        variants={k:(rig/v["file"],v["pivot_unreal_cm"]) for k,v in data["parts"].items() if k!="Body"}
        lights=setup_part("Cabin and HVAC",(0,0,0),f,body.anchor)
        electric_ac(lights); pieces["Cabin and HVAC"]=lights
    else:
        for o in import_glb(original/f"{stem}Body.glb",body.collection):
            o.parent=body.anchor
        data=json.loads((original/f"{stem}-pivots.json").read_text())
        variants={k:(original/f"{k}.glb",v) for k,v in data["pivots_cm"].items()}
        details=setup_part("Coach fittings",(0,0,0),f,body.anchor)
        if model=="classic-single":classic_single(details)
        else:classic_double(details)
        pieces["Coach fittings"]=details
    for name,(path,pivot) in variants.items():
        location=Vector((pivot[0]/100,-pivot[1]/100,pivot[2]/100))
        part=setup_part(name,location,f,body.anchor)
        part.anchor["original_pivot_unreal_cm"] = pivot
        for o in import_glb(path,part.collection):
            o.parent=part.anchor
        if "wheel" in name.lower():
            side=1 if location.y>0 else -1
            part.tube("Angled tyre valve and cap",[(.019,side*.151,.239),(.017,side*.164,.258),(.012,side*.177,.264)],.006,"pressed steel")
            part.fastener("Tyre valve cap",(.012,side*.18,.264),.008,"Y","black grip")
        pieces[name]=part
    metal_wear={}
    if review_wear and model=="classic-single":
        bpy.context.view_layer.update()
        metal_wear={label:apply_dent(body.collection.objects,dent) for label,dent in SINGLE_DECKER.items()}
    paints=original_paint(model,pieces)
    for name,part in pieces.items():
        if name=="Body":
            body_mesh=[o for o in body.collection.objects if o.type=="MESH"]
            added=[o for k,p in pieces.items() if k in ("Coach fittings","Cabin and HVAC") for o in p.collection.objects]
            export_glb(required/"Body.glb",[body.anchor,*body_mesh,*added])
            continue
        if name not in variants:continue
        position=part.anchor.location.copy()
        part.anchor.location=Vector((0,0,0))
        bpy.context.view_layer.update()
        export_glb(required/f"{name}.glb",list(part.collection.objects))
        part.anchor.location=position
    for name,degrees in data.get("door_open_yaw_degrees",{}).items():
        pieces[name].anchor.rotation_euler.z=-math.radians(degrees)
    all_objs=[o for p in pieces.values() for o in p.collection.objects]
    bpy.context.view_layer.update()
    export_glb(out/f"{stem}-revised.glb",all_objs)
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(out/f"{stem}-workshop.blend"),compress=True)
    report=stats(all_objs)
    report["source_sha256"]=sha(parked);report["reassembled_sha256"]=sha(out/f"{stem}-revised.glb")
    report["authored_finishes"]=sorted(f.done)
    report["existing_material_replacements"]=paints
    report["separate_parts"]={file.name:{"sha256":sha(file),"bytes":file.stat().st_size}
                             for file in sorted(required.glob("*.glb"))}
    report["pivots_unreal_cm"]={k:pos for k,(_,pos) in variants.items()}
    if metal_wear:
        report["panel_press_review"]=metal_wear
    if model=="electric-ac":report["original_electric_meshes_replaced"]=stripped
    (out/"revision.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    render(model,out,"after",views)
    print(f"Workshop assembled {model}: {report['triangles']} triangles.",flush=True)
