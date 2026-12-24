"""Source textures, metric noise and a font atlas built from Pillow's bundled typeface."""

import moderngl as gl
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import gaussian_filter

from .io import digest, intact, intermediate, local, revision


def type_atlas():
    w, h = 80, 104
    img = Image.new("L", (16 * w, 8 * h))
    dr = ImageDraw.Draw(img)
    font = ImageFont.load_default(size=96)
    for k in range(33, 127):
        char = chr(k)
        x0, y0, x1, y1 = font.getbbox(char, stroke_width=1)
        dr.text(
            ((k % 16 + 0.5) * w - (x0 + x1) * 0.5, (k // 16 + 0.5) * h - (y0 + y1) * 0.5),
            char,
            font=font,
            fill=255,
            stroke_width=1,
        )
    return img.transpose(Image.Transpose.FLIP_TOP_BOTTOM)


def texture(ctx, size, channels, data, repeat=True):
    t = ctx.texture(size, channels, data, alignment=1)
    t.build_mipmaps()
    t.filter = (gl.LINEAR_MIPMAP_LINEAR, gl.LINEAR)
    t.repeat_x = t.repeat_y = repeat
    t.anisotropy = min(4.0, ctx.max_anisotropy)
    return t


def noise(seed, size=768):
    # Tileable ridged creases. The slope pair doubles as a material bump field.
    rng = np.random.default_rng(seed)
    n = rng.normal(size=(size, size)).astype("f")
    total = np.zeros_like(n)
    folds = np.zeros_like(n)
    for i, scale in enumerate([0.56, 1.22, 2.7, 5.3, 11.3, 23.72, 48.0]):
        blurred = gaussian_filter(n, scale, mode="wrap")
        blurred -= blurred.mean()
        blurred /= blurred.std()
        total += blurred * (1.11**i)
        if i >= 2:
            folds += np.abs(blurred) * 1.61**i

    def norm(a, sigma):
        return (a - a.mean()) * (sigma / max(1e-8, a.std())) + 0.5

    def dx(a, axis):
        return np.roll(a, 1, axis) - np.roll(a, -1, axis)

    res = np.stack(
        [norm(total, 0.191), norm(dx(folds, 1), 0.177), norm(dx(folds, 0), 0.177), norm(folds, 0.213)],
        axis=2,
    )
    return (np.clip(res, 0.0, 1.0) * 255.0).astype("uint8")


def planet_map(project, ctx, name, mode, resolution):
    rec = project.textures[name]
    key = digest(rec["sha256"], mode, resolution, revision("textures.py"))
    path = project.cache / "textures" / (key + ".npy")
    if not intact(path):
        with Image.open(local(project.root, rec["file"])) as img:
            width = min(img.width, resolution)
            size = (width, width // 2)
            img.draft(mode, size)
            data = np.array(img.convert(mode).resize(size, Image.Resampling.LANCZOS, reducing_gap=3))
        with intermediate(path) as tmp:
            np.save(tmp, data)
    else:
        data = np.load(path, mmap_mode="r", allow_pickle=False)
    t = texture(ctx, data.shape[1::-1], len(mode), data)
    t.repeat_y = False
    return t


def wear_field(seed, size=1024):
    """Seamless scalar corrosion, scoring and two signed surface slopes.

    Generate at physical scales once per seed. A scratch is a tapered tool
    trajectory with a small wander, including clusters of parallel cuts.
    Wrapping occurs at splat time, so no strokes end at a tile boundary.
    """
    rng = np.random.default_rng([seed, 0x57454152])

    def standardized(v):
        return (v - v.mean()) / max(v.std(), 1e-8)

    grain = rng.standard_normal((size, size), dtype=np.float32)
    structure = np.zeros_like(grain)
    for radius, gain in ((0.6, 0.58), (1.3, 0.78), (2.9, 0.93), (6.7, 1.06), (14, 1.18), (34, 1.33)):
        structure += standardized(gaussian_filter(grain, radius, mode="wrap")) * gain
    field = standardized(structure)
    cuts = np.zeros_like(grain)
    for _ in range(round(560 * (size / 1024) ** 2)):
        x, y = rng.uniform(0, size, 2)
        direction = rng.uniform(0, np.pi)
        dx, dy = np.cos(direction), np.sin(direction)
        length = np.clip(rng.lognormal(3.2, 0.92), 4, 346)
        t = np.linspace(0, 1, int(length * 2.1))
        curve = 4 * t * (1 - t) * length * rng.normal(0, 0.043)
        for offset in range(1 + rng.binomial(4, 0.18)):
            transverse = curve + offset * rng.uniform(1, 4) + rng.normal(0, 0.102, len(t))
            u = x + t * length * dx + transverse * dy
            v = y + t * length * dy - transverse * dx
            pressure = rng.uniform(0.33, 1.34) * np.sin(t * np.pi) ** 0.41
            np.maximum.at(cuts, (v.astype(int) % size, u.astype(int) % size), pressure)
    specks = np.maximum(0, grain - 2.32)
    pits = np.clip(gaussian_filter(specks, 0.81, mode="wrap") * 7.0 - 0.18, 0, 1)
    score = np.maximum(gaussian_filter(cuts, 0.45, mode="wrap"), pits * 0.8)
    # Rounded grit and small recessed pits. Slopes are averaged by hardware mips.
    elevation = 0.54 * field + 0.42 * gaussian_filter(grain, 0.65, mode="wrap") - 1.6 * score
    slopes = [np.roll(elevation, 1, i) - np.roll(elevation, -1, i) for i in (1, 0)]
    layers = [field * 0.181 + 0.5, score, *(0.5 + 0.163 * standardized(g) for g in slopes)]
    return (np.clip(np.stack(layers, axis=-1), 0, 1) * 255).astype(np.uint8)


def wear_map(project, ctx):
    key = digest("wear", project.scene.seed, revision("textures.py"))
    path = project.cache / "textures" / (key + ".npy")
    if intact(path):
        field = np.load(path, allow_pickle=False)
    else:
        field = wear_field(project.scene.seed)
        with intermediate(path) as tmp:
            np.save(tmp, field)
    return texture(ctx, field.shape[1::-1], 4, field)


def fabric_map(project, key, size):
    """Local RGB print, viewed from the front with its upper left corner at UV zero."""
    ref, color = key
    with Image.open(local(project.root, project.refs[ref]["file"])) as image:
        src = image.convert("RGBA")
        ground = Image.new("RGB", src.size, "#" + color.lstrip("#"))
        ground.paste(src, mask=src.getchannel("A"))
        return np.asarray(ground.resize((size, size), Image.Resampling.LANCZOS, reducing_gap=3))


def resources(project, ctx, resolution):
    out = {}
    from .glb import gpu_layers

    out.update(gpu_layers(ctx, project.materials, resolution))
    if project.fabric_prints:
        side = min(resolution, 1536)
        arrays = np.stack([fabric_map(project, key, side) for key in project.fabric_prints])
        cloth = ctx.texture_array((side, side, len(arrays)), 3, arrays, alignment=1)
        cloth.build_mipmaps()
        cloth.filter = (gl.LINEAR_MIPMAP_LINEAR, gl.LINEAR)
        cloth.repeat_x = cloth.repeat_y = False
        cloth.anisotropy = min(8.0, ctx.max_anisotropy)
        out["fabricPrints"] = cloth
    from .placards import atlas

    labels = atlas()
    out["labels"] = texture(ctx, labels.size, 3, labels.tobytes(), False)
    a = type_atlas()
    out["typeMap"] = texture(ctx, a.size, 1, a.tobytes(), False)
    noise_path = project.cache / "textures" / (digest(project.scene.seed, revision("textures.py")) + ".npy")
    if intact(noise_path):
        n = np.load(noise_path, allow_pickle=False)
    else:
        n = noise(project.scene.seed)
        with intermediate(noise_path) as tmp:
            np.save(tmp, n)
    out["randomMap"] = texture(ctx, n.shape[1::-1], 4, n)
    planet = project.scene.environment.planet
    if planet:
        out["continents"] = planet_map(project, ctx, planet.ground, "RGB", resolution)
        out["weather"] = planet_map(project, ctx, planet.clouds, "L", resolution)
    return out
