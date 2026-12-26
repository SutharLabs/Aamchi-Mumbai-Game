"""Conform a measured wiper blade and sprung arm to the actual windshield mesh."""
import math

from mathutils import Vector
from mathutils.bvhtree import BVHTree

from mechanisms import attach, clusters, spin, swing
from revise_vehicles import mesh_object


def windshield_surface(glass):
    coordinates = [glass.matrix_world @ v.co for v in glass.data.vertices]
    for low, high, indices in clusters(glass):
        if low[0] > .2 and low[1] < -.4 and high[1] > .4 and high[2] > 1.45:
            faces = [tuple(glass.data.polygons[index].vertices) for index in indices]
            return BVHTree.FromPolygons(coordinates, faces)
    raise RuntimeError(f"No central windshield panel found in {glass.name}")


def at_glass(surface, guide):
    point, normal, _, _ = surface.ray_cast(Vector((2.5, guide.y, guide.z)), Vector((-1, 0, 0)))
    if point is None:
        raise RuntimeError(f"Wiper would leave the windshield at {guide.y:.3f}, {guide.z:.3f} m")
    if normal.x < 0:
        normal.negate()
    return point, normal


def frames_for_sweep():
    out = [(frame, (frame - 1) / 16) for frame in range(1,18)]
    back = [(frame, (33 - frame) / 16) for frame in range(18,34)]
    return out + back + [(34,0.0)]


def flex_values(obj, clip, poses):
    blocks = [obj.shape_key_add(name="Parked section")]
    for step, points in enumerate(poses[1:], 1):
        key = obj.shape_key_add(name=f"Glass contact {step}", from_mix=False)
        for vertex, position in zip(key.data, points, strict=True):
            vertex.co = position
        blocks.append(key)
    for frame, fraction in frames_for_sweep():
        offset = fraction * (len(blocks) - 1)
        for index, key in enumerate(blocks[1:], 1):
            key.value = max(0.0, 1.0 - abs(offset - index))
            key.keyframe_insert(data_path="value", frame=frame)
    for key in blocks[1:]:
        key.value = 0
    animation = obj.data.shape_keys.animation_data
    action = animation.action
    action.name = clip + " | " + obj.name
    track = animation.nla_tracks.new()
    track.name = clip
    track.strips.new(clip,1,action)
    animation.action = None


def make_wiper(label, surface, collection, mat, pivot, axis, clip, parked_y,
               parked_z, blade_length, sweep, primary=0.5):
    center = pivot.location.copy()
    # Work in tangential y/z first. The outermost windshield face defines
    # the true x coordinate of each contact section.
    guides = [Vector((center.x-.033, parked_y + (i/30-.5)*blade_length, parked_z)) for i in range(31)]
    sections = ((-.0008,.00135),(.0008,.00135),(.0032,.005),(.0027,.0093),
                (-.0027,.0093),(-.0032,.005))
    arm_sections = ((-.009,-.003),(.009,-.003),(.009,.003),(-.009,.003))
    arm_nodes = (0,.18,.39,.61,.84,1)
    blade_poses, arm_poses = [], []
    for i in range(9):
        rotation = spin(axis,sweep*i/8)
        inverse = rotation.inverted()
        projected = [at_glass(surface,center+rotation@(guide-center)) for guide in guides]
        blade = []
        for j, (point, normal) in enumerate(projected):
            tangent = (projected[min(j+1,30)][0] - projected[max(j-1,0)][0]).normalized()
            side = tangent.cross(normal).normalized()
            for width, offset in sections:
                world = point + side*width + normal*offset
                blade.append(center + inverse @ (world - center))
        blade_poses.append(blade)
        point, normal = projected[round(primary*30)]
        coupling = point + normal*.011
        direction = (coupling-center).normalized()
        side = direction.cross(normal).normalized()
        top = side.cross(direction).normalized()
        arm = []
        for fraction in arm_nodes:
            point = center.lerp(coupling, fraction) + top*(.020*math.sin(math.pi*fraction))
            narrowing = 1-.63*fraction
            for width, height in arm_sections:
                world = point + side*(width*narrowing) + top*height
                arm.append(center + inverse @ (world - center))
        arm_poses.append(arm)

    def shaped(name, poses, width, material):
        count = len(poses[0]) // width
        faces = [tuple(reversed(range(width)))]
        for index in range(count - 1):
            a, b = index * width, (index+1) * width
            for v in range(width):
                next_v = (v+1) % width
                faces.append((a+v,a+next_v,b+next_v,b+v))
        faces.append(tuple(range((count-1)*width,count*width)))
        obj = mesh_object(name,collection,material,poses[0],faces)
        for face in obj.data.polygons[1:-1]:
            face.use_smooth = True
        attach(obj,pivot)
        flex_values(obj,clip,poses)
        return obj

    shaped(label+" rubber blade contact strip",blade_poses,len(sections),mat["rubber"])
    shaped(label+" sprung steel arm",arm_poses,len(arm_sections),mat["steel"])
    swing(pivot,clip,axis,[(frame,position*sweep) for frame,position in frames_for_sweep()])

