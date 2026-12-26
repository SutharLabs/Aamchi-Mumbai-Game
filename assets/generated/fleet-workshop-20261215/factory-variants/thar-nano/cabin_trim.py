"""Window surrounds and period controls shared by the Thar and Nano build."""
import math

import bpy
from mathutils import Vector

from mechanisms import attach, new_pivot, spin, swing
from revise_vehicles import mesh_object
from workshop_parts import badge, box, path, spindle


def window_frame(pane, door, side, material, rubber, collection):
    """Trace the original glazing outline and add a pressed surround and glass run."""
    points = {}
    for vertex in pane.data.vertices:
        p = pane.matrix_world @ vertex.co
        key = round(p.x, 4), round(p.z, 4)
        points[key] = max(points.get(key, -1), side * p.y)

    def half_hull(keys):
        result = []
        for x, z in keys:
            point = Vector((x, z))
            while len(result) > 1 and (result[-1] - result[-2]).cross(point - result[-1]) <= .000004:
                result.pop()
            result.append(point)
        return result[:-1]

    ordered = sorted(points)
    contour = half_hull(ordered) + half_hull(reversed(ordered))
    cross_section = (
        (-.003, .004), (.004, .010), (.009, .012), (.017, .015),
        (.027, .014), (.034, .008), (.034, -.005), (.021, -.013),
        (.005, -.013), (-.003, -.006),
    )
    vertices = []
    for index, point in enumerate(contour):
        incoming = (point - contour[index - 1]).normalized()
        outgoing = (contour[(index + 1) % len(contour)] - point).normalized()
        normal = Vector((incoming.y + outgoing.y, -incoming.x - outgoing.x)).normalized()
        miter = min(1.55, 1 / max(.1, normal.dot(Vector((incoming.y, -incoming.x)))))
        y = points[tuple(point.to_tuple(4))]
        for outset, depth in cross_section:
            edge = point + normal * (outset * miter)
            vertices.append((edge.x, side * (y + depth), edge.y))
    width = len(cross_section)
    count = len(contour)
    faces = []
    for index in range(count):
        start, following = index * width, ((index + 1) % count) * width
        for offset in range(width):
            following_offset = (offset + 1) % width
            face = (start + offset, start + following_offset, following + following_offset, following + offset)
            faces.append(face if side < 0 else face[::-1])
    surround = mesh_object(door.name.removesuffix(" hinge") + " stamped steel glazing surround",
                           collection, material, vertices, faces)
    surround.data.materials.append(rubber)
    for face in surround.data.polygons:
        face.material_index = 1 if face.index % width in (0, 1, 8, 9) else 0
        face.use_smooth = True
    attach(surround, door)


def label_on_knob(part, collection, material, parts, knob_x, knob_y, knob_z):
    for gear, (front_back, left_right) in parts.items():
        text = badge(part.name + " legend " + gear, gear,
                     (knob_x + front_back * .010, knob_y + left_right * .0085, knob_z), .0052,
                     material, collection)
        text.rotation_euler = (0, 0, -math.pi * .5)
        attach(text, part)


def forward_manual_shifts(pivot, name, gates):
    """Keep the lever on the neutral crossgate between forward/reverse detents."""
    for gear, (front_back, left_right) in gates.items():
        crossgate = spin((1, 0, 0), -left_right * 7.2)
        selection = spin((0, 1, 0), front_back * 13) @ crossgate
        label = name + " | N to " + gear
        from mechanisms import animation, identity
        samples = [(1, identity()), (11, crossgate), (21, selection), (38, selection), (49, crossgate),
                   (61, identity())]
        animation(pivot, label, [(t, pivot.location.copy(), q, pivot.scale.copy()) for t, q in samples])
        yield label


def thar_manual_shift(collection, mats, originals):
    gates = {"1": (1, 1), "2": (-1, 1), "3": (1, 0), "4": (-1, 0), "5": (1, -1), "6": (-1, -1),
             "R": (1, 2)}
    pivot = new_pivot("Thar six-speed main gearbox lever", (-.066, -.060, .741), collection)
    for obj in originals:
        if obj.name.startswith(("Six-speed shifter shaft", "Six-speed shifter head")):
            attach(obj, pivot)
    label_on_knob(pivot, collection, mats["print"], gates, -.027, -.060, .914)
    pull_collar = spindle("Thar manual reverse engagement lift collar", (-.032, -.060, .859), .014,
                          .020, mats["vinyl"], collection, axis="Z")
    collar = new_pivot("Thar gearbox reverse lockout collar travel", (-.032, -.060, .859), collection, pivot)
    attach(pull_collar, collar)
    from mechanisms import translate
    translate(collar, "Thar gear selector | N to R", [(1,(0,0,0)),(8,(0,0,.012)),(42,(0,0,.012)),
                                                       (51,(0,0,0)),(61,(0,0,0))])
    yield from forward_manual_shifts(pivot, "Thar gear selector", gates)


def nano_manual_shift(collection, mats, pieces):
    gates = {"1": (1, 1), "2": (-1, 1), "3": (1, 0), "4": (-1, 0), "R": (-1, -1)}
    pivot = new_pivot("Nano four-speed floor shift axis", (.449, .002, .651), collection)
    for piece in pieces:
        attach(piece, pivot)
    path_piece = path("Nano upper shifter rod", [(.445,.002,.668),(.431,.002,.730),(.430,.002,.804)],
                      .009, mats["rubber"], collection)
    attach(path_piece, pivot)
    label_on_knob(pivot, collection, mats["vinyl"], gates, .430, .002, .818)
    for side in (-1, 1):
        x, y, z = .360, side*.025 + .002, .654
        box("Nano floor console window switch pocket", (x,y,z), (.046,.029,.018), .004, mats["vinyl"], collection)
        rocker = new_pivot(f"Nano {'left' if side>0 else 'right'} front power rocker pivot", (x,y,z+.007), collection)
        switch = box("Nano front window power rocker", (x,y,z+.011), (.032,.022,.007), .002, mats["steel"], collection)
        attach(switch, rocker)
        swing(rocker, f"{'Left' if side>0 else 'Right'} front power window", (0,1,0),
              [(1,0),(4,12),(33,12),(37,0),(57,0),(61,-12),(91,-12),(96,0)])
    spindle("Nano centre-console 12 V socket rim", (.502, .002, .649), .012, .006,
            mats["chromed"], collection, axis="Z")
    spindle("Nano recessed centre-console 12 V socket", (.502, .002, .652), .0085, .004,
            mats["vinyl"], collection, axis="Z")
    yield from forward_manual_shifts(pivot, "Nano gear selector", gates)


def thar_hardtop(surface, finish):
    """Fair the centre crown into the fixed hardtop wall without moving its seal."""
    world = surface.matrix_world
    local = world.inverted()
    mesh = surface.data
    for vertex in mesh.vertices:
        point = world @ vertex.co
        if not (-1.55 < point.x < .36 and abs(point.y) < .645 and point.z > 1.806):
            continue
        lateral = max(0.0, 1.0 - (abs(point.y) / .645) ** 4)
        longitudinal = min(1.0, (point.x+1.55)/.195, (.36-point.x)/.16)
        slope = 1.841 - .012 * (point.x+1.55)/1.91
        crown = slope - .008 * (point.y/.645)**2
        point.z += (crown - point.z) * lateral * longitudinal
        vertex.co = local @ point
    surface.data.materials[0] = finish
    mesh.normals_split_custom_set([(0,0,0)]*len(mesh.loops))
    for polygon in mesh.polygons:
        polygon.use_smooth = all((world@mesh.vertices[i].co).z > 1.79 for i in polygon.vertices)
    mesh.update()


def repair_nano_cowl(surface, collection):
    """Close the leftover socket in the cowl after converting to one shaft."""
    world = surface.matrix_world
    local = world.inverted()
    center_x, center_y = 1.075, -.321
    radius_x, radius_y = .042, .046
    def surface_z(x):
        return 1.1363 - .76*(x - 1.0408)
    for vertex in surface.data.vertices:
        point = world @ vertex.co
        distance = ((point.x-center_x)/radius_x)**2 + ((point.y-center_y)/radius_y)**2
        if distance < 1.03 and point.z > surface_z(point.x):
            point.z = surface_z(point.x)
            vertex.co = local @ point
    # The plug is nearly flush, with overlap on the undisturbed cowl.
    extent = [(center_x+radius_x*math.cos(i*math.tau/40),center_y+radius_y*math.sin(i*math.tau/40)) for i in range(40)]
    mesh_object("Nano cowl continuous panel at unused socket", collection, surface.data.materials[0],
                [(x,y,surface_z(x)+.0006) for x,y in extent], [tuple(range(len(extent)))],
                [((x-center_x)/.23+.5,(y-center_y)/1.25+.5) for x,y in extent])
    surface.data.update()


def thar_upper_door_return(side, collection, body_paint, rubber):
    """Body-fixed folded steel at the door opening with a recessed rubber seal."""
    profile = (
        (-.431, .699, 1.752), (-.410, .690, 1.769), (-.378, .680, 1.778),
        (-.330, .680, 1.778), (-.181, .680, 1.774), (.000, .681, 1.765),
        (.150, .682, 1.757), (.286, .685, 1.750), (.347, .689, 1.741),
        (.383, .694, 1.725), (.412, .701, 1.691),
    )
    flange = ((-.010,.014),(.002,.011),(.006,.006),(.006,-.003),
              (.003,-.009),(-.008,-.013),(-.021,-.009),(-.021,.014))
    points = [(x,side*(y+d),z+rise) for x,y,z in profile for d,rise in flange]
    width = len(flange)
    faces = [tuple(reversed(range(width)))]
    for index in range(len(profile)-1):
        for point in range(width):
            following=(point+1)%width
            start=index*width
            face=(start+point,start+following,start+width+following,start+width+point)
            faces.append(face if side>0 else face[::-1])
    end=(len(profile)-1)*width
    faces.append(tuple(range(end,end+width)))
    word = "left" if side>0 else "right"
    lip=mesh_object(f"Thar {word} fixed upper jamb painted steel return",collection,body_paint,points,faces,
                    [((x+.44)/.88,(z-1.66)/.15) for x,y,z in points])
    for face in lip.data.polygons:
        face.use_smooth = 0 < face.index < len(faces)-1
    path(f"Thar {word} upper jamb rubber weatherseal",
         [(x,side*(y-.009),z-.015) for x,y,z in profile],.0065,rubber,collection)
