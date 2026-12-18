"""Make a self-contained rigid glTF test prop. No third-party model is required."""

import argparse
import io
import json
import struct
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from meridian.geo import X, Y, Z
from meridian.io import publish


def cover():
    image = Image.new("RGB", (1536, 1536), "#d9d4c3")
    d = ImageDraw.Draw(image)
    ink = "#172421"
    vermilion = "#ca451e"
    cream = "#ede4ce"

    def typeset(x, y, text, size, color=ink, bold=0):
        d.text(
            (x, y),
            text,
            fill=color,
            font=ImageFont.load_default(size=size),
            stroke_width=bold,
            stroke_fill=color,
        )

    d.rectangle((0, 0, 1247, 1247), fill=cream)
    d.rectangle((0, 0, 1247, 95), fill=ink)
    typeset(56, 24, "M E R I D I A N     /     M A G N E T I C   M E D I A", 32, cream)
    typeset(1072, 24, "1979", 33, cream)
    typeset(45, 133, "M 26", 189, ink, 4)
    typeset(801, 155, "STUDIO MASTER", 42, ink, 1)
    typeset(801, 213, "38  /  19   cm per s", 38, ink)
    typeset(801, 266, "1/4 IN    18 CM    LP", 34, ink)
    d.rectangle((0, 359, 1247, 1037), fill="#be391e")
    # A two-colour offset print. The open counter space is intentional.
    for i in range(10):
        x = 392 + 52 * i
        color = ink if i < 5 else cream
        d.ellipse((x - 300, 401, x + 300, 1001), outline=color, width=14)
    d.rectangle((0, 680, 1247, 712), fill=vermilion)
    typeset(56, 1082, "LOW NOISE", 47, ink, 1)
    typeset(56, 1149, "HIGH OUTPUT    /    OXIDE   1800 FT", 26, ink)
    for k in range(54):
        x = 723 + 8 * k
        d.line((x, 1106, x, 1099 - (k % 7) * 7), fill=ink, width=4)
    for k in range(3):
        d.line((720, 1130 + 31 * k, 1160, 1130 + 31 * k), fill=ink, width=3)
    d.rectangle((13, 1280, 1221, 1405), fill=cream)
    d.rectangle((13, 1280, 213, 1405), fill=vermilion)
    typeset(33, 1307, "M 26", 62, cream, 2)
    typeset(247, 1317, "MASTER   TAPE", 43, ink, 1)
    d.line((691, 1361, 1175, 1361), fill=ink, width=2)
    d.rectangle((1282, 43, 1463, 1197), fill="#2d302a")
    for j in range(48):
        d.line((1312, 61 + 23 * j, 1435, 61 + 23 * j), fill=cream, width=3)
    rng = np.random.default_rng(1284)
    colors = np.asarray(image).astype("f")
    noise = rng.normal(0, 4.6, (1536, 1536, 1)).astype("f")
    data = np.clip(colors + noise, 0, 255).astype("u1")
    b = io.BytesIO()
    Image.fromarray(data).save(b, format="JPEG", quality=95, subsampling=0)
    return b.getvalue()


def padded(b, pad=b"\0"):
    return b + pad * (-len(b) % 4)


def carton():
    vertices = []
    indices = []

    def side(p, u, v, rect):
        a, b, c, d = rect
        norm = np.cross(u, v)
        norm /= np.linalg.norm(norm)
        first = len(vertices)
        for i, j in [(0, 0), (1, 0), (1, 1), (0, 1)]:
            pos = p + (i - 0.5) * u + (j - 0.5) * v
            uv = [(a + (c - a) * i) / 1536, (d + (b - d) * j) / 1536]
            vertices.append([*pos, *norm, *uv])
        indices.extend([first, first + 1, first + 2, first, first + 2, first + 3])

    w, h, t = 0.186, 0.194, 0.0216

    def box(w, h, t, y, printing=False):
        origin = y * Y
        neutral = (111, 1452, 1190, 1519)
        top = (5, 5, 1242, 1242) if printing else neutral
        rim = (17, 1286, 1219, 1400) if printing else neutral
        side(origin + Y * t * 0.5, X * w, -Z * h, top)
        side(origin - Y * t * 0.5, X * w, Z * h, neutral)
        for s in (-1, 1):
            side(origin + s * Z * h * 0.5, s * X * w, Y * t, rim)
            side(origin + s * X * w * 0.5, -s * Z * h, Y * t, rim)

    box(w - 0.0013, h - 0.0013, t - 0.0007, 0)
    box(w, h, 0.0043, -(t - 0.0043) * 0.5)
    box(w, h, 0.0151, (t - 0.0151) * 0.5, True)
    geom = np.array(vertices, "<f4").tobytes()
    faces = np.array(indices, "<u2").tobytes()
    picture = cover()
    buffer = padded(geom) + padded(faces) + padded(picture)
    meta = dict(
        asset=dict(version="2.0", generator="Meridian prop fixture"),
        scene=0,
        scenes=[dict(nodes=[0])],
        nodes=[dict(name="M26", mesh=0)],
        meshes=[
            dict(
                primitives=[
                    dict(attributes={"POSITION": 0, "NORMAL": 1, "TEXCOORD_0": 2}, material=0, indices=3)
                ]
            )
        ],
        materials=[
            dict(
                name="Printed board",
                pbrMetallicRoughness=dict(
                    baseColorTexture=dict(index=0), metallicFactor=0.045, roughnessFactor=0.55
                ),
            )
        ],
        textures=[dict(source=0, sampler=0)],
        samplers=[dict(wrapS=33071, wrapT=33071)],
        images=[dict(bufferView=2, mimeType="image/jpeg")],
        accessors=[
            dict(
                bufferView=0,
                byteOffset=0,
                componentType=5126,
                count=len(vertices),
                type="VEC3",
                min=[-w / 2, -t / 2, -h / 2],
                max=[w / 2, t / 2, h / 2],
            ),
            dict(bufferView=0, byteOffset=12, componentType=5126, count=len(vertices), type="VEC3"),
            dict(bufferView=0, byteOffset=24, componentType=5126, count=len(vertices), type="VEC2"),
            dict(bufferView=1, componentType=5123, count=len(indices), type="SCALAR"),
        ],
        bufferViews=[
            dict(buffer=0, byteLength=len(geom), byteStride=32, target=34962),
            dict(buffer=0, byteLength=len(faces), byteOffset=len(padded(geom)), target=34963),
            dict(buffer=0, byteLength=len(picture), byteOffset=len(padded(geom)) + len(padded(faces))),
        ],
        buffers=[dict(byteLength=len(buffer))],
    )
    data = padded(json.dumps(meta, sort_keys=True, separators=(",", ":")).encode(), b" ")
    head = struct.pack("<4sIIII", b"glTF", 2, 28 + len(data) + len(buffer), len(data), 0x4E4F534A)
    return head + data + struct.pack("<II", len(buffer), 0x004E4942) + buffer


if __name__ == "__main__":
    args = argparse.ArgumentParser()
    args.add_argument("file", type=Path)
    dst = args.parse_args().file
    if dst.suffix != ".glb":
        args.error("choose a .glb")
    with publish(dst) as temp:
        temp.write_bytes(carton())
