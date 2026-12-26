"""Meter-scale original geometry and finishes for the Royal Enfield Bullet study."""
import math

import bmesh
import bpy
from mathutils import Matrix, Vector


class BulletArt:
    def __init__(self):
        self.groups = {}
        self.materials = {}
        for key, color, metallic, roughness in (
            ("paint", (.013, .016, .019), .25, .235),
            ("frame", (.017, .019, .021), .15, .39),
            ("rubber", (.022, .023, .023), 0, .81),
            ("tread", (.016, .017, .017), 0, .84),
            ("chrome", (.67, .69, .72), .96, .20),
            ("steel", (.34, .37, .39), .78, .31),
            ("iron", (.085, .095, .102), .55, .45),
            ("alloy", (.52, .54, .55), .78, .32),
            ("gold", (.76, .43, .115), .63, .32),
            ("amber", (.65, .205, .014), .08, .24),
            ("red_lens", (.39, .016, .024), .03, .235),
            ("clear", (.52, .57, .59), .42, .20),
            ("black", (.009, .012, .014), .10, .51),
            ("leather", (.010, .0095, .009), 0, .64),
            ("white", (.73, .71, .64), .03, .40),
        ):
            self.material(key, color, metallic, roughness)
        coat = self.materials["paint"].node_tree.nodes.get("Principled BSDF")
        coat.inputs["Coat Weight"].default_value = .37
        coat.inputs["Coat Roughness"].default_value = .22
        for key, bump, seed in (("leather", .115, 19), ("rubber", .07, 26), ("tread", .045, 12)):
            self.grain(self.materials[key], bump, seed)

    def material(self, key, color, metallic=0, roughness=.45):
        if key in self.materials:
            return self.materials[key]
        finish = bpy.data.materials.new(key.replace("_", " ").title())
        finish.use_nodes = True
        shader = finish.node_tree.nodes.get("Principled BSDF")
        shader.inputs["Base Color"].default_value = (*color[:3], 1)
        shader.inputs["Metallic"].default_value = metallic
        shader.inputs["Roughness"].default_value = roughness
        finish.diffuse_color = (*color[:3], 1)
        finish.metallic = metallic
        finish.roughness = roughness
        self.materials[key] = finish
        return finish

    @staticmethod
    def grain(finish, strength, seed):
        import numpy as np

        size = 128
        rng = np.random.default_rng(seed)
        height = rng.normal(size=(size, size))
        height += .47 * np.roll(height, 1, axis=0)
        du = (np.roll(height, 1, axis=1) - np.roll(height, -1, axis=1)) * strength
        dv = (np.roll(height, 1, axis=0) - np.roll(height, -1, axis=0)) * strength
        length = np.sqrt(du * du + dv * dv + 1)
        rgba = np.stack((.5 + .5 * du / length, .5 + .5 * dv / length,
                         .5 + .5 / length, np.ones_like(height)), axis=-1)
        image = bpy.data.images.new(finish.name + " Grain Normal", width=size, height=size)
        image.colorspace_settings.name = "Non-Color"
        image.pixels.foreach_set(rgba.ravel().astype("float32"))
        image.pack()
        tree = finish.node_tree
        texture = tree.nodes.new("ShaderNodeTexImage")
        texture.image = image
        bump = tree.nodes.new("ShaderNodeNormalMap")
        tree.links.new(texture.outputs["Color"], bump.inputs["Color"])
        tree.links.new(bump.outputs["Normal"], tree.nodes.get("Principled BSDF").inputs["Normal"])

    def place(self, item, material, group):
        # Blender primitives use "UVMap" by default. A shared name keeps their
        # actual UVs in the first channel when the exported assemblies are joined.
        if item.data.uv_layers:
            item.data.uv_layers[0].name = "Surface"
        else:
            self.surface_uvs(item.data)
        if group not in self.groups:
            collection = bpy.data.collections.new(group)
            bpy.context.scene.collection.children.link(collection)
            self.groups[group] = collection
        target = self.groups[group]
        if target not in item.users_collection:
            target.objects.link(item)
        for old in tuple(item.users_collection):
            if old != target:
                old.objects.unlink(item)
        item.data.materials.append(self.materials[material] if isinstance(material, str) else material)
        return item

    def mesh(self, name, verts, faces, material, group="Body", smooth=True):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(verts, [], faces)
        edit = bmesh.new()
        edit.from_mesh(mesh)
        bmesh.ops.recalc_face_normals(edit, faces=list(edit.faces))
        edit.to_mesh(mesh)
        edit.free()
        for face in mesh.polygons:
            face.use_smooth = smooth
        item = bpy.data.objects.new(name, mesh)
        return self.place(item, material, group)

    @staticmethod
    def surface_uvs(mesh):
        mesh.update()
        uv = mesh.uv_layers.new(name="Surface")
        for face in mesh.polygons:
            normal = face.normal
            primary = max(range(3), key=lambda axis: abs(normal[axis]))
            u, v = ((1, 2), (0, 2), (0, 1))[primary]
            for index in face.loop_indices:
                vertex = mesh.vertices[mesh.loops[index].vertex_index].co
                uv.data[index].uv = (vertex[u] * 6, vertex[v] * 6)

    @staticmethod
    def bevel(item, width):
        if width <= 0:
            return
        bevel = item.modifiers.new("Machined radii", "BEVEL")
        bevel.width = width
        bevel.segments = 3
        normals = item.modifiers.new("Weighted normals", "WEIGHTED_NORMAL")
        normals.keep_sharp = True

    def box(self, name, loc, size, material, bevel=.008, group="Body", rotation=(0, 0, 0)):
        bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
        item = bpy.context.object
        item.name = name
        item.scale = size
        item.rotation_euler = rotation
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        self.bevel(item, bevel)
        return self.place(item, material, group)

    def cylinder(self, name, start, end, radius, material, sides=48, bevel=.001, group="Body"):
        start, end = Vector(start), Vector(end)
        direction = end - start
        bpy.ops.mesh.primitive_cylinder_add(vertices=sides, radius=radius, depth=direction.length,
                                           location=(start + end) / 2)
        item = bpy.context.object
        item.name = name
        item.rotation_euler = direction.to_track_quat("Z", "Y").to_euler()
        for face in item.data.polygons:
            face.use_smooth = len(face.vertices) == 4
        self.bevel(item, bevel)
        return self.place(item, material, group)

    def sphere(self, name, loc, radii, material, group="Body", segments=48, rings=24):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=segments, ring_count=rings, location=loc)
        item = bpy.context.object
        item.name = name
        item.scale = radii
        for face in item.data.polygons:
            face.use_smooth = True
        return self.place(item, material, group)

    def tube(self, name, points, radius, material, group="Body", cyclic=False, sides=12):
        points = [Vector(point) for point in points]
        vertices, faces = [], []
        last_normal = None
        for i, point in enumerate(points):
            before = points[(i - 1) % len(points)] if cyclic else points[max(0, i - 1)]
            after = points[(i + 1) % len(points)] if cyclic else points[min(len(points) - 1, i + 1)]
            tangent = (after - before).normalized()
            if last_normal is None:
                normal = tangent.cross(Vector((0, 1, 0)))
                if normal.length < .01:
                    normal = tangent.cross(Vector((0, 0, 1)))
            else:
                normal = last_normal - tangent * tangent.dot(last_normal)
                if normal.length < .01:
                    normal = tangent.cross(Vector((0, 1, 0)))
                    if normal.length < .01:
                        normal = tangent.cross(Vector((0, 0, 1)))
            normal.normalize()
            lateral = tangent.cross(normal)
            width = radius if isinstance(radius, (float, int)) else radius[i]
            for j in range(sides):
                angle = math.tau * j / sides
                vertices.append(point + width * (math.cos(angle) * normal + math.sin(angle) * lateral))
            last_normal = normal
        for i in range(len(points) if cyclic else len(points) - 1):
            for j in range(sides):
                a = i * sides
                b = ((i + 1) % len(points)) * sides
                k = (j + 1) % sides
                faces.append((a + j, a + k, b + k, b + j))
        if not cyclic:
            faces.extend((tuple(reversed(range(sides))), tuple(range(len(vertices) - sides, len(vertices)))))
        return self.mesh(name, vertices, faces, material, group)

    def torus(self, name, loc, major, minor, material, axis=(0, 0, 1), group="Body",
              steps=96, sides=12):
        rotation = Vector(axis).to_track_quat("Z", "Y").to_matrix()
        center = Vector(loc)
        points = [center + rotation @ Vector((major * math.cos(angle), major * math.sin(angle), 0))
                  for i in range(steps) for angle in (math.tau * i / steps,)]
        return self.tube(name, points, minor, material, group, cyclic=True, sides=sides)

    def letters(self, name, body, loc, size, material, basis, group="Body", depth=.00045):
        data = bpy.data.curves.new(name, "FONT")
        data.body = body
        data.align_x = "CENTER"
        data.align_y = "CENTER"
        data.size = size
        data.extrude = depth
        data.bevel_depth = .00013
        data.bevel_resolution = 2
        item = bpy.data.objects.new(name, data)
        bpy.context.scene.collection.objects.link(item)
        item.matrix_world = Matrix.Translation(loc) @ basis.to_4x4()
        bpy.ops.object.select_all(action="DESELECT")
        item.select_set(True)
        bpy.context.view_layer.objects.active = item
        bpy.ops.object.convert(target="MESH")
        return self.place(bpy.context.object, material, group)


def interpolate_sections(sections, samples=8):
    """Sample authored section profiles with cubic interpolation between stations."""
    for i in range(len(sections) - 1):
        a, b, c, d = (sections[max(0, i - 1)], sections[i], sections[i + 1],
                      sections[min(len(sections) - 1, i + 2)])
        for k in range(samples):
            t = k / samples
            yield (b[0] + (c[0] - b[0]) * t, *(
                .5 * (2 * y + (-x + z) * t + (2 * x - 5 * y + 4 * z - w) * t * t
                      + (-x + 3 * y - 3 * z + w) * t * t * t)
                for x, y, z, w in zip(a[1:], b[1:], c[1:], d[1:])
            ))
    yield sections[-1]
