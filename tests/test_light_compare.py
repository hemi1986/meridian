import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

from meridian.io import checksum, read, write_json
from tools.light_compare import compare
from tools.light_study import CENTRE, FRAMES, LIGHTS, witnesses


def build(root):
    data = dict(
        valid=True,
        chart=dict(camera_sha256=dict.fromkeys(LIGHTS, "same-camera")),
        frames_compared=list(CENTRE),
        results={},
    )
    for light in LIGHTS:
        files = data["results"][light] = {}
        for mode, indices, samples in [("move", range(FRAMES), 4), ("reference", CENTRE, 16)]:
            folder = root / light / mode
            folder.mkdir(parents=True)
            pic = folder / "000.png"
            Image.new("RGB", (256, 144), (26, 45, 56)).save(pic)
            code = pic.read_bytes()
            p = folder / "test.npz"
            np.savez_compressed(p, **{k: np.full((len(v), 2), 0.18) for k, v in witnesses().items()})
            raw = p.read_bytes()
            rows = []
            for i in indices:
                (folder / f"{i:03}.png").write_bytes(code)
                if i in CENTRE:
                    (folder / f"{i:03}.npz").write_bytes(raw)
                rows.append(
                    dict(
                        index=i,
                        key="test",
                        seconds=0.002,
                        png=checksum(pic),
                        readings=checksum(p),
                        chart=dict(gray=dict(median=0.18)),
                    )
                )
            files[mode] = dict(
                frames=rows,
                gpu=dict(name="synthetic"),
                settings=dict(samples=samples, height=144, gi="hybrid"),
            )
    write_json(root / "study.json", data)
    return root / "study.json"


class CompareStudies(unittest.TestCase):
    def test_self_compare_is_zero_and_replaced_proofs_are_detected(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            study = build(path / "run")
            out = path / "index.html"
            result = compare(study, study, out, label_a="</script><img src=x>")
            self.assertNotIn("</script><img", out.read_text(encoding="utf-8"))
            self.assertEqual(result["lights"]["soft"]["metrics"]["A"]["gray"]["temporal_log_rmse"], 0)
            self.assertEqual(result, read(path / "index.metrics.json"))
            page = out.read_text(encoding="utf-8")
            self.assertNotIn("/*DATA*/", page)
            self.assertNotIn("/*APP*/", page)
            self.assertNotIn("/*STYLES*/", page)
            tamper = study.parent / "sun/move/000.png"
            tamper.write_bytes(b"invalid")
            with self.assertRaisesRegex(ValueError, "altered"):
                compare(study, study, out)
            self.assertEqual(out.read_text(encoding="utf-8"), page)

    def test_different_camera_or_sample_count_is_not_a_comparison(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            a = build(path / "run")
            b = path / "run" / "variant.json"
            doc = read(a)
            doc["chart"]["camera_sha256"]["soft"] = "other"
            write_json(b, doc)
            with self.assertRaisesRegex(ValueError, "same geometry"):
                compare(a, b, path / "result.html")
            doc = read(a)
            doc["results"]["sun"]["reference"]["settings"]["height"] = 216
            write_json(b, doc)
            with self.assertRaisesRegex(ValueError, "sampling count"):
                compare(a, b, path / "result.html")
