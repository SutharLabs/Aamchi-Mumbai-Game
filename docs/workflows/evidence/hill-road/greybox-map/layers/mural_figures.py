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


def _x(spec, x, y=0.0):
    """Approximate a three-quarter turn: features slide toward the turned side and the far side narrows."""
    t = spec.turn
    far = x * t > 0
    squeeze = 1.0 - (0.42 * abs(t) if far else -0.06 * abs(t))
    return x * squeeze + t * 0.16 * (1.0 - min(1.0, (y + 0.1) ** 2)), y


def head_outline(spec):
    jaw = 0.30 + 0.06 * spec.jaw
    chin = 0.11 if spec.female else 0.14 + 0.04 * spec.jaw
    pts = [(0.0, -0.66), (0.30, -0.6), (0.38, -0.38), (0.39, -0.12), (0.37, 0.08), (jaw, 0.27),
           (chin + 0.06, 0.44), (0.0, 0.52 if not spec.female else 0.5), (-chin - 0.06, 0.44), (-jaw, 0.27),
           (-0.37, 0.08), (-0.39, -0.12), (-0.38, -0.38), (-0.30, -0.6)]
    return [_x(spec, x, y) for x, y in pts]


def paint_face(p, spec):
    """Head, features and hair in local units (head centred on origin)."""
    skin, light, dark = spec.skin, shade(spec.skin, 0.18), mix(shade(spec.skin, -0.38), spec.shadow_tint, 0.35)
    deep = mix(shade(spec.skin, -0.58), spec.shadow_tint, 0.45)
    t = spec.turn
    outline = head_outline(spec)

    # Back hair mass and ears.
    if spec.hair_style in ("long", "bun", "open"):
        hair_back = [(_x(spec, x, y)) for x, y in ((0.0, -0.78), (0.5, -0.62), (0.6, -0.1), (0.58, 0.55),
                                                     (0.42, 0.9) if spec.hair_style == "open" else (0.45, 0.3),
                                                     (-0.42, 0.9) if spec.hair_style == "open" else (-0.45, 0.3),
                                                     (-0.58, 0.55), (-0.6, -0.1), (-0.5, -0.62))]
        p.fill(hair_back, shade(spec.hair, -0.1))
    if spec.hair_style == "bun":
        bx = -0.46 if t >= 0 else 0.46
        p.ellipse(*_x(spec, bx, -0.22), 0.24, 0.22, shade(spec.hair, -0.05))
        p.strokes([(bx - 0.24, -0.44), (bx + 0.24, -0.44), (bx + 0.24, 0.0), (bx - 0.24, 0.0)],
                  shade(spec.hair, 0.2), 160, 0.12, 0.012, lambda x, y: math.atan2(y + 0.22, x - bx) + math.pi / 2,
                  jitter=0.04)
    for side in (-1, 1):
        if side * t > 0.12:
            continue
        ex, ey = _x(spec, side * 0.39, -0.06)
        ear = [(ex, ey - 0.12), (ex + side * 0.07, ey - 0.1), (ex + side * 0.08, ey + 0.04), (ex + side * 0.03, ey + 0.13), (ex, ey + 0.1)]
        p.fill(ear, mix(skin, dark, 0.4))
        p.line([(ex + side * 0.02, ey - 0.07), (ex + side * 0.055, ey - 0.02), (ex + side * 0.035, ey + 0.06)], deep, 0.012, 0.7)
        if spec.earrings:
            p.ellipse(ex + side * 0.035, ey + 0.17, 0.035, 0.045, hexrgb(spec.earrings))
            p.ellipse(ex + side * 0.02, ey + 0.155, 0.012, 0.012, (1, 0.95, 0.7), 0.9)

    # Neck.
    neck = [_x(spec, -0.17, 0.3), _x(spec, 0.17, 0.3), _x(spec, 0.2, 0.86), _x(spec, -0.2, 0.86)]
    p.fill(neck, mix(skin, dark, 0.35), tension=0.2)
    p.fill([_x(spec, -0.17, 0.35), _x(spec, 0.17, 0.35), _x(spec, 0.18, 0.6), _x(spec, -0.18, 0.55)], dark, 0.75, tension=0.3)

    # Face planes: base, warm lit side and shadow side.
    p.fill(outline, skin)
    shadow_side = 1 if t >= 0 else -1
    lit = [_x(spec, x * -shadow_side, y) for x, y in ((0.05, -0.62), (0.32, -0.55), (0.37, -0.15), (0.33, 0.18),
                                                     (0.18, 0.4), (0.04, 0.46), (0.02, 0.25), (0.1, 0.05), (0.06, -0.3))]
    p.fill(lit, light, 0.55)
    shadow = [_x(spec, x * shadow_side, y) for x, y in ((0.18, -0.62), (0.34, -0.5), (0.39, -0.12), (0.36, 0.12),
                                                       (0.29, 0.3), (0.12, 0.47), (0.05, 0.47), (0.17, 0.3),
                                                       (0.24, 0.12), (0.22, -0.05), (0.27, -0.3))]
    p.fill(shadow, dark, 0.78)
    # Cheekbone and temple accents.
    for side in (-1, 1):
        cx, cy = _x(spec, side * 0.22, 0.1)
        p.ellipse(cx, cy, 0.08, 0.05, mix(skin, spec.lips, 0.25), 0.25)
    p.strokes(outline, skin, 420, 0.07, 0.011, lambda x, y: math.atan2(y, x) + math.pi / 2, jitter=0.05, alpha=(0.12, 0.3))
    if spec.stubble:
        jaw = [_x(spec, x, y) for x, y in ((-0.33, 0.12), (-0.2, 0.33), (0.0, 0.5), (0.2, 0.33), (0.33, 0.12), (0.18, 0.26), (0.0, 0.36), (-0.18, 0.26))]
        p.fill(jaw, shade(spec.hair, 0.15), spec.stubble * 0.45)

    # Eyes.
    for side in (-1, 1):
        cx, cy = _x(spec, side * 0.155, -0.04)
        far = side * t > 0
        w = 0.095 * (1 - 0.35 * abs(t) if far else 1.0)
        h = 0.038 if not spec.female else 0.045
        socket = [(cx - w * 1.3, cy - h * 0.2), (cx, cy - h * 2.6), (cx + w * 1.3, cy - h * 0.2), (cx + w, cy + h * 1.6), (cx - w, cy + h * 1.6)]
        p.fill(socket, dark, 0.35)
        if spec.eyes_closed:
            p.line([(cx - w, cy), (cx, cy + h * 0.6), (cx + w, cy)], deep, 0.018)
        else:
            white = [(cx - w, cy), (cx - w * 0.4, cy - h), (cx + w * 0.5, cy - h * 0.95), (cx + w, cy + h * 0.05),
                     (cx + w * 0.3, cy + h * 0.75), (cx - w * 0.5, cy + h * 0.6)]
            p.fill(white, (0.93, 0.9, 0.85))
            gx, gy = spec.gaze
            p.ctx.save()
            p.path(white)
            p.ctx.clip()
            p.ellipse(cx + gx * w * 0.5 + t * 0.012, cy + gy * h, h * 1.05, h * 1.12, spec.iris)
            p.ellipse(cx + gx * w * 0.5 + t * 0.012, cy + gy * h, h * 0.48, h * 0.5, (0.04, 0.03, 0.03))
            p.ellipse(cx + gx * w * 0.5 - h * 0.35, cy + gy * h - h * 0.4, h * 0.22, h * 0.2, (1, 1, 1), 0.85)
            p.fill([(cx - w * 1.1, cy - h * 1.3), (cx + w * 1.1, cy - h * 1.3), (cx + w * 1.1, cy - h * 0.55), (cx - w * 1.1, cy - h * 0.55)], deep, 0.35)
            p.ctx.restore()
            lid = 0.024 if spec.female else 0.016
            p.line([(cx - w * 1.08, cy + h * 0.1), (cx - w * 0.45, cy - h * 1.05), (cx + w * 0.5, cy - h), (cx + w * 1.12, cy - h * 0.05)],
                   (0.07, 0.05, 0.05), lid)
            if spec.female:
                p.line([(cx + side * w * 0.95, cy - h * 0.2), (cx + side * w * 1.35, cy - h * 0.6)], (0.07, 0.05, 0.05), 0.016)
            p.line([(cx - w * 0.8, cy + h * 0.85), (cx + w * 0.7, cy + h * 0.8)], deep, 0.008, 0.55)
            p.line([(cx - w * 0.9, cy - h * 2.0), (cx + w * 0.8, cy - h * 2.1)], deep, 0.008, 0.45)
        # Brows.
        arch = 0.035 + 0.02 * spec.brow
        thick = 0.02 if spec.female else 0.032
        p.line([(cx - w * 1.15, cy - 0.085 + side * 0.004), (cx - w * 0.2, cy - 0.085 - arch), (cx + w * 1.15, cy - 0.075)],
               shade(spec.hair, 0.05), thick)

    # Nose.
    nx, ny = _x(spec, 0.0, 0.17)
    side = 1 if t >= 0 else -1
    p.fill([(nx + side * 0.01, ny - 0.26), (nx + side * 0.06, ny - 0.05), (nx + side * 0.08, ny + 0.03),
            (nx + side * 0.02, ny + 0.035), (nx + side * 0.03, ny - 0.12)], dark, 0.6)
    p.fill([(nx - 0.075, ny + 0.005), (nx - 0.035, ny - 0.035), (nx + 0.04, ny - 0.035), (nx + 0.08, ny + 0.005),
            (nx + 0.05, ny + 0.04), (nx - 0.05, ny + 0.04)], dark, 0.45)
    for s in (-1, 1):
        p.ellipse(nx + s * 0.035, ny + 0.02, 0.018, 0.01, deep, 0.85, angle=s * 0.4)
    p.line([(nx - side * 0.012, ny - 0.22), (nx - side * 0.02, ny - 0.03)], light, 0.016, 0.6)
    p.ellipse(nx - side * 0.01, ny - 0.01, 0.022, 0.016, shade(light, 0.25), 0.7)
    if spec.nose_ring:
        p.ctx.save()
        p.ctx.new_path()
        p.ctx.arc(nx - side * 0.06, ny + 0.04, 0.04, -0.5, 2.6)
        p.ctx.set_source_rgb(*hexrgb("#d9a53a"))
        p.ctx.set_line_width(0.009)
        p.ctx.stroke()
        p.ctx.restore()

    # Mouth.
    mx, my = _x(spec, 0.0, 0.33)
    w = 0.12 if spec.female else 0.13
    s = spec.smile
    if spec.moustache:
        p.fill([(mx - w * 1.15, my - 0.012), (mx - w * 0.5, my - 0.07), (mx, my - 0.06), (mx + w * 0.5, my - 0.07),
                (mx + w * 1.15, my - 0.012), (mx + w * 0.6, my - 0.03), (mx, my - 0.035), (mx - w * 0.6, my - 0.03)],
               shade(spec.hair, 0.05))
    upper = [(mx - w, my - s * 0.03), (mx - w * 0.45, my - 0.04), (mx, my - 0.028), (mx + w * 0.45, my - 0.04),
             (mx + w, my - s * 0.03), (mx + w * 0.4, my + 0.006), (mx - w * 0.4, my + 0.006)]
    lower = [(mx - w * 0.92, my - s * 0.025), (mx - w * 0.4, my + 0.012), (mx + w * 0.4, my + 0.012),
             (mx + w * 0.92, my - s * 0.025), (mx + w * 0.5, my + 0.07), (mx - w * 0.5, my + 0.07)]
    p.fill(lower, spec.lips)
    p.fill(upper, shade(spec.lips, -0.25))
    if s > 0.35:
        p.fill([(mx - w * 0.75, my - 0.004), (mx + w * 0.75, my - 0.004), (mx + w * 0.55, my + 0.026), (mx - w * 0.55, my + 0.026)],
               (0.95, 0.93, 0.88))
    p.line([(mx - w * 1.02, my - s * 0.03), (mx, my + 0.004), (mx + w * 1.02, my - s * 0.03)], (0.18, 0.07, 0.07), 0.011)
    p.ellipse(mx - w * 0.15, my + 0.04, w * 0.3, 0.012, (1, 0.9, 0.85), 0.45)
    p.ellipse(mx, my + 0.105, 0.06, 0.02, dark, 0.45)

    # Front hair.
    hair = spec.hair
    if spec.hair_style == "swept":
        mass = [_x(spec, x, y) for x, y in ((-0.41, -0.2), (-0.44, -0.52), (-0.22, -0.78), (0.12, -0.82), (0.4, -0.66),
                                             (0.45, -0.32), (0.4, -0.24), (0.33, -0.44), (0.1, -0.5), (-0.15, -0.44),
                                             (-0.33, -0.36), (-0.37, -0.16))]
    elif spec.hair_style == "short":
        mass = [_x(spec, x, y) for x, y in ((-0.41, -0.22), (-0.42, -0.54), (-0.2, -0.74), (0.15, -0.76), (0.4, -0.6),
                                             (0.42, -0.26), (0.37, -0.3), (0.3, -0.5), (0.0, -0.56), (-0.3, -0.5), (-0.37, -0.22))]
    else:
        mass = [_x(spec, x, y) for x, y in ((-0.43, 0.05), (-0.46, -0.45), (-0.24, -0.74), (0.1, -0.78), (0.42, -0.6),
                                             (0.46, -0.2), (0.42, 0.06), (0.36, -0.28), (0.2, -0.5), (0.0, -0.5),
                                             (-0.2, -0.5), (-0.36, -0.28))]
    p.fill(mass, hair)
    p.strokes(mass, shade(hair, 0.28), 380, 0.16, 0.012, lambda x, y: math.atan2(y + 0.1, x) + math.pi / 2.2,
              jitter=0.05, alpha=(0.25, 0.6))
    sheen = [_x(spec, x, y) for x, y in ((-0.25, -0.62), (0.05, -0.72), (0.25, -0.62), (0.05, -0.6))]
    p.fill(sheen, shade(hair, 0.45), 0.35)
    if spec.bindi:
        bx, by = _x(spec, 0.0, -0.17)
        p.ellipse(bx, by, 0.028, 0.03, hexrgb(spec.bindi))
    if spec.flowers:
        fx, fy = _x(spec, -0.42 if t >= 0 else 0.42, -0.42)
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


def paint_folded_arms_figure(p, spec, jacket="#4f7aa8", tee="#2f3134", length=4.2):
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
    p.strokes(left_front, jl, 900, 0.34, 0.035, lambda x, y: 1.45 + 0.15 * x, jitter=0.05, alpha=(0.12, 0.3))
    p.strokes(right_front, jd, 900, 0.34, 0.035, lambda x, y: 1.7 - 0.15 * x, jitter=0.05, alpha=(0.12, 0.3))
    # Light on the near shoulder, core shadow down the far side.
    p.fill([(-1.3, 1.42), (-1.08, 1.02), (-0.6, 0.9), (-0.75, 1.3), (-1.05, 1.9), (-1.32, 2.2)], jh, 0.55, tension=0.4)
    p.fill([(0.75, 1.0), (1.1, 1.05), (1.32, 1.45), (1.38, length), (0.95, length), (1.0, 2.0)], jdd, 0.45, tension=0.4)
    # Upturned collar and lapels.
    p.fill([(-0.62, 0.86), (-0.3, 0.55), (-0.18, 0.72), (-0.28, 1.15), (-0.5, 1.3)], jh, tension=0.2)
    p.fill([(0.62, 0.86), (0.3, 0.55), (0.18, 0.72), (0.28, 1.15), (0.5, 1.3)], jd, tension=0.2)
    p.line([(-0.3, 0.56), (-0.18, 0.74), (-0.28, 1.15)], jdd, 0.025, 0.8)
    p.line([(0.3, 0.56), (0.18, 0.74), (0.28, 1.15)], jdd, 0.025, 0.8)
    # Denim seams and stitched pocket flaps.
    for side in (-1, 1):
        p.line([(side * 0.95, 1.55), (side * 0.5, 1.62)], jdd if side > 0 else jd, 0.028, 0.75)
        p.line([(side * 0.96, 1.6), (side * 0.5, 1.67)], hexrgb("#c8a56a"), 0.008, 0.6)
    # Folded arms: far forearm under, near forearm over, a fist gripping the far upper arm.
    p.fill([(1.32, 1.5), (1.42, 2.3), (1.25, 2.75), (0.95, 2.7), (0.98, 2.0)], jd, tension=0.35)
    p.fill([(-1.34, 1.5), (-1.45, 2.3), (-1.3, 2.78), (-0.98, 2.72), (-1.0, 2.0)], jl, tension=0.35)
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
    # Hem and belt line low on the wall.
    p.line([(-1.36, 3.55), (-0.32, 3.62)], jdd, 0.05, 0.6)
    p.line([(0.34, 3.62), (1.34, 3.55)], jdd, 0.05, 0.6)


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
    # Far-side cheek and temple in shadow; near-side cheekbone and forehead catching the key light.
    soft([_x(spec, side * x, y) for x, y in ((0.2, -0.5), (0.38, -0.3), (0.4, 0.05), (0.33, 0.25), (0.2, 0.3), (0.24, 0.0), (0.22, -0.3))],
         sd, 0.45, grow=0.12)
    soft([_x(spec, -side * x, y) for x, y in ((0.08, -0.55), (0.3, -0.48), (0.32, -0.3), (0.1, -0.3))], hi, 0.5, grow=0.25)
    soft([_x(spec, -side * x, y) for x, y in ((0.12, 0.02), (0.3, -0.01), (0.33, 0.12), (0.17, 0.16))], hi, 0.45, grow=0.3)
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
        for _ in range(int(900 * spec.stubble)):
            x = rng.uniform(-0.32, 0.32)
            y = rng.uniform(0.12, 0.52)
            if y < 0.2 + 0.6 * x * x or abs(x) < 0.12 and 0.26 < y < 0.38:
                continue
            fx, fy = _x(spec, x, y)
            p.ellipse(fx, fy, 0.006, 0.006, shade(spec.hair, 0.12), 0.35)
