"""Geometry selection, pivots and baked mechanism tracks shared by the two cars."""
from collections import defaultdict
import math

import bmesh
import bpy
from mathutils import Quaternion, Vector


def clusters(obj):
    """Find discrete imported parts across UV and normal splits."""
    coordinates = [obj.matrix_world @ vertex.co for vertex in obj.data.vertices]
    root = list(range(len(coordinates)))
    by_position = {}
    def representative(index):
        while root[index] != index:
            root[index] = root[root[index]]
            index = root[index]
        return index

    def join(a, b):
        root[representative(a)] = representative(b)

    for n, point in enumerate(coordinates):
        key = tuple(round(v, 5) for v in point)
        if key in by_position:
            join(n, by_position[key])
        else:
            by_position[key] = n
    for edge in obj.data.edges:
        join(*edge.vertices)
    grouped = defaultdict(list)
    for face in obj.data.polygons:
        grouped[representative(face.vertices[0])].append(face)
    for faces in grouped.values():
        points = [coordinates[i] for i in {i for f in faces for i in f.vertices}]
        low = [min(p[i] for p in points) for i in range(3)]
        high = [max(p[i] for p in points) for i in range(3)]
        yield low, high, {face.index for face in faces}


def attach(obj, parent):
    world = obj.matrix_world.copy()
    obj.parent = parent
    obj.matrix_world = world
    return obj


def selection(obj, rule):
    return set().union(*(indices for a, b, indices in clusters(obj) if rule(a, b, len(indices))))


def keep(mesh, indices):
    built = bmesh.new()
    built.from_mesh(mesh)
    rejected = [polygon for polygon in built.faces if polygon.index not in indices]
    bmesh.ops.delete(built, geom=rejected, context="FACES")
    built.to_mesh(mesh)
    built.free()
    mesh.update()


def split(obj, rule, name, collection, parent=None):
    retained = selection(obj, rule)
    if not retained:
        return None
    if len(retained) == len(obj.data.polygons):
        obj.name = name
        piece = obj
    else:
        piece = obj.copy()
        piece.data = obj.data.copy()
        piece.name = name
        collection.objects.link(piece)
        keep(piece.data, retained)
        keep(obj.data, set(range(len(obj.data.polygons))) - retained)
    if parent:
        attach(piece, parent)
    return piece


def discard(obj, rule):
    affected = selection(obj, rule)
    if affected:
        if len(affected) == len(obj.data.polygons):
            bpy.data.objects.remove(obj, do_unlink=True)
        else:
            keep(obj.data, set(range(len(obj.data.polygons))) - affected)
    return len(affected)


def new_pivot(name, coords, collection, parent=None):
    obj = bpy.data.objects.new(name, None)
    collection.objects.link(obj)
    obj.empty_display_type = "ARROWS"
    obj.empty_display_size = .11
    obj.location = coords
    bpy.context.view_layer.update()
    if parent:
        attach(obj, parent)
    return obj


def spin(axis, degrees):
    direction = Vector(axis).normalized()
    angle = math.radians(degrees) * .5
    sine = math.sin(angle)
    return Quaternion((math.cos(angle), direction.x*sine, direction.y*sine, direction.z*sine))


def identity():
    return Quaternion((1, 0, 0, 0))


def animation(obj, label, samples):
    """Bake a Blender NLA track and restore the saved neutral transform."""
    neutral = (obj.location.copy(), obj.rotation_quaternion.copy(), obj.scale.copy())
    obj.rotation_mode = "QUATERNION"
    obj.animation_data_create()
    previous = None
    for frame, loc, rotation, scale in samples:
        rotation = rotation.copy()
        if previous is not None and previous.dot(rotation) < 0:
            rotation.negate()
        previous = rotation
        obj.location = loc
        obj.rotation_quaternion = rotation
        obj.scale = scale
        obj.keyframe_insert(data_path="location", frame=frame, group="Part coordinate")
        obj.keyframe_insert(data_path="rotation_quaternion", frame=frame, group="Part coordinate")
        obj.keyframe_insert(data_path="scale", frame=frame, group="Part coordinate")
    action = obj.animation_data.action
    action.name = label + " | " + obj.name
    track = obj.animation_data.nla_tracks.new()
    track.name = label
    track.strips.new(label, int(action.frame_range.x), action)
    obj.animation_data.action = None
    obj.location, obj.rotation_quaternion, obj.scale = neutral
    return track


def swing(obj, label, axis, frames):
    rest = obj.location.copy()
    return animation(obj, label, [(f, rest, spin(axis, angle), obj.scale.copy()) for f,angle in frames])


def translate(obj, label, increments):
    rest = obj.location.copy()
    return animation(obj, label, [(f, rest+Vector(move), identity(), obj.scale.copy())
                                  for f,move in increments])


def clip_pose(scene, names, frame):
    tracks = [track for obj in scene.objects for binding in (obj,getattr(obj.data,"shape_keys",None))
              if binding is not None and binding.animation_data is not None
              for track in binding.animation_data.nla_tracks]
    # Reset previously evaluated channels before selecting a different clip.
    # Muting an NLA track by itself can leave the transform at its last pose.
    for track in tracks:
        track.mute = False
    scene.frame_set(1)
    bpy.context.view_layer.update()
    for track in tracks:
        track.mute = track.name not in names
    scene.frame_set(frame)
    bpy.context.view_layer.update()
