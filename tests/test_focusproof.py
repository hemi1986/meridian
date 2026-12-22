"""Cross-check focus proposals, physical lens units, independent views and honest failures."""

from copy import deepcopy

import numpy as np
from test_engine import Sandbox

from meridian.io import read, write_yaml
from meridian.proof import FocusTest, focus_error, review
from meridian.render import optics


class Focus(Sandbox):
    def setUp(self):
        super().setUp()
        self.lens = dict(
            keys=[dict(t=t, eye=[0, 0, 2], aim=[0, 0, 0], fov=36) for t in (0, 1)],
            iris_mm=35,
            focus=dict(source="hand", target="housing"),
        )
        self.other = deepcopy(self.lens)
        self.other["iris_mm"] = 0
        self.story["shots"] = [
            dict(
                id="lens",
                note="Pull from hand to housing",
                frames=24,
                camera=self.lens,
                portrait=self.other,
            )
        ]
        self.cfg = self.root / "focus.yaml"

    def run_lens(self, tests, out=None):
        self.project()
        write_yaml(self.cfg, dict(version=1, fps=24, frames=24, cuts=[], checks=tests))
        doc = review(self.root, self.cfg, phase="motion", out=out)
        return read(out / "proof.json") if out else doc

    def test_defocus_is_the_diameter_between_opposite_aperture_rays(self):
        p = self.project()
        rule = FocusTest(kind="focus", id="lens", target="gauge", start=0, stop=24, maximum=8)
        cam = p.rig.camera(10)
        for z in [1.01, cam.focus, 3.2, 15.0]:
            for dx in [-0.08, 0, 0.18]:
                pose = np.eye(4)
                pose[:3, 3] = cam.eye + z * cam.ahead + dx * cam.right
                for width, height in [(1920, 1080), (1080, 1920), (768, 432)]:
                    rule.height = height
                    observed = focus_error(rule, cam, {"gauge": pose})
                    for axis in np.eye(2):
                        pt = []
                        for side in (-1, 1):
                            _, matrix, _ = optics(cam, width, height, [0, 0], side * axis)
                            projected = matrix @ pose[:, 3]
                            pt.append([width, height] * projected[:2] * 0.5 / projected[3])
                        self.assertAlmostEqual(observed, np.linalg.norm(pt[0] - pt[1]), places=9)

    def test_missing_and_unreachable_subjects(self):
        p = self.project()
        rule = FocusTest(kind="focus", id="lens", target="gauge", start=0, stop=1, minimum=1)
        cam = p.rig.camera(1)
        with self.assertRaisesRegex(ValueError, "unknown focus anchor"):
            focus_error(rule, cam, {})
        pose = np.eye(4)
        pose[:3, 3] = cam.eye - cam.ahead
        with self.assertRaisesRegex(ValueError, "behind"):
            focus_error(rule, cam, {"gauge": pose})
        with self.assertRaises(ValueError):
            FocusTest(kind="focus", id="lens", target="object", start=0, stop=2, height=0, minimum=1)

    def test_good_focus_pull_and_the_pinhole_negative_control(self):
        front = dict(
            id="hand", target="hand", kind="focus", start=0, stop=24, sequence=[0, 1], threshold=2.0
        )
        back = dict(
            id="housing", target="housing", kind="focus", start=0, stop=24, sequence=[1, 0], threshold=2.0
        )
        err = dict(
            id="metric",
            target="housing",
            kind="focus",
            metric="plane_error_m",
            start=0,
            stop=1,
            minimum=0.381,
            maximum=0.383,
        )
        good = self.run_lens([front, back, err], self.root / "proof")
        self.assertTrue(good["verified"], good["failed"])
        self.assertEqual(good["checks"][0]["samples"][0], 0)
        self.assertEqual(good["checks"][1]["samples"][-1], 0)
        # A tiny footprint can mean an almost closed iris, with no perceptible effect.
        bad = self.run_lens([dict(front, portrait=True), dict(err, portrait=True)])
        self.assertEqual(bad["failed"], ["hand"])
        self.assertIn("iris_mm", bad["checks"][0]["advice"])
        self.assertTrue(all(v == 0 for v in bad["checks"][0]["samples"]))
        self.assertTrue(bad["inspect"])
