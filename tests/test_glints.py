"""Check both parts of the actual shader against numerical area integration."""

import math
import os
import unittest

import numpy as np

from meridian.light import context, shader
from meridian.pacing import gpu_work, limit_gpu

# (linear roughness control, view zenith in degrees, half size, plane height)
# Include both the solid-angle and uniform-area sampling branches.
CASES = (
    (0.16, 0, 0.7, 1),
    (0.2, 12, 0.54, 1.3),
    (0.25, 65, 1.3, 0.51),
    (0.46, 30, 1.0, 1.0),
    (0.13, 82, 0.9, 0.42),
    (0.22, 0, 0.061, 1.1),
)
THREADS = 65536


def chart(rough, angle, half, z):
    view = np.array([math.sin(math.radians(angle)), 0, math.cos(math.radians(angle))])
    center = [-z * view[0] / view[2] + half * 0.18, half * 0.18, z]
    m = half * 2
    card = np.array([[*center, m * m / math.pi], [m, 0, 0, 0], [0, m, 0, 0], [1, 1, 1, 0]], "f")
    return view, card


def quadrature(v, card, a2):
    # Narrow grazing highlights need a much finer grid around the mirror ray.
    count = 640 if v[2] < 0.2 else 168
    x, w = np.polynomial.legendre.leggauss(count)
    xx, yy = np.meshgrid(x * 0.5 * card[1, 0] + card[0, 0], x * 0.5 * card[2, 1] + card[0, 1])
    zz = card[0, 2]
    r = np.sqrt(xx**2 + yy**2 + zz**2)
    nv = v[2]
    nl = zz / r
    vh = np.sqrt((1 + (xx * v[0] + zz * nv) / r) * 0.5)
    nh = (nl + nv) / (2 * vh)
    D = a2 / (math.pi * (nh**2 * (a2 - 1) + 1) ** 2)
    F = 0.68 + 0.32 * (1 - vh) ** 5
    G = 0.5 / (nl * math.sqrt(nv * nv * (1 - a2) + a2) + nv * np.sqrt(nl * nl * (1 - a2) + a2))
    integral = D * F * G * nl * (zz / r**3)
    return (w @ integral @ w) * card[1, 0] * card[2, 1] / 4


PREAMBLE = """#version 430
layout(local_size_x=128) in;
layout(std430,binding=0) writeonly buffer Measure {vec4 samples[];};
uniform vec3 V;
uniform float a2, gain;
const float TAU=6.28318530718;
float sat(float v){return clamp(v,0.,1.);}
float sq(float v){return v*v;}
vec3 fresnel(vec3 f,float c){return f+(1.-f)*pow(1.-c,5.);}
vec3 filament(vec3 T,vec3 H,vec3 a,float r){return a;}
int intersectAll(vec3 o,vec3 d,bool anyHit,inout float t,out int inst){inst=-1;return -1;}
float lightThrough(vec3 o,vec3 l,float t){return gain;}
"""
MAIN = """
void main(){
    uint k=gl_GlobalInvocationID.x;
    float x=(float(k)+.5)/65536.;
    float y=(float(bitfieldReverse(k))+.5*65536.)/4294967296.;
    vec3 n=vec3(0,0,1),p=vec3(0),f0=vec3(.68),scat=p,dir;
    float dist,area;
    vec3 weight=cardDraw(p,0,vec2(x,y),dir,dist,area);
    Glint g=microfacet(n,V,f0,V.z,a2,fract(vec2(y+.26,x+.79)));
    vec3 light=directEmitter(weight*gain,dir,n,V,p,f0,a2,V.z,p,0.,0.,1.,abs(area),scat);
    vec3 glossy=g.dir.z>0.?cardGlint(cards[0],p,g,area):vec3(0.);
    samples[k]=vec4(light.x,glossy.x,area,g.pdfPi);
}
"""


@unittest.skipUnless(os.environ.get("MERIDIAN_GPU_TESTS") == "1", "GPU opt-in")
class CardIntegration(unittest.TestCase):
    def test_matched_proposals_preserve_radiance_and_extinction(self):
        src = shader("surface.frag")
        lighting = src[src.index("vec3 directEmitter(") : src.index("// Cosine-weighted irradiance")]
        code = PREAMBLE + shader("panels.glsl") + shader("glints.glsl") + lighting + MAIN
        ctx = context()
        self.addCleanup(ctx.release)
        cs = ctx.compute_shader(code)
        self.addCleanup(cs.release)
        buf = ctx.buffer(reserve=4 * 4 * THREADS)
        self.addCleanup(buf.release)
        buf.bind_to_storage_buffer(0)
        data = ctx.buffer(reserve=4 * 4 * 4)
        self.addCleanup(data.release)
        data.bind_to_storage_buffer(5)
        modes = set()
        with limit_gpu(14):
            for case in CASES:
                with self.subTest(case=case):
                    v, c = chart(*case)
                    a2 = case[0] ** 4
                    expected = quadrature(v, c, a2)
                    data.write(c)
                    cs["V"].value = tuple(v)
                    cs["a2"].value = a2
                    for gain in (1.0, 0.32):
                        cs["gain"].value = gain
                        with gpu_work(ctx):
                            cs.run(THREADS // 128)
                            ctx.memory_barrier()
                            values = np.frombuffer(buf.read(), dtype="f").reshape(-1, 4)
                        self.assertTrue(np.isfinite(values).all())
                        self.assertTrue((values[:, :2] >= 0).all())
                        self.assertTrue((values[:, 3] > 0).all())
                        modes.update(np.unique(np.sign(values[:, 2])).tolist())
                        actual = values[:, :2].sum(dtype=np.float64) / THREADS
                        self.assertAlmostEqual(actual / (gain * expected), 1, delta=0.006)
        self.assertEqual(modes, {-1.0, 1.0})
