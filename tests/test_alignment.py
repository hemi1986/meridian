"""Camera recovery from a labelled image. Markers are independent of set camera keys."""

import itertools
from math import atan, degrees, radians, tan
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation
from test_engine import Sandbox

from meridian.alignment import CameraFit, measure
from meridian.coverage import Intent
from meridian.director import compose
from meridian.io import HOME, read, write_yaml
from meridian.motion import Lens
from meridian.resection import solve
from meridian.spec import Camera

SIZE = (1920, 1080)


def project(camera, point, size=SIZE):
    u, v, z = camera.project(point, size[0] / size[1])
    assert z > 0
    return [u * size[0] - 0.5, v * size[1] - 0.5]


def source(model, frame=9, plane=False):
    pose = model.rig.matrices(frame)
    # Independent reference, unrelated to the lens in the given scene.
    key = dict(eye=[3.5, 2.1, 5.1], aim=[0.04, -0.075, 0.07], roll=19.3, fov=48.2)
    ref = Camera(keys=[dict(t=0, **key), dict(t=1, **key)])
    lens = Lens(ref).sample(0, "photo", frame, {})
    points = []
    for i, xyz in enumerate(
        itertools.product([-0.93, 1.1], [-0.65, 0.74], [0.16] if plane else [-0.21, 0.17])
    ):
        m = pose["housing"]
        xy = project(lens, m[:3, :3] @ xyz + m[:3, 3])
        points.append(dict(id=f"corner{i}", pos=xyz, pixel=xy, on="housing"))
    marks = [("hand", [0.25, 0, 0.03]), ("glow", [-0.2, 0.35, 0])]
    for name, xyz in marks:
        m = pose[name]
        xy = project(lens, m[:3, :3] @ xyz + m[:3, 3])
        points.append(dict(id=name, on=name, pos=xyz, pixel=xy, check=True))
    example = dict(
        version=1, source="rcc5e7d959bcf", target="housing", frame=frame, max_error_px=1.5, points=points
    )
    if plane:
        example.update(fov=key["fov"])
    return lens, pose, example


class CameraRecovery(Sandbox):
    def setUp(self):
        super().setUp()
        self.story["objects"][0]["rot"] = [9, 32, -8]
        self.model = self.project()

    def test_position_lens_roll_and_anchored_camera_for_both_crops(self):
        lens, poses, doc = source(self.model)
        for portrait in (False, True):
            spec = CameraFit(**doc, format="9x16" if portrait else "16x9")
            result = measure(spec, poses, SIZE)
            self.assertTrue(result["ok"])
            self.assertLess(result["worst_check_px"], 1e-6)
            self.assertEqual((result["fit_count"], result["check_count"]), (8, 2))
            self.assertAlmostEqual(result["camera"].keys[0].roll, 19.3)
            self.assertAlmostEqual(result["input_lens"]["vertical_fov_deg"], 48.2)
            move = Intent(shot="shot-001", **result["framing"]).motion()
            for cam in (result["camera"], compose(move, portrait)):
                c = Lens(cam).sample(0, "probe", 9, poses)
                for key in ["eye", "right", "up", "ahead"]:
                    np.testing.assert_allclose(getattr(c, key), getattr(lens, key), rtol=0, atol=1e-8)
                for point in result["measurements"]:
                    xy = project(c, point["world"], result["crop_size"])
                    np.testing.assert_allclose(
                        np.array(xy) + (SIZE - result["crop_size"]) * 0.5, point["pixel"], rtol=0, atol=1e-6
                    )

    def test_planar_landmarks_require_the_known_lens(self):
        lens, poses, doc = source(self.model, plane=True)
        result = measure(CameraFit(**doc), poses, SIZE)
        self.assertTrue(result["input_lens"]["planar"])
        self.assertLess(result["worst_px"], 1e-6)
        np.testing.assert_allclose(result["input_lens"]["eye"], lens.eye, atol=1e-6)
        doc.pop("fov")
        for i in range(2):
            xyz = [0.02, i * 0.32, 0.16]
            m = poses["housing"]
            xy = project(lens, m[:3, :3] @ xyz + m[:3, 3])
            doc["points"].append(dict(id=f"mid{i}", on="housing", pos=xyz, pixel=xy))
        with self.assertRaisesRegex(ValueError, "planar"):
            measure(CameraFit(**doc), poses, SIZE)

    def test_planar_landmarks_work_in_every_position(self):
        corners = np.array([[-0.93, -0.65, 0], [-0.93, 0.74, 0], [1.1, -0.65, 0], [1.1, 0.74, 0]])
        focal = SIZE[1] / 2 / tan(radians(24.1))
        for seed in range(40):
            with self.subTest(seed=seed):
                rng = np.random.default_rng(seed)
                world = corners @ Rotation.random(random_state=seed).as_matrix().T + rng.normal(size=3)
                view = Rotation.from_euler("xyz", rng.uniform(-50, 50, 3), degrees=True).as_matrix()
                eye = world.mean(axis=0) - view.T @ [0, 0, 6]
                seen = (world - eye) @ view.T
                pixels = seen[:, :2] / seen[:, 2:] * focal + (np.array(SIZE) - 1) / 2
                found = solve(world, pixels, SIZE, 1.5, 48.2)
                np.testing.assert_allclose(found["eye"], eye, atol=1e-6)

    def test_outlier_detected_and_withheld_measurements_do_not_steer_the_lens(self):
        lens, poses, doc = source(self.model)
        doc["points"][-1]["pixel"][0] += 61
        result = measure(CameraFit(**doc), poses, SIZE)
        self.assertFalse(result["ok"])
        self.assertEqual(result["offenders"], ["glow"])
        self.assertAlmostEqual(result["worst_check_px"], 61)
        np.testing.assert_allclose(result["input_lens"]["eye"], lens.eye, atol=1e-6)
        doc["points"][-1]["pixel"][0] -= 61
        doc["points"][4]["pixel"][1] += 92
        a, b = [measure(CameraFit(**doc), poses, SIZE) for _ in range(2)]
        self.assertEqual(a["offenders"], ["corner4"])
        self.assertLess(a["worst_check_px"], 1)
        np.testing.assert_array_equal(a["input_lens"]["eye"], b["input_lens"]["eye"])

    def test_source_geometry_checks(self):
        _, poses, doc = source(self.model)
        for item, reason in [
            ({"on": "floor:hole"}, "unknown"),
            ({"pixel": [1920, 20]}, "outside"),
            ({"pos": doc["points"][1]["pos"]}, "different position"),
            ({"id": "glow"}, "distinct"),
        ]:
            with self.subTest(item=item), self.assertRaisesRegex(ValueError, reason):
                spec = doc.copy()
                spec["points"] = [dict(doc["points"][0], **item), *doc["points"][1:]]
                measure(CameraFit(**spec), poses, SIZE)

    def test_cli_writes_only_accepted_keys_and_does_not_copy_the_study(self):
        self.cli(0, "schema", "camera-fit")
        ref = self.cli(
            0,
            "ref-add",
            self.root,
            HOME / "docs/lark.png",
            "--role",
            "camera",
            "--origin",
            "authored",
            "--credit",
            "Meridian",
            "--use",
            "Lens and roll",
            "--bind",
        )
        _, _, doc = source(self.model)
        self.assertEqual(set(ref["scene_references"]), {doc["source"]})
        spec = self.root / "fit.yaml"
        out = self.root / "result"
        write_yaml(spec, doc)
        result = self.cli(0, "camera-fit", self.root, spec, "--out", out)
        self.assertTrue(Path(result["camera"]).is_file())
        self.assertEqual(read(Path(result["framing"]))["arc"], 0)
        self.assertFalse(list(out.rglob("*.png")))
        html = (out / "Fit.html").read_text("utf8")
        self.assertIn("../assets/references/", html)
        self.assertNotIn(self.root.as_uri(), html)
        self.cli(2, "camera-fit", self.root, spec, "--out", out)
        doc["points"][-1]["pixel"][1] -= 42
        write_yaml(spec, doc)
        result = self.cli(3, "camera-fit", self.root, spec, "--out", self.root / "retry")
        self.assertTrue(Path(result["viewer"]).is_file())
        self.assertNotIn("camera", result)
        self.assertFalse((self.root / "retry/camera.yaml").exists())
        self.assertFalse((self.root / "retry/framing.yaml").exists())
        (self.root / ref["file"]).write_bytes(b"invalid")
        self.cli(2, "camera-fit", self.root, spec, "--out", self.root / "changed")

    def test_known_camera_lens_adjusts_vertical_field_for_centre_crop(self):
        _, poses, doc = source(self.model)
        for item in doc["points"]:
            item["pixel"][1] += 100
        out = measure(CameraFit(**doc), poses, (1920, 1280))
        self.assertAlmostEqual(
            out["input_lens"]["vertical_fov_deg"], degrees(2 * atan(1280 / 1080 * tan(radians(48.2 / 2))))
        )
        self.assertAlmostEqual(out["camera"].keys[0].fov, 48.2)
