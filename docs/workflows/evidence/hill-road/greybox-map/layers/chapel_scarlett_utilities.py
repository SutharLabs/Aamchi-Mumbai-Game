"""Restore the pole and cable loops photographed between Cordelier’s and Scarlett Heritage."""

import math

from chapel_timber_site import FRONT_INWARD, FRONT_TANGENT, point_xz


POLE_XZ = point_xz(-1.12, -3.22)


def build(collection):
    import bmesh
    from mathutils import Vector

    from L2_facades import Bucket, Frame, M, WEA
    from L3_props import tube
    from bandra_mural_and_alley_kit import append_catenary_cable
    from common import obj_from_bm
    from solid_architecture import mark_closed_solid

    x, z = POLE_XZ
    lean = (.19, .11)

    def center(height):
        portion = height / 7.7
        return Vector((x + lean[0] * portion, -z + lean[1] * portion, height))

    pole_mat = M("chapel_scarlett_pole_cement", (.51, .46, .37), .91, **WEA)
    pole_mesh = bmesh.new()
    uv = pole_mesh.loops.layers.uv.verify()
    tube(pole_mesh, uv, [center(height) for height in (.045, .36, 7.70)],
         [.122, .120, .068], 12, 0, vlen=3.4, cap_top=True)
    bmesh.ops.holes_fill(pole_mesh, edges=[edge for edge in pole_mesh.edges if edge.is_boundary])
    pole = mark_closed_solid(obj_from_bm(pole_mesh, "V1_ScarlettUtilityPole", collection, [pole_mat]))

    wire_mat = M("chapel_scarlett_black_utility_cable", (.075, .073, .064), .87)
    wire_mesh = bmesh.new()
    uv = wire_mesh.loops.layers.uv.verify()
    tangent = Vector((FRONT_TANGENT[0], -FRONT_TANGENT[1], 0))
    outward = Vector((-FRONT_INWARD[0], FRONT_INWARD[1], 0))
    for slot, (radius, height, phase) in enumerate(((.34, 5.62, .53), (.43, 5.34, 1.03), (.30, 5.11, 1.77))):
        start = center(height) + outward * (.14 + slot * .022) + tangent * (.19 + slot * .058)
        cable = []
        for i in range(66):
            fraction = i / 65
            angle = phase + fraction * 1.83 * math.tau
            point = start + tangent * (radius * math.cos(angle) + .12 * fraction)
            point.z += radius * math.sin(angle) - .08 * fraction
            point += outward * (.057 * fraction)
            cable.append(point)
        tube(wire_mesh, uv, cable, [.010] * len(cable), 5, 0, vlen=2.8)

    for station, depth, height, sag in ((-4.66, .60, 5.78, .24), (3.70, .33, 6.40, .42),
                                        (6.65, .46, 7.20, .36), (8.19, .49, 6.51, .28)):
        target_x, target_z = point_xz(station, depth)
        append_catenary_cable(wire_mesh, uv, center(6.08 + .14 * (height - 5.75)),
                              (target_x, -target_z, height), sag, .0095, 0, segs=15)
    wires = obj_from_bm(wire_mesh, "V1_ScarlettUtilityCables", collection, [wire_mat])
    wires["bandra_section"] = "architecture"

    iron = Bucket("V1_ScarlettUtilityBrackets", wire_mat)
    plate = Bucket("V1_ScarlettUtilityPlate", M("chapel_scarlett_pale_utility_plate", (.67, .59, .49), .90, **WEA))
    frame = Frame(POLE_XZ, FRONT_TANGENT, (-FRONT_INWARD[0], -FRONT_INWARD[1]))
    for height in (2.96, 5.55, 6.08):
        frame.box(iron, -.14, .20, height, height + .036, -.065, .142, "FKLRTB")
    frame.box(plate, -.26, .20, 2.43, 2.99, .129, .152, "FKLRTB")
    frame.box(iron, -.29, .43, 6.11, 6.179, -.03, .20, "FKLRTB")
    details = [bucket.build(collection) for bucket in (iron, plate)]
    for obj in details:
        obj["bandra_section"] = "architecture"
    return [pole, wires, *details]
