"""Service-era optical units, gutter carrier and windshield mechanism."""

from math import cos, pi, sin, tau

from mathutils import Quaternion, Vector

from mumbai_street_vehicles import curve, material, point
from padmini_taxi_body import rounded_corners


def surface_finishes(v):
    v.finish["rack_zinc"] = material("Carrier | weathered zinc", (.23,.245,.24,1), .41,.72)
    v.finish["grille_slats"] = material("Grille | dark plated steel", (.062,.071,.073,1), .33,.70)
    v.finish["reflector"] = material("Optics | formed lamp reflector", (.45,.46,.448,1), .24,.91)
    lens = material("Optics | unlit clear fluted glass", (.57,.62,.61,.23), .18,.05)
    v.finish["lamp_glass"] = lens
    v.finish["glass_rib"] = material("Optics | prismatic ribs", (.28,.33,.327,.42), .27,.26)
    for key in ("paint", "paint_top", "roof_yellow"):
        nodes = v.finish[key].node_tree.nodes
        normal = next(node for node in nodes if node.type == "NORMAL_MAP")
        normal.inputs["Strength"].default_value = .42 if key == "paint" else .32
        nodes.get("Principled BSDF").inputs["Coat Roughness"].default_value = .27


def roof_rack(v):
    v.group = "Body"
    for z in (1.523,1.572):
        path = rounded_corners([(.294,-.471,z),(.294,.471,z),(-.665,.471,z),(-.665,-.471,z)], .078)
        v.tube("Zinc luggage rack rounded hoop", path, "rack_zinc", .010, closed=True, smooth=False)
    for side in (-1,1):
        for x, y, z in ((-.547,.589,1.382),(.182,.592,1.387)):
            # The clamp hooks over and returns under the external rain trough.
            profile = [(x,side*(y-.008),z+.011),(x,side*(y+.012),z+.004),
                       (x,side*(y+.018),z-.012),(x,side*(y+.001),z-.017)]
            v.tube("Rain gutter hooked clamp jaw", curve(profile,1,closed=False), "rack_zinc", .009, smooth=False)
            v.box("Protective gutter clamp seat", (x,side*(y+.004),z+.004), (.065,.027,.011), "trim",.004)
            stay = [(x,side*(y+.009),z+.012),(x,side*(y+.002),z+.035),
                    (x,side*.507,1.474),(x,side*.470,1.523)]
            v.tube("Carrier stay connected to lower hoop", curve(stay,2,closed=False), "rack_zinc", .009)
            for dx in (-.018,.018):
                v.ring("Rack clamp hex bolt head", (x+dx,side*(y+.019),z+.001),
                       [(-.003,.005),(.004,.005)], "steel",segments=6)
    for i in range(7):
        x = -.537+i*.12
        v.tube("Luggage rack crossbar", [(x,-.470,1.525),(x,.470,1.525)],"rack_zinc",.0065,smooth=False)
        if i%2==0:
            for side in (-1,1):
                v.tube("Carrier guard upright", [(x,side*.470,1.524),(x,side*.470,1.572)],
                       "rack_zinc",.0055,smooth=False)


def rings_x(v, name, x, y, z, profile, finish, *, half_height=0., caps=False, segments=48):
    """Turn a headlamp section or extrude a capsule lamp in the Y-Z plane."""
    points=[]
    for offset, radius in profile:
        for i in range(segments):
            # Do not sample the sign discontinuity exactly at the capsule's tangent.
            a = (i+.5)*tau/segments if half_height else i*tau/segments
            vertical=sin(a)
            points.append((x+offset,y+radius*cos(a),z+radius*vertical+(half_height if vertical>0 else -half_height)))
    faces=[]
    for row in range(len(profile)-int(caps)):
        nxt=(row+1)%len(profile)
        for i in range(segments):
            j=(i+1)%segments
            faces.append((row*segments+i,row*segments+j,nxt*segments+j,nxt*segments+i))
    if caps:
        faces.extend((tuple(reversed(range(segments))),
                      tuple(range((len(profile)-1)*segments,len(profile)*segments))))
    return v.mesh(name,points,faces,finish,smooth=True)


def grille(v):
    opening=rounded_corners([(1.914,-.418,.790),(1.914,.418,.790),
                             (1.909,.395,.563),(1.909,-.395,.563)], .055)
    rim=[(x+.017*(1-(y/.43)**2),y,z) for x,y,z in opening]
    backing=v.mesh("Grille recessed black plenum",[(x-.014,y,z) for x,y,z in rim],
                   [tuple(range(len(rim)))],"trim")
    backing.modifiers.new("Grille shell", "SOLIDIFY").thickness = .009
    v.tube("Rounded grille outer chrome bead",rim,"chrome",.0055,closed=True)
    for i in range(9):
        z=.578+i*.024
        h=.377+i*.003
        v.tube("Dark horizontal grille blade",[(1.915,-h,z),(1.928,-h*.5,z),
                                             (1.929,h*.5,z),(1.915,h,z)],"grille_slats",.0045,smooth=False)
    for y in (-.28,-.14,0,.14,.28):
        v.tube("Grille recessed vertical carrier",[(1.909,y,.586),(1.914,y,.771)],"steel",.0027,smooth=False)
    v.ring("Circular taxi nose badge bezel", (1.935,0,.698), [(-.005,.028),(.004,.027)],"steel",axis="front",segments=28)
    v.ring("Circular ruby nose badge", (1.939,0,.698), [(-.004,.024),(.005,.023)],"red",axis="front",segments=24)
    v.label("P", (1.946,0,.698),(1,0,0),.028)


def nose_lamps(v, side):
    y,z=side*.529,.758
    rings_x(v,"Painted front fender headlamp hood",1.863,y,z,
            [(-.095,.106),(-.040,.107),(.035,.101),(.034,.092),(-.065,.092)],"paint_top")
    rings_x(v,"Dark headlamp gasket with rollover",1.898,y,z,
            [(-.012,.098),(.016,.097),(.017,.089),(-.010,.091)],"trim")
    rings_x(v,"Narrow chrome headlamp bezel",1.912,y,z,
            [(-.015,.096),(.004,.098),(.016,.092),(.017,.086),(-.006,.087)],"chrome")
    rings_x(v,"Concave aluminum reflector",1.904,y,z,
            [(0,.084),(.012,.084),(.004,.067),(-.004,.040),(-.009,.016),(-.009,.003)],"reflector",caps=True)
    v.ring("Unlit lamp filament cap",(1.911,y,z),[(-.004,.011),(.009,.009)],"steel",axis="front",segments=24)
    rings_x(v,"Clear fluted lens in front of reflector",1.922,y,z,
            [(-.006,.085),(.002,.085),(.008,.069),(.012,.040),(.013,.004)],"lamp_glass",caps=True)
    # The fine ribs change the reflection, revealing the bulb and reflector through the lens.
    for i in range(-8,9):
        dy=i*.0085
        hz=(.078**2-dy**2)**.5
        xmiddle=1.934-abs(dy)*.16
        line=[(1.925,y+dy,z-hz),(xmiddle,y+dy,z-hz*.42),
              (xmiddle,y+dy,z+hz*.42),(1.925,y+dy,z+hz)]
        v.tube("Lens molded vertical prism",line,"glass_rib",.0008,smooth=False)
    # The service photographs show a horizontal oval rather than another circular lamp.
    cy=side*.534
    for name,finish,x,ry,rz in (("Amber lamp black gasket","trim",1.898,.049,.030),
                               ("Amber lamp shallow chrome ring","steel",1.906,.044,.026),
                               ("Oval amber position lens","amber",1.914,.038,.022)):
        panel=[(x,cy+ry*cos(i*tau/36),.551+rz*sin(i*tau/36)) for i in range(36)]
        obj=v.mesh(name,panel,[tuple(range(len(panel)))],finish)
        obj.modifiers.new("Lamp depth", "SOLIDIFY").thickness=.007


def tail_lamps(v,side):
    y=side*.589
    rings_x(v,"Tail lamp rubber capsule gasket",-1.903,y,.692,
            [(.018,.032),(-.006,.038),(-.017,.035)],"trim",half_height=.061,caps=True,segments=28)
    rings_x(v,"Tail lamp aged chrome capsule boundary",-1.921,y,.692,
            [(.007,.034),(-.002,.034),(-.006,.030),(.002,.029)],"steel",half_height=.059,segments=28)
    rings_x(v,"Upper ruby stop and tail lens",-1.926,y,.718,
            [(.002,.027),(-.009,.027),(-.012,.025)],"red",half_height=.031,caps=True,segments=28)
    rings_x(v,"Lower amber tail indicator",-1.927,y,.641,
            [(.002,.027),(-.007,.027),(-.010,.024)],"amber",half_height=.012,caps=True,segments=28)
    v.ring("Period separate rear reflector", (-1.907,y,.539), [(-.011,.026),(.006,.026)],
           "amber",axis="front",segments=24)


def fascia(v):
    v.group="Body"
    grille(v)
    for side in (-1,1):
        nose_lamps(v,side)
        tail_lamps(v,side)


def glass_x(y,z):
    """Project onto the same crowned windshield profile used for the body mesh."""
    low,high=0.,1.
    for _ in range(20):
        t=(low+high)*.5
        width=.653-.098*t
        projected=.875+.486*t+(.032+.029*t)*(1-(y/width)**2)
        if projected<z:
            low=t
        else:
            high=t
    return .681-.271*t-.043*(y/width)**2


WIPERS={"L":(.671,-.323,.932),"R":(.673,.241,.939)}
SWEEP_AXIS=Vector((.884,0,.467)).normalized()


def glass_point(y,z,offset):
    return glass_x(y,z)+offset,y,z


def blade_span(code):
    _,y,z=WIPERS[code]
    return [glass_point(y+dy,z+.033+dy*.132,.005) for dy in (.043,.173,.306)]


def blade_pivots():
    return {"WiperBlade_"+code:(blade_span(code)[1],"Wiper_"+code) for code in WIPERS}


def wiper_hardware(v):
    for code,pivot in WIPERS.items():
        x,y,z=pivot
        near,center,far=blade_span(code)
        v.group="Body"
        v.tube("Wiper cowl spindle and bearing",[(x-.020,y,z-.009),(x+.007,y,z+.003)],
               "steel",.011,smooth=False)
        v.group="Wiper_"+code
        v.tube("Spring arm to blade yoke", [pivot,(x-.004,y+.075,z+.017),
                                            (center[0]+.007,center[1],center[2])],"steel",.0043,smooth=False)
        v.group="WiperBlade_"+code
        carrier=[(px+.004,py,pz+.001) for px,py,pz in (near,center,far)]
        v.tube("Hinged articulated blade carrier",carrier,"grille_slats",.0045,smooth=False)
        v.tube("Rubber blade glass edge",[near,center,far],"trim",.0025,smooth=False)
        v.box("Blade central spring yoke",(center[0]+.005,center[1],center[2]),
              (.022,.022,.016),"steel",.004)


def ease(value):
    return value*value*(3-2*value)


def wiper_motion(rig,move):
    keys=((1,0),(8,0),(21,-58),(37,0),(52,-58),(68,0),(76,0))
    for frame in range(1,77):
        first,last=next((a,b) for a,b in zip(keys,keys[1:]) if a[0]<=frame<=b[0])
        blend=ease((frame-first[0])/(last[0]-first[0]))
        angle=first[1]+(last[1]-first[1])*blend
        for code,pivot in WIPERS.items():
            sweep=angle*(1.0 if code=="L" else .94)
            move(rig.pose.bones["Wiper_"+code],frame,axis=SWEEP_AXIS,angle=sweep)
            rot=rig.pose.bones["Wiper_"+code].rotation_quaternion.copy()
            span=list(map(point,blade_span(code)))
            hinge=point(pivot)
            nominal=[hinge+rot@(p-hinge) for p in span]
            fitted=[point(glass_point(-p.y,p.z,.005)) for p in nominal]
            target=fitted[2]-fitted[0]
            tangent=nominal[2]-nominal[0]
            correction=tangent.rotation_difference(target)
            blade=rig.pose.bones["WiperBlade_"+code]
            revised=rot.inverted()@correction@rot
            if revised.dot(blade.rotation_quaternion)<0:
                revised.negate()
            blade.rotation_quaternion=revised
            blade.location=rot.inverted()@(fitted[1]-nominal[1])
            blade.keyframe_insert("rotation_quaternion",frame=frame,group=blade.name)
            blade.keyframe_insert("location",frame=frame,group=blade.name)
    return keys[-1][0]
