"""SCV110LI F-10 steering stem and head bearings in authored Activa metres."""

from math import cos, pi, sin, tau

from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt

from mumbai_street_vehicles import curve


def _plane_point(axis_x, caster, height, depth, side):
    return (axis_x(height) + depth * cos(caster), side, height + depth * sin(caster))


def _axial_part(v, name, axis_x, caster, profile, finish, *, segments=16, solid=False):
    """Turn a stack profile around the inclined steering axis."""
    vertices = [_plane_point(axis_x, caster, height, radius * cos(tau * i / segments),
                             radius * sin(tau * i / segments))
                for height, radius in profile for i in range(segments)]
    faces = []
    face_rows = len(profile) - 1 if solid else len(profile)
    for row in range(face_rows):
        following = (row + 1) % len(profile)
        for i in range(segments):
            j = (i + 1) % segments
            faces.append((row * segments + i, row * segments + j,
                          following * segments + j, following * segments + i))
    if solid:
        faces.extend((tuple(reversed(range(segments))),
                      tuple(range(len(vertices) - segments, len(vertices)))))
    v.mesh(name, vertices, faces, finish, smooth=segments > 6)


def _ball_set(v, name, axis_x, caster, height, track, ball_radius, count):
    """Keep each specified set editable as one assembly of individual spheres."""
    vertices, faces = [], []
    segments = 8
    for position in range(count):
        angle = tau * position / count
        center = Vector(_plane_point(axis_x, caster, height, track * cos(angle), track * sin(angle)))
        base = len(vertices)
        vertices.append(center + Vector((0, 0, ball_radius)))
        for latitude in (pi / 4, pi / 2, 3 * pi / 4):
            for i in range(segments):
                longitude = tau * i / segments
                vertices.append(center + ball_radius * Vector((
                    sin(latitude) * cos(longitude), sin(latitude) * sin(longitude), cos(latitude))))
        bottom = len(vertices)
        vertices.append(center - Vector((0, 0, ball_radius)))
        for i in range(segments):
            j = (i + 1) % segments
            first, next_first = base + 1 + i, base + 1 + j
            faces.append((base, first, next_first))
            for row in (0, segments):
                a, b = first + row, next_first + row
                faces.append((a, a + segments, b + segments, b))
            faces.append((first + 2 * segments, bottom, next_first + 2 * segments))
    v.mesh(name, vertices, faces, "chrome", smooth=True)


def build_fixed_steering_head(v, axis_x, caster):
    """Seat the two fixed races inside the hollow frame head tube."""
    _axial_part(v, "Steering head | frame head pipe with pressed seats", axis_x, caster,
                ((.808, .0243), (.813, .026), (.889, .026), (.894, .0243),
                 (.894, .0222), (.879, .0222), (.826, .0222), (.808, .0222)), "black_satin")
    _axial_part(v, "Steering stem | upper ball race 50301-KEM-900", axis_x, caster,
                ((.883, .0218), (.883, .0238), (.892, .0238), (.898, .0225),
                 (.899, .0206), (.895, .0206), (.890, .0202), (.888, .0202)), "steel")
    _axial_part(v, "Steering stem | bottom ball race 50302-268-010", axis_x, caster,
                ((.800, .0218), (.806, .0216), (.811, .0211), (.816, .0207),
                 (.819, .0226), (.812, .0238), (.804, .0238)), "steel")


def _cast_yoke(v, axis_x, caster, crown_height, fork_offset):
    """Make one cast bridge with three real bores instead of a capped bent tube."""
    right = [(-.011, 0), (-.008, .021), (.009, .041), (.022, .061),
             (.027, .078), (.040, .085), (.053, .0825), (.061, .072),
             (.058, .057), (.044, .046), (.027, .025), (.023, 0)]
    outline = curve(right + [(depth, -side) for depth, side in reversed(right[1:-1])], 1)
    ring_segments = 16
    holes = [[(depth + radius * cos(tau * i / ring_segments),
               side + radius * sin(tau * i / ring_segments)) for i in range(ring_segments)]
             for depth, side, radius in ((0., 0., .008), (fork_offset / cos(caster), -.069, .0136),
                                        (fork_offset / cos(caster), .069, .0136))]
    locations, loops = [], []
    for contour in (outline, *holes):
        first = len(locations)
        locations.extend(Vector(point) for point in contour)
        loop = list(range(first, len(locations)))
        if sum(locations[a].cross(locations[b]) for a, b in zip(loop, [*loop[1:], first])) < 0:
            loop.reverse()
        loops.append(loop)
    _, _, flat_faces, origins, _, coverage = delaunay_2d_cdt(locations, [], loops, 0, .000001)
    if len(origins) != len(locations) or any(len(origin) != 1 for origin in origins):
        raise ValueError("The Activa steering bridge intersects a fork or stem bore.")
    cap = [tuple(origins[index][0] for index in face)
           for face, owners in zip(flat_faces, coverage, strict=True) if owners == [0]]
    count = len(locations)
    vertices = [_plane_point(axis_x, caster, height, depth, side)
                for height in (crown_height - .0045, crown_height + .008)
                for depth, side in locations]
    faces = [tuple(reversed(face)) for face in cap]
    faces.extend(tuple(i + count for i in face) for face in cap)
    for loop_index, loop in enumerate(loops):
        for a, b in zip(loop, [*loop[1:], loop[0]]):
            wall = (a, b, b + count, a + count)
            faces.append(tuple(reversed(wall)) if loop_index else wall)
    v.mesh("Steering stem | cast fork bridge and clamp sockets 53219-K0L-D00", vertices, faces,
           "black_satin", smooth=True)


def build_steering_stem(v, axis_x, caster, crown_height, fork_offset):
    """Add the rotating half of F-10 while retaining the existing caster and bearings' axis."""
    _cast_yoke(v, axis_x, caster, crown_height, fork_offset)
    _axial_part(v, "Steering stem | stepped stem shaft 53219-K0L-D00", axis_x, caster,
                ((crown_height - .005, .009), (crown_height + .007, .013),
                 (.799, .0134), (.818, .0125), (.880, .0125),
                 (.900, .0122), (.925, .011), (.970, .0105), (.982, .0100)), "steel", solid=True)
    _axial_part(v, "Steering stem | bottom cone 53212-250-010", axis_x, caster,
                ((.798, .01265), (.798, .0182), (.801, .0182), (.806, .01565),
                 (.811, .0154), (.811, .01265)), "steel")
    _axial_part(v, "Steering stem | bottom dust seal 53214-250-000", axis_x, caster,
                ((.789, .0137), (.789, .0245), (.794, .0245), (.797, .0227), (.797, .0137)), "trim")
    _axial_part(v, "Steering stem | dust seal washer 53215-KPL-900", axis_x, caster,
                ((.786, .0138), (.786, .0244), (.789, .0244), (.789, .0138)), "steel")
    _ball_set(v, "Steering stem | lower bearing balls 06531-KEM-P00 (19)", axis_x, caster,
              .8065, .0181, .00216, 19)
    _ball_set(v, "Steering stem | upper bearing balls 06530-KEM-P00 (26)", axis_x, caster,
              .8958, .0178, .00170, 26)
    _axial_part(v, "Steering stem | top cone 53211-KEM-900", axis_x, caster,
                ((.889, .01235), (.889, .0153), (.895, .0157),
                 (.902, .0185), (.907, .0185), (.907, .01235)), "steel")
    _axial_part(v, "Steering stem | stem locknut 50306-KPL-900", axis_x, caster,
                ((.9073, .01135), (.9073, .0184), (.909, .020), (.914, .020),
                 (.9160, .0180), (.9160, .01135)), "steel", segments=6)
    for side in (-1, 1):
        for height in (crown_height - .004, crown_height + .004):
            # Recess the bolt heads in the cast ears inside the fork envelope.
            x, _, z = _plane_point(axis_x, caster, height, .051, 0)
            v.ring("Steering stem | fork clamp flange bolt 90101-KVT-D00",
                   (x, side * .068, z), [(-.0045, .0042), (.0014, .0042)],
                   "steel", axis="front", segments=6)

