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


def resources(project, ctx, resolution):
    out = {}
    from .glb import gpu_layers

    out.update(gpu_layers(ctx, project.materials, resolution))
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
