"""Reusable Piece-by-Piece Realistic 3D Asset Workshop for Present-Day Mumbai / Bandra West.

Adapts the proven piece-by-piece Blender Python generator workflow from Arthur P L S Santos's
MIT-licensed `blender-object-bundle` (`rings.py`, `workshop.py`, `buried.py`, `measure.py`)
to photorealistic present-day Mumbai PBR game assets (real architectural proportions, crisp
chamfers, true carved straight-wall recesses, lathed cylinders/pipes, watertight manifold
verification, hidden-face culling, and automated 4-view studio turntable renders).

Core workflow rules:
  1. Reference first: measure real-life Mumbai dimensions in cm before authoring geometry.
  2. One parametric Python generator per reusable asset: numbers at the top, rebuilt cleanly.
  3. True 3D depth: stacked profile rings, straight-wall recesses (`recess()`), turned columns
     (`lathe()`), curved pipes (`tube()`), chamfered edges — NEVER flat 2D painted cards.
  4. Watertight check (`check_manifold`: open=0, non_manifold=0, extra=0) before buried-face
     cleanup (`remove_buried_faces`) and glTF 2.0 export.
  5. Studio 4-view Cycles turntable proof card reviewed side-by-side against real-life photos
     by independent reviewer models BEFORE integrating into the world map.
"""

import math
from pathlib import Path
import random

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree


CORNERS = (Vector((-1, -1)), Vector((1, -1)), Vector((1, 1)), Vector((-1, 1)))
BURIAL_RAY = Vector((0.31, 0.27, 0.91)).normalized()


def srgb_to_linear(hex_or_rgb):
    if isinstance(hex_or_rgb, str):
        h = hex_or_rgb.lstrip("#")
        rgb = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    else:
        rgb = list(hex_or_rgb[:3])
    return tuple(((x + 0.055) / 1.055) ** 2.4 if x > 0.04045 else x / 12.92 for x in rgb)


def make_pbr_material(name, base_color=(0.7, 0.7, 0.7), roughness=0.75, metallic=0.0,
                      tex_path=None, normal_path=None, normal_strength=0.45,
                      emission_color=None, emission_strength=0.0, alpha=1.0,
                      uv_scale=(1.0, 1.0)):
    """Create or update a clean Principled BSDF PBR material compatible with Cycles & glTF 2.0."""
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out_n = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out_n.inputs["Surface"])

    lin_col = srgb_to_linear(base_color) if isinstance(base_color, str) else tuple(base_color[:3])
    bsdf.inputs["Base Color"].default_value = (*lin_col, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if alpha < 0.999 and "Alpha" in bsdf.inputs:
        bsdf.inputs["Alpha"].default_value = alpha
    if emission_color is not None and emission_color != "FROM_TEX" and emission_strength > 0.0:
        ec = srgb_to_linear(emission_color) if isinstance(emission_color, str) else tuple(emission_color[:3])
        bsdf.inputs["Emission Color"].default_value = (*ec, 1.0)
        bsdf.inputs["Emission Strength"].default_value = emission_strength

    mapping = None
    if (tex_path or normal_path) and (uv_scale != (1.0, 1.0)):
        tc = nt.nodes.new("ShaderNodeTexCoord")
        mapping = nt.nodes.new("ShaderNodeMapping")
        mapping.inputs["Scale"].default_value = (uv_scale[0], uv_scale[1], 1.0)
        nt.links.new(tc.outputs["UV"], mapping.inputs["Vector"])

    if tex_path and Path(tex_path).is_file():
        img = bpy.data.images.load(str(tex_path), check_existing=True)
        img.pack()
        tex_n = nt.nodes.new("ShaderNodeTexImage")
        tex_n.image = img
        if mapping is not None:
            nt.links.new(mapping.outputs["Vector"], tex_n.inputs["Vector"])
        if lin_col == (1.0, 1.0, 1.0):
            nt.links.new(tex_n.outputs["Color"], bsdf.inputs["Base Color"])
        else:
            mix = nt.nodes.new("ShaderNodeMix")
            mix.data_type = "RGBA"
            mix.blend_type = "MULTIPLY"
            mix.inputs["Factor"].default_value = 1.0
            mix.inputs[7].default_value = (*lin_col, 1.0)
            nt.links.new(tex_n.outputs["Color"], mix.inputs[6])
            nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
        if emission_color == "FROM_TEX" and emission_strength > 0.0:
            nt.links.new(tex_n.outputs["Color"], bsdf.inputs["Emission Color"])
            bsdf.inputs["Emission Strength"].default_value = emission_strength

    if normal_path and Path(normal_path).is_file():
        nimg = bpy.data.images.load(str(normal_path), check_existing=True)
        nimg.colorspace_settings.name = "Non-Color"
        nimg.pack()
        ntex = nt.nodes.new("ShaderNodeTexImage")
        ntex.image = nimg
        if mapping is not None:
            nt.links.new(mapping.outputs["Vector"], ntex.inputs["Vector"])
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.inputs["Strength"].default_value = normal_strength
        nt.links.new(ntex.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    mat.diffuse_color = (*lin_col, 1.0)
    return mat


class MumbaiWorkshop:
    """Piece-by-piece realistic 3D bmesh builder with stacked chamfered rings, carved recesses,
    lathed profiles, curved tubes, automatic box-projected UVs, manifold checks, and buried-face culling.
    """

    def __init__(self, materials, seed=20261212):
        """`materials` is a list of `(slot_name, bpy.types.Material)` tuples."""
        self.bm = bmesh.new()
        self.uv = self.bm.loops.layers.uv.new("UVMap")
        self.materials = [m for _, m in materials]
        self.mat_idx = {name: i for i, (name, _) in enumerate(materials)}
        self.rng = random.Random(seed)

    def _slot(self, mat):
        return mat if isinstance(mat, int) else self.mat_idx[mat]

    def _apply_box_uv(self, faces, uv_scale=1.0):
        for f in faces:
            n = f.normal
            ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
            for loop in f.loops:
                co = loop.vert.co
                if az >= ax and az >= ay:
                    loop[self.uv].uv = (co.x * uv_scale, co.y * uv_scale)
                elif ax >= ay:
                    loop[self.uv].uv = (co.y * uv_scale, co.z * uv_scale)
                else:
                    loop[self.uv].uv = (co.x * uv_scale, co.z * uv_scale)

    def _paint(self, faces, mat, smooth=False, uv_scale=1.0):
        idx = self._slot(mat)
        for f in faces:
            f.material_index = idx
            f.smooth = smooth
        self.bm.normal_update()
        self._apply_box_uv(faces, uv_scale=uv_scale)
        return faces

    def mark(self):
        return set(self.bm.verts), set(self.bm.faces)

    def since(self, m):
        return set(self.bm.verts) - m[0], set(self.bm.faces) - m[1]

    def transform(self, verts, rot_deg=(0.0, 0.0, 0.0), pos=(0.0, 0.0, 0.0), pivot=(0.0, 0.0, 0.0)):
        R = Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix()
        piv = Vector(pivot)
        off = Vector(pos)
        for v in verts:
            v.co = R @ (v.co - piv) + piv + off
        return verts

    def ring(self, z, width, depth=None, chamfer=0.0, center=(0.0, 0.0)):
        hx = width * 0.5
        hy = (depth if depth is not None else width) * 0.5
        cx, cy = center
        c = min(chamfer, hx * 0.45, hy * 0.45)
        if c <= 1e-6:
            pts = [(k.x * hx, k.y * hy) for k in CORNERS]
        else:
            pts = [
                (-hx + c, -hy), (hx - c, -hy), (hx, -hy + c), (hx, hy - c),
                (hx - c, hy), (-hx + c, hy), (-hx, hy - c), (-hx, -hy + c),
            ]
        return [self.bm.verts.new((cx + x, cy + y, z)) for x, y in pts]

    def stack(self, profile, mat, default_chamfer=0.0, center=(0.0, 0.0), cap=True, smooth=False, uv_scale=1.0):
        """Build a stacked chamfered block from `[(z, width[, chamfer[, depth]]), ...]`."""
        m = self.mark()
        rings = []
        for p in profile:
            z, w = p[0], p[1]
            c = p[2] if len(p) > 2 else default_chamfer
            d = p[3] if len(p) > 3 else None
            rings.append(self.ring(z, w, d, c, center=center))
        for A, B in zip(rings[:-1], rings[1:]):
            n = len(A)
            assert n == len(B), f"Ring count mismatch ({n} vs {len(B)})"
            for k in range(n):
                self.bm.faces.new((A[k], A[(k + 1) % n], B[(k + 1) % n], B[k]))
        if cap:
            self.bm.faces.new(list(reversed(rings[0])))
            self.bm.faces.new(rings[-1])
        vs, fs = self.since(m)
        self._paint(fs, mat, smooth=smooth, uv_scale=uv_scale)
        return vs, fs

    def chamfer_box(self, center, size, mat, chamfer=0.0, rot_deg=(0.0, 0.0, 0.0),
                    taper_xy=(1.0, 1.0), uv_scale=1.0):
        """Chamfered 3D box centered at `center` with `(wx, dy, hz)` dimensions."""
        wx, dy, hz = size
        tx, ty = taper_xy
        vs, fs = self.stack(
            [(-hz * 0.5, wx, chamfer, dy), (hz * 0.5, wx * tx, chamfer * min(tx, ty), dy * ty)],
            mat, uv_scale=uv_scale,
        )
        self.transform(vs, rot_deg=rot_deg, pos=center)
        self._apply_box_uv(fs, uv_scale=uv_scale)
        return vs, fs

    def prism_xy(self, poly_xy, z0, z1, mat, smooth=False, uv_scale=1.0):
        """Extrude any 2D CCW polygon `(x, y)` vertically from `z0` to `z1` cleanly."""
        m = self.mark()
        bot = [self.bm.verts.new((x, y, z0)) for x, y in poly_xy]
        top = [self.bm.verts.new((x, y, z1)) for x, y in poly_xy]
        n = len(poly_xy)
        for k in range(n):
            self.bm.faces.new((bot[k], bot[(k + 1) % n], top[(k + 1) % n], top[k]))
        self.bm.faces.new(list(reversed(bot)))
        self.bm.faces.new(top)
        vs, fs = self.since(m)
        self._paint(fs, mat, smooth=smooth, uv_scale=uv_scale)
        return vs, fs

    def lathe(self, profile_zr, mat, sides=16, center=(0.0, 0.0), rot_deg=(0.0, 0.0, 0.0),
              cap=True, smooth=True, uv_scale=1.0):
        """Revolved cylindrical/turned profile `[(z, radius), ...]` (columns, bollards, handis, pots)."""
        m = self.mark()
        rings = []
        for z, rad in profile_zr:
            r = max(1e-4, rad)
            ring = [
                self.bm.verts.new((r * math.cos(math.tau * k / sides), r * math.sin(math.tau * k / sides), z))
                for k in range(sides)
            ]
            rings.append(ring)
        for A, B in zip(rings[:-1], rings[1:]):
            for k in range(sides):
                self.bm.faces.new((A[k], A[(k + 1) % sides], B[(k + 1) % sides], B[k]))
        if cap:
            self.bm.faces.new(list(reversed(rings[0])))
            self.bm.faces.new(rings[-1])
        vs, fs = self.since(m)
        self.transform(vs, rot_deg=rot_deg, pos=(center[0], center[1], 0.0))
        self._paint(fs, mat, smooth=smooth, uv_scale=uv_scale)
        return vs, fs

    def tube(self, points, radius, mat, sides=10, cap=True, smooth=True, uv_scale=1.0):
        """Sweep a closed circular tube along a 3D polyline (handrails, gooseneck lamps, arches, pipes)."""
        m = self.mark()
        pts = [Vector(p) for p in points]
        rings = []
        prev_u = None
        for i, p in enumerate(pts):
            if i == 0:
                tang = (pts[1] - pts[0]).normalized()
            elif i == len(pts) - 1:
                tang = (pts[-1] - pts[-2]).normalized()
            else:
                tang = ((pts[i] - pts[i - 1]).normalized() + (pts[i + 1] - pts[i]).normalized()).normalized()
            if prev_u is None:
                ref = Vector((1, 0, 0)) if abs(tang.x) < 0.85 else Vector((0, 1, 0))
                u = tang.cross(ref).normalized()
            else:
                u = (prev_u - tang * prev_u.dot(tang)).normalized()
            v = tang.cross(u).normalized()
            prev_u = u
            r = radius[i] if isinstance(radius, (list, tuple)) else radius
            rings.append([
                self.bm.verts.new(p + (u * math.cos(math.tau * s / sides) + v * math.sin(math.tau * s / sides)) * r)
                for s in range(sides)
            ])
        for A, B in zip(rings[:-1], rings[1:]):
            for s in range(sides):
                self.bm.faces.new((A[s], A[(s + 1) % sides], B[(s + 1) % sides], B[s]))
        if cap:
            self.bm.faces.new(list(reversed(rings[0])))
            self.bm.faces.new(rings[-1])
        vs, fs = self.since(m)
        self._paint(fs, mat, smooth=smooth, uv_scale=uv_scale)
        return vs, fs

    def bar(self, p0, p1, width, height, mat, chamfer=0.0, uv_scale=1.0):
        """Straight rectangular/chamfered structural strut connecting two 3D points `p0 -> p1`."""
        a, b = Vector(p0), Vector(p1)
        d = b - a
        length = d.length
        if length < 1e-5:
            return set(), set()
        vs, fs = self.stack([(0.0, width, chamfer, height), (length, width, chamfer, height)], mat, uv_scale=uv_scale)
        quat = Vector((0, 0, 1)).rotation_difference(d.normalized())
        R = quat.to_matrix()
        for v in vs:
            v.co = R @ v.co + a
        self._apply_box_uv(fs, uv_scale=uv_scale)
        return vs, fs

    def carved_panel_box(self, center, size, outer_mat, back_mat, frame_side=0.05, frame_tb=0.05,
                         recess_depth=0.06, chamfer=0.015, rot_deg=(0.0, 0.0, 0.0), front_uv_full=True,
                         both_sides=False):
        """Build a true 3D chamfered cabinet with a straight-walled carved inward recess on -Y (and optionally +Y).
        If `front_uv_full=True`, maps the recessed back panel cleanly to UV [0..1]x[0..1] for crisp signage/adverts!
        """
        wx, dy, hz = size
        hx, hy, hh = wx * 0.5, dy * 0.5, hz * 0.5
        m = self.mark()
        # Outer cabinet shell around the carved recess: left/right/top/bottom frame rails + solid rear backing!
        # Built cleanly with zero overlapping coincident faces.
        fw = frame_side
        fh = frame_tb
        rd = min(recess_depth, dy * 0.42 if both_sides else dy * 0.78)
        # Rear backing slab
        back_y0 = -hy + rd
        back_y1 = hy - (rd if both_sides else 0.0)
        self.chamfer_box((0.0, 0.5 * (back_y0 + back_y1), 0.0), (wx, back_y1 - back_y0, hz), outer_mat, chamfer=chamfer)
        # Front bezel perimeter framing the carved recess (-hy .. -hy + rd)
        sides_to_carve = (-1.0, 1.0) if both_sides else (-1.0,)
        back_faces = []
        for sgn in sides_to_carve:
            fy = sgn * (hy - rd * 0.5)
            # Top & bottom horizontal miter rails
            self.chamfer_box((0.0, fy, hh - fh * 0.5), (wx, rd, fh), outer_mat, chamfer=chamfer * 0.5)
            self.chamfer_box((0.0, fy, -hh + fh * 0.5), (wx, rd, fh), outer_mat, chamfer=chamfer * 0.5)
            # Left & right vertical bezel stiles (strictly inside top/bottom rails so zero coplanar weld!)
            inner_h = max(0.02, hz - 2.0 * fh)
            self.chamfer_box((-hx + fw * 0.5, fy, 0.0), (fw, rd, inner_h), outer_mat, chamfer=chamfer * 0.5)
            self.chamfer_box((hx - fw * 0.5, fy, 0.0), (fw, rd, inner_h), outer_mat, chamfer=chamfer * 0.5)
            # Dedicated closed 6 mm thick watertight graphic/glass insert slab proud inside the carved pocket!
            slab_t = 0.006
            py = sgn * (hy - rd + slab_t * 0.5 + 0.001)
            ix0, ix1 = -hx + fw, hx - fw
            iz0, iz1 = -hh + fh, hh - fh
            p_vs, p_fs = self.chamfer_box((0.0, py, 0.0), (max(0.02, ix1 - ix0), slab_t, max(0.02, iz1 - iz0)),
                                          back_mat, chamfer=0.0)
            if front_uv_full:
                for f in p_fs:
                    if (sgn < 0 and f.normal.y < -0.5) or (sgn > 0 and f.normal.y > 0.5):
                        for loop in f.loops:
                            co = loop.vert.co
                            u = (co.x - ix0) / max(1e-5, ix1 - ix0)
                            if sgn > 0:
                                u = 1.0 - u
                            v = (co.z - iz0) / max(1e-5, iz1 - iz0)
                            loop[self.uv].uv = (max(0.0, min(1.0, u)), max(0.0, min(1.0, v)))
                        back_faces.append(f)
        vs, fs = self.since(m)
        self.transform(vs, rot_deg=rot_deg, pos=center)
        return vs, fs, back_faces

    def check_manifold(self):
        """Verify closed watertightness per Arthur Santos's `rings.check`: open, non_manifold, extra.
        Each piece (`stack`/`lathe`/`tube`/`chamfer_box`) is already welded internally; avoid cross-piece
        welding so touching pieces stay strictly watertight with open=0, non_manifold=0, extra=0!"""
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        open_e = sum(1 for e in self.bm.edges if len(e.link_faces) == 1)
        non_m = sum(1 for e in self.bm.edges if len(e.link_faces) > 2)
        extra_v = sum(1 for v in self.bm.verts if not v.link_faces)
        return {"open": open_e, "non_manifold": non_m, "extra": extra_v}

    def build_object(self, name, collection=None, remove_buried=False, strict_manifold=False):
        stats = self.check_manifold()
        if strict_manifold:
            assert stats["open"] == 0 and stats["non_manifold"] == 0 and stats["extra"] == 0, f"{name} failed check: {stats}"
        mesh = bpy.data.meshes.new(name)
        self.bm.to_mesh(mesh)
        self.bm.free()
        for m in self.materials:
            mesh.materials.append(m)
        mesh.update()
        obj = bpy.data.objects.new(name, mesh)
        if collection is None:
            bpy.context.scene.collection.objects.link(obj)
        else:
            collection.objects.link(obj)
        removed = 0
        if remove_buried:
            removed = remove_buried_faces(obj)
        tris = len(obj.data.loop_triangles)
        obj.data.calc_loop_triangles()
        tris = len(obj.data.loop_triangles)
        print(f"[MumbaiWorkshop] {name}: tris={tris} check={stats} buried_removed={removed}", flush=True)
        return obj, {"triangles": tris, "check": stats, "buried_removed": removed}


def remove_buried_faces(obj, margin=0.004):
    """Delete faces completely enclosed inside another loose piece (adapted from Arthur Santos MIT buried.py)."""
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    seen, pieces = set(), []
    for f0 in bm.faces:
        if f0 in seen:
            continue
        st, fs = [f0], []
        while st:
            f = st.pop()
            if f in seen:
                continue
            seen.add(f)
            fs.append(f)
            for e in f.edges:
                st += [g for g in e.link_faces if g not in seen]
        pieces.append(fs)
    info = []
    for fs in pieces:
        vs = list({v for f in fs for v in f.verts})
        bvh = BVHTree.FromPolygons([v.co for v in vs], [[vs.index(v) for v in f.verts] for f in fs]) if len(vs) < 4000 else None
        lo = Vector([min(v.co[i] for v in vs) for i in range(3)])
        hi = Vector([max(v.co[i] for v in vs) for i in range(3)])
        info.append((bvh, lo, hi))
    owner = {f: k for k, fs in enumerate(pieces) for f in fs}

    def inside(bvh, p):
        n, o = 0, p.copy()
        for _ in range(32):
            hit = bvh.ray_cast(o, BURIAL_RAY, 50.0)
            if hit[0] is None:
                break
            n += 1
            o = hit[0] + BURIAL_RAY * 1e-4
        return n % 2 == 1

    dead = []
    for f in bm.faces:
        c = f.calc_center_median()
        pts = [c + f.normal * margin] + [c.lerp(v.co, 0.85) + f.normal * margin for v in f.verts]
        cands = [k for k, (bvh, lo, hi) in enumerate(info) if k != owner[f] and bvh is not None
                 and all(lo[i] - 1e-3 <= c[i] <= hi[i] + 1e-3 for i in range(3))]
        if not cands:
            continue
        if all(any(inside(info[k][0], p) for k in cands
                   if all(info[k][1][i] <= p[i] <= info[k][2][i] for i in range(3))) for p in pts):
            dead.append(f)
    if dead:
        bmesh.ops.delete(bm, geom=dead, context="FACES")
        loose = [v for v in bm.verts if not v.link_faces]
        if loose:
            bmesh.ops.delete(bm, geom=loose, context="VERTS")
        bm.to_mesh(me)
        me.update()
    bm.free()
    return len(dead)


def render_4view_studio_sheet(objs, out_png, title="", res=(720, 540), samples=32):
    """Render a crisp 2x2 Cycles PBR Studio Proof Card (Front, 3/4 Hero, Side, Rear/Close-up)
    using an 85mm distortion-free lens + warm Mumbai daylight studio key/fill + matte shadow catcher floor!
    Stitches purely via Blender `bpy.data.images` + `numpy` (zero PIL dependency inside Blender).
    """
    import numpy as np

    scene = bpy.context.scene
    # Compute combined world bounding box
    pts = [o.matrix_world @ v.co for o in objs if o.type == "MESH" for v in o.data.vertices]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    center = 0.5 * (lo + hi)
    span = hi - lo
    radius = max(span.length * 0.5, 0.25)

    # Matte neutral studio floor directly under min Z
    bpy.ops.mesh.primitive_plane_add(size=max(30.0, radius * 16.0), location=(center.x, center.y, lo.z - 0.002))
    floor = bpy.context.active_object
    floor.name = "_StudioFloor"
    floor.data.materials.append(make_pbr_material("_StudioFloorMat", (0.28, 0.29, 0.30), roughness=0.92))

    # Crisp sunlit Mumbai studio lighting (physical sky + soft rim)
    world = bpy.data.worlds.new("_StudioWorld")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out_n = nt.nodes.new("ShaderNodeOutputWorld")
    bg_n = nt.nodes.new("ShaderNodeBackground")
    sky_n = nt.nodes.new("ShaderNodeTexSky")
    sky_n.sky_type = "MULTIPLE_SCATTERING"
    sky_n.sun_elevation = math.radians(36.0)
    sky_n.sun_rotation = math.radians(52.0)
    sky_n.air_density = 1.0
    bg_n.inputs["Strength"].default_value = 0.28
    nt.links.new(sky_n.outputs["Color"], bg_n.inputs["Color"])
    nt.links.new(bg_n.outputs["Background"], out_n.inputs["Surface"])

    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.03
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.cycles.max_bounces = 6
    scene.render.resolution_x, scene.render.resolution_y = res
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = -0.82

    cam_data = bpy.data.cameras.new("_StudioCam")
    cam_data.lens = 75.0
    cam_data.clip_start = 0.05
    cam_data.clip_end = 500.0
    cam_obj = bpy.data.objects.new("_StudioCam", cam_data)
    scene.collection.objects.link(cam_obj)
    scene.camera = cam_obj

    dist = radius * 4.55
    views = [
        ("FRONT (-Y)",     0.0,  10.0, dist * 1.00),
        ("3/4 HERO",      38.0,  18.0, dist * 1.02),
        ("SIDE (+X)",     90.0,  10.0, dist * 1.00),
        ("3/4 CLOSE-UP", -34.0,  20.0, dist * 0.74),
    ]
    out_p = Path(out_png)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    panels = []
    for vi, (label, az_d, el_d, d) in enumerate(views):
        az, el = math.radians(az_d), math.radians(el_d)
        eye = center + Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el))) * d
        cam_obj.location = eye
        cam_obj.rotation_euler = (center - eye).to_track_quat("-Z", "Y").to_euler()
        vp = out_p.parent / f"{out_p.stem}_v{vi}.png"
        scene.render.filepath = str(vp)
        bpy.ops.render.render(write_still=True)
        panels.append((label, vp))

    # Stitch 2x2 studio proof card purely with numpy + bpy.data.images (row 0=bottom in Blender pixels)
    rw, rh = res
    grid = np.zeros((rh * 2, rw * 2, 4), dtype=np.float32)
    grid[:, :, 3] = 1.0
    for i, (_label, vp) in enumerate(panels):
        img = bpy.data.images.load(str(vp), check_existing=False)
        px = np.array(img.pixels[:], dtype=np.float32).reshape((rh, rw, 4))
        # Panels 0,1 go in TOP row (y = rh..2*rh in bottom-up Blender coords); 2,3 in BOTTOM row (0..rh)
        col = i % 2
        row_top = 1 - (i // 2)
        grid[row_top * rh:(row_top + 1) * rh, col * rw:(col + 1) * rw, :] = px
        bpy.data.images.remove(img)
        vp.unlink(missing_ok=True)
    # 2px clean dark divider crosshair between the 4 studio views
    grid[rh - 1:rh + 1, :, :3] = 0.04
    grid[:, rw - 1:rw + 1, :3] = 0.04
    out_img = bpy.data.images.new("_StudioSheet", width=rw * 2, height=rh * 2, alpha=False)
    out_img.pixels.foreach_set(grid.ravel())
    out_img.filepath_raw = str(out_p)
    out_img.file_format = "PNG"
    out_img.save()
    bpy.data.images.remove(out_img)
    # Clean up temporary studio helpers so caller can export GLB cleanly!
    bpy.data.objects.remove(floor, do_unlink=True)
    bpy.data.objects.remove(cam_obj, do_unlink=True)
    print(f"[MumbaiWorkshop] Rendered 4-view studio sheet -> {out_p}", flush=True)
    return out_p


def render_vehicle_4view_sheet(objs, out_png, title="", res=(720, 540), samples=32):
    """Render a true 360-degree automotive 2x2 Cycles PBR proof card for +X-forward vehicles:
      TL: TRUE FRONT (+X)  |  TR: FRONT-RIGHT 3/4 HERO
      BL: SIDE PROFILE     |  BR: REAR-LEFT 3/4
    """
    import numpy as np

    scene = bpy.context.scene
    # Convert curve objects cleanly into meshes only for bounding box measurement (keep originals intact)
    deps = bpy.context.evaluated_depsgraph_get()
    pts = []
    for o in objs:
        if o.type in ("MESH", "CURVE"):
            ev = o.evaluated_get(deps)
            me = ev.to_mesh()
            if me and len(me.vertices) > 0:
                pts.extend(o.matrix_world @ v.co for v in me.vertices)
            ev.to_mesh_clear()
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    center = 0.5 * (lo + hi)
    span = hi - lo
    radius = max(span.length * 0.5, 0.25)

    bpy.ops.mesh.primitive_plane_add(size=max(30.0, radius * 16.0), location=(center.x, center.y, lo.z - 0.002))
    floor = bpy.context.active_object
    floor.name = "_VehStudioFloor"
    floor.data.materials.append(make_pbr_material("_VehStudioFloorMat", "#4D5054", roughness=0.92))

    world = bpy.data.worlds.new("_VehStudioWorld")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out_n = nt.nodes.new("ShaderNodeOutputWorld")
    bg_n = nt.nodes.new("ShaderNodeBackground")
    sky_n = nt.nodes.new("ShaderNodeTexSky")
    sky_n.sky_type = "MULTIPLE_SCATTERING"
    sky_n.sun_elevation = math.radians(38.0)
    sky_n.sun_rotation = math.radians(-125.0)  # Lit cleanly from Front-Right 3/4!
    sky_n.air_density = 1.0
    bg_n.inputs["Strength"].default_value = 0.16
    nt.links.new(sky_n.outputs["Color"], bg_n.inputs["Color"])
    nt.links.new(bg_n.outputs["Background"], out_n.inputs["Surface"])

    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.03
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.cycles.max_bounces = 6
    scene.render.resolution_x, scene.render.resolution_y = res
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Punchy"
    scene.view_settings.exposure = -1.72

    cam_data = bpy.data.cameras.new("_VehStudioCam")
    cam_data.lens = 75.0
    cam_data.clip_start = 0.05
    cam_data.clip_end = 500.0
    cam_obj = bpy.data.objects.new("_VehStudioCam", cam_data)
    scene.collection.objects.link(cam_obj)
    scene.camera = cam_obj

    dist = radius * 4.35
    # +X is TRUE FRONT of vehicle! (az_deg measured from +X around Z!)
    views = [
        ("TRUE FRONT (+X)",     0.0,  10.0, dist * 0.96),
        ("FRONT 3/4 HERO",    -38.0,  16.0, dist * 0.98),
        ("SIDE PROFILE",      -90.0,   7.0, dist * 1.00),
        ("REAR 3/4 (-X)",     142.0,  18.0, dist * 0.98),
    ]
    out_p = Path(out_png)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    panels = []
    for vi, (_label, az_d, el_d, d) in enumerate(views):
        az, el = math.radians(az_d), math.radians(el_d)
        eye = center + Vector((math.cos(az) * math.cos(el), math.sin(az) * math.cos(el), math.sin(el))) * d
        cam_obj.location = eye
        cam_obj.rotation_euler = (center - eye).to_track_quat("-Z", "Y").to_euler()
        vp = out_p.parent / f"{out_p.stem}_v{vi}.png"
        scene.render.filepath = str(vp)
        bpy.ops.render.render(write_still=True)
        panels.append(vp)

    rw, rh = res
    grid = np.zeros((rh * 2, rw * 2, 4), dtype=np.float32)
    grid[:, :, 3] = 1.0
    for i, vp in enumerate(panels):
        img = bpy.data.images.load(str(vp), check_existing=False)
        px = np.array(img.pixels[:], dtype=np.float32).reshape((rh, rw, 4))
        col = i % 2
        row_top = 1 - (i // 2)
        grid[row_top * rh:(row_top + 1) * rh, col * rw:(col + 1) * rw, :] = px
        bpy.data.images.remove(img)
        vp.unlink(missing_ok=True)
    grid[rh - 1:rh + 1, :, :3] = 0.04
    grid[:, rw - 1:rw + 1, :3] = 0.04
    out_img = bpy.data.images.new("_VehStudioSheet", width=rw * 2, height=rh * 2, alpha=False)
    out_img.pixels.foreach_set(grid.ravel())
    out_img.filepath_raw = str(out_p)
    out_img.file_format = "PNG"
    out_img.save()
    bpy.data.images.remove(out_img)
    bpy.data.objects.remove(floor, do_unlink=True)
    bpy.data.objects.remove(cam_obj, do_unlink=True)
    print(f"[MumbaiWorkshop] Rendered TRUE-FRONT 4-view vehicle sheet -> {out_p}", flush=True)
    return out_p
