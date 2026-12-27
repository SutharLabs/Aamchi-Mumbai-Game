"""Finish the cream belt and fit the BEST roundels to the side body panels."""

import bpy
from mathutils import Vector

from best_k7_wheels import ARCH_PROFILE, world_mesh_tree


BELT_FINISH = "K7 / cream livery stripe"
CREAM_LINEAR = (.70, .686, .624, 1.0)
REAR_BADGE_CENTER_X_M = -2.990


def fit_k7_livery_stripe():
    """Give the thin painted band a single pigment without sampled metal maps."""
    stripe = bpy.data.materials.get(BELT_FINISH)
    if stripe is None:
        stripe = bpy.data.materials.new(BELT_FINISH)
        stripe.use_nodes = True
        stripe.diffuse_color = CREAM_LINEAR
        shader = stripe.node_tree.nodes["Principled BSDF"]
        shader.inputs["Base Color"].default_value = CREAM_LINEAR
        shader.inputs["Metallic"].default_value = 0.0
        shader.inputs["Roughness"].default_value = .79
        shader.inputs["Specular IOR Level"].default_value = .22

    bands = []
    for obj in bpy.context.scene.objects:
        if obj.type != "MESH" or not obj.name.startswith("Silver belt stripe"):
            continue
        if obj.data.users > 1:
            obj.data = obj.data.copy()
        for slot in obj.material_slots:
            slot.material = stripe
        bands.append(obj.name)
    if len(bands) < 2:
        raise ValueError("Expected the BEST livery stripe on both sides.")
    return {"finish": BELT_FINISH, "linear_base_color": CREAM_LINEAR, "panels": sorted(bands)}


def fit_k7_side_best_badges():
    """Move each side badge and its lettering as a group onto the rear panel."""
    skins = [obj for obj in bpy.context.scene.objects if obj.name.startswith("Contoured rocker, doors and fenders")]
    report = {}
    for side, name in ((1, "curb"), (-1, "traffic")):
        exterior = Vector((0, side, 0))
        members = []
        for obj in bpy.context.scene.objects:
            if obj.type != "MESH" or not (obj.name.startswith("Side BEST roundel") or
                                          obj.name.split(".", 1)[0] == "BEST"):
                continue
            xyz = [obj.matrix_world @ vertex.co for vertex in obj.data.vertices]
            if xyz and max(p.x for p in xyz) < 0 and min(side * p.y for p in xyz) > 1:
                members.append((obj, xyz))
        if len(members) != 3:
            raise ValueError(f"Expected a seated BEST badge, ring and lettering on the {name} side.")
        ring = next(points for obj, points in members if obj.name.startswith("Side BEST roundel ring"))
        center_before = (min(p.x for p in ring) + max(p.x for p in ring)) * .5
        offset_x = REAR_BADGE_CENTER_X_M - center_before
        back = min(side * p.y for _, points in members for p in points)
        skin = next((obj for obj in skins if (obj.matrix_world @ obj.data.vertices[0].co).y * side > 0), None)
        if skin is None:
            raise ValueError(f"No painted body panel for the {name} badge.")
        skin_tree = world_mesh_tree(skin)
        axle = bpy.data.objects["RearLeftWheel pivot" if side > 0 else "RearRightWheel pivot"].matrix_world.translation
        nearest = float("inf")
        for obj, points in members:
            inverse = obj.matrix_world.inverted_safe()
            if obj.data.users > 1:
                obj.data = obj.data.copy()
            for vertex, point in zip(obj.data.vertices, points, strict=True):
                p = Vector((point.x + offset_x, side * 1.39, point.z))
                hit = skin_tree.ray_cast(p, -exterior, .32)[0]
                if hit is None:
                    raise ValueError(f"The {name} BEST badge has no backing panel.")
                # Keep the existing order of the layers and bury the rear face a little.
                depth = .65 * (side * point.y - back) - .0015
                vertex.co = inverse @ (hit + exterior * depth)
                nearest = min(nearest, (Vector((p.x - axle.x, p.z - axle.z))).length)
            obj.data.update()
        clearance = nearest - max(radius for radius, _ in ARCH_PROFILE)
        if clearance <= .012:
            raise ValueError(f"The {name} BEST badge reaches the wheel arch.")
        report[name] = {"center_x_m": REAR_BADGE_CENTER_X_M,
                        "rearward_shift_mm": round(-offset_x * 1000, 1),
                        "closest_to_arch_mm": round(clearance * 1000, 1)}
    bpy.context.view_layer.update()
    return report
