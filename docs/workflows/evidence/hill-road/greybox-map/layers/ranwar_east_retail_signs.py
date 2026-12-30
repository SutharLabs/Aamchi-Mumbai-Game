"""Bake the two photographed east Ranwar Marathi signs as vector meshes.

Regenerate from this directory with:
  uv run --no-project --python 3.12 --with uharfbuzz==0.52.0 --with fonttools==4.60.2 --with shapely==2.1.2 python -B -X utf8 ranwar_east_retail_signs.py
The world build reads the baked outlines through the standard library.
"""

import json
from functools import lru_cache
from pathlib import Path
from unicodedata import normalize


TEXT = {
    "jimme": "जिमीस किचन",
    "misu": "मि. मिसू",
}
WEIGHT = 700
BAKED = Path(__file__).with_name("ranwar_east_retail_signs.json")
FONT = Path(__file__).resolve().parents[6] / "prototype/startup/art/NotoSansDevanagari.ttf"


@lru_cache(maxsize=1)
def baked_signs():
    signs = json.loads(BAKED.read_text(encoding="utf-8"))
    if (signs["language"], signs["weight"]) != ("mr", WEIGHT):
        raise ValueError("Regenerate the east Ranwar Marathi sign outlines")
    return signs["signs"]


def write_marathi(frame, ink, key, center, bottom, depth, width, height):
    sign = baked_signs()[key]
    if sign["nfc"] != TEXT[key]:
        raise ValueError(f"Regenerate the east Ranwar Marathi sign for {key}")
    write_outline(frame, ink, sign, center, bottom, depth, width, height)


def write_outline(frame, ink, sign, center, bottom, depth, width, height):
    """Place shaped glyph triangles in the outward reading direction of a façade."""
    left, low, right, high = sign["bounds"]
    scale = min(width / (right - left), height / (high - low))
    reading = 1 if frame.tb[1] * frame.nb[0] >= frame.tb[0] * frame.nb[1] else -1
    vertices = [
        frame.p(center + reading * (x - (left + right) * 0.5) * scale,
                bottom + (y - low) * scale, depth)
        for x, y in sign["vertices"]
    ]
    for face in sign["faces"]:
        ink.face([vertices[index] for index in face], frame.nb)


def bake(labels=TEXT, output=BAKED, weight=WEIGHT):
    import uharfbuzz as hb
    from fontTools.pens.basePen import BasePen
    from fontTools.ttLib import TTFont
    from shapely import constrained_delaunay_triangles, polygonize, union_all
    from shapely.geometry import LineString, Polygon

    class OutlinePen(BasePen):
        def __init__(self, glyphs):
            super().__init__(glyphs)
            self.contours = []

        def _moveTo(self, point):
            self.contours.append([point])

        def _lineTo(self, point):
            self.contours[-1].append(point)

        def _qCurveToOne(self, control, end):
            start = self.contours[-1][-1]
            for i in range(1, 7):
                t = i / 6
                r = 1 - t
                self._lineTo(tuple(r * r * a + 2 * r * t * b + t * t * c
                                   for a, b, c in zip(start, control, end)))

        def _curveToOne(self, control1, control2, end):
            start = self.contours[-1][-1]
            for i in range(1, 9):
                t = i / 8
                r = 1 - t
                self._lineTo(tuple(r**3 * a + 3 * r * r * t * b + 3 * r * t * t * c + t**3 * d
                                   for a, b, c, d in zip(start, control1, control2, end)))

    def winding(point, contour):
        # Bold variable outlines can self-intersect. Evaluate the font's
        # nonzero fill rule over the planar faces instead of discarding them.
        count = 0
        for (x0, y0), (x1, y1) in zip(contour, contour[1:]):
            cross = (x1 - x0) * (point.y - y0) - (y1 - y0) * (point.x - x0)
            if y0 <= point.y < y1 and cross > 0:
                count += 1
            if y1 <= point.y < y0 and cross < 0:
                count -= 1
        return count

    font = TTFont(FONT)
    location = {"wght": weight}
    glyphs = font.getGlyphSet(location=location)
    font_data = FONT.read_bytes()
    shaping_face = hb.Face(font_data)
    shaping_font = hb.Font(shaping_face)
    shaping_font.scale = (shaping_face.upem, shaping_face.upem)
    shaping_font.set_variations(location)

    result = {}
    for key, text in labels.items():
        nfc = normalize("NFC", text)
        buffer = hb.Buffer()
        buffer.add_str(nfc)
        buffer.direction = "ltr"
        buffer.script = "Deva"
        buffer.language = "mr"
        hb.shape(shaping_font, buffer)
        x, y = 0, 0
        parts = []
        run = []
        for info, position in zip(buffer.glyph_infos, buffer.glyph_positions):
            name = font.getGlyphName(info.codepoint)
            if name == ".notdef":
                raise ValueError(f"Missing glyph during Marathi shaping for {key}")
            run.append([name, info.cluster, position.x_advance, position.x_offset, position.y_offset])
            pen = OutlinePen(glyphs)
            glyphs[name].draw(pen)
            outlines = []
            for contour in pen.contours:
                if len(contour) < 3:
                    continue
                points = [(a + x + position.x_offset, b + y + position.y_offset) for a, b in contour]
                outlines.append([*points, points[0]])
            if outlines:
                boundary = union_all([LineString(contour) for contour in outlines])
                lines = list(boundary.geoms) if boundary.geom_type == "MultiLineString" else [boundary]
                for face in polygonize(lines).geoms:
                    point = face.representative_point()
                    if sum(winding(point, contour) for contour in outlines):
                        parts.append(face)
            x += position.x_advance
            y += position.y_advance

        shape = union_all(parts)
        if shape.is_empty:
            raise ValueError(f"Shaped Marathi outline is empty for {key}")
        indexed = {}
        faces = []
        for triangle in constrained_delaunay_triangles(shape).geoms:
            vertices = [tuple(round(value, 4) for value in point) for point in triangle.exterior.coords[:-1]]
            if len(set(vertices)) != 3 or Polygon(vertices).area <= 1e-8:
                continue
            faces.append([indexed.setdefault(point, len(indexed)) for point in vertices])
        result[key] = {"nfc": nfc, "glyph_run": run, "bounds": list(shape.bounds),
                       "vertices": list(indexed), "faces": faces}

    output.write_text(json.dumps({"language": "mr", "weight": weight, "signs": result},
                               ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")


if __name__ == "__main__":
    bake()
