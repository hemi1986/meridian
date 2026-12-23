"""Layer weights from a real embedded binary prop and a deforming emissive patch."""

import io
import os
import unittest

import numpy as np
from PIL import Image
from test_engine import Sandbox
from test_plate import make_scene
from test_skin import actor, create_model, cutout

from meridian.glb import CLEARCOAT, Model
from meridian.render import Profile, Renderer


def sample_material(doc, add, graph=None):
    cutout(doc, add)
    attrs = doc["meshes"][0]["primitives"][0]["attributes"]
    attrs["TANGENT"] = add([[1, 0, 0, 1]] * 4, "VEC4")
    doc["extensionsUsed"] = [CLEARCOAT]
    doc["extensionsRequired"] = [CLEARCOAT]
    value = np.full((16, 16, 3), [64, 173, 206], dtype=np.uint8)
    f = io.BytesIO()
    Image.fromarray(value).save(f, format="PNG")
    slot = add(list(f.getvalue()), "SCALAR", 5121)
    doc["images"].append(dict(bufferView=doc["accessors"][slot]["bufferView"], mimeType="image/png"))
    doc["textures"].append(dict(source=1))
    mat = doc["materials"][0]
    layer = dict(
        clearcoatFactor=0.75,
        clearcoatTexture=dict(index=1),
        clearcoatRoughnessFactor=0.45,
        clearcoatRoughnessTexture=dict(index=1),
        clearcoatNormalTexture=dict(index=1, scale=0.35),
    )
    if graph is not None:
        layer = graph
    mat["extensions"] = {CLEARCOAT: layer}


class Materials(Sandbox):
    def setUp(self):
        super().setUp()
        self.source = self.root / "assets/references/test.glb"
        self.source.parent.mkdir(parents=True, exist_ok=True)

    def test_packed_channels_preserve_mask_and_ao(self):
        create_model(self.source, sample_material)
        model = Model(self.source)
        self.assertEqual(model.describe()["clearcoat_materials"], 1)
        m = model.materials[0]
        self.assertEqual((m.varnish, m.varnish_rough, m.varnish_scale), (0.75, 0.45, 0.35))
        self.assertEqual(m.ao_uv, 1)
        kept = m.maps_at(16)
        packed = m.film_maps(16, True)
        for a, b, v in zip(kept, packed, (64, 173, 64, 173), strict=True):
            np.testing.assert_array_equal(a, b[:, :, :3])
            np.testing.assert_array_equal(b[:, :, 3], v)
        np.testing.assert_array_equal(m.coverage(16)[:, :8], 0)
        np.testing.assert_array_equal(m.coverage(16)[:, 8:], 255)

    def test_scalar_defaults_and_disabled_extension(self):
        for weight in (0.0, 0.5, 1.0):

            def patch(doc, add):
                doc["materials"][0]["extensions"] = {CLEARCOAT: dict(clearcoatFactor=weight)}

            create_model(self.source, patch)
            m = Model(self.source).materials[0]
            self.assertEqual(m.varnish, weight)
            self.assertEqual(m.varnish_rough, 0)
            for a, b, v in zip(
                m.film_maps(8, False), m.film_maps(8, True), (255, 255, 128, 128), strict=True
            ):
                np.testing.assert_array_equal(a, b[:, :, :3])
                np.testing.assert_array_equal(b[:, :, 3], v)

    def test_invalid_coats_fail_before_film(self):
        for layer in (
            False,
            dict(clearcoatFactor=-0.1),
            dict(clearcoatRoughnessFactor=1.1),
            dict(clearcoatFactor=True),
            dict(clearcoatNormalTexture=dict(index=1, scale=50)),
            dict(clearcoatTexture=dict(index=1, texCoord=1)),
            dict(clearcoatTexture=dict(index=2)),
        ):
            with self.subTest(layer=layer):
                create_model(self.source, lambda doc, add: sample_material(doc, add, layer))
                with self.assertRaises(ValueError):
                    Model(self.source)

        def missing(doc, add):
            sample_material(doc, add)
            del doc["meshes"][0]["primitives"][0]["attributes"]["TANGENT"]

        create_model(self.source, missing)
        with self.assertRaisesRegex(ValueError, "TANGENT"):
            Model(self.source)

        def twice(doc, add):
            sample_material(doc, add)
            doc["materials"][0]["extras"] = dict(meridian=dict(coat=0.2))

        create_model(self.source, twice)
        with self.assertRaisesRegex(ValueError, "not both"):
            Model(self.source)

    @unittest.skipUnless(os.environ.get("MERIDIAN_GPU_TESTS") == "1", "GPU opt-in")
    def test_fresnel_reduces_emission_in_linear_film_channels(self):
        def read_layer(mode):
            def build(doc, add):
                if mode == "mapped":
                    sample_material(doc, add, dict(clearcoatFactor=0.9, clearcoatTexture=dict(index=0)))
                    m = doc["materials"][0]
                    m["alphaMode"] = "OPAQUE"
                    m.pop("occlusionTexture")
                    m["pbrMetallicRoughness"].pop("baseColorTexture")
                elif mode == "solid":
                    doc["materials"][0]["extensions"] = {
                        CLEARCOAT: dict(clearcoatFactor=0.9, clearcoatRoughnessFactor=0.5)
                    }

            create_model(self.source, build)
            self.story = make_scene(self.root, self.source, [actor()], 25, role="mesh")
            spec = Profile(144, 3, 64, 1024, shutter=0)
            p = self.project()
            with Renderer(p, spec, film_mask=("hinge",)) as film:
                frame = film.film_channels(0)
                self.assertLess(frame.peak_error, 0.0002)
                self.assertTrue(np.isfinite(frame.beauty).all())
                return frame.fields

        first = read_layer("off")
        solid = read_layer("solid")
        mapped = read_layer("mapped")
        for fields in (first, solid, mapped):
            self.assertTrue(np.all(fields["mask.Y"][69:75, 108:148] == 1))
        for x in (110, 145):
            ix = np.s_[69:75, x : x + 3]
            base = first["emission.R"][ix]
            self.assertGreater(base.min(), 0.6)
            np.testing.assert_allclose(solid["emission.R"][ix] / base, 1 - 0.04 * 0.9, atol=0.001)
            np.testing.assert_allclose(
                mapped["emission.R"][ix] / base, 1 - 0.04 * 0.9 if x > 128 else 1, atol=0.001
            )
