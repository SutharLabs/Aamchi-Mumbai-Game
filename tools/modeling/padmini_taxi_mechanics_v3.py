"""Premier Padmini service geometry in vehicle-space metres (+Y is right).

Layout references are the PAL instruction book, period Fiat 1100D underside
diagram and factory data, and contemporary Padmini engine-bay photographs.
Joint and component coordinates fit the existing mesh rather than attempting
to reproduce manufacturing dimensions from unscaled reference photographs.
"""

from math import atan2, cos, degrees, hypot, radians, sin, tau

import bpy

from padmini_taxi_body import AXLE, RADIUS, TRACK
from mumbai_street_vehicles import curve


HOOD_HINGE = (.717, 0, .895)
BOOT_HINGE = (-.998, 0, .903)
HOOD_OPEN = -56
HOOD_PROP_BASE = (1.23, -.477, .764)
HOOD_PROP_SOCKET = (1.311, -.477, .874)
BOOT_STAY_BASE = (-1.630, .472, .591)
BOOT_STAY_SOCKET = (-1.295, .472, .863)
BOOT_SLEEVE_LENGTH = .344
BOOT_ROD_LENGTH = .395
SUPPORTS = {
    "HoodProp": (HOOD_PROP_BASE, "Body"),
    "BootStaySleeve": (BOOT_STAY_BASE, "Body"),
    "BootStayRod": (BOOT_STAY_SOCKET, "Body"),
}


def lid_point(point, hinge, angle):
    """A lid attachment point after rotation about Blender's Y axis."""
    x, y, z = point
    px, _, pz = hinge
    theta = radians(angle)
    return (px + (x-px)*cos(theta) + (z-pz)*sin(theta), y,
            pz - (x-px)*sin(theta) + (z-pz)*cos(theta))


def direction(start, end):
    return degrees(atan2(start[2] - end[2], end[0] - start[0]))


def point_along(start, end, distance):
    length = hypot(end[0] - start[0], end[2] - start[2])
    return tuple(a + (b-a)*(distance/length) for a, b in zip(start, end))


def closure_support_poses(hood_angle, boot_angle, *, prop_fraction=None):
    """Return support poses given lid angles and an optional linear prop phase."""
    engaged_tip = lid_point(HOOD_PROP_SOCKET, HOOD_HINGE, HOOD_OPEN)
    engaged_direction = direction(HOOD_PROP_BASE, engaged_tip)
    if prop_fraction is None:
        prop_fraction = (hood_angle/HOOD_OPEN - .77) / .23
    blend = min(1.0, max(0.0, prop_fraction))
    deployment = blend*blend*(3-2*blend)
    moving_top = lid_point(BOOT_STAY_SOCKET, BOOT_HINGE, boot_angle)
    rest = direction(BOOT_STAY_BASE, BOOT_STAY_SOCKET)
    swing = direction(BOOT_STAY_BASE, moving_top) - rest
    displacement = (moving_top[0] - BOOT_STAY_SOCKET[0], 0,
                    moving_top[2] - BOOT_STAY_SOCKET[2])
    return {
        "HoodProp": ((0, 0, 0), deployment*engaged_direction),
        "BootStaySleeve": ((0, 0, 0), swing),
        "BootStayRod": (displacement, swing),
    }


def closure_hardware(v):
    """Fixed hinges, locating pads and two supported closures for the Access clip."""
    v.group = "Body"
    for side in (-1, 1):
        y = side*.449
        v.box("Bonnet hinge body bracket", (.728, y, .851), (.102, .048, .044), "paint_top", .008)
        v.tube("Bonnet hinge steel pin", [(.716, y-.025, .895), (.716, y+.025, .895)], "steel", .007)
        v.box("Rear hinge body bracket", (-1.002, y, .847), (.083, .043, .050), "paint_top", .007)
        v.tube("Boot hinge steel pin", [(-.998, y-.024, .903), (-.998, y+.024, .903)], "steel", .006)
        v.box("Bonnet rubber height stop", (1.773, side*.492, .800), (.048, .031, .025), "trim", .006)
    v.box("Bonnet prop lower pivot clevis", HOOD_PROP_BASE, (.040, .033, .036), "steel", .005)
    v.box("Boot spring-stay lower clevis", BOOT_STAY_BASE, (.050, .036, .036), "steel", .005)
    v.box("Bonnet latch base", (1.815, 0, .792), (.085, .130, .016), "steel", .005)
    v.tube("Bonnet secondary latch hoop", [(1.795,-.036,.796),(1.795,-.034,.822),
                                           (1.795,.034,.822),(1.795,.036,.796)], "steel", .005)
    v.box("Boot floor striker bracket", (-1.844, 0, .527), (.060, .104, .039), "steel", .008)
    v.tube("Boot floor striker pin", [(-1.856,-.030,.542),(-1.856,-.026,.564),
                                      (-1.856,.026,.564),(-1.856,.030,.542)], "steel", .005)

    v.group = "Hood"
    for side in (-1, 1):
        y = side*.448
        v.tube("Bonnet hinge moving strap", [(.716,y,.895),(.773,y,.899),(.850,y,.889)], "paint_top", .013)
        v.tube("Pressed bonnet support rib", [(.789,side*.370,.877),(1.030,side*.350,.890),
                                             (1.405,side*.310,.872),(1.742,side*.260,.824)], "paint_top", .009)
    v.box("Bonnet prop socket plate", HOOD_PROP_SOCKET, (.055,.045,.015), "steel", .004)
    v.tube("Bonnet safety hook", [(1.795,0,.842),(1.792,0,.820),(1.806,0,.811),(1.822,0,.822)],
           "steel", .007)

    v.group = "Boot"
    for side in (-1, 1):
        y = side*.449
        v.tube("Boot hinge moving strap", [(-.998,y,.903),(-1.064,y,.880),(-1.138,y,.874)], "paint_top", .012)
        v.tube("Pressed boot lid reinforcement", [(-1.095,side*.345,.893),(-1.392,side*.360,.873),
                                                   (-1.756,side*.331,.825),(-1.849,side*.319,.791)], "paint_top", .008)
    v.box("Boot spring-stay upper clevis", BOOT_STAY_SOCKET, (.054, .036, .026), "steel", .004)
    v.box("Trunk lock keeper", (-1.899,0,.625), (.036,.104,.049), "steel", .007)
    v.tube("Trunk floor-striker latch", [(-1.889,0,.625),(-1.876,0,.582),(-1.850,0,.565)], "steel", .007)

    v.group = "HoodProp"
    full_tip = lid_point(HOOD_PROP_SOCKET, HOOD_HINGE, HOOD_OPEN)
    base_x, base_y, base_z = HOOD_PROP_BASE
    length = hypot(full_tip[0]-base_x, full_tip[2]-base_z)
    v.tube("Fold-away bonnet prop", [HOOD_PROP_BASE,(base_x+length,base_y,base_z)], "steel", .006)

    v.group = "BootStaySleeve"
    sleeve_end = point_along(BOOT_STAY_BASE, BOOT_STAY_SOCKET, BOOT_SLEEVE_LENGTH)
    v.tube("Boot spring strut steel sleeve", [BOOT_STAY_BASE,sleeve_end], "trim", .013)
    v.tube("Boot spring strut sleeve ferrule", [point_along(BOOT_STAY_BASE, sleeve_end, BOOT_SLEEVE_LENGTH-.024),
                                                sleeve_end], "steel", .014)
    v.group = "BootStayRod"
    rod_end = point_along(BOOT_STAY_SOCKET, BOOT_STAY_BASE, BOOT_ROD_LENGTH)
    v.tube("Boot spring strut sliding rod", [BOOT_STAY_SOCKET,rod_end], "chrome", .007)
    v.group = "Body"


def cylinder_z(v, name, center, profile, material, sides=24):
    x, y, z = center
    vertices = [(x+radius*cos(tau*i/sides),y+radius*sin(tau*i/sides),z+height)
                for height, radius in profile for i in range(sides)]
    faces = [tuple(reversed(range(sides)))]
    for row in range(len(profile)-1):
        for i in range(sides):
            a, b = row*sides+i, row*sides+(i+1)%sides
            faces.append((a,b,b+sides,a+sides))
    faces.append(tuple(range((len(profile)-1)*sides, len(profile)*sides)))
    return v.mesh(name, vertices, faces, material, smooth=True)


def engine_bay(v):
    v.box("Engine rear bulkhead and pedal-box firewall", (.694,0,.609), (.041,1.079,.466), "paint_top", .018)
    v.box("Lower front engine cradle", (1.28,0,.308), (.774,.613,.067), "trim", .018)
    for side in (-1,1):
        v.box("Pressed engine-bay inner wing", (1.192,side*.468,.574), (.882,.045,.370), "paint_top", .017)
        v.box("Inner wing top return", (1.214,side*.463,.757), (.84,.052,.020), "paint_top", .009)
        v.box("Rubber inline-four mounting insulator", (1.105,side*.215,.377), (.117,.134,.070), "trim", .015)

    v.box("Pressed inline-four oil sump", (1.099,0,.342), (.504,.264,.118), "paint_top", .029)
    v.box("Cast iron inline-four cylinder block", (1.105,0,.494), (.529,.294,.221), "trim", .032)
    v.box("Aluminum cylinder-head casting", (1.096,0,.612), (.527,.306,.084), "steel", .019)
    v.box("Cylinder-head gasket seam", (1.096,0,.573), (.526,.306,.009), "trim", .003)
    v.box("Pressed steel rocker cover", (1.097,0,.671), (.472,.211,.075), "paint_top", .027)
    for y in (-.061,0,.061):
        v.tube("Stamped rocker-cover reinforcing rib", [(.896,y,.699),(1.305,y,.699)], "paint_top", .004)
    cylinder_z(v,"Engine oil filler cap", (1.252,.035,.712), [(0,.026),(.018,.027),(.022,.021)], "trim", 20)
    for i in range(4):
        x = .908 + i*.103
        v.box("Cast cylinder and core plug flat", (x,.151,.508), (.059,.030,.090), "steel", .010)
        v.tube("Exhaust manifold runner", [(x,-.155,.594),(x,-.213,.557),
                                          (x-.035,-.245,.486)], "steel", .018)
        v.tube("Spark plug porcelain", [(x,.153,.626),(x,.181,.635)], "steel", .009)
        v.tube("Distributor HT lead", [(1.251,.219,.646),(1.209,.243,.690),
                                      (x,.217,.680),(x,.181,.638)], "trim", .0044)
    v.tube("Cast exhaust manifold collector", [(.863,-.240,.486),(1.14,-.244,.486),(1.234,-.260,.439)],
           "steel", .027)
    cylinder_z(v,"Ignition distributor and cap", (1.255,.220,.593), [(0,.028),(.048,.031),(.058,.024)], "plastic", 16)
    v.box("Carburetor metering body", (1.030,.221,.647), (.108,.125,.090), "steel", .012)
    cylinder_z(v,"Round pressed air cleaner bowl", (1.039,.215,.730),
               [(0,.083),(.011,.116),(.050,.123),(.071,.118),(.078,.103)], "paint_top", 36)
    cylinder_z(v,"Air cleaner wing fastener", (1.039,.215,.808), [(0,.009),(.009,.010)], "steel", 12)
    v.tube("Air cleaner inlet snorkel", [(1.128,.262,.768),(1.217,.306,.766),(1.282,.300,.749)], "paint_top", .023)
    v.tube("Carburetor throttle return linkage", [(1.059,.26,.651),(1.128,.277,.677),
                                                  (1.171,.288,.662)], "steel", .004)

    v.box("Radiator mounting cradle", (1.644,0,.589), (.082,.597,.354), "paint_top", .012)
    v.box("Radiator heat-exchange core", (1.610,0,.578), (.042,.488,.284), "trim", .004)
    for i in range(15):
        y = -.220 + i*.0315
        v.tube("Radiator vertical fin return", [(1.585,y,.449),(1.585,y,.710)], "steel", .0025, smooth=False)
    v.box("Radiator header tank", (1.634,0,.759), (.105,.573,.051), "paint_top", .016)
    cylinder_z(v,"Radiator pressure-cap neck", (1.631,-.123,.783), [(0,.016),(.014,.022),(.024,.024)], "steel", 20)
    v.tube("Upper molded radiator hose", curve([(1.601,-.050,.760),(1.474,-.050,.766),
                                                (1.386,-.037,.701),(1.332,-.031,.682)], 2, closed=False), "trim", .022)
    v.tube("Lower molded radiator hose", [(1.621,-.193,.444),(1.526,-.211,.424),
                                          (1.413,-.213,.478),(1.358,-.142,.493)], "trim", .022)
    v.ring("Crankshaft V-belt pulley", (1.408,0,.481), [(-.019,.067),(.012,.067),(.020,.060)], "steel",
           axis="front",segments=24)
    v.ring("Coolant pump and fan hub", (1.439,0,.602), [(-.030,.045),(.020,.046),(.033,.030)], "steel",
           axis="front",segments=20)
    for i in range(4):
        a = tau*i/4
        vertices = [(1.467,.022*cos(a),.602+.022*sin(a)),(1.473,.123*cos(a+.16),.602+.123*sin(a+.16)),
                    (1.460,.122*cos(a+.44),.602+.122*sin(a+.44)),(1.456,.036*cos(a+.54),.602+.036*sin(a+.54))]
        blade = v.mesh("Stamped cooling fan blade", vertices, [(0,1,2,3)], "paint_top")
        blade.modifiers.new("Fan blade pressed sheet", "SOLIDIFY").thickness = .004
    v.ring("Period dynamo housing", (1.314,.243,.496), [(-.100,.055),(-.074,.061),(.074,.061),(.098,.050)],
           "steel", axis="front", segments=24)
    v.ring("Dynamo V-belt pulley", (1.427,.243,.496), [(-.013,.043),(.024,.042)],
           "steel", axis="front", segments=20)
    belt = [(1.436,y,z) for y,z in ((-.061,.486),(-.044,.629),(.017,.646),(.261,.539),
                                   (.285,.498),(.259,.458),(-.020,.418),(-.049,.438))]
    v.tube("Dynamo and coolant drive belt", curve(belt, 2), "trim", .007, closed=True)
    v.box("Twelve-volt battery tray", (1.375,-.371,.539), (.225,.175,.034), "paint_top", .008)
    v.box("Twelve-volt battery case", (1.369,-.370,.621), (.208,.153,.156), "plastic", .011)
    v.box("Battery metal retaining strap", (1.369,-.370,.705), (.224,.025,.015), "steel", .003)
    for y in (-.421,-.322):
        x = 1.416 if y < -.4 else 1.317
        cylinder_z(v,"Battery terminal post", (x,y,.701), [(0,.011),(.015,.009)], "steel", 12)
    v.tube("Battery starter cable", [(1.416,-.421,.718),(1.387,-.426,.741),
                                     (1.260,-.374,.625),(1.039,-.196,.430)], "red", .005)
    v.tube("Battery earth strap", [(1.317,-.322,.717),(1.296,-.375,.729),(1.238,-.453,.632)], "trim", .006)
    v.ring("Starter motor body", (.865,-.170,.424), [(-.088,.047),(.058,.045)], "steel", axis="front", segments=18)
    v.box("Firewall brake-fluid reservoir cap", (.735,.359,.773), (.072,.054,.014), "trim", .005)
    v.box("Firewall brake-fluid reservoir body", (.735,.359,.733), (.056,.051,.073), "steel", .010)
    v.tube("Firewall brake line", [(.721,.337,.680),(.766,.275,.601),(.906,.296,.466)], "steel", .004)

    # Period CNG-taxi photos establish an added regulator and carburetor feed.
    # The as-modeled routing is visual shorthand fitted around the service bay.
    v.box("CNG regulator firewall mounting plate", (.724,-.355,.721), (.031,.124,.135), "steel", .007)
    v.ring("Retrofitted CNG regulator body", (.755,-.355,.720), [(-.018,.057),(.029,.058),(.045,.049)],
           "steel", axis="front", segments=23)
    v.ring("CNG regulator central cap", (.810,-.355,.720), [(-.011,.024),(.010,.024)],
           "trim", axis="front", segments=18)
    v.tube("CNG carburetor feeder hose", curve([(.811,-.333,.740),(.779,-.211,.759),(.769,.023,.769),
                                               (.846,.161,.758),(.918,.223,.685),(.978,.225,.679)],
                                              2, closed=False), "trim", .009)


def underfloor_tunnel(v):
    """Replace the source cabin's solid floor plugs with an open-bottom tunnel."""
    names = {"Pressed passenger floor", "Propeller shaft transmission tunnel"}
    cabin_blocks = [part for part in v.parts if part.name in names]
    if not cabin_blocks:
        return
    for part in cabin_blocks:
        v.parts.remove(part)
        bpy.data.objects.remove(part, do_unlink=True)
    for side in (-1, 1):
        v.box("Pressed passenger floor half", (-.133,side*.390,.246), (1.88,.545,.060), "floor", .013)
    section = [(-.124,.237),(-.116,.305),(-.082,.360),(.082,.360),(.116,.305),(.124,.237),
               (.104,.237),(.096,.298),(.070,.343),(-.070,.343),(-.096,.298),(-.104,.237)]
    vertices = [(x,y,z) for x in (-1.073,.671) for y,z in section]
    count = len(section)
    faces = [tuple(reversed(range(count))),tuple(range(count,2*count))]
    for a in range(count):
        b = (a+1)%count
        faces.append((a,b,b+count,a+count))
    v.mesh("Hollow pressed driveline tunnel", vertices, faces, "floor", bevel=.004)


def leaf_pack(v, side):
    y = side*.381
    for i in range(5):
        reach = .536 - i*.076
        rows = []
        for j in range(11):
            t = (j-5)/5
            x = -AXLE + t*reach
            z = .247 - i*.010 + .067*(t*reach/.536)**2
            rows.extend([(x,y-.022,z),(x,y+.022,z),(x,y+.022,z-.008),(x,y-.022,z-.008)])
        faces = [tuple(reversed(range(4)))]
        for j in range(10):
            for k in range(4):
                a,b = 4*j+k, 4*j+(k+1)%4
                faces.append((a,b,b+4,a+4))
        faces.append(tuple(range(40,44)))
        v.mesh("Rear spring laminated steel leaf", rows, faces, "trim" if i%2 else "steel")
    for offset in (-.532,.532):
        x = -AXLE + offset
        v.tube("Leaf spring eye pin", [(x,y-.034,.314),(x,y+.034,.314)], "steel", .016)
        v.box("Leaf spring chassis shackle", (x,y,.338), (.055,.078,.065), "paint_top", .012)
    for dy in (-.025,.025):
        v.tube("Live axle spring U-bolt", [(-1.208,y+dy,.198),(-1.208,y+dy,.311),
                                          (-1.189,y+dy,.335),(-1.151,y+dy,.335),
                                          (-1.132,y+dy,.311),(-1.132,y+dy,.198)], "steel", .0038)


def suspension_and_transmission(v):
    v.box("Front suspension fixed crossmember", (1.151,0,.332), (.188,.801,.080), "paint_top", .032)
    v.box("Transmission support crossmember", (.497,0,.242), (.115,.809,.052), "paint_top", .018)
    for side in (-1, 1):
        v.box("Boxed underfloor sill rail",(-.159,side*.547,.208),(1.988,.071,.060),"paint_top",.013)
        for x in (-.535,.400):
            v.box("Pressed rocker jack socket", (x,side*.621,.217),(.098,.051,.043), "steel", .011)
        for level, in_y, out_z in ((.259,.327,.248),(.456,.379,.393)):
            target = (AXLE, side*.493, out_z)
            v.tube("Front swinging wishbone pressed arm", [(AXLE-.116,side*in_y,level),target,
                                                            (AXLE+.116,side*in_y,level)], "steel", .015)
            v.tube("Front wishbone inboard bush housing", [(AXLE-.117,side*in_y,level),
                                                          (AXLE+.117,side*in_y,level)], "trim", .020)
        v.tube("Front steering track rod", [(1.034,side*.061,.296),(1.027,side*.350,.299),
                                          (1.069,side*.485,.305)], "steel", .012)
        coil = [(AXLE + .042*cos(i*tau/10), side*.425 + .042*sin(i*tau/10), .272 + .230*i/70)
                for i in range(71)]
        v.tube("Independent front coil spring", coil, "steel", .008, smooth=False)
        v.tube("Front telescopic damper sleeve", [(AXLE,side*.425,.300),(AXLE,side*.425,.429)], "trim", .016)
        v.tube("Front telescopic damper rod", [(AXLE,side*.425,.428),(AXLE,side*.425,.501)], "chrome", .008)
        leaf_pack(v, side)
        v.tube("Rear telescopic damper body", [(-1.173,side*.361,.252),(-1.284,side*.395,.320)], "trim", .017)
        v.tube("Rear telescopic damper rod", [(-1.284,side*.395,.320),(-1.386,side*.426,.381)], "steel", .009)

    v.box("Steering box on right chassis rail", (.856,.351,.422), (.114,.107,.109), "steel", .018)
    v.tube("Steering box relay link", [(.888,.344,.390),(.971,.320,.325),(1.033,.259,.295)], "steel", .013)
    v.ring("Clutch bellhousing", (.757,0,.372), [(-.120,.077),(-.049,.127),(.075,.139)],
           "steel", axis="front", segments=24)
    v.ring("Ribbed gearbox tail casing", (.496,0,.279), [(-.235,.033),(-.119,.073),(.134,.084)],
           "steel", axis="front", segments=20)
    v.tube("Tubular longitudinal propeller shaft", [(.263,0,.244),(-.964,0,.284)], "steel", .024)
    v.ring("Rear cardan joint behind propeller shaft", (-.951,0,.278), [(-.042,.046),(.022,.039)],
           "trim", axis="front", segments=16)
    v.tube("Exhaust downpipe and tailpipe", [(1.237,-.258,.439),(1.106,-.275,.351),(.606,-.261,.185),
                                            (-.855,-.315,.170),(-1.227,-.337,.209),
                                            (-1.596,-.407,.204),(-1.918,-.423,.243)], "steel", .017)
    v.box("Stamped rear exhaust silencer", (-1.393,-.371,.206), (.408,.172,.106), "steel", .038)
    v.ring("Open cut tailpipe surround", (-1.914,-.423,.243), [(-.012,.019),(.016,.020)], "steel",
           axis="front", segments=16)
    v.ring("Dark exhaust outlet bore", (-1.930,-.423,.243), [(-.009,.013),(.004,.014)], "trim",
           axis="front", segments=16)

    v.group = "RearAxle"
    v.tube("Pressed live rear axle beam", [(-AXLE,-.539,RADIUS),(-AXLE,.539,RADIUS)], "paint_top", .031)
    v.ring("Rear differential stamped housing", (-AXLE,0,RADIUS),
           [(-.092,.074),(-.047,.105),(.033,.115),(.100,.081),(.162,.048)], "trim",
           axis="front", segments=24)
    v.ring("Rear differential pinion input collar", (-.998,0,RADIUS), [(-.032,.043),(.015,.040)], "steel",
           axis="front",segments=18)
    for side in (-1,1):
        y = side*(TRACK["R"]-.074)
        v.ring("Rear brake drum and backing plate", (-AXLE,y,RADIUS), [(-.032,.127),(.027,.127)], "trim", segments=28)

    for side, code in ((-1,"L"),(1,"R")):
        v.group = "Steer_F"+code
        y = side*(TRACK["F"]-.075)
        v.ring("Front hydraulic brake drum and backing plate", (AXLE,y,RADIUS),
               [(-.027,.128),(.030,.128)], "trim", segments=28)
        v.tube("Independent steering knuckle", [(AXLE,side*.493,.247),
                                                (AXLE,side*.502,.324),(AXLE,side*.494,.398)], "steel", .018)
    v.group = "Body"


def luggage_compartment(v):
    v.box("Rear underfloor petrol tank", (-1.577,.012,.319), (.462,.658,.132), "paint_top", .034)
    for y in (-.227,.227):
        v.tube("Petrol-tank retaining strap", [(-1.357,y,.364),(-1.350,y,.276),(-1.379,y,.249),
                                              (-1.787,y,.249),(-1.816,y,.287),(-1.815,y,.363)], "steel", .0075)
    v.box("Pressed boot spare-wheel well", (-1.504,0,.416), (.715,.941,.059), "paint_top", .025)
    # PAL's under-mat spare compartment is shown with the mat rolled back.
    cylinder_z(v,"Horizontal spare tire under boot mat",(-1.533,-.025,.447),
               [(-.008,.234),(.017,.276),(.065,.285),(.104,.267),(.115,.223)],"tire",36)
    cylinder_z(v,"Spare pressed steel wheel disc",(-1.533,-.025,.542),
               [(0,.186),(.018,.188),(.025,.159),(.031,.121)],"steel",32)
    cylinder_z(v,"Spare wheel retaining screw",(-1.533,-.025,.572),
               [(0,.020),(.013,.021),(.016,.016)],"trim",16)
    v.tube("Rolled carpet exposing spare well", [(-1.182,-.382,.538),(-1.182,.340,.538)], "floor", .040)
    v.box("Roadside tools strapped to right boot floor", (-1.56,.389,.467), (.230,.141,.066), "floor", .019)
    v.tube("Factory jack and tools retaining strap", [(-1.612,.310,.446),(-1.612,.320,.499),
                                                      (-1.612,.453,.499),(-1.612,.461,.447)], "steel", .005)

    # A transverse cylinder is one documented Mumbai taxi packaging pattern.
    x, z = -1.193, .713
    v.ring("Retrofit CNG storage cylinder", (x,0,z), [(-.371,.023),(-.354,.067),(-.326,.101),(-.288,.122),
                                                     (.288,.122),(.326,.101),(.354,.067),(.371,.023)],
           "steel", segments=40)
    v.ring("Shielded CNG cylinder valve end", (x,-.378,z), [(-.025,.028),(.014,.028)], "trim", segments=18)
    for y in (-.231,.231):
        v.box("CNG cylinder saddle mount", (x,y,.555), (.244,.066,.074), "paint_top", .008)
        strap = [(x+.127*cos(i*tau/32), y, z+.127*sin(i*tau/32)) for i in range(32)]
        v.tube("CNG cylinder retaining strap", strap, "trim", .011, closed=True, smooth=False)
        v.box("CNG saddle retaining tab", (x+.098,y,.591), (.050,.052,.025), "steel", .006)


def running_gear(v):
    """Build the parts inherited by the sprung body, rear axle, and knuckles."""
    v.group = "Body"
    underfloor_tunnel(v)
    engine_bay(v)
    suspension_and_transmission(v)
    luggage_compartment(v)
