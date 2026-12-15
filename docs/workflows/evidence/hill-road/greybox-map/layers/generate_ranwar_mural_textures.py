"""Generate the surveyed Ranwar street-art wall canvases from ranwar_mural_sites.json.

Each canvas covers a whole surveyed wall face: the painting, the plaster and plinth
around it and the weathering that crosses both. The art is drawn here from vector
shapes; no photograph is sampled, traced or projected. Output is deterministic.

Run from this folder:
  uv run --no-project --with numpy --with pillow --with pycairo python -X utf8 generate_ranwar_mural_textures.py [site ...]
"""

import argparse
import math
from pathlib import Path
import zlib

import cairo
import numpy as np
from PIL import Image, ImageFilter

import ranwar_mural_sites as registry_lib


TEX = Path(__file__).with_name("tex")
SEED = 20261213


def srgb(value):
    """'#rrggbb' or (r, g, b) 0..255 -> float array 0..1."""
    if isinstance(value, str):
        value = value.lstrip("#")
        value = tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))
    return np.asarray(value, dtype=np.float32) / 255.0


def smoothstep(edge0, edge1, x):
    t = np.clip((x - edge0) / (edge1 - edge0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def blur(field, sigma):
    """Separable Gaussian blur of a float field (Pillow's blur filters reject float images)."""
    if sigma <= 0:
        return field
    radius = max(1, int(3 * sigma))
    kernel = np.exp(-0.5 * (np.arange(-radius, radius + 1) / sigma) ** 2).astype(np.float32)
    kernel /= kernel.sum()
    padded = np.pad(field, ((0, 0), (radius, radius)), mode="edge")
    out = sum(kernel[i] * padded[:, i:i + field.shape[1]] for i in range(len(kernel)))
    padded = np.pad(out, ((radius, radius), (0, 0)), mode="edge")
    return sum(kernel[i] * padded[i:i + field.shape[0]] for i in range(len(kernel))).astype(np.float32)


class Canvas:
    """A wall canvas in metres: `a` runs along the wall from the left, `y` is height above the canvas bottom."""

    def __init__(self, site, width_m, height_m, size_px, bottom_m):
        self.site = site
        self.w_m, self.h_m = width_m, height_m
        self.W, self.H = size_px
        self.ppm = self.W / width_m
        self.bottom = bottom_m
        self.rng = np.random.default_rng(SEED ^ zlib.crc32(site["id"].encode()))
        ys = (np.arange(self.H, dtype=np.float32)[::-1] + 0.5) / self.H * height_m + bottom_m
        xs = (np.arange(self.W, dtype=np.float32) + 0.5) / self.W * width_m
        self.Y = np.broadcast_to(ys[:, None], (self.H, self.W))
        self.A = np.broadcast_to(xs[None, :], (self.H, self.W))
        self.height = np.zeros((self.H, self.W), dtype=np.float32)

    # ------------------------------------------------------------ noise
    def noise(self, cell_m, octaves=4, persistence=0.5, stretch=(1.0, 1.0)):
        """Fractal value noise in 0..1 with its largest features about `cell_m` metres across."""
        total = np.zeros((self.H, self.W), dtype=np.float32)
        amplitude, weight = 1.0, 0.0
        for octave in range(octaves):
            cell = cell_m / (2 ** octave)
            gw = max(2, int(math.ceil(self.w_m / (cell * stretch[0]))) + 3)
            gh = max(2, int(math.ceil(self.h_m / (cell * stretch[1]))) + 3)
            grid = self.rng.random((gh, gw)).astype(np.float32)
            image = Image.fromarray(grid, mode="F").resize((self.W, self.H), Image.Resampling.BICUBIC)
            total += amplitude * np.asarray(image, dtype=np.float32)
            weight += amplitude
            amplitude *= persistence
        return np.clip(total / weight, 0.0, 1.0)

    # ------------------------------------------------------------ vector art
    def surface(self):
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, self.W, self.H)
        ctx = cairo.Context(surface)
        ctx.scale(self.ppm, self.H / self.h_m)
        ctx.translate(0.0, self.h_m)
        ctx.scale(1.0, -1.0)
        ctx.translate(0.0, -self.bottom)
        ctx.set_line_join(cairo.LINE_JOIN_ROUND)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        return surface, ctx

    @staticmethod
    def rgba(surface):
        data = np.ndarray((surface.get_height(), surface.get_width(), 4), dtype=np.uint8,
                          buffer=surface.get_data(), strides=(surface.get_stride(), 4, 1)).astype(np.float32) / 255.0
        alpha = data[..., 3:4]
        rgb = np.where(alpha > 1e-4, data[..., 2::-1] / np.maximum(alpha, 1e-4), 0.0)
        return np.concatenate([np.clip(rgb, 0.0, 1.0), alpha], axis=2)


# ---------------------------------------------------------------- surfaces

def plaster(cv, base, variation=0.06, grain=0.035, pits=0.0015, warm=0.0):
    """Lime/cement plaster painted in `base`, with trowel mottling, grain and pits."""
    base = srgb(base)
    broad = cv.noise(1.4, 3) - 0.5
    mid = cv.noise(0.22, 3) - 0.5
    fine = blur(cv.rng.normal(0.0, 1.0, (cv.H, cv.W)).astype(np.float32), 0.7)
    shade = 1.0 + variation * (1.3 * broad + 0.9 * mid) + grain * fine * 0.6
    img = np.clip(base[None, None] * shade[..., None], 0.0, 1.0)
    if warm:
        img[..., 0] += warm * broad
        img[..., 2] -= warm * broad
    pit = cv.rng.random((cv.H, cv.W)) < pits
    img[pit] *= 0.72
    cv.height += 0.35 * mid + 0.15 * fine * 0.2
    cv.height[pit] -= 0.6
    return np.clip(img, 0.0, 1.0)


def apply_paint(cv, wall, art, show_through=0.10, edge_noise=0.0, coverage=1.0):
    """Lay vector paint over plaster so the plaster relief and grain read through it."""
    rgb, alpha = art[..., :3], art[..., 3]
    if edge_noise:
        jitter = cv.noise(0.05, 2) - 0.5
        alpha = np.clip(alpha + edge_noise * jitter * (alpha * (1 - alpha) * 4.0), 0.0, 1.0)
    if coverage < 1.0:
        alpha = alpha * (coverage + (1.0 - coverage) * cv.noise(0.08, 3))
    lum = wall.mean(axis=2)
    relief = (lum - lum.mean()) / max(1e-3, lum.std()) * 0.5
    painted = np.clip(rgb * (1.0 + show_through * relief[..., None] * 0.35), 0.0, 1.0)
    cv.height += alpha * 0.25
    return wall * (1 - alpha[..., None]) + painted * alpha[..., None], alpha


# ---------------------------------------------------------------- weathering

def sun_fade(cv, img, mask, top=0.22, bottom=0.08):
    """UV bleaching: desaturate and lift painted colour, strongest near the top."""
    t = np.clip((cv.Y - cv.bottom) / cv.h_m, 0.0, 1.0)
    amount = (bottom + (top - bottom) * t) * (0.7 + 0.6 * cv.noise(0.9, 2))
    grey = img.mean(axis=2, keepdims=True)
    faded = img * 0.55 + grey * 0.30 + 0.15 * np.asarray((0.93, 0.91, 0.86))
    amount = (amount * mask)[..., None]
    return img * (1 - amount) + faded * amount


def rain_streaks(cv, img, sources, colour="#2f3129", strength=0.38, count=40, max_len=2.6, width=(0.02, 0.12)):
    """Monsoon run-off: dark algae streaks below ledges, sills and the wall head."""
    colour = srgb(colour)
    mask = np.zeros((cv.H, cv.W), dtype=np.float32)
    rng = cv.rng
    wobble = cv.noise(0.6, 2) - 0.5
    for _ in range(count):
        a0, a1, top = sources[rng.integers(len(sources))]
        x = rng.uniform(a0, a1)
        w = rng.uniform(*width)
        length = rng.uniform(0.25, max_len)
        intensity = rng.uniform(0.35, 1.0)
        dx = np.abs(cv.A - x - wobble * 0.08) / w
        below = top - cv.Y
        fall = np.where((below >= 0) & (below <= length), np.exp(-2.2 * below / length), 0.0)
        mask = np.maximum(mask, intensity * fall * np.exp(-dx * dx * 2.5))
    mask *= 0.55 + 0.45 * cv.noise(0.12, 3)
    mask = np.clip(mask * strength, 0, 1)[..., None]
    return img * (1 - mask) + img * colour * 1.6 * mask


def rising_damp(cv, img, height=0.55, amp=0.18, colour="#4a4e42", strength=0.55, salt=0.25):
    """Capillary damp and algae above the pavement, with salt bloom at its tide line."""
    line = height + amp * (cv.noise(0.7, 3) - 0.5) * 2.0
    rel = cv.Y - cv.bottom if cv.bottom > 0.05 else cv.Y
    band = 1.0 - smoothstep(line - 0.18, line + 0.04, rel)
    band *= 0.6 + 0.4 * cv.noise(0.15, 3)
    colour = srgb(colour)
    out = img * (1 - strength * band[..., None]) + colour * strength * band[..., None]
    tide = np.exp(-((rel - line) / 0.05) ** 2) * smoothstep(0.55, 0.8, cv.noise(0.2, 3)) * salt
    out = out * (1 - tide[..., None]) + np.asarray((0.86, 0.85, 0.8)) * tide[..., None]
    return np.clip(out, 0, 1)


def splash(cv, img, height=0.28, colour="#5b5245", strength=0.5):
    rel = cv.Y - cv.bottom if cv.bottom > 0.05 else cv.Y
    fall = 1.0 - smoothstep(0.0, height, rel)
    speck = blur((cv.rng.random((cv.H, cv.W)) < 0.04 * fall).astype(np.float32), 1.2) * 4.0
    amount = np.clip(fall * 0.55 * strength + speck * 0.4, 0, 1)[..., None]
    return img * (1 - amount) + srgb(colour) * amount


def flaking(cv, img, paint_alpha, under, amount=0.06, cell=0.35, rim="#6b655b"):
    """Lost paint flakes revealing the primer or older plaster; rims catch dirt."""
    field = cv.noise(cell, 4, 0.55) * (0.75 + 0.25 * cv.noise(cell * 4, 2))
    threshold = np.quantile(field, 1.0 - amount)
    lost = smoothstep(threshold, threshold + 0.012, field) * paint_alpha
    edge = np.clip(smoothstep(threshold - 0.01, threshold, field) - lost, 0, 1) * paint_alpha
    under = srgb(under) if not isinstance(under, np.ndarray) else under
    out = img * (1 - lost[..., None]) + under * lost[..., None]
    out = out * (1 - 0.45 * edge[..., None]) + srgb(rim) * 0.45 * edge[..., None]
    cv.height -= lost * 0.3
    return out


def cracks(cv, img, count=6, colour="#3b3832", reach=1.4, start=None):
    surface, ctx = cv.surface()
    ctx.set_source_rgba(*srgb(colour), 0.85)
    rng = cv.rng
    for _ in range(count):
        if start is None:
            x, y = rng.uniform(0, cv.w_m), rng.uniform(cv.bottom, cv.bottom + cv.h_m)
        else:
            x, y = start[rng.integers(len(start))]
            x += rng.uniform(-0.1, 0.1)
        heading = rng.uniform(0, 2 * math.pi)
        ctx.move_to(x, y)
        for _ in range(int(reach / 0.05)):
            heading += rng.normal(0, 0.45)
            x += math.cos(heading) * 0.05
            y += math.sin(heading) * 0.05
            ctx.line_to(x, y)
        ctx.set_line_width(rng.uniform(0.0025, 0.005))
        ctx.stroke()
    art = Canvas.rgba(surface)
    cv.height -= art[..., 3] * 0.8
    return img * (1 - art[..., 3:4]) + art[..., :3] * art[..., 3:4]


def grime(cv, img, colour="#7d7466", strength=0.10):
    veil = strength * (0.5 + cv.noise(0.8, 3))[..., None]
    return img * (1 - veil) + srgb(colour) * veil


def normal_map(cv, strength=2.2, scale=0.5):
    h = blur(cv.height.astype(np.float32), 0.8)
    gy, gx = np.gradient(h)
    nx, ny = -gx * strength, gy * strength
    nz = np.ones_like(h)
    length = np.sqrt(nx * nx + ny * ny + nz * nz)
    normal = np.stack([nx / length, ny / length, nz / length], axis=2) * 0.5 + 0.5
    image = Image.fromarray((normal * 255).astype(np.uint8), "RGB")
    return image.resize((max(8, int(cv.W * scale)), max(8, int(cv.H * scale))), Image.Resampling.LANCZOS)


def save(cv, img, name, normal_name=None):
    TEX.mkdir(exist_ok=True)
    albedo = Image.fromarray((np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8), "RGB")
    albedo.save(TEX / name, optimize=True)
    if normal_name:
        normal_map(cv).save(TEX / normal_name, optimize=True)
    return TEX / name


# ---------------------------------------------------------------- site painters

PAINTERS = {}


def painter(site_id):
    def register(function):
        PAINTERS[site_id] = function
        return function
    return register


def wavy_band(ctx, x, y0, y1, amplitude, seed):
    """A hand-masked vertical paint edge from y0 to y1 at about x (used as a clip boundary)."""
    rng = np.random.default_rng(seed)
    ys = np.linspace(y0, y1, 24)
    return [(x + amplitude * rng.uniform(-1, 1), y) for y in ys]


def paint_rays(ctx, centre, count, colours, phase, x0, x1, y0, y1, seed=1, edge_wobble=0.03, radius=40.0):
    """Alternating painted sunburst rays clipped to a hand-painted rectangle."""
    rng = np.random.default_rng(seed)
    ctx.save()
    left = wavy_band(ctx, x0, y0, y1, edge_wobble, seed)
    right = wavy_band(ctx, x1, y1, y0, edge_wobble, seed + 1)
    ctx.move_to(*left[0])
    for point in left[1:] + right:
        ctx.line_to(*point)
    ctx.close_path()
    ctx.clip()
    step = 2 * math.pi / count
    cx, cy = centre
    for k in range(count):
        a0 = phase + k * step + rng.normal(0, 0.012)
        a1 = a0 + step + rng.normal(0, 0.012)
        ctx.move_to(cx, cy)
        ctx.line_to(cx + radius * math.cos(a0), cy + radius * math.sin(a0))
        ctx.line_to(cx + radius * math.cos(a1), cy + radius * math.sin(a1))
        ctx.close_path()
        ctx.set_source_rgb(*srgb(colours[k % len(colours)]))
        ctx.fill()
    ctx.restore()


def cladding_relief(cv, x0, x1, y0, y1, course=0.3, seed=3):
    """Shading field for split-face stone cladding under paint: dark joints and bevelled slab faces."""
    rng = np.random.default_rng(seed)
    surface, ctx = cv.surface()
    y = y0
    row = 0
    while y < y1 - 0.02:
        h = course * rng.uniform(0.7, 1.2)
        x = x0 - rng.uniform(0, 0.5)
        while x < x1:
            w = rng.uniform(0.35, 0.85)
            ctx.set_source_rgba(1, 1, 1, 0.4)
            ctx.rectangle(x + 0.014, y + h - 0.03, w - 0.03, 0.018)
            ctx.fill()
            ctx.set_source_rgba(0, 0, 0, 0.4)
            ctx.rectangle(x + 0.014, y + 0.012, w - 0.03, 0.016)
            ctx.fill()
            ctx.rectangle(x + w - 0.028, y + 0.012, 0.014, h - 0.03)
            ctx.fill()
            for _ in range(4):
                ctx.set_source_rgba(0, 0, 0, rng.uniform(0.06, 0.16))
                ctx.move_to(x + rng.uniform(0.03, w - 0.05), y + rng.uniform(0.03, h - 0.03))
                ctx.curve_to(x + rng.uniform(0.03, w - 0.05), y + rng.uniform(0.03, h - 0.03),
                             x + rng.uniform(0.03, w - 0.05), y + rng.uniform(0.03, h - 0.03),
                             x + rng.uniform(0.03, w - 0.05), y + rng.uniform(0.03, h - 0.03))
                ctx.set_line_width(0.01)
                ctx.stroke()
            ctx.set_source_rgba(0, 0, 0, 0.7)
            ctx.rectangle(x + w, y, 0.014, h)
            ctx.fill()
            x += w + 0.014
        ctx.set_source_rgba(0, 0, 0, 0.7)
        ctx.rectangle(x0, y - 0.007, x1 - x0, 0.014)
        ctx.fill()
        y += h + 0.014
        row += 1
    art = Canvas.rgba(surface)
    lum = art[..., :3].mean(axis=2)
    field = (lum - 0.5) * 2.0 * art[..., 3]
    cv.height += field * 0.6
    return field


def posterize(rgba, levels=8, keep=0.55):
    """Enamel-paint tonal steps: blend each colour toward a quantised copy."""
    rgb = rgba[..., :3]
    quantised = np.round(rgb * (levels - 1)) / (levels - 1)
    out = rgba.copy()
    out[..., :3] = rgb * keep + quantised * (1 - keep)
    return out


def block_wall(ctx, x0, x1, y0, y1, colour="#b9b6ae", joint="#7d7a73", w=0.4, h=0.2, seed=9):
    rng = np.random.default_rng(seed)
    ctx.save()
    ctx.rectangle(x0, y0, x1 - x0, y1 - y0)
    ctx.clip()
    ctx.set_source_rgb(*srgb(joint))
    ctx.paint()
    y, row = y0, 0
    base = srgb(colour)
    while y < y1:
        x = x0 - (w / 2 if row % 2 else 0)
        while x < x1:
            tone = base * rng.uniform(0.93, 1.05)
            ctx.set_source_rgb(*np.clip(tone, 0, 1))
            ctx.rectangle(x + 0.008, y + 0.008, w - 0.016, h - 0.016)
            ctx.fill()
            x += w
        y += h
        row += 1
    ctx.restore()


def arch_hood(ctx, cx, spring, radius, colour, width=0.09, shadow=0.35):
    ctx.save()
    ctx.new_path()
    ctx.arc(cx, spring - 0.025, radius + width, 0, math.pi)
    ctx.set_source_rgba(0, 0, 0, shadow * 0.5)
    ctx.set_line_width(width * 0.7)
    ctx.stroke()
    ctx.new_path()
    ctx.arc(cx, spring, radius + width / 2, 0, math.pi)
    ctx.set_source_rgb(*srgb(colour))
    ctx.set_line_width(width)
    ctx.stroke()
    ctx.restore()


def hand_rays(ctx, rng, centre, count, colours, phase, rect, wobble=0.035, radius=40.0):
    """Sunburst wedges with hand-masked, slightly wavering edges (shared between neighbours, so no gaps)."""
    x0, x1, y0, y1 = rect
    ctx.save()
    ctx.rectangle(x0, y0, x1 - x0, y1 - y0)
    ctx.clip()
    cx, cy = centre
    step = 2 * math.pi / count
    angles = [phase + k * step + rng.normal(0, 0.008) for k in range(count)]
    radii = np.linspace(0.25, radius, 90)

    def edge(theta, seed):
        local = np.random.default_rng(seed)
        off = wobble * np.sin(radii * local.uniform(1.2, 2.4) + local.uniform(0, 6)) + local.normal(0, wobble * 0.2, radii.size)
        off *= np.clip(radii / 2.0, 0, 1)
        return [(cx + r * math.cos(theta) - o * math.sin(theta), cy + r * math.sin(theta) + o * math.cos(theta))
                for r, o in zip(radii, off)]

    edges = [edge(theta, 900 + k) for k, theta in enumerate(angles)]
    for k in range(count):
        a, b = edges[k], edges[(k + 1) % count]
        ctx.move_to(cx, cy)
        for point in a:
            ctx.line_to(*point)
        for point in b[::-1]:
            ctx.line_to(*point)
        ctx.close_path()
        ctx.set_source_rgb(*srgb(colours[k % len(colours)]))
        ctx.fill()
    ctx.restore()


def rough_cladding(cv, rng, x0, x1, y0, y1, course=(0.14, 0.26), length=(0.3, 0.65)):
    """Flat rough-split Bandra stone cladding under continuous paint (NO rounded puffy brick bevels!).

    Uses crisp broken planar faces with discontinuous fracture chips so paint flows continuously
    across real split-face masonry rather than inflated rounded blocks.
    """
    surface, ctx = cv.surface()
    ctx.set_source_rgba(0.46, 0.46, 0.46, 1)
    ctx.rectangle(x0, y0, x1 - x0, y1 - y0)
    ctx.fill()
    y = y0
    while y < y1 - 0.03:
        h = rng.uniform(*course)
        x = x0 - rng.uniform(0, 0.6)
        while x < x1:
            w = rng.uniform(*length)
            j = rng.uniform(0.004, 0.009)
            # Crisp hand-split rectangular stone face with irregular chipped corners (NOT pillowed ovals!)
            pts = [
                (x + j + rng.uniform(-0.006, 0.008), y + j + rng.uniform(-0.005, 0.006)),
                (x + w * 0.5 + rng.uniform(-0.03, 0.03), y + j + rng.uniform(-0.005, 0.006)),
                (x + w - j + rng.uniform(-0.008, 0.006), y + j + rng.uniform(-0.005, 0.006)),
                (x + w - j + rng.uniform(-0.008, 0.006), y + h - j + rng.uniform(-0.006, 0.005)),
                (x + w * 0.5 + rng.uniform(-0.03, 0.03), y + h - j + rng.uniform(-0.006, 0.005)),
                (x + j + rng.uniform(-0.006, 0.008), y + h - j + rng.uniform(-0.006, 0.005)),
            ]
            # Flat subtle planar directional tilt across split face (50% less edge rounding!)
            top = rng.uniform(0.66, 0.78)
            grad = cairo.LinearGradient(x, y, x + w * rng.uniform(0.6, 1.1), y + h * rng.uniform(0.6, 1.1))
            grad.add_color_stop_rgba(0.0, top, top, top, 1)
            grad.add_color_stop_rgba(1.0, top * 0.89, top * 0.89, top * 0.89, 1)
            ctx.move_to(*pts[0])
            for point in pts[1:]:
                ctx.line_to(*point)
            ctx.close_path()
            ctx.set_source(grad)
            ctx.fill()
            # Occasional sharp split-face fracture chip
            if rng.random() < 0.55:
                fx = x + rng.uniform(0.15, 0.82) * w
                fy = y + rng.uniform(0.15, 0.82) * h
                fw = rng.uniform(0.03, 0.12)
                fh = rng.uniform(0.015, 0.045)
                ctx.rectangle(fx, fy, fw, fh)
                ctx.set_source_rgba(0.54, 0.54, 0.54, rng.uniform(0.35, 0.65))
                ctx.fill()
            x += w + rng.uniform(-0.008, 0.004)
        y += h + rng.uniform(-0.006, 0.004)
    art = Canvas.rgba(surface)
    lum = art[..., :3].mean(axis=2)
    # Sharp split-stone micro-fracture relief blended with subtle mortar recesses
    bumps = (cv.noise(0.045, 4, 0.62) - 0.5) * 1.15
    inside = (cv.A >= x0) & (cv.A <= x1) & (cv.Y >= y0) & (cv.Y <= y1)
    field = np.where(inside, np.clip((lum - 0.62) * 1.9, -0.75, 0.75) + bumps * 0.55, 0.0).astype(np.float32)
    cv.height += field * 0.85
    return field


def soften(layer, sigma=1.6, amount=0.45):
    """Blend a blurred copy into a painted layer (premultiplied) so vector edges read as brushed paint."""
    a = layer[..., 3]
    pre = layer[..., :3] * a[..., None]
    blurred = np.stack([blur(pre[..., c], sigma) for c in range(3)], axis=2)
    ba = blur(a, sigma)
    mixed_pre = pre * (1 - amount) + blurred * amount
    mixed_a = a * (1 - amount) + ba * amount
    rgb = np.where(mixed_a[..., None] > 1e-4, mixed_pre / np.maximum(mixed_a[..., None], 1e-4), 0.0)
    return np.concatenate([np.clip(rgb, 0, 1), mixed_a[..., None]], axis=2).astype(np.float32)


def arch_header(cv, img, a0, a1, top, rise, band):
    """A shallow segmental arch moulding flush on an opening's head, painted over like the wall around it."""
    mid, half = (a0 + a1) / 2, (a1 - a0) / 2 + 0.07
    u = np.clip((cv.A - mid) / half, -1.0, 1.0)
    inside = np.abs(cv.A - mid) <= half
    inner = top + rise * (1 - u * u)
    outer = inner + band
    moulding = (inside & (cv.Y >= inner) & (cv.Y <= outer)).astype(np.float32)
    lit = (inside & (cv.Y > outer - 0.018) & (cv.Y <= outer + 0.004)).astype(np.float32)
    shadow = (inside & (cv.Y >= inner - 0.025) & (cv.Y < inner)).astype(np.float32)
    tympanum = (inside & (cv.Y >= top) & (cv.Y < inner - 0.025)).astype(np.float32)
    cv.height += moulding * 1.4 - tympanum * 0.4
    out = img * (1 + 0.12 * lit[..., None]) * (1 - 0.28 * shadow[..., None]) * (1 - 0.1 * tympanum[..., None])
    return np.clip(out, 0, 1)


def seam(cv, img, x, y0, y1, rng, colour="#2f2a24"):
    """A vertical plaster joint telegraphing through the paint."""
    surface, ctx = cv.surface()
    ys = np.linspace(y0, y1, 120)
    xs = x + np.cumsum(rng.normal(0, 0.0025, ys.size))
    ctx.move_to(xs[0], ys[0])
    for px, py in zip(xs[1:], ys[1:]):
        ctx.line_to(px, py)
    ctx.set_source_rgba(*srgb(colour), 0.42)
    ctx.set_line_width(0.005)
    ctx.stroke()
    art = Canvas.rgba(surface)
    cv.height -= art[..., 3] * 1.6
    return img * (1 - art[..., 3:4]) + art[..., :3] * art[..., 3:4]


def brush_texture(cv, img, alpha, amount=0.07, cell=0.07):
    """Directional brush-mark modulation inside painted areas (poster-painting surface)."""
    strokes = cv.noise(cell, 3, 0.6, stretch=(0.45, 1.6)) - 0.5
    flecks = cv.noise(cell * 0.4, 2, stretch=(1.6, 0.45)) - 0.5
    m = (1.0 + amount * (1.4 * strokes + 0.8 * flecks) * alpha)[..., None]
    return np.clip(img * m, 0, 1)


def composite(ground, layer):
    alpha = layer[..., 3:4]
    out = ground.copy()
    out[..., :3] = ground[..., :3] * (1 - alpha) + layer[..., :3] * alpha
    out[..., 3:4] = ground[..., 3:4] + alpha * (1 - ground[..., 3:4])
    return out


@painter("chapel_62a_bap_sunburst")
def paint_chapel_62a(cv, site, faces):
    import mural_figures as F

    lay = site["layout"]
    corner = lay["corner"]
    rng = np.random.default_rng(6262)
    wall = plaster(cv, lay["house_colour"], variation=0.045, grain=0.03)
    plinth = lay["plinth"]
    xs = np.linspace(0, cv.w_m, 240)
    lo, hi = plinth["height"]
    ptop = lo + (hi - lo) * np.clip(0.5 + 0.35 * np.sin(xs * 0.9) * np.cos(xs * 2.3) + rng.normal(0, 0.08, xs.size), 0, 1)

    surface, ctx = cv.surface()
    cx, cy = lay["ray_center"]
    hand_rays(ctx, rng, (cx, cy), lay["ray_count"], lay["ray_colours"], math.radians(3.0),
              (lay["rays_from"], lay["rays_to"], 0.0, cv.bottom + cv.h_m))
    bx0, bx1, by0, by1 = lay["block_wall"]
    stone, joint = lay.get("block_colour", ("#c4b28e", "#7a6e5a"))
    block_wall(ctx, bx0, bx1, max(by0, hi), by1, colour=stone, joint=joint)
    ctx.move_to(0, 0)
    for x, y in zip(xs, ptop):
        ctx.line_to(x, y)
    ctx.line_to(cv.w_m, 0)
    ctx.close_path()
    ctx.set_source_rgb(*srgb(plinth["colour"]))
    ctx.fill()
    for _ in range(int(cv.w_m * 140)):
        x = rng.uniform(0, cv.w_m)
        y = float(np.interp(x, xs, ptop)) + abs(rng.normal(0, 0.07))
        ctx.arc(x, y, rng.uniform(0.003, 0.014), 0, 2 * math.pi)
        ctx.set_source_rgba(*srgb(plinth.get("spatter", plinth["colour"])), rng.uniform(0.3, 0.8))
        ctx.fill()
    ground = Canvas.rgba(surface)

    # Original figure, turned three-quarters, folded forearms tilted into a diagonal.
    surface, ctx = cv.surface()
    fig = lay["figure"]
    hx, hy = fig["head"]
    scale = fig["head_height"] / 1.2
    p = F.Painter(ctx, (hx, hy), scale, np.random.default_rng(621))
    p.enter()
    spec = F.FaceSpec(skin="#b67a55", hair="#121010", turn=fig.get("turn", 0.25), jaw=0.75, stubble=0.55, brow=0.15,
                      smile=0.02, gaze=(0.32, 0.04), shadow_tint="#4a2a28", hair_style="swept")
    torso = 0.72
    length = 0.5 + ((hy - 0.25) / scale - 0.5) / torso
    ctx.save()
    ctx.translate(0, 0.5)
    ctx.scale(1.0, torso)
    ctx.translate(0, -0.5)
    F.paint_folded_arms_figure(p, spec, jacket=fig["jacket"], tee="#2b2d31", length=length,
                               arm_tilt=fig.get("arm_tilt", 0.0),
                               folds={"hi": fig["highlight"], "lo": fig["fold"], "deep": fig["deep"]})
    ctx.restore()
    F.paint_hero_face(p, spec)
    p.leave()
    figure = posterize(soften(Canvas.rgba(surface), 1.4, 0.35), levels=24, keep=0.82)
    art = composite(ground, figure)
    img, paint = apply_paint(cv, wall, art, show_through=0.15, edge_noise=0.25)
    img = brush_texture(cv, img, figure[..., 3], amount=0.10, cell=0.055)
    img = brush_texture(cv, img, paint * (1 - figure[..., 3]), amount=0.04, cell=0.18)

    cl = lay.get("cladding", {})
    relief = rough_cladding(cv, rng, 0.0, bx0 - 0.25, hi, lay["cladding_below"], tuple(cl.get("course", (0.14, 0.26))),
                            tuple(cl.get("length", (0.3, 0.65))))
    img = np.clip(img * (1.0 + 0.03 * relief[..., None]), 0, 1)
    for o in site["openings"]:
        if o["kind"] == "window" and o["a1"] - o["a0"] < 2.0:
            off = corner if o.get("face") == 1 else 0.0
            img = arch_header(cv, img, off + o["a0"], off + o["a1"], o["y1"], lay["headers"]["rise"], lay["headers"]["band"])
    s0, s1 = lay["string_course"]
    band = ((cv.Y >= s0) & (cv.Y <= s1)).astype(np.float32)
    under = np.exp(-((cv.Y - s0 + 0.015) / 0.018) ** 2)
    img = img * (1 + 0.035 * band[..., None]) * (1 - 0.1 * under[..., None])
    cv.height += band * 0.5
    img = seam(cv, img, lay["seam"], hi, cv.bottom + cv.h_m - 0.05, rng)

    old = ((cv.A < lay["rays_from"]) | (cv.A > lay["rays_to"])).astype(np.float32)
    img = flaking(cv, img, old * 0.9, "#d9d2c1", amount=0.008, cell=0.12)
    sills = [(corner + o["a0"], corner + o["a1"], o["y0"] - 0.06) for o in site["openings"]
             if o.get("face") == 1 and o["kind"] == "window"]
    sills += [(o["a0"], o["a1"], o["y0"] - 0.06) for o in site["openings"] if o.get("face") == 0 and o["kind"] == "window"]
    img = rain_streaks(cv, img, sills, strength=0.2, count=22, max_len=1.2, width=(0.02, 0.06))
    img = rain_streaks(cv, img, [(0.0, cv.w_m, cv.bottom + cv.h_m - 0.02)], strength=0.3, count=30, max_len=1.6,
                       width=(0.03, 0.1))
    # Organic uneven rising moss & monsoon plinth spatter (no uniform flat horizontal strip!)
    moss_h = 0.14 + 0.28 * cv.noise(0.55, 3) + 0.14 * cv.noise(0.18, 2)
    moss = (1 - smoothstep(0.02, moss_h, cv.Y)) * smoothstep(0.30, 0.68, cv.noise(0.22, 3))
    img = img * (1 - 0.58 * moss[..., None]) + srgb(plinth["moss"]) * 0.58 * moss[..., None]
    img = rising_damp(cv, img, height=0.52, amp=0.22, colour="#625343", strength=0.26, salt=0.12)
    img = splash(cv, img, height=0.32, colour="#7a6450", strength=0.45)
    img = grime(cv, img, strength=0.05)
    img = cracks(cv, img, count=6, reach=0.9)
    return img


def draw_text(ctx, text, x, y, size, colour, align="left", bold=True, family="Arial", outline=None, alpha=1.0):
    """Upright lettering whose baseline sits at wall height y (the canvas context is y-up)."""
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(1, -1)
    ctx.select_font_face(family, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    ctx.set_font_size(size)
    ext = ctx.text_extents(text)
    dx = {"left": -ext.x_bearing, "center": -ext.width / 2 - ext.x_bearing, "right": -ext.width - ext.x_bearing}[align]
    ctx.move_to(dx, 0)
    ctx.text_path(text)
    if outline:
        ctx.set_source_rgba(*srgb(outline), alpha)
        ctx.set_line_width(size * 0.08)
        ctx.stroke_preserve()
    ctx.set_source_rgba(*srgb(colour), alpha)
    ctx.fill()
    ctx.restore()


def dressed_stone(ctx, rng, x0, x1, y0, y1, course=(0.16, 0.25), length=(0.3, 0.66), mortar="#4d443b",
                  tones=("#a79a88", "#9a8c7a", "#b0a491", "#8c8070", "#a39785", "#9c6b45"), soot=0.4):
    """Laterite/basalt compound-wall blocks: weathered tan-grey faces, dark joints and soot."""
    ctx.save()
    ctx.rectangle(x0, y0, x1 - x0, y1 - y0)
    ctx.clip()
    ctx.set_source_rgb(*srgb(mortar))
    ctx.paint()
    y = y0 - rng.uniform(0, 0.1)
    while y < y1:
        h = rng.uniform(*course)
        x = x0 - rng.uniform(0, 0.4)
        while x < x1:
            w = rng.uniform(*length)
            tone = srgb(tones[rng.integers(len(tones) - 1)] if rng.random() > 0.04 else tones[-1])
            tone = np.clip(tone * rng.uniform(0.85, 1.06), 0, 1)
            inset = rng.uniform(0.014, 0.034)
            corners = [(x + inset + rng.uniform(0, 0.025), y + inset + rng.uniform(0, 0.012)),
                       (x + w - inset - rng.uniform(0, 0.02), y + inset + rng.uniform(0, 0.018)),
                       (x + w - inset - rng.uniform(0, 0.03), y + h - inset - rng.uniform(0, 0.012)),
                       (x + inset + rng.uniform(0, 0.02), y + h - inset - rng.uniform(0, 0.02))]
            ctx.move_to(*corners[0])
            for corner in corners[1:]:
                ctx.line_to(*corner)
            ctx.close_path()
            ctx.set_source_rgb(*tone)
            ctx.fill_preserve()
            ctx.save()
            ctx.clip()
            for _ in range(10):
                ctx.set_source_rgba(*(np.clip(tone * rng.uniform(0.7, 1.15), 0, 1)), rng.uniform(0.2, 0.5))
                ctx.arc(x + rng.uniform(0, w), y + rng.uniform(0, h), rng.uniform(0.01, 0.05), 0, 2 * math.pi)
                ctx.fill()
            # Bevelled, chisel-dressed faces: lit upper arris, shadowed lower arris.
            ctx.set_source_rgba(1, 0.97, 0.9, 0.28)
            ctx.rectangle(x, y + h - inset - 0.028, w, 0.022)
            ctx.fill()
            ctx.set_source_rgba(0.1, 0.08, 0.06, 0.45)
            ctx.rectangle(x, y + inset, w, 0.03)
            ctx.fill()
            if rng.random() < soot:
                for _ in range(rng.integers(2, 6)):
                    ctx.save()
                    ctx.translate(x + rng.uniform(0, w), y + rng.uniform(0, h))
                    ctx.scale(rng.uniform(0.03, 0.14), rng.uniform(0.02, 0.07))
                    ctx.arc(0, 0, 1, 0, 2 * math.pi)
                    ctx.restore()
                    ctx.set_source_rgba(0.07, 0.07, 0.08, rng.uniform(0.2, 0.55))
                    ctx.fill()
            ctx.restore()
            ctx.new_path()
            x += w
        y += h
    ctx.restore()


def paint_drips(ctx, rng, x0, x1, top, colours, count, length=(0.45, 1.55), width=(0.006, 0.016), floor=None):
    """Poured paint: a continuous pooled multicolour top ribbon with organic overlapping gravity runs."""
    segs = max(40, int((x1 - x0) / 0.08))
    xs_band = np.linspace(x0, x1, segs)
    for k in range(segs - 1):
        xa, xb = float(xs_band[k]), float(xs_band[k + 1])
        col = srgb(colours[(k // 2 + int(rng.integers(2))) % len(colours)])
        thick = rng.uniform(0.032, 0.068)
        ctx.set_source_rgba(*col, rng.uniform(0.82, 0.96))
        ctx.move_to(xa, top + rng.uniform(-0.006, 0.012))
        ctx.line_to(xb, top + rng.uniform(-0.006, 0.012))
        ctx.line_to(xb, top - thick)
        ctx.line_to(xa, top - thick * rng.uniform(0.85, 1.15))
        ctx.close_path()
        ctx.fill()
    for _ in range(count):
        x = rng.uniform(x0, x1)
        w = rng.uniform(*width)
        start = top + rng.normal(0, 0.012)
        end = start - rng.uniform(*length)
        if floor is not None and end < floor(x) and rng.random() < 0.8:
            end = floor(x) + rng.uniform(0.0, 0.08)
        colour = srgb(colours[rng.integers(len(colours))])
        ctx.set_source_rgba(*colour, rng.uniform(0.82, 1.0))
        wobble = rng.normal(0, 0.005, 6)
        ctx.move_to(x - w * 0.65, start)
        for k, dx in enumerate(wobble):
            taper = 0.65 - 0.20 * (k / len(wobble))
            ctx.line_to(x - w * taper + dx, start + (end - start) * (k + 1) / len(wobble))
        ctx.line_to(x + w * 0.45 + wobble[-1], end)
        for k, dx in enumerate(wobble[::-1]):
            taper = 0.45 + 0.20 * (k / len(wobble))
            ctx.line_to(x + w * taper + dx, end + (start - end) * (k + 1) / len(wobble))
        ctx.close_path()
        ctx.fill()
        if rng.random() < 0.45:
            ctx.arc(x + wobble[-1], end, w * 0.62, 0, 2 * math.pi)
            ctx.fill()


def chalk_scrawl(ctx, rng, x, y, width, height, words=3):
    """Powdery, illegible hand scrawl: looping glyph strokes, not a font."""
    cursor = x
    for _ in range(words):
        letters = rng.integers(3, 7)
        size = height * rng.uniform(0.6, 1.0)
        for _ in range(letters):
            kind = rng.integers(5)
            w = size * rng.uniform(0.35, 0.7)
            base = y + rng.normal(0, size * 0.06)
            ctx.new_path()
            if kind == 0:
                ctx.move_to(cursor, base + size)
                ctx.line_to(cursor + rng.normal(0, 0.01), base)
                ctx.move_to(cursor, base + size * 0.55)
                ctx.curve_to(cursor + w, base + size * 0.9, cursor + w, base + size * 0.2, cursor, base + size * 0.3)
            elif kind == 1:
                ctx.move_to(cursor, base + size * 0.5)
                ctx.line_to(cursor + w * 0.33, base)
                ctx.line_to(cursor + w * 0.66, base + size * 0.5)
                ctx.line_to(cursor + w, base)
            elif kind == 2:
                ctx.arc(cursor + w / 2, base + size * 0.28, w / 2, 0.3, 2 * math.pi - 0.3)
            elif kind == 3:
                ctx.move_to(cursor, base)
                ctx.line_to(cursor, base + size * 0.6)
                ctx.curve_to(cursor + w * 0.2, base + size * 0.75, cursor + w, base + size * 0.7, cursor + w, base)
            else:
                ctx.move_to(cursor + w, base + size * 0.55)
                ctx.curve_to(cursor - w * 0.2, base + size * 0.7, cursor + w * 1.1, base - size * 0.1, cursor, base + size * 0.05)
            ctx.set_line_width(rng.uniform(0.014, 0.024))
            ctx.stroke()
            cursor += w + rng.uniform(0.02, 0.06)
        cursor += rng.uniform(0.12, 0.25)
        if cursor > x + width:
            break


def print_finish(cv, layer, rng, hatch=0.06, grain=0.12):
    """Make vector art read as printed paper: grain, faint hatching and ink-step posterisation."""
    rgb, alpha = layer[..., :3], layer[..., 3:4]
    fine = blur(rng.normal(0.0, 1.0, (cv.H, cv.W)).astype(np.float32), 0.6)
    lines = (np.sin((cv.A + cv.Y) * 2 * math.pi / 0.011) > 0.55).astype(np.float32)
    rgb = rgb * (1 + grain * fine[..., None]) * (1 - hatch * lines[..., None])
    out = np.concatenate([np.clip(rgb, 0, 1), alpha], axis=2)
    return posterize(out, levels=12, keep=0.65)


@painter("chapel_35_pasteup_wall")
def paint_pasteup_wall(cv, site, faces):
    import mural_figures as F

    lay = site["layout"]
    rng = np.random.default_rng(3535)
    b0, b1 = lay["black_band"]

    saved = cv.height.copy()
    under = plaster(cv, lay["underpaint"], variation=0.06, grain=0.05)
    cream = plaster(cv, lay["cream"], variation=0.05, grain=0.05)
    top = plaster(cv, lay["pink"], variation=0.06, grain=0.04, warm=0.01)
    cv.height = saved
    # Natural warm-tan weathered Bandra sand-cement delamination (50% less static noise, broken subtle rims!)
    fine = blur(rng.normal(0.0, 1.0, (cv.H, cv.W)).astype(np.float32), 0.9)
    grit = cv.noise(0.018, 2) - 0.5
    cement = np.zeros((cv.H, cv.W, 3), dtype=np.float32) + srgb("#a69c84")
    cement *= (1 + 0.055 * fine + 0.095 * grit + 0.07 * (cv.noise(0.22, 3) - 0.5))[..., None]
    dark_speck = rng.random((cv.H, cv.W)) < 0.008
    light_speck = rng.random((cv.H, cv.W)) < 0.007
    cement[dark_speck] = srgb("#756e5f")
    cement[light_speck] = srgb("#bfb7a4")
    cement = np.clip(cement, 0, 1)

    xs = np.linspace(0, cv.w_m, cv.W)
    edge = b1 + 0.01 * np.cumsum(rng.normal(0, 0.25, xs.size)) / np.sqrt(np.arange(1, xs.size + 1)) \
        + 0.006 * np.sin(xs * 13.0)
    dado = ((cv.Y <= edge[None, :]) & (cv.Y >= b0)).astype(np.float32)
    dark = np.zeros_like(top) + srgb(lay["black"])
    roller = cv.noise(0.03, 2, stretch=(3.0, 0.35)) - 0.5
    dark = dark * (1 + 0.16 * roller[..., None] + 0.08 * fine[..., None])
    chips = (rng.random((cv.H, cv.W)) < 0.0015) & (dado > 0)
    dark[chips] = srgb("#9a968c")
    img = top * (1 - dado[..., None]) + dark * dado[..., None]
    foot = (cv.Y < b0).astype(np.float32)
    img = img * (1 - foot[..., None]) + cement * foot[..., None]
    cv.height += blur(dado, 2.5) * 0.2

    # Losses: connected bottom-up cement scars, clustered upper losses, sparse small flakes.
    lossf = np.zeros((cv.H, cv.W), dtype=np.float32)
    ragged = cv.noise(0.08, 4, 0.6) - 0.5
    jag = cv.noise(0.035, 3, 0.7) - 0.5
    for x0, x1, height in lay["losses"]["bottom"]:
        width = x1 - x0
        u = (cv.A - (x0 + x1) / 2) / (width / 2 + 0.25)
        crest = height * np.clip(1 - np.abs(u) ** 1.3, 0, 1) * (0.75 + 0.5 * cv.noise(0.3, 2))
        lossf = np.maximum(lossf, (cv.Y < crest + 0.35 * ragged + 0.12 * jag).astype(np.float32))
    ux0, ux1, uy0, uy1, count = lay["losses"]["upper"]
    for _ in range(int(count)):
        cx_, cy_ = rng.uniform(ux0, ux1), rng.uniform(uy0, uy1)
        r = rng.uniform(0.05, 0.16)
        d = np.hypot(cv.A - cx_, (cv.Y - cy_) * rng.uniform(0.8, 1.4)) / r
        lossf = np.maximum(lossf, (d < 1.0 + 0.6 * ragged).astype(np.float32))
    flakes = cv.noise(0.35, 5, 0.6)
    lossf = np.maximum(lossf, (flakes > np.quantile(flakes, 0.965)).astype(np.float32))
    grown = (blur(lossf, 2.2) > 0.12).astype(np.float32)
    rim = np.clip(grown - lossf, 0, 1) * (cv.noise(0.06, 2) > 0.62)
    rim_colour = np.where((cv.noise(0.5, 2) > 0.5)[..., None], cream, under)
    img = img * (1 - rim[..., None]) + rim_colour * rim[..., None]
    img = img * (1 - lossf[..., None]) + cement * lossf[..., None]
    lip = np.clip(grown - lossf, 0, 1) * (cv.noise(0.06, 2) > 0.84)
    img = img * (1 - 0.14 * lip[..., None])
    cv.height -= lossf * 0.55
    cv.height += (fine * 0.12 + grit * 0.32) * lossf

    # Paste-ups: ~14 original print designs, several reprinted, bounded and densely overlapped.
    pal = lay["palette"]
    warm = pal["warm"]
    ink = pal.get("ink", "#1c1715")
    skins = ["#8d5a3c", "#a86b47", "#b97e5a", "#7a4a33", "#9b6142", "#c98d63", "#b5745a"]
    designs = []
    portrait_kinds = [
        dict(female=False, turn=0.3, hair_style="short", moustache=True, stubble=0.85, hair="#9a9590", style="hatch"),
        dict(female=True, turn=-0.25, hair_style="bun", bindi="#b3122e", earrings="#d9a53a", style="halftone", scarf="#c84644"),
        dict(female=False, turn=-0.1, hair_style="swept", moustache=False, smile=0.7, style="fade", glasses=True),
        dict(female=True, turn=0.2, hair_style="bun", bindi="#8d1022", nose_ring=True, style="hatch"),
        dict(female=False, turn=0.0, hair_style="short", moustache=True, turban="#d6723b", style="halftone"),
        dict(female=False, turn=-0.3, hair_style="swept", moustache=True, stubble=0.4, style="duotone"),
        dict(female=True, turn=0.1, hair_style="bun", smile=0.5, style="duotone", scarf="#dfaa4b"),
    ]
    for k, kind in enumerate(portrait_kinds):
        spec = F.FaceSpec(skin=skins[k], hair=kind.get("hair", ["#151110", "#2a1e18", "#3b2b22"][k % 3]),
                          female=kind["female"], turn=kind["turn"], smile=kind.get("smile", rng.uniform(0.0, 0.4)),
                          jaw=rng.uniform(0.3, 0.9), hair_style=kind["hair_style"], moustache=kind.get("moustache", False),
                          stubble=kind.get("stubble", 0.0), bindi=kind.get("bindi"), earrings=kind.get("earrings"),
                          nose_ring=kind.get("nose_ring", False), gaze=(rng.uniform(-0.3, 0.3), 0.0), neck=False)
        if kind["style"] == "duotone":
            spec.skin = F.hexrgb("#c47a5e")
            spec.hair = F.hexrgb(ink)
        designs.append(("portrait", {"spec": spec, "ground": warm[k % len(warm)], "kind": kind}))
    designs.append(("profile", {"ground": "#bc6d55", "ink": "#2b1d18", "hair": "#1a1210", "facing": 1}))
    designs.append(("profile", {"ground": "#dfaa4b", "ink": "#3a241c", "hair": "#20160f", "facing": -1}))
    designs.append(("mask", {"kind": "sun", "clay": "#c47a5e", "accent": "#d6723b", "ink": "#2a1a14"}))
    designs.append(("mask", {"kind": "moon", "clay": "#d8c8ac", "accent": "#c84644", "ink": "#2a1a14"}))
    designs.append(("mask", {"kind": "leaf", "clay": pal["teal"], "accent": "#bc6d55", "ink": "#1e2a26"}))
    designs.append(("cutout", {"kind": "hand", "colour": "#c84644", "ink": "#2a1a14"}))
    designs.append(("cutout", {"kind": "flower", "colour": "#dfaa4b", "ink": "#a85a45"}))
    weights = np.array([1.1, 1.0, 1.0, 1.0, 0.9, 0.9, 0.9, 0.7, 0.7, 0.55, 0.45, 0.22, 0.3, 0.25])
    weights /= weights.sum()

    cl = lay["cluster"]
    (ccx, ccy), cw, ch = cl["centre"], cl["w"], cl["h"]
    bx0, bx1, by0, by1 = cl.get("bounds", (ccx - cw / 2, ccx + cw / 2, ccy - ch / 2, ccy + ch / 2))

    def envelope(x, y):
        u, v = (x - ccx) / (cw / 2), (y - ccy) / (ch / 2)
        return abs(u) ** 3.2 + abs(v) ** 3.2 <= 1.0 + 0.1 * math.sin(5 * math.atan2(v, u) + 0.7)

    def fits(x, y, size):
        r = size * 0.5
        return (bx0 + r <= x <= bx1 - r and by0 + r <= y <= by1 - r * 0.9) and envelope(x, y)

    gx = np.linspace(bx0, bx1, 130)
    gy = np.linspace(by0, by1, 105)
    GX, GY = np.meshgrid(gx, gy)
    region = np.vectorize(envelope)(GX, GY)
    covered = np.zeros_like(region)
    placements = []
    anchors = max(6, cl.get("anchors", 5))
    for index in range(380):
        if index < anchors:
            for _ in range(60):
                ang = 2 * math.pi * index / anchors + rng.uniform(-0.28, 0.28)
                size = rng.uniform(0.44, 0.58)
                x, y = ccx + cw * 0.26 * math.cos(ang), ccy + ch * 0.22 * math.sin(ang)
                if fits(x, y, size):
                    break
            design = index % 7
        else:
            best = None
            for _ in range(30):
                size = rng.uniform(0.22, 0.30) if rng.random() < 0.55 else rng.uniform(0.30, 0.40)
                x, y = rng.uniform(bx0, bx1), rng.uniform(by0, by1)
                if not fits(x, y, size):
                    continue
                if any(math.dist((x, y), (ax, ay)) < asz * 0.48 for ax, ay, asz, *_ in placements[:anchors]) \
                        and rng.random() < 0.90:
                    continue
                disc = ((GX - x) ** 2 + (GY - y) ** 2) <= (size * 0.4) ** 2
                gain = (disc & region & ~covered).sum() / max(1, disc.sum())
                if best is None or gain > best[0]:
                    best = (gain, x, y, size)
            if best is None:
                continue
            _, x, y, size = best
            design = int(rng.choice(len(designs), p=weights))
        placements.append((x, y, size, design, rng.uniform(-0.24, 0.24), rng.integers(1 << 30)))
        covered |= ((GX - x) ** 2 + (GY - y) ** 2) <= (size * 0.4) ** 2
        if (covered & region).sum() >= min(0.90, cl.get("coverage", 0.8) + 0.04) * region.sum():
            break
    # Draw small background heads first and hero anchor portraits on top so anchor prints read clearly!
    placements = placements[anchors:] + placements[:anchors]

    surface, ctx = cv.surface()
    for x, y, size, design, rot, seed in placements:
        kind, d = designs[design]
        local = np.random.default_rng(int(seed))
        p = F.Painter(ctx, (x, y), size / 1.3, local)
        p.enter()
        ctx.rotate(rot)
        notch = local.uniform(0, 2 * math.pi) if local.random() < 0.15 else None
        rim_w = local.uniform(0.001, 0.006) * 1.3 / size
        rim = F.hexrgb(local.choice(["#efe3ce", "#e9dcc4", "#f3ead8"]))
        fade = (lambda local=local: F.print_overlay(p, "fade", ink, local, local.uniform(0.1, 0.3))) \
            if local.random() < 0.4 else None
        if kind == "portrait":
            spec, style = d["spec"], d["kind"]
            outline = [(x0 * 1.16, y0 * 1.12 - 0.02) for x0, y0 in F.head_outline(spec)]
            if notch is not None:
                outline = [(px * (0.86 if abs(math.atan2(py, px) - notch) < 0.35 else 1.0), py) for px, py in outline]

            def motif(spec=spec, d=d, style=style, local=local):
                p.fill(F._ring_points(0.62, 0.7), F.hexrgb(d["ground"]))
                F.paint_face(p, spec)
                if style.get("turban"):
                    F.paint_turban(p, spec, style["turban"])
                if style.get("scarf"):
                    F.paint_headscarf(p, spec, style["scarf"])
                if style.get("glasses"):
                    F.paint_glasses(p, spec, ink)
                if style["style"] in ("hatch", "halftone"):
                    strong = 1.6 if size >= 0.4 else 1.0
                    F.print_overlay(p, style["style"], ink, local, (0.2 if style["style"] == "hatch" else 0.16) * strong)
            F.paste_up(p, outline, F.hexrgb(d["ground"]), motif, rim=rim, rim_width=rim_w, finish=fade)
        elif kind == "profile":
            outline = F._ring_points(0.58, 0.62, 30, 0.03, local, notch)
            F.paste_up(p, outline, F.hexrgb(d["ground"]),
                       lambda d=d, local=local: (F.paint_profile_print(p, F.hexrgb(d["ground"]), F.hexrgb(d["ink"]),
                                                                        F.hexrgb(d["hair"]), d["facing"], local),
                                                 F.print_overlay(p, "hatch", ink, local, 0.12)),
                       rim=rim, rim_width=rim_w, finish=fade)
        elif kind == "mask":
            outline = F._ring_points(0.66, 0.68, 30, 0.04, local, notch)
            F.paste_up(p, outline, F.hexrgb(local.choice(["#bc6d55", "#c84644", "#a85a45", "#d6723b"])),
                       lambda d=d, local=local: (F.paint_folk_mask(p, d["kind"], d["clay"], d["accent"], d["ink"], local),
                                                 F.print_overlay(p, "halftone", ink, local, 0.1)),
                       rim=rim, rim_width=rim_w, finish=fade)
        else:
            outline = F._ring_points(0.6, 0.6, 26, 0.06, local, notch)
            F.paste_up(p, outline, F.hexrgb(local.choice(["#d8c8ac", "#dbb184", "#bc6d55"])),
                       lambda d=d, local=local: F.paint_cutout(p, d["kind"], d["colour"], d["ink"], local),
                       rim=rim, rim_width=rim_w, finish=fade)
        p.leave()
    stickers = print_finish(cv, Canvas.rgba(surface), rng, hatch=0.03, grain=0.14)
    torn = smoothstep(0.8, 0.82, cv.noise(0.07, 3)) * (0.3 + 0.7 * smoothstep(1.2, 3.0, cv.Y))
    stickers[..., 3] *= 1 - torn
    img, sticker_alpha = apply_paint(cv, img, stickers, show_through=0.18)
    lift = np.clip(sticker_alpha - blur(sticker_alpha, 1.5), 0, 1)
    img = np.clip(img * (1 + 0.2 * lift[..., None]), 0, 1)
    cv.height += sticker_alpha * 0.15

    # Original chalk lettering in a hand-written face, stroked thin and powdery, partly rubbed off.
    surface, ctx = cv.surface()
    zx, zy = lay["chalk"]
    for k, text in enumerate(lay.get("chalk_text", ["RANWAR"])):
        ctx.save()
        ctx.translate(zx + k * 2.25, zy + (0.07 if k % 2 else 0.0))
        ctx.rotate(rng.uniform(-0.05, 0.05))
        ctx.scale(1, -1)
        ctx.select_font_face("Ink Free", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        ctx.set_font_size(0.22 - 0.03 * k)
        ctx.move_to(0, 0)
        ctx.text_path(text)
        ctx.restore()
        ctx.set_source_rgba(*srgb("#dddcd6"), 0.85)
        ctx.set_line_width(0.012)
        ctx.stroke()
    chalk = Canvas.rgba(surface)
    chalk[..., 3] *= np.clip((cv.noise(0.03, 2) - 0.25) * 2.2, 0, 1) * np.clip(0.5 + 0.8 * cv.noise(0.008, 2), 0, 1)
    img, _ = apply_paint(cv, img, chalk, show_through=0.0)

    meter = next((f for f in site.get("fixtures", []) if f["kind"] == "meter_box"), None)
    if meter:
        img = rain_streaks(cv, img, [(meter["a"] - 0.12, meter["a"] + 0.2, meter["y"])], colour="#3a352c", strength=0.55,
                           count=5, max_len=0.55, width=(0.02, 0.07))
    img = rain_streaks(cv, img, [(0.0, cv.w_m, cv.bottom + cv.h_m - 0.05)], strength=0.3, count=30, max_len=2.2)
    img = rising_damp(cv, img, height=0.45, amp=0.15, colour="#3d3b33", strength=0.3, salt=0.18)
    img = splash(cv, img, height=0.28, strength=0.45)
    img = cracks(cv, img, count=16, reach=1.1, start=[(rng.uniform(0, cv.w_m), rng.uniform(b1, cv.h_m)) for _ in range(6)])
    img = cracks(cv, img, count=6, reach=1.6)
    img = grime(cv, img, colour="#6d655c", strength=0.06)
    return img


def film_strip(ctx, rng, box):
    """An original curling cinema film ribbon: twisting pale/blue base, dark frames and sprocket holes."""
    x0, x1, y0, y1 = box
    p0, p1, p2, p3 = (x0 + 0.4, y0 + 0.2), (x1 + 0.9, y0 + 1.1), (x0 - 0.7, y1 - 1.3), (x1 - 0.2, y1 - 0.3)
    n = 140
    ts = np.linspace(0, 1, n)
    pts = [((1 - t) ** 3 * p0[0] + 3 * (1 - t) ** 2 * t * p1[0] + 3 * (1 - t) * t * t * p2[0] + t ** 3 * p3[0],
            (1 - t) ** 3 * p0[1] + 3 * (1 - t) ** 2 * t * p1[1] + 3 * (1 - t) * t * t * p2[1] + t ** 3 * p3[1]) for t in ts]
    width = 0.72
    twist = 1.0 - 2.0 * np.exp(-((ts - 0.56) / 0.08) ** 2)
    pale, blue, dark = srgb("#dde4ea"), srgb("#6f8fb3"), srgb("#23272e")
    for k in range(n - 1):
        (ax, ay), (bx, by) = pts[k], pts[k + 1]
        tx, ty = bx - ax, by - ay
        length = math.hypot(tx, ty) or 1.0
        nx, ny = -ty / length, tx / length
        w0, w1 = width * max(0.3, abs(twist[k])) / 2, width * max(0.3, abs(twist[k + 1])) / 2
        quad = [(ax + nx * w0, ay + ny * w0), (bx + nx * w1, by + ny * w1), (bx - nx * w1, by - ny * w1),
                (ax - nx * w0, ay - ny * w0)]
        face = twist[k] >= 0
        base = pale if face else blue
        shadeval = 0.75 + 0.25 * abs(twist[k])
        ctx.move_to(*quad[0])
        for q in quad[1:]:
            ctx.line_to(*q)
        ctx.close_path()
        ctx.set_source_rgb(*np.clip(base * shadeval, 0, 1))
        ctx.fill()
        if face and abs(twist[k]) > 0.35:
            if k % 9 < 7:
                inner = 0.62
                ctx.move_to(ax + nx * w0 * inner, ay + ny * w0 * inner)
                ctx.line_to(bx + nx * w1 * inner, by + ny * w1 * inner)
                ctx.line_to(bx - nx * w1 * inner, by - ny * w1 * inner)
                ctx.line_to(ax - nx * w0 * inner, ay - ny * w0 * inner)
                ctx.close_path()
                tone = np.clip(dark + (0.12 * math.sin(k * 0.7) + 0.1) * srgb("#c8a96a"), 0, 1)
                ctx.set_source_rgb(*tone)
                ctx.fill()
            if k % 3 == 0:
                for side in (-1, 1):
                    cxh = (ax + bx) / 2 + nx * side * (w0 + w1) / 2 * 0.82
                    cyh = (ay + by) / 2 + ny * side * (w0 + w1) / 2 * 0.82
                    ctx.rectangle(cxh - 0.018, cyh - 0.012, 0.036, 0.024)
                    ctx.set_source_rgb(*dark)
                    ctx.fill()


def cinema_motif(ctx, rng, cinema):
    """An original cinema motif: two film reels and a looping strip (no characters, no puppetry)."""
    (r1x, r1y, r1), (r2x, r2y, r2) = cinema["reels"]
    tx, ty = cinema["strip_to"]
    film_strip(ctx, rng, (min(tx, r1x) - 0.2, max(tx, r2x) + 0.1, ty, r1y - r1 * 0.2))
    ctx.save()
    ctx.set_line_width(0.07)
    ctx.set_source_rgb(*srgb("#5d8096"))
    ctx.move_to(r1x + r1 * 0.7, r1y - r1 * 0.7)
    ctx.curve_to(r1x + r1 * 1.4, r1y - r1 * 1.1, r2x - r2 * 0.2, r2y + r2 * 1.6, r2x, r2y + r2 * 0.9)
    ctx.stroke()
    ctx.restore()
    for cx, cy, r, wound in ((r2x, r2y, r2, False), (r1x, r1y, r1, True)):
        grad = cairo.RadialGradient(cx - r * 0.3, cy + r * 0.3, r * 0.05, cx, cy, r)
        grad.add_color_stop_rgb(0.0, *srgb("#f6ead0"))
        grad.add_color_stop_rgb(0.65, *srgb("#ead9b5"))
        grad.add_color_stop_rgb(1.0, *srgb("#b9996a"))
        ctx.arc(cx, cy, r, 0, 2 * math.pi)
        ctx.set_source(grad)
        ctx.fill()
        if wound:
            ctx.arc(cx, cy, r * 0.93, 0, 2 * math.pi)
            ctx.arc_negative(cx, cy, r * 0.62, 2 * math.pi, 0)
            ctx.set_source_rgb(*srgb("#2a2622"))
            ctx.fill()
            for k in range(5):
                ctx.arc(cx, cy, r * (0.66 + 0.05 * k), 0, 2 * math.pi)
                ctx.set_source_rgba(*srgb("#5a4f45"), 0.5)
                ctx.set_line_width(0.004)
                ctx.stroke()
        for k in range(5):
            a = 2 * math.pi * k / 5 + 0.3
            hx_, hy_ = cx + r * 0.36 * math.cos(a), cy + r * 0.36 * math.sin(a)
            ctx.arc(hx_, hy_, r * 0.17, 0, 2 * math.pi)
            ctx.set_source_rgb(*srgb("#2b3a44"))
            ctx.fill()
            ctx.arc(hx_ + r * 0.03, hy_ - r * 0.03, r * 0.12, 0, 2 * math.pi)
            ctx.set_source_rgba(*srgb("#5d8096"), 0.5)
            ctx.fill()
        ctx.arc(cx, cy, r * 0.12, 0, 2 * math.pi)
        ctx.set_source_rgb(*srgb("#3a3328"))
        ctx.fill()
        ctx.arc(cx, cy, r, 0, 2 * math.pi)
        ctx.set_source_rgb(*srgb("#3a3328"))
        ctx.set_line_width(0.025)
        ctx.stroke()


def fit_text(ctx, text, right, baseline, width, colour, bold=True, family="Arial"):
    ctx.save()
    ctx.select_font_face(family, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    ctx.set_font_size(1.0)
    size = width / max(1e-6, ctx.text_extents(text).x_advance)
    ctx.restore()
    draw_text(ctx, text, right, baseline, size, colour, align="right", bold=bold, family=family)
    return size


@painter("waroda_manoville_mural")
def paint_manoville(cv, site, faces):
    import mural_figures as F

    lay = site["layout"]
    rng = np.random.default_rng(7380)
    wall = plaster(cv, lay["house"], variation=0.05, grain=0.035)
    m0, m1, mtop = lay["mural"]
    p0, p1 = lay["parapet"]

    surface, ctx = cv.surface()
    ctx.set_source_rgb(*srgb("#6f6b63"))
    ctx.rectangle(0, 0, cv.w_m, 0.22)
    ctx.fill()
    ax0, ax1, ay0, ay1 = lay.get("ashlar", (0, 0, 0, 0))
    for y in np.arange(ay0 + 0.3, ay1, 0.3):
        ctx.move_to(ax0, y)
        ctx.line_to(min(ax1, m0), y)
        for x in np.arange(ax0 + (0.3 if int(y / 0.3) % 2 else 0.0), min(ax1, m0), 0.6):
            ctx.move_to(x, y)
            ctx.line_to(x, y + 0.3)
    ctx.set_source_rgba(*srgb("#bdb9a2"), 0.55)
    ctx.set_line_width(0.012)
    ctx.stroke()
    ctx.rectangle(m0, 0.0, m1 - m0, mtop)
    ctx.set_source_rgb(*srgb(lay["green"][0]))
    ctx.fill()
    hand_rays(ctx, rng, tuple(lay["ray_center"]), 22, lay["green"], math.radians(2.0), (m0, m1, 0.0, mtop), wobble=0.02)
    ground = Canvas.rgba(surface)

    surface, ctx = cv.surface()
    cinema_motif(ctx, rng, lay["cinema"])
    film = Canvas.rgba(surface)

    surface, ctx = cv.surface()
    hx, hy = lay["head"]
    scale = lay["head_height"] / 1.2
    p = F.Painter(ctx, (hx, hy), scale, rng)
    p.enter()
    spec = F.FaceSpec(skin="#c88d67", hair="#161313", turn=0.16, jaw=0.62, smile=0.42, brow=0.42, moustache=True,
                      stubble=0.25, gaze=(0.18, -0.03), shadow_tint="#4e2620", hair_style="swept", light=F.hexrgb("#ffe4c2"))
    b0, b1 = lay["body_span"]
    widths = ((hx - b0) / scale / 1.42, (b1 - hx) / scale / 1.42)
    F.paint_coat_bust(p, spec, coat=lay["coat"], top=lay["top"], length=hy / scale + 0.3, widths=widths,
                      lift=lay["neck_lift"], folds={"hi": lay["coat_hi"], "deep": lay["coat_deep"]}, vee=lay.get("vee"))
    F.paint_hero_face(p, spec)
    p.leave()
    figure = posterize(soften(Canvas.rgba(surface), 1.4, 0.35), levels=24, keep=0.82)

    # Real-world Waroda Road Manoville mural has NO "Painted for the people of Ranwar" / "AAMCHI RANWAR" disclaimer!
    art = composite(composite(ground, film), figure)
    img, paint = apply_paint(cv, wall, art, show_through=0.14, edge_noise=0.22)
    img = brush_texture(cv, img, figure[..., 3], amount=0.10, cell=0.055)
    img = brush_texture(cv, img, film[..., 3], amount=0.06)

    v0, v1 = lay["vignette"]
    mural = ((cv.A >= m0) & (cv.A <= m1) & (cv.Y <= mtop)).astype(np.float32)
    shade_amt = smoothstep(v0, v1, cv.Y) * (0.25 + 0.3 * mural)
    img = img * (1 - shade_amt[..., None]) + srgb("#172b27") * shade_amt[..., None]
    c = lay["cornice"]
    groove = np.exp(-((cv.Y - c) / 0.012) ** 2)
    lit = np.exp(-((cv.Y - c - 0.03) / 0.012) ** 2)
    img = img * (1 - 0.3 * groove[..., None]) * (1 + 0.06 * lit[..., None])
    cv.height += lit * 0.6 - groove * 0.8

    parapet = ((cv.Y >= p0) & (cv.Y <= p1)).astype(np.float32)
    conc = plaster(cv, "#8f8a7e", variation=0.12, grain=0.08, pits=0.004)
    img = img * (1 - parapet[..., None]) + conc * parapet[..., None]
    xs = np.linspace(0, cv.w_m, cv.W)
    band_depth = 0.16 + 0.24 * cv.noise(0.35, 3)[0]
    dirty = (cv.Y > p1 - band_depth[None, :]) & (cv.Y <= p1)
    img[dirty] = img[dirty] * 0.42 + srgb("#343929") * 0.58
    img = rain_streaks(cv, img, [(0.0, cv.w_m, p1)], colour="#25241c", strength=0.92, count=26, max_len=1.05,
                       width=(0.03, 0.12))
    img = rain_streaks(cv, img, [(0.0, cv.w_m, mtop + 0.12)], colour="#28281f", strength=0.78, count=24, max_len=0.95,
                       width=(0.03, 0.11))
    # Heavy Waroda Road water-path monsoon algae/grime runoff down the left cream porch facade, window sill & columns
    img = rain_streaks(cv, img, [(0.0, m0, mtop + 0.18)], colour="#2c2e22", strength=0.82, count=18, max_len=2.25,
                       width=(0.035, 0.13))
    img = rain_streaks(cv, img, [(0.0, m0, c + 0.04)], colour="#2f3124", strength=0.78, count=18, max_len=2.45,
                       width=(0.04, 0.14))
    porch_damp = ((cv.A < m0 + 0.12) & (cv.Y < 1.15)).astype(np.float32)
    pd_mask = porch_damp * (1.0 - smoothstep(0.15, 0.95 + 0.25 * cv.noise(0.35, 2), cv.Y)) * smoothstep(0.30, 0.70, cv.noise(0.25, 3))
    img = img * (1.0 - 0.42 * pd_mask[..., None]) + srgb("#3c3d30") * (0.42 * pd_mask[..., None])
    cv.height += parapet * 0.4

    img = flaking(cv, img, (cv.A < m0).astype(np.float32), "#b9b4a6", amount=0.004, cell=0.05, rim="#8f8a7f")
    window = [o for o in site["openings"] if o["kind"] == "window"][0]
    img = rain_streaks(cv, img, [(window["a0"], window["a1"], window["y0"] - 0.08)], colour="#2e2c26", strength=0.65,
                       count=6, max_len=1.4, width=(0.03, 0.08))
    surface, ctx = cv.surface()
    for k in range(3):
        x = window["a0"] + 0.3 + k * 0.55 + rng.uniform(-0.1, 0.1)
        y = window["y0"] - 0.05
        ctx.move_to(x, y)
        end = rng.uniform(2.6, 2.9)
        while y > end:
            x += rng.normal(0, 0.01)
            y -= 0.04
            ctx.line_to(x, y)
        ctx.set_source_rgba(*srgb("#2f4a2a"), 0.9)
        ctx.set_line_width(0.012)
        ctx.stroke()
        for _ in range(26):
            yy = rng.uniform(end, window["y0"] - 0.05)
            ctx.save()
            ctx.translate(x + rng.normal(0, 0.03), yy)
            ctx.rotate(rng.uniform(0, math.pi))
            ctx.scale(0.03, 0.016)
            ctx.arc(0, 0, 1, 0, 2 * math.pi)
            ctx.restore()
            ctx.set_source_rgba(*srgb(["#2f5a30", "#3f6e3a", "#264a26"][int(rng.integers(3))]), 0.95)
            ctx.fill()
    vines = Canvas.rgba(surface)
    img, _ = apply_paint(cv, img, vines, show_through=0.0)
    img = rising_damp(cv, img, height=0.35, amp=0.1, strength=0.25, salt=0.1)
    img = splash(cv, img, height=0.3, strength=0.45)
    img = grime(cv, img, strength=0.05)
    return img


def lobed_line(xs, base, lobes, rng, tongues=()):
    """Lower edge of the surviving render: unequal upward losses and a few hanging tongues."""
    line = base + 0.04 * np.sin(xs * 1.9 + 0.4) + 0.02 * np.sin(xs * 5.3 + 1.1)
    for centre, crest, half in lobes:
        t = np.clip(1 - np.abs(xs - centre) / half, 0, 1)
        line = np.maximum(line, base + (crest - base) * t ** 0.7)
    for centre, bottom, half in tongues:
        t = np.clip(1 - np.abs(xs - centre) / half, 0, 1)
        line = np.minimum(line, line - (line - bottom) * t ** 1.4)
    jag = np.cumsum(rng.normal(0, 0.004, xs.size))
    jag -= np.convolve(jag, np.ones(91) / 91, mode="same")
    steps = np.repeat(rng.normal(0, 0.014, xs.size // 40 + 1), 40)[:xs.size]
    return line + np.convolve(jag + steps, np.ones(9) / 9, mode="same")


def rubble(cv, rng, stone):
    """Tight uncoursed rubble: buff stones cheek-to-cheek, narrow deep joints, porous faces. Returns colour, stone
    coverage and a stone-only height field (the caller masks it under surviving render)."""
    surface, ctx = cv.surface()
    lights = [srgb(c) for c in stone["light"]]
    mid = srgb(stone["mid"])
    course = stone.get("course", (0.11, 0.19))
    length = stone.get("length", (0.18, 0.45))
    y = -rng.uniform(0, 0.06)
    while y < cv.h_m:
        h_row = rng.uniform(*course)
        x = -rng.uniform(0, 0.3)
        while x < cv.w_m:
            w = rng.uniform(*length)
            h = h_row * rng.uniform(0.9, 1.02)
            yy = y + rng.uniform(-0.01, 0.01)
            sides = int(rng.integers(7, 11))
            shear = rng.uniform(-0.15, 0.15)
            chip = rng.integers(sides) if rng.random() < 0.25 else -1
            pts = []
            for k in range(sides):
                a = 2 * math.pi * (k + rng.uniform(-0.25, 0.25)) / sides
                r = rng.uniform(0.94, 1.06) * (0.86 if k == chip else 1.0)
                py = (h / 2) * r * np.sign(math.sin(a)) * abs(math.sin(a)) ** 0.55
                pts.append((x + w / 2 + (w / 2) * r * np.sign(math.cos(a)) * abs(math.cos(a)) ** 0.55 + shear * py,
                            yy + h / 2 + py))
            tone = lights[int(rng.integers(len(lights)))] if rng.random() < 0.72 else mid
            tone = np.clip(tone * rng.uniform(0.9, 1.06), 0, 1)
            grad = cairo.RadialGradient(x + w * 0.4, yy + h * 0.62, 0.0, x + w / 2, yy + h / 2, max(w, h) * 0.7)
            grad.add_color_stop_rgb(0.0, *np.clip(tone * 1.05, 0, 1))
            grad.add_color_stop_rgb(1.0, *(tone * 0.8))
            ctx.move_to(*pts[0])
            for point in pts[1:]:
                ctx.line_to(*point)
            ctx.close_path()
            ctx.set_source(grad)
            ctx.fill()
            for _ in range(int(rng.integers(0, 3))):
                bx, by = x + rng.uniform(0.1, 0.9) * w, yy + rng.uniform(0.15, 0.85) * h
                vein = [(bx + rng.uniform(0.01, 0.06) * math.cos(t) * rng.uniform(0.4, 1.0),
                         by + rng.uniform(0.008, 0.03) * math.sin(t) * rng.uniform(0.4, 1.0))
                        for t in np.linspace(0, 2 * math.pi, 7, endpoint=False)]
                ctx.move_to(*vein[0])
                for point in vein[1:]:
                    ctx.line_to(*point)
                ctx.close_path()
                tint = srgb(["#7d6a58", "#a8987f", "#5f5a55", "#b39a7a"][int(rng.integers(4))])
                ctx.set_source_rgba(*tint, rng.uniform(0.15, 0.35))
                ctx.fill()
            x += w + rng.uniform(0.004, 0.014)
        y += h_row + rng.uniform(0.003, 0.012)
    pk0, pk1 = stone.get("packing", (0.024, 0.07))
    for _ in range(int(cv.w_m * cv.h_m * 34)):
        x, yy = rng.uniform(0, cv.w_m), rng.uniform(0, cv.h_m)
        r = rng.uniform(pk0, pk1) / 2
        sides = int(rng.integers(4, 7))
        turn = rng.uniform(0, 2 * math.pi)
        for k in range(sides):
            a = turn + 2 * math.pi * k / sides
            rr = r * rng.uniform(0.5, 1.0)
            (ctx.move_to if k == 0 else ctx.line_to)(x + rr * math.cos(a), yy + rr * math.sin(a) * 0.7)
        ctx.close_path()
        ctx.set_source_rgb(*np.clip(mid * rng.uniform(0.75, 1.0), 0, 1))
        ctx.fill()
    art = Canvas.rgba(surface)
    alpha = art[..., 3]
    m0, m1 = srgb(stone["mortar"][0]), srgb(stone["mortar"][1])
    near = blur(alpha, 3.0)
    joint = m0 + (m1 - m0) * cv.noise(0.2, 3)[..., None]
    fill = srgb(stone.get("fill", "#8c7b66"))
    wide = np.clip((0.55 - near) * 3.0, 0, 1)[..., None]
    joint = joint * (1 - 0.6 * wide) + fill * 0.6 * wide
    fine = blur(rng.normal(0.0, 1.0, (cv.H, cv.W)).astype(np.float32), 0.6)
    pores = cv.noise(0.025, 3) - 0.5
    pits = (rng.random((cv.H, cv.W)) < 0.012).astype(np.float32)
    lumps = cv.noise(0.06, 3, 0.6) - 0.5
    wear = cv.noise(0.3, 3) - 0.5
    rim = np.clip(alpha - blur(alpha, 2.0), 0, 1)
    chips = (cv.noise(0.02, 2) > 0.7).astype(np.float32) * rim
    face = art[..., :3] * (1 + (0.16 * fine + 0.3 * pores + 0.18 * lumps + 0.12 * wear)[..., None])
    face = face * (1 - 0.45 * pits[..., None]) * (1 - 0.35 * chips[..., None])
    img = np.clip(face * alpha[..., None] + joint * (1 - alpha[..., None]), 0, 1)
    relief = stone.get("relief", 0.9)
    height = blur(alpha, 3.5) * 2.2 + (pores * 0.8 + lumps * 2.2 * relief) * alpha - pits * 0.6 - chips * 0.9
    return img, alpha, height.astype(np.float32)


@painter("nagrana_drip_wall")
def paint_nagrana_drips(cv, site, faces):
    lay = site["layout"]
    rng = np.random.default_rng(4678)
    img, stone_alpha, stone_height = rubble(cv, rng, lay["stone"])

    xs = np.linspace(0, cv.w_m, cv.W)
    line = lobed_line(xs, lay["render_bottom"], lay.get("lobes", []), rng, lay.get("tongues", []))
    c0, c1 = lay.get("edge", {}).get("chips", (0.01, 0.03))
    for _ in range(int(cv.w_m * 9)):
        cx_ = rng.uniform(0, cv.w_m)
        half = rng.uniform(0.005, 0.02)
        line = np.where(np.abs(xs - cx_) < half, line + rng.uniform(c0, c1), line)
    rendered = (cv.Y >= line[None, :]).astype(np.float32)
    patches = (cv.Y < 0.24 + 0.1 * cv.noise(0.4, 3)) & (cv.noise(0.35, 3) > 0.6)
    low_render = patches.astype(np.float32) * (1 - rendered)

    rd = lay["render"]
    saved = cv.height.copy()
    render = plaster(cv, rd["cement"][0], variation=0.16, grain=0.2, pits=0.012)
    sandy = plaster(cv, "#8d7c68", variation=0.14, grain=0.14, pits=0.01)
    cv.height = saved
    render = render * (0.88 + 0.24 * cv.noise(0.9, 3)[..., None])
    deposits = smoothstep(0.6, 0.75, cv.noise(0.14, 4)) * 0.5 * (0.6 + 0.4 * cv.noise(0.5, 2))
    render = render * (1 - deposits[..., None]) + srgb(rd["deposit"]) * deposits[..., None]
    crest = smoothstep(cv.bottom + cv.h_m - 0.27, cv.bottom + cv.h_m - 0.02, cv.Y) * (0.5 + 0.5 * cv.noise(0.08, 3))
    render = render * (1 - 0.7 * crest[..., None]) + srgb("#484336") * 0.7 * crest[..., None]
    moss = smoothstep(0.66, 0.78, cv.noise(0.25, 3)) * (smoothstep(1.7, 2.15, cv.Y) + 0.4 * (1 - rendered))
    render = render * (1 - 0.6 * moss[..., None]) + srgb(rd["moss"]) * 0.6 * moss[..., None]
    img = img * (1 - low_render[..., None]) + sandy * low_render[..., None]
    img = img * (1 - rendered[..., None]) + render * rendered[..., None]
    below = (cv.Y < line[None, :]) & (cv.Y > line[None, :] - 0.05)
    depth = np.clip((line[None, :] - cv.Y) / 0.05, 0, 1)
    shadow = lay.get("edge", {}).get("shadow", 1.0)
    img[below] = img[below] * (1 - 0.65 * shadow + 0.65 * shadow * depth[below])[..., None]
    lip = (cv.Y >= line[None, :]) & (cv.Y < line[None, :] + 0.02) & (cv.noise(0.03, 2) > 0.45)
    img[lip] = np.clip(img[lip] * 1.2, 0, 1)
    # Heights: stone relief only where stone is exposed; the render is a flat sheet with sand grain and a raised edge.
    exposed = (1 - rendered) * (1 - low_render)
    grain = blur(rng.normal(0.0, 1.0, (cv.H, cv.W)).astype(np.float32), 0.5)
    cv.height += stone_height * exposed + (rendered + low_render) * (1.8 + 0.12 * grain)

    surface, ctx = cv.surface()
    colours = lay["colours"]
    zones = lay["zones"]
    d0, d1 = lay["drips"]
    top = lay["drip_top"]
    groups = int(rng.integers(*lay["pour_groups"]))
    t0, t1 = lay.get("threads", (3, 6))
    mix = lay.get("mix", 0.5)
    names = [z[2] for z in zones if z[2] != "gap"]

    def zone_at(x):
        for z0, z1, name in zones:
            if z0 <= x < z1:
                return name
        return "gap"

    def blob(cx, cy, w, h, colour, alpha):
        pts = [(cx + w / 2 * rng.uniform(0.6, 1.0) * math.cos(t), cy + h / 2 * rng.uniform(0.6, 1.0) * math.sin(t))
               for t in np.linspace(0, 2 * math.pi, 10, endpoint=False)]
        ctx.move_to(*pts[0])
        for point in pts[1:]:
            ctx.line_to(*point)
        ctx.close_path()
        ctx.set_source_rgba(*colour, alpha)
        ctx.fill()

    for _ in range(groups):
        x = rng.uniform(d0, d1)
        fade = min(1.0, (x - d0) / 0.6, (d1 - x) / 0.6)
        name = zone_at(x)
        if (name == "gap" and rng.random() < 0.85) or rng.random() > fade:
            continue
        if name == "gap" or rng.random() < mix:
            name = names[int(rng.integers(len(names)))]
        colour = np.clip(srgb(colours[name][int(rng.integers(len(colours[name])))]) * rng.uniform(0.93, 1.06), 0, 1)
        if rng.random() < 0.25:
            colour = np.clip(colour * 0.75 + 0.25, 0, 1)
        head_w, head_h = rng.uniform(0.025, 0.07), rng.uniform(0.04, 0.12)
        start = top + rng.uniform(-0.1, 0.12)
        blob(x, start - head_h * 0.35, head_w, head_h, colour, rng.uniform(0.85, 1.0))
        for _ in range(int(rng.integers(t0, t1 + 1))):
            rx = x + rng.uniform(-head_w * 0.9, head_w * 0.9)
            w = rng.uniform(0.005, 0.011) if rng.random() < 0.75 else rng.uniform(0.003, 0.006)
            end = start - head_h * 0.6 - rng.uniform(0.65, 1.15)
            edge = float(np.interp(rx, xs, line))
            onto_stone = False
            if end < edge:
                if rng.random() < 0.8:
                    end = edge + rng.uniform(-0.01, 0.03)
                else:
                    end = max(0.2, edge - rng.uniform(0.05, 0.5))
                    onto_stone = True
            ys = np.linspace(start - head_h * 0.5, end, 22)
            wob = np.cumsum(rng.normal(0, 0.0012, ys.size))
            for k in rng.choice(ys.size, 2, replace=False):
                wob[k:] += rng.uniform(-0.008, 0.008)
            ctx.move_to(rx - w / 2 + wob[0], ys[0])
            for yy, dx in zip(ys[1:], wob[1:]):
                ctx.line_to(rx - w / 2 * (0.7 + 0.3 * (yy - end) / max(1e-3, start - end)) + dx, yy)
            for yy, dx in zip(ys[::-1], wob[::-1]):
                ctx.line_to(rx + w / 2 * (0.7 + 0.3 * (yy - end) / max(1e-3, start - end)) + dx, yy)
            ctx.close_path()
            ctx.set_source_rgba(*colour, rng.uniform(0.55, 0.8) if onto_stone else rng.uniform(0.82, 1.0))
            ctx.fill()
            if rng.random() < 0.2:
                ctx.arc(rx + wob[-1], end, w * 0.7, 0, 2 * math.pi)
                ctx.fill()
    crust = lay.get("crust")
    if crust:
        # Overlapping lumps of poured paint fuse into one ragged accumulation along the pour line.
        hlo, hhi = crust["height"]
        x = d0
        while x < d1:
            name = zone_at(x)
            fade = min(1.0, (x - d0) / 0.5, (d1 - x) / 0.5)
            if (name == "gap" and rng.random() < 0.8) or rng.random() > fade:
                x += rng.uniform(0.006, 0.014)
                continue
            if name == "gap" or rng.random() < mix:
                name = names[int(rng.integers(len(names)))]
            colour = np.clip(srgb(colours[name][int(rng.integers(len(colours[name])))]) * rng.uniform(0.9, 1.06), 0, 1)
            blob(x, top - rng.uniform(0.0, hhi * 0.5), rng.uniform(0.02, 0.06), rng.uniform(hlo, hhi), colour,
                 rng.uniform(0.75, 0.95))
            x += rng.uniform(0.006, 0.014)
    for _ in range(int((d1 - d0) / 0.012 * (crust["dots"] if crust else 1.0))):
        x = rng.uniform(d0, d1)
        name = zone_at(x)
        if name == "gap" and rng.random() < 0.85:
            continue
        if name == "gap" or rng.random() < mix:
            name = names[int(rng.integers(len(names)))]
        blob(x, top + rng.uniform(-0.06, 0.1), rng.uniform(0.02, 0.06), rng.uniform(0.02, 0.05),
             srgb(colours[name][0]), rng.uniform(0.45, 0.8))
    for _ in range(10):
        sx, sy = rng.uniform(3.0, 8.5), rng.uniform(0.5, 1.6)
        blob(sx, sy, rng.uniform(0.03, 0.1), rng.uniform(0.02, 0.07), srgb(colours["cobalt"][0]), rng.uniform(0.5, 0.85))
    drips = Canvas.rgba(surface)
    skip = (cv.noise(0.008, 2) < 0.13).astype(np.float32)
    drips[..., 3] *= (1 - skip) * np.clip(0.75 + 0.35 * cv.noise(0.01, 2), 0, 1)
    drips[..., 3] *= np.clip(0.55 + 0.45 * (rendered + low_render), 0, 1)
    img, _ = apply_paint(cv, img, drips, show_through=0.35)

    img = rising_damp(cv, img, height=0.22, amp=0.08, colour="#2f3a2a", strength=0.35, salt=0.04)
    img = cracks(cv, img, count=4, reach=0.6, start=[(rng.uniform(1, 9), rng.uniform(1.3, 2.1)) for _ in range(4)])
    img = grime(cv, img, colour="#3e3a35", strength=0.04)
    return img


@painter("waroda_shah_villa_ivy_wall")
def paint_ivy_wall(cv, site, faces):
    """Cream wall under clustered ivy: overlapping vine masses with shaded cores, sunlit rims and gaps."""
    lay = site["layout"]
    rng = np.random.default_rng(1421)
    img = plaster(cv, lay["wall"], variation=0.1, grain=0.06, pits=0.004)
    img = rain_streaks(cv, img, [(0.0, cv.w_m, cv.bottom + cv.h_m)], strength=0.45, count=30, max_len=2.0)
    img = rising_damp(cv, img, height=0.6, amp=0.2, strength=0.45, salt=0.2)
    img = flaking(cv, img, np.ones((cv.H, cv.W), dtype=np.float32), "#9c968a", amount=0.03, cell=0.25)
    span0 = faces[0].span[0]
    doors = [(o["a0"] - span0, o["a1"] - span0, o["y1"]) for o in site.get("openings", [])]
    ivy = [srgb(c) for c in lay["ivy"]]
    line = lay["ivy_line"]
    count, rmin, rmax = lay.get("clusters", (70, 0.15, 0.4))

    def blocked(x, y):
        for d0, d1, dy in doors:
            if d0 - 0.04 < x < d1 + 0.04 and y < dy - rng.uniform(0.0, 0.25):
                return True
        return y < 0.05

    centres = []
    for _ in range(int(count)):
        x = rng.uniform(-0.1, cv.w_m + 0.1)
        reach = line + 0.35 * math.sin(x * 1.3) + 0.2 * math.sin(x * 3.1)
        y = cv.h_m - (cv.h_m - reach) * rng.beta(1.1, 1.8)
        centres.append((x, y, rng.uniform(rmin, rmax)))

    surface, ctx = cv.surface()
    for x, y, r in centres:
        ctx.save()
        ctx.translate(x, y)
        ctx.scale(r * 0.85, r * 0.7)
        ctx.arc(0, 0, 1, 0, 2 * math.pi)
        ctx.restore()
        ctx.set_source_rgba(*srgb(lay.get("ao", "#142114")), 0.6)
        ctx.fill()
    backing = Canvas.rgba(surface)
    backing[..., 3] = blur(backing[..., 3], 10.0) * 0.5
    img, _ = apply_paint(cv, img, backing, show_through=0.0)

    shapes = [
        [(0, -0.5), (0.22, -0.2), (0.25, 0.15), (0, 0.5), (-0.25, 0.15), (-0.22, -0.2)],
        [(0, -0.5), (0.15, -0.15), (0.45, -0.05), (0.25, 0.15), (0.3, 0.42), (0, 0.28), (-0.35, 0.4), (-0.25, 0.12),
         (-0.42, -0.08), (-0.14, -0.16)],
        [(0, -0.42), (0.3, -0.25), (0.34, 0.1), (0.12, 0.42), (-0.2, 0.36), (-0.33, 0.02), (-0.22, -0.3)],
    ]
    surface, ctx = cv.surface()
    for x, y, r in centres:
        ctx.move_to(x + rng.normal(0, r * 0.3), y + r * 0.3)
        for _ in range(int(rng.integers(4, 12))):
            ctx.rel_line_to(rng.normal(0, 0.025), -rng.uniform(0.03, 0.07))
        ctx.set_source_rgba(*srgb("#2b2a1c"), 0.8)
        ctx.set_line_width(rng.uniform(0.004, 0.008))
        ctx.stroke()
    for x, y, r in sorted(centres, key=lambda c: -c[1]):
        for _ in range(int(r * r * 5200)):
            dx, dy = rng.normal(0, r * 0.45), rng.normal(0, r * 0.38)
            lx, ly = x + dx, y + dy
            if blocked(lx, ly):
                continue
            edge = min(1.0, math.hypot(dx / (r * 0.9), dy / (r * 0.75)))
            roll = rng.random()
            base = ivy[2] if (edge > 0.6 and roll < 0.55) or roll < 0.15 else ivy[0] if roll > 0.75 else ivy[1]
            c = np.clip(base * rng.uniform(0.82, 1.12) * (0.9 + 0.2 * edge), 0, 1)
            size = rng.uniform(0.035, 0.09)
            shape = shapes[int(rng.integers(len(shapes)))]
            ctx.save()
            ctx.translate(lx, ly)
            ctx.rotate(rng.normal(0, 0.6) + (math.pi if rng.random() < 0.15 else 0.0))
            ctx.scale(size * rng.uniform(0.85, 1.15), size)
            ctx.move_to(*shape[0])
            for px_, py_ in shape[1:]:
                ctx.line_to(px_, py_)
            ctx.close_path()
            ctx.restore()
            ctx.set_source_rgba(*c, rng.uniform(0.9, 1.0))
            ctx.fill()
    leaves = Canvas.rgba(surface)
    img, alpha = apply_paint(cv, img, leaves, show_through=0.0)
    cv.height += blur(alpha, 2.0) * 2.0
    return img


def fabrics():
    """Small original laundry prints for the 62A verandah (check, block print, stripe)."""
    rng = np.random.default_rng(6202)
    size = 256
    out = {}
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32) / size
    check = np.zeros((size, size, 3), dtype=np.float32) + srgb("#ece4d2")
    for period, colour, width in ((0.25, "#b8323a", 0.05), (0.125, "#2f5d8a", 0.018), (0.25, "#e0a93a", 0.02)):
        for field in (xx, yy):
            band = (np.mod(field + period / 4, period) < width).astype(np.float32)[..., None]
            check = check * (1 - 0.65 * band) + srgb(colour) * 0.65 * band
    out["ranwar_site_fabric_check.png"] = check
    printed = np.zeros((size, size, 3), dtype=np.float32) + srgb("#8f2333")
    for cy in np.arange(1 / 16, 1, 1 / 8):
        for cx in np.arange(1 / 16, 1, 1 / 8):
            ox = (1 / 16) if int(cy * 8) % 2 else 0.0
            d = np.hypot(np.mod(xx - cx - ox + 0.5, 1.0) - 0.5, yy - cy)
            printed[d < 0.025] = srgb("#f1e2c2")
            ring = (d > 0.035) & (d < 0.045)
            printed[ring] = srgb("#e3a33a")
    border = (yy > 0.88).astype(np.float32)[..., None]
    out["ranwar_site_fabric_print.png"] = printed * (1 - border) + srgb("#20304f") * border
    stripe = np.zeros((size, size, 3), dtype=np.float32) + srgb("#3d6b4a")
    for k, colour in enumerate(("#e8dcc0", "#c94f6d", "#e8dcc0", "#d9b24a")):
        band = ((np.mod(xx, 0.5) > 0.08 + k * 0.1) & (np.mod(xx, 0.5) < 0.12 + k * 0.1)).astype(np.float32)[..., None]
        stripe = stripe * (1 - band) + srgb(colour) * band
    out["ranwar_site_fabric_stripe.png"] = stripe
    for name, rgb in out.items():
        weave = 1 + 0.06 * (np.sin(xx * size * math.pi) * np.sin(yy * size * math.pi))[..., None]
        noise = 1 + 0.05 * rng.normal(0, 1, (size, size, 1)).astype(np.float32)
        Image.fromarray((np.clip(rgb * weave * noise, 0, 1) * 255).astype(np.uint8), "RGB").save(TEX / name, optimize=True)
        print("fabric ->", name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sites", nargs="*", help="site ids to paint, or 'fabrics' for the verandah laundry prints")
    args = parser.parse_args()
    if not args.sites or "fabrics" in args.sites:
        fabrics()
    registry = registry_lib.load_registry()
    scene = registry_lib.load_scene()
    for site in registry["sites"]:
        if args.sites and site["id"] not in args.sites:
            continue
        width, height, size, faces = registry_lib.canvas_size(site, scene)
        cv = Canvas(site, width, height, size, site["canvas"]["bottom"])
        img = PAINTERS[site["id"]](cv, site, faces)
        canvas = site["canvas"]
        normal = str(canvas.get("normal", ""))
        normal_name = normal if normal.startswith(("ranwar_mural_", "ranwar_context_")) else None
        path = save(cv, img, canvas["texture"], normal_name)
        print(f"{site['id']}: {size[0]}x{size[1]} px for {width:.2f} x {height:.2f} m -> {path.name}")


if __name__ == "__main__":
    main()
