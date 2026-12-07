"""Fit an editable, rounded section mesh to registered orthographic PNG masks."""

from argparse import ArgumentParser
from hashlib import sha256
import json
from math import cos, isfinite, radians, sin
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw


def read_mask(path):
    if path.stat().st_size > 32 * 1024 * 1024:
        raise ValueError(f"{path.name}: use a PNG of at most 32 MiB")
    with Image.open(path, formats=("PNG",)) as source:
        if max(source.size) > 2048:
            raise ValueError(f"{path.name}: use a PNG of at most 2048 pixels per axis")
        mask = source.convert("L").point(lambda level: 255 if level >= 128 else 0)
    bounds = mask.getbbox()
    if not bounds or not all((bounds[0], bounds[1], mask.width - bounds[2], mask.height - bounds[3])):
        raise ValueError(f"{path.name}: use a white silhouette with a black margin on all edges")
    return mask


def row_span(mask, row):
    strip = mask.crop((0, row, mask.width, row + 1))
    bounds = strip.getbbox()
    if not bounds or strip.histogram()[255] != bounds[2] - bounds[0]:
        raise ValueError("The fitting masks need one continuous span on each occupied row")
    return bounds[0] - mask.width / 2, bounds[2] - mask.width / 2


def fit_sections(front, side):
    _, first, _, ground = front.getbbox()
    if (side.getbbox()[1], side.getbbox()[3]) != (first, ground) or front.height != side.height:
        raise ValueError("Align the front and side masks to the same ground line, height and image scale")
    sections = []
    for row in range(ground - 1, first - 1, -1):
        span = (*row_span(front, row), *row_span(side, row))
        if not sections or sections[-1][1] != span:
            sections.append((ground - row - 1, span))
        elif len(sections) > 1 and sections[-2][1] == span:
            sections[-1] = (ground - row - 1, span)
        else:
            sections.append((ground - row - 1, span))
    return sections + [(ground - first, sections[-1][1])]


def simplify_sections(sections):
    """Suppress subpixel sawtooth profiles while preserving pronounced transitions."""
    keep = {0, len(sections) - 1}
    pending = [(0, len(sections) - 1)]
    while pending:
        first, last = pending.pop()
        y1, span1 = sections[first]
        y2, span2 = sections[last]
        split, largest_error = first, .72
        for i in range(first + 1, last):
            height, span = sections[i]
            t = (height - y1) / (y2 - y1)
            error = max(abs(value - (a + t * (b - a))) for a, b, value in zip(span1, span2, span))
            if error > largest_error:
                split, largest_error = i, error
        if split != first:
            keep.add(split)
            pending.extend(((first, split), (split, last)))
    return [sections[i] for i in sorted(keep)]


def mesh(sections, radius):
    vertices = []
    for height, (x_min, x_max, z_min, z_max) in sections:
        corner = min(radius, (x_max - x_min) * .49, (z_max - z_min) * .49)
        corners = (
            (x_max - corner, z_max - corner), (x_min + corner, z_max - corner),
            (x_min + corner, z_min + corner), (x_max - corner, z_min + corner),
        )
        for i, (x, z) in enumerate(corners):
            if corner == 0:
                vertices.append((x, height, z))
                continue
            for step in range(7):
                angle = radians(90 * i + 15 * step)
                vertices.append((x + corner * cos(angle), height, z + corner * sin(angle)))
    return vertices, len(vertices) // len(sections)


def write_obj(path, vertices, ring, scale):
    with path.open("x", encoding="ascii", newline="\n") as output:
        output.write("# Y up, meters, ground pivot\no fitted_section_mesh\n")
        for x, y, z in vertices:
            output.write(f"v {x / scale:.6f} {y / scale:.6f} {z / scale:.6f}\n")
        bottom = range(1, ring + 1)
        top = range(len(vertices), len(vertices) - ring, -1)
        output.write("f " + " ".join(map(str, bottom)) + "\n")
        output.write("f " + " ".join(map(str, top)) + "\n")
        for offset in range(1, len(vertices) - ring + 1, ring):
            for i in range(ring):
                a, b = offset + i, offset + (i + 1) % ring
                output.write(f"f {a} {a + ring} {b + ring} {b}\n")


def projection(vertices, ring, size, ground, angle):
    """Rasterize the convex span of each section using the exported geometry."""
    mask = Image.new("L", size)
    draw = ImageDraw.Draw(mask)
    direction = radians(angle)
    spans = []
    for i in range(0, len(vertices), ring):
        horizontal = [x * cos(direction) + z * sin(direction) for x, _, z in vertices[i:i + ring]]
        spans.append((vertices[i][1], min(horizontal), max(horizontal)))
    for (y1, left1, right1), (y2, left2, right2) in zip(spans, spans[1:]):
        for height in range(y1, y2):
            fraction = (height + .5 - y1) / (y2 - y1)
            left = left1 + (left2 - left1) * fraction + size[0] / 2
            right = right1 + (right2 - right1) * fraction + size[0] / 2
            first, stop = int(left + .5), int(right + .5)
            if stop > first:
                draw.line((first, ground - height - 1, stop - 1, ground - height - 1), fill=255)
    return mask


def iou(target, result):
    intersection = ImageChops.darker(target, result).histogram()[255]
    union = ImageChops.lighter(target, result).histogram()[255]
    return round(intersection / union, 6)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("front", type=Path)
    parser.add_argument("side", type=Path)
    parser.add_argument("--holdout", type=Path, help="Independent registered three-quarter or other orthographic check")
    parser.add_argument("--holdout-angle", type=float, default=45)
    parser.add_argument("--pixels-per-meter", type=float, required=True)
    parser.add_argument("--radius-m", type=float, required=True, help="Measured or assumed plan corner radius")
    parser.add_argument("--output", type=Path, required=True, help="New directory for the review mesh and receipt")
    args = parser.parse_args()
    if not 1 <= args.pixels_per_meter <= 100_000:
        parser.error("pixels per meter must be between 1 and 100,000")
    if args.radius_m != 0 and not 0.00001 <= args.radius_m <= 2048 / args.pixels_per_meter:
        parser.error("corner radius must be zero or at least 10 micrometers and no more than 2048 pixels")
    if not isfinite(args.holdout_angle) or not -180 <= args.holdout_angle <= 180:
        parser.error("holdout angle must be between -180 and 180 degrees")
    try:
        front = read_mask(args.front)
        side = read_mask(args.side)
        sections = simplify_sections(fit_sections(front, side))
        ground = front.getbbox()[3]
        check_views = [("front", args.front, front, 0), ("side", args.side, side, 90)]
        if args.holdout:
            holdout = read_mask(args.holdout)
            if holdout.height != front.height or holdout.getbbox()[3] != ground:
                raise ValueError("Align the holdout to the same canvas height and ground line")
            check_views.append(("holdout", args.holdout, holdout, args.holdout_angle))
        outer_x1, _, outer_x2, _ = front.getbbox()
        outer_z1, first, outer_z2, _ = side.getbbox()
        box = (outer_x1 - front.width / 2, outer_x2 - front.width / 2,
               outer_z1 - side.width / 2, outer_z2 - side.width / 2)
        baseline, box_ring = mesh(((0, box), (ground - first, box)), 0)
        candidate, ring = mesh(sections, args.radius_m * args.pixels_per_meter)
        args.output.mkdir()
        obj_path = args.output / "refined.obj"
        write_obj(obj_path, candidate, ring, args.pixels_per_meter)
        scores = {}
        for label, path, mask, angle in check_views:
            previous = projection(baseline, box_ring, mask.size, ground, angle)
            refined = projection(candidate, ring, mask.size, ground, angle)
            previous.save(args.output / f"{label}-box.png")
            refined.save(args.output / f"{label}-fit.png")
            scores[label] = {"source": path.name, "source_sha256": sha256(path.read_bytes()).hexdigest(),
                             "angle_degrees": angle, "box_iou": iou(mask, previous), "fitted_iou": iou(mask, refined)}
        bounds = [(max(axis) - min(axis)) / args.pixels_per_meter for axis in zip(*candidate)]
        receipt = {"axis": "Y-up", "bounds_m": [round(value, 6) for value in bounds],
                   "pixels_per_meter": args.pixels_per_meter, "requested_corner_radius_m": args.radius_m,
                   "sections": len(sections), "vertices": len(candidate),
                   "triangles_if_triangulated": 2 * len(candidate) - 4,
                   "obj_sha256": sha256(obj_path.read_bytes()).hexdigest(), "views": scores}
        (args.output / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
