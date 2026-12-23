"""Keep private pilot inputs out of the studio and require a paired, traceable cut."""

import hashlib
from zipfile import ZipFile

from test_engine import Sandbox

from meridian.io import checksum, read, write, write_json, write_yaml
from tools.package import PUBLIC_MEDIA, check_links, check_media, cs_files, pack, studio_files


class Distribution(Sandbox):
    def handoff(self, slug="orbital", shots=1):
        root = self.root / f"{slug}-{shots}"
        project = root / "projects" / slug
        write_yaml(project / "project.yaml", dict(slug=slug))
        for rel in [
            "credits.json",
            "local/motion/MeridianPlate.tsx",
            "local/motion/manifest.ts",
            "local/motion/index.ts",
        ]:
            write(root / rel, "placeholder")
        for rel in [
            "characters.yaml",
            "style.yaml",
            "timing.json",
            "audio/song.wav",
            f"studio/receipts/{slug}.json",
            f"studio/receipts/{slug}-9x16.json",
        ]:
            write(project / rel, "test")
        board = []
        for i in range(1, shots + 1):
            name = f"shot-{i:03d}"
            stem = f"assets/footage/{slug}-{name}"
            files = dict(clip=stem + ".mp4", portrait=stem + "-9x16.mp4")
            for filename in files.values():
                write(project / filename, "test")
                write((project / filename).with_suffix(".source.md"), "source")
            board.append(
                dict(id=name, source="motion", motion=dict(component="MeridianPlate", local=files))
            )
        write_yaml(project / "storyboard.yaml", dict(shots=board))
        mapping = {
            path.relative_to(root).as_posix(): checksum(path) for path in root.rglob("*") if path.is_file()
        }
        write_json(root / "handoff.json", dict(files=mapping))
        return root

    def test_studio_only(self):
        files = studio_files()
        self.assertIn("meridian/shaders/plate.frag", files)
        self.assertIn("meridian/skin.py", files)
        self.assertIn("docs/Figuren.md", files)
        for name in (
            "docs/lark.png",
            "docs/LastStop.md",
            "docs/Abnahme.md",
            "docs/Kameraprobe.md",
            "docs/Rohbau.md",
            "docs/Setbesuch.md",
            "docs/See.md",
            "fixtures/shore/Storyboard.md",
            "fixtures/shore/Beobachtungen.json",
            "fixtures/shore/Credits.json",
            "meridian/checklist.py",
            "meridian/mirror.py",
            "meridian/pathmap.py",
            "meridian/ruler.py",
            "meridian/blockout.py",
            "meridian/shelter.py",
            "fixtures/laststop/shelter.yaml",
            "fixtures/laststop/focus.yaml",
            "fixtures/laststop/cashier.yaml",
            "meridian/tour.py",
            "meridian/viewer/tour.html",
            "meridian/viewer/tour.js",
            "meridian/viewer/tour.glsl",
            "meridian/viewer/tour.css",
            "meridian/viewer/blockout.html",
            "meridian/viewer/blockout.js",
            "meridian/viewer/blockout.css",
            "fixtures/laststop/blockout.yaml",
            "fixtures/laststop/lights.yaml",
            "meridian/passage.py",
            "fixtures/laststop/passage.yaml",
            "fixtures/laststop/return.yaml",
            "docs/Requisiten.md",
            "fixtures/laststop/Storyboard.md",
            "fixtures/laststop/board.yaml",
            "fixtures/laststop/proof.yaml",
            "fixtures/laststop/camera-fit.yaml",
            "tools/laststop.py",
            "tools/make_oiler.py",
            "meridian/alignment.py",
            "meridian/resection.py",
            "meridian/dressing.py",
            "meridian/forge.py",
            "meridian/rain.py",
            "meridian/generators/layby.py",
            "meridian/shaders/wet.glsl",
            "meridian/briefing.py",
            "meridian/proof.py",
            "docs/Nordkai.md",
            "docs/Fundus.md",
            "tools/nordkai.py",
            "tools/postrad.py",
            "tools/early-compare.yaml",
            "tools/nordkai-compare.yaml",
            "fixtures/nordkai/early.yaml",
            "fixtures/nordkai/studio/prefabs/postrad.yaml",
            "meridian/generators/rail.py",
            "meridian/generators/grove.py",
            "meridian/generators/frontage.py",
            "meridian/score.py",
            "meridian/shaders/motion.glsl",
            "meridian/shaders/proxy.vert",
            "meridian/shaders/proxy.frag",
            "meridian/indexer.py",
            "meridian/viewer/indexer.html",
            "meridian/viewer/indexer.css",
            "meridian/viewer/indexer.js",
            "meridian/viewer/compare.html",
            "meridian/viewer/compare.css",
            "meridian/viewer/compare.js",
            "meridian/viewer/compare.measure.js",
            "meridian/measure.py",
            "tests/test_measure.py",
            "tests/test_photo_layout.py",
            "tests/measure.mjs",
            "meridian/photo_layout.py",
            "docs/Bildpositionen.md",
        ):
            self.assertIn(name, files)
        self.assertFalse(any(name.endswith((".mp4", ".mplate")) for name in files))
        self.assertFalse(any(".work/" in name or ".meridian/" in name for name in files))
        self.assertIn("LICENSE", files)
        self.assertIn("schemas/coreslopper/LICENSE", files)

    def test_storyboards_linked_from_the_manual_are_packaged(self):
        items = studio_files()
        items.pop("fixtures/nah/Lesesaal.md")
        with self.assertRaisesRegex(ValueError, "fixtures/nah/Lesesaal.md"):
            check_links(items)
        # Relative paths in a skill or a nested manual must resolve inside
        # the portable set, including links to a directory of examples.
        doc = self.root / "manual.md"
        write(doc, "[files](../fixtures) [details](../fixtures/test%20story.md#scene)")
        check_links({"docs/manual.md": doc, "fixtures/test story.md": doc})
        with self.assertRaisesRegex(ValueError, "test story.md"):
            check_links({"docs/manual.md": doc, "fixtures/test.md": doc})

    def test_public_archive_roundtrip(self):
        items = studio_files()
        output = self.root / "archive.zip"
        pack(items, "studio", output)
        with ZipFile(output) as z:
            self.assertEqual(len(z.namelist()), len(items) + 1)
            for name in PUBLIC_MEDIA:
                self.assertEqual(hashlib.sha256(z.read("studio/" + name)).hexdigest(), PUBLIC_MEDIA[name])
            index = z.read("studio/SHA256SUMS.txt").decode("utf-8").splitlines()
            self.assertEqual(index, [f"{checksum(items[k])}  {k}" for k in sorted(items)])

    def test_release_refuses_replaced_and_extra_media(self):
        files = studio_files()
        other = self.root / "other.wav"
        other.write_bytes(b"unreviewed")
        with self.assertRaisesRegex(ValueError, "unexpected release media"):
            check_media({**files, "projects/orbital/audio/other.wav": other})
        name = "projects/orbital/audio/song.wav"
        self.assertIn(name, PUBLIC_MEDIA)
        with self.assertRaisesRegex(ValueError, "unverified sample asset"):
            check_media({**files, name: other})

    def test_reproducible_overlay(self):
        src = self.root / "a.mplate"
        src.write_bytes(b"PK\x03\x04\x00\xaa")  # Opaque binary input at the archive layer.
        for name in ("a", "b"):
            result = pack({"a.mplate": src}, "studio", self.root / f"{name}.zip", "SHA256SUMS-EXAMPLE.txt")
            self.assertEqual(result["entries"], 2)
        self.assertEqual(checksum(self.root / "a.zip"), checksum(self.root / "b.zip"))
        with ZipFile(self.root / "b.zip") as z:
            self.assertEqual(z.read("studio/a.mplate"), src.read_bytes())
            self.assertNotIn("studio/SHA256SUMS.txt", z.namelist())
            self.assertEqual(
                z.read("studio/SHA256SUMS-EXAMPLE.txt").decode(), checksum(src) + "  a.mplate\n"
            )

    def test_pilot_handoff(self):
        for count in [5, 1]:
            slug = "orbital"
            root = self.handoff(slug, count)
            files = cs_files(root, slug)
            self.assertEqual(len([k for k in files if k.endswith(".mp4")]), 2 * count)
            write(root / "credits.json", "changed")
            with self.assertRaisesRegex(ValueError, "handoff changed"):
                cs_files(root, slug)

    def test_no_stray_or_single_cut(self):
        root = self.handoff()
        info = root / "handoff.json"
        data = read(info)
        data["files"]["projects/orbital/private.mp4"] = hashlib.sha256(b"other").hexdigest()
        write_json(info, data)
        with self.assertRaisesRegex(ValueError, "unexpected"):
            cs_files(root, "orbital")
        data["files"].pop("projects/orbital/private.mp4")
        data["files"].pop("projects/orbital/assets/footage/orbital-shot-001-9x16.mp4")
        write_json(info, data)
        with self.assertRaisesRegex(ValueError, "incomplete"):
            cs_files(root, "orbital")
