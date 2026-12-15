"""Original painterly figures for the surveyed Ranwar street-art walls.

The Bollywood Art Project walls in Ranwar are hand-painted, high-contrast portraits
on ray or flat-colour grounds. These helpers paint ORIGINAL fictional people in that
broad cinema-hoarding manner: flat tonal planes, a warm key light, dark shadow
shapes and visible brush strokes. No real person, photograph or existing painting
is traced or reproduced; only the general technique and palette are shared.

Local figure units are y-down with the head about one unit tall, centred on (0, 0).
"""

import math

import cairo
import numpy as np


def hexrgb(value):
    value = value.lstrip("#")
    return tuple(int(value[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


def mix(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))


def shade(colour, amount):
    """Darken (negative) or lighten (positive) an RGB tuple."""
    target = (0.0, 0.0, 0.0) if amount < 0 else (1.0, 1.0, 1.0)
    return mix(colour, target, abs(amount))


def catmull(points, closed=True, tension=0.5):
    """Bezier segments through control points (Catmull-Rom)."""
    pts = list(points)
    n = len(pts)
    segs = []
    count = n if closed else n - 1
    for i in range(count):
        p0 = pts[(i - 1) % n] if closed or i > 0 else pts[0]
        p1 = pts[i]
        p2 = pts[(i + 1) % n]
        p3 = pts[(i + 2) % n] if closed or i + 2 < n else pts[-1]
        c1 = (p1[0] + (p2[0] - p0[0]) * tension / 3, p1[1] + (p2[1] - p0[1]) * tension / 3)
        c2 = (p2[0] - (p3[0] - p1[0]) * tension / 3, p2[1] - (p3[1] - p1[1]) * tension / 3)
        segs.append((p1, c1, c2, p2))
    return segs


class Painter:
    """Figure painting in local units on a cairo context already in wall metres (y up)."""

    def __init__(self, ctx, origin, scale, rng, mirror=False):
        self.ctx = ctx
        self.origin = origin
        self.scale = scale
        self.rng = rng
        self.mirror = mirror

    def enter(self):
        self.ctx.save()
        self.ctx.translate(*self.origin)
        self.ctx.scale(-self.scale if self.mirror else self.scale, -self.scale)

    def leave(self):
        self.ctx.restore()

    # ---------------------------------------------------------- paths
    def path(self, points, closed=True, tension=0.5):
        ctx = self.ctx
        segs = catmull(points, closed, tension)
        ctx.move_to(*segs[0][0])
        for _, c1, c2, p2 in segs:
            ctx.curve_to(*c1, *c2, *p2)
        if closed:
            ctx.close_path()

    def fill(self, points, colour, alpha=1.0, tension=0.5):
        self.path(points, True, tension)
        self.ctx.set_source_rgba(*colour, alpha)
        self.ctx.fill()

    def soft_fill(self, points, colour, alpha=0.5, grow=0.2, steps=7, tension=0.5):
        """Feathered shape: stacked copies scaled about the centroid build a soft painted edge."""
        cx = sum(p[0] for p in points) / len(points)
        cy = sum(p[1] for p in points) / len(points)
        for k in range(steps):
            f = 1.0 + grow * (1.0 - 2.0 * k / max(1, steps - 1))
            scaled = [(cx + (x - cx) * f, cy + (y - cy) * f) for x, y in points]
            self.path(scaled, True, tension)
            self.ctx.set_source_rgba(*colour, alpha / steps * 1.6)
            self.ctx.fill()

    def line(self, points, colour, width, alpha=1.0, tension=0.5):
        self.path(points, False, tension)
        self.ctx.set_source_rgba(*colour, alpha)
        self.ctx.set_line_width(width)
        self.ctx.stroke()

    def ellipse(self, cx, cy, rx, ry, colour, alpha=1.0, angle=0.0):
        ctx = self.ctx
        ctx.save()
        ctx.translate(cx, cy)
        ctx.rotate(angle)
        ctx.scale(rx, ry)
        ctx.arc(0, 0, 1, 0, 2 * math.pi)
        ctx.restore()
        ctx.set_source_rgba(*colour, alpha)
        ctx.fill()

    def gradient(self, points, stops, start, end, tension=0.5):
        grad = cairo.LinearGradient(*start, *end)
        for offset, colour, alpha in stops:
            grad.add_color_stop_rgba(offset, *colour, alpha)
        self.path(points, True, tension)
        self.ctx.set_source(grad)
        self.ctx.fill()

    def radial(self, points, centre, radius, inner, outer, tension=0.5):
        grad = cairo.RadialGradient(*centre, 0.0, *centre, radius)
        grad.add_color_stop_rgba(0.0, *inner[0], inner[1])
        grad.add_color_stop_rgba(1.0, *outer[0], outer[1])
        self.path(points, True, tension)
        self.ctx.set_source(grad)
        self.ctx.fill()

    def strokes(self, points, colour, count, length, width, angle, jitter=0.08, alpha=(0.18, 0.42),
                spread=0.25, bounds=None, tension=0.5):
        """Brush strokes clipped to a region: colour jitter and a dominant direction."""
        ctx = self.ctx
        rng = self.rng
        ctx.save()
        self.path(points, True, tension)
        ctx.clip()
        xs = [p[0] for p in points]
        ys = [p[1] for p in points]
        x0, x1, y0, y1 = bounds or (min(xs), max(xs), min(ys), max(ys))
        for _ in range(count):
            x, y = rng.uniform(x0, x1), rng.uniform(y0, y1)
            theta = (angle(x, y) if callable(angle) else angle) + rng.normal(0, spread)
            half = length * rng.uniform(0.5, 1.0) / 2
            dx, dy = math.cos(theta) * half, math.sin(theta) * half
            c = tuple(min(1, max(0, v + rng.normal(0, jitter))) for v in colour)
            ctx.set_source_rgba(*c, rng.uniform(*alpha))
            ctx.set_line_width(width * rng.uniform(0.6, 1.3))
            ctx.move_to(x - dx, y - dy)
            ctx.curve_to(x - dx * 0.3, y - dy * 0.3 + rng.normal(0, width), x + dx * 0.3, y + dy * 0.3, x + dx, y + dy)
            ctx.stroke()
        ctx.restore()


# ---------------------------------------------------------------- faces

class FaceSpec:
    def __init__(self, **kw):
        self.skin = hexrgb(kw.get("skin", "#c98d63"))
        self.hair = hexrgb(kw.get("hair", "#1b1513"))
        self.lips = hexrgb(kw.get("lips", "#9c4a45"))
        self.iris = hexrgb(kw.get("iris", "#3a2418"))
        self.turn = kw.get("turn", 0.18)
        self.tilt = kw.get("tilt", 0.0)
        self.female = kw.get("female", False)
        self.jaw = kw.get("jaw", 0.5)
        self.smile = kw.get("smile", 0.15)
        self.brow = kw.get("brow", 0.5)
        self.hair_style = kw.get("hair_style", "swept")
        self.moustache = kw.get("moustache", False)
        self.stubble = kw.get("stubble", 0.0)
        self.bindi = kw.get("bindi", None)
        self.earrings = kw.get("earrings", None)
        self.nose_ring = kw.get("nose_ring", False)
        self.flowers = kw.get("flowers", None)
        self.light = kw.get("light", hexrgb("#ffe2b8"))
        self.shadow_tint = hexrgb(kw.get("shadow_tint", "#5b2f2a"))
        self.eyes_closed = kw.get("eyes_closed", False)
        self.gaze = kw.get("gaze", (0.0, 0.0))
        self.neck = kw.get("neck", True)


def _x(spec, x, y=0.0):
    """Approximate a three-quarter turn: features slide toward the turned side and the far side narrows."""
    t = spec.turn
    far = x * t > 0
    squeeze = 1.0 - (0.42 * abs(t) if far else -0.06 * abs(t))
    return x * squeeze + t * 0.16 * (1.0 - min(1.0, (y + 0.1) ** 2)), y


def head_outline(spec):
    """Anatomically proportional human cranium, temples, cheekbones, jaw & chin (not a narrow egg)."""
    jaw = 0.33 + 0.055 * spec.jaw
    chin = 0.12 if spec.female else 0.165 + 0.035 * spec.jaw
    cheek = 0.415 if not spec.female else 0.395
    pts = [
        (0.0, -0.64), (0.31, -0.58), (0.42, -0.36), (0.43, -0.14), (cheek, 0.06),
        (jaw, 0.28), (chin + 0.05, 0.45), (0.0, 0.51 if not spec.female else 0.49),
        (-chin - 0.05, 0.45), (-jaw, 0.28), (-cheek, 0.06), (-0.43, -0.14),
        (-0.42, -0.36), (-0.31, -0.58),
    ]
    return [_x(spec, x, y) for x, y in pts]


def paint_face(p, spec):
    """Painterly Bollywood cinema-hoarding portrait head with soft directional chiaroscuro & natural anatomy."""
    skin = spec.skin
    light = mix(shade(skin, 0.24), spec.light, 0.28)
    mid_warm = mix(skin, (0.85, 0.46, 0.30), 0.16)
    dark = mix(shade(skin, -0.34), spec.shadow_tint, 0.38)
    deep = mix(shade(skin, -0.56), spec.shadow_tint, 0.50)
    t = spec.turn
    outline = head_outline(spec)
    shadow_side = 1 if t >= 0 else -1

    # Back hair mass and sculpted ears
    if spec.hair_style in ("long", "bun", "open"):
        hair_back = [_x(spec, x, y) for x, y in (
            (0.0, -0.78), (0.44, -0.62), (0.50, -0.18), (0.46, 0.22),
            (0.38, 0.56) if spec.hair_style == "open" else (0.34, 0.24),
            (-0.38, 0.56) if spec.hair_style == "open" else (-0.34, 0.24),
            (-0.46, 0.22), (-0.50, -0.18), (-0.44, -0.62),
        )]
        p.fill(hair_back, shade(spec.hair, -0.1))
    if spec.hair_style == "bun":
        bx = -0.48 if t >= 0 else 0.48
        p.ellipse(*_x(spec, bx, -0.22), 0.24, 0.22, shade(spec.hair, -0.05))
        p.strokes([(bx - 0.24, -0.44), (bx + 0.24, -0.44), (bx + 0.24, 0.0), (bx - 0.24, 0.0)],
                  shade(spec.hair, 0.2), 180, 0.12, 0.012,
                  lambda x, y: math.atan2(y + 0.22, x - bx) + math.pi / 2, jitter=0.04)
    for side in (-1, 1):
        if side * t > 0.14:
            continue
        ex, ey = _x(spec, side * 0.42, -0.03)
        ear = [(ex, ey - 0.13), (ex + side * 0.075, ey - 0.11), (ex + side * 0.085, ey + 0.03),
               (ex + side * 0.035, ey + 0.14), (ex, ey + 0.11)]
        p.fill(ear, mix(skin, dark, 0.35))
        p.soft_fill([(ex + side * 0.015, ey - 0.06), (ex + side * 0.055, ey - 0.02), (ex + side * 0.035, ey + 0.07)],
                    deep, 0.55, grow=0.18)
        if spec.earrings:
            p.ellipse(ex + side * 0.035, ey + 0.17, 0.035, 0.045, hexrgb(spec.earrings))
            p.ellipse(ex + side * 0.02, ey + 0.155, 0.012, 0.012, (1, 0.95, 0.7), 0.9)

    # Anatomical neck + sternocleidomastoid shading
    if spec.neck:
        neck = [_x(spec, -0.20, 0.32), _x(spec, 0.20, 0.32), _x(spec, 0.26, 0.90), _x(spec, -0.26, 0.90)]
        p.gradient(neck, [(0.0, mix(skin, light, 0.2), 1.0), (0.52, mix(skin, dark, 0.25), 1.0), (1.0, dark, 1.0)],
                   _x(spec, -0.24 * shadow_side, 0.55), _x(spec, 0.26 * shadow_side, 0.55), tension=0.25)
        p.soft_fill([_x(spec, -0.20, 0.36), _x(spec, 0.20, 0.36), _x(spec, 0.21, 0.62), _x(spec, -0.18, 0.56)],
                    deep, 0.62, grow=0.18, steps=6)

    # Smooth painterly chiaroscuro base across face (NO hard vertical cartoon stripe!)
    p.gradient(
        outline,
        [
            (0.0, light, 1.0),
            (0.42, skin, 1.0),
            (0.72, mid_warm, 1.0),
            (0.92, dark, 1.0),
            (1.0, mix(dark, deep, 0.45), 1.0),
        ],
        _x(spec, -0.38 * shadow_side, -0.20),
        _x(spec, 0.42 * shadow_side, 0.15),
    )
    # Soft feathered cheekbone warmth & brow-ridge key highlight
    p.soft_fill([_x(spec, -shadow_side * x, y) for x, y in ((0.08, -0.46), (0.28, -0.42), (0.30, -0.22), (0.10, -0.22))],
                light, 0.28, grow=0.42, steps=8)
    p.soft_fill([_x(spec, -shadow_side * x, y) for x, y in ((0.12, 0.02), (0.32, -0.02), (0.33, 0.16), (0.16, 0.20))],
                light, 0.26, grow=0.42, steps=8)
    p.soft_fill([_x(spec, shadow_side * x, y) for x, y in ((0.26, -0.48), (0.41, -0.28), (0.41, 0.10), (0.32, 0.34), (0.22, 0.38), (0.28, 0.05))],
                dark, 0.28, grow=0.38, steps=8)
    for side in (-1, 1):
        cx, cy = _x(spec, side * 0.23, 0.11)
        p.ellipse(cx, cy, 0.09, 0.055, mix(skin, spec.lips, 0.24), 0.18)
    # Rich multi-tone cinema-hoarding directional oil brushwork
    p.strokes(outline, skin, 460, 0.085, 0.013, lambda x, y: math.atan2(y, x) + math.pi / 2, jitter=0.045, alpha=(0.14, 0.32))
    p.strokes(outline, light, 140, 0.075, 0.012, lambda x, y: -0.35 if shadow_side > 0 else 0.35, jitter=0.03, alpha=(0.08, 0.18),
              bounds=(-0.44 if shadow_side > 0 else 0.0, 0.06 if shadow_side > 0 else 0.44, -0.55, 0.42))
    if spec.stubble:
        jaw = [_x(spec, x, y) for x, y in ((-0.35, 0.12), (-0.22, 0.34), (0.0, 0.50), (0.22, 0.34), (0.35, 0.12), (0.20, 0.25), (0.0, 0.34), (-0.20, 0.25))]
        p.soft_fill(jaw, shade(spec.hair, 0.16), spec.stubble * 0.34, grow=0.16, steps=5)

    # Natural anatomically proportional almond eyes (NO staring cartoon circles!)
    for side in (-1, 1):
        cx, cy = _x(spec, side * 0.165, -0.055)
        far = side * t > 0
        w = 0.078 * (1 - 0.28 * abs(t) if far else 1.0)
        h = 0.028 if not spec.female else 0.033
        socket = [(cx - w * 1.35, cy - h * 0.3), (cx, cy - h * 2.8), (cx + w * 1.35, cy - h * 0.3), (cx + w * 1.05, cy + h * 1.7), (cx - w * 1.05, cy + h * 1.7)]
        p.soft_fill(socket, dark, 0.34 if side == shadow_side else 0.22, grow=0.25, steps=5)
        if spec.eyes_closed:
            p.line([(cx - w, cy), (cx, cy + h * 0.55), (cx + w, cy)], deep, 0.014)
        else:
            white = [(cx - w, cy + h * 0.12), (cx - w * 0.42, cy - h * 0.95), (cx + w * 0.48, cy - h * 0.88),
                     (cx + w, cy + h * 0.08), (cx + w * 0.32, cy + h * 0.72), (cx - w * 0.45, cy + h * 0.62)]
            p.fill(white, (0.88, 0.84, 0.79))
            gx, gy = spec.gaze
            p.ctx.save()
            p.path(white)
            p.ctx.clip()
            ix = cx + gx * w * 0.42 + t * 0.010
            iy = cy + gy * h * 0.6
            p.ellipse(ix, iy, h * 1.08, h * 1.10, spec.iris)
            p.ellipse(ix, iy, h * 0.50, h * 0.52, (0.04, 0.03, 0.03))
            p.ellipse(ix - h * 0.32, iy - h * 0.34, h * 0.24, h * 0.20, (0.98, 0.96, 0.90), 0.88)
            # Soft upper eyelid cast shadow over top 35% of eyeball (crucial for realistic gaze!)
            p.fill([(cx - w * 1.2, cy - h * 1.4), (cx + w * 1.2, cy - h * 1.4),
                    (cx + w * 1.2, cy - h * 0.35), (cx - w * 1.2, cy - h * 0.35)], deep, 0.45)
            p.ctx.restore()
            lid = 0.019 if spec.female else 0.014
            p.line([(cx - w * 1.04, cy + h * 0.14), (cx - w * 0.42, cy - h * 1.02),
                    (cx + w * 0.48, cy - h * 0.92), (cx + w * 1.06, cy + h * 0.02)], (0.09, 0.06, 0.05), lid, 0.92)
            if spec.female:
                p.line([(cx + side * w * 0.92, cy - h * 0.15), (cx + side * w * 1.32, cy - h * 0.52)], (0.09, 0.06, 0.05), 0.013)
            p.line([(cx - w * 0.78, cy + h * 0.85), (cx + w * 0.68, cy + h * 0.78)], deep, 0.007, 0.42)
            p.line([(cx - w * 0.88, cy - h * 1.95), (cx + w * 0.78, cy - h * 2.05)], deep, 0.008, 0.45)
        # Painterly tapered natural eyebrows (gentle horizontal cinema-portrait curve)
        arch = 0.012 + 0.010 * spec.brow
        bw_h = 0.012 if spec.female else 0.017
        b_pts = [
            (cx - w * 1.12, cy - 0.062 + side * 0.004),
            (cx - w * 0.22, cy - 0.070 - arch - bw_h * 0.45),
            (cx + w * 0.50, cy - 0.068 - arch * 0.55),
            (cx + w * 1.12, cy - 0.054),
            (cx + w * 0.48, cy - 0.056 - arch * 0.20 + bw_h * 0.45),
            (cx - w * 0.22, cy - 0.058 - arch * 0.25 + bw_h * 0.55),
            (cx - w * 1.08, cy - 0.052 + side * 0.004),
        ]
        p.soft_fill(b_pts, shade(spec.hair, 0.08), 0.78, grow=0.14, steps=5)

    # Sculpted nose bridge, tip & subtle nostril wings
    nx, ny = _x(spec, 0.0, 0.16)
    side = shadow_side
    p.soft_fill([(nx + side * 0.008, ny - 0.24), (nx + side * 0.065, ny - 0.04),
                 (nx + side * 0.078, ny + 0.032), (nx + side * 0.015, ny + 0.038), (nx + side * 0.025, ny - 0.12)],
                dark, 0.52, grow=0.22, steps=5)
    p.soft_fill([(nx - 0.072, ny + 0.006), (nx - 0.032, ny - 0.028), (nx + 0.036, ny - 0.028),
                 (nx + 0.075, ny + 0.006), (nx + 0.048, ny + 0.042), (nx - 0.048, ny + 0.042)],
                dark, 0.36, grow=0.24, steps=5)
    for s in (-1, 1):
        p.ellipse(nx + s * 0.036, ny + 0.022, 0.017, 0.009, deep, 0.80, angle=s * 0.35)
    p.line([(nx - side * 0.014, ny - 0.21), (nx - side * 0.022, ny - 0.02)], light, 0.015, 0.58)
    p.ellipse(nx - side * 0.012, ny - 0.008, 0.024, 0.017, shade(light, 0.20), 0.62)
    if spec.nose_ring:
        p.ctx.save()
        p.ctx.new_path()
        p.ctx.arc(nx - side * 0.06, ny + 0.04, 0.038, -0.5, 2.6)
        p.ctx.set_source_rgb(*hexrgb("#d9a53a"))
        p.ctx.set_line_width(0.008)
        p.ctx.stroke()
        p.ctx.restore()

    # Natural mouth with warm muted skin-blended lip tones (NOT cartoon maroon lipstick!)
    mx, my = _x(spec, 0.0, 0.31)
    w = 0.115 if spec.female else 0.125
    s = spec.smile
    lip_base = spec.lips if spec.female else mix(skin, spec.lips, 0.42)
    if spec.moustache:
        m_pts = [
            (mx - w * 1.05, my - 0.012), (mx - w * 0.55, my - 0.056), (mx, my - 0.048),
            (mx + w * 0.55, my - 0.056), (mx + w * 1.05, my - 0.012),
            (mx + w * 0.62, my - 0.024), (mx, my - 0.026), (mx - w * 0.62, my - 0.024),
        ]
        p.soft_fill(m_pts, shade(spec.hair, 0.06), 0.85, grow=0.08, steps=4)
        p.strokes(m_pts, shade(spec.hair, 0.22), 55, 0.04, 0.006, lambda x, y: 0.25 if x > mx else -0.25, jitter=0.04, alpha=(0.2, 0.5))
    upper = [(mx - w, my - s * 0.024), (mx - w * 0.42, my - 0.032), (mx, my - 0.022), (mx + w * 0.42, my - 0.032),
             (mx + w, my - s * 0.024), (mx + w * 0.38, my + 0.005), (mx - w * 0.38, my + 0.005)]
    lower = [(mx - w * 0.88, my - s * 0.020), (mx - w * 0.38, my + 0.010), (mx + w * 0.38, my + 0.010),
             (mx + w * 0.88, my - s * 0.020), (mx + w * 0.46, my + 0.056), (mx - w * 0.46, my + 0.056)]
    p.soft_fill(lower, lip_base, 0.88, grow=0.08, steps=4)
    p.soft_fill(upper, shade(lip_base, -0.22), 0.88, grow=0.08, steps=4)
    if s > 0.32:
        p.fill([(mx - w * 0.68, my - 0.003), (mx + w * 0.68, my - 0.003), (mx + w * 0.48, my + 0.020), (mx - w * 0.48, my + 0.020)],
               (0.92, 0.89, 0.83), 0.90)
    p.line([(mx - w * 0.96, my - s * 0.024), (mx, my + 0.004), (mx + w * 0.96, my - s * 0.024)], deep, 0.009, 0.85)
    p.ellipse(mx - w * 0.14, my + 0.032, w * 0.28, 0.010, light, 0.42)
    p.soft_fill([(mx - 0.065, my + 0.075), (mx + 0.065, my + 0.075), (mx + 0.045, my + 0.115), (mx - 0.045, my + 0.115)],
                dark, 0.42, grow=0.25, steps=4)

    # Full expressive Bollywood cinema-style swept hair volume with layered highlights
    hair = spec.hair
    if spec.hair_style == "swept":
        mass = [_x(spec, x, y) for x, y in (
            (-0.44, -0.06), (-0.49, -0.46), (-0.30, -0.78), (0.08, -0.86), (0.42, -0.68),
            (0.49, -0.32), (0.44, -0.10), (0.37, -0.40), (0.14, -0.50), (-0.14, -0.45),
            (-0.34, -0.35), (-0.40, -0.10),
        )]
    elif spec.hair_style == "short":
        mass = [_x(spec, x, y) for x, y in (
            (-0.44, -0.14), (-0.46, -0.52), (-0.22, -0.76), (0.15, -0.78), (0.42, -0.60),
            (0.45, -0.22), (0.39, -0.28), (0.32, -0.48), (0.0, -0.55), (-0.32, -0.48), (-0.39, -0.20),
        )]
    else:
        mass = [_x(spec, x, y) for x, y in (
            (-0.46, 0.08), (-0.49, -0.44), (-0.26, -0.76), (0.10, -0.80), (0.44, -0.62),
            (0.49, -0.18), (0.45, 0.08), (0.38, -0.26), (0.22, -0.48), (0.0, -0.48),
            (-0.22, -0.48), (-0.38, -0.26),
        )]
    p.fill(mass, hair)
    p.strokes(mass, shade(hair, 0.24), 480, 0.18, 0.012,
              lambda x, y: math.atan2(y + 0.1, x) + math.pi / 2.2, jitter=0.04, alpha=(0.22, 0.55))
    # Clip crown sheen strictly inside hair mass so it never bleeds over the forehead!
    p.ctx.save()
    p.path(mass, True, 0.5)
    p.ctx.clip()
    sheen = [_x(spec, x, y) for x, y in ((-0.26, -0.68), (0.04, -0.78), (0.26, -0.68), (0.04, -0.64))]
    p.soft_fill(sheen, mix(shade(hair, 0.38), (0.48, 0.52, 0.58), 0.30), 0.32, grow=0.22, steps=5)
    p.ctx.restore()
    if spec.bindi:
        bx, by = _x(spec, 0.0, -0.17)
        p.ellipse(bx, by, 0.026, 0.028, hexrgb(spec.bindi))
    if spec.flowers:
        fx, fy = _x(spec, -0.44 if t >= 0 else 0.44, -0.42)
        for k in range(7):
            a = k / 7 * math.pi * 1.4 - 0.4
            p.ellipse(fx + math.cos(a) * 0.12, fy + math.sin(a) * 0.12 + 0.1, 0.045, 0.045, hexrgb(spec.flowers))
            p.ellipse(fx + math.cos(a) * 0.12, fy + math.sin(a) * 0.12 + 0.1, 0.017, 0.017, hexrgb("#f6d66e"))


# ---------------------------------------------------------------- bodies

def paint_jacket_bust(p, spec, jacket="#2d5f9a", shirt="#d9d4c8", collar_up=True, lapel=True, turn_body=0.15):
    """Shoulders and an open jacket over a collared shirt (male hero bust)."""
    j = hexrgb(jacket)
    jd, jl = shade(j, -0.42), shade(j, 0.22)
    b = turn_body
    body = [(-1.25 + b, 2.6), (-1.18 + b, 1.35), (-0.95 + b, 0.95), (-0.32, 0.72), (0.0, 0.8), (0.32, 0.72),
            (0.98 + b, 0.95), (1.22 + b, 1.35), (1.3 + b, 2.6)]
    p.fill(body, j, tension=0.35)
    p.fill([(0.15, 0.82), (0.98 + b, 0.95), (1.22 + b, 1.35), (1.3 + b, 2.6), (0.55, 2.6), (0.42, 1.4)], jd, 0.7)
    p.fill([(-1.18 + b, 1.35), (-0.95 + b, 0.95), (-0.55, 0.85), (-0.7, 1.4), (-0.9, 2.6), (-1.25 + b, 2.6)], jl, 0.35)
    p.strokes(body, j, 900, 0.32, 0.03, lambda x, y: 1.35 + 0.25 * x, jitter=0.06, alpha=(0.15, 0.35))
    # Shirt opening and collar.
    p.fill([(-0.24, 0.78), (0.24, 0.78), (0.14, 1.7), (-0.12, 1.7)], hexrgb(shirt), tension=0.2)
    p.fill([(-0.06, 0.95), (0.08, 0.95), (0.05, 1.7), (-0.04, 1.7)], shade(hexrgb(shirt), -0.25), 0.5, tension=0.2)
    p.fill([(-0.25, 0.7), (-0.02, 0.9), (-0.14, 1.12), (-0.36, 0.9)], shade(hexrgb(shirt), 0.1), tension=0.2)
    p.fill([(0.25, 0.7), (0.02, 0.9), (0.15, 1.1), (0.37, 0.9)], shade(hexrgb(shirt), -0.15), tension=0.2)
    if lapel:
        p.fill([(-0.36, 0.8), (-0.14, 1.12), (-0.18, 1.6), (-0.48, 1.0)], jl, 0.85, tension=0.2)
        p.fill([(0.36, 0.8), (0.16, 1.12), (0.2, 1.6), (0.52, 1.0)], jd, 0.85, tension=0.2)
    if collar_up:
        p.fill([(-0.5, 0.92), (-0.28, 0.6), (-0.2, 0.72), (-0.36, 1.0)], jl, 0.9, tension=0.2)
        p.fill([(0.5, 0.92), (0.28, 0.6), (0.2, 0.72), (0.36, 1.0)], jd, 0.9, tension=0.2)
    for x0 in (-0.85, 0.75):
        p.line([(x0, 1.3), (x0 + 0.08, 1.8), (x0 + 0.02, 2.4)], jd, 0.03, 0.6)


def paint_saree_bust(p, spec, blouse="#b8264a", saree="#e5a62a", border="#c3372b", necklace="#e0b347", turn_body=-0.1):
    """Shoulders in a blouse with a draped saree pallu and gold jewellery (classic heroine bust)."""
    bl, sa, bo = hexrgb(blouse), hexrgb(saree), hexrgb(border)
    skin = spec.skin
    b = turn_body
    shoulders = [(-1.1 + b, 2.6), (-1.05 + b, 1.3), (-0.8 + b, 0.98), (-0.28, 0.8), (0.0, 0.86), (0.28, 0.8),
                 (0.82 + b, 0.98), (1.06 + b, 1.3), (1.12 + b, 2.6)]
    p.fill(shoulders, mix(skin, shade(skin, -0.3), 0.3), tension=0.35)
    p.fill([(-1.08 + b, 1.35), (-0.78 + b, 1.0), (-0.3, 1.25), (-0.35, 2.6), (-1.1 + b, 2.6)], bl, tension=0.3)
    p.fill([(1.08 + b, 1.35), (0.8 + b, 1.0), (0.3, 1.25), (0.35, 2.6), (1.12 + b, 2.6)], shade(bl, -0.2), tension=0.3)
    pallu = [(-0.95 + b, 0.98), (-0.6, 1.0), (0.2, 1.7), (0.9, 2.6), (-0.15, 2.6), (-0.9 + b, 1.6)]
    p.fill(pallu, sa, tension=0.4)
    p.strokes(pallu, shade(sa, 0.15), 520, 0.3, 0.028, -0.85, jitter=0.05)
    p.line([(-0.6, 1.0), (0.2, 1.7), (0.9, 2.6)], bo, 0.09)
    p.line([(-0.55, 1.08), (0.15, 1.78), (0.8, 2.6)], hexrgb(necklace), 0.025, 0.85)
    # Neck jewellery.
    nk = hexrgb(necklace)
    p.line([(-0.2, 0.83), (0.0, 1.02), (0.2, 0.83)], nk, 0.045)
    for k in range(9):
        a = math.pi * (0.15 + 0.7 * k / 8)
        p.ellipse(math.cos(a) * -0.22, 0.83 + math.sin(a) * 0.2, 0.028, 0.035, nk)
    p.ellipse(0.0, 1.09, 0.06, 0.07, shade(hexrgb(border), -0.1))


def paint_sticker_face(p, spec, rim="#f1ece2", base=None):
    """A cut-paper paste-up head: a white-rimmed cut-out with a simple painted face."""
    outline = head_outline(spec)
    grown = [(x * 1.12, y * 1.1 - 0.02) for x, y in outline]
    p.fill(grown, hexrgb(rim))
    if base:
        p.fill(outline, hexrgb(base))
    paint_face(p, spec)


def _ring_points(rx, ry, count=28, wobble=0.0, rng=None, notch=None):
    """A closed outline (ellipse-ish) with optional hand-cut wobble and a torn notch at angle `notch`."""
    pts = []
    for k in range(count):
        a = 2 * math.pi * k / count
        r = 1.0 + (rng.uniform(-wobble, wobble) if rng is not None and wobble else 0.0)
        if notch is not None:
            d = math.atan2(math.sin(a - notch), math.cos(a - notch))
            if abs(d) < 0.32:
                r *= 0.8 + 0.2 * abs(d) / 0.32
        pts.append((rx * r * math.cos(a), ry * r * math.sin(a)))
    return pts


def paste_up(p, outline, ground, motif, rim=(0.94, 0.91, 0.84), rim_shadow=0.35, rim_width=0.035, finish=None):
    """One wheat-pasted print: printed ground cut along `outline`, the motif clipped inside, a thin paper rim."""
    p.line(outline + outline[:1], (0.1, 0.08, 0.07), 0.06, rim_shadow * 0.5, tension=0.4)
    p.fill(outline, ground, tension=0.4)
    p.ctx.save()
    p.path(outline, True, 0.4)
    p.ctx.clip()
    motif()
    if finish:
        finish()
    p.ctx.restore()
    p.line(outline + outline[:1], rim, rim_width, 0.95, tension=0.4)


def print_overlay(p, style, ink, rng, strength=0.25):
    """Printing-method texture inside a clipped paste-up: engraved cross-hatching or a halftone screen."""
    ctx = p.ctx
    k = hexrgb(ink)
    if style == "hatch":
        for angle in (0.7, -0.7):
            ctx.save()
            ctx.rotate(angle)
            for i in range(-22, 23):
                x = i * 0.055
                ctx.move_to(x, -1.2)
                ctx.line_to(x + rng.uniform(-0.02, 0.02), 1.2)
            ctx.set_source_rgba(*k, strength)
            ctx.set_line_width(0.012)
            ctx.stroke()
            ctx.restore()
    elif style == "halftone":
        for i in range(-16, 17):
            for j in range(-16, 17):
                x, y = i * 0.07 + (0.035 if j % 2 else 0.0), j * 0.07
                r = 0.012 + 0.012 * (0.5 + 0.5 * math.sin(x * 4.0 + y * 3.0))
                ctx.arc(x, y, r, 0, 2 * math.pi)
                ctx.new_sub_path()
        ctx.set_source_rgba(*k, strength)
        ctx.fill()
    elif style == "fade":
        p.soft_fill(_ring_points(rng.uniform(0.25, 0.45), rng.uniform(0.2, 0.4)), (0.95, 0.92, 0.85), strength, grow=0.4)


def paint_glasses(p, spec, ink="#1c1715"):
    k = hexrgb(ink)
    for s in (-1, 1):
        cx, cy = _x(spec, s * 0.155, -0.02)
        p.ctx.save()
        p.ctx.translate(cx, cy)
        p.ctx.scale(0.12, 0.085)
        p.ctx.arc(0, 0, 1, 0, 2 * math.pi)
        p.ctx.restore()
        p.ctx.set_source_rgba(*k, 0.9)
        p.ctx.set_line_width(0.022)
        p.ctx.stroke()
    a, b = _x(spec, -0.04, -0.03), _x(spec, 0.04, -0.03)
    p.line([a, b], k, 0.02, 0.9)


def paint_headscarf(p, spec, colour="#c84644"):
    col = hexrgb(colour)
    scarf = [_x(spec, x, y) for x, y in ((-0.5, 0.25), (-0.52, -0.35), (-0.32, -0.78), (0.05, -0.86), (0.4, -0.74),
                                           (0.52, -0.3), (0.5, 0.3), (0.62, 0.75), (0.2, 0.9), (0.4, 0.4), (0.3, -0.45),
                                           (0.0, -0.58), (-0.3, -0.45), (-0.38, 0.1))]
    p.fill(scarf, col)
    for k in range(3):
        p.line([_x(spec, -0.45 + 0.05 * k, 0.1 - 0.25 * k), _x(spec, -0.1, -0.62 + 0.04 * k), _x(spec, 0.35, -0.5 + 0.05 * k)],
               shade(col, -0.35), 0.02, 0.6)


def paint_profile_print(p, ground, ink, hair, facing=1, rng=None):
    """An original side-view head printed in one dark ink over a flat colour ground."""
    s = facing
    p.ctx.save()
    p.ctx.scale(s, 1)
    head = [(0.32, -0.62), (0.05, -0.68), (-0.25, -0.55), (-0.36, -0.25), (-0.33, 0.05), (-0.22, 0.28), (-0.08, 0.36),
            (0.12, 0.5), (0.26, 0.48), (0.28, 0.38), (0.32, 0.3), (0.3, 0.22), (0.36, 0.18), (0.34, 0.1), (0.46, 0.02),
            (0.38, -0.08), (0.36, -0.22), (0.4, -0.4)]
    neck = [(-0.22, 0.28), (0.08, 0.42), (0.12, 0.9), (-0.3, 0.9)]
    p.fill(neck, ink, 0.95, tension=0.3)
    p.fill(head, ink, 0.95, tension=0.45)
    p.fill([(0.3, -0.62), (0.05, -0.74), (-0.3, -0.6), (-0.42, -0.3), (-0.4, 0.0), (-0.25, -0.05), (-0.05, -0.38),
            (0.22, -0.4), (0.38, -0.45)], hair, 0.95, tension=0.45)
    p.line([(0.24, -0.02), (0.31, -0.04)], ground, 0.035, 0.9)
    p.line([(0.12, 0.32), (0.27, 0.3)], ground, 0.02, 0.8)
    for k in range(9):
        y = -0.5 + k * 0.1
        p.line([(-0.36, y), (-0.2, y + 0.03)], shade(hair, 0.2), 0.012, 0.6)
    p.ctx.restore()


def paint_folk_mask(p, kind, clay, accent, ink, rng):
    """Original terracotta folk masks: a petalled sun, a crescent moon face and a leaf spirit."""
    c, a, k = hexrgb(clay), hexrgb(accent), hexrgb(ink)
    if kind == "sun":
        petals = []
        for i in range(24):
            ang = 2 * math.pi * i / 24
            r = 0.62 if i % 2 == 0 else 0.48
            petals.append((r * math.cos(ang), r * math.sin(ang)))
        p.fill(petals, a, tension=0.1)
        p.fill(_ring_points(0.44, 0.46), c)
        p.soft_fill(_ring_points(0.3, 0.32), shade(c, 0.25), 0.5, grow=0.3)
        for sx in (-1, 1):
            p.fill([(sx * 0.26, -0.06), (sx * 0.15, -0.13), (sx * 0.05, -0.06), (sx * 0.15, -0.02)], k, tension=0.5)
            p.line([(sx * 0.3, -0.2), (sx * 0.15, -0.26), (sx * 0.04, -0.2)], k, 0.025, 0.9)
        p.line([(0.0, -0.12), (-0.02, 0.1), (0.05, 0.13)], k, 0.022, 0.85)
        p.line([(-0.14, 0.24), (0.0, 0.29), (0.14, 0.24)], k, 0.03, 0.9)
        p.ellipse(0.0, -0.32, 0.035, 0.035, a)
    elif kind == "moon":
        p.fill(_ring_points(0.5, 0.52), shade(a, -0.15))
        p.fill([(0.05, -0.5), (0.35, -0.38), (0.48, 0.0), (0.35, 0.38), (0.05, 0.5), (0.22, 0.2), (0.26, -0.15)], c,
               tension=0.5)
        p.line([(0.2, -0.12), (0.32, -0.16)], k, 0.03, 0.9)
        p.line([(0.27, 0.02), (0.36, 0.06), (0.3, 0.1)], k, 0.02, 0.85)
        p.line([(0.18, 0.2), (0.3, 0.22)], k, 0.025, 0.85)
        for i in range(6):
            ang = rng.uniform(0, 2 * math.pi)
            r = rng.uniform(0.1, 0.38)
            p.ellipse(-0.15 + r * math.cos(ang) * 0.6, r * math.sin(ang), 0.025, 0.025, shade(a, 0.3), 0.8)
    else:
        leaf = [(0.0, -0.62), (0.3, -0.35), (0.38, 0.05), (0.22, 0.4), (0.0, 0.6), (-0.22, 0.4), (-0.38, 0.05), (-0.3, -0.35)]
        p.fill(leaf, c, tension=0.5)
        p.line([(0.0, -0.58), (0.0, 0.58)], shade(c, -0.35), 0.02, 0.7)
        for i in range(5):
            y = -0.4 + i * 0.18
            for sx in (-1, 1):
                p.line([(0.0, y), (sx * 0.16, y - 0.06), (sx * 0.28, y - 0.03)], shade(c, -0.3), 0.012, 0.6)
        for sx in (-1, 1):
            p.ellipse(sx * 0.13, -0.08, 0.07, 0.04, hexrgb("#f1ead8"))
            p.ellipse(sx * 0.13, -0.08, 0.03, 0.03, k)
        p.line([(-0.1, 0.22), (0.0, 0.18), (0.1, 0.22)], a, 0.035, 0.9)


def paint_cutout(p, kind, colour, ink, rng):
    """Abstract paste-up shapes that fill the gaps between portraits."""
    col, k = hexrgb(colour), hexrgb(ink)
    if kind == "hand":
        palm = [(-0.32, 0.55), (-0.38, 0.05), (-0.5, -0.25), (-0.4, -0.3), (-0.22, -0.05), (-0.22, -0.55), (-0.1, -0.58),
                (-0.06, -0.12), (-0.02, -0.66), (0.1, -0.64), (0.1, -0.12), (0.18, -0.58), (0.3, -0.55), (0.24, -0.05),
                (0.34, -0.4), (0.44, -0.36), (0.36, 0.1), (0.3, 0.55)]
        p.fill(palm, col, tension=0.3)
        p.ellipse(-0.02, 0.15, 0.13, 0.13, k, 0.85)
        p.ellipse(-0.02, 0.15, 0.07, 0.07, col)
    elif kind == "flower":
        for i in range(8):
            ang = 2 * math.pi * i / 8
            p.ellipse(0.3 * math.cos(ang), 0.3 * math.sin(ang), 0.2, 0.12, col, angle=ang)
        p.ellipse(0.0, 0.0, 0.16, 0.16, k)
        p.ellipse(0.0, 0.0, 0.07, 0.07, shade(col, 0.4))
    elif kind == "ticket":
        p.fill([(-0.55, -0.32), (0.55, -0.32), (0.55, 0.32), (-0.55, 0.32)], col, tension=0.0)
        for i in range(7):
            x = -0.45 + i * 0.15
            p.line([(x, -0.22), (x, 0.22)], k, 0.03, 0.7)
        p.line([(-0.5, -0.27), (0.5, -0.27)], shade(col, 0.4), 0.02, 0.8)
    else:
        for i in range(60):
            x, y = rng.uniform(-0.5, 0.5), rng.uniform(-0.5, 0.5)
            r = 0.06 * (1 - (x * x + y * y) ** 0.5)
            if r > 0.005:
                p.ellipse(x, y, r, r, k, 0.9)


def paint_folded_arms_figure(p, spec, jacket="#4f7aa8", tee="#2f3134", length=4.2, arm_tilt=0.0, folds=None):
    """Original standing hero, arms folded, open collared jacket; light from the upper left.

    Units are head units (y down, head centred on the origin); `length` is how far the
    jacket runs below the chin so the figure can stand on the wall's plinth.
    """
    j = hexrgb(jacket)
    jl, jh, jd, jdd = shade(j, 0.16), shade(j, 0.34), shade(j, -0.32), shade(j, -0.55)
    skin = spec.skin
    sd = mix(shade(skin, -0.38), spec.shadow_tint, 0.35)
    t = hexrgb(tee)

    # Neck and tee.
    p.fill([(-0.2, 0.3), (0.2, 0.3), (0.26, 1.05), (-0.26, 1.05)], mix(skin, sd, 0.3), tension=0.2)
    p.fill([(0.02, 0.4), (0.2, 0.32), (0.25, 1.0), (0.02, 1.0)], sd, 0.7, tension=0.2)
    p.fill([(-0.42, 0.95), (0.0, 1.2), (0.42, 0.95), (0.5, length), (-0.5, length)], t, tension=0.25)
    p.fill([(0.0, 1.2), (0.42, 0.95), (0.5, length), (0.1, length)], shade(t, -0.35), 0.6, tension=0.25)

    # Jacket body: two fronts and shoulders.
    left_front = [(-1.32, 1.4), (-1.1, 1.0), (-0.55, 0.86), (-0.3, 0.95), (-0.18, 1.9), (-0.32, length), (-1.38, length)]
    right_front = [(1.3, 1.4), (1.08, 1.0), (0.55, 0.86), (0.3, 0.95), (0.2, 1.9), (0.34, length), (1.36, length)]
    p.fill(left_front, jl, tension=0.3)
    p.fill(right_front, jd, tension=0.3)
    texture = 160 if folds else 700
    p.strokes(left_front, jl, texture, 0.34, 0.035, lambda x, y: 1.45 + 0.15 * x, jitter=0.03, alpha=(0.06, 0.16))
    p.strokes(right_front, jd, texture, 0.34, 0.035, lambda x, y: 1.7 - 0.15 * x, jitter=0.03, alpha=(0.06, 0.16))
    # Light on the near shoulder, core shadow down the far side.
    p.fill([(-1.3, 1.42), (-1.08, 1.02), (-0.6, 0.9), (-0.75, 1.3), (-1.05, 1.9), (-1.32, 2.2)], jh, 0.55, tension=0.4)
    p.fill([(0.75, 1.0), (1.1, 1.05), (1.32, 1.45), (1.38, length), (0.95, length), (1.0, 2.0)], jdd, 0.45, tension=0.4)
    # Upturned collar and lapels.
    p.fill([(-0.62, 0.86), (-0.3, 0.55), (-0.18, 0.72), (-0.28, 1.15), (-0.5, 1.3)], jh, tension=0.2)
    p.fill([(0.62, 0.86), (0.3, 0.55), (0.18, 0.72), (0.28, 1.15), (0.5, 1.3)], jd, tension=0.2)
    p.line([(-0.3, 0.56), (-0.18, 0.74), (-0.28, 1.15)], jdd, 0.025, 0.8)
    p.line([(0.3, 0.56), (0.18, 0.74), (0.28, 1.15)], jdd, 0.025, 0.8)
    if folds:
        _denim_folds(p, folds, left_front, right_front, length)
    # Denim seams and stitched pocket flaps.
    for side in (-1, 1):
        p.line([(side * 0.95, 1.55), (side * 0.5, 1.62)], jdd if side > 0 else jd, 0.028, 0.75)
        p.line([(side * 0.96, 1.6), (side * 0.5, 1.67)], hexrgb("#c8a56a"), 0.008, 0.6)
    # Folded arms: far forearm under, near forearm over, a fist gripping the far upper arm.
    p.fill([(1.32, 1.5), (1.42, 2.3), (1.25, 2.75), (0.95, 2.7), (0.98, 2.0)], jd, tension=0.35)
    p.fill([(-1.34, 1.5), (-1.45, 2.3), (-1.3, 2.78), (-0.98, 2.72), (-1.0, 2.0)], jl, tension=0.35)
    p.ctx.save()
    p.ctx.translate(0.1, 2.5)
    p.ctx.rotate(arm_tilt)
    p.ctx.translate(-0.1, -2.5)
    under = [(1.3, 2.35), (0.4, 2.05), (-0.75, 2.1), (-0.8, 2.45), (0.35, 2.5), (1.25, 2.78)]
    p.fill(under, jd, tension=0.35)
    over = [(-1.34, 2.3), (-0.3, 2.2), (0.85, 2.3), (1.05, 2.62), (-0.2, 2.78), (-1.3, 2.8)]
    p.fill(over, j, tension=0.35)
    p.fill([(-1.34, 2.3), (-0.3, 2.2), (0.6, 2.28), (-0.3, 2.38), (-1.2, 2.45)], jh, 0.6, tension=0.35)
    p.strokes(over, j, 500, 0.3, 0.03, 0.08, jitter=0.05, alpha=(0.12, 0.3))
    p.line([(-1.25, 2.82), (-0.2, 2.8), (1.0, 2.65)], jdd, 0.035, 0.7)
    for x, y, w in ((-0.62, 2.42, 0.06), (0.2, 2.45, 0.05)):
        p.line([(x - 0.18, y - 0.05), (x, y), (x + 0.2, y - 0.04)], jd, w * 0.5, 0.5)
    cuff = [(0.85, 2.3), (1.0, 2.28), (1.08, 2.64), (0.95, 2.66)]
    p.fill(cuff, jh, tension=0.2)
    fist = [(1.0, 2.2), (1.2, 2.12), (1.34, 2.25), (1.36, 2.55), (1.2, 2.68), (1.03, 2.62)]
    p.fill(fist, mix(skin, sd, 0.15), tension=0.45)
    p.fill([(1.18, 2.14), (1.34, 2.25), (1.36, 2.55), (1.22, 2.66)], sd, 0.65, tension=0.45)
    for k in range(3):
        y = 2.27 + k * 0.11
        p.line([(1.05, y + 0.02), (1.22, y), (1.33, y + 0.03)], shade(sd, -0.2), 0.012, 0.7)
    if folds:
        hi, lo = hexrgb(folds["hi"]), hexrgb(folds["lo"])
        p.soft_fill([(-1.25, 2.3), (-0.5, 2.22), (0.5, 2.27), (0.45, 2.36), (-0.5, 2.33), (-1.25, 2.4)], hi, 0.55, grow=0.2)
        for x in (-0.85, -0.2, 0.45):
            p.soft_fill([(x - 0.12, 2.38), (x + 0.02, 2.42), (x + 0.12, 2.68), (x - 0.02, 2.66)], lo, 0.45, grow=0.25)
        p.soft_fill([(-1.3, 2.62), (-0.2, 2.6), (0.8, 2.55), (0.9, 2.66), (-0.2, 2.8), (-1.3, 2.82)], lo, 0.5, grow=0.1)
    p.ctx.restore()
    # Hem and belt line low on the wall.
    p.line([(-1.36, 3.55), (-0.32, 3.62)], jdd, 0.05, 0.6)
    p.line([(0.34, 3.62), (1.34, 3.55)], jdd, 0.05, 0.6)


def _denim_folds(p, folds, left_front, right_front, length):
    """Poster-painting denim: a few broad lit planes and connected shadow masses, then large broken strokes."""
    hi, lo, deep = hexrgb(folds["hi"]), hexrgb(folds["lo"]), hexrgb(folds.get("deep", "#14171a"))
    p.soft_fill([(-1.22, 1.45), (-0.85, 1.08), (-0.55, 1.2), (-0.62, 1.72), (-0.98, 1.98), (-1.25, 1.9)], hi, 0.62, grow=0.16)
    p.soft_fill([(-1.18, 2.95), (-0.75, 3.05), (-0.62, 3.55), (-1.1, 3.75)], hi, 0.35, grow=0.2)
    p.soft_fill([(1.02, 1.55), (1.24, 1.62), (1.3, 2.45), (1.1, 2.3)], mix(hi, lo, 0.45), 0.4, grow=0.25)
    masses = [
        [(-1.28, 1.7), (-0.85, 1.86), (-0.45, 2.06), (-0.5, 2.18), (-0.95, 2.02), (-1.3, 1.86)],
        [(-1.3, 2.95), (-0.9, 3.1), (-0.5, 3.15), (-0.55, 3.3), (-1.0, 3.25), (-1.32, 3.12)],
        [(0.55, 1.15), (0.95, 1.25), (1.2, 1.7), (1.0, 2.1), (0.7, 1.7)],
        [(1.3, 2.9), (0.95, 3.05), (0.6, 3.2), (0.62, 3.4), (1.0, 3.3), (1.33, 3.1)],
        [(-0.62, 2.9), (-0.3, 3.4), (-0.25, 3.9), (-0.45, 3.85), (-0.7, 3.3)],
        [(0.28, 2.95), (0.55, 3.5), (0.5, 3.95), (0.32, 3.9), (0.22, 3.4)],
    ]
    for mass in masses:
        p.soft_fill(mass, lo, 0.55, grow=0.22)
    p.soft_fill([(-0.45, 0.9), (-0.25, 0.95), (-0.22, 1.5), (-0.4, 1.4)], deep, 0.6, grow=0.15)
    p.soft_fill([(0.25, 0.95), (0.45, 0.9), (0.42, 1.5), (0.22, 1.5)], deep, 0.65, grow=0.15)
    p.soft_fill([(0.95, 2.45), (1.38, 2.5), (1.4, 2.85), (0.95, 2.8)], deep, 0.45, grow=0.2)
    p.strokes(left_front, hi, 22, 0.5, 0.065, lambda x, y: 1.25 + 0.2 * x, jitter=0.03, alpha=(0.16, 0.38), spread=0.16)
    p.strokes(right_front, lo, 18, 0.55, 0.075, lambda x, y: 1.9 - 0.2 * x, jitter=0.03, alpha=(0.2, 0.42), spread=0.16)
    p.strokes(left_front, lo, 8, 0.45, 0.05, lambda x, y: 1.0, jitter=0.02, alpha=(0.15, 0.3), spread=0.2)


def paint_coat_bust(p, spec, coat="#5a3a2c", top="#c8372d", length=4.0, collar=True, widths=(1.0, 1.0), lift=0.0,
                    folds=None, vee=None):
    """Original arms-down bust in an open coat over a roll-neck, light from the upper left.

    `widths` stretch the near/far halves of the coat (a wide hoarding figure), `lift` raises the
    shoulders toward the chin for a shorter neck, `folds` adds painted cloth folds and sheen.
    """
    p.ctx.save()
    p.ctx.translate(0.0, -lift)
    _coat_bust(p, spec, coat, top, length + lift, collar, widths, folds, vee)
    p.ctx.restore()


def _coat_bust(p, spec, coat, top, length, collar, widths, folds, vee=None):
    def W(points):
        return [(x * (widths[0] if x < 0 else widths[1]), y) for x, y in points]

    c = hexrgb(coat)
    cl, ch, cd, cdd = shade(c, 0.15), shade(c, 0.32), shade(c, -0.35), shade(c, -0.58)
    if folds:
        ch, cdd = mix(ch, hexrgb(folds["hi"]), 0.35), mix(cdd, hexrgb(folds["deep"]), 0.45)
        cl, cd = shade(c, 0.04), shade(c, -0.22)
    t = hexrgb(top)
    skin = spec.skin
    sd = mix(shade(skin, -0.38), spec.shadow_tint, 0.35)
    p.fill([(-0.2, 0.3), (0.2, 0.3), (0.24, 0.95), (-0.24, 0.95)], mix(skin, sd, 0.3), tension=0.2)
    p.fill([(0.03, 0.4), (0.2, 0.32), (0.24, 0.95), (0.03, 0.95)], sd, 0.6, tension=0.2)
    # Roll-neck and the visible top.
    p.fill([(-0.3, 0.78), (0.3, 0.78), (0.33, 1.0), (-0.33, 1.0)], shade(t, 0.08), tension=0.3)
    vneck = W([(-0.45, 0.95), (0.45, 0.95), (0.6, length), (-0.6, length)])
    p.fill(vneck, t, tension=0.25)
    p.fill(W([(0.05, 1.0), (0.45, 0.95), (0.6, length), (0.15, length)]), shade(t, -0.3), 0.55, tension=0.25)
    p.strokes(vneck, t, 260, 0.25, 0.03, 1.5, jitter=0.03, alpha=(0.06, 0.18))
    if folds:
        p.soft_fill(W([(-0.4, 1.0), (-0.1, 1.05), (-0.15, 1.8), (-0.45, 1.6)]), shade(t, 0.25), 0.5, grow=0.2)
        for k in range(3):
            y = 1.25 + k * 0.32
            p.line(W([(-0.42, y), (-0.1, y + 0.08), (0.3, y + 0.02)]), shade(t, -0.4), 0.03, 0.45)
    if vee:
        # The lapels sweep inward and cross, leaving the roll-neck as a compact V.
        left = W([(-1.42, length), (-1.38, 1.5), (-1.15, 1.02), (-0.55, 0.86), (-0.3, 1.0), (0.04, vee), (0.22, vee + 0.5),
                  (0.16, length)])
        right = W([(1.42, length), (1.38, 1.5), (1.15, 1.02), (0.55, 0.86), (0.3, 1.0), (-0.02, vee + 0.08), (-0.12, length)])
        p.fill(right, cd, tension=0.3)
        p.fill(left, cl, tension=0.3)
        p.soft_fill(W([(0.04, vee), (0.22, vee + 0.5), (0.18, vee + 1.2), (0.0, vee + 0.6)]), shade(c, -0.5), 0.5, grow=0.2)
    else:
        left = W([(-1.42, length), (-1.38, 1.5), (-1.15, 1.02), (-0.55, 0.86), (-0.3, 1.0), (-0.42, 2.2), (-0.72, length)])
        right = W([(1.42, length), (1.38, 1.5), (1.15, 1.02), (0.55, 0.86), (0.3, 1.0), (0.42, 2.2), (0.72, length)])
        p.fill(left, cl, tension=0.3)
        p.fill(right, cd, tension=0.3)
    texture = 120 if folds else 600
    p.strokes(left, cl, texture, 0.36, 0.04, lambda x, y: 1.5 + 0.1 * x, jitter=0.03, alpha=(0.05, 0.14))
    p.strokes(right, cd, texture, 0.36, 0.04, lambda x, y: 1.65 - 0.1 * x, jitter=0.03, alpha=(0.05, 0.14))
    p.soft_fill(W([(-1.38, 1.5), (-1.15, 1.02), (-0.7, 0.92), (-0.95, 1.4), (-1.3, 2.4)]), ch, 0.28 if folds else 0.5,
                grow=0.25)
    p.fill(W([(0.8, 1.0), (1.15, 1.05), (1.38, 1.5), (1.42, length), (1.05, length), (1.0, 2.2)]), cdd, 0.45, tension=0.4)
    if folds:
        hi, deep = hexrgb(folds["hi"]), hexrgb(folds["deep"])
        sienna = mix(c, (0.64, 0.34, 0.18), 0.48)
        rim_cream = (0.99, 0.75, 0.32)
        # Smooth curved oil-painted cloth volume transitions across coat shoulders & lapels (NO vertical grey streaks!)
        p.soft_fill(W([(-1.26, 1.18), (-0.98, 0.98), (-0.68, 1.06), (-0.82, 1.56), (-1.22, 1.88)]), sienna, 0.52, grow=0.34, steps=9)
        # Tight warm golden-cream contour rim hugging ONLY the outer curved right-shoulder silhouette (stays warm golden after vignette!)
        p.soft_fill(W([(1.06, 1.03), (1.24, 1.12), (1.39, 1.48), (1.35, 1.66), (1.20, 1.24)]), rim_cream, 0.64, grow=0.07, steps=7)
        p.line(W([(1.05, 1.03), (1.23, 1.12), (1.38, 1.47)]), (1.0, 0.82, 0.42), 0.038, 0.72)
        p.soft_fill(W([(0.22, 1.06), (0.66, 1.18), (0.58, 2.08), (0.16, 1.82)]), sienna, 0.42, grow=0.36, steps=9)
        masses = [[(-1.35, 1.75), (-1.0, 2.05), (-0.75, 2.6), (-0.9, 2.7), (-1.2, 2.2)],
                  [(-1.3, 2.75), (-0.9, 3.0), (-0.7, 3.6), (-0.95, 3.7), (-1.3, 3.2)],
                  [(1.35, 1.7), (1.05, 2.0), (0.8, 2.6), (0.95, 2.75), (1.25, 2.25)],
                  [(1.3, 2.8), (0.95, 3.1), (0.8, 3.7), (1.05, 3.75), (1.35, 3.25)],
                  [(-0.6, 1.4), (-0.42, 1.9), (-0.5, 2.6), (-0.65, 2.3)],
                  [(0.32, 2.05), (0.68, 2.45), (0.58, 3.25), (0.28, 2.95)]]
        for k, mass in enumerate(masses):
            p.soft_fill(W(mass), deep if k in (2, 3) else shade(c, -0.42), 0.52, grow=0.32, steps=8)
        p.strokes(left, sienna, 48, 0.44, 0.048, lambda x, y: 1.38 + 0.16 * x, jitter=0.03, alpha=(0.08, 0.20), spread=0.20)
        p.strokes(right, deep, 32, 0.50, 0.052, lambda x, y: 1.72 - 0.14 * x, jitter=0.02, alpha=(0.10, 0.22), spread=0.16)
    if collar:
        p.fill(W([(-0.55, 0.86), (-0.3, 1.0), (-0.38, 1.7), (-0.75, 1.15)]), mix(ch, cl, 0.55) if folds else ch, 0.9,
               tension=0.2)
        p.fill(W([(0.55, 0.86), (0.3, 1.0), (0.38, 1.7), (0.78, 1.15)]), cdd, 0.9, tension=0.2)
        p.line(W([(-0.3, 1.0), (-0.38, 1.7), (-0.42, 2.2)]), cdd, 0.03, 0.7)
        p.line(W([(0.3, 1.0), (0.38, 1.7), (0.42, 2.2)]), cdd, 0.03, 0.7)
    if folds:
        p.line(W([(-1.18, 2.72), (-0.9, 2.69), (-0.62, 2.72)]), cdd, 0.035, 0.75)
        p.line(W([(-1.16, 2.76), (-0.62, 2.76)]), ch, 0.012, 0.5)
    else:
        p.fill([(-1.15, 2.75), (-0.62, 2.72), (-0.6, 2.82), (-1.15, 2.86)], cdd, 0.7, tension=0.2)
        p.fill([(-1.02, 2.58), (-0.78, 2.56), (-0.8, 2.72), (-1.0, 2.73)], hexrgb("#f1ede3"), 0.95, tension=0.3)
    for k in range(3):
        y = 1.9 + k * 0.55
        x = -0.38 + 0.02 * k
        p.ellipse(x * widths[0], y, 0.035, 0.035, shade(c, -0.6), 0.9)


def paint_turban(p, spec, colour="#e0742c"):
    """A wrapped turban over the crown (paste-up portraits)."""
    col = hexrgb(colour)
    wrap = [_x(spec, x, y) for x, y in ((-0.46, -0.22), (-0.5, -0.55), (-0.3, -0.86), (0.05, -0.95), (0.38, -0.84),
                                         (0.5, -0.55), (0.46, -0.22), (0.2, -0.34), (-0.15, -0.36))]
    p.fill(wrap, col)
    for k in range(4):
        y = -0.4 - k * 0.13
        p.line([_x(spec, -0.44 + k * 0.04, y + 0.1), _x(spec, 0.0, y - 0.04), _x(spec, 0.44 - k * 0.04, y + 0.06)],
               shade(col, -0.35), 0.022, 0.7)
    p.fill([_x(spec, x, y) for x, y in ((-0.2, -0.86), (0.15, -0.92), (0.3, -0.75), (-0.1, -0.7))], shade(col, 0.25), 0.6)


def paint_hero_face(p, spec):
    """A cinema-hoarding portrait head: paint_face plus soft tonal planes for painted realism."""
    paint_face(p, spec)
    skin = spec.skin
    sd = mix(shade(skin, -0.45), spec.shadow_tint, 0.4)
    hi = mix(shade(skin, 0.3), spec.light, 0.35)
    side = 1 if spec.turn >= 0 else -1
    soft = p.soft_fill
    # Eye sockets and the shadow under the brow ridge.
    for s in (-1, 1):
        cx, cy = _x(spec, s * 0.155, -0.04)
        soft([(cx - 0.13, cy - 0.06), (cx, cy - 0.1), (cx + 0.13, cy - 0.06), (cx + 0.1, cy + 0.05), (cx - 0.1, cy + 0.05)],
             sd, 0.35 if s == side else 0.22, grow=0.25)
        soft([(cx - 0.08, cy + 0.05), (cx + 0.08, cy + 0.05), (cx + 0.06, cy + 0.1), (cx - 0.06, cy + 0.1)], sd, 0.2, grow=0.3)
    # Far-side cheek and temple in soft blended shadow (no harsh vertical stripe); near-side cheekbone catching key light.
    soft([_x(spec, side * x, y) for x, y in ((0.27, -0.46), (0.41, -0.26), (0.41, 0.08), (0.34, 0.28), (0.24, 0.32), (0.28, 0.02), (0.27, -0.26))],
         sd, 0.22, grow=0.45, steps=9)
    soft([_x(spec, -side * x, y) for x, y in ((0.10, -0.52), (0.28, -0.46), (0.30, -0.30), (0.12, -0.30))], hi, 0.32, grow=0.38, steps=8)
    soft([_x(spec, -side * x, y) for x, y in ((0.14, 0.02), (0.30, -0.01), (0.32, 0.12), (0.18, 0.16))], hi, 0.30, grow=0.40, steps=8)
    # Nose bridge highlight, tip, and the alar shadow on the far side.
    nx, ny = _x(spec, 0.0, 0.17)
    soft([(nx - side * 0.035, ny - 0.27), (nx - side * 0.005, ny - 0.27), (nx - side * 0.0, ny - 0.04), (nx - side * 0.04, ny - 0.04)],
         hi, 0.55, grow=0.4)
    soft([(nx + side * 0.03, ny - 0.22), (nx + side * 0.09, ny - 0.02), (nx + side * 0.08, ny + 0.05), (nx + side * 0.03, ny + 0.03)],
         sd, 0.5, grow=0.3)
    # Nasolabial folds, upper-lip shadow, lower-lip and chin highlight, jaw shadow onto the neck.
    for s in (-1, 1):
        x0, y0 = _x(spec, s * 0.09, 0.2)
        x1, y1 = _x(spec, s * 0.16, 0.37)
        p.line([(x0, y0), ((x0 + x1) / 2 + s * 0.012, (y0 + y1) / 2), (x1, y1)], sd, 0.02, 0.4)
    mx, my = _x(spec, 0.0, 0.33)
    soft([(mx - 0.1, my - 0.1), (mx + 0.1, my - 0.1), (mx + 0.08, my - 0.05), (mx - 0.08, my - 0.05)], sd, 0.2, grow=0.4)
    soft([(mx - 0.06, my + 0.12), (mx + 0.06, my + 0.12), (mx + 0.05, my + 0.17), (mx - 0.05, my + 0.17)], hi, 0.35, grow=0.4)
    soft([_x(spec, x, y) for x, y in ((-0.3, 0.3), (0.0, 0.56), (0.3, 0.3), (0.2, 0.62), (-0.2, 0.62))], sd, 0.55, grow=0.1)
    if spec.stubble:
        rng = p.rng
        for _ in range(int(380 * spec.stubble)):
            x = rng.uniform(-0.32, 0.32)
            y = rng.uniform(0.12, 0.52)
            if y < 0.2 + 0.6 * x * x or abs(x) < 0.12 and 0.26 < y < 0.38:
                continue
            fx, fy = _x(spec, x, y)
            p.ellipse(fx, fy, 0.0045, 0.0045, shade(spec.hair, 0.12), 0.2)
