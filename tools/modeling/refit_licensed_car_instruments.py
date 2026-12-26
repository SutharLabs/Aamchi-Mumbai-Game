"""Fit readable road instruments to the production Thar, Nano and Ambassador mesh."""

import argparse
from collections import defaultdict
import hashlib
import json
import math
from pathlib import Path
import re
import sys

from PIL import Image, ImageDraw, ImageFont

from refinish_licensed_road_cars import Exchange


sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "unreal" / "Tools"))
from build_ranwar_vehicle_visuals import (
    IDENTITY, PartFile, SourceModel, add_surface, is_palette_material, make_palette,
    png, rotate, tangent_from_normal, vector_add,
)


FACTORY_HASH = "c7a6379f99c7de21a90dc410beb0004b69323883484366ff912e9e4047cb4d0f"
PRINT = "RoadInstrumentFacePrint"
FONT_PATH = Path("C:/Windows/Fonts/bahnschrift.ttf")
W = 1200
H = 600
REFS = {
    "mahindra-thar": "https://images.autox.com/uploads/cars/brochure/2020/10/mahindra-thar-brochure.pdf#page=13",
    "tata-nano": "https://www.team-bhp.com/forum/attachments/technical-stuff/895270d1330526540-download-owners-manual-indian-cars-pdf-format-tata-nano-owners-manual.pdf#page=16",
    "hindustan-ambassador": "https://www.youtube.com/watch?v=zBk3DWev7SY",
}
THAR_CABIN = (
    "LX centre touchscreen recess", "LX seven-inch screen surface", "Six-speed shifter", "Steering spoke",
    "Thar Accelerator", "Thar Brake", "Thar Clutch", "Thar Fan", "Thar Temperature",
    "Thar +1 moulded outer footwell return", "Thar -1 moulded outer footwell return",
    "Thar black textured front door card", "Thar circular vent", "Thar climate panel", "Thar closed front footwell",
    "Thar continuous rubber floor", "Thar dash main moulding", "Thar deep vent",
    "Thar folded upper dash brow", "Thar formed rear wheel", "Thar formed toe board",
    "Thar front left rolled wheel", "Thar front right rolled wheel",
    "Thar front left |", "Thar front right |", "Thar ignition", "Thar inset armrest", "Thar instrument pod",
    "Thar left central power window", "Thar left front rail", "Thar left rear rail", "Thar left wipe and wash",
    "Thar lower centre stack", "Thar lower dashboard", "Thar padded wheel hub", "Thar parking brake",
    "Thar passenger grab handle", "Thar rear belt", "Thar rear left rolled wheel",
    "Thar rear right rolled wheel", "Thar rear left |", "Thar rear right |", "Thar recessed door pull",
    "Thar recessed transmission console", "Thar right central power window", "Thar right front rail",
    "Thar right light and indicator", "Thar right rear rail", "Thar RHD steering rim", "Thar shaped rear quarter",
    "Thar six-speed main gearbox", "Thar split steering", "Thar steering boss", "Thar steering thumb",
    "Thar thumb switch", "Thar windshield cowl", "4WD selector head", "4WD selector shaft",
)


class ExistingBody(PartFile):
    def __init__(self, exchange):
        super().__init__("Body")
        self.document = exchange.document
        self.binary = exchange.binary
        self.clamp_sampler = len(self.document.setdefault("samplers", []))
        self.document["samplers"].append({"wrapS": 33071, "wrapT": 33071})
        for array in ("images", "textures"):
            self.document.setdefault(array, [])

    def texture(self, data, name, sampler):
        if sampler != 1:
            raise ValueError("Cabin and instrument art must use a clamped atlas.")
        return super().texture(data, name, self.clamp_sampler)


class FactoryCabin(SourceModel):
    def world(self, name, point, *, direction=False):
        """Bake the factory review's rest transforms in the shared +X-forward glTF axes."""
        while name is not None:
            node = self.nodes[name]
            scale = node.get("scale", (1.0, 1.0, 1.0))
            point = tuple(axis / size if direction else axis * size for axis, size in zip(point, scale, strict=True))
            point = rotate(point, node.get("rotation", IDENTITY))
            if not direction:
                point = vector_add(point, node.get("translation", (0.0, 0.0, 0.0)))
            name = self.parents.get(name)
        if direction:
            return tuple(value / math.hypot(*point) for value in point)
        return point


def include_thar_cabin_mesh(name):
    if not name.startswith(THAR_CABIN):
        return False
    if " rail " in name:
        # Keep the visible seat supports and mounting pads in the road model.
        return any(label in name for label in ("fixed floor track", "seat-pan runner", "floor mounting plate",
                   "lower riser sleeve", "upper seat-pan post", "seat-pan crossmember"))
    return not any(label in name for label in ("captive cross pin", "booster pushrod sleeve",
                   "folded carrier cheek", "rotary grip ring", "fixed mounting flange", "steel seat runner"))


def transplant_thar_cabin(destination, path):
    source = FactoryCabin(path, FACTORY_HASH)
    chosen = [name for name, node in source.nodes.items() if "mesh" in node and include_thar_cabin_mesh(name)]
    entries = {
        material["name"]: material for name in chosen for _, material in source.surface(name)
        if is_palette_material(material)
    }
    palette, cells = make_palette(destination, entries)
    woven_slots = {}
    sections = defaultdict(lambda: (defaultdict(list), []))
    for name in chosen:
        for primitive, material in source.surface(name):
            label = material["name"]
            if label in cells:
                slot = palette
            else:
                if label not in woven_slots:
                    channels = material["pbrMetallicRoughness"]
                    descriptor = {
                        "name": "TharCabin_" + re.sub(r"[^a-zA-Z0-9]+", "_", label).strip("_"),
                        "pbrMetallicRoughness": {key: channels[key] for key in
                                                 ("baseColorFactor", "roughnessFactor", "metallicFactor")
                                                 if key in channels},
                    }
                    for key in ("baseColorTexture", "metallicRoughnessTexture"):
                        if key in channels:
                            texture = destination.texture(source.texture(channels[key]["index"]), label + key, 1)
                            descriptor["pbrMetallicRoughness"][key] = {"index": texture}
                    if "normalTexture" in material:
                        texture = destination.texture(source.texture(material["normalTexture"]["index"]), label + " normal", 1)
                        descriptor["normalTexture"] = {"index": texture, "scale": material["normalTexture"].get("scale", 1.0)}
                    if material.get("emissiveFactor"):
                        descriptor["emissiveFactor"] = material["emissiveFactor"]
                    woven_slots[label] = destination.material(descriptor)
                slot = woven_slots[label]
            vertices, indices = sections[slot]
            add_surface(source, name, primitive, (0.0, 0.0, 0.0), cells.get(label), vertices, indices)
    for slot, (vertices, indices) in sections.items():
        destination.add_geometry(slot, vertices, indices)
    return len(chosen)


def font(size):
    return ImageFont.truetype(str(FONT_PATH), size)


def write(draw, cx, cy, value, size, fill=(234, 233, 219, 255)):
    draw.text((cx, cy), str(value), font=font(size), fill=fill, anchor="mm")


def radial(cx, cy, radius, angle):
    angle = math.radians(angle)
    return cx + radius * math.cos(angle), cy - radius * math.sin(angle)


def ring(draw, center, radius, fill, outline, width=2):
    x, y = center
    draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=fill, outline=outline, width=width)


def dial(draw, center, radius, maximum, step, title, primary=(232, 230, 218, 255), start=219, sweep=258):
    ring(draw, center, radius, (10, 13, 15, 255), (115, 119, 117, 255), 7)
    ring(draw, center, radius - 11, (15, 18, 20, 255), (38, 42, 42, 255), 3)
    count = (maximum // step) * 2
    for mark in range(count + 1):
        angle = start - mark / count * sweep
        major = mark % 2 == 0
        outer = radial(*center, radius * .86, angle)
        inner = radial(*center, radius * (.74 if major else .80), angle)
        draw.line((outer, inner), fill=primary, width=5 if major else 3)
        if major:
            x, y = radial(*center, radius * .57, angle)
            write(draw, x, y, mark // 2 * step, max(13, round(radius * .155)), primary)
    if title:
        write(draw, center[0], center[1] - radius * .32, title, max(12, round(radius * .126)), primary)
    ring(draw, center, max(8, round(radius * .069)), (25, 28, 29, 255), (102, 106, 103, 255), 2)


def lcd(draw, box, bg, stroke, outline, fuel_y, odometer_y, *, bars=True, unit="km"):
    x0, y0, x1, y1 = box
    draw.rounded_rectangle(box, 15, fill=bg, outline=stroke, width=5)
    left = x0 + round((x1 - x0) * .11)
    right = x1 - round((x1 - x0) * .11)
    if bars:
        write(draw, left, fuel_y, "E", 22, outline)
        write(draw, right, fuel_y, "F", 22, outline)
        draw.line((left + 11, fuel_y + 16, right - 11, fuel_y + 16), fill=stroke, width=2)
    write(draw, right + 1, odometer_y, unit, 18, outline)


class Cluster:
    def __init__(self, origin, width, height):
        self.origin = origin
        self.width = width
        self.height = height
        self.image = Image.new("RGBA", (W, H))
        self.draw = ImageDraw.Draw(self.image)
        self.normal = (-1.0, 0.0, 0.0)
        self.up = (0.0, 1.0, 0.0)

    def point(self, u, v, lift=0.0):
        x, y, z = self.origin
        return [round(x - lift, 6), round(y + (.5 - v / H) * self.height, 6),
                round(z + (u / W - .5) * self.width, 6)]

    def needle(self, center, radius, color, *, width=.0017, start=219, sweep=258):
        return {"center_gltf_m": self.point(*center, .0040),
                "tip_gltf_m": self.point(*radial(*center, radius, start), .0040),
                "axis_gltf": list(self.normal), "sweep_degrees_gltf": -sweep,
                "width_m": width, "color_rgb": color}

    def digital(self, label, center, color):
        return {f"{label}_center_gltf_m": self.point(*center, .0028),
                f"{label}_normal_gltf": list(self.normal),
                f"{label}_up_gltf": list(self.up), f"{label}_color_rgb": color}

    def odometer(self, center, color, spacing, height, digits=6):
        return {**self.digital("odometer", center, color), "odometer_digit_spacing_m": spacing,
                "odometer_glyph_height_m": height, "odometer_digit_count": digits,
                "odometer_units_per_kilometre": 1}

    def fuel(self, center, color, width, height, count):
        return {**self.digital("fuel_display", center, color), "fuel_display_width_m": width,
                "fuel_display_height_m": height, "fuel_bar_count": count}

    def paint(self, destination):
        texture = destination.texture(png(self.image), PRINT, 1)
        material = destination.material({
            "name": PRINT,
            "alphaMode": "MASK", "alphaCutoff": .5, "doubleSided": True,
            "pbrMetallicRoughness": {"baseColorTexture": {"index": texture}, "metallicFactor": 0, "roughnessFactor": .74},
            "emissiveTexture": {"index": texture}, "emissiveFactor": [.19, .19, .17],
        })
        tangent = tangent_from_normal(self.normal)
        vertices = {"POSITION": [self.point(0, H), self.point(W, H), self.point(W, 0), self.point(0, 0)],
                    "TEXCOORD_0": [(0, 1), (1, 1), (1, 0), (0, 0)],
                    "NORMAL": [self.normal] * 4, "TANGENT": [tangent] * 4}
        destination.add_geometry(material, vertices, [(0,), (1,), (2,), (0,), (2,), (3,)])


def thar_layout():
    cluster = Cluster((.093, 1.240, .420), .36, .18)
    art = cluster.draw
    art.rounded_rectangle((166, 87, 1034, 516), 62, fill=(14, 17, 18, 255))
    tach, speed = (350, 300), (850, 300)
    dial(art, tach, 175, 7, 1, "x1000 r/min")
    dial(art, speed, 175, 180, 20, "km/h")
    lcd(art, (533, 202, 667, 415), (14, 26, 37, 255), (60, 72, 80, 255), (198, 213, 220, 255), 265, 373)
    write(art, 600, 232, "FUEL", 22)
    write(art, 548, 371, "ODO", 13)
    active = [.78, .91, 1.0]
    return cluster, {
        "max_speed_kph": 180, "speed_needle_pose": cluster.needle(speed, 127, [.95, .23, .075]),
        **cluster.odometer((601, 370), active, .0037, .0065),
        **cluster.fuel((600, 265), active, .021, .0045, 8),
    }


def nano_layout():
    cluster = Cluster((.885, 1.177, .0024), .229, .126)
    art = cluster.draw
    art.rounded_rectangle((0, 5, 1199, 593), 232, fill=(15, 18, 19, 255), outline=(66, 71, 70, 255), width=14)
    speed = (396, 294)
    dial(art, speed, 244, 120, 20, "km/h", (242, 230, 204, 255), start=215, sweep=238)
    lcd(art, (704, 177, 1110, 427), (91, 48, 15, 255), (131, 78, 33, 255),
        (252, 190, 113, 255), 251, 348)
    write(art, 896, 205, "FUEL", 23, (250, 177, 87, 255))
    write(art, 743, 349, "ODO", 22, (250, 177, 87, 255))
    color = [1.0, .54, .16]
    return cluster, {
        "max_speed_kph": 120,
        "speed_needle_pose": cluster.needle(speed, 176, [1.0, .30, .055], start=215, sweep=238),
        **cluster.odometer((903, 346), color, .0065, .010, 6),
        **cluster.fuel((903, 251), color, .050, .0083, 6),
    }


def ambassador_layout():
    cluster = Cluster((.585, 1.215, .406), .269, .135)
    art = cluster.draw
    art.rounded_rectangle((0, 15, 1199, 592), 105, fill=(23, 23, 20, 255), outline=(89, 89, 75, 255), width=10)
    speed, fuel = (405, 299), (927, 309)
    dial(art, speed, 251, 140, 20, "km/h", (218, 211, 167, 255), start=217, sweep=255)
    ring(art, fuel, 164, (18, 19, 15, 255), (166, 158, 128, 255), 9)
    art.arc((827, 209, 1027, 409), 205, 335, fill=(218, 211, 165, 255), width=4)
    for index in range(5):
        angle = 154 - 32 * index
        art.line((radial(*fuel, 101, angle), radial(*fuel, 88, angle)), fill=(224, 215, 171, 255), width=5)
    write(art, 814, 267, "E", 29)
    write(art, 1040, 267, "F", 29)
    write(art, 927, 263, "FUEL", 26)
    ring(art, fuel, 12, (40, 38, 26, 255), (130, 122, 91, 255))
    art.rounded_rectangle((271, 346, 539, 408), 6, fill=(31, 29, 24, 255),
                          outline=(126, 119, 95, 255), width=3)
    return cluster, {
        "max_speed_kph": 140,
        "speed_needle_pose": cluster.needle(speed, 180, [.95, .80, .42], start=217, sweep=255),
        "fuel_needle_pose": cluster.needle(fuel, 91, [.93, .73, .32], width=.0014, start=154, sweep=128),
        **cluster.odometer((405, 377), [.79, .74, .56], .0088, .0094),
    }


LAYOUTS = {"mahindra-thar": thar_layout, "tata-nano": nano_layout, "hindustan-ambassador": ambassador_layout}


def refit(source, output, factory):
    record = json.loads(source.read_text(encoding="utf-8"))
    model = record["id"]
    body = record["parts"]["Body"]
    source_body = source.with_name(body["file"])
    exchange = Exchange(source_body)
    if any(material["name"] in (PRINT, "Road instrument face print") for material in exchange.document["materials"]):
        raise ValueError("Use the reviewed production body without the new cluster as the source.")
    destination = ExistingBody(exchange)
    if model == "mahindra-thar":
        members = transplant_thar_cabin(destination, factory)
        record["driver_hip_unreal_cm"] = [-30.5, 41.3, 78.5]
        print(f"Thar received {members} positioned cabin components from the reviewed factory model")
    elif model == "tata-nano":
        # The original cluster is a detached 46-triangle panel with a baked two-dial graphic.
        body_mesh = exchange.body()
        body_mesh["primitives"] = [part for part in body_mesh["primitives"]
                                    if exchange.document["materials"][part["material"]]["name"] != "centralni_display"]
    else:
        record["driver_hip_unreal_cm"] = [4.0, 41.0, 82.0]

    cluster, profile = LAYOUTS[model]()
    cluster.paint(destination)
    record["road_instruments"] = profile
    record["road_instruments"]["reference"] = REFS[model]
    primitives = exchange.document["meshes"][0]["primitives"]
    triangles = sum(exchange.document["accessors"][part["indices"]]["count"] // 3 for part in primitives)
    material_slots = len({part["material"] for part in primitives})
    triangle_limit, material_limit = (270_000, 64) if model == "mahindra-thar" else (240_000, 54)
    if triangles > triangle_limit or material_slots > material_limit:
        raise ValueError(f"The {model} cabin requires {triangles:,} triangles and {material_slots} used slots.")
    output.mkdir(parents=True, exist_ok=True)
    body_path = output / body["file"]
    body.update(triangles=triangles, sha256=destination.save(body_path), bytes=body_path.stat().st_size)
    (output / source.name).write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{model} Body: {triangles:,} triangles, {material_slots} used slots")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Production vehicle.json beside the original split Body")
    parser.add_argument("output", type=Path)
    parser.add_argument("--thar-factory", type=Path, default=Path(__file__).resolve().parents[2] /
                        "assets/generated/fleet-workshop-20261215/factory-variants/thar-nano/thar/Factory.glb")
    arguments = parser.parse_args()
    refit(arguments.source, arguments.output, arguments.thar_factory)
