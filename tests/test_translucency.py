"""Calibrated backlight behind a set of independent closed thickness targets."""

import os
import unittest

import numpy as np
from test_engine import Sandbox
from test_plate import make_scene
from test_skin import actor, create_model

from meridian.glb import Material, Model
from meridian.light import context, shader, uniforms
from meridian.pacing import gpu_work
from meridian.render import Profile, Renderer
from meridian.translucency import closed_shell, profile

LOCATIONS = (-0.33, -0.11, 0.11, 0.33)
DEPTHS = (0.00024, 0.002, 0.006, 0.012)
OPTICS = dict(length_mm=[6, 2, 0], strength=0.73)


def coupons():
    vertices = []
    faces = []
    for x, depth in zip(LOCATIONS, DEPTHS, strict=True):
        base = len(vertices)
        for z in [0, -depth]:
            for dx, y in ((-0.09, -0.17), (0.09, -0.17), (0.09, 0.17), (-0.09, 0.17)):
                vertices.append((x + dx, y, z))
        for a, b, c, d in (
            (0, 1, 2, 3),
            (7, 6, 5, 4),
            (1, 0, 4, 5),
            (2, 1, 5, 6),
            (3, 2, 6, 7),
            (0, 3, 7, 4),
        ):
            faces.extend([[a + base, b + base, c + base], [a + base, c + base, d + base]])
    return np.array(vertices), np.array(faces)


def sample(doc, add, *, deform=False, optical=OPTICS, open_face=False):
    points, triangles = coupons()
    attr = dict(POSITION=add(points))
    if deform:
        attr.update(
            NORMAL=add([[0, 0, 1]] * len(points)),
            JOINTS_0=add([[1, 0, 0, 0]] * len(points), "VEC4", 5121),
            WEIGHTS_0=add([[255, 0, 0, 0]] * len(points), "VEC4", 5121, True),
        )
    else:
        doc["nodes"] = [dict(mesh=0)]
        doc["scenes"] = [dict(nodes=[0])]
        del doc["skins"], doc["animations"]
    if open_face:
        triangles = triangles[1:]
    doc["meshes"] = [
        dict(primitives=[dict(attributes=attr, indices=add(triangles.ravel(), "SCALAR", 5123), material=0)])
    ]
    doc["materials"] = [
        dict(
            pbrMetallicRoughness=dict(metallicFactor=0, roughnessFactor=0.76),
            extras=dict(meridian=dict(translucency=optical)),
        )
    ]


class Translucency(Sandbox):
    def test_strict_opt_in(self):
        self.assertIsNone(profile(None))
        self.assertIsNone(profile(dict(OPTICS, strength=0)))
        self.assertIsNone(profile(dict(OPTICS, length_mm=[0] * 3)))
        self.assertEqual(profile(OPTICS), (0.006, 0.002, 0, 0.73))
        for patch in (
            {"strength": True},
            {"strength": -1},
            {"strength": 1.01},
            {"other": 1},
            {"length_mm": [1, 2]},
            {"length_mm": [False, 0, 0]},
            {"length_mm": [1, float("nan"), 1]},
            {"length_mm": [0, 1, 101]},
            {"length_mm": [0, -1, 1]},
        ):
            with self.assertRaisesRegex(ValueError, "translucency"):
                profile(dict(OPTICS, **patch))
        with self.assertRaisesRegex(ValueError, "opaque shell"):
            Material(None, dict(extras=dict(meridian=dict(translucency=OPTICS)), alphaMode="MASK"))

    def test_require_complete_shells_and_outward_winding_even_on_small_islands(self):
        xyz, f = coupons()
        closed_shell(xyz, f)
        # Disconnected normals or texture seams change indices but not positions.
        closed_shell(xyz[f.ravel()], np.arange(f.size).reshape(f.shape))
        for broken in (
            f[1:],
            f[:, ::-1],
            np.vstack([f[:12, ::-1], f[12:]]),
            np.vstack([f, f[0]]),
            np.vstack([f[0, ::-1], f[1:]]),
        ):
            with self.assertRaisesRegex(ValueError, "translucency"):
                closed_shell(xyz, broken)
        xyz[0] = xyz[1]
        with self.assertRaises(ValueError):
            closed_shell(xyz, f)

    def test_model_rejects_open_and_describes_closed(self):
        p = self.root / "example.glb"
        create_model(p, sample)
        self.assertEqual(Model(p).describe()["translucent_materials"], 1)
        create_model(p, lambda d, a: sample(d, a, deform=True))
        self.assertEqual(Model(p).describe()["translucent_materials"], 1)
        create_model(p, lambda d, a: sample(d, a, open_face=True))
        with self.assertRaisesRegex(ValueError, "closed"):
            Model(p)


@unittest.skipUnless(os.environ.get("MERIDIAN_GPU_TESTS"), "opt-in render")
class Backlight(Sandbox):
    def setup_backlight(self, deform=False):
        path = self.root / "assets/references/test.glb"
        path.parent.mkdir(parents=True, exist_ok=True)
        create_model(path, lambda d, a: sample(d, a, deform=deform))
        obj = actor() if deform else dict(id="wax", asset="library.glb@1", params=dict(source="r12345678"))
        self.story = make_scene(self.root, path, [obj], count=25, eye=(0, 0, 0.62), role="mesh")
        self.story["environment"].update(sun=[0, 0, -1], sun_rgb=[1, 1, 1])
        return obj["id"]

    def test_direct_through_four_thicknesses_and_a_separate_occluder(self):
        name = self.setup_backlight()
        self.story["objects"].append(
            dict(
                id="flag", asset="kit.solid@1", params=dict(size=[1.0, 0.2, 0.018]), pos=[0, 0.103, -0.046]
            )
        )
        with Renderer(self.project(), Profile(144, 3, 64, 1024, shutter=0), film_mask=(name,)) as engine:
            img = engine.film_channels(0)
            self.assertLess(img.peak_error, 0.0002)
            fields = img.fields
            for x, thickness in zip(LOCATIONS, DEPTHS, strict=True):
                col = round(128 + x * 72 / (0.62 * np.tan(np.deg2rad(23))))
                window = np.s_[94:102, col - 4 : col + 4]
                dark = np.s_[42:50, col - 4 : col + 4]
                for box in (window, dark):
                    np.testing.assert_array_equal(fields["mask.Y"][box], 1)
                    np.testing.assert_allclose(fields["direct.B"][box], 0, atol=0.00002)
                for c, d in zip("RG", (0.006, 0.002), strict=True):
                    layer = fields["direct." + c]
                    np.testing.assert_allclose(layer[dark], 0, atol=0.00002)
                    # Normal incidence on entry, dielectric exit Fresnel
                    # varies by <0.1% over the sampled field of view.
                    # The film shader caps diffuse white at 0.98 before lighting.
                    expected = 0.98 * 0.73 * 0.961**2 * np.exp(-thickness / d)
                    np.testing.assert_allclose(layer[window], expected, atol=0.00018, rtol=0.007)

    def test_deforming_surface_under_panel_follows_pose_and_seeks(self):
        name = self.setup_backlight(deform=True)
        self.story["environment"].update(
            sun_rgb=[0] * 3,
            panels=[dict(pos=[0, 0, -0.8], aim=[0, 0, 0], size=[0.11, 0.16], radiance=[100] * 3)],
        )
        with Renderer(self.project(), Profile(144, 4, 64, 1024, shutter=0), film_mask=(name,)) as engine:
            base = engine.film_channels(0)
            middle = engine.film_channels(12)
            again = engine.film_channels(0)
            for image in (base, middle):
                mask = image.fields["mask.Y"] > 0.99
                self.assertGreater(mask.sum(), 500)
                self.assertGreater(np.mean(image.fields["direct.R"][mask]), 0.03)
                self.assertLess(np.mean(image.fields["direct.B"][mask]), 0.0001)
                self.assertLess(image.peak_error, 0.0002)
            self.assertGreater(np.abs(base.fields["mask.Y"] - middle.fields["mask.Y"]).sum(), 100)
            np.testing.assert_array_equal(base.beauty, again.beauty)


@unittest.skipUnless(os.environ.get("MERIDIAN_GPU_TESTS"), "opt-in render")
class ThroughRays(unittest.TestCase):
    def test_distance_owner_orientation_and_point_light_limit(self):
        # Trace through the actual primitive and instance buffers. Light lies
        # between the first and second surface unless explicitly moved.
        src = (
            "#version 430\n"
            + shader("rays.glsl")
            + shader("instances.glsl")
            + """
            const vec3 eye=vec3(0.,0.,.62);
            uniform int kind,selfIndex;
            uniform float rangeM;
            float lightThrough(vec3 o,vec3 d,float distanceToLight){return .7;}
            float pow5(float x){return x*x*x*x*x;}
            """
            + shader("translucency.glsl")
            + """
            layout(local_size_x=64)in;
            layout(std430,binding=2)writeonly buffer Probe{vec4 outputColor[];};
            void main(){
                uint i=gl_GlobalInvocationID.x;
                float z=.2+.8*float(i)/255.;
                vec3 ray=vec3(sqrt(max(0.,1.-z*z)),0.,-z);
                vec3 through=transmittedLight(vec3(0.),vec3(0.,0.,1.),ray,rangeM,
                                vec3(1.),vec3(.006,.002,.001),vec3(1.));
                outputColor[i]=vec4(through,z);
            }
            """
        )
        ctx = context()
        self.addCleanup(ctx.release)
        prog = ctx.compute_shader(src)
        self.addCleanup(prog.release)

        def storage(binding, data):
            block = ctx.buffer(data)
            self.addCleanup(block.release)
            block.bind_to_storage_buffer(binding)
            return block

        nodes = []
        triangles = []
        cells = []
        for i, z in enumerate([-0.0024, -0.024]):
            bounds = [[-2, -2, z, i], [2, 2, z, -1]]
            nodes.extend(bounds)
            triangles.append([[-2, -2, z, 0], [2, 4, 0, 0], [4, 0, 0, 0]])
            cells.extend([*np.eye(4), bounds[0], [2, 2, z, i + 1]])
        storage(0, np.array(nodes, "f"))
        geom = storage(1, np.array(triangles, "f"))
        result = storage(2, np.zeros((256, 4), "f"))
        storage(4, np.array(cells, "f"))
        storage(6, np.array([0] * 512 + [-1, -1, 32 << 3, 32 << 3], "i"))
        storage(7, np.zeros(4, "f"))

        def run(distance, material=32, receiver=0):
            uniforms(
                prog,
                kind=material,
                selfIndex=receiver,
                modelCount=2,
                rangeM=distance,
                channelOffset=2,
                hasMasks=False,
            )
            with gpu_work():
                prog.run(4)
                ctx.memory_barrier()
                return np.frombuffer(result.read(), "f").reshape(-1, 4)[:, :3]

        mu = np.linspace(0.2, 1, 256)[:, None]
        expected = 0.7 * 0.961 * (1 - (1 - mu) ** 5) * mu * np.exp(-0.0024 / (mu * [0.006, 0.002, 0.001]))
        np.testing.assert_allclose(run(0.0145), expected, rtol=4e-5, atol=2e-7)
        for args in ((0.002,), (0.21,), (0.0145, 33), (0.0145, 32, 1)):
            np.testing.assert_array_equal(run(*args), 0)
        triangles[0][1], triangles[0][2] = triangles[0][2], triangles[0][1]
        geom.write(np.array(triangles, "f"))
        np.testing.assert_array_equal(run(0.0145), 0)
