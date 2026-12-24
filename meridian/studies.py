"""Local-only reference inspection and deterministic viewing sheets for a director."""

import math
from pathlib import Path

import imageio_ffmpeg as ff
from PIL import Image, ImageDraw, ImageFont, ImageOps

from .io import checksum, publish

Image.MAX_IMAGE_PIXELS = 250_000_000

IMAGE = {".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff"}
VIDEO = {".mp4", ".webm", ".mov", ".mkv"}


def stream(path, second=None, size=None):
    """Treat user media as local containers, never a playlist, URL or executable."""
    container = "mov" if path.suffix.lower() in (".mp4", ".mov") else "matroska"
    args = ["-threads", "2", "-protocol_whitelist", "file,pipe", "-f", container]
    if second is not None:
        args += ["-ss", f"{second:.8f}"]
    out = ["-frames:v", "1"]
    if size:
        out += ["-vf", f"scale={size[0]}:{size[1]}:flags=lanczos"]
    it = ff.read_frames(str(path), input_params=args, output_params=out)
    try:
        meta = next(it)
        if second is None:
            return meta
        return Image.frombytes("RGB", tuple(size), next(it))
    except (RuntimeError, StopIteration, OSError) as exc:
        raise ValueError(f"cannot decode {path.name} near {second or 0:.3f}s") from exc
    finally:
        it.close()


def probe(path, window=None, texture=False):
    path = Path(path).resolve()
    if not path.is_file():
        raise ValueError(f"missing media {path.name}")
    ext = path.suffix.lower()
    if ext in IMAGE:
        if window:
            raise ValueError("only video references have time windows")
        with Image.open(path) as im:
            info = dict(size=list(im.size), channels=im.mode, kind="image", format=im.format)
            if texture and (im.width != 2 * im.height or im.height < 256):
                raise ValueError(f"{path.name} planet map must be equirectangular 2:1, at least 512x256")
            im.verify()
        return info
    if texture:
        raise ValueError("planet input must be a raster image")
    if ext not in VIDEO:
        raise ValueError("unsupported local image or video type")
    m = stream(path)
    dur = m.get("duration")
    rate = m.get("fps")
    if not dur or not rate or not 0 < rate < 10000 or not 0 < dur < 1e6:
        raise ValueError(f"unknown duration or frame rate for {path.name}")
    if window and not (0 <= window[0] < window[1] <= dur + 0.023):
        raise ValueError(f"window out of range for {path.name} ({dur} s)")
    return dict(
        kind="video",
        codec=m["codec"],
        size=list(m["size"]),
        fps=rate,
        duration=dur,
        channels=m["pix_fmt"].split("(")[0],
        audio=m.get("audio_codec") or None,
    )


def plate_sheet(src, path, window, count, columns, cycle):
    """Present the supplied RGB, alpha and normalized depth side by side."""
    from .plate import Plate

    plate = Plate(src)
    h = plate.header
    out = dict(file=src.name, sha256=checksum(src), **plate.describe())
    if not path:
        if window:
            raise ValueError("supply --out with a plate time window")
        return out
    path = Path(path).resolve()
    if path == src or path.suffix.lower() not in (".jpg", ".png", ".jpeg", ".webp"):
        raise ValueError("choose a separate PNG/JPEG/WebP contact sheet")
    if not 2 <= count <= 48 or not 1 <= columns <= 10:
        raise ValueError("choose 2–48 samples and 1–10 columns")
    a, b = window or (0.0, h.frames / h.fps)
    if not 0 <= a < b <= h.frames / h.fps + 1.0e-7:
        raise ValueError("plate window is out of range")
    start = max(0, math.ceil(a * h.fps - 1.0e-7))
    stop = min(h.frames, math.ceil(b * h.fps - 1.0e-7))
    if start >= stop:
        raise ValueError("no frame in plate window")
    count = min(count, stop - start)
    last = stop if cycle else stop - 1
    ids = [
        min(stop - 1, start + round((last - start) * i / (count if cycle else max(1, count - 1))))
        for i in range(count)
    ]
    columns = min(columns, count)
    scale = min(211 / h.width, 298 / h.height)
    w, v = max(1, round(h.width * scale)), max(1, round(h.height * scale))
    names = ["RGB", "ALPHA"] + (["DEPTH"] if h.depth else [])
    cell = (w + 4) * len(names) + 14
    page = Image.new("RGB", (columns * cell + 16, math.ceil(count / columns) * (v + 54) + 16), "#101319")
    draw = ImageDraw.Draw(page)
    font = ImageFont.load_default(size=13)
    for slot, idx in enumerate(ids):
        x = 16 + slot % columns * cell
        y = 14 + slot // columns * (v + 54)
        rgba, z = plate.frame(idx)
        image = Image.fromarray(rgba).resize((w, v), Image.Resampling.LANCZOS)
        background = Image.new("RGB", (w, v), "#212a31")
        background.paste(image, mask=image.getchannel("A"))
        layers = [background, image.getchannel("A")]
        if z is not None:
            layers.append(
                Image.fromarray(z if z.dtype.itemsize == 1 else (z >> 8).astype("uint8")).resize(
                    (w, v), Image.Resampling.BILINEAR
                )
            )
        draw.text((x, y), f"{idx:06d}   {idx / h.fps:.3f} s", font=font, fill="#e2e9ef")
        for name, layer in zip(names, layers):
            page.paste(layer, (x, y + 21))
            draw.text((x, y + v + 25), name, font=font, fill="#92c5d5")
            x += w + 4
    with publish(path) as tmp:
        page.save(tmp, quality=95, subsampling=0)
    return dict(sheet=path, sample_frames=ids, **out)


def study(file, path=None, window=None, count=8, columns=4, cycle=False):
    """Show evenly spaced time samples. No claim of equally spaced camera angles."""
    src = Path(file).resolve()
    if src.suffix.lower() == ".mplate":
        return plate_sheet(src, path, window, count, columns, cycle)
    if src.suffix.lower() in (".glb", ".mprop"):
        from .forge import load_mesh

        if window or path:
            raise ValueError(
                "study a mesh without --window or --out for bounds. Use frame for a lit preview."
            )
        model = load_mesh(src)
        info = model.describe()
        if src.suffix.lower() == ".glb" and model.skin is None:
            from .glb_aging import slot_report

            info["aging_slots"] = slot_report(model)
        return dict(file=src.name, sha256=checksum(src), **info)
    info = probe(src, window)
    out = dict(file=src.name, sha256=checksum(src), **info)
    if not path:
        return out
    path = Path(path).resolve()
    if path == src or path.suffix.lower() not in (".png", ".jpg", ".jpeg", ".webp"):
        raise ValueError("choose a separate PNG/JPEG/WebP contact sheet")
    if info["kind"] == "image":
        with Image.open(src) as im:
            im.draft("RGB", (2048, 2048))
            im.thumbnail((2048, 2048), Image.Resampling.LANCZOS)
            sheet = ImageOps.exif_transpose(im).convert("RGB")
    else:
        if not (2 <= count <= 48 and 1 <= columns <= 10):
            raise ValueError("choose 2–48 samples and 1–10 columns")
        start, end = window or (0, info["duration"])
        if end - start < 1 / info["fps"]:
            raise ValueError("reference window is shorter than one frame")
        columns = min(columns, count)
        width, height = info["size"]
        scale = min(412 / width, 388 / height)
        w, h = max(2, 2 * round(width * scale / 2)), max(2, 2 * round(height * scale / 2))
        end = min(end, info["duration"])
        last = end if cycle else max(start, end - 1 / info["fps"])
        times = [start + (last - start) * i / (count if cycle else count - 1) for i in range(count)]
        sheet = Image.new(
            "RGB", (24 + columns * (w + 8), 28 + math.ceil(count / columns) * (h + 31)), "#0e1219"
        )
        draw = ImageDraw.Draw(sheet)
        font = ImageFont.load_default(size=14)
        for i, t in enumerate(times):
            # Seek to a nominal frame boundary inside the window. VFR media is sampled by time.
            t = max(start, math.floor(t * info["fps"] + 0.5) / info["fps"])
            t = min(t, max(start, end - 1 / info["fps"]))
            times[i] = round(t, 6)
            frame = stream(src, t, (w, h))
            x = 16 + (w + 8) * (i % columns)
            y = 16 + (h + 31) * (i // columns)
            sheet.paste(frame, (x, y))
            draw.text((x + 1, y + h + 4), f"{i + 1:02}     {t:07.3f} s", fill="#bbd5dd", font=font)
        out["sample_seconds"] = times
    with publish(path) as tmp:
        sheet.save(tmp, quality=95, subsampling=0)
    return dict(sheet=path, **out)
