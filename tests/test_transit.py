"""Cross-cut regression checks for the station, lenses and portable scenery."""

import unittest
from unittest.mock import Mock, patch

import numpy as np

from meridian import geo
from meridian.catalog import recipe
from meridian.director import compose
from meridian.generators import finishes, grove
from meridian.io import HOME, read
from meridian.light import bake_cards, card_data
from meridian.motion import BehindLens, Rig, focus_distance, pose, rigid
from meridian.pacing import gpu_work, limit_gpu
from meridian.render import visible_panes
from meridian.score import Score
from meridian.spec import Camera, Focus, Pane, Panel, Scene, Shot, Travel
from meridian.staging import animate
from meridian.venue import Venue, expand
from tools.postrad import blueprint

EXAMPLE = HOME / "fixtures/nordkai"


def geometry(name, seed=4703, **args):
    part = recipe(name + "@1")
    return geo.build(part.build, seed, **part.schema(**args).model_dump())


def terminal():
    score = Score.model_validate(read(EXAMPLE / "arrival.yaml"))
    board, rows, report, _ = score.resolve(EXAMPLE)
    hall = Venue.model_validate(read(EXAMPLE / "hall.yaml"))
    objects, groups = expand(hall, EXAMPLE)
    animated, closing = animate(objects, rows, groups, {})
    shots = [
        Shot(
            id=s.shot,
            note=s.note,
            frames=s.frames,
            camera=compose(s.motion()),
            portrait=compose(s.motion(), True),
        )
        for s in board.shots
    ]
    scene = Scene(
        version=1,
        id="terminal",
        title=score.title,
        seed=hall.seed,
        fps=score.fps,
        environment=hall.environment,
        objects=animated,
        shots=shots,
    )
    return Rig(scene), report, closing


class Motion(unittest.TestCase):
    def test_two_worlds_and_bicycle_blueprint(self):
        source = EXAMPLE / "studio/prefabs/postrad.yaml"
        self.assertEqual(source.read_text(encoding="utf-8"), blueprint())
        score = Score.model_validate(read(EXAMPLE / "early.yaml"))
        board, _, info, _ = score.resolve(EXAMPLE)
        self.assertEqual(info["frames"], 151)
        self.assertEqual([x.frames for x in board.shots], [37, 38, 37, 39])
        self.assertEqual([x["film"][0] for x in info["cuts"]], [0, 37, 75, 112])
        self.assertEqual(info["marks"]["dawn"]["frame"], 75)
        self.assertEqual(info["actions"][0]["local"], [5, 12])
        for world, landmark in (("shop", "power-001-switch"), ("plaza", "post-001-address")):
            venue = Venue.model_validate(read(EXAMPLE / score.sets[world]))
            objects, _ = expand(venue, EXAMPLE)
            ids = {x.id for x in objects}
            self.assertIn(landmark, ids)
            self.assertEqual(len(objects), len(ids))

    def test_arrival(self):
        rig, info, closing = terminal()
        self.assertEqual((info["frames"], info["beats"]), (300, 20))
        self.assertEqual([x["film"][0] for x in info["cuts"]], [0, 30, 90, 135, 210, 255])
        self.assertEqual(info["marks"]["halt"]["frame"], 120)
        self.assertEqual(info["cuts"][4]["focus_film"], [214, 244])
        self.assertEqual(closing["left"].pos, (-0.665, 0, 0))
        self.assertEqual(closing["right"].pos, (0.665, 0, 0))
        self.assertEqual(len([s for s, _ in rig.panes if s.attach == "left"]), 3)
        self.assertEqual(len([s for s, _ in rig.panes if s.attach == "vault"]), 34)
        for t in (0, 59.75, 90, 119.9, 120, 165, 240):
            m = rig.matrices(t)
            advanced = 15 * (1 - max(0, 1 - t / 120) ** 2)
            np.testing.assert_allclose(m["motor"][:3, 3], [0, -1.1, advanced - 15], atol=1.0e-10)
            np.testing.assert_allclose(m["wheel-2"][:3, :3], geo.RX(advanced / 0.45), atol=1.0e-10)
            self.assertAlmostEqual(m["motor:sill"][1, 3], 0.0)
        m = rig.matrices(120)
        for hand in ("hand:tip", "second:tip"):
            self.assertAlmostEqual(m[hand][1, 3] - m["clock"][1, 3], 0.429)
        for t, opening in [(149.999, 0), (150, 0), (165, 0.665), (180, 1.33), (299, 1.33)]:
            m = rig.matrices(t)
            self.assertAlmostEqual(m["left"][2, 3] - m["right"][2, 3], opening)

    def test_stationary_base_and_rack_are_seekable_in_both_formats(self):
        rig, _, _ = terminal()
        for tall in (False, True):
            a = rig.camera(30, tall)
            b = rig.camera(89, tall)
            np.testing.assert_allclose(a.eye, b.eye, atol=1.0e-9)
            self.assertGreater(np.linalg.norm(a.aim - b.aim), 6.0)
            self.assertGreater(a.focus, b.focus)
            end = rig.camera(244, tall)
            start = rig.camera(214, tall)
            self.assertLess(start.focus + 2, end.focus)
            h = rig.matrices(244)["bag:handle"][:3, 3]
            self.assertAlmostEqual(end.focus, (h - end.eye) @ end.ahead)
            np.testing.assert_array_equal(end.eye, rig.camera(244, tall).eye)

    def test_focus_interpolates_optical_power_independent_of_framing(self):
        pull = Focus(source="a", target="b", window=Travel(start=0.25, end=0.75))
        m = {"a": rigid([1, 4, 1]), "b": rigid([3, 5, 4])}
        for t, f in ((0, 1), (0.25, 1), (0.5, 1.6), (0.75, 4), (1, 4)):
            self.assertAlmostEqual(focus_distance(pull, t, m, geo.O, geo.Z, 2.0), f)
        with self.assertRaises(BehindLens):
            focus_distance(pull, 0.5, m, geo.O, -geo.Z, 2.0)
        keys = [dict(t=i, eye=(0, 0, 0), aim=(0, 0, 1), fov=41, focus_m=2) for i in [0, 1]]
        with self.assertRaisesRegex(ValueError, "exclusively"):
            Camera(keys=keys, focus=pull)
        with self.assertRaisesRegex(ValueError, "eye_on"):
            Camera(keys=keys, lock_eye_at=0.5)
        for value in ([-0.01, 2], [0, 0], [1, 1.00001], [0, 9]):
            doc = read(EXAMPLE / "arrival.yaml")
            doc["shots"][4]["focus_beats"] = value
            with self.assertRaises(ValueError):
                Score.model_validate(doc).resolve(EXAMPLE)

    def test_local_lights_follow_their_mount_and_do_not_burn_into_the_platform(self):
        rig, _, _ = terminal()
        lamps = rig.scene.environment.panels
        inside = [p for p in lamps if p.attach == "motor"]
        self.assertTrue(inside)
        self.assertTrue(all(x in list(bake_cards(lamps, rig, "motor")) for x in inside))
        self.assertTrue(all(x not in list(bake_cards(lamps, rig, "@world")) for x in inside))
        self.assertTrue(any(x.attach == "kiosk" for x in bake_cards(lamps, rig, "@world")))
        for t in [0, 48.25, 172]:
            m = rig.matrices(t)
            cards = card_data(inside, np.eye(4), m)
            np.testing.assert_allclose(cards[0, 0, :3], m["motor"][:3, 3] + [0, 3.088, 0], atol=1e-6)
            fixed = card_data(inside, m["motor"], m)
            np.testing.assert_allclose(fixed[0, 0, :3], [0, 3.088, 0], atol=1e-6)
        lamp = Panel(attach="swivel", pos=(1, 0, 0), aim=(1, 0, 1), size=(0.1, 0.4), radiance=(1, 2, 3))
        m = rigid([0, 0.5, 0], geo.RZ(np.pi / 2))
        t = card_data([lamp], np.eye(4), {"swivel": m})
        np.testing.assert_allclose(t[0, 0, :3], [0, 1.5, 0], atol=1e-7)
        self.assertAlmostEqual(abs(t[0, 1, 1]), 0.1)
        self.assertAlmostEqual(abs(t[0, 2, 0]), 0.4)
        with self.assertRaisesRegex(ValueError, "panel mount"):
            Rig(
                rig.scene.model_copy(
                    update={"environment": rig.scene.environment.model_copy(update={"panels": [lamp]})}
                )
            )


class Workshop(unittest.TestCase):
    def test_leaves_vary_with_seed_and_rest_above_the_floor(self):
        examples = {"ground.leaves": dict(count=35), "street.tree": dict(leaves=30, grate=False)}
        for name, config in examples.items():
            a, fa = geometry(name, seed=7, **config)
            b, fb = geometry(name, seed=7, **config)
            c, _ = geometry(name, seed=8, **config)
            np.testing.assert_array_equal(a, b)
            np.testing.assert_array_equal(fa, fb)
            self.assertFalse(np.array_equal(a, c))
            self.assertEqual(
                int((a[:, 11] == grove.LEAF).sum()), 9 * config.get("count", config.get("leaves"))
            )
            self.assertTrue((a[a[:, 11] == grove.LEAF, 1] > 0).all())
        bare, _ = geometry("street.tree", leaves=0)
        self.assertIn(grove.BARK, bare[:, 11])
        self.assertNotIn(grove.LEAF, bare[:, 11])
        with self.assertRaisesRegex(ValueError, "first fork"):
            geometry("street.tree", height=4.2, clearance=3.0)

    def test_storefront_alignment_and_closed_display(self):
        row = recipe("city.shops@1")
        for cfg in [dict(bays=3, names=["WEST", "OST"]), dict(closed=[1, 1]), dict(closed=[3])]:
            with self.assertRaises(ValueError):
                row.schema.model_validate(cfg)
        args = row.schema(closed=[1])
        glass = list(row.glazing(args, "shops"))
        points = row.anchors(args)
        self.assertEqual(len(glass), 2)
        for pane, i in zip(glass, [0, 2]):
            self.assertEqual(pane.attach, "shops")
            self.assertAlmostEqual(pane.pos[0], points[f"display-{i}"].pos[0])
            self.assertLess(points[f"door-{i}"].pos[0], pane.pos[0] - pane.size[0] * 0.5)
        curve, _ = geometry(
            "kit.cable", points=[[0, 0, 0], [0.28, 0.074, 0], [0.43, 0, 0]], radius=0.009, surface="leather"
        )
        self.assertEqual(set(curve[:, 11]), {finishes.LEATHER})

    def test_city_kit_contact_normals_and_mesh_identity(self):
        names = (
            "city.block",
            "city.shops",
            "street.tree",
            "street.planter",
            "street.bench",
            "street.bin",
            "street.kiosk",
            "press.paper",
            "luggage.case",
            "luggage.cart",
        )
        for name in (
            *names,
            "street.clock",
            "street.second",
            "ground.leaves",
            "street.sign",
            "rail.track",
            "rail.leaves",
            "rail.motor",
            "rail.axle",
            "hall.vault",
            "hall.suspension",
            "rail.platform",
        ):
            with self.subTest(asset=name):
                v, f = geometry(name)
                a, b, c = v[f, :3].transpose(1, 0, 2)
                sign = np.einsum("ij,ij->i", np.cross(b - a, c - a), v[f, 3:6].mean(1))
                self.assertGreaterEqual(sign.min(), -1.0e-10)
                if name in names:
                    self.assertAlmostEqual(float(v[:, 1].min()), 0.0, places=6)
        for k in ("street.kiosk", "rail.track", "luggage.case"):
            options = dict(length=4) if k == "rail.track" else {}
            a, af = geometry(k, **options)
            b, bf = geometry(k, **options)
            np.testing.assert_array_equal(a, b)
            np.testing.assert_array_equal(af, bf)

    def test_gauge_and_seats(self):
        track, _ = geometry("rail.track", length=5)
        right = track[(track[:, 1] == 0) & (track[:, 0] > 0), 0]
        self.assertAlmostEqual(2 * right.min(), 1.435, places=5)
        q, _ = geometry("rail.platform", length=4)
        d, _ = geometry("rail.platform", length=4, wet=False)
        self.assertIn(finishes.PAVER, d[:, 11])
        self.assertIn(finishes.QUAY, q[:, 11])
        self.assertLess(float(q[:, 1].min()), -1.42)
        cart, _ = geometry("luggage.cart")
        deck = recipe("luggage.cart@1")
        height = deck.anchors(deck.schema())["deck"].pos[1]
        self.assertGreater((np.abs(cart[:, 1] - height) < 1.0e-5).sum(), 28)
        self.assertRaises(ValueError, recipe("street.clock@1").schema, minute=60)
        self.assertRaises(ValueError, recipe("street.sign@1").schema, label="<>")
        self.assertRaises(ValueError, recipe("city.block@1").schema, floors=33)
        self.assertRaises(ValueError, recipe("street.sign@1").schema, height=1.2, arrow="right", width=0.46)
        self.assertRaises(ValueError, recipe("rail.track@1").schema, length=10000)

    def test_glass_crossing_the_view_with_corners_outside(self):
        vault = recipe("hall.vault@1")
        self.assertEqual(len(list(vault.glazing(vault.schema(windows=False), "hall"))), 14)
        specs = [Pane(size=(0.5, 0.5), pos=(i, 0, 0)) for i in range(-4, 5)]
        specs.append(Pane(size=(9, 4), attach="ceiling"))
        layers = list(
            visible_panes([(s, pose(s)) for s in specs], {"ceiling": rigid([0.5, 0, 0.2])}, np.eye(4))
        )
        self.assertEqual([x.pos[0] for x, m in layers], [-1.0, 0.0, 1.0, 0.0])
        np.testing.assert_array_equal(layers[-1][1][:3, 3], [0.5, 0, 0.2])


class Scheduling(unittest.TestCase):
    def test_duty_limit_does_not_change_default_and_survives_an_exception(self):
        ctx = Mock()
        with (
            patch("meridian.pacing.time.perf_counter", side_effect=[1.0, 1.06, 2.0, 2.01]),
            patch("meridian.pacing.time.sleep") as wait,
        ):
            with self.assertRaisesRegex(ValueError, "cancelled"):
                with limit_gpu(40):
                    with gpu_work(ctx):
                        pass
                    with limit_gpu(100), gpu_work(ctx):
                        pass
                    with gpu_work():
                        pass
                    raise ValueError("cancelled")
            with gpu_work(ctx):
                pass
            ctx.finish.assert_called_once()
            self.assertEqual(wait.call_count, 2)
            self.assertAlmostEqual(wait.call_args_list[0].args[0], 0.09)
            self.assertAlmostEqual(wait.call_args_list[1].args[0], 0.015)
        for bad in (0, -1, None, 101, True, 35.8):
            with self.assertRaises(ValueError), limit_gpu(bad):
                pass
