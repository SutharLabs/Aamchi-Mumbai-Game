"""Geometry and surface corrections for the seven four-wheeler workshop copies."""

import math

import bpy
from mathutils import Matrix

from workshop_parts import badge, box, local_glass, paint, path, replace_finish, ring, spindle, surface


def shade_palette(folder):
    return {
        "plastic": paint("Dark graphite dash moulding", (.024, .027, .030), .62, "vinyl", folder),
        "rubber": paint("Black moulded and ribbed rubber", (.011, .013, .014), .82, "rubber", folder),
        "cloth": paint("Fine charcoal woven fabric", (.048, .053, .060), .87, "cloth", folder),
        "silver": paint("Satin brushed aluminium", (.37, .40, .42), .34, "steel", folder, metal=.82),
        "label": paint("Warm white printed legends", (.72, .68, .56), .54, "enamel", folder),
        "display": paint("Dark green instrument glass", (.027, .063, .050), .26, "glass", folder),
    }


def knob(name, xyz, radius, mat, collection):
    spindle(name, xyz, radius, .011, mat["rubber"], collection)
    x, y, z = xyz
    box(name + " indicator", (x - .006, y, z + radius * .54), (.002, .0028, radius * .34),
        .0007, mat["label"], collection)


def radio_panel(x, y, z, width, mat, parent):
    box("Original-style radio face plate", (x, y, z), (.021, width, .055), .006, mat["plastic"], parent)
    box("Recessed LCD window", (x - .012, y, z + .011), (.004, width * .59, .015), .002,
        mat["display"], parent)
    badge("Radio frequency markings", "FM   98.3", (x - .015, y, z + .012), .008, mat["label"], parent)
    for index in range(6):
        box(f"Raised radio preset {index + 1}", (x - .012, y + (index - 2.5) * width * .118, z - .014),
            (.004, width * .087, .010), .0014, mat["rubber"], parent)


def nano(objects, parent, folder):
    mat = shade_palette(folder)
    replace_finish(objects, "sedacky", paint("Nano LX taupe cross-weave seat", (.27, .25, .22), .86,
                   "cloth", folder))
    replace_finish(objects, "wood", paint("Nano LX satin silver centre moulding", (.42, .41, .37),
                   .46, "steel", folder, metal=.22))
    replace_finish(objects, "lether_polyuretan", paint("Nano LX sand polypropylene", (.29, .243, .184),
                   .68, "vinyl", folder))
    replace_finish(objects, "radio", mat["plastic"])
    replace_finish(objects, "klimatizace", mat["plastic"])
    radio_panel(.503, 0, .910, .185, mat, parent)
    for i, text in enumerate(("FAN", "TEMP", "MODE")):
        y = (i - 1) * .064
        knob(f"Nano heater dial {text}", (.483, y, .833), .018, mat, parent)
        badge(f"Nano heater legend {text}", text, (.475, y, .858), .0068, mat["label"], parent)
    # The axle locations and legroom are kept while the transverse shell is
    # aligned to the early Nano body width across the doors.
    body = next(obj for obj in objects if obj.type == "MESH" and any(
        slot.material and slot.material.name == "carpaint" for slot in obj.material_slots))
    sides = [
        point.y for polygon in body.data.polygons
        if body.material_slots[polygon.material_index].material.name == "carpaint"
        for i in polygon.vertices
        if -.74 < (point := body.matrix_world @ body.data.vertices[i].co).x < .57
        and .45 < point.z < .92
    ]
    if not sides or max(sides) - min(sides) < 1.30:
        raise RuntimeError("The Nano door skin could not be measured.")
    before = max(sides) - min(sides)
    factor = 1.495 / before
    for obj in [*objects, *list(parent.objects)]:
        if obj.parent is None:
            obj.matrix_world = Matrix.Diagonal((1.0, factor, 1.0, 1.0)) @ obj.matrix_world.copy()
    return [
        f"Registered the measured door-body width from {before:.3f} m to 1.495 m. All four wheel groups retain their positions relative to the narrower shell.",
        "Replaced broad checks and wood-look moulding with finer grey-taupe textile and satin silver console paint.",
        "Replaced the generic large app display and bright digital climate graphics with an editable DIN-style radio and three rotary controls.",
    ]


def ambassador(objects, parent, folder):
    mat = shade_palette(folder)
    local_glass("blinn2", .21)
    body_finishes = {slot.material for obj in objects if obj.type == "MESH" and obj.name.startswith("Body")
                     for slot in obj.material_slots if slot.material
                     and slot.material.name.split(".")[0] == "blinn1"}
    for body in body_finishes:
        shader = next(node for node in body.node_tree.nodes if node.type == "BSDF_PRINCIPLED")
        for name, value in (("Metallic", .15), ("Roughness", .37), ("Coat Roughness", .32)):
            pin = shader.inputs[name]
            for link in tuple(pin.links):
                body.node_tree.links.remove(link)
            pin.default_value = value
    lens = paint("Ambassador period lightly tinted fluted lens", (.58, .56, .49), .19, "glass", folder,
                 alpha=.37)
    # Register the smaller turned lens to the existing optical surface.
    for side in (-1, 1):
        y, z = side * .686, .803
        target = surface(objects, (3.0, y, z), (-1, 0, 0))
        if target and target.x > 1.57:
            x = target.x + .005
            ring("Ambassador headlamp brightwork retain ring", (x, y, z), .087, .0042, mat["silver"], parent)
            spindle("Ambassador headlamp lens", (x + .001, y, z), .084, .013, lens, parent)
            for n in range(-5, 6):
                y_lens = y + n * .012
                half = (.081 ** 2 - (n * .012) ** 2) ** .5
                path("Cast lens optic flute", [(x+.008, y_lens, z-half), (x+.010, y_lens, z),
                                               (x+.008, y_lens, z+half)], .0008, lens, parent)
    for i in (-1, 0, 1):
        box("Period rubber pedal tread", (.62, -.38 + i * .083, .34), (.016, .052, .076),
            .005, mat["rubber"], parent).rotation_euler.y = -.39
    box("Bakelite manual gear knob", (.06, -.04, .58), (.041, .042, .040), .014, mat["plastic"], parent)
    path("Manual gear lever", [(.12, -.04, .36), (.10, -.04, .45), (.06, -.04, .56)],
         .006, mat["silver"], parent)
    return [
        "Reduced the original glass opacity from 96.8% to 21%. Corrected the body finish and its duplicate atlas material slots to use a controlled enamel roughness.",
        "Added period-style headlamp retainers and individual flutes at the located optical faces where the original shape supports them.",
        "Added visible pedal tread and a floor-shift lever to the matched right-hand-drive cabin.",
    ]


def thar(objects, parent, folder):
    mat = shade_palette(folder)
    contour = paint("Thar textured door insert", (.040, .047, .051), .69, "vinyl", folder)
    stitching = paint("Thar grey thread", (.26, .28, .30), .82, "cloth", folder)
    # The source has front glass and an interior tub, but no assembled dashboard.
    box("Thar dash main moulding", (.344, 0, 1.104), (.31, 1.39, .235), .042, mat["plastic"], parent)
    box("Thar instrument pod", (.195, -.427, 1.236), (.13, .35, .111), .031, mat["plastic"], parent)
    box("Thar folded upper dash brow", (.263, 0, 1.218), (.187, 1.34, .066), .027,
        contour, parent)
    cowl = box("Thar windshield cowl and soft dash cap", (.407, 0, 1.232),
               (.347, 1.338, .045), .020, contour, parent)
    cowl.rotation_euler.y = -.065
    for i in range(15):
        y = (i - 7) * .029
        box("Recessed Thar windshield demister opening", (.474, y, 1.256),
            (.063, .018, .0035), .0011, mat["rubber"], parent)
    box("Thar lower centre stack side sweep", (.242, 0, .940),
        (.166, .350, .140), .035, mat["plastic"], parent)
    for side in (-1, 1):
        y = side * .415
        box("Thar seat graphite fabric base", (-.335, y, .708), (.49, .46, .166), .064,
            mat["cloth"], parent)
        box("Thar seat lower pedestal", (-.315, y, .544), (.39, .31, .153), .022,
            mat["plastic"], parent)
        back = box("Thar contoured seat back", (-.609, y, .965), (.154, .456, .474), .054,
                   mat["cloth"], parent)
        back.rotation_euler.y = -.12
        for offset in (-.092, .092):
            spindle("Thar head-rest pin", (-.661, y + offset, 1.218), .008, .088,
                    mat["silver"], parent, axis="Z")
        box("Thar adjustable head restraint", (-.671, y, 1.298), (.134, .273, .121), .043,
            mat["cloth"], parent)
        for lane in (-1, 1):
            edge_y = y + lane * .171
            path("Raised front seat welt", [(-.541, edge_y, .771), (-.353, edge_y, .792),
                                             (-.146, edge_y, .772)], .0018, stitching, parent)
        wall_y = side * .661
        box("Thar black textured front door card", (-.205, wall_y, .861), (.663, .070, .302),
            .027, contour, parent)
        box("Thar inset armrest", (-.223, wall_y - side * .051, .880), (.317, .091, .072),
            .025, mat["plastic"], parent)
        path("Thar recessed door pull", [(-.101, wall_y - side * .044, .935),
                                        (-.189, wall_y - side * .090, .945),
                                        (-.344, wall_y - side * .090, .902)], .012,
             mat["rubber"], parent)
        for z in (.724, .740, .756, .772, .788):
            box("Door card speaker grille slot", (.015, wall_y - side * .038, z),
                (.107, .003, .004), .001, mat["rubber"], parent)
    for number, y in enumerate((-.572, -.090, .090, .567), 1):
        x, z = .181, 1.104
        spindle(f"Thar deep vent {number}", (x, y, z), .043, .020, mat["rubber"], parent)
        ring(f"Thar circular vent insert {number}", (x - .011, y, z), .043, .0031, mat["silver"], parent)
        for n in range(-2, 3):
            box(f"Vent {number} air vane", (x - .012, y, z + n * .012),
                (.008, .078 - abs(n) * .014, .005), .002, mat["plastic"], parent)
    for side in (-1, 1):
        y = -.42 + side * .075
        spindle("Thar analogue instrument face", (.108, y, 1.24), .056, .012,
                mat["display"], parent)
        ring("Instrument retaining bezel", (.100, y, 1.24), .055, .002, mat["silver"], parent)
        for index in range(9):
            theta = math.radians(48 + index * 31)
            y_tick, z_tick = y + .044 * math.cos(theta), 1.24 + .044 * math.sin(theta)
            spindle("Gauge minor index", (.099, y_tick, z_tick), .0016, .002, mat["label"], parent)
        path("Gauge needle", [(.098, y, 1.24), (.098, y + side * .032, 1.216)], .0015, mat["label"], parent)
        for dy, dz, mark in ((-.025, .020, "0"), (0, .032, "4" if side < 0 else "100"),
                             (.025, .020, "8" if side < 0 else "180")):
            badge("Thar small gauge legend", mark, (.097, y + dy, 1.240 + dz), .0058,
                  mat["label"], parent)
    box("Thar cluster information window", (.105, -.420, 1.233), (.018, .030, .048), .004,
        mat["display"], parent)
    box("LX centre touchscreen recess", (.171, 0, 1.236), (.07, .316, .104), .012, mat["plastic"], parent)
    box("LX seven-inch screen surface", (.134, 0, 1.231), (.009, .248, .071), .006, mat["display"], parent)
    badge("Infotainment readout", "FM  94.3", (.127, 0, 1.232), .015, mat["label"], parent)
    for y, name in ((-.082, "Fan"), (0, "Temperature"), (.082, "Air direction")):
        knob(f"Thar {name}", (.17, y, 1.013), .024, mat, parent)
    for y, text in ((-.062, "OFF"), (.0, "A/C"), (.062, "MAX")):
        badge("Thar climate panel legend", text, (.163, y, 1.060), .0067, mat["label"], parent)
    box("Thar recessed transmission console", (-.129, 0, .669), (.59, .255, .112), .033,
        mat["plastic"], parent)
    for x, y, name, top in ((-.066, -.060, "Six-speed shifter", .891), (-.225, .070, "4WD selector", .815)):
        box(name + " gaiter", (x, y, .739), (.112, .102, .061), .021, mat["rubber"], parent)
        path(name + " shaft", [(x, y, .752), (x + .019, y, .809), (x + .039, y, top)], .009,
             mat["silver"], parent)
        spindle(name + " head", (x+.039, y, top), .025, .044, mat["plastic"], parent, axis="Z")
    hand = ring("Thar RHD steering rim", (.016, -.421, 1.119), .164, .014, mat["rubber"], parent)
    hand.rotation_euler.y += .25
    for y, z in ((-.558, 1.137), (-.283, 1.137), (-.421, .998)):
        path("Steering spoke", [(.015, -.421, 1.12), (.015, y, z)], .016, mat["plastic"], parent)
    spindle("Thar padded wheel hub", (.011, -.421, 1.116), .054, .038, mat["plastic"], parent)
    badge("Thar steering boss lettering", "THAR", (-.010, -.421, 1.119), .010,
          mat["label"], parent)
    for group_y in (-.51, -.333):
        for index, label in enumerate(("+", "-", "·")):
            y = group_y + .020 * (index - 1)
            box("Thar steering thumb button", (.000, y, 1.131), (.009, .015, .012), .002,
                contour, parent)
            badge("Thar thumb switch mark", label, (-.006, y, 1.130), .006, mat["label"], parent)
    for x, y in ((.351, -.49), (.365, -.414), (.382, -.337)):
        floor = surface(objects, (x, y, .69), (0, 0, -1), .43)
        if floor and .36 < floor.z < .61:
            pedal = box("Thar rubber pedal pad", (x, y, floor.z + .066), (.020, .050, .072),
                        .004, mat["rubber"], parent)
            pedal.rotation_euler.y = -.41
            path("Thar steel pedal stem", [(x + .022, y, floor.z + .075),
                                           (x + .064, y, floor.z + .119),
                                           (x + .081, y, floor.z + .153)], .0048,
                 mat["silver"], parent)
    path("Thar passenger grab handle", [(.161, .320, 1.111), (.114, .353, 1.110),
                                        (.114, .626, 1.107), (.162, .658, 1.109)], .017,
         mat["rubber"], parent)
    return [
        "Built the missing hardtop LX-style cabin around the existing right-hand-drive hip anchor.",
        "Separated the right-hand steering, twin analogue dials, four round vents, seven-inch screen, passenger grab handle, six-speed shifter and 4WD selector.",
        "Added individually editable seat bases, backrests, head-rest pins, cloth piping, door cards, grab handles, steering buttons and instrument labels.",
    ]


def sill_ridges(objects, parent, mat, start, direction, span, count):
    x, y, z = start
    for i in range(count):
        station = x + span * i / max(count - 1, 1)
        hit = surface(objects, (station, y, z), direction, .38)
        if hit:
            box("Embossed door sill tread", (station, hit.y, hit.z + .003),
                (.012, .045, .007), .002, mat, parent)


def wagonr(objects, parent, folder):
    mat = shade_palette(folder)
    for y in (-.655, .655):
        sill_ridges(objects, parent, mat["rubber"], (.025, y, .54), (0, 0, -1), .33, 13)
    for y in (-.38, .38):
        box("Taxi grooved front footwell mat", (.532, y, .382), (.278, .264, .012),
            .005, mat["rubber"], parent)
        for q in range(8):
            box("Raised drainage slots", (.432 + q * .027, y, .390), (.011, .238, .006),
                .0025, mat["rubber"], parent)
    return [
        "Added slim, grooved rubber front mats for the photographed working-taxi trim at the right-hand driver and passenger footwells.",
        "Added separately editable door threshold tread strips with molded grip ridges. The calibrated taxi-meter geometry stays with its original moving and display assets.",
    ]


def ertiga(objects, parent, folder):
    mat = shade_palette(folder)
    grey = paint("Tour M warm grey textured sill ABS", (.112, .107, .096),
                 .64, "vinyl", folder)
    for y in (-.745, .745):
        sill_ridges(objects, parent, grey, (-1.07, y, .61), (0, 0, -1), .50, 16)
        sill_ridges(objects, parent, grey, (.05, y, .62), (0, 0, -1), .47, 15)
    for y in (-.40, .40):
        box("Tour M front mat", (.517, y, .398), (.302, .272, .010), .004, mat["rubber"], parent)
        for index in range(9):
            box("Tour M mat ribs", (.405 + index * .028, y, .405), (.011, .230, .004),
                .0015, mat["rubber"], parent)
    return [
        "Added textured front and second-row door thresholds and molded front-footwell mats to the Tour M cabin.",
        "Kept the already registered crowned windshield, painted A-pillars and verified dual-wiper positions. No inferred windshield contour was introduced from a different Ertiga trim.",
    ]


def ace(objects, parent, folder):
    mat = shade_palette(folder)
    metal = paint("Ace bed stamped galvanized steel", (.206, .205, .178), .68, "steel", folder, metal=.43)
    for x in (-1.61, -.765, -.065):
        for side in (-1, 1):
            y = side * .686
            hit = surface(objects, (x, y, 1.22), (0, 0, -1), .72)
            if hit and .42 < hit.z < 1.04:
                z = hit.z + .011
                box("Ace tie ring recessed base plate", (x, y, z), (.095, .052, .011), .004, metal,
                    parent)
                path("Ace steel tie-down ring", [(x-.031, y, z), (x-.025, y, z+.030),
                                                (x+.025, y, z+.030), (x+.031, y, z)],
                     .0042, mat["silver"], parent)
    for side in (-1, 1):
        y = side * .69
        box("Ace graphite footboard tread", (.988, y, .518), (.226, .079, .012), .004, mat["rubber"],
            parent)
        for x in (.91, .945, .98, 1.015, 1.05):
            box("Ace footboard raised grip rib", (x, y, .527), (.011, .061, .005), .002,
                mat["rubber"], parent)
    return [
        "Added physically modeled recessed bed anchor plates and galvanized tie rings at the touched cargo surfaces.",
        "Refined both cab footboard tread inserts with raised ribs and their own rubber paint mask. Preserved the existing low-deck body and diesel cab dimensions.",
    ]


def padmini(objects, parent, folder):
    mat = shade_palette(folder)
    brown = paint("Padmini period ribbed tobacco vinyl", (.106, .046, .023), .57,
                  "vinyl", folder)
    roof = paint("Padmini Bombay taxi amber enamel", (.68, .37, .032), .42, "enamel", folder)
    roof.node_tree.nodes.get("Principled BSDF").inputs["Coat Weight"].default_value = .19
    replace_finish(objects, "Exterior | taxi yellow enamel", roof)
    for y in (-.35, .35):
        box("Padmini removable rubber footwell mat", (.357, y, .346), (.311, .258, .011),
            .005, mat["rubber"], parent)
        for n in range(10):
            box("Padmini parallel foot-mat tread", (.231 + n * .028, y, .354), (.011, .221, .004),
                .0014, brown, parent)
    return [
        "Added removable molded floor mats with period ribbed vinyl detail, as seen on the working taxi references.",
        "Repainted the taxi's separate roof enamel to keep its amber-yellow color in studio and street light.",
        "Preserved the source rig and its door, bonnet, axle and wiper articulation, along with the previously registered slim A-pillar profile.",
    ]


PASSES = {
    "tata-nano": nano,
    "hindustan-ambassador": ambassador,
    "mahindra-thar": thar,
    "wagonr-taxi": wagonr,
    "ertiga-tour-m": ertiga,
    "tata-ace-gold": ace,
    "premier-padmini": padmini,
}
