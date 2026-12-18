"""Run the actual emitter sampler against independent rectangular solid angle integrals."""

import math
import os
import unittest

import numpy as np

from meridian.light import context, shader


@unittest.skipUnless(os.environ.get("MERIDIAN_GPU_TESTS") == "1", "GPU opt-in")
class SolidAngleTests(unittest.TestCase):
    def test_shader_emitter_density_and_support(self):
        ctx = context()
        self.addCleanup(ctx.release)
        program = ctx.compute_shader(
            "#version 430\n"
            + shader("panels.glsl")
            + """
            layout(local_size_x=64) in;
            layout(std430,binding=6) writeonly buffer Results{ vec4 samples[]; };
            uniform vec3 source;
            void main(){
                uint i=gl_GlobalInvocationID.x;
                vec2 xi=(vec2(i%128u,i/128u)+.5)/128.;
                vec3 D;float dist;
                vec3 weight=cardSample(source,0,xi,D,dist);
                samples[i]=vec4(source+D*dist,weight.r);
            }
            """
        )
        self.addCleanup(program.release)
        radiance = math.pi
        light = np.array([[0, 0, 0, 2 / math.pi], [2, 0, 0, 0], [0, 1, 0, 0], [radiance] * 4], np.float32)
        panel = ctx.buffer(light)
        self.addCleanup(panel.release)
        panel.bind_to_storage_buffer(5)
        answer = ctx.buffer(reserve=128**2 * 16)
        self.addCleanup(answer.release)
        answer.bind_to_storage_buffer(6)

        def run(x, y, d):
            program["source"].value = (x, y, -d)
            program.run(group_x=256)
            return np.frombuffer(answer.read(), np.float32).reshape(-1, 4)

        def integral(x, y, d, lo=-1.0, hi=1.0, bottom=-0.5, top=0.5):
            def f(i, j):
                a, b = i - x, j - y
                return math.atan2(a * b, d * math.sqrt(a * a + b * b + d * d))

            return f(hi, top) + f(lo, bottom) - f(hi, bottom) - f(lo, top)

        for x, y, d in [
            (0.0, 0.0, 1.0),
            (0.997, 0.45, 0.015),
            (-0.4, -0.51, 0.12),
            (-1.25, 0.34, 0.1),
            (0.41, -0.37, 2.25),
            (4.1, 2.0, 15.0),
        ]:
            pts = run(x, y, d)
            self.assertTrue(np.isfinite(pts).all())
            self.assertLess(abs(pts[:, 2]).max(), 2.0e-5)
            self.assertLessEqual(abs(pts[:, 0]).max(), 1.0001)
            self.assertLessEqual(abs(pts[:, 1]).max(), 0.5001)
            target = integral(x, y, d)
            estimate = pts[:, 3].mean()
            self.assertLess(abs(estimate / target - 1), 0.0025, (x, y, d, estimate, target))
            # Also check the directional distribution on a subrectangle.
            sample = pts[(pts[:, 0] < 0.11) & (pts[:, 1] > -0.12), 3].sum() / len(pts)
            exact = integral(x, y, d, hi=0.11, bottom=-0.12)
            self.assertLess(abs(sample - exact) / target, 0.011, (sample, exact))
        self.assertTrue((run(0.0, 0.0, -1.0)[:, 3] == 0.0).all())
        self.assertEqual(ctx.error, "GL_NO_ERROR")
