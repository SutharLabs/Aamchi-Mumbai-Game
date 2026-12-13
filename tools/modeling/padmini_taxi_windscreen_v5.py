"""Make a single inset windshield trim and give each door a separate reveal."""

from math import dist, hypot

from mumbai_street_vehicles import grid, material, mix
from padmini_taxi_body import skin
from padmini_taxi_windscreen_v4 import CORNER_BASE, formed_roof, pane_rows


def smoothstep(value):
    value = min(1., max(0., value))
    return value * value * (3 - 2 * value)


def fillet(before, corner, after, radius):
    a = mix(corner, before, min(.48, radius / dist(before, corner)))
    b = mix(corner, after, min(.48, radius / dist(after, corner)))
    return [mix(mix(a, corner, i / 6), mix(corner, b, i / 6), i / 6) for i in range(7)]


def rim_path(rows):
    bottom = rows[0][2:-2]
    right = [row[-1] for row in rows[1:]]
    left = [row[0] for row in rows[-2:0:-1]]
    right_corner = fillet(bottom[-1], rows[0][-1], right[0], .028)
    left_corner = fillet(left[-1], rows[0][0], bottom[0], .028)
    outline = bottom + right_corner + right + rows[-1][-2::-1] + left + left_corner
    fitted = []
    for x, y, z in outline:
        lower_edge = .875 + .032 * (1 - (y / .653) ** 2)
        # Seat the lower molding above the crowned scuttle. Its back still laps the glass.
        lift = .020 * smoothstep(1 - max(0., z - lower_edge) / .091)
        fitted.append((x - .36 * lift, y, z + lift))
    return fitted


def sectional_rim(v, path):
    # Offset outward in the aperture plane, followed by depth forward of the glass.
    # The satin strip and its bevels are faces on the molded profile, with no second tube.
    section = ((-.010,.000),(-.010,.005),(-.007,.0085),(-.0048,.0094),
               (-.0037,.0108),(-.0009,.0108),(.0003,.0094),(.0065,.0085),
               (.0125,.0048),(.014,-.002),(.009,-.007),(-.006,-.0095))
    vertices = []
    for i,(x,y,z) in enumerate(path):
        before, after = path[i-1], path[(i+1) % len(path)]
        dy, dz = after[1]-before[1], after[2]-before[2]
        pitch = hypot(dy,dz)
        out_y, out_z = dz/pitch, -dy/pitch
        vertices.extend((x+depth, y+offset*out_y, z+offset*out_z) for offset,depth in section)
    width = len(section)
    faces = []
    for row in range(len(path)):
        following = (row+1) % len(path)
        for k in range(width):
            edge = (k+1) % width
            faces.append((row*width+k, row*width+edge, following*width+edge, following*width+k))
    obj = v.mesh("Sectioned windshield gasket with inset satin bead", vertices, faces, "glass_edge", smooth=True)
    strip = material("Brightwork | satin windshield bead", (.43,.455,.465,1), .29, .79)
    obj.data.materials.append(strip)
    for face in obj.data.polygons:
        if face.index % width in (3,4,5):
            face.material_index = 1


def pressed_pillars(v, rows):
    for column,sign in ((0,-1),(-1,1)):
        side_edge = [row[column] for row in rows]
        x,y,z = side_edge[0]
        side_edge.insert(0,(x+.017,y-sign*.002,z-.016))
        panels = []
        for index,(x,y,z) in enumerate(side_edge):
            t = min(1.,max(0.,(z-.875)/(CORNER_BASE-.875)))
            width = .056 - .009*t - .023*smoothstep((t-.84)/.16)
            if index==0:
                width *= .72
            heel_relief = .007 * (1 - smoothstep((z - .928) / .05))
            panels.append([(x-.003,y+sign*.010,z),
                           (x+.0005,y+sign*(width*.51),z+.001),
                           (x-.006,y+sign*(width*.86),z+.001),
                           (x-.017,y+sign*width,z+.001),
                           (x-.030,y+sign*(width-.003),z),
                           (x-.037+heel_relief,y+sign*(width-.011),z-.001)])
        skin(v,"Fixed pressed windshield A-pillar with side return",panels,
             "frame_yellow",.008,reverse=sign>0)


def build(v, roof_stations):
    rows = pane_rows()
    formed_roof(v, roof_stations, rows[-1])
    pressed_pillars(v, rows)
    grid(v,"Windshield",rows,"glass",reverse=True)
    sectional_rim(v,rim_path(rows))
