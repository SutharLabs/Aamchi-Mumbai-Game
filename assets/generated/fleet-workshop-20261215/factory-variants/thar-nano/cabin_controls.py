"""Right-hand-drive pedals and small cabin controls for the two manual models."""
from dataclasses import dataclass
import math

import bpy
from mathutils import Vector

from mechanisms import animation, attach, new_pivot, spin, swing, translate
from revise_vehicles import group, mesh_object
from seat_supports import surface
from workshop_parts import badge, box, path, spindle


@dataclass(frozen=True)
class Pedal:
    label: str
    pin: tuple
    face: tuple
    width: float
    height: float
    tilt: float
    throw: int
    linkage: str


# +X runs forward, and negative Y is the right-hand driver's side.
# Contact patches follow the factory views. The hidden hinge coordinates and
# usable strokes are fitted to the cabin and recorded by the proof script.
THAR = (
    Pedal("Clutch",(.552,-.261,.896),(.376,-.297,.639),.050,.062,36,20,"master cylinder"),
    Pedal("Brake",(.557,-.391,.906),(.388,-.391,.626),.051,.062,34,15,"booster pushrod"),
    Pedal("Accelerator",(.541,-.488,.830),(.409,-.489,.620),.034,.079,42,11,"throttle sensor"),
)
NANO = (
    Pedal("Clutch",(.790,-.200,.846),(.698,-.227,.461),.046,.051,29,18,"clutch cable"),
    Pedal("Brake",(.797,-.297,.850),(.723,-.307,.458),.046,.051,31,13,"booster pushrod"),
    Pedal("Accelerator",(.799,-.390,.791),(.759,-.387,.441),.026,.056,38,11,"throttle cable"),
)


def lever_guide(spec, pin, face):
    # The forward crank clears the heel area and lands at the pad backing.
    lateral = pin.y-face.y
    throttle = spec.label=="Accelerator"
    return (pin, pin.lerp(face,.25) + Vector((.022,lateral*.20,0)),
            pin.lerp(face,.72) + Vector((.014 if throttle else -.012,-lateral*.18,0)),
            face + spin((0,1,0),spec.tilt)@Vector((.012,0,.002)))


def pedal_arm(name, collection, material, spec, pin, face, nano):
    guide = lever_guide(spec,pin,face)
    if nano:
        sections = ((.008,.010),(.006,.0045),(.0044,.0041),(.009,.0035))
    elif spec.label=="Accelerator":
        sections = ((.009,.011),(.008,.007),(.006,.006),(.0085,.005))
    else:
        sections = ((.012,.012),(.010,.0085),(.0081,.0066),(.012,.006))
    flank = ((-1,-.66),(-.66,-1),(.66,-1),(1,-.66),(1,.66),(.66,1),(-.66,1),(-1,.66))
    vertices = []
    for i, (center,(width,depth)) in enumerate(zip(guide,sections,strict=True)):
        along = (guide[min(i+1,3)] - guide[max(i-1,0)]).normalized()
        inward = along.cross(Vector((0,1,0))).normalized()
        side = inward.cross(along).normalized()
        vertices.extend(center+side*(width*y)+inward*(depth*z) for y,z in flank)
    faces=[tuple(reversed(range(8)))]
    for level in range(3):
        for i in range(8):
            k=(i+1)%8
            faces.append((level*8+i,level*8+k,(level+1)*8+k,(level+1)*8+i))
    faces.append(tuple(range(24,32)))
    uv=[(index/7,level) for level in (0,.26,.61,1) for index in range(8)]
    arm=mesh_object(name,collection,material,vertices,faces,uv)
    for face in arm.data.polygons:
        face.use_smooth=True
    return arm


def pedal_edging(label,face,pose,width,height,depth,collection,material):
    # A small, rounded perimeter catches light while the contact surface stays rubber.
    points=[]
    uv=[]
    for squeeze,forward in ((0,-depth*.34),(.0017,-depth*.42)):
        for side,corner in ((-1,-1),(1,-1),(1,1),(-1,1)):
            half_y,half_z=width*.5-squeeze,height*.5-squeeze
            y,z=half_y-.004,half_z-.004
            angles={(-1,-1):180,(1,-1):270,(1,1):0,(-1,1):90}
            for step in range(5):
                angle=math.radians(angles[(side,corner)]+step*22.5)
                py,pz=side*y+.004*math.cos(angle),corner*z+.004*math.sin(angle)
                points.append(face+pose@Vector((forward,py,pz)))
                uv.append((py/width+.5,pz/height+.5))
    faces=[(n,(n+1)%20,(n+1)%20+20,n+20) for n in range(20)]
    surround=mesh_object(label+" | satin pedal surround",collection,material,points,faces,uv)
    shell=surround.modifiers.new("Rolled pressed edge","SOLIDIFY")
    shell.thickness=.0013
    return surround


def pedal_face(spec, label, face, collection, materials, nano):
    pose=spin((0,1,0),spec.tilt)
    angle=math.radians(spec.tilt)
    throttle=spec.label=="Accelerator"
    depth=.011 if nano else .014
    tread=box(label+" | rubber tread pad",face,(depth,spec.width,spec.height),
              .0045,materials["pedal_grip"],collection)
    tread.rotation_euler.y=angle
    carrier=box(label+" | pressed tread backing",face+pose@Vector((depth*.55,0,0)),
                (.004,spec.width*.91,spec.height*.92),.0025,materials["pedal_steel"],collection)
    carrier.rotation_euler.y=angle
    details=[tread,carrier]
    if not nano:
        details.append(pedal_edging(label,face,pose,spec.width*.995,spec.height*.995,
                                    depth,collection,materials["pedal_satin"]))
    columns,rows = ((4,5) if nano and not throttle else (2,5) if nano else
                    (3,1) if throttle else (1,5))
    span_y,span_z=spec.width*.82,spec.height*.82
    for col in range(columns):
        for row in range(rows):
            y=((col+.5)/columns-.5)*span_y
            z=((row+.5)/rows-.5)*span_z
            x=-depth*.5-.00065
            grip=box(label+" | molded grip",face+pose@Vector((x,y,z)),
                     (.003,span_y/columns*.86,span_z/rows*(.65 if nano else .68)),
                     .0009,materials["pedal_grip"],collection)
            grip.rotation_euler.y=angle
            details.append(grip)
    return tread,details


def lower_dash(vehicle, collection):
    if vehicle=="Thar":
        # Extends the existing graphite fascia down over the clutch/brake box.
        columns=(-.640,-.603,-.52,-.40,-.29,-.198,-.145)
        rows=((.225,.999),(.248,.970),(.279,.903),(.330,.838),
              (.380,.795),(.432,.785),(.481,.796))
        col_profile=(.048,.024,0,0,.008,.026,.061)
        material=bpy.data.objects["Thar dash main moulding"].data.materials[0]
    else:
        # Return below the sand-coloured dash and wheel shroud. Keep the
        # original dashboard and glove-box fronts visible above the seam.
        columns=(-.635,-.576,-.475,-.385,-.295,-.188,-.119)
        rows=((.614,.915),(.616,.895),(.631,.854),(.669,.802),
              (.705,.728),(.721,.704),(.764,.713))
        col_profile=(.088,.031,.002,0,0,.022,.045)
        material=bpy.data.objects["Body section - Nano LX sand polypropylene"].data.materials[0]
    length=len(columns)
    points=[(x+col_profile[i]*.45,y,z+col_profile[i]*.23)
            for x,z in rows for i,y in enumerate(columns)]
    faces=[(i+j,i+j+1,i+j+length+1,i+j+length)
           for i in range(0,(len(rows)-1)*length,length) for j in range(length-1)]
    cover=mesh_object(vehicle+" lower dashboard pedal-box return",collection,material,points,faces,
                      [((y-columns[0])/.56,(z-.68)/.33) for x,y,z in points])
    for face in cover.data.polygons:
        face.use_smooth=True
    shell=cover.modifiers.new("Moulded lower dash wall", "SOLIDIFY")
    shell.thickness=.004
    shell.offset=1
    return cover


def footwell_strips(name,collection,material,rows,side):
    width=len(rows[0])
    points=[(x,side*y,z) for row in rows for x,y,z in row]
    faces=[(i+j,i+j+1,i+j+width+1,i+j+width)
           for i in range(0,(len(rows)-1)*width,width) for j in range(width-1)]
    if side<0:
        faces=[tuple(reversed(face)) for face in faces]
    trim=mesh_object(name,collection,material,points,faces,
                     [((x-.28)*2.4,(z-.31)*2.6+abs(y)*.63) for x,y,z in points])
    smooth=trim.modifiers.new("Soft molded roll into the sill","SUBSURF")
    smooth.levels=2
    for face in trim.data.polygons:
        face.use_smooth=True
    wall=trim.modifiers.new("Moulded trim thickness","SOLIDIFY")
    wall.thickness=.004
    return trim


def thar_kick_panel(collection,materials):
    # Blend the concave return across the existing graphite sill and toe board.
    rows=(
        ((.290,.653,.511),(.296,.696,.521),(.301,.731,.557),(.312,.766,.597)),
        ((.385,.648,.534),(.389,.685,.543),(.407,.728,.570),(.409,.767,.621)),
        ((.459,.648,.554),(.470,.688,.564),(.482,.725,.600),(.482,.769,.656)),
        ((.520,.651,.587),(.527,.694,.607),(.537,.733,.637),(.535,.768,.681)),
        ((.573,.654,.667),(.583,.695,.673),(.575,.730,.690),(.562,.767,.720)),
        ((.585,.665,.725),(.592,.694,.727),(.585,.730,.734),(.579,.767,.747)),
    )
    for side in (-1,1):
        footwell_strips(f"Thar {side:+d} moulded outer footwell return",collection,materials["vinyl"],rows,side)


def nano_toe_board(collection,mats):
    # Tuck the lower carpet edge below the existing floor seam.
    rows=((.783,.313),(.840,.317),(.875,.343),(.892,.394),(.885,.491),(.874,.583),
          (.858,.672),(.843,.744),(.815,.809))
    columns=(-.711,-.668,-.630,-.521,-.406,-.276,-.150,-.067,0,.067,.150,.276,.406,.521,.630,.668,.711)
    width=len(columns)
    points=[(x-.012*(y/.707)**2,y,z) for x,z in rows for y in columns]
    faces=[(i+j,i+j+width,i+j+width+1,i+j+1)
           for i in range(0,(len(rows)-1)*width,width) for j in range(width-1)]
    carpet=bpy.data.objects["Body section - carpet"].data.materials[0]
    liner=mesh_object("Nano lower cabin toe-board liner",collection,carpet,points,faces,
                      [((y+.711)/1.422,((z-.313)+.24*(x-.783))/.525) for x,y,z in points])
    for face in liner.data.polygons:
        face.use_smooth=True
    shell=liner.modifiers.new("Moulded liner thickness","SOLIDIFY")
    shell.thickness=.006
    shell.offset=-1
    sides=(
        ((.577,.536,.315),(.577,.574,.320),(.577,.623,.350),(.578,.635,.361)),
        ((.690,.533,.315),(.690,.572,.320),(.693,.622,.350),(.697,.637,.388)),
        ((.763,.532,.316),(.768,.571,.324),(.773,.620,.363),(.776,.640,.402)),
        ((.819,.531,.325),(.830,.570,.341),(.823,.619,.380),(.826,.644,.433)),
        ((.864,.533,.404),(.865,.570,.420),(.858,.618,.442),(.862,.647,.477)),
        ((.871,.537,.506),(.865,.572,.504),(.865,.618,.512),(.865,.648,.523)),
    )
    for side in (-1,1):
        footwell_strips(f"Nano {side:+d} outer sill and toe-board return",collection,carpet,sides,side)
    for y in (-.604,-.139,.139,.604):
        spindle("Nano toe-board retaining button",(.858-.012*(y/.707)**2,y,.672),
                .0048,.004,mats["pedal_grip"],collection)


def cabin_surfaces(vehicle):
    nose, floor = ("Thar formed toe board and sealed firewall","Thar continuous rubber floor and raised cargo deck") \
        if vehicle=="Thar" else ("Nano lower cabin toe-board liner","Body section - carpet")
    return ((Vector((1,0,0)),surface(bpy.data.objects[nose])),
            (Vector((0,0,-1)),surface(bpy.data.objects[floor])))


def clearance_mm(geometry, point):
    """Measure toward the toe board and down to the floor along separate axes."""
    values=[]
    for direction, shell in geometry:
        hit,_,_,_=shell.ray_cast(point-direction*.22,direction,.45)
        if hit is not None:
            values.append((hit-point).dot(direction)*1000)
    return min(values,default=230.0)


def travel_limit(pivot, tread, requested, geometry):
    probes=[tread.matrix_world@v.co for v in tread.data.vertices]
    # Limit the authored stroke to the real toe-board mesh, not a generic angle.
    for angle in range(requested,5,-1):
        gaps=[]
        for i in range(13):
            rotate=spin((0,1,0),-angle*i/12)
            gaps.extend(clearance_mm(geometry,pivot+rotate@(point-pivot)) for point in probes)
        if min(gaps)>=8:
            return angle,round(min(gaps),3)
    raise ValueError(f"A pedal has no clear travel in this footwell: {tread.name}")


def bracket(label, pivot, collection, materials, nano, throttle):
    x,y,z=pivot
    if throttle and not nano:
        box(label+" compact fixed throttle housing",(x+.024,y,z+.012),
            (.068,.056,.061),.008,materials["vinyl"],collection)
        spindle(label+" captive throttle pivot",(x,y,z),.008,.049,
                materials["steel"],collection,axis="Y")
        return
    width=.014 if nano else .017
    for side in (-1,1):
        box(label+" folded carrier cheek",(x+.024,y+side*width,z+.013),
            (.068,.004,.042),.002,materials["steel"],collection)
    box(label+" fixed mounting flange",(x+.056,y,z+.013),(.010,width*2.8,.045),
        .002,materials["steel"],collection)
    spindle(label+" captive cross pin",(x,y,z),.0071,width*2.8,
            materials["steel"],collection,axis="Y")


def linkage(prefix, spec, joint, face, frames, clip, collection, mat):
    if spec.linkage=="throttle sensor":
        return
    moving=joint.lerp(lever_guide(spec,joint,face)[1],.64)
    fixed=joint+Vector((.061 if spec.linkage.endswith("cable") else .055,0,-.043))
    suffix=" cable end" if spec.linkage.endswith("cable") else " pushrod"
    rod=spindle(prefix+suffix,(0,0,0),.003 if suffix==" cable end" else .006,1.0,
                mat["chromed"],collection,axis="Z")
    spindle(prefix+" "+spec.linkage+" sleeve",fixed,.012,.029,mat["vinyl"],collection,axis="X")
    samples=[]
    for frame, angle in frames:
        end=joint+spin((0,1,0),angle)@(moving-joint)
        delta=fixed-end
        samples.append((frame,(fixed+end)*.5,delta.to_track_quat("Z","Y"),Vector((1,1,delta.length))))
    rod.rotation_mode="QUATERNION"
    _,rod.location,rod.rotation_quaternion,rod.scale=samples[0]
    animation(rod,clip,samples)


def pedal_fitments(vehicle, mats):
    collection=group(vehicle+" | suspended manual pedal box")
    nano=vehicle=="Nano"
    if nano:
        nano_toe_board(collection,mats)
    else:
        thar_kick_panel(collection,mats)
    lower_dash(vehicle,collection)
    bpy.context.view_layer.update()
    geometry=cabin_surfaces(vehicle)
    clips, report=[], {}
    for spec in NANO if nano else THAR:
        label=f"{vehicle} {spec.label}"
        pin,face=Vector(spec.pin),Vector(spec.face)
        pivot=new_pivot(label+" pedal pivot",pin,collection)
        bracket(label,pin,collection,mats,nano,spec.label=="Accelerator")
        for obj in list(bpy.context.scene.objects):
            if obj.name.startswith(label+" | "):
                bpy.data.objects.remove(obj,do_unlink=True)
        tread,details=pedal_face(spec,label,face,collection,mats,nano)
        details.append(pedal_arm(label+" | stamped lever shank",collection,
                                 mats["pedal_steel"],spec,pin,face,nano))
        for part in details:
            attach(part,pivot)
        bpy.context.view_layer.update()
        angle,gap=travel_limit(pin,tread,spec.throw,geometry)
        keys=[(1,0),(11,-angle*.34),(23,-angle),(37,-angle),(49,-angle*.26),(61,0)]
        clip=spec.label+" pedal press and return"
        swing(pivot,clip,(0,1,0),keys)
        linkage(label,spec,pin,face,keys,clip,collection,mats)
        clips.append(clip)
        end=pin+spin((0,1,0),-angle)@(face-pin)
        report[spec.label]={"pivot":list(pin),"rest_pad":list(face),"pitch_up_deg":spec.tilt,
                            "face_dimensions_mm":[spec.width*1000,spec.height*1000],
                            "sweep_deg":angle,"pad_travel_mm":round((end-face).length*1000,2),
                            "smallest_sampled_pad_clearance_mm":gap,"linkage":spec.linkage}
    brake=next(spec for spec in (NANO if nano else THAR) if spec.label=="Brake")
    switch=Vector(brake.pin)+Vector((.044,0,-.027))
    box(vehicle+" brake pedal switch housing",switch,(.024,.022,.021),.003,mats["vinyl"],collection)
    spindle(vehicle+" brake switch contact tip",switch-Vector((.015,0,0)),
                .0035,.012,mats["print"],collection,axis="X")
    return clips,report


def column_fitments(vehicle, mats):
    trim=group(vehicle+" | steering column fitments")
    x,y,z=(.093,-.421,1.129) if vehicle=="Thar" else (.567,-.365,1.031)
    shell=box(vehicle+" split steering column shroud",(x+.014,y,z-.006),
              (.103,.134,.093),.018,mats["vinyl"],trim)
    shell.rotation_euler.y=.11
    for side,label,length in ((-1,"right light and indicator",.201),(1,"left wipe and wash",.179)):
        stem=vehicle+" "+label+" stalk"
        path(stem+" moulded lever",[(x,y+side*.058,z),(x-.016,y+side*.103,z+.012),
                    (x-.029,y+side*(length-.068),z+.026),(x-.036,y+side*(length-.031),z+.029)],
                    .008,mats["vinyl"],trim)
        base=(x-.036,y+side*(length-.019),z+.029)
        spindle(stem+" rotary end switch",base,.012,.041,mats["vinyl"],trim,axis="Y")
        for offset in (-.017,.012):
            spindle(stem+" rotary grip ring",(base[0],base[1]+side*offset,base[2]),
                    .0125,.0045,mats["rubber"],trim,axis="Y")
        text="LIGHT" if side<0 else "INT"
        badge(stem+" printed switch mark",text,(base[0]-.012,base[1],base[2]),.005,
              mats["print"],trim)
    key=(x+.019,y-.066,z-.023)
    spindle(vehicle+" ignition lock outer escutcheon",key,.017,.008,mats["vinyl"],trim,axis="Y")
    spindle(vehicle+" ignition lock cylinder",(key[0],key[1]-.005,key[2]),.0105,.005,
            mats["chromed"],trim,axis="Y")
    slot=box(vehicle+" ignition keyway",(key[0],key[1]-.008,key[2]),(.012,.002,.003),
             .001,mats["rubber"],trim)
    slot.rotation_euler.y=.26


def parking_brake(vehicle, mats):
    trim=group(vehicle+" | mechanical parking brake")
    tag=vehicle+" parking brake"
    xyz=(-.427,-.053,.716) if vehicle=="Thar" else (.147,.002,.548)
    rest=Vector(xyz)
    pivot=new_pivot(tag+" lever pivot",rest,trim)
    spindle(tag+" floor bracket axle",rest,.015,.048,mats["steel"],trim,axis="Y")
    box(tag+" slotted console guide",rest+Vector((.044,0,-.003)),
                  (.161,.081,.034),.010,mats["vinyl"],trim)
    axis_tip=rest+Vector((.218 if vehicle=="Thar" else .173,0,.055))
    arm=path(tag+" pressed lever", [rest,rest+Vector((.033,0,.028)),
                   rest+Vector((.100,0,.043)),axis_tip],.012,mats["steel"],trim)
    attach(arm,pivot)
    grip_end=Vector(axis_tip)+Vector((.009,0,.001))
    grip=spindle(tag+" moulded grip",axis_tip-Vector((.043,0,.006)),.018,.103,
                 mats["rubber"],trim,axis="X")
    grip.rotation_euler.y+=.13
    attach(grip,pivot)
    release=new_pivot(tag+" thumb release",grip_end,trim,pivot)
    button=spindle(tag+" release button",grip_end,.010,.014,mats["chromed"],trim,axis="X")
    attach(button,release)
    clip="Parking brake ratchet apply and release"
    swing(pivot,clip,(0,1,0),[(1,0),(15,-8),(21,-14),(27,-21),(47,-21),(62,0),(75,0)])
    translate(release,clip,[(1,(0,0,0)),(44,(0,0,0)),(47,(-.007,0,0)),
                            (62,(-.007,0,0)),(68,(0,0,0)),(75,(0,0,0))])
    return clip



