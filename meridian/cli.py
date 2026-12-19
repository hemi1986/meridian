"""One JSON result on stdout, progress on stderr. No agent, service, or credential required."""

import argparse
import os
import sys
from pathlib import Path

from . import __version__
from .io import dumps, publish, write_json


class ArgumentError(ValueError):
    pass


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise ArgumentError(message)


PRESETS = {
    "draft": (360, 2, 64, 2048),
    "preview": (720, 4, 128, 4096),
    "master": (1080, 16, 256, 8192),
    "uhd": (2160, 16, 512, 8192),
}
RENDER = {"preview", "render", "resume", "status", "review", "run", "frame", "sheet"}
PROJECTS = {
    "produce": "Build an ordered multi-set cut, its films, player and CoreSlopper handoff.",
    "freeze": "Make an independent snapshot of resolved shots and referenced assets.",
    "validate": "Check authoring, mounts, lenses, references and optional storyboard.",
    "plan": "Print the shot list, object graph, reference roles and docking beats.",
    "references": "Verify local inputs and list study-only links. Never fetch a URL.",
    "ref-add": "Copy a local reference into the project. Return the typed role entry.",
    "compile": "Generate and cache geometry, an expanded scene, hashes and bounds.",
    "inspect": "Sample transforms, lens and docking states at an absolute frame.",
    "coverage": "Choose a sequence of camera pairs from staged geometry and shot intentions.",
    "scout": "Search collision-tested landscape and portrait camera moves using mesh visibility.",
    "bake": "Compute indirect light and ambient occlusion.",
    "check": "Test cameras and port mechanics for every frame.",
    "board": "Check linked footage targets against the CoreSlopper storyboard.",
    "suggest": "Show cuts and possible bindings for a CoreSlopper project.",
    "publish": "Stage verified clips and provenance locally for CoreSlopper.",
    "handoff": "Build a separate CoreSlopper project and local motion kit from verified renders.",
    "preview": "Render and inspect a contact sheet from selected frames.",
    "sheet": "Build a review sheet from existing verified frames.",
    "frame": "Render one PNG or a linear half-float OpenEXR.",
    "render": "Render missing frames. Encode a master and separate shots if complete.",
    "resume": "Same as render. Skip checksum-verified frames.",
    "review": "Report flat images, discontinuities, missing frames and corrupted files.",
    "status": "Count incomplete frames for a selected profile and edit.",
    "run": "Check, compile, bake, render, QA and deliver locally in a single pass.",
}


def parser():
    a = Parser(prog="studio", description="Meridian Studio · local 3D production")
    a.add_argument("--version", action="version", version=__version__)
    sub = a.add_subparsers(dest="command", required=True)

    def cmd(name, help):
        return sub.add_parser(name, help=help, description=help)

    c = cmd("doctor", "Verify dependencies, GPU and media tools.")
    c.add_argument(
        "--cpu", action="store_true", help="check the planning environment without opening OpenGL"
    )
    cmd("catalog", "List available versioned generators.")
    c = cmd("stage", "Build reusable locations and choose paired camera paths from a Meridian storyboard.")
    c.add_argument("storyboard", type=Path)
    target = c.add_mutually_exclusive_group(required=True)
    target.add_argument("--out", type=Path, help="new directory for the portable production")
    target.add_argument(
        "--plan-only", action="store_true", help="return the plan without writing a production"
    )
    c.add_argument("--match", type=Path, help="require recurring sets to match a prior stage.json")
    c.add_argument("--carry", action="store_true", help="start at the last storyboard poses in --match")
    c.add_argument("--cache", type=Path, help="optional shared CPU geometry cache")
    c = cmd("screen", "Generate a local review player with thumbnails, cameras and live docking data.")
    c.add_argument("spec", type=Path)
    c.add_argument("--out", type=Path, required=True)
    c = cmd("mix", "Add a matching PCM track to a silent MP4 without re-encoding picture.")
    c.add_argument("video", type=Path)
    c.add_argument("track", type=Path)
    c.add_argument("--out", type=Path, required=True)
    c.add_argument("--title")
    c.add_argument("--credit")
    c = cmd("pack-plate", "Pack an externally supplied straight-alpha PNG sequence with optional depth.")
    c.add_argument("color", type=Path)
    c.add_argument("--depth", type=Path)
    c.add_argument("--fps", type=float, required=True)
    c.add_argument("--out", type=Path, required=True)
    c = cmd(
        "inspect-plate",
        "Verify all frame checksums, decode each image and measure silhouette and depth ranges.",
    )
    c.add_argument("file", type=Path)
    c = cmd("study", "Probe local reference media. Optionally write a timestamped contact sheet.")
    c.add_argument("file", type=Path)
    c.add_argument("--window", type=float, nargs=2, metavar=("START", "END"))
    c.add_argument("--count", type=int, default=8)
    c.add_argument("--columns", type=int, default=4)
    c.add_argument("--cycle", action="store_true", help="omit a duplicated endpoint on a loop")
    c.add_argument("--out", type=Path)
    c = cmd("slots", "Inspect a CoreSlopper storyboard before creating the first 3D scene.")
    c.add_argument("project", type=Path)
    c.add_argument("--fps", type=int, help="only needed without project.yaml")
    cmd("describe", "Inspect one generator and its parameter schema.").add_argument("asset")
    c = cmd("schema", "Print a machine-readable input contract.")
    c.add_argument(
        "kind",
        choices=[
            "scene",
            "story",
            "stage",
            "venue",
            "effect",
            "assembly",
            "prefabs",
            "direction",
            "reference",
            "move",
            "coverage",
            "production",
            "plate",
        ],
        default="scene",
        nargs="?",
    )
    c = cmd("init", "Create a project in an empty destination.")
    c.add_argument("directory", type=Path)
    c.add_argument("--template", default="orbital")
    c = cmd("skills", "List agent skills or export to a project-local skills directory.")
    c.add_argument("--dest", type=Path)
    for k, help in PROJECTS.items():
        c = cmd(k, help)
        c.add_argument("project", type=Path, help="folder containing studio/scene.yaml, or scene YAML/JSON")
        c.add_argument("--cache", type=Path, help="optional shared cache")
        if k == "produce":
            c.add_argument(
                "--plan-only",
                action="store_true",
                help="resolve the cut and test geometry before drawing frames",
            )
            c.add_argument("--out", type=Path, help="new delivery directory, required for rendering")
            c.set_defaults(portrait=False)
        if k == "coverage":
            c.add_argument("--brief", type=Path, required=True, help="shot targets and framing intentions")
        if k in ("freeze", "handoff", "coverage"):
            c.add_argument("--out", required=True, type=Path)
        if k == "handoff":
            c.add_argument("--vertical", type=Path, help="directory with independent portrait clips")
            c.add_argument("--track", type=Path, help="optional exact-length PCM WAV")
        if k == "scout":
            c.add_argument("--shot", required=True)
            c.add_argument("--subject", required=True)
            c.add_argument(
                "--include", nargs="*", default=[], help="other object IDs considered part of the subject"
            )
            c.add_argument(
                "--mode", default="orbit", choices=["hold", "orbit", "cross", "crane", "approach", "depart"]
            )
            c.add_argument("--bias", nargs=3, type=float)
            for name, default in dict(
                radius=None, yaw=24.0, pitch=16.0, sweep=27.0, arc=100.0, fov=39.0, travel=0.42, fill=0.76
            ).items():
                c.add_argument("--" + name, type=float, default=default)
            c.add_argument("--out", type=Path, help="write a proposed take as a new YAML fragment")
            c.add_argument(
                "--variant", type=Path, help="freeze an independent project with the proposed lenses"
            )
        if k in ("inspect", "check", *RENDER):
            c.add_argument("--portrait", action="store_true")
        if k in ("inspect", "frame"):
            c.add_argument("--frame", type=int, required=True)
        if k in (
            "compile",
            "plan",
            "board",
            "suggest",
            "check",
            "frame",
            "preview",
            "render",
            "sheet",
            "resume",
            "run",
            "review",
        ):
            c.add_argument("--out", type=Path)
        if k in ("board", "publish", "suggest"):
            c.add_argument("--target", type=Path, help="CoreSlopper project folder")
        if k in ("publish", "handoff"):
            c.add_argument("--from", dest="delivery", type=Path, required=True)
        if k == "board":
            c.add_argument("--plates", action="store_true", help="use MeridianPlate for --new")
            c.add_argument(
                "--new", action="store_true", help="emit a compatible new storyboard instead of checking"
            )
        if k in ("check", "run", "produce"):
            c.add_argument("--strict", action="store_true")
        if k == "run":
            c.add_argument(
                "--stage-to",
                type=Path,
                help="also verify and stage silent SDR footage to this local CoreSlopper project",
            )
        if k == "bake":
            c.add_argument("--rays", type=int, default=128)
        if k in RENDER or k == "produce":
            c.add_argument("--profile", choices=PRESETS.keys(), default="preview")
            c.add_argument("--height", type=int, help="even short edge in pixels")
            c.add_argument("--samples", type=int, help="spatial/time samples per frame")
            c.add_argument("--rays", type=int, help="indirect paths per vertex, multiple of 64")
            c.add_argument("--atlas", type=int, choices=[1024, 2048, 4096, 8192])
            c.add_argument("--shutter", type=float, default=144.0)
            if k != "frame":
                c.add_argument(
                    "--hdr", action="store_true", help="also cache native HDR and deliver 10-bit HEVC PQ"
                )
            c.add_argument(
                "--gi",
                choices=["baked", "hybrid", "path"],
                default="hybrid",
                help="vertex bounce cache, contact refinement, or live diffuse paths",
            )
            c.add_argument("--no-reflections", action="store_true", help="use fast environment reflections")
            if k not in ("frame", "run", "produce"):
                c.add_argument(
                    "--frames", help="comma-separated numbers or first:stop[:step] with exclusive stop"
                )
                c.add_argument("--shots", help="comma-separated shot ids")
            if k in ("render", "resume", "run", "produce"):
                c.add_argument("--crf", type=int, default=15)
            if k in ("render", "resume", "run"):
                c.add_argument("--force", action="store_true", help="explicitly recompute selected frames")
            if k in ("preview", "sheet"):
                c.add_argument("--columns", type=int)
                c.add_argument("--cell", type=int, default=426)
        if k == "ref-add":
            c.add_argument("file", type=Path, nargs="?")
            c.add_argument("--title")
            c.add_argument(
                "--bind", action="store_true", help="also persist the role in studio/studies.json"
            )
            for name in ("role", "origin", "use", "credit"):
                c.add_argument("--" + name, required=True)
            c.add_argument("--rights", default="study", choices=["own", "licensed", "study", "project"])
            for name in ("model", "prompt", "url"):
                c.add_argument("--" + name)
            c.add_argument("--seed", type=int)
            c.add_argument("--window", type=float, nargs=2, metavar=("START", "END"))
    return a


def profile(args):
    from .render import Profile

    values = [
        getattr(args, k) if getattr(args, k) is not None else default
        for k, default in zip(("height", "samples", "rays", "atlas"), PRESETS[args.profile])
    ]
    return Profile(
        *values,
        shutter=args.shutter,
        portrait=args.portrait,
        reflect=not args.no_reflections,
        gi=args.gi,
        hdr=getattr(args, "hdr", False),
    )


def doctor(cpu=False):
    import platform
    from importlib.metadata import version

    import imageio_ffmpeg as ff

    report = dict(
        version=__version__,
        python=platform.python_version(),
        ffmpeg=ff.get_ffmpeg_version(),
        packages={
            k: version(k)
            for k in ("numpy", "Pillow", "scipy", "moderngl", "numba", "pydantic", "PyYAML", "jsonschema")
        },
    )
    if cpu:
        return dict(**report, gpu_checked=False)
    from .light import context

    c = context()
    try:
        return dict(
            **report,
            gpu=c.info["GL_RENDERER"],
            opengl=c.info["GL_VERSION"],
            ssbo_max=c.info["GL_MAX_SHADER_STORAGE_BLOCK_SIZE"],
        )
    finally:
        c.release()


def visual(p, a):
    from .delivery import RenderJob, frame_list, linear_exr, review_frames
    from .quality import photometry, spatial
    from .render import Renderer

    k = a.command
    opts = profile(a)
    out = getattr(a, "out", None)
    if k == "frame":
        p.rig.shot(a.frame)
        out = (out or p.cache / "stills" / f"{a.frame:06}.png").resolve()
        ext = out.suffix.lower()
        if ext not in (".png", ".exr"):
            raise ValueError("frame output must end in .png or .exr")
        with Renderer(p, opts) as engine:
            pic = engine.frame(a.frame, linear=ext == ".exr")
            if ext == ".exr":
                linear_exr(out, pic)
            else:
                with publish(out) as tmp:
                    pic.save(tmp)
        return dict(file=out, size=opts.size, frame=a.frame, linear=ext == ".exr")
    job = RenderJob(p, opts)
    ids = frame_list(p, getattr(a, "frames", None), getattr(a, "shots", None))
    if k in ("preview", "sheet") and not a.frames:
        review = set(review_frames(p))
        ids = [i for i in ids if i in review]
    if k == "status":
        missing = job.pending(ids)
        return dict(key=job.key, requested=len(ids), missing=len(missing), next=missing[:15])
    if k == "review":
        checks = photometry(job, ids)
        if out:
            write_json(out, checks)
        return checks
    if k in ("preview", "sheet"):
        report = {}
        if k == "preview":
            report = job.render(ids)
        elif job.pending(ids):
            raise ValueError("frames not ready, use preview with these settings")
        path = (out or job.delivery / "review.png").resolve()
        if path.suffix.lower() not in [".png", ".jpg", ".jpeg", ".webp"]:
            raise ValueError("sheet output needs an image extension")
        return dict(**report, sheet=job.sheet(ids, path, a.columns, a.cell), indices=ids)
    if k == "run":
        if a.stage_to:
            from .coreslopper import Board

            Board(a.stage_to, p.scene.fps).plan(p.scene, opts.size, portrait=opts.portrait)
        qc = spatial(p, a.portrait)
        if not qc["ok"] or (a.strict and qc["warnings"]):
            return dict(ok=False, stage="check", report=qc)
    report = job.render(ids, a.force)
    if len(ids) != p.scene.length:
        return dict(
            **report, complete=False, first=job.file(ids[0]), last=job.file(ids[-1]), cache=job.root
        )
    out = out or job.delivery / "deliver"
    if k == "run":
        checks = photometry(job, ids)
        if not checks["ok"] or (a.strict and checks["warnings"]):
            return dict(ok=False, stage="review", report=checks)
        write_json(out / "qa.json", dict(spatial=qc, photometry=checks))
        job.sheets(review_frames(p), out / "review.jpg")
    delivery = job.export(out, a.crf)
    if k == "run" and a.stage_to:
        from .coreslopper import stage

        delivery["staged"] = stage(p, out, a.stage_to)
    return dict(render=report, delivery=delivery, complete=True)


def execute(a):
    k = a.command
    if k == "doctor":
        return doctor(a.cpu)
    if k == "stage":
        from .staging import stage

        return stage(
            a.storyboard, a.out, plan_only=a.plan_only, cache=a.cache, match=a.match, carry=a.carry
        )
    if k == "screen":
        from .screen import screen

        return screen(a.spec, a.out)
    if k == "mix":
        from .sound import mix

        return mix(a.video, a.track, a.out, a.title, a.credit)
    if k in ("catalog", "describe"):
        from .catalog import ASSETS, recipe

        if k == "describe":
            return recipe(a.asset).describe()
        return dict(assets={name: g.doc for name, g in ASSETS.items()})
    if k == "pack-plate":
        from .plate import pack

        return pack(a.color, a.out, a.fps, a.depth)
    if k == "inspect-plate":
        from .plate import inspect_plate

        return inspect_plate(a.file)
    if k == "study":
        from .studies import study

        return study(a.file, a.out, a.window, a.count, a.columns, a.cycle)
    if k == "slots":
        from .coreslopper import Board
        from .director import suggest

        return suggest(None, Board(a.project, a.fps))
    if k == "schema":
        from .assembly import Assembly, Prefabs
        from .coverage import Brief
        from .director import Direction, Move, Story
        from .plate import Header
        from .production import Production
        from .spec import Emitter, Reference, Scene
        from .staging import Storyboard
        from .venue import Venue

        return dict(
            schema={
                "scene": Scene,
                "stage": Storyboard,
                "venue": Venue,
                "effect": Emitter,
                "story": Story,
                "assembly": Assembly,
                "prefabs": Prefabs,
                "direction": Direction,
                "move": Move,
                "reference": Reference,
                "coverage": Brief,
                "production": Production,
                "plate": Header,
            }[a.kind].model_json_schema()
        )
    if k in ("skills", "init"):
        from .workspace import create, skills

        return skills(a.dest) if k == "skills" else create(a.directory, a.template)
    if k == "produce":
        from .production import produce

        return produce(
            a.project, a.out, profile(a), a.crf, cache=a.cache, plan_only=a.plan_only, strict=a.strict
        )
    if k == "coverage":
        from .coverage import coverage

        return coverage(a.project, a.brief, a.out, a.cache)
    if k == "ref-add":
        from .workspace import ingest

        return ingest(a.project, a)
    from .project import Project

    p = Project(a.project, a.cache)
    if k in RENDER:
        return visual(p, a)
    if k == "scout":
        from .io import write_yaml
        from .scout import scout

        if a.out and a.out.exists():
            raise ValueError("use a new path for the camera proposal")
        keys = "shot subject mode radius bias include yaw pitch sweep arc fov travel fill".split()
        result = scout(p, **{key: getattr(a, key) for key in keys})
        if a.out and result["ok"]:
            write_yaml(a.out, result["take"])
            result["fragment"] = a.out
        if a.variant and result["ok"]:
            from .scout import save_variant

            result["variant"] = save_variant(p, result["take"], a.variant)
        return result
    if k == "validate":
        return dict(
            id=p.scene.id,
            source=p.identity,
            length=p.scene.length,
            objects=len(p.rig.ids),
            shots=len(p.scene.shots),
        )
    if k == "handoff":
        from .handoff import handoff

        return handoff(p, a.delivery, a.out, a.vertical, a.track)
    if k == "freeze":
        from .workspace import freeze

        return freeze(p, a.out)
    if k == "references":
        return dict(references=p.refs)
    if k == "plan":
        result = p.describe()
    elif k == "compile":
        result = p.manifest()
        scene = p.cache / "compiled" / (p.identity + ".scene.json")
        write_json(scene, p.scene)
        result["expanded"] = scene
    elif k == "check":
        from .quality import spatial

        result = spatial(p, a.portrait)
        if a.strict and result["warnings"]:
            result["ok"] = False
    elif k == "bake":
        from .light import Transport, context

        c = context()
        try:
            t = Transport(p, c)
            try:
                return t.bake(a.rays)
            finally:
                t.release()
        finally:
            c.release()
    elif k == "inspect":
        return p.rig.inspect(a.frame, a.portrait)
    elif k in ("board", "publish", "suggest"):
        from .coreslopper import Board, board_for, stage

        if k == "publish":
            return stage(p, a.delivery, a.target)
        if k == "suggest":
            from .director import suggest

            result = suggest(p, Board(a.target or p.root, p.scene.fps))
        elif a.new:
            result = board_for(p, plates=a.plates)
            if a.out:
                from .io import write_yaml

                if a.out.exists():
                    raise ValueError("choose a new path for the storyboard")
                write_yaml(a.out, result)
                return dict(storyboard=a.out)
        else:
            if a.plates:
                raise ValueError("--plates is an option for --new")
            result = dict(plan=Board(a.target or p.root, p.scene.fps).plan(p.scene))
    else:
        raise ValueError(k)
    if a.out:
        write_json(a.out, result)
    return result


def main(argv=None):
    argv = list(argv if argv is not None else sys.argv[1:])
    pretty = "--json" not in argv
    try:
        response = execute(parser().parse_args([a for a in argv if a != "--json"]))
        result = {"ok": True, **response}
        print(dumps(result, pretty))
        return 0 if result["ok"] else 3
    except KeyboardInterrupt:
        print(
            dumps(dict(ok=False, error="interrupted", message="Resume with the same project and options."))
        )
        return 130
    except Exception as exc:
        if os.getenv("MERIDIAN_DEBUG"):
            raise
        error = dict(ok=False, error=type(exc).__name__, message=str(exc))
        if hasattr(exc, "errors") and callable(exc.errors):
            error["issues"] = exc.errors(include_input=False, include_context=False, include_url=False)
        print(dumps(error, pretty))
        return 2
