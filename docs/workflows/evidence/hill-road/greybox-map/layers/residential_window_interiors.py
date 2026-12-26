"""Small furnished rooms for street-facing windows in closed Ranwar houses."""

from collections import Counter
import hashlib

from L2_facades import Bucket, M


ROOM_STYLES = ("timber sitting room", "pale green kitchen", "family dining room",
               "reading room", "cotton bedroom")


def room_seed(way, station, height):
    # Centimetre rounding ignores the pinned mesh's floating-point noise.
    key = f"{way}:{round(station * 100)}:{round(height * 100)}"
    return int.from_bytes(hashlib.blake2s(key.encode(), digest_size=4).digest(), "little")


class RoomBays:
    """Batch materials across bays and author furnishing against their available depth."""

    def __init__(self):
        self.counts = Counter()
        self.ways = set()
        self.records = []
        finishes = {
            "cream": ((.72, .62, .47), .16), "mint": ((.55, .66, .51), .16),
            "plaster": ((.67, .59, .53), .16), "floor": ((.45, .35, .29), .08),
            "timber": ((.35, .23, .13), .12), "light": ((.82, .75, .60), .12),
            "blue": ((.31, .48, .49), .12), "rust": ((.61, .38, .25), .12),
            "dark": ((.20, .25, .22), .09), "lamp": ((.94, .78, .47), .38),
        }
        self.parts = {}
        for name, (color, glow) in finishes.items():
            material = M(f"home_room_{name}", color, .74)
            node = material.node_tree.nodes.get("Principled BSDF")
            node.inputs["Emission Color"].default_value = (*[c * .38 for c in color], 1.0)
            node.inputs["Emission Strength"].default_value = glow
            self.parts[name] = Bucket(f"home_room_{name}", material, uv=1.0)
        glazing = M("home_room_clear_glass", (.58, .69, .69), .28)
        glazing.surface_render_method = "BLENDED"
        glazing.node_tree.nodes.get("Principled BSDF").inputs["Alpha"].default_value = .13
        self.glass = Bucket("home_room_clear_glass", glazing)
        self.apertures = Bucket("home_room_window_collision", self.parts["dark"].mat)
        self.frames = {}

    def add(self, pane, backing, frame, depth, way, station, style):
        seed = room_seed(way, station, pane.bottom)
        flipped = seed & 1
        variation = ((seed >> 3) % 19 - 9) * .0025
        accent = ("blue", "rust")[(seed >> 7) & 1]
        wall = ("cream", "mint", "cream", "plaster", "plaster")[style]
        lower = pane.bottom - .82 if pane.bottom > 1.2 else max(.07, pane.bottom - .73)
        ceiling = pane.top + .29
        aperture = pane.width / 2 - .009
        extent = aperture + .25
        wall_depth = .10
        frame_pad = .08

        slot = backing.actor.data.polygons[backing.index].material_index
        material = backing.actor.data.materials[slot]
        if material not in self.frames:
            self.frames[material] = Bucket(f"home_room_frame_{material.name}", material)
        trim = self.frames[material]
        for left, right, low, high in (
            (-aperture - frame_pad, -aperture, pane.bottom - frame_pad, pane.top + frame_pad),
            (aperture, aperture + frame_pad, pane.bottom - frame_pad, pane.top + frame_pad),
            (-aperture, aperture, pane.bottom - frame_pad, pane.bottom + .009),
            (-aperture, aperture, pane.top - .009, pane.top + frame_pad),
        ):
            frame.box(trim, left, right, low, high, -wall_depth, .060, "FLRTB")
        frame.quad(self.glass, -aperture, aperture, pane.bottom + .009, pane.top - .009, -.022)
        frame.quad(self.apertures, -aperture, aperture, pane.bottom + .009, pane.top - .009, 0.0)

        frame.box(self.parts[wall], -extent, extent, lower, ceiling, -depth - .01, -depth, "F")
        frame.box(self.parts[wall], -extent - .01, -extent, lower, ceiling, -depth, -wall_depth, "R")
        frame.box(self.parts[wall], extent, extent + .01, lower, ceiling, -depth, -wall_depth, "L")
        frame.box(self.parts["floor"], -extent, extent, lower - .01, lower, -depth, -wall_depth, "T")
        frame.box(self.parts["light"], -extent, extent, ceiling, ceiling + .01, -depth, -wall_depth, "B")

        def prop(material_name, left, right, lo, hi, near, far, faces="FLRT"):
            if flipped:
                left, right = 1.0 - right, 1.0 - left
            a0, a1 = (left * 2 - 1 + variation) * extent, (right * 2 - 1 + variation) * extent
            frame.box(self.parts[material_name], a0, a1, lower + lo, lower + hi,
                      -depth * far, -depth * near, faces)

        if style == 0:
            prop("timber", .09, .75, .10, .31, .48, .92)
            prop(accent, .07, .76, .31, .42, .45, .93)
            prop(accent, .07, .76, .42, .83, .84, .93)
            prop("light", .17, .34, .42, .71, .77, .86)
            prop("rust", .54, .67, .42, .67, .76, .85)
            prop("timber", .81, .95, .66, .70, .72, .94)
            prop("dark", .86, .88, .70, .99, .79, .83)
            prop("lamp", .82, .93, .96, 1.13, .75, .89)
        elif style == 1:
            prop("blue", .10, .90, .13, .86, .61, .97)
            prop("light", .08, .93, .86, .92, .58, .98)
            prop("dark", .27, .54, .92, .947, .65, .80)
            prop("timber", .10, .86, 1.34, 1.39, .76, .98)
            for left, height, color in ((.17, .20, "rust"), (.35, .28, "light"), (.59, .17, "blue")):
                prop(color, left, left + .09, 1.39, 1.39 + height, .82, .92)
            prop("dark", .72, .77, .92, 1.13, .88, .93)
        elif style == 2:
            prop("timber", .19, .81, .70, .76, .37, .80)
            for left in (.22, .73):
                prop("timber", left, left + .037, .05, .70, .39, .44)
            prop("light", .41, .60, .76, .782, .45, .76)
            prop(accent, .46, .54, .782, 1.03, .56, .68)
            prop("timber", .14, .37, .39, .45, .72, .94)
            prop(accent, .14, .37, .44, .94, .89, .95)
            prop("timber", .68, .89, .44, .91, .85, .93)
        elif style == 3:
            prop("timber", .10, .61, .76, .82, .49, .85)
            prop("timber", .12, .18, .07, .76, .53, .83)
            prop("timber", .50, .58, .07, .76, .53, .83)
            prop("dark", .43, .49, .82, 1.10, .68, .73)
            prop("lamp", .38, .51, 1.04, 1.18, .58, .74)
            prop("timber", .68, .93, .16, 1.63, .87, .98)
            for height in (.75, 1.19):
                prop("timber", .68, .93, height, height + .04, .80, .94)
                for left, width, book_height, color in ((.71, .038, .22, "blue"),
                                                       (.75, .041, .17, "light"),
                                                       (.796, .045, .24, "rust")):
                    prop(color, left, left + width, height + .04, height + .04 + book_height, .81, .89)
        else:
            prop("timber", .10, .78, .12, .44, .36, .92)
            prop("light", .10, .78, .44, .58, .34, .93)
            prop("timber", .08, .80, .41, 1.04, .87, .96)
            prop(accent, .10, .78, .50, .65, .34, .61)
            prop("light", .17, .38, .58, .69, .67, .86)
            prop("light", .46, .67, .58, .69, .67, .86)
            prop("timber", .81, .95, .14, .65, .56, .85)
            prop("lamp", .84, .93, .79, .98, .62, .79)
            prop("dark", .875, .895, .65, .79, .67, .72)

        # A small pendant makes the opening readable in shade, without a real light actor.
        if ceiling - lower > 2.0:
            prop("dark", .51, .52, ceiling - lower - .38, ceiling - lower, .64, .67)
            prop("lamp", .45, .57, ceiling - lower - .48, ceiling - lower - .37, .57, .72)
        self.counts[ROOM_STYLES[style]] += 1
        self.ways.add(way)
        self.records.append((way, ROOM_STYLES[style], [round(float(p), 3) for p in frame.o], pane.bottom))

    def build(self, collection):
        result = []
        triangles = 0
        for bucket in (*self.parts.values(), *self.frames.values(), self.glass):
            actor = bucket.build(collection)
            if actor is not None:
                actor["lod"] = 0
                result.append(actor)
                triangles += 2 * len(bucket.f)
        collision = self.apertures.build(collection)
        if collision is not None:
            collision["bandra_section"] = "collision"
            collision["bandra_collision"] = True
            result.append(collision)
        return result, {
            "furnished_home_windows": len(self.records),
            "furnished_home_buildings": len(self.ways),
            "furnished_home_styles": dict(sorted(self.counts.items())),
            "furnished_home_triangles": triangles,
        }
