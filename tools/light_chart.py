"""A metric test object, fixed path and three illuminations. No downloads or GL context."""

import hashlib
import struct
from math import pi

import numpy as np

from meridian import geo
from meridian.io import digest, dumps, publish, write_json, write_yaml
from meridian.project import Project

# All base colors are **linear** glTF factors. Only roughness differs between spheres.
SURFACES = {
    "sweep": (0.105, 0.0, 0.76),
    "black": (0.025, 0.0, 1.0),
    "gray": (0.18, 0.0, 1.0),
    "white": (0.8, 0.0, 1.0),
    "stand": (0.042, 0.48, 0.4),
    "satin": (0.68, 1.0, 0.59),
    "polish": (0.68, 1.0, 0.16),
}
RADIUS = 0.225
BALLS = {"satin": (-0.48, 0.33, 0.0), "polish": (0.48, 0.33, 0.0)}
BANDS = {"black": 0.18, "gray": 0.33, "white": 0.48}
FRAMES = 25
SEED = 7012

LIGHTS = {
    "sun": dict(sun_rgb=[1.54, 1.54, 1.54]),
    "soft": dict(
        panels=[dict(pos=[-0.64, 1.28, 1.33], size=[1.56, 1.1], aim=[0, 0.32, 0], radiance=[6.4, 6.4, 6.4])]
    ),
    "edge": dict(
        panels=[
            dict(pos=[1.02, 0.89, -0.43], size=[0.35, 1.24], aim=[0, 0.33, 0], radiance=[15.0, 7.6, 3.9]),
            dict(pos=[-0.63, 1.09, 1.05], size=[1.3, 0.53], aim=[0, 0.31, 0], radiance=[2.5, 3.2, 4.3]),
        ]
    ),
}


def draw():
    sweep, black, gray, white, stand, satin, polish = range(len(SURFACES))
    angle = np.linspace(0, pi / 2, 32)
    y = np.r_[np.zeros(53), 0.37 * (1 - np.cos(angle)), np.linspace(0.42, 2.4, 26)]
    z = np.r_[np.linspace(1.6, -0.52, 53), -0.56 - 0.37 * np.sin(angle), np.full(26, -0.93)]
    x = np.linspace(-2.4, 2.4, 98)
    geo.grid(geo.coord(x, y[:, None], z[:, None]), sweep)
    for position, material in zip(BALLS.values(), (satin, polish), strict=True):
        geo.ball(position, RADIUS, material, n=112)
        at = np.array([position[0], 0, 0])
        geo.lathe(
            at,
            [
                (0, 0),
                (0.166, 0),
                (0.173, 0.006),
                (0.173, 0.021),
                (0.168, 0.026),
                (0.138, 0.026),
                (0.133, 0.031),
                (0.13, 0.103),
                (0.126, 0.112),
                (0.105, 0.124),
                (0.090, 0.124),
                (0.084, 0.112),
                (0, 0.100),
            ],
            stand,
            sides=80,
            hard=True,
        )
        geo.ring(at + geo.Y * 0.018, 0.173, 0.0014, satin, n=80)
    geo.box((0, 0.331, -0.022), (0.374, 0.482, 0.04), stand)
    geo.box((0, 0.046, -0.032), (0.027, 0.092, 0.019), stand)
    geo.box((0, 0.006, -0.013), (0.29, 0.012, 0.124), stand)
    for h, material in zip(BANDS.values(), (black, gray, white), strict=True):
        geo.box((0, h, -0.00095), (0.33, 0.145, 0.0019), material, step=0.018)
        for side in (-1, 1):
            geo.box((side * 0.177, h, -0.0017), (0.012, 0.002, 0.001), white)
    for i in range(-9, 10):
        geo.box((i * 0.017, 0.561, -0.0017), (0.0015, 0.008 if i % 3 == 0 else 0.004, 0.001), white)


def chart_glb():
    vertices, faces = geo.build(draw, SEED)
    mats = vertices[faces, 11].astype(int)
    if not np.all(mats == mats[:, :1]):
        raise ValueError("chart triangle crosses a material boundary")
    binary = bytearray()
    accessors, views, primitives, materials = [], [], [], []

    def store(values, components, **kwargs):
        flat = np.asarray(values, dtype="<f4" if components == "VEC3" else "<u4").tobytes()
        index = len(views)
        views.append(dict(buffer=0, byteLength=len(flat), byteOffset=len(binary)))
        binary.extend(flat)
        accessors.append(
            dict(
                bufferView=index,
                componentType=5126 if components == "VEC3" else 5125,
                type=components,
                count=len(values),
                **kwargs,
            )
        )
        return index

    for idx, (name, (factor, metal, rough)) in enumerate(SURFACES.items()):
        used, order = np.unique(faces[mats[:, 0] == idx].ravel(), return_inverse=True)
        xyz = vertices[used, :3]
        pos = store(xyz, "VEC3", min=xyz.min(0), max=xyz.max(0))
        normal = store(vertices[used, 3:6], "VEC3")
        primitives.append(
            dict(
                attributes=dict(POSITION=pos, NORMAL=normal),
                material=idx,
                indices=store(order.ravel(), "SCALAR"),
            )
        )
        materials.append(
            dict(
                name=name,
                pbrMetallicRoughness=dict(
                    baseColorFactor=[factor] * 3 + [1.0], metallicFactor=metal, roughnessFactor=rough
                ),
            )
        )
    doc = dict(
        asset=dict(version="2.0", generator="Meridian light chart"),
        scene=0,
        scenes=[dict(nodes=[0])],
        nodes=[dict(name="Chart", mesh=0)],
        meshes=[dict(primitives=primitives)],
        materials=materials,
        accessors=accessors,
        bufferViews=views,
        buffers=[dict(byteLength=len(binary))],
    )
    data = dumps(doc).encode()
    data += b" " * (-len(data) % 4)
    head = struct.pack("<4sIIII", b"glTF", 2, 28 + len(data) + len(binary), len(data), 0x4E4F534A)
    return head + data + struct.pack("<II", len(binary), 0x004E4942) + binary


def scene(light, source):
    env = dict(
        sun=[-0.42, 0.63, 0.65],
        sun_rgb=[0.0] * 3,
        ambient=[0.009] * 3,
        fill=[0.041] * 3,
        sky="101010",
        exposure=0,
        grain=0,
        bloom=0,
    )
    env.update(LIGHTS[light])
    path = [
        dict(t=t, eye=[x, 0.546, 2.18], aim=[0, 0.316, 0], fov=24.0) for x, t in ((-0.32, 0), (0.32, 1))
    ]
    return dict(
        version=1,
        id="chart-" + light,
        title="Light study / " + light,
        seed=SEED,
        fps=24,
        environment=env,
        objects=[
            dict(
                id="chart",
                asset="library.glb@1",
                params=dict(source=source, origin="authored"),
                refs=[source],
            )
        ],
        shots=[
            dict(
                id="pass",
                frames=FRAMES,
                note="Move across two finishes and the neutral patches.",
                camera=dict(keys=path),
            )
        ],
    )


def prepare(root):
    """Emit three independently runnable projects and verify *evaluated* cameras."""
    data = chart_glb()
    key = hashlib.sha256(data).hexdigest()
    source = "r" + key[:12]
    studies = {
        source: dict(
            credit="Meridian light study, generated in tools/light_chart.py",
            rights="own",
            origin="authored",
            role="mesh",
            sha256=key,
            use="Compare neutral targets and polished and satin metal on one camera move.",
        )
    }
    projects = {}
    paths = {}
    for name in LIGHTS:
        folder = root / name
        with publish(folder / "assets/references" / (source + ".glb")) as tmp:
            tmp.write_bytes(data)
        write_yaml(
            folder / "references.yaml",
            dict(
                version=1,
                references=[
                    dict(
                        id=source,
                        kind="other",
                        title="Metal and gray chart",
                        file="assets/references/" + source + ".glb",
                    )
                ],
            ),
        )
        write_json(folder / "studio/studies.json", studies)
        write_yaml(folder / "studio/scene.yaml", scene(name, source))
        project = Project(folder, cache=root / "cache")
        projects[name] = project
        paths[name] = digest([vars(project.rig.camera(i)) for i in range(FRAMES)])
    if len(set(paths.values())) != 1:
        raise ValueError("illumination changed the camera path")
    report = dict(
        mesh_sha256=key,
        camera_sha256=paths,
        frames=FRAMES,
        projects={name: p.identity for name, p in projects.items()},
        linear_base_metal_rough=SURFACES,
        lights=LIGHTS,
    )
    write_json(root / "chart.json", report)
    return projects, report
