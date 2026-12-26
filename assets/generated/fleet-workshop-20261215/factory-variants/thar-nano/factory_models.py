"""Build serviceable, variant-specific Blender models with GLB mechanism clips."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import struct
import sys

import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
FLEET = HERE.parents[1]
SCOPE = FLEET / "curvature-review" / "thar-nano"
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(SCOPE))
sys.path.insert(0, str(FLEET / "cars"))
from cabin_controls import column_fitments, parking_brake, pedal_fitments
from cabin_trim import nano_manual_shift, repair_nano_cowl, thar_hardtop, thar_manual_shift, thar_upper_door_return, window_frame
from mechanisms import animation, attach, clip_pose, discard, identity, new_pivot, spin, split, swing, translate
from revise_vehicles import group, loft
from seat_supports import nano_seats, thar_seats
from wiper_geometry import make_wiper, windshield_surface
from workshop_parts import badge, box, paint, path, ring, spindle


FACTORY = {
    "thar": {
        "name": "Mahindra Thar 2020 LX hardtop mHawk 130 4WD six-speed manual",
        "source": SCOPE / "15-thar-controls" / "Vehicle.blend",
        "references": [
            "https://www.mahindra.com/resources/investor-reports/FY21/Announcements/Press-Release-15-08-2020-New-Thar-Unveil.pdf",
            "https://mvault-cloudfront.mahindra.com/Owner%27s-Manual/All_NewThar_RWD_4WD/All_New_Thar_4WD_and_RWD.html",
            "https://www.youtube.com/watch?v=VfzNpz_QD0Y",
        ],
    },
    "nano": {
        "name": "Tata Nano MY2013 LX 624 cc four-speed manual",
        "source": SCOPE / "12-nano-envelope" / "Vehicle.blend",
        "references": [
            "https://riyatata.com/assets/images/nano.pdf",
            "https://hysonmotors.com/wp-content/uploads/2013/08/Nano-2013-Celebrate2-Awesomeness.pdf",
            "https://docshare01.docshare.tips/files/19062/190625693.pdf#page=79",
        ],
    },
}


def names(section):
    return bpy.data.objects.get("Body section - " + section)


def move_if_found(section, predicate, label, collection, pivot, mandatory=False):
    part = names(section)
    moved = split(part, predicate, label, collection, pivot) if part is not None else None
    if mandatory and not moved:
        raise RuntimeError(f"Could not locate the original {label} geometry")
    return moved


def finishes(name, out):
    materials = {
        "vinyl": paint(name+" formed black polymer", (.024,.026,.029), .67, "vinyl", out),
        "rubber": paint(name+" pressed rubber", (.013,.015,.018), .84, "rubber", out),
        "steel": paint(name+" dark coated steel", (.070,.075,.079), .48, "steel", out, metal=.6),
        "pedal_steel": paint(name+" black e-coated pedal steel", (.037,.036,.034), .63,
                             "steel", out, metal=.18),
        "pedal_grip": paint(name+" molded pedal black rubber", (.022,.022,.021), .86,
                            "rubber", out),
        "chromed": paint(name+" machined bright metal", (.46,.51,.54), .25, "steel", out, metal=.87),
        "cloth": paint(name+" matte woven cloth inset", (.214,.190,.160) if name=="Nano" else (.05,.056,.065),
                      .86,"cloth",out),
        "print": paint(name+" backlit ivory printed legends", (.78,.74,.64), .45,"enamel",out),
        "needle": paint(name+" instrument needle", (.72,.06,.025), .38,"enamel",out),
    }
    if name=="Thar":
        materials["pedal_satin"]=paint("Thar muted brushed pedal edge",(.133,.140,.146),.55,
                                      "steel",out,metal=.51)
    return materials


def side_rule(side, minx, maxx, ymin, zmin, zmax):
    def contained(a, b, _):
        return minx<a[0] and b[0]<maxx and (a[1]>ymin if side>0 else b[1]<-ymin) and zmin<a[2] and b[2]<zmax
    return contained


def wheel_controls(model, mounts):
    left = bpy.data.objects.get("Thar RHD steering rim") if model=="thar" else None
    if left:
        steer = new_pivot("Thar steering column",(.016,-.421,1.119),mounts)
        prefixes=("Thar RHD steering rim","Steering spoke","Thar padded wheel hub","Thar steering boss",
                  "Thar steering thumb","Thar thumb switch mark")
        for obj in list(bpy.context.scene.objects):
            if obj.name.startswith(prefixes):
                attach(obj,steer)
    else:
        steer=new_pivot("Nano steering column",(.53,-.365,1.015),mounts)
        criterion=lambda a,b,n:.454<a[0]<.51 and b[0]<.60 and -.52<a[1] and b[1]<-.21 and .85<a[2] and b[2]<1.19
        move_if_found("kuze_nova_cerna",criterion,"Nano LX three-spoke steering rim",mounts,steer,True)
        move_if_found("perfored_leadher",criterion,"Nano LX steering wheel hub",mounts,steer)
        move_if_found("Nano LX satin silver centre moulding",criterion,"Nano steering wheel spokes",mounts,steer)
    swing(steer,"Steering left and right",(1,0,.24),[(1,0),(25,110),(49,0),(73,-110),(97,0)])
    wheel_rolls={}
    for stem in ("FrontLeftWheel","FrontRightWheel","RearLeftWheel","RearRightWheel"):
        obj=next(o for o in bpy.context.scene.objects if o.type=="MESH" and o.name.startswith(stem))
        axle=obj.matrix_world.translation.copy()
        front=stem.startswith("Front")
        side=1 if "Left" in stem else -1
        parent=None
        if front:
            parent=new_pivot(stem+" steering knuckle",axle,mounts)
            inside, outside=28,21
            left_angle=inside if side>0 else outside
            right_angle=outside if side>0 else inside
            swing(parent,"Steering left and right",(0,0,1),
                  [(1,0),(25,left_angle),(49,0),(73,-right_angle),(97,0)])
        roll=new_pivot(stem+" axle",axle,mounts,parent)
        attach(obj,roll)
        swing(roll,"Wheel roll",(0,1,0),[(frame+1,frame*360/32) for frame in range(33)])
        wheel_rolls[stem]=list(axle)
    return wheel_rolls


def rear_dampers(hinge, collection, mat):
    times=[(1,0),(36,0),(58,78),(79,78),(101,0),(132,0)]
    for side in (-1,1):
        anchor=Vector((-1.597,side*.531,1.428))
        fit=Vector((-1.633,side*.493,1.508))
        outer=spindle("Thar lift glass damper cylinder", (0,0,0), .0105, 1, mat["steel"],collection,axis="Z")
        inner=spindle("Thar lift glass damper rod",(0,0,0),.0042,1,mat["chromed"],collection,axis="Z")
        outer_keys,inner_keys=[],[]
        for f, value in times:
            end=hinge.location+spin((0,1,0),value)@(fit-hinge.location)
            vector=end-anchor
            direction=vector.normalized()
            orientation=direction.to_track_quat("Z","Y")
            barrel=min(.21,vector.length*.80)
            outer_keys.append((f,anchor+direction*(barrel/2),orientation,Vector((1,1,barrel))))
            inner_keys.append((f,(anchor+end)/2,orientation,Vector((1,1,vector.length))))
        for part, keys in ((outer,outer_keys),(inner,inner_keys)):
            part.location=keys[0][1]
            part.rotation_mode="QUATERNION"
            part.rotation_quaternion=keys[0][2]
            part.scale=keys[0][3]
            animation(part,"Rear swing gate then lift glass",keys)


def thar(out):
    col = group("Factory Thar | articulated service parts")
    mat=finishes("Thar",out/"PaintMaps")
    thar_hardtop(names("aiStandardSurface25SG"),mat["vinyl"])
    motions=[]
    for side, word in ((1,"left"),(-1,"right")):
        door = new_pivot("Thar "+word+" front door hinge",(.555,side*.779,.835),col)
        criterion=side_rule(side,-.442,.627,.625,.59,1.802)
        for section, label in (("aiStandardSurface21SG","skin and window frame"),
                               ("aiStandardSurface22SG","exterior handle"),
                               ("aiStandardSurface34SG","glazing surround")):
            move_if_found(section,criterion,"Thar "+word+" door | "+label,col,door,True)
        skin=bpy.data.objects["Thar "+word+" door | skin and window frame"]
        thar_upper_door_return(side,col,skin.data.materials[0],mat["rubber"])
        glass=new_pivot("Thar "+word+" power rearward-slanted front glass track",
                       (.246,side*.741,1.301),col,door)
        move_if_found("aiStandardSurface41SG",criterion,"Thar "+word+" door | front drop glass",col,glass,True)
        door_trim=("Thar black textured front door card","Thar inset armrest",
                   "Thar recessed door pull","Door card speaker grille slot")
        for obj in list(bpy.context.scene.objects):
            if word+" ORVM" in obj.name or (
                    obj.name.startswith(door_trim) and (obj.matrix_world.translation.y*side>.54 or
                    (obj.type=="MESH" and obj.data.vertices and
                     sum((obj.matrix_world@v.co).y for v in obj.data.vertices)*side>
                         .54*len(obj.data.vertices)))):
                attach(obj,door)
        swing(door,f"{word.title()} front door",(0,0,1),[(1,0),(33,-side*66),(54,-side*66),(82,0)])
        translate(glass,f"{word.title()} power window",[(1,(0,0,0)),(32,(0,-side*.041,-.411)),
                                                        (58,(0,-side*.041,-.411)),(91,(0,0,0))])
        motions.extend([f"{word.title()} front door",f"{word.title()} power window"])
    gate = new_pivot("Thar right-hand rear swing-gate hinge",(-1.670,-.534,.961),col)
    for section,label in (("aiStandardSurface33SG","swing-gate skin"),("aiStandardSurface38SG","mounted spare tyre"),
                          ("aiStandardSurface39SG","mounted spare rim")):
        move_if_found(section,lambda a,b,n:True,"Thar rear | "+label,col,gate,True)
    move_if_found("aiStandardSurface22SG",lambda a,b,n:b[0]<-1.6,"Thar rear | swing-gate handle",col,gate)
    glass = new_pivot("Thar hardtop flip-glass top hinge",(-1.583,0,1.780),col)
    for section,label in (("aiStandardSurface34SG","flip-glass perimeter"),("aiStandardSurface41SG","flip-glass glazing")):
        move_if_found(section,lambda a,b,n:b[0]<-1.48 and a[2]>1.25,"Thar rear | "+label,col,glass,True)
    label="Rear swing gate then lift glass"
    swing(gate,label,(0,0,1),[(1,0),(33,96),(104,96),(132,0)])
    swing(glass,label,(0,1,0),[(1,0),(36,0),(58,78),(79,78),(101,0),(132,0)])
    rear_dampers(glass,col,mat)
    motions.append(label)
    for word in ("left","right"):
        pivot=bpy.data.objects[f"Thar rear {word} | split backrest hinge"]
        label=f"{word.title()} rear seat fold"
        swing(pivot,label,(0,1,0),[(1,0),(31,68),(55,68),(87,0)])
        motions.append(label)
    seat_clips, support_stations=thar_seats(col,mat)
    motions.extend(seat_clips)
    screen=windshield_surface(names("aiStandardSurface41SG"))
    prior=names("aiStandardSurface19SG")
    for y,word,z,rest_z,offset in ((-.336,"right",1.351,1.445,.227),(.199,"left",1.355,1.449,.221)):
        pivot=new_pivot(f"Thar {word} front wiper motor shaft",(.598,y,z),col)
        discard(prior,lambda a,b,n: a[1]>y+.011 and b[1]<y+.46 and n>=28 and a[2]>1.34)
        make_wiper(f"Thar {word} front wiper",screen,col,mat,pivot,(1,0,.41),"Twin windshield wipe",
                   y+offset,rest_z,.4064,46)
    motions.append("Twin windshield wipe")
    shift=new_pivot("Thar manual transfer box selector",(-.225,.070,.741),col)
    interlock=new_pivot("Thar transfer selector push-down detent",(-.188,.070,.815),col,shift)
    for obj in list(bpy.context.scene.objects):
        if obj.name.startswith(("4WD selector shaft","4WD selector head")):
            attach(obj,interlock)
    label="Transfer range 2H 4H N 4L"
    swing(shift,label,(0,1,0),[(1,-17),(20,-17),(38,-6),(58,-6),(73,2),(91,12),
                              (110,12),(126,2),(142,-6),(154,-6),(170,-17)])
    translate(interlock,label,[(1,(0,0,0)),(59,(0,0,0)),(65,(0,0,-.013)),(74,(0,0,-.013)),
                              (79,(0,0,0)),(125,(0,0,0)),(132,(0,0,-.013)),(143,(0,0,-.013)),
                              (150,(0,0,0)),(170,(0,0,0))])
    motions.append(label)
    for label_word,y in (("left",.064),("right",-.064)):
        box(f"Thar {label_word} central power window rocker",(-.295,y,.732),(.024,.022,.010),.003,mat["vinyl"],col)
    motions.extend(thar_manual_shift(col, mat, list(bpy.context.scene.objects)))
    pedal_clips, pedal_report=pedal_fitments("Thar",mat)
    motions.extend(pedal_clips)
    column_fitments("Thar",mat)
    motions.append(parking_brake("Thar",mat))
    wheels=wheel_controls("thar",col)
    motions.extend(["Steering left and right","Wheel roll"])
    return {"clips":motions,"wheel_origins_blender_m":wheels,"pedals":pedal_report,"seat_support_stations":support_stations,"closed_front_doors":2,"rear_access":"right-hand swing door and upward hardtop glass",
            "shift_positions":["2H","4H","N","4L"],"factory_driveline":{"engine":"2184 cc mHawk 130 diesel",
             "gearbox":"6-speed manual","transfer":"part-time selectable 4WD"}}


def nano_bench(col,mat):
    retired=0
    for section in ("Nano LX taupe cross-weave seat","carpet","kuze_nova_cerna","perfored_leadher"):
        part=names(section)
        retired+=discard(part,lambda a,b,n: a[0]<-.83 and b[0]<-.83 and a[2]>.67 and b[2]>1.085
                         and max(abs(a[1]),abs(b[1]))<.660)
    cushion=loft("Nano rear full-width cushion",col,mat["cloth"],[
        (-.706,.624,.193,.551),(-.706,.648,.219,.568),(-.701,.702,.221,.568),
        (-.709,.732,.210,.561),(-.717,.743,.187,.538)],0,sides=64,exponent=.44)
    hinge=new_pivot("Nano LX single bench backrest hinge",(-.940,0,.715),col)
    back=loft("Nano rear single full-width backrest",col,mat["cloth"],[
        (-.937,.699,.045,.539),(-.944,.729,.072,.555),(-.975,.829,.070,.558),
        (-1.014,.984,.060,.555),(-1.047,1.116,.054,.541),(-1.057,1.156,.038,.515)],0,sides=64,exponent=.46)
    attach(back,hinge)
    for y in (-.221,.221):
        s=path("Nano woven centre stitch line",[(-.871,y,.740),(-.901,y,.820),(-.953,y,.995),(-1.007,y,1.119)],
               .0018,mat["vinyl"],col)
        attach(s,hinge)
    strap=path("Nano left pull strap for the rear seat",[(-1.061,.449,1.151),(-1.034,.446,1.197),
                (-1.007,.436,1.182),(-1.023,.430,1.157)],.006,mat["vinyl"],col)
    attach(strap,hinge)
    swing(hinge,"Full-width rear bench fold",(0,1,0),[(1,0),(35,75),(63,75),(99,0)])
    return retired



def nano_cluster(col, mat):
    current = names("centralni_display")
    if current:
        bpy.data.objects.remove(current, do_unlink=True)
    # The June 2013 LX uses the non-EPS cluster. The speedometer sits to
    # the left of the fuel/odometer LCD, and its scale increases clockwise.
    face = spindle("Nano non-EPS oval black instrument fascia", (.638,.002,1.171),.048,.018,mat["vinyl"],col)
    face.scale.y = 1.87
    bezel = ring("Nano non-EPS oval dial perimeter", (.623,.002,1.171),.048,.0025,mat["steel"],col)
    bezel.scale.y = 1.88
    x, y, z = .618, .025, 1.163
    for index in range(13):
        angle = math.radians(-27 + 17.25 * index)
        tick = box("Nano speedometer scale mark",
                   (x, y + math.cos(angle) * .036, z + math.sin(angle) * .036),
                   (.002, .0065 if index % 2 == 0 else .0042, .0011), .0004, mat["print"], col)
        tick.rotation_euler.x = angle
        if index % 2 == 0:
            badge("Nano speedometer number " + str(index * 10), str(index * 10),
                  (x-.002,y + math.cos(angle) * .027,z + math.sin(angle) * .027), .0068, mat["print"], col)
    spindle("Nano speedometer needle hub", (x-.005,y,z),.0046,.0035,mat["steel"],col)
    pivot = new_pivot("Nano non-EPS speedometer needle pivot", (x-.008,y,z),col)
    angle = math.radians(-27)
    tip = (x-.009,y+.032*math.cos(angle),z+.032*math.sin(angle))
    needle = path("Nano MY2013 amber speedometer pointer", [(x-.009,y,z),tip],.0013,mat["needle"],col)
    attach(needle,pivot)
    badge("Nano speed scale units","km/h",(x-.002,y,z+.014),.0055,mat["print"],col)
    swing(pivot,"Analog gauge full scale test",(1,0,0),[(1,0),(22,100),(45,207),(58,100),(75,0)])
    lcd = bpy.data.materials.new("Nano early monochrome LCD")
    lcd.diffuse_color = (.27,.32,.24,1)
    box("Nano cluster fuel and odometer LCD", (x,-.048,1.164),(.005,.039,.022),.002,lcd,col)
    badge("Nano LCD reading","000042 km",(x-.004,-.048,1.159),.0048,mat["vinyl"],col)
    for index in range(6):
        box("Nano LCD fuel segment", (x-.003,-.033-index*.0042,1.170),(.001,.003,.003),.00035,
            mat["vinyl"],col)
    for symbol, yy, zz in (("◀",.068,1.163),("▶",-.074,1.163),("ABS",-.048,1.143),("!",.070,1.177)):
        badge("Nano instrument warning symbol", symbol, (x-.003,yy,zz),.0047,mat["print"],col)
    spindle("Nano instrument trip reset pin",(x-.002,-.053,1.130),.0026,.005,mat["vinyl"],col)


def nano_climate(col, mat):
    # 2013 console order from the maker's driving controls diagram: vents,
    # air conditioning, then the radio. Preserve the lower console moulding.
    for obj in list(bpy.data.objects):
        if obj.name.startswith(("Nano heater dial", "Nano heater legend")):
            bpy.data.objects.remove(obj, do_unlink=True)
    for plate in ("Dark graphite dash moulding", "Dark graphite dash moulding.001"):
        blank = names(plate)
        if blank:
            bpy.data.objects.remove(blank, do_unlink=True)
    old_knobs = names("plastic_mat")
    discard(old_knobs, lambda a,b,n: .516<a[0] and b[0]<.600 and -.10<a[1] and b[1]<.101
            and .963<a[2] and b[2]<1.024)
    for side in (-1,1):
        y = side*.066 + .002
        recess = spindle("Nano round centre vent deep shell", (.747,y,1.072),.0245,.014,mat["vinyl"],col)
        recess.rotation_euler.y += .27
        rim = ring("Nano round centre vent beveled rim", (.738,y,1.072),.0245,.0027,mat["steel"],col)
        rim.rotation_euler.y += .27
        for offset in (-2,-1,0,1,2):
            slat = box("Nano HVAC vent adjustable horizontal louvre", (.734-offset*.0018,y,1.072+offset*.0073),
                       (.008,.039-abs(offset)*.004,.0028),.0011,mat["steel"],col)
            slat.rotation_euler.y = .22
    climate_back=box("Nano shaped HVAC console insert",(.522,.002,.993),(.009,.204,.080),
                     .008,names("Nano LX satin silver centre moulding").data.materials[0],col)
    climate_back.rotation_euler.y=.41
    for x,y,z,label in ((.525,.002,1.006,"0  1  2  3"),(.506,.075,.986,"TEMP"),(.506,-.071,.986,"AIR")):
        spindle("Nano climate rotary control "+label,(x,y,z),.021,.017,mat["vinyl"],col)
        box("Nano HVAC ivory rotary index",(x-.009,y,z+.012),(.002,.0023,.008),.0006,mat["print"],col)
        badge("Nano climate label "+label,label,(x-.010,y,z+.027),.0061,mat["print"],col)
    box("Nano lower intake slide switch slot",(.501,.002,.961),(.012,.081,.009),.003,mat["vinyl"],col)
    box("Nano recirculation slide grip",(.492,-.014,.961),(.013,.019,.008),.002,mat["steel"],col)

def nano_bonnet(col,mat):
    pivot=new_pivot("Nano under-windscreen front bonnet hinge",(1.018,0,1.101),col)
    bonnet=lambda a,b,n: 1.005<a[0]<1.04 and 1.44<b[0]<1.48 and .62<a[2]<.68 and n>400
    move_if_found("carpaint",bonnet,"Nano pressed front service bonnet",col,pivot,True)
    box("Nano front service compartment formed lower tray",(1.147,0,.555),
            (.486,.990,.084),.031,mat["vinyl"],col)
    spare_col=group("Nano LX | under-bonnet spare and jack")
    tread=ring("Nano front compartment compact spare tyre",(1.121,0,.652), .211,.039,mat["rubber"],spare_col)
    tread.rotation_euler.y=0
    spindle("Nano front compartment spare steel centre",(1.121,0,.655),.154,.034,
                 mat["steel"],spare_col,axis="Z")
    box("Nano spare tyre retaining block",(1.121,0,.686),(.082,.079,.035),.010,mat["steel"],spare_col)
    for side in (-1,1):
        box("Nano spare wheel side restraint",(1.112,side*.291,.619),(.302,.067,.108),.019,mat["vinyl"],col)
    swing(pivot,"Front service bonnet",(0,1,0),[(1,0),(38,-64),(65,-64),(101,0)])


def nano(out):
    col=group("Factory Nano | articulated panels and controls")
    mat=finishes("Nano",out/"PaintMaps")
    motions=[]
    for side,word in ((1,"left"),(-1,"right")):
        for row in ("front","rear"):
            hinge_x=.728 if row=="front" else -.137
            label=f"{word.title()} {row} door"
            door=new_pivot("Nano "+label+" hinge",(hinge_x,side*.706,.698),col)
            targets=(side_rule(side,-.167,.766,.607,.31,1.076) if row=="front"
                     else side_rule(side,-1.047,-.106,.613,.327,1.153))
            skins=move_if_found("carpaint",targets,"Nano "+label+" pressed skins",col,door,True)
            card=(side_rule(side,-.105,.682,.611,.526,1.016) if row=="front"
                  else side_rule(side,-.950,-.217,.627,.547,1.075))
            move_if_found("kuze_nova",card,"Nano "+label+" inner trim",col,door,True)
            lower_card=(side_rule(side,-.065,.670,.614,.362,.553) if row=="front"
                        else side_rule(side,-.902,-.200,.630,.404,.780))
            upholstered_card=(side_rule(side,-.091,.452,.611,.603,.854) if row=="front"
                              else side_rule(side,-.955,-.452,.629,.735,.984))
            move_if_found("Nano LX sand polypropylene",lower_card,
                          "Nano "+label+" lower moulded door card",col,door,True)
            move_if_found("Nano LX taupe cross-weave seat",upholstered_card,
                          "Nano "+label+" upholstered door insert",col,door,True)
            window = new_pivot("Nano "+label+" glass track",(hinge_x-.252,side*.655,1.129),col,door)
            glass=(side_rule(side,-.161,.654,.514,.998,1.573) if row=="front"
                   else side_rule(side,-1.001,-.207,.514,1.073,1.575))
            pane=move_if_found("Transparent_Glass",glass,"Nano "+label+" roll-down glass pane",col,window,True)
            window_frame(pane, door, side, skins.data.materials[0], mat["rubber"], col)
            if row=="front":
                for section in ("carpaint","chrome.001","plastic_mat"):
                    rule=side_rule(side,.566,.688,.702,.877,1.199)
                    move_if_found(section,rule,"Nano "+word+" door mounted mirror "+section,col,door)
            # Pull handles remain on the moving skins.
            grip_x=hinge_x-.649
            latch=box("Nano "+label+" black exterior handle insert",(grip_x,side*.744,.860 if row=="front" else .925),
                      (.113,.021,.029),.007,mat["vinyl"],col)
            attach(latch,door)
            swing(door,label,(0,0,1),[(1,0),(31,-side*(66 if row=="front" else 62)),
                                     (56,-side*(66 if row=="front" else 62)),(88,0)])
            window_name=f"{word.title()} {row} {'power' if row=='front' else 'manual'} window"
            translate(window,window_name,[(1,(0,0,0)),(37,(0,-side*.036,-.377)),
                                          (59,(0,-side*.036,-.377)),(96,(0,0,0))])
            if row=="rear":
                crank=new_pivot("Nano "+word+" rear manual window crank",(grip_x+.233,side*.640,.83),col,door)
                lever=path("Nano manual glass regulator crank",[(grip_x+.233,side*.637,.830),
                    (grip_x+.240,side*.606,.792),(grip_x+.250,side*.590,.768)],.006,mat["vinyl"],col)
                attach(lever,crank)
                swing(crank,window_name,(0,1,0),[(1,0),(10,90),(19,180),(28,270),(37,360),(59,360),
                                                  (68,270),(77,180),(86,90),(96,0)])
            motions.extend([label,window_name])
    cuts=nano_bench(col,mat)
    support_stations=nano_seats(col,mat)
    motions.append("Full-width rear bench fold")
    nano_cluster(col,mat)
    nano_climate(col,mat)
    gear_top=lambda a,b,n: .415<a[0] and b[0]<.443 and -.012<a[1] and b[1]<.015 and a[2]>.778 and b[2]<.819
    shifter_bits=[move_if_found(section,gear_top,"Nano manual shifter original "+section,col,None,True)
                  for section in ("chrome.001","Nano LX sand polypropylene")]
    motions.extend(nano_manual_shift(col,mat,shifter_bits))
    motions.append("Analog gauge full scale test")
    nano_bonnet(col,mat)
    motions.append("Front service bonnet")
    plastics=names("outdoor_plastic")
    old_wipers=discard(plastics,lambda a,b,n:a[2]>1.115 and b[2]<1.29 and
                       (b[0]<-1.21 or (a[0]>.84 and b[0]<1.14)))
    repair_nano_cowl(names("plastic_mat"),col)
    pivot=new_pivot("Nano single windshield wiper shaft",(1.019,-.170,1.168),col)
    spindle("Nano windshield wiper shaft cap",(1.019,-.17,1.168),.014,.023,mat["rubber"],col)
    screen=windshield_surface(names("Transparent_Glass"))
    make_wiper("Nano 650 mm front wiper",screen,col,mat,pivot,(1,0,1.67),"Single windshield wipe",
               .116,1.238,.650,60,primary=.42)
    motions.append("Single windshield wipe")
    pedal_clips, pedal_report=pedal_fitments("Nano",mat)
    motions.extend(pedal_clips)
    column_fitments("Nano",mat)
    motions.append(parking_brake("Nano",mat))
    wheels=wheel_controls("nano",col)
    motions.extend(["Steering left and right","Wheel roll"])
    return {"clips":motions,"wheel_origins_blender_m":wheels,"pedals":pedal_report,"original_rear_seat_triangles_replaced":cuts,
            "original_wiper_triangles_replaced":old_wipers,"seat_support_stations":support_stations,"rear_glass_fixed":True,"service_spare_in_front":True,
            "factory_driveline":{"engine":"624 cc petrol at rear","gearbox":"4-speed manual","drive":"rear-wheel drive"}}


def proof(out, camera_pos, target, name, clips=(), frame=1, lens=46, interior=False):
    scene=bpy.context.scene
    camera=scene.camera
    camera.data.type="PERSP"
    camera.data.lens=lens
    camera.data.clip_start=.014
    camera.location=camera_pos
    camera.rotation_euler=(Vector(target)-camera.location).to_track_quat("-Z","Y").to_euler()
    clip_pose(scene, clips, frame)
    temporary=None
    if interior:
        d=bpy.data.lights.new("Reference cabin fill","AREA")
        d.energy=24
        d.size=.40
        temporary=bpy.data.objects.new("Reference cabin fill",d)
        scene.collection.objects.link(temporary)
        temporary.location=Vector(camera_pos)+Vector((0,.045,.15))
        temporary.rotation_euler=(Vector(target)-temporary.location).to_track_quat("-Z","Y").to_euler()
    scene.render.resolution_x,scene.render.resolution_y=820,512
    scene.cycles.samples=8
    scene.render.filepath=str(out/(name+".png"))
    bpy.ops.render.render(write_still=True)
    if temporary:
        bpy.data.objects.remove(temporary,do_unlink=True)


def audit(glb, expected):
    with glb.open("rb") as f:
        magic,version,whole,amount,chunk=struct.unpack("<4sIII4s",f.read(20))
        assert (magic,version,whole,chunk)==(b"glTF",2,glb.stat().st_size,b"JSON")
        d=json.loads(f.read(amount))
    actual={a["name"]:len(a["channels"]) for a in d.get("animations",[])}
    missing=set(expected)-actual.keys()
    if missing:
        raise RuntimeError(f"GLB tracks missing: {missing}; exported: {actual}")
    triangles=sum(d["accessors"][p.get("indices",p["attributes"]["POSITION"])]["count"]//3
                  for mesh in d["meshes"] for p in mesh["primitives"] if p.get("mode",4)==4)
    with glb.open("rb") as f:
        sha=hashlib.file_digest(f,"sha256").hexdigest()
    return {"glb_sha256":sha,"triangles":triangles,"animation_channels_per_clip":actual,
            "images":len(d.get("images",[]))}


def run(model, render_only=False, model_only=False):
    record=FACTORY[model]
    out=HERE/model
    out.mkdir(exist_ok=True)
    if not render_only:
        bpy.ops.wm.open_mainfile(filepath=str(record["source"]))
        data=globals()[model](out)
        scene=bpy.context.scene
        scene.render.fps=30
        clip_pose(scene, set(data["clips"]), 1)
        bpy.ops.file.pack_all()
        bpy.context.preferences.filepaths.save_version=0
        bpy.ops.wm.save_as_mainfile(filepath=str(out/"Factory.blend"))
        studio=bpy.data.collections.get("Studio only")
        bpy.ops.object.select_all(action="DESELECT")
        for o in scene.objects:
            if o.type in ("MESH","EMPTY") and studio not in o.users_collection:
                o.select_set(True)
        bpy.ops.export_scene.gltf(filepath=str(out/"Factory.glb"),export_format="GLB",
                                 use_selection=True,export_apply=True,export_animation_mode="NLA_TRACKS")
        content={**data,"vehicle":record["name"],"references":record["references"],
                 "source_model":str(record["source"].relative_to(FLEET)),
                 "export":audit(out/"Factory.glb",data["clips"])}
        (out/"mechanisms.json").write_text(json.dumps(content,indent=2)+"\n")
        print("Verified "+record["name"]+": "+json.dumps(content["export"]),flush=True)
    else:
        bpy.ops.wm.open_mainfile(filepath=str(out/"Factory.blend"))
    if model_only:
        return
    if model=="thar":
        proof(out,(-4.56,-3.89,2.48),(-.95,0,.98),"rear-access",
              ("Rear swing gate then lift glass",),70,45)
        proof(out,(1.27,3.40,1.93),(-.37,.12,.96),"rear-seat-entry",
              ("Left front door","Left co-driver tip and slide"),52,39)
        proof(out,(-.34,0,1.49),(-1.33,0,.99),"split-backrests",("Left rear seat fold",),45,18,True)
        proof(out,(-.88,.02,1.35),(.26,0,.89),"cockpit",(),1,18,True)
    else:
        proof(out,(3.45,-3.64,1.94),(.04,0,.81),"side-door-access",
              ("Right front door","Right rear door"),46,41)
        proof(out,(3.0,1.85,1.95),(1.10,0,.72),"bonnet-spare",
              ("Front service bonnet",),52,54)
        proof(out,(-.11,0,1.39),(-.90,0,.77),"bench-fold",
              ("Full-width rear bench fold",),52,18,True)
        proof(out,(-.12,.03,1.21),(.62,0,.97),"analogue-dial",
              ("Analog gauge full scale test",),22,28,True)


if __name__=="__main__":
    opts=argparse.ArgumentParser(description=__doc__)
    opts.add_argument("model",choices=FACTORY)
    opts.add_argument("--render-only",action="store_true")
    opts.add_argument("--model-only",action="store_true")
    args=opts.parse_args(sys.argv[sys.argv.index("--")+1:])
    run(args.model,args.render_only,args.model_only)
