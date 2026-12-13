"""Original Premier Padmini body sections and cabin in vehicle-space metres."""

from math import cos, dist, pi, sin, sqrt, tau

from mumbai_street_vehicles import curve, grid, station_at


AXLE = 1.17
RADIUS = .296
TRACK = {"F": .616, "R": .6075}
ARCH = .335
STATIONS = [
    (-1.92, .617, .345, .772), (-1.82, .668, .302, .816),
    (-1.64, .701, .275, .839), (-1.35, .722, .245, .861),
    (-1.12, .726, .229, .867), (-.82, .730, .225, .874),
    (-.22, .730, .224, .876), (.37, .726, .225, .878),
    (.72, .722, .230, .868), (1.11, .723, .238, .861),
    (1.47, .719, .248, .842), (1.71, .695, .270, .819),
    (1.83, .661, .317, .801), (1.91, .622, .342, .773),
]


def cross_section(x):
    width, low, high = station_at(STATIONS, x)
    distance = min(abs(x - AXLE), abs(x + AXLE))
    if distance <= ARCH + 1e-7:
        low = max(low, RADIUS + sqrt(max(0, ARCH**2 - distance**2)))
    return width, low, high


def skin(v, name, rows, mat, depth, *, reverse=False):
    panel = grid(v, name, rows, mat, reverse=reverse)
    sheet = panel.modifiers.new("Pressed sheet return", "SOLIDIFY")
    sheet.thickness = depth
    sheet.offset = -1
    return panel


def side_panel(v, name, side, start, end, moving=False):
    samples = {start + (end - start) * i / 24 for i in range(25)}
    samples.update(s[0] for s in STATIONS if start < s[0] < end)
    for axle in (-AXLE, AXLE):
        samples.update(x for i in range(35)
                       if start < (x := axle + ARCH * cos(pi * i / 34)) < end)
    rows = []
    edge = []
    margin = .012 if moving else 0
    for x in sorted(samples):
        width, low, high = cross_section(x)
        if moving:
            corner = max(0, 1 - min(x - start, end - x) / .046)
            low += .009 + .023 * corner**2
        row = [(x, side * (width - inset), (low + margin) * (1 - f) + high * f)
               for f, inset in ((0, .027), (.07, .014), (.22, .002), (.46, 0),
                                (.70, .003), (.88, .010), (1, .023))]
        rows.append(row)
        edge.append(row[0])
    skin(v, name, rows, "paint", .012, reverse=side > 0)
    for axle in (-AXLE, AXLE):
        berm = [p for p in edge if abs(p[0] - axle) <= ARCH + 1e-6]
        if len(berm) > 1:
            v.tube("Rolled wheel-arch flange", berm, "paint", .0065, smooth=False)
            skin(v, "Dark inner arch return", [[p, (p[0], side * (.530 if moving else .542), p[2] - .013)]
                                              for p in berm], "trim", .008, reverse=side < 0)


def crown(v, name, stations, mat, *, lower=.009):
    rows = [[(x, width * t, z + rise * (1 - t*t)) for t in
             (-1, -.975, -.93, -.85, -.72, -.52, -.28, 0, .28, .52, .72, .85, .93, .975, 1)]
            for x, width, z, rise in stations]
    return skin(v, name, rows, mat, lower)


def rounded_box(v, name, center, dims, mat, radius=.01, **kwargs):
    return v.box(name, center, dims, mat, radius, **kwargs)


def rounded_corners(corners, setback, segments=4):
    """Cut a short radius at each corner without shrinking the straight rails."""
    outline=[]
    for i,corner in enumerate(corners):
        previous=corners[i-1]
        following=corners[(i+1)%len(corners)]
        incoming=min(.45,setback/dist(previous,corner))
        outgoing=min(.45,setback/dist(following,corner))
        a=[p+incoming*(p0-p) for p,p0 in zip(corner,previous)]
        b=[p+outgoing*(p1-p) for p,p1 in zip(corner,following)]
        for j in range(segments+1):
            t=j/segments
            outline.append(tuple((1-t)**2*p + 2*t*(1-t)*q + t*t*r for p,q,r in zip(a,corner,b)))
    return outline


def glazing(v, name, corners, side):
    outline = rounded_corners(corners, .036)
    pane = v.mesh(name, outline, [tuple(range(len(outline)))[::side]], "glass")
    v.tube(name + " rubber channel", outline, "glass_edge", .0065, closed=True, smooth=False)
    return pane, outline


def wrap_glass_rows(front):
    bottom, top = ((.681, .653, .875, .032), (.410, .555, 1.361, .061)) if front else (
        (-.990, .653, .870, .030), (-.755, .548, 1.351, .061))
    sign = 1 if front else -1
    rows = []
    for n in range(11):
        t = n / 10
        x, width, z, rise = [a + (b - a) * t for a, b in zip(bottom, top)]
        rows.append([(x - sign * .043 * u*u, width * u, z + rise * (1 - u*u))
                     for u in (-1, -.975, -.9, -.76, -.56, -.3, 0, .3, .56, .76, .9, .975, 1)])
    return rows


def wrap_glass(v, front):
    sign = 1 if front else -1
    rows = wrap_glass_rows(front)
    name = "Windshield" if front else "Rear wraparound glass"
    grid(v, name, rows, "glass", reverse=front)
    outline = (rows[0] + [row[-1] for row in rows[1:]] + rows[-1][-2::-1]
               + [row[0] for row in rows[-2:0:-1]])
    v.tube(name + " moulded seal", outline, "glass_edge", .010, closed=True, smooth=False)
    v.tube(name + " polished insert", [(x + sign * .006, y, z + .001) for x, y, z in outline],
           "chrome", .0032, closed=True, smooth=False)


def door(v, code, side, front, *, revised=False, separate_front_sash=False):
    v.group = "Door_" + code
    start, end = (-.155, .659) if front else (-.952, -.165)
    side_panel(v, "Shaped outer door pressing", side, start, end, moving=True)
    # The inner card tapers with the shell and leaves the fixed sill exposed.
    if front:
        card = curve([(.625, side*.676, .851), (.620, side*.681, .282),
                      (-.134, side*.686, .276), (-.134, side*.685, .851)], 2)
        heel = (.581, side*.683, .889) if separate_front_sash else (.628, side*.689, .889)
        shoulder = (.322, side*.563, 1.349) if separate_front_sash else (.367, side*.561, 1.349)
        corners = [heel, (-.136, side*.697, .892), (-.136, side*.563, 1.351), shoulder]
    else:
        card = curve([(-.183, side*.687, .849), (-.183, side*.683, .284),
                      (-.826, side*.679, .283), (-.920, side*.675, .570),
                      (-.923, side*.678, .849)], 2)
        pane_bottom = -.873 if revised else -.903
        pane_top = -.725 if revised else -.754
        corners = [(-.185, side*.695, .890), (pane_bottom, side*.685, .886),
                   (pane_top, side*.558, 1.343), (-.185, side*.564, 1.351)]
    obj = v.mesh("Naugahyde door card", card, [tuple(range(len(card)))[::-side]], "cloth")
    solid = obj.modifiers.new("Door card thickness", "SOLIDIFY")
    solid.thickness = .013
    v.tube("Door card bead", card, "trim", .006, closed=True, smooth=False)
    _, glass_outline = glazing(v, "Door drop glass", corners, side)
    v.tube("Painted window frame", [(x, y, z + .003) for x, y, z in glass_outline],
           "paint", .0095, closed=True, smooth=False)
    partial_trim = front and separate_front_sash
    # Each corner uses five samples. Leave the leading rake in black on the front door.
    brightwork = glass_outline[4:16] if partial_trim else glass_outline
    v.tube("Window outside trim", [(x, y + side*.011, z) for x, y, z in brightwork],
           "chrome", .0027 if partial_trim else .0036, closed=not partial_trim, smooth=False)
    if front:
        vent = [(.447, side*.688, .895), (.285, side*.563, 1.352)]
        v.tube("Quarterlight vent divider", vent, "trim", .009)
        if not separate_front_sash:
            v.tube("Quarterlight chrome center", [(x, y+side*.008, z) for x,y,z in vent], "chrome", .0035)
    v.tube("Waistline door brightwork", [(x, side*(cross_section(x)[0]+.001), .798)
                                       for x in (start+.010, (start+end)/2, end-.010)], "chrome", .0038)
    x = start + .134
    width = cross_section(x)[0]
    rounded_box(v, "Outer handle recessed gasket", (x, side*(width+.005), .835),
                (.122, .013, .026), "trim", .005)
    v.tube("Pull lever handle", [(x-.054, side*(width+.011), .836), (x-.035, side*(width+.023), .839),
                                (x+.033, side*(width+.022), .839), (x+.052, side*(width+.010), .835)],
           "chrome", .0085)
    if front and (not revised or side > 0):
        v.ring("Key cylinder", (x-.061, side*(width+.005), .808), [(-.003, .007), (.003, .007)],
               "chrome", segments=12)
    middle = (start+end)*.5
    if revised and front:
        v.tube("Front interior pull strap", [(middle-.113,side*.675,.671), (middle-.078,side*.637,.651),
                                            (middle+.073,side*.638,.651), (middle+.112,side*.675,.671)],
               "cloth", .008)
        for offset in (-.113,.112):
            v.box("Door strap chrome anchor", (middle+offset,side*.669,.670),
                  (.023,.012,.026),"steel",.004)
    else:
        rounded_box(v, "Inside armrest", (middle, side*.645, .673), (.26, .076, .035), "plastic", .012)
    v.tube("Interior release lever", [(x, side*.677, .754), (x+.058, side*.638, .759)], "chrome", .007)
    v.tube("Winder crank", [(x+.30, side*.674, .742), (x+.25, side*.645, .699)], "chrome", .006)
    v.ring("Winder grip", (x+.25, side*.638, .699), [(-.011, .011), (.011, .011)], "plastic", segments=12)
    if revised:
        hinge = .645 if front else -.181
        for z in (.379,.772):
            v.box("Door hinge leaf", (hinge-.038,side*.679,z), (.077,.021,.048), "steel", .007)
        v.box("Door latch case", (start+.021,side*.677,.665), (.032,.033,.063), "trim", .005)
        v.box("Door latch tongue", (start+.004,side*.679,.664), (.021,.019,.022), "steel", .004)


def body(v, *, revised=False, front_windscreen=None, separate_front_sash=False):
    v.group = "Body"
    for side, end in ((-1,"L"), (1,"R")):
        side_panel(v, "Rear pressed quarter and wheel opening", side, -1.918, -.960)
        side_panel(v, "Front fender and wheel opening", side, .668, 1.908)
        v.tube("Sill boxed seam", [(-.836, side*.680, .247), (-.770, side*.700, .223),
                                    (.690, side*.701, .222), (.826, side*.688, .254)], "paint", .019)
        v.tube("Sill weatherstrip", [(-.823, side*.678, .271), (.678, side*.678, .269)], "trim", .012)
        for a, b in ((-1.83,-.965), (.675,1.79)):
            v.tube("Fender waist chrome", [(x, side*(cross_section(x)[0]-.004), .798)
                                          for x in (a, (a+b)*.5, b)], "chrome", .0038)
        if front_windscreen is None:
            v.tube("Raked A-post", [(.643, side*.653, .879), (.531, side*.612, 1.110),
                                     (.371, side*.558, 1.362)], "frame_yellow", .022)
        v.tube("B-post with boxed latch section", [(-.160, side*.689, .268), (-.160, side*.693, .896),
                                                   (-.160, side*.568, 1.369)], "paint", .015)
        if revised:
            c_post = [[(-.980, side*.651, .870), (-.869, side*.684, .883)],
                      [(-.923, side*.631, .993), (-.839, side*.656, .998)],
                      [(-.841, side*.606, 1.167), (-.785, side*.612, 1.173)],
                      [(-.735, side*.554, 1.354), (-.708, side*.568, 1.350)]]
            for hinge in (.645,-.181):
                for z in (.379,.772):
                    v.tube("Fixed vertical door hinge pin", [(hinge,side*.682,z-.029),
                                                             (hinge,side*.682,z+.029)],
                           "steel", .010, smooth=False)
        else:
            c_post = [[(-.981, side*.650, .870), (-.936, side*.690, .876)],
                      [(-.920, side*.612, 1.075), (-.860, side*.621, 1.118)],
                      [(-.718, side*.549, 1.359), (-.757, side*.565, 1.354)]]
        skin(v, "Pressed rear sail panel", c_post, "frame_yellow", .018, reverse=side>0)
        headers = [[(x, side*y, top), (x, side*(y-.018), top-.021),
                    (x, side*(y-.035), top-.037), (x, side*(y-.049), top-.033)]
                   for x, y, top in ((-.756,.550,1.355),(-.625,.587,1.377),(-.367,.600,1.392),
                                     (.065,.598,1.394))]
        if front_windscreen is None:
            for x,y,top in ((.258,.581,1.383),(.399,.555,1.359)):
                headers.append([(x,side*y,top),(x,side*(y-.018),top-.021),
                                (x,side*(y-.035),top-.037),(x,side*(y-.049),top-.033)])
        else:
            tip = (.319,.574,1.372) if separate_front_sash else (.335,.571,1.371)
            for x,y,top in ((.258,.582,1.382),tip):
                headers.append([(x,side*y,top),(x,side*(y-.005),top-.010),
                                (x,side*(y-.010),top-.018),(x,side*(y-.013),top-.017)])
        skin(v, "Structural window header under roof gutter", headers, "frame_yellow", .011, reverse=side<0)
        gutter_tip = (.405,side*.562,1.359) if front_windscreen is None else (.343,side*.573,1.371)
        if separate_front_sash:
            gutter_tip = (.326,side*.577,1.373)
        v.tube("Roof rain gutter", [(-.767, side*.556, 1.350), (-.626, side*.581, 1.379),
                                     (-.367, side*.601, 1.391), (.062, side*.598, 1.394),
                                     (.254, side*.587, 1.383), gutter_tip], "chrome", .0055, smooth=False)
        # Thin shoulder pressing joins each different fender to the adjacent hinged panel.
        for a,b in ((-1.913,-.947),(.659,1.909)):
            rows = []
            for i in range(25):
                x = a+(b-a)*i/24
                w, _, z = cross_section(x)
                rows.append([(x, side*(w-.026), z-.001), (x, side*(w-.046), z+.015),
                             (x, side*(w-.090), z+.028), (x, side*(w-.112), z+.031)])
            skin(v, "Crowned fender shoulder", rows, "paint_top", .009, reverse=side>0)
        # Inner semi-circular wheel housings remain fixed even when doors open.
        for axle in (AXLE,-AXLE):
            rows = [[(axle+.321*cos(i*pi/28), side*y, RADIUS+.318*sin(i*pi/28))
                     for y in (.476,.539,.604)] for i in range(29)]
            skin(v, "Wheel tub", rows, "trim", .013, reverse=side<0)
        door(v, "F"+end, side, True, revised=revised, separate_front_sash=separate_front_sash)
        door(v, "R"+end, side, False, revised=revised)
        v.group = "Body"

    roof_stations = [(-.758,.548,1.351,.061),(-.717,.567,1.369,.072),
          (-.604,.586,1.385,.071),(-.399,.601,1.393,.075),(-.12,.603,1.394,.074),
          (.113,.597,1.393,.074),(.28,.580,1.380,.070),(.368,.560,1.366,.065),
          (.409,.555,1.361,.061)]
    if front_windscreen is None:
        crown(v, "Single crowned yellow roof pressing", roof_stations, "roof_yellow", lower=.020)
        wrap_glass(v, True)
        liner_front=(.382,.535,1.344,.060)
    else:
        front_windscreen(v,roof_stations[:-2])
        liner_front=(.325,.533,1.371,.056)
    crown(v, "Warm fabric headliner", [(-.731,.529,1.34,.057),(-.55,.566,1.36,.066),
          (-.2,.583,1.368,.067),(.16,.575,1.365,.064),liner_front], "liner")
    wrap_glass(v, False)
    crown(v, "Front scuttle", [(.573,.657,.867,.028),(.640,.663,.872,.031),(.705,.621,.887,.032)], "paint_top")
    crown(v, "Rear parcel deck", [(-.981,.630,.872,.035),(-.940,.628,.879,.032)], "paint_top")

    for sign in (1,-1):
        rows = []
        for length, width, z, inset in ((1.876,.618,.317,.080),(1.902,.636,.357,.058),
                                       (1.912,.643,.427,.038),(1.908,.655,.572,.033),
                                       (1.903,.643,.710,.051),(1.881,.594,.805,.041)):
            rows.append([(sign*(length-inset*t**4), width*t, z) for t in
                         (-1,-.93,-.84,-.7,-.53,-.3,0,.3,.53,.7,.84,.93,1)])
        skin(v, "Front apron" if sign==1 else "Tail apron", rows, "paint", .019, reverse=sign>0)

    v.group = "Hood"
    crown(v, "Opening front bonnet", [(.705,.607,.898,.038),(.82,.612,.898,.041),
          (1.09,.611,.888,.049),(1.38,.607,.873,.052),(1.64,.580,.843,.049),
          (1.81,.546,.825,.039),(1.880,.518,.806,.028)], "paint_top", lower=.022)
    v.tube("Bonnet raised center moulding", [(x,0,z) for x,z in ((.754,.939),(1.08,.938),
                                                               (1.41,.924),(1.74,.877),(1.865,.844))],
           "chrome", .0036)
    v.group = "Boot"
    crown(v, "Opening trunk lid", [(-1.883,.510,.803,.026),(-1.822,.539,.827,.033),
          (-1.67,.575,.851,.040),(-1.43,.600,.875,.044),(-1.13,.610,.894,.042),
          (-.992,.599,.896,.033)], "paint_top", lower=.022)
    # The plate, latch, and lock are fitted to the hinged rear panel face.
    skin(v,"Trunk lid rear valance", [[(-1.928, y, .615+.020*(1-(y/.48)**2)) for y in (-.48,-.24,0,.24,.48)],
                                     [(-1.920, y,.736) for y in (-.48,-.24,0,.24,.48)],
                                     [(-1.884,y,.826-.023*(y/.48)**2) for y in (-.48,-.24,0,.24,.48)]],
         "paint", .014, reverse=True)
    v.tube("Boot latch handle", [(-1.927,-.080,.754),(-1.947,-.051,.754),
                                  (-1.947,.051,.754),(-1.927,.080,.754)], "chrome", .008)


def cabin(v):
    v.group = "Body"
    rounded_box(v, "Pressed passenger floor", (-.133,0,.246), (1.88,1.325,.060), "floor", .016)
    rounded_box(v, "Propeller shaft transmission tunnel", (-.19,0,.306), (1.66,.183,.104), "floor", .043)
    for side in (-1,1):
        rounded_box(v,"Front ribbed rubber mat", (.347,side*.365,.281), (.57,.435,.018),"floor",.007)
        rounded_box(v,"Rear ribbed rubber mat", (-.406,side*.365,.282), (.46,.430,.018),"floor",.007)
        for i in range(12):
            y = side*.365 + (i-5.5)*.030
            v.tube("Mat molded rib", [(.103,y,.293),(.570,y,.293)], "trim", .0020, smooth=False)
        rounded_box(v,"Front split-bench cushion", (-.006,side*.313,.412), (.525,.522,.157), "cloth", .062)
        rounded_box(v,"Front upholstered squab", (-.229,side*.310,.645), (.145,.524,.480), "cloth", .070, tilt=.19)
        for i in range(7):
            y = side*.309+(i-3)*.066
            v.tube("Stitched vinyl pleat", [(-.232,y,.479),(.100,y,.491),(.198,y,.479)], "seam", .0017, smooth=False)
            v.tube("Seatback tailored pleat", [(-.127,y,.448),(-.162,y,.640),(-.199,y,.841)], "seam", .0017,
                   smooth=False)
    rounded_box(v,"Rear full-width bench cushion", (-.663,0,.413), (.484,1.197,.164), "cloth", .065)
    rounded_box(v,"Rear bench back", (-.887,0,.649), (.159,1.169,.477), "cloth", .075, tilt=.19)
    for i in range(15):
        y=(i-7)*.071
        v.tube("Rear bench sewn pleat", [(-.788,y,.484),(-.488,y,.494)], "seam", .0017, smooth=False)
        v.tube("Rear back sewn pleat", [(-.781,y,.479),(-.812,y,.658),(-.851,y,.860)], "seam", .0017, smooth=False)
    rounded_box(v,"Painted steel dashboard", (.486,0,.815), (.190,1.264,.151), "paint_top", .037)
    rounded_box(v,"Upper dashboard pad", (.493,0,.894), (.210,1.272,.026), "plastic", .012)
    rounded_box(v,"Glovebox scored surround", (.381,-.343,.813), (.021,.427,.083), "chrome", .008)
    rounded_box(v,"Glovebox inner lid", (.367,-.343,.813), (.016,.414,.072), "plastic", .008)
    v.ring("Glovebox knob", (.347,-.342,.814), [(-.008,.011),(.008,.012)], "chrome", axis="front", segments=12)
    rounded_box(v,"Recessed analog speedometer surround", (.375,.322,.838), (.027,.282,.111), "chrome", .011)
    rounded_box(v,"Backlit speedometer face", (.357,.322,.841), (.018,.263,.093), "trim", .008)
    for i in range(11):
        y = .213 + i*.0217
        v.tube("Painted speedometer graduation", [(.344,y,.850),( .344,y,.860+(i%2==0)*.006)], "ink", .0011,
               smooth=False)
    v.tube("Speed needle", [(.341,.255,.843),(.341,.306,.844)], "red", .0014, smooth=False)
    for i,amount in enumerate(("0","20","40","60","80","100")):
        v.label(amount, (.344,.216+i*.041,.872),(-1,0,0), .014)
    v.tube("Chrome dashboard lip", [(.392,-.598,.765),(.365,-.317,.765),(.364,.314,.765),(.392,.598,.765)],
           "chrome", .0034, smooth=False)
    for i in range(4):
        v.ring("Dash pull knob", (.359,(i-1.5)*.053,.793), [(-.010,.009),(.010,.008)], "plastic", axis="front", segments=12)
    v.tube("Inclined steering column", [(.474,.351,.718),(.282,.351,.817)], "plastic", .024)
    v.tube("Column gearshift stem", [(.362,.354,.806),(.320,.434,.835),(.294,.474,.810)], "chrome", .006)
    v.ring("Column shifter grip", (.286,.474,.810), [(-.015,.012),(.015,.010)], "plastic", axis="front", segments=12)
    for y,w in ((.249,.074),(.347,.065),(.442,.039)):
        v.tube("Mechanical pedal arm", [(.608,y,.446),(.542,y,.348)], "steel", .007, smooth=False)
        rounded_box(v,"Pedal rubber block", (.527,y,.345), (.019,w,.056),"bumper",.005,tilt=-.38)
    v.tube("Handbrake lever", [(-.170,.091,.329),(-.055,.094,.436)], "chrome", .007)
    v.tube("Handbrake grip", [(-.061,.094,.429),(.004,.095,.466)], "plastic", .014)
    rounded_box(v,"Rear-view mirror body", (.433,0,1.288), (.025,.206,.056), "trim", .011)
    rounded_box(v,"Rear-view mirror silvering", (.418,0,1.287), (.007,.190,.044), "chrome", .005)
    v.tube("Rear-view glass stem", [(.440,0,1.296),(.456,0,1.382)], "steel", .008, smooth=False)

    v.group = "SteeringWheel"
    center = (.267,.351,.830)
    def wheel_point(a, radius=.173):
        return (center[0]+.286*radius*sin(a),center[1]+radius*cos(a),center[2]+.958*radius*sin(a))
    v.tube("Thin vinyl-covered steering wheel", [wheel_point(i*tau/64) for i in range(64)],
           "plastic", .009, smooth=False, closed=True)
    for a in (.10, pi-.10, 3*pi/2):
        v.tube("Pressed steering wheel spoke", [center,wheel_point(a,.165)], "steel", .010)
    v.ring("Steering horn button", center, [(-.022,.041),(-.013,.055),(.012,.054)], "plastic", axis="front", segments=24)


def running_gear(v):
    v.group = "Body"
    rounded_box(v,"Underbody steel floor", (-.10,0,.216),(2.24,1.05,.064),"floor",.019)
    rounded_box(v,"Stamped engine bay inner tub", (1.19,0,.386),(.90,.94,.146),"trim",.022)
    rounded_box(v,"Inline four longblock", (1.08,0,.500),(.538,.331,.288),"steel",.040)
    rounded_box(v,"Stamped ribbed rocker cover", (1.061,0,.662),(.430,.242,.084),"paint_top",.029)
    rounded_box(v,"Radiator core", (1.620,0,.589),(.074,.591,.371),"trim",.012)
    rounded_box(v,"Radiator upper tank", (1.620,0,.777),(.100,.628,.039),"steel",.008)
    rounded_box(v,"Square battery case", (1.369,.429,.616),(.219,.168,.173),"plastic",.011)
    for y in (.377,.481):
        v.ring("Battery terminal", (1.40,y,.712), [(-.007,.012),(.008,.012)], "chrome", axis="front", segments=12)
    v.tube("Upper coolant hose", [(1.66,0,.754),(1.49,-.04,.753),(1.27,0,.688)],"trim",.025)
    v.tube("Exhaust center to tail", [(1.12,-.28,.340),(.44,-.25,.180),(-.95,-.34,.171),
                                       (-1.49,-.41,.192),(-1.924,-.432,.256)], "steel", .021, smooth=False)
    rounded_box(v,"Exhaust muffler", (-1.36,-.376,.194),(.54,.215,.128),"steel",.056)
    v.tube("Front lower axle", [(AXLE,-.565,.283),(AXLE,.565,.283)],"steel",.025,smooth=False)
    v.tube("Rear axle beam", [(-AXLE,-.558,.290),(-AXLE,.558,.290)],"steel",.033,smooth=False)
    rounded_box(v,"Rear axle differential", (-AXLE,0,.290), (.189,.236,.173), "trim", .036)
    rounded_box(v,"Recessed trunk well", (-1.40,0,.409),(.799,1.016,.085),"trim",.022)
    v.ring("Trunk spare casing", (-1.48,0,.522), [(-.058,.230),(.058,.230)],"tire",segments=36)
