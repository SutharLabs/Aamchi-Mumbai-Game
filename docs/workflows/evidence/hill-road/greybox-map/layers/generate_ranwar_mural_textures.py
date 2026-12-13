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


@painter("chapel_62a_bap_sunburst")
def paint_chapel_62a(cv, site, faces):
    import mural_figures as F

    lay = site["layout"]
    corner = lay["corner"]
    wall = plaster(cv, lay["house_colour"], variation=0.045, grain=0.03)
    surface, ctx = cv.surface()

    # Plinth across the whole frontage.
    ctx.set_source_rgb(*srgb("#403d39"))
    ctx.rectangle(0, 0, cv.w_m, 0.24)
    ctx.fill()

    # Ray ground from the Chapel Road return, round the corner, to the downpipe.
    cx, cy = lay["ray_center"]
    paint_rays(ctx, (cx, cy), lay["ray_count"], lay["ray_colours"], math.radians(4.0),
               lay["rays_from"], lay["rays_to"], 0.24, cv.h_m + cv.bottom, seed=62)
    # Painted hood moulds over the upper windows.
    for index, (ax, spring) in enumerate(lay["upper_arches"]):
        colour = "#e8893c" if lay["rays_from"] <= ax <= lay["rays_to"] else "#d9b043"
        arch_hood(ctx, ax, spring, 0.46, colour, width=0.16)
    # Exposed concrete blocks in the porch under the balcony.
    bx0, bx1, by0, by1 = lay["block_wall"]
    block_wall(ctx, bx0, bx1, max(by0, 0.24), by1)
    ground = Canvas.rgba(surface)

    # Original standing figure, arms folded, on its own layer for the enamel posterize.
    surface, ctx = cv.surface()
    fig = lay["figure"]
    hx, hy = fig["head"]
    scale = fig["head_height"] / 1.2
    p = F.Painter(ctx, (hx, hy), scale, np.random.default_rng(621))
    p.enter()
    spec = F.FaceSpec(skin="#b67a55", hair="#121010", turn=-0.22, jaw=0.75, stubble=0.55, brow=0.15,
                      smile=0.02, gaze=(-0.35, 0.05), shadow_tint="#4a2a28", hair_style="swept")
    F.paint_folded_arms_figure(p, spec, jacket=fig["jacket"], tee="#2b2d31", length=hy / scale + 0.2)
    F.paint_hero_face(p, spec)
    p.leave()
    figure = posterize(Canvas.rgba(surface), levels=9, keep=0.6)
    alpha = figure[..., 3:4]
    art = ground.copy()
    art[..., :3] = ground[..., :3] * (1 - alpha) + figure[..., :3] * alpha
    art[..., 3:4] = ground[..., 3:4] + alpha * (1 - ground[..., 3:4])
    img, paint = apply_paint(cv, wall, art, show_through=0.12, edge_noise=0.25)

    # Split-face cladding on the lower storey reads through the mural paint.
    relief = cladding_relief(cv, lay["rays_from"] - 0.2, lay["rays_to"] + 0.2, 0.24, lay["cladding_below"])
    img = np.clip(img * (1.0 + 0.10 * relief[..., None]), 0, 1)
    s0, s1 = lay["string_course"]
    band = ((cv.Y >= s0) & (cv.Y <= s1)).astype(np.float32)
    under = np.exp(-((cv.Y - s0 + 0.03) / 0.025) ** 2)
    img = img * (1 + 0.10 * band[..., None]) * (1 - 0.28 * under[..., None])
    cv.height += band * 1.5

    # Light weathering: the 2024-25 paint is fresh; the plain house paint is older.
    old = ((cv.A < lay["rays_from"]) | (cv.A > lay["rays_to"])).astype(np.float32)
    img = flaking(cv, img, old * 0.9, "#d9d2c1", amount=0.008, cell=0.12)
    sills = [(corner + o["a0"], corner + o["a1"], o["y0"] - 0.06) for o in site["openings"]
             if o.get("face") == 1 and o["kind"] == "window"]
    sills += [(o["a0"], o["a1"], o["y0"] - 0.06) for o in site["openings"] if o.get("face") == 0 and o["kind"] == "window"]
    img = rain_streaks(cv, img, sills, strength=0.22, count=26, max_len=1.3, width=(0.02, 0.07))
    img = rain_streaks(cv, img, [(0.0, lay["rays_from"], 6.15), (lay["rays_to"], cv.w_m, 6.15)],
                       strength=0.28, count=24, max_len=2.4)
    img = rising_damp(cv, img, height=0.42, amp=0.12, strength=0.3, salt=0.12)
    img = splash(cv, img, height=0.36, strength=0.55)
    img = grime(cv, img, strength=0.06)
    img = cracks(cv, img, count=5, reach=0.9)
    return img


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sites", nargs="*")
    args = parser.parse_args()
    registry = registry_lib.load_registry()
    scene = registry_lib.load_scene()
    for site in registry["sites"]:
        if args.sites and site["id"] not in args.sites:
            continue
        width, height, size, faces = registry_lib.canvas_size(site, scene)
        cv = Canvas(site, width, height, size, site["canvas"]["bottom"])
        img = PAINTERS[site["id"]](cv, site, faces)
        canvas = site["canvas"]
        normal_name = canvas.get("normal") if str(canvas.get("normal", "")).startswith("ranwar_mural_") else None
        path = save(cv, img, canvas["texture"], normal_name)
        print(f"{site['id']}: {size[0]}x{size[1]} px for {width:.2f} x {height:.2f} m -> {path.name}")


if __name__ == "__main__":
    main()
