"""A small two-joint GLB built in memory. All expected transforms are analytic."""

import json
import os
import struct
import tempfile
import unittest
from pathlib import Path

import numpy as np
from test_plate import make_scene

from meridian.deformation import Deformed
from meridian.glb import TRANSFORM, Model, chunks
from meridian.glb_prep import prepare
from meridian.io import write_yaml
from meridian.project import Project
from meridian.proxy import Raster, correspondences
from meridian.quality import spatial
from meridian.render import Profile, Renderer
from meridian.skin import ActorSpec, Player


def create_model(path, edit=None):
    doc = dict(
        asset={"version": "2.0"},
        scene=0,
        scenes=[dict(nodes=[0, 2])],
        nodes=[
            dict(name="Base", children=[1]),
            dict(name="Tip", translation=[0.125, 0, 0]),
            dict(name="Shell", mesh=0, skin=0),
        ],
        bufferViews=[],
        accessors=[],
    )
    binary = bytearray()

    def add(values, kind="VEC3", ctype=5126, normalized=False):
        dtype = {5126: "<f4", 5123: "<u2", 5121: "u1"}[ctype]
        a = np.array(values, dtype=dtype)
        binary.extend(bytes((-len(binary)) % 4))
        meta = dict(bufferView=len(doc["bufferViews"]), componentType=ctype, type=kind, count=len(a))
        if kind in ("VEC3", "SCALAR"):
            b = a.reshape(len(a), -1)
            meta.update(min=b.min(0).tolist(), max=b.max(0).tolist())
        if normalized:
            meta["normalized"] = True
        doc["bufferViews"].append(dict(buffer=0, byteOffset=len(binary), byteLength=a.nbytes))
        doc["accessors"].append(meta)
        binary.extend(a.tobytes())
        return len(doc["accessors"]) - 1

    xyz = [[-0.58, -0.12, 0], [0.5, -0.12, 0], [0.5, 0.12, 0], [-0.58, 0.12, 0]]
    attr = dict(
        POSITION=add(xyz),
        NORMAL=add([[0.0, 0.0, 1.0]] * 4),
        JOINTS_0=add([[i, 0, 0, 0] for i in [0, 1, 1, 0]], "VEC4", 5121),
        WEIGHTS_0=add([[255, 0, 0, 0]] * 4, "VEC4", 5121, True),
    )
    prim = dict(attributes=attr, indices=add([0, 1, 2, 0, 2, 3], "SCALAR", 5123), material=0)
    doc["meshes"] = [dict(primitives=[prim])]
    doc["materials"] = [
        dict(
            emissiveFactor=[0.84, 0.01, 0.006],
            pbrMetallicRoughness=dict(metallicFactor=0.0, roughnessFactor=0.7),
        )
    ]
    inv = np.array([np.eye(4), np.eye(4)])
    inv[1, 0, 3] = -0.125
    doc["skins"] = [
        dict(joints=[0, 1], skeleton=0, inverseBindMatrices=add(inv.transpose(0, 2, 1), "MAT4"))
    ]
    time = add([0.0, 1.0], "SCALAR")

    def clip(name, node, path, keys, mode="LINEAR"):
        return dict(
            name=name,
            samplers=[dict(input=time, output=keys, interpolation=mode)],
            channels=[dict(sampler=0, target=dict(node=node, path=path))],
        )

    rot = np.sqrt(0.5)
    doc["animations"] = [
        clip("Lift", 1, "rotation", add([[0, 0, 0, 1], [0, 0, rot, rot]], "VEC4")),
        clip("Slide", 0, "translation", add([[0, 0, 0], [0.25, 0, 0]]), "STEP"),
        clip("Cubic", 0, "translation", add([[0, 0, 0]] * 4 + [[0, 0.64, 0], [0, 0, 0]]), "CUBICSPLINE"),
    ]
    if edit:
        edit(doc, add)
    doc["buffers"] = [dict(byteLength=len(binary))]
    binary.extend(bytes((-len(binary)) % 4))
    encoded = json.dumps(doc, separators=(",", ":")).encode()
    encoded += b" " * ((-len(encoded)) % 4)
    path.write_bytes(
        struct.pack("<4sIIII", b"glTF", 2, 28 + len(encoded) + len(binary), len(encoded), 0x4E4F534A)
        + encoded
        + struct.pack("<II", len(binary), 0x004E4942)
        + binary
    )


def cutout(doc, add):
    import io

    from PIL import Image

    # The left half transmits, the right half is opaque. AO runs the other way.
    data = np.zeros((16, 16, 4), np.uint8)
    data[:, 8:, :] = 255
    png = io.BytesIO()
    Image.fromarray(data).save(png, format="PNG")
    slot = add(list(png.getvalue()), "SCALAR", 5121)
    doc["images"] = [dict(bufferView=doc["accessors"][slot]["bufferView"], mimeType="image/png")]
    doc["textures"] = [dict(source=0)]
    mat = doc["materials"][0]
    mat.update(alphaMode="MASK", alphaCutoff=0.48, occlusionTexture=dict(index=0, texCoord=1))
    mat["pbrMetallicRoughness"].update(baseColorTexture=dict(index=0))
    attr = doc["meshes"][0]["primitives"][0]["attributes"]
    uv = np.array([[0, 0], [1, 0], [1, 1], [0, 1]])
    attr.update(
        TEXCOORD_0=add(uv, "VEC2"),
        TEXCOORD_1=add(1 - uv, "VEC2"),
        COLOR_0=add([[1.0, 1.0, 1.0, 0.8]] * 4, "VEC4"),
    )


def with_shapes(doc, add):
    mesh = doc["meshes"][0]
    mesh.update(weights=[0.0, 0.0], extras=dict(targetNames=["Raise", "Wide"]))
    base = add([[0, 0.25, 0] if i == 1 else [0, 0, 0] for i in range(4)])
    # A second target updates only vertex #2 via glTF sparse accessors.
    sparse_index = add([2], "SCALAR", 5121)
    sparse_value = add([[0.0, 0.12, 0.0]])
    sparse = len(doc["accessors"])
    doc["accessors"].append(
        dict(
            type="VEC3",
            componentType=5126,
            count=4,
            min=[0.0, 0.0, 0.0],
            max=[0.0, 0.12, 0.0],
            sparse=dict(
                count=1,
                indices=dict(bufferView=doc["accessors"][sparse_index]["bufferView"], componentType=5121),
                values=dict(bufferView=doc["accessors"][sparse_value]["bufferView"]),
            ),
        )
    )
    mesh["primitives"][0]["targets"] = [
        dict(POSITION=base, NORMAL=add([[0.0, 1.0, 0.0]] * 4)),
        dict(POSITION=sparse),
    ]
    anim = doc["animations"][0]
    timing = anim["samplers"][0]["input"]
    anim["samplers"].append(
        dict(input=timing, output=add([0.0, 0.0, 1.0, 0.5], "SCALAR"), interpolation="LINEAR")
    )
    anim["channels"].append(dict(sampler=1, target=dict(node=2, path="weights")))
    doc["animations"].append(
        dict(
            name="Face",
            channels=[dict(sampler=0, target=dict(node=2, path="weights"))],
            samplers=[
                dict(
                    input=timing,
                    output=add([0.0, 0.0] * 4 + [1.0, 0.5] + [0.0, 0.0], "SCALAR"),
                    interpolation="CUBICSPLINE",
                )
            ],
        )
    )


def actor(**updates):
    params = dict(
        source="r12345678", cues=[dict(clip="Lift", frame=0)], sockets=dict(tip=dict(joint="Tip"))
    )
    params.update(updates)
    return dict(id="hinge", asset="library.actor@1", params=params)


class SkinTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.file = self.root / "assets/references/hinge.glb"
        self.file.parent.mkdir(parents=True)
        create_model(self.file)
        self.scene = make_scene(self.root, self.file, [actor()], 25, role="mesh")

    def player(self, **changes):
        return Player(Model(self.file).skin, ActorSpec.model_validate(actor(**changes)["params"]), 24)

    def test_skinning_and_seek(self):
        pl = self.player()
        data = pl.skin.model.describe()
        self.assertEqual(data["joints"], ["Base", "Tip"])
        self.assertEqual(data["clips"], dict(Lift=1.0, Slide=1.0, Cubic=1.0))
        dst = np.empty((4, 6), np.float32)
        before = pl.skin.bind.copy()
        pl.vertices(24, dst)
        np.testing.assert_allclose(dst[1, :3], [0.245, 0.375, 0], atol=2e-6)
        np.testing.assert_allclose(dst[2, :3], [0.005, 0.375, 0], atol=2e-6)
        np.testing.assert_allclose(dst[:, 3:], before[:, 3:])
        snap = dst.copy()
        pl.vertices(0, dst)
        np.testing.assert_allclose(dst, before, atol=2e-6)
        pl.vertices(12, dst)
        np.testing.assert_allclose(
            dst[1, :3], [0.125 + 0.495 / np.sqrt(2), 0.255 / np.sqrt(2), 0], atol=2e-6
        )
        low, high = pl.bounds(12)
        self.assertTrue((low <= dst[:, :3]).all() and (dst[:, :3] <= high).all())
        pl.vertices(40, dst)
        np.testing.assert_array_equal(dst, snap)
        np.testing.assert_array_equal(pl.skin.bind, before)

    def test_interpolation_and_blending(self):
        slide = self.player(cues=[dict(clip="Slide", frame=0)])
        smooth = self.player(cues=[dict(clip="Cubic", frame=0)])
        for i, step, cubic in [
            (0.0, 0.0, 0.0),
            (6.0, 0.0, 0.1),
            (12.0, 0.0, 0.32),
            (23.99, 0.0, 0.64),
            (24.0, 0.25, 0.64),
        ]:
            self.assertAlmostEqual(slide.sample(i)[1]["tip"][0, 3], 0.125 + step)
            self.assertAlmostEqual(smooth.sample(i)[1]["tip"][1, 3], cubic, places=5)
        player = self.player(
            cues=[
                dict(clip="Lift", frame=0, speed=0),
                dict(clip="Cubic", frame=6, speed=0, offset_s=1.0, blend=10),
            ]
        )
        self.assertEqual(player.state(11)["blend_from"], "Lift")
        self.assertIsNone(player.state(16)["blend_from"])
        self.assertAlmostEqual(player.sample(11)[1]["tip"][1, 3], 0.32, places=5)
        self.assertTrue(self.player(cues=[]).state(8)["rest"])
        reverse = self.player(cues=[dict(clip="Lift", frame=0, speed=-1, loop=True, offset_s=1.0)])
        self.assertAlmostEqual(reverse.state(30)["time_s"], 0.75)

    def test_socket_and_triangle_refit(self):
        follower = dict(
            id="handle",
            asset="kit.solid@1",
            attach="hinge:tip",
            pos=[0.2, 0.0, 0.0],
            params=dict(size=[0.1, 0.1, 0.1]),
        )
        self.scene["objects"] = [follower, actor(scale=2)]
        write_yaml(self.root / "studio/scene.yaml", self.scene)
        project = Project(self.root)
        project.compile()
        np.testing.assert_allclose(project.rig.matrices(24)["handle"][:3, 3], [0.25, 0.2, 0], atol=1e-6)
        self.assertFalse(project.rig.static["handle"])
        body = Deformed.from_project(project, "hinge")
        color = body.triangles[:, :, 3].copy()
        self.assertTrue(body.update(22.5))
        self.assertFalse(body.update(22.5))
        self.assertTrue(body.update(24))
        np.testing.assert_allclose(body.nodes[0, 4:7], [0.490, 0.75, 0], atol=1e-4)
        np.testing.assert_allclose(body.triangles[:, 0, :3], body.v[body.f[:, 0], :3])
        np.testing.assert_allclose(
            body.triangles[:, 1, :3], body.v[body.f[:, 1], :3] - body.triangles[:, 0, :3]
        )
        np.testing.assert_equal(color, body.triangles[:, :, 3])
        self.assertTrue(spatial(project)["ok"])

    def test_weights_fallback_and_clip_validation(self):
        def expand(d, add):
            attr = d["meshes"][0]["primitives"][0]["attributes"]
            del attr["NORMAL"]
            attr["JOINTS_1"] = add([[0, 0, 0, 0]] * 4, "VEC4", 5123)
            attr["WEIGHTS_1"] = add([[1.0, 0, 0, 0]] * 4, "VEC4")

        create_model(self.file, expand)
        player = self.player()
        self.assertEqual(player.skin.bind.shape, (6, 6))
        self.assertEqual(player.skin.weight.shape, (6, 8))
        out = np.zeros((6, 6), np.float32)
        player.vertices(24, out)
        np.testing.assert_allclose(out[1, :3], [0.3725, 0.1275, 0], atol=1e-6)
        for cues in [
            [dict(frame=0, clip="Wrong")],
            [dict(frame=1, clip="Lift")],
            [
                dict(frame=0, clip="Lift"),
                dict(frame=1, blend=20, clip="Slide"),
                dict(frame=5, clip="Cubic"),
            ],
        ]:
            with self.assertRaises(ValueError):
                self.player(cues=cues)
        with self.assertRaisesRegex(ValueError, "socket"):
            self.player(sockets={"missing": dict(joint="Eyes")})

    def test_shape_order_sparse_and_override(self):
        create_model(self.file, with_shapes)
        pl = self.player()
        dst = np.empty((4, 6), np.float32)
        pl.vertices(24, dst)
        np.testing.assert_allclose(dst[1, :3], [-0.005, 0.375, 0], atol=1e-6)
        np.testing.assert_allclose(dst[2, :3], [-0.055, 0.375, 0], atol=1e-6)
        np.testing.assert_allclose(dst[1, 3:], [-np.sqrt(0.5), 0, np.sqrt(0.5)], atol=1e-6)
        self.assertEqual(pl.state(12)["morphs"][0]["values"], dict(Raise=0.5, Wide=0.25))
        self.assertEqual(pl.skin.describe()["morphs"][0]["targets"], ["Raise", "Wide"])
        smooth = self.player(cues=[dict(frame=0, clip="Face")])
        self.assertAlmostEqual(smooth.state(6)["morphs"][0]["values"]["Raise"], 0.15625)
        blend = self.player(
            cues=[dict(frame=0, clip="Lift", speed=0), dict(frame=8, clip="Face", offset_s=1.0, blend=4)]
        )
        self.assertAlmostEqual(blend.state(10)["morphs"][0]["values"]["Raise"], 0.5)
        row = dict(
            node="Shell",
            target="Raise",
            keys=[dict(frame=0, value=0), dict(frame=8, value=1)],
            interpolation="smooth",
        )
        edited = self.player(expressions=[row])
        self.assertAlmostEqual(edited.state(2)["morphs"][0]["values"]["Raise"], 0.15625)
        edited.vertices(8, dst)
        lo, hi = edited.bounds(8)
        self.assertTrue((dst[:, :3] >= lo).all() and (dst[:, :3] <= hi).all())
        self.assertAlmostEqual(pl.state(2)["morphs"][0]["values"]["Raise"], 1.0 / 12)
        for rows in [
            [row, row],
            [dict(row, node="Not present")],
            [dict(row, target="Not present")],
            [dict(row, keys=row["keys"][::-1])],
        ]:
            with self.assertRaises(ValueError):
                self.player(expressions=rows)
        initial = edited.skin.bind.copy()
        edited.vertices(0, dst)
        np.testing.assert_allclose(dst, initial, atol=1e-6)

    def test_morph_only_actor(self):
        def only(doc, add):
            with_shapes(doc, add)
            del doc["skins"]
            del doc["nodes"][2]["skin"]
            doc["nodes"][2]["weights"] = [0.4, 0.6]
            attr = doc["meshes"][0]["primitives"][0]["attributes"]
            del attr["JOINTS_0"], attr["WEIGHTS_0"]

        create_model(self.file, only)
        obj = actor(
            cues=[],
            sockets={},
            expressions=[
                dict(
                    node="Shell",
                    target="Wide",
                    keys=[dict(frame=8, value=0.1), dict(frame=13, value=0.6)],
                    interpolation="step",
                )
            ],
        )
        make_scene(self.root, self.file, [obj], 25, role="mesh")
        p = Project(self.root)
        p.compile()
        body = Deformed.from_project(p, "hinge")
        body.update(2)
        self.assertFalse(body.player.skin.describe()["skinned"])
        self.assertAlmostEqual(float(body.v[1, 1]), -0.02)
        self.assertAlmostEqual(float(body.v[2, 1]), 0.132)
        body.update(13)
        self.assertAlmostEqual(float(body.v[2, 1]), 0.192)
        self.assertGreater(float(body.nodes[0, 5]), 0.192)
        body.update(9)
        self.assertAlmostEqual(float(body.v[2, 1]), 0.132)

    def test_corrupt_shapes_are_rejected(self):
        def change(doc, add):
            with_shapes(doc, add)
            ref = doc["meshes"][0]["primitives"][0]["targets"][1]["POSITION"]
            entry = doc["accessors"][ref]["sparse"]
            entry["indices"]["bufferView"] = doc["accessors"][add([9], "SCALAR", 5121)]["bufferView"]

        create_model(self.file, change)
        with self.assertRaisesRegex(ValueError, "sparse index"):
            Model(self.file)

        def wrong_size(doc, add):
            with_shapes(doc, add)
            doc["animations"][0]["samplers"][1]["output"] = add([0, 1], "SCALAR")

        create_model(self.file, wrong_size)
        with self.assertRaisesRegex(ValueError, "sampler"):
            Model(self.file)

    def test_explicit_cutout_copy_preserves_binary_and_uv_transform(self):
        def jacket(doc, add):
            cutout(doc, add)
            doc["extensionsRequired"] = [TRANSFORM]
            mat = doc["materials"][0]
            mat.update(name="Fringe", alphaMode="BLEND")
            mat["occlusionTexture"]["texCoord"] = 0
            ref = mat["pbrMetallicRoughness"]["baseColorTexture"]
            ref.update(
                texCoord=1,
                extensions={
                    TRANSFORM: dict(scale=[2, 3], offset=[0.5, 0.25], rotation=np.pi / 2, texCoord=0)
                },
            )

        create_model(self.file, jacket)
        with self.assertRaisesRegex(ValueError, "BLEND.*Fringe"):
            Model(self.file)
        before = self.file.read_bytes()
        out = self.root / "ready.glb"
        self.assertEqual(prepare(self.file)["slots"][0]["name"], "Fringe")
        report = prepare(self.file, out, mask=[(0, 0.28)], fiber=[(0, 0.35)])
        self.assertEqual(self.file.read_bytes(), before)
        self.assertEqual(chunks(out)[1], chunks(self.file)[1])
        self.assertIn("Slide", report["clips"])
        model = Model(out)
        self.assertTrue(model.materials[0].masked)
        self.assertEqual(model.materials[0].cutoff, 0.28)
        self.assertEqual(model.materials[0].fiber, 0.35)
        np.testing.assert_allclose(
            model.parts[0][4], [[0.5, 0.25], [0.5, 2.25], [-2.5, 2.25], [-2.5, 0.25]]
        )
        np.testing.assert_allclose(model.auxiliary[:, :2], [[0, 0], [1, 0], [1, 1], [0, 1]])
        with self.assertRaisesRegex(ValueError, "new"):
            prepare(self.file, out, mask=[(0, 0.4)])

    def test_optics_fallback_preserves_required_extensions(self):
        name = "KHR_materials_ior"

        def surface(doc, add):
            doc["materials"][0]["extensions"] = {name: dict(ior=1.4)}
            doc["extensionsUsed"] = [name]

        def required(doc, add):
            surface(doc, add)
            doc["extensionsRequired"] = [name]

        create_model(self.file, surface)
        out = self.root / "ready.glb"
        result = prepare(self.file, out, fallback=[0], scatter=[(0, 0.8, 0.46, 0.24)])
        self.assertEqual(result["spectral_materials"], 1)
        self.assertEqual(result["converted"][0]["removed"], [name])
        self.assertNotIn("extensionsUsed", chunks(out)[0])
        create_model(self.file, required)
        with self.assertRaisesRegex(ValueError, "required extension"):
            prepare(self.file, self.root / "invalid.glb", fallback=[0])
        self.assertFalse((self.root / "invalid.glb").exists())

    def test_normal_map_repeat_is_independent_of_print_but_keeps_tangent_axes(self):
        def different(doc, add):
            cutout(doc, add)
            doc["materials"][0]["normalTexture"] = dict(
                index=0, extensions={TRANSFORM: dict(scale=[7.0, 1.0])}
            )

        create_model(self.file, different)
        self.assertEqual(Model(self.file).materials[0].normal_uv, (7, 1, 0, 0))

        def spun(doc, add):
            different(doc, add)
            doc["materials"][0]["normalTexture"]["extensions"][TRANSFORM]["rotation"] = 0.2

        create_model(self.file, spun)
        with self.assertRaisesRegex(ValueError, "matching UV transforms"):
            Model(self.file)

    def test_mask_metadata_and_packed_uvs(self):
        create_model(self.file, cutout)
        model = Model(self.file)
        self.assertTrue(model.describe()["occlusion_uv1"])
        self.assertEqual(model.describe()["masked_materials"], 1)
        self.assertEqual(model.auxiliary.shape, (4, 3))
        np.testing.assert_allclose(model.auxiliary[:, 2], 0.8)
        np.testing.assert_allclose(model.auxiliary[:, :2], 1 - model.parts[0][4])
        self.assertEqual(model.materials[0].coverage(16)[0].tolist(), [0] * 8 + [255] * 8)

        def invalid(doc, add):
            cutout(doc, add)
            doc["materials"][0].update(alphaMode="BLEND")

        create_model(self.file, invalid)
        with self.assertRaisesRegex(ValueError, "BLEND"):
            Model(self.file)

    @unittest.skipUnless(os.environ.get("MERIDIAN_GPU_TESTS") == "1", "GPU opt-in")
    def test_mask_coverage_matches_secondary_rays(self):
        from meridian.light import shader

        create_model(self.file, cutout)
        side = dict(id="solid", asset="kit.solid@1", pos=[9, 0, 0])
        make_scene(self.root, self.file, [side, actor()], 25, role="mesh")
        p = Project(self.root)
        with Renderer(p, Profile(height=144, samples=1, rays=64, atlas=1024, gi="path")) as r:
            program = r.ctx.compute_shader(
                "#version 430\n"
                + shader("rays.glsl")
                + shader("instances.glsl")
                + """
            layout(local_size_x=1) in;
            layout(std430,binding=3) writeonly buffer Result { int seen[]; };
            void main(){
                uint i=gl_GlobalInvocationID.x;
                vec3 origin=vec3(i==0u ? -.32 : .28,0.,1.);
                float t=2.;int index;
                seen[i]=intersectAll(origin,vec3(0.,0.,-1.),true,t,index);
            }
            """
            )
            results = r.ctx.buffer(reserve=8)
            try:
                results.bind_to_storage_buffer(3)
                program["modelCount"].value = len(r.transport.instances)
                program["hasMasks"].value = True
                pixels = r.frame(0, linear=True)
                self.assertLess(pixels[72, 101, 0], 0.01)
                self.assertGreater(pixels[72, 152, 0], 0.65)
                program.run(group_x=2)
                first, second = np.frombuffer(results.read(), np.int32)
                self.assertEqual(first, -1)
                self.assertGreaterEqual(second, 12)
                r.frame(24, linear=True)
                program.run(group_x=2)
                self.assertEqual(np.frombuffer(results.read(), np.int32)[1], -1)
                np.testing.assert_array_equal(pixels, r.frame(0, linear=True))
            finally:
                results.release()
                program.release()

    def test_malformed_input_fails(self):
        def prim(d):
            return d["meshes"][0]["primitives"][0]

        for edit in [
            lambda d, a: d["skins"][0].update(joints=[0, 0]),
            lambda d, a: d["nodes"][0].update(children=[0]),
            lambda d, a: prim(d)["attributes"].pop("WEIGHTS_0"),
            lambda d, a: prim(d)["attributes"].update(JOINTS_0=a([[3, 0, 0, 0]] * 4, "VEC4", 5121)),
            lambda d, a: prim(d)["attributes"].update(WEIGHTS_0=a([[0, 0, 0, 0]] * 4, "VEC4")),
            lambda d, a: d["animations"][0]["samplers"][0].update(input=a([1, 0], "SCALAR")),
            lambda d, a: d["animations"][0].update(name="Slide"),
            lambda d, a: d["animations"][0]["channels"][0]["target"].update(node=9),
        ]:
            create_model(self.file, edit)
            with self.assertRaises(ValueError):
                Model(self.file)

    @unittest.skipUnless(os.environ.get("MERIDIAN_GPU_TESTS") == "1", "GPU opt-in")
    def test_proxy_follows_deforming_vertices_in_a_stationary_rig(self):
        project = Project(self.root)
        with Raster(project, Profile(height=144), range(25), True) as raster:
            a, b = raster.frame(0), raster.frame(1)
            flow, valid = correspondences(a, b)
            self.assertTrue(valid[72, 150])
            self.assertTrue(valid[72, 90])
            self.assertLess(flow[72, 150, 1], -1.0)
            self.assertLess(abs(flow[72, 90, 1]), 0.4)
            self.assertFalse(flow[~valid].any())
            self.assertNotEqual(raster.frame(24).image, a.image)
            np.testing.assert_array_equal(a.delta, raster.frame(0).delta)

    @unittest.skipUnless(os.environ.get("MERIDIAN_GPU_TESTS") == "1", "GPU opt-in")
    def test_render_two_independent_rigs_at_different_times(self):
        left = actor(scale=0.69)
        left.update(pos=[-0.57, 0, 0], seed=4)
        right = dict(
            actor(scale=0.69, cues=[dict(clip="Lift", speed=0.0, frame=0)]),
            id="fixed",
            pos=[0.57, 0, 0],
            seed=4,
        )
        make_scene(self.root, self.file, [left, right], 25, role="mesh")
        p = Project(self.root)
        with Renderer(p, Profile(height=144, samples=2, rays=64, atlas=1024, gi="path")) as renderer:
            start = renderer.frame(0, linear=True)
            end = renderer.frame(24, linear=True)
            self.assertGreater(float(np.abs(start[:, :128] - end[:, :128]).sum()), 60.0)
            np.testing.assert_array_equal(start[:, 128:], end[:, 128:])
            np.testing.assert_array_equal(renderer.frame(0, linear=True), start)
            self.assertEqual(renderer.ctx.error, "GL_NO_ERROR")
