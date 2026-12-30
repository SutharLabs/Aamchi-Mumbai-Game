"""Fit missing side returns to the measured faces of stock balcony fronts."""

import math

import numpy as np

from L2_facades import Bucket


def _bounds(mesh, vertices, indices, frame):
    for i in indices:
        face = mesh.polygons[int(i)]
        points = vertices[np.asarray(tuple(face.vertices))]
        planar = points[:, :2] * (1.0, -1.0) - frame.o
        along, depth, height = planar @ frame.t, planar @ frame.n, points[:, 2]
        yield face.material_index, along.min(), along.max(), depth.min(), depth.max(), height.min(), height.max()


def _missing_depth(faces, side, near, far, bottom, top, thickness):
    tolerance = 0.02
    covered = sorted(
        (max(near, d0), min(far, d1))
        for _, a0, a1, d0, d1, y0, y1 in faces
        if a1 - a0 <= tolerance and side - thickness <= (a0 + a1) * 0.5 <= side + thickness
        and d1 - d0 >= 0.05 and y0 <= bottom + tolerance and y1 >= top - tolerance
        and d1 > near and d0 < far
    )
    for start, finish in covered:
        if start > near + tolerance:
            yield near, start
        near = max(near, finish)
    if far > near + tolerance:
        yield near, far


class BalconyReturns:
    def __init__(self):
        self.buckets = {}

    def mesh(self, material, finish):
        key = (material.name, finish)
        if key not in self.buckets:
            self.buckets[key] = Bucket("balcony_side_returns_" + finish + "_" + material.name.removeprefix("mat_L2_"),
                                       material)
        return self.buckets[key]

    def add(self, frame, a0, a1, d_max, slab, masonry, iron, legacy_sides=(False, False)):
        mesh, vertices, indices = masonry
        faces = list(_bounds(mesh, vertices, indices, frame))
        width = a1 - a0
        fronts = [
            (d1, y0, y1, slot)
            for slot, left, right, d0, d1, y0, y1 in faces
            if d1 - d0 <= 0.021 and d_max - 0.08 <= d1 <= d_max + 0.065
            and left <= a0 + 0.13 and right >= a1 - 0.13 and right - left <= width + 0.25
            and slab - 0.055 <= y0 <= slab + 0.15 and 0.18 <= y1 - y0 <= 1.12
        ]
        if not fronts:
            return 0
        # Use the outermost broad upright panel and its actual cap elevation.
        front, bottom, top, slot = max(fronts)
        material = mesh.materials[slot] if slot < len(mesh.materials) else None
        if material is None:
            return 0
        walls = self.mesh(material, "masonry")
        bars = []
        rail = None
        if iron is not None and top - bottom < 0.55:
            iron_mesh, iron_vertices, iron_indices = iron
            bars = list(_bounds(iron_mesh, iron_vertices, iron_indices, frame))
            upper = [
                (y1, y0, d1, slot)
                for slot, left, right, d0, d1, y0, y1 in bars
                if d1 - d0 <= 0.025 and front - 0.13 <= d1 <= front + 0.04
                and left <= a0 + 0.13 and right >= a1 - 0.13 and right - left <= width + 0.25
                and top + 0.15 <= y0 <= slab + 1.16 and 0.02 <= y1 - y0 <= 0.13
            ]
            if upper:
                rail_top, rail_bottom, rail_front, slot = max(upper)
                iron_material = iron_mesh.materials[slot] if slot < len(iron_mesh.materials) else None
                if iron_material:
                    rail = (self.mesh(iron_material, "iron"), rail_top, rail_bottom, rail_front)

        count = 0
        sides = ((a0, a0, a0 + 0.10), (a1, a1 - 0.10, a1))
        for (edge, left, right), legacy in zip(sides, legacy_sides, strict=True):
            # The old guard already covers the dwarf height and all ironwork.
            # Extend only the masonry above it when the front is a full parapet.
            side_bottom = max(bottom, slab + 0.36) if legacy else bottom
            if legacy and top - bottom < 0.55:
                continue
            added = False
            for near, far in _missing_depth(faces, edge, 0, front - 0.095, side_bottom, top, 0.115):
                walls_start = -0.012 if near < 0.025 else near
                frame.box(walls, left, right, side_bottom - (0.0 if legacy else 0.004), top,
                          walls_start, far, "FKLRTB")
                added = True
            if rail and not legacy:
                metal, rail_top, rail_bottom, rail_front = rail
                center = (left + right) * 0.5
                rail_end = rail_front - 0.015
                for near, far in _missing_depth(bars, edge, 0, rail_end, rail_bottom, rail_top, 0.10):
                    frame.box(metal, center - 0.025, center + 0.025, rail_bottom, rail_top,
                              -0.012 if near < 0.025 else near, far, "FKLRTB")
                    added = True
                # The cap alone does not enclose the return. Check the actual
                # upright bars independently even when the cap already exists.
                existing_posts = [
                    (d0 + d1) * 0.5
                    for _, a_min, a_max, d0, d1, y0, y1 in bars
                    if edge - 0.11 <= (a_min + a_max) * 0.5 <= edge + 0.11
                    and a_max - a_min < 0.08 and d1 - d0 < 0.075
                    and 0.025 < d0 < rail_end and y0 <= top + 0.045 and y1 >= rail_bottom - 0.045
                ]
                post_count = max(1, math.ceil(rail_end / 0.33))
                for i in range(post_count):
                    station = rail_end * (i + 0.5) / post_count
                    if any(abs(existing - station) <= 0.11 for existing in existing_posts):
                        continue
                    frame.box(metal, center - 0.016, center + 0.016, top - 0.004, rail_bottom + 0.004,
                              station - 0.016, station + 0.016, "FKLRTB")
                    added = True
            count += added
        return count

    def build(self, collection):
        objects = []
        for bucket in self.buckets.values():
            obj = bucket.build(collection)
            if obj is not None:
                # Use the same site masks and LOD as its parent stock balcony.
                obj["lod"] = 0
                objects.append(obj)
        return objects
