"""Localized sheet-metal profiles with geometric depth and feathered edges."""
from dataclasses import dataclass
import math

import bmesh
from mathutils import Vector


@dataclass(frozen=True)
class Pressing:
    part: str
    finish: str
    x: float
    z: float
    length: float
    height: float
    depth: float
    minimum_side: float
    incline: float = 0
    side: int = 0
    name: str = "Pressed side panel"
    seams: tuple[float, ...] = ()

    def coordinate(self, point):
        u = (point.x - self.x) / self.length
        v = (point.z - self.z - self.incline * (point.x - self.x)) / self.height
        return math.hypot(u, v)


PRESSINGS = {
    "premier-padmini": (
        Pressing("Door_RL_Mesh", "Exterior | weathered black enamel", -.70, .60, .172, .092,
                 .0034, .699, incline=.06, side=1, name="Shallow used taxi rear-door ripple"),
    ),
    "wagonr-taxi": (
        Pressing("Hatchback", "Hatchback_Finish_00", .22, .705, .45, .090, .0042,
                 .758, incline=.017, name="Mid-door pressed contour"),
    ),
    "ertiga-tour-m": (
        Pressing("ErtigaTourM", "ErtigaTourM_BodyEnamel", -.23, .905, .95, .093, .010,
                 .825, incline=-.030, name="Sloping door shoulder contour",
                 seams=(-.104,)),
    ),
    "tata-ace-gold": (
        Pressing("TataAceGold", "TataAceGold_BodyEnamel", -.82, .889, .92, .052, .0054,
                 .726, name="Low-deck pressed sideboard channel"),
    ),
    "mahindra-thar": (
        Pressing("Body", "aiStandardSurface21SG", -.192, .853, .37, .126, .0049,
                 .786, incline=.01, name="Front-door shallow stamped inset"),
    ),
}


def depth_at(pressing, point):
    radius = pressing.coordinate(point)
    if radius >= 1:
        return 0.0
    core = (1 - radius ** 2) ** 3
    lip = .16 * math.exp(-((radius - .69) / .15) ** 2) * (1 - radius ** 2) ** 2
    # The existing folded lip and door jamb have a deliberate narrow gap.
    # Ease the stamping into those fixed boundaries without moving the gap.
    seam_distance = min((abs(point.x - seam) for seam in pressing.seams), default=1.0)
    weight = min(1.0, max(0.0, (seam_distance - .033) / .092))
    return pressing.depth * (core - lip) * weight * weight * (3.0 - 2.0 * weight)


def deform(obj, pressing):
    material_ids = {index for index, slot in enumerate(obj.material_slots)
                    if slot.material and slot.material.name == pressing.finish}
    if not material_ids or obj.data.shape_keys:
        return None
    local = obj.matrix_world
    inverse = local.to_3x3().inverted()
    mesh = bmesh.new()
    mesh.from_mesh(obj.data)
    mesh.faces.ensure_lookup_table()
    # Keep imported smooth normals through subdivision. Imported door panels
    # contain deliberate split vertices at UV seams and between paint regions.
    labels = ("_press_nx", "_press_ny", "_press_nz")
    normal_layers = [mesh.loops.layers.float.new(label) for label in labels]
    corner_normals = obj.data.corner_normals
    for polygon in obj.data.polygons:
        original = {obj.data.loops[i].vertex_index: corner_normals[i].vector
                    for i in polygon.loop_indices}
        for loop in mesh.faces[polygon.index].loops:
            for channel, layer in enumerate(normal_layers):
                loop[layer] = original[loop.vert.index][channel]

    def eligible(point):
        return abs(point.y) >= pressing.minimum_side and point.y * pressing.side >= 0

    # Subdivide only the part of the painted surface surrounding a depression.
    # Interpolation keeps the original UVs and any door vertex-group weights.
    for limit in (.085, .042, .026):
        edges = []
        for edge in mesh.edges:
            if not edge.link_faces or any(face.material_index not in material_ids for face in edge.link_faces):
                continue
            first, last = (local @ vertex.co for vertex in edge.verts)
            if (first - last).length <= limit or first.y * last.y <= 0:
                continue
            if any(eligible(point) and pressing.coordinate(point) < 1.18
                   for point in (first, last, (first + last) * .5)):
                edges.append(edge)
        if edges:
            bmesh.ops.subdivide_edges(mesh, edges=edges, cuts=1, use_grid_fill=True)

    affected = 0
    maximum = 0.0
    for vert in mesh.verts:
        if not any(face.material_index in material_ids for face in vert.link_faces):
            continue
        point = local @ vert.co
        if not eligible(point):
            continue
        shift = depth_at(pressing, point)
        if abs(shift) < .000025:
            continue
        vert.co += inverse @ Vector((0, -math.copysign(1, point.y) * shift, 0))
        affected += 1
        maximum = max(maximum, abs(shift))
    if not affected:
        mesh.free()
        return None
    mesh.normal_update()
    mesh.to_mesh(obj.data)
    mesh.free()
    obj.data.update()
    attributes = [obj.data.attributes[label] for label in labels]
    to_world_normal = inverse.transposed()
    to_local_normal = local.to_3x3().transposed()
    restored = []
    for loop in obj.data.loops:
        point = local @ obj.data.vertices[loop.vertex_index].co
        normal = Vector([attribute.data[loop.index].value for attribute in attributes])
        if normal.length > 0.01 and eligible(point):
            normal = to_world_normal @ normal.normalized()
            step = .0006
            dx = Vector((step, 0, 0))
            dz = Vector((0, 0, step))
            fac = math.copysign(1, point.y) * normal.y / (2 * step)
            normal.x += fac * (depth_at(pressing, point + dx) - depth_at(pressing, point - dx))
            normal.z += fac * (depth_at(pressing, point + dz) - depth_at(pressing, point - dz))
            normal = to_local_normal @ normal
        restored.append(normal.normalized())
    obj.data.normals_split_custom_set(restored)
    for attribute in reversed(attributes):
        obj.data.attributes.remove(attribute)
    return {"zone": pressing.name, "object": obj.name, "finish": pressing.finish,
            "local_surface_vertices": affected, "maximum_surface_displacement_mm": round(maximum * 1000, 2),
            "source_side": "both" if pressing.side == 0 else "left"}
    

def refine_metal(model, objects):
    changes = []
    for pressing in PRESSINGS.get(model, ()):
        obj = next((item for item in objects if item.name == pressing.part), None)
        if obj is None:
            continue
        result = deform(obj, pressing)
        if result:
            changes.append(result)
    return changes
