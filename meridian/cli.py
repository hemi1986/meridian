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
RENDER = {"preview", "render", "resume", "status", "review", "run", "frame", "sheet", "passes"}
PROJECTS = {
    "produce": "Build an ordered multi-set cut, its films, player and CoreSlopper handoff.",
    "freeze": "Make an independent snapshot of resolved shots and referenced assets.",
    "validate": "Check authoring, mounts, lenses, references and optional storyboard.",
    "plan": "Print the shot list, object graph, reference roles and docking beats.",
    "references": "Verify local inputs and list study-only links. Never fetch a URL.",
    "ref-add": "Copy a local reference into the project. Return the typed role entry.",
    "compile": "Generate and cache geometry, an expanded scene, hashes and bounds.",
    "inspect": "Sample transforms, lens, docking and optional material picks at an absolute frame.",
    "shot-guide": "Measure a visible anchor and optional length on both source cameras for another design.",
    "coverage": "Choose a sequence of camera pairs from staged geometry and shot intentions.",
    "reframe": "Apply saved camera keys to a shot in a separate, resolved set snapshot.",
    "tour": "Export a self-contained offline 3D rehearsal of a rigid set, its lights and camera keys.",
    "scout": "Search collision-tested landscape and portrait camera moves using mesh visibility.",
    "bake": "Compute indirect light and ambient occlusion.",
    "check": "Test cameras and port mechanics for every frame.",
    "board": "Check linked footage targets against the CoreSlopper storyboard.",
    "suggest": "Show cuts and possible bindings for a CoreSlopper project.",
    "publish": "Stage verified clips and provenance locally for CoreSlopper.",
    "handoff": "Build a separate CoreSlopper project and local motion kit from verified renders.",
    "preview": "Render and inspect a contact sheet from selected frames.",
    "anchors": "Match high quality first and last frames to a verified proxy export.",
    "proxy": "Fast motion preview with optional depth, masks and motion vectors.",
    "sheet": "Build a review sheet from existing verified frames.",
    "frame": "Render one PNG or a linear half-float OpenEXR.",
    "passes": "Real shutter light layers, atmospheric changes, matte, depth, normals and motion in EXR.",
    "render": "Render missing frames. Encode a master and separate shots if complete.",
    "resume": "Same as render. Skip checksum-verified frames.",
    "review": "Report flat images, discontinuities, missing frames and corrupted files.",
    "status": "Count incomplete frames for a selected profile and edit.",
    "run": "Check, compile, bake, render, QA and deliver locally in a single pass.",
}


def parser():
    a = Parser(prog="studio", description="Meridian Studio · local 3D production")
    a.add_argument("--version", action="version", version=__version__)
    a.add_argument(
        "--llvmpipe",
        action="store_true",
        help="Require software OpenGL for this invocation. Requires external Mesa.",
    )
    sub = a.add_subparsers(dest="command", required=True)

    def cmd(name, help):
        return sub.add_parser(name, help=help, description=help)

    c = cmd("doctor", "Verify dependencies, GPU and media tools.")
    c.add_argument(
        "--cpu", action="store_true", help="check the planning environment without opening OpenGL"
    )
    c = cmd(
        "mix-passes", "Rebalance lighting and effect passes on the CPU. Write RGB EXR and an SDR proof."
    )
    c.add_argument("source", type=Path, help="directory containing passes.json")
    c.add_argument("--out", type=Path, required=True)
    c.add_argument("--gain", action="append", default=[], help="layer=factor, may be repeated")
    c.add_argument("--frame", type=int, help="one absolute frame from the source selection")
    c.add_argument("--look", type=Path, help="saved gains from pass-view")
    c = cmd("pass-view", "Open a film frame for offline interactive mixing without OpenGL.")
    c.add_argument("source", type=Path, help="directory containing passes.json")
    c.add_argument("--frame", type=int, required=True, help="absolute frame number")
    c.add_argument("--out", type=Path, required=True, help="standalone HTML file")
    c = cmd("catalog", "List versioned generators or draw a CPU-only illustrated catalogue.")
    c.add_argument("--out", type=Path, help="new directory for Katalog.html, views and catalog.json")
    c.add_argument("--assets", help="comma-separated, versioned asset names to illustrate")
    c = cmd("rhythm", "Suggest an editable musical grid from a local PCM WAV.")
    c.add_argument("track", type=Path)
    c.add_argument("--bpm", type=float, help="known tempo, phase still estimated")
    c.add_argument("--fps", type=int, default=24)
    c.add_argument("--out", type=Path, help="new directory for rhythm.json and optional music.yaml")
    cmd("cues", "Resolve cuts, camera moves and music hits before building a set.").add_argument(
        "score", type=Path
    )
    c = cmd("brief", "Prepare a timed Markdown storyboard and local photographs for an agent.")
    c.add_argument("script", type=Path)
    c.add_argument("--out", required=True, type=Path)
    c.add_argument(
        "--images", type=Path, help="Still images in one directory (default: beside the storyboard)"
    )
    c.add_argument("--credits", type=Path, help="Optional filename-to-study YAML")
    c.add_argument("--fps", type=int, default=24)
    c.add_argument("--id", default="production")
    c = cmd(
        "design", "Build an editable local set and camera plan from a timed storyboard and study photos."
    )
    c.add_argument(
        "--set-from",
        type=Path,
        help="Reuse a staged design directory for a new storyboard. Verify the physical set",
    )
    c.add_argument(
        "--set-proof", type=Path, help="Compare model data recorded by the original studio for --set-from"
    )
    c.add_argument(
        "--cameras-from", type=Path, help="Reuse both cameras from stage.json and verify every frame"
    )
    c.add_argument(
        "--lock-mounts",
        action="store_true",
        help="With --cameras-from, hold the old world space bases of static targets and focus points",
    )
    c.add_argument(
        "--protect-views",
        action="store_true",
        help="Try moving loose decorations when a required landmark is obstructed, then verify both formats",
    )
    c.add_argument("source", type=Path, help="Timed Markdown table, brief.json or breakdown.json")
    c.add_argument("--out", required=True, type=Path, help="New folder for the design and shoot")
    c.add_argument(
        "--images",
        type=Path,
        help="Directory of studies for Markdown (default: script folder, no new photos with --set-from)",
    )
    c.add_argument("--credits", type=Path, help="Study credits by original filename for Markdown")
    c.add_argument("--id", help="Production id for Markdown")
    c.add_argument("--fps", type=int, help="Frame rate for Markdown, defaults to 24")
    c.add_argument("--guide", type=Path, help="Optional observations and decisions, see schema design")
    c.add_argument(
        "--draft-only", action="store_true", help="Defer geometry packing and camera verification"
    )
    c.add_argument(
        "--preview-height",
        type=int,
        default=216,
        help="CPU prints of up to 20 staged shots, 96–720 px high. Set 0 to skip",
    )
    c.add_argument("--cache", type=Path, help="Reusable local mesh and acceleration cache for staging")
    c = cmd("breakdown", "Inventory a timed storyboard and find missing props before staging.")
    c.add_argument("source", type=Path, help="Timed Markdown table or verified brief.json")
    c.add_argument("--out", type=Path, required=True, help="New folder for the plan and editable guide")
    c.add_argument("--guide", type=Path)
    c.add_argument("--images", type=Path)
    c.add_argument("--credits", type=Path)
    c.add_argument("--id")
    c.add_argument("--fps", type=int)
    c = cmd("source-props", "Match missing prop requests against local catalogs or supplier replies")
    c.add_argument("plan", type=Path, help="Verified breakdown.json with its guide.yaml")
    c.add_argument("--out", type=Path, required=True, help="New portable set directory")
    c.add_argument(
        "--catalog",
        type=Path,
        action="append",
        required=True,
        help="Model catalog YAML or JSON. Repeat to combine catalogs",
    )
    c.add_argument(
        "--fetch-from",
        action="append",
        default=[],
        metavar="HOST",
        help="Allow pinned HTTPS files from this exact host for this call only. Default offline",
    )
    c = cmd("self-check", "Measure a staged design on CPU, collect visual feedback and limit revisions")
    c.add_argument("design", type=Path)
    c.add_argument(
        "--out", type=Path, required=True, help="New folder for Check.html, previews and check.json"
    )
    c.add_argument("--plan", type=Path, help="Optional object and shot requirements, see schema self-check")
    c.add_argument("--cache", type=Path)
    c.add_argument(
        "--repair", action="store_true", help="Try one batch of targeted corrections in a fresh design"
    )
    c.add_argument("--previous", type=Path, help="Previous check folder for this design")
    c.add_argument("--feedback", type=Path, help="Completed feedback.yaml from --previous")
    c = cmd("set-proof", "Record mesh data and anchor transforms for a staged design")
    c.add_argument("design", type=Path, help="The original design folder or its design.json")
    c.add_argument("--out", type=Path, required=True, help="New JSON file")
    c.add_argument("--cache", type=Path, help="Original studio's local geometry cache")
    c = cmd("fit-prop", "Fit a parametric kit to measured silhouettes and check unseen views on CPU")
    c.add_argument("plan", type=Path)
    c.add_argument("--out", type=Path, required=True, help="New folder for recipe, prop and comparisons")
    c = cmd("kit-library", "List parametric components and sockets, or copy a complete editable recipe")
    c.add_argument("--starter", help="Name from the starters list")
    c.add_argument("--out", type=Path, help="New .kit.yaml for the selected starter")
    c = cmd("build-prop", "Compile a declarative kit into a reusable .mprop")
    c.add_argument("recipe", type=Path)
    c.add_argument("--out", type=Path, required=True, help="New .mprop file")
    c.add_argument("--wear", type=float, help="Finish wear and deposits, 0 to 1")
    c.add_argument("--damage", type=float, help="Permanent deformation and fracture, 0 to 1")
    c.add_argument("--aging-seed", type=int, help="Fixed weathering variation, defaults to the kit seed")
    c.add_argument(
        "--rest-on",
        choices=("bottom", "top", "left", "right", "front", "back"),
        help="Lay this face down on Y=0. --size refers to the resulting outer dimensions.",
    )
    c.add_argument(
        "--size",
        action="append",
        default=[],
        metavar="AXIS=METRES",
        help="Drive a declared outer width, height or depth. Repeat for more",
    )
    c.add_argument(
        "--set",
        dest="overrides",
        action="append",
        default=[],
        metavar="NAME=NUMBER",
        help="Override one declared kit parameter. Repeat for more",
    )
    c = cmd("design-library", "List the design vocabulary, stock recipes and suggested supports.")
    c.add_argument(
        "--guide", type=Path, help="Inspect every declared local prop on CPU, without copying files"
    )
    c = cmd("measure", "Check annotated lengths in one local study on the CPU, before building a set.")
    c.add_argument("image", type=Path, help="Local photograph used in design")
    c.add_argument(
        "--guide", type=Path, required=True, help="Regie.yaml or JSON with observations, see schema design"
    )
    c.add_argument("--source", help="Observation source ID when it differs from the original filename")
    c.add_argument(
        "--credits", type=Path, help="Attach attribution and source URL from the design credits file"
    )
    c.add_argument("--out", type=Path, help="New offline HTML report with a copy of the upright study")
    c = cmd(
        "blockout",
        "Measure a first 3D set from the edges and one vertical scale in a registered photograph.",
    )
    c.add_argument("brief", type=Path, help="brief.json with the registered local study")
    c.add_argument("spec", type=Path, help="Annotated lines, pins and volumes, see schema blockout")
    c.add_argument(
        "--out", type=Path, required=True, help="New folder for Blockout.html, measurements and set drafts"
    )
    c = cmd("camera-fit", "Estimate camera pose and lens from labelled 2D and metric 3D points in a set.")
    c.add_argument("project", type=Path)
    c.add_argument("spec", type=Path, help="Camera-fit input, see schema camera-fit")
    c.add_argument(
        "--out",
        type=Path,
        required=True,
        help="New folder for Fit.html, fit.json and validated camera keys",
    )
    c.add_argument("--cache", type=Path)
    c = cmd(
        "shape-check", "Compare supplied silhouettes and surface landmarks to posed geometry on the CPU."
    )
    c.add_argument("project", type=Path)
    c.add_argument("spec", type=Path, help="Local mask references and measurements, see schema shape-check")
    c.add_argument(
        "--out", type=Path, required=True, help="New folder for Shape.html, masks and shape.json"
    )
    c.add_argument("--cache", type=Path)
    c = cmd("stage", "Build reusable locations and choose paired camera paths from a Meridian storyboard.")
    c.add_argument("storyboard", type=Path)
    target = c.add_mutually_exclusive_group(required=True)
    target.add_argument("--out", type=Path, help="new directory for the portable production")
    target.add_argument(
        "--plan-only", action="store_true", help="return the plan without writing a production"
    )
    c.add_argument("--match", type=Path, help="require recurring sets to match a prior stage.json")
    c.add_argument(
        "--cameras-from", type=Path, help="Reuse both cameras from stage.json and verify every frame"
    )
    c.add_argument(
        "--lock-mounts",
        action="store_true",
        help="With --cameras-from, hold the old world space bases of static targets and focus points",
    )
    c.add_argument("--carry", action="store_true", help="start at the last storyboard poses in --match")
    c.add_argument("--cache", type=Path, help="optional shared CPU geometry cache")
    c = cmd("proof", "Measure story actions, object masks and final SDR image regions against a test plan.")
    c.add_argument("project", type=Path)
    c.add_argument("rules", type=Path)
    c.add_argument("--edit", action="store_true", help="project is a production.yaml")
    c.add_argument(
        "--phase",
        choices=("motion", "guides", "stills", "final"),
        default="final",
        help="motion checks set state, guides adds areas, stills samples anchors, final runs every check",
    )
    c.add_argument("--guides", type=Path, help="Complete proxy --guides package")
    c.add_argument("--anchors", type=Path, help="Directory from anchors --proof, for --phase stills")
    c.add_argument(
        "--movie", type=Path, help="Matching SDR MP4 or production.json to verify the delivered film"
    )
    c.add_argument("--cache", type=Path)
    c.add_argument("--out", type=Path, help="New directory for proof.json and Proof.html")
    c = cmd("guides", "Verify a proxy export on CPU and optionally extract a tracked object mask.")
    c.add_argument("reference", type=Path, help="directory or reference.json")
    c.add_argument("--mask", help="object IDs separated by commas, including mounted parts")
    c.add_argument("--solo", action="store_true", help="keep only the listed IDs")
    c.add_argument("--out", type=Path, help="new directory for the mask PNGs and preview")
    c = cmd("probe", "Read a guide pixel in camera and world space, optionally following valid motion.")
    c.add_argument("reference", type=Path, help="directory or reference.json")
    c.add_argument("--frame", required=True, type=int, help="frame in the exported timeline")
    c.add_argument(
        "--pixel", nargs=2, type=int, required=True, metavar=("X", "Y"), help="zero-based guide pixel"
    )
    c.add_argument(
        "--follow",
        type=int,
        default=0,
        help="up to this many additional frames, stopping at a cut or invalid motion",
    )
    c = cmd("camera-check", "Compare two camera paths at whole frames and the actual shutter times on CPU.")
    c.add_argument("original", type=Path, help="first set, stage.json or assembled production.yaml")
    c.add_argument("revised", type=Path, help="second set, stage.json or assembled production.yaml")
    c.add_argument("--format", choices=("both", "16x9", "9x16"), default="both")
    c.add_argument("--samples", type=int, default=1, help="use the film sample count (1–256)")
    c.add_argument("--shutter", type=float, default=144.0, help="shutter in degrees (0–360)")
    c = cmd("compare", "Create a local split-screen player for a stage, proxy channels and optional film.")
    c.add_argument("spec", type=Path)
    c.add_argument("--out", type=Path, required=True)
    c.add_argument(
        "--measure",
        action="store_true",
        help="build a sibling folder with metric colour depth and offline pixel inspection",
    )
    c = cmd("screen", "Generate a local review player with thumbnails, cameras and live docking data.")
    c.add_argument("spec", type=Path)
    c.add_argument("--out", type=Path, required=True)
    c = cmd("orchestra-index", "Measure entries, tuning and level of local instrument recordings.")
    c.add_argument("library", type=Path)
    c.add_argument("--out", type=Path, required=True)
    c = cmd("orchestra", "Play a written score with local recordings on the frames of the picture.")
    c.add_argument("score", type=Path)
    c.add_argument("--library", type=Path, required=True)
    c.add_argument("--index", type=Path, required=True)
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
    c = cmd("cast-add", "Register a local, cleared Mixamo actor in a private character library.")
    c.add_argument("library", type=Path)
    c.add_argument("file", type=Path)
    c.add_argument("--id", required=True)
    c.add_argument("--name")
    c.add_argument("--tag", action="append", default=[])
    c.add_argument("--credit", required=True)
    c.add_argument("--rights", choices=["licensed", "project"], required=True)
    c = cmd("cast", "List verified roles, or replace selected crowd slots in a new self-contained set.")
    c.add_argument("library", type=Path)
    c.add_argument("--tag", action="append", default=[])
    c.add_argument("--scene", type=Path)
    c.add_argument("--replace", action="append", nargs=2, metavar=("OBJECT[:INDEX]", "ROLE"), default=[])
    c.add_argument("--out", type=Path)
    c = cmd("prepare-glb", "List GLB materials, or create a validated copy with explicit optical edits.")
    c.add_argument("file", type=Path)
    c.add_argument("--out", type=Path, help="new local GLB, required for edits")
    c.add_argument(
        "--mask",
        action="append",
        nargs=2,
        metavar=("INDEX", "CUTOFF"),
        default=[],
        help="replace a selected BLEND material with a binary cutout (repeatable)",
    )
    c.add_argument(
        "--fallback",
        nargs="+",
        type=int,
        default=[],
        metavar="INDEX",
        help="use base PBR for optional transmission, volume, IOR and anisotropy at these slots",
    )
    c.add_argument(
        "--scatter",
        action="append",
        nargs=4,
        metavar=("INDEX", "R", "G", "B"),
        default=[],
        help="diffuse scattering lengths in mm (repeatable)",
    )
    c.add_argument(
        "--fiber",
        action="append",
        nargs=2,
        metavar=("INDEX", "STRENGTH"),
        default=[],
        help="directional fibre highlights from 0 to 1 (repeatable)",
    )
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
            "brief",
            "design",
            "kit",
            "floorplan",
            "model-catalog",
            "credit",
            "camera-fit",
            "shape-check",
            "self-check",
            "prop-fit",
            "blockout",
            "proof",
            "story",
            "title",
            "stage",
            "score",
            "orchestra",
            "compare",
            "venue",
            "effect",
            "assembly",
            "choreography",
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
        if k == "plan":
            c.add_argument(
                "--timing", action="store_true", help="Summarize cut times, cues and motion tracks"
            )
            c.add_argument("--timeline", type=Path, help="Write an offline HTML timeline")
            c.add_argument("--film", type=Path, help="Link a matching local video to the timeline")
        if k in (
            "bake",
            "tour",
            "produce",
            "frame",
            "passes",
            "run",
            "render",
            "resume",
            "preview",
            "proxy",
            "sheet",
            "anchors",
        ):
            c.add_argument(
                "--gpu-duty",
                type=int,
                default=100,
                metavar="PERCENT",
                help="target 1–100 percent duty for GPU work, including GI baking. 100 disables pacing.",
            )
            c.add_argument(
                "--min-free-mib",
                type=int,
                metavar="MIB",
                help="pause before a unit when available system RAM falls below MIB (Windows and Linux, exit 75)",
            )
        if k in ("bake", "frame", "run", "produce", "render", "resume", "preview", "anchors"):
            c.add_argument(
                "--work-limit",
                type=int,
                metavar="N",
                help="pause after N new 64-ray batches or camera samples and exit with 75",
            )
            c.add_argument(
                "--pause-file",
                type=Path,
                metavar="PATH",
                help="pause before the next unit while this caller-owned marker exists",
            )
        if k in ("frame", "run", "produce", "render", "resume", "preview", "anchors"):
            c.add_argument(
                "--checkpoint-samples",
                type=int,
                metavar="N",
                help="Save the linear sum every N samples for interrupted frames (1 to 255)",
            )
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
        if k == "freeze":
            c.add_argument(
                "--props",
                action="store_true",
                help="Pack eligible rigid generators as inert, checked .mprop files with local sockets",
            )
        if k in ("freeze", "handoff", "coverage"):
            c.add_argument("--out", required=True, type=Path)
        if k == "handoff":
            c.add_argument("--vertical", type=Path, help="directory with independent portrait clips")
            c.add_argument("--track", type=Path, help="optional exact-length PCM WAV")
        if k == "scout":
            c.add_argument("--shot", required=True)
            c.add_argument(
                "--pitch-arc", type=float, default=17.0, help="vertical search in degrees, 0 to lock pitch"
            )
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
        if k in ("anchors", "proxy"):
            c.add_argument(
                "--edit",
                action="store_true",
                help="project is a production YAML. Use film frames and shot-001 IDs.",
            )
        if k == "anchors":
            c.add_argument("--reference", type=Path, required=True, help="directory or reference.json")
            c.add_argument("--out", type=Path, required=True, help="new directory for verified PNGs")
            c.add_argument(
                "--cached-only", action="store_true", help="fail without drawing if a frame is missing"
            )
            c.add_argument(
                "--portable", action="store_true", help="also copy the complete reference export"
            )
            c.add_argument("--extra", help="additional frames from this reference, e.g. 4,21:42:5")
            c.add_argument("--proof", type=Path, help="Add critical stills chosen from a proof YAML")
        if k == "proxy":
            c.add_argument("--out", type=Path, required=True)
            c.add_argument("--height", type=int, default=432, help="short edge, 144–1080")
            c.add_argument(
                "--guides", action="store_true", help="also export PNG16 depth, NPZ and guide movies"
            )
            c.add_argument("--near", type=float, default=0.2, help="white depth in metres")
            c.add_argument("--far", type=float, default=60.0, help="dark depth in metres")
            c.add_argument("--shots", help="comma-separated shot IDs")
            c.add_argument("--frames", help="frame selection such as 0:12,48:60")
        if k == "shot-guide":
            c.add_argument("--frame", required=True, type=int, help="absolute frame in this set")
            c.add_argument("--target", required=True, help="visible anchor for the centre of interest")
            c.add_argument(
                "--span",
                nargs=2,
                metavar=("A", "B"),
                help="two additional visible landmarks for screen length",
            )
            c.add_argument(
                "--into", help="destination storyboard shot, e.g. shot-002. Defaults to the source ordinal."
            )
            c.add_argument(
                "--out", type=Path, help="optional new directory for guide.yaml and capture.json"
            )
        if k == "reframe":
            c.add_argument("camera", type=Path, help="Camera YAML or JSON saved from tour or camera-fit")
            c.add_argument("--shot", required=True, help="set-local shot ID")
            c.add_argument("--end", type=Path, help="second fixed view for a two-key move")
            c.add_argument("--subject", help="replace the shot's coverage subject")
            c.add_argument("--out", type=Path, required=True, help="new directory for the variation")
        if k == "tour":
            c.add_argument("--out", type=Path, required=True, help="new, standalone HTML file")
            c.add_argument("--frame", type=int, default=0, help="initial set-local frame")
            c.add_argument("--rays", type=int, default=0, help="optional GPU vertex GI, 0 for CPU export")
        if k in ("inspect", "check", "proxy", "tour", "reframe", "anchors", *RENDER):
            c.add_argument("--portrait", action="store_true")
        if k in ("inspect", "frame"):
            c.add_argument("--frame", type=int, required=True)
        if k == "passes":
            c.add_argument(
                "--plan-only", action="store_true", help="report channels and storage before rendering"
            )
            c.add_argument("--out", type=Path, help="new directory, or the same selection for resume")
            c.add_argument("--mask", help="matte of comma-separated opaque objects, including attachments")
            c.add_argument("--no-children", action="store_true", help="limit the matte to the exact names")
        if k == "inspect":
            c.add_argument(
                "--pixel",
                type=int,
                nargs=2,
                action="append",
                metavar=("X", "Y"),
                help="surface pin on a rigid or skinned mesh, repeat for more. Zero-based from top left, excludes print and post effects",
            )
            c.add_argument(
                "--height", type=int, help="even short edge for --pixel or --surface-map, defaults to 1080"
            )
            c.add_argument(
                "--surface-map",
                type=Path,
                help="write a new NPZ with rigid object, material and finish slot per pixel on CPU",
            )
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
        if k in RENDER or k in ("compile", "produce", "anchors"):
            c.add_argument(
                "--instances",
                action="store_true",
                help="Share repeated static raster meshes. With compile, report buffer sizes on CPU.",
            )
        if k in RENDER or k in ("produce", "anchors"):
            c.add_argument("--profile", choices=PRESETS.keys(), default="preview")
            c.add_argument("--height", type=int, help="even short edge in pixels")
            c.add_argument("--samples", type=int, help="spatial/time samples per frame")
            c.add_argument("--rays", type=int, help="indirect paths per vertex, multiple of 64")
            c.add_argument("--atlas", type=int, choices=[1024, 2048, 4096, 8192])
            c.add_argument("--shutter", type=float, default=144.0)
            if k not in ("frame", "passes"):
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
            if k not in ("frame", "run", "produce", "anchors"):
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
        instances=args.instances,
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
    from .device import backend, worker_limit
    from .light import context

    c = context()
    try:
        return dict(
            **report,
            gpu=c.info["GL_RENDERER"],
            requested_device=backend(),
            software_threads=worker_limit() if backend() == "llvmpipe" else None,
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
    if k == "passes":
        from .passes import render

        return render(
            p,
            opts,
            out,
            frames=a.frames,
            shots=a.shots,
            mask=a.mask,
            children=not a.no_children,
            plan_only=a.plan_only,
        )
    if k == "frame":
        p.rig.shot(a.frame)
        out = (out or p.cache / "stills" / f"{a.frame:06}.png").resolve()
        ext = out.suffix.lower()
        if ext not in (".png", ".exr"):
            raise ValueError("frame output must end in .png or .exr")
        from .exposure import Receipt

        with Renderer(p, opts) as engine:
            receipt = Receipt()
            pic = engine.frame(a.frame, linear=ext == ".exr", receipt=receipt)
            if ext == ".exr":
                linear_exr(out, pic)
            else:
                with publish(out) as tmp:
                    pic.save(tmp)
            receipt.finish()
        result = dict(file=out, size=opts.size, frame=a.frame, linear=ext == ".exr")
        if opts.instances:
            result["instances"] = engine.instance_report
        return result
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
    if k == "mix-passes":
        from .passes import mix

        return mix(a.source, a.out, a.gain, a.frame, a.look)
    if k == "pass-view":
        from .pass_view import viewer

        return viewer(a.source, a.frame, a.out)
    if k == "probe":
        from .measure import probe

        return probe(a.reference, a.frame, *a.pixel, follow=a.follow)
    if k == "camera-check":
        from .camera_audit import compare_cameras

        return compare_cameras(a.original, a.revised, a.format, a.samples, a.shutter)
    if k == "compare":
        from .compare import compare

        return compare(a.spec, a.out, measure=a.measure)
    if k == "measure":
        from .metrology import measure_study

        return measure_study(a.image, a.guide, a.source, a.out, a.credits)
    if k == "blockout":
        from .blockout import blockout

        return blockout(a.brief, a.spec, a.out)
    if k == "camera-fit":
        from .alignment import fit_camera

        return fit_camera(a.project, a.spec, a.out, a.cache)
    if k == "shape-check":
        from .shapecheck import shape_check

        return shape_check(a.project, a.spec, a.out, a.cache)
    if k == "proof":
        from .proof import review

        return review(
            a.project,
            a.rules,
            edit=a.edit,
            guide=a.guides,
            movie=a.movie,
            cache=a.cache,
            out=a.out,
            phase=a.phase,
            anchors=a.anchors,
        )
    if k == "guides":
        from .guides import audit

        if a.solo and a.mask is None:
            raise ValueError("--solo requires --mask")
        return audit(a.reference, mask=a.mask, children=not a.solo, out=a.out)
    if k == "rhythm":
        from .rhythm import analyse

        return analyse(a.track, fps=a.fps, bpm=a.bpm, out=a.out)
    if k == "cues":
        from .score import cues

        return dict(music=cues(a.score))
    if k == "self-check":
        from .self_check import self_check

        return self_check(
            a.design,
            a.out,
            plan=a.plan,
            cache=a.cache,
            repair=a.repair,
            previous=a.previous,
            feedback=a.feedback,
        )
    if k == "set-proof":
        from .model_record import record

        return record(a.design, a.out, cache=a.cache)
    if k == "breakdown":
        from .breakdown import breakdown

        return breakdown(
            a.source, a.out, images=a.images, credits=a.credits, name=a.id, fps=a.fps, guide=a.guide
        )
    if k == "source-props":
        from .sourcing import acquire

        return acquire(a.plan, a.out, catalog=a.catalog, fetch_from=a.fetch_from)
    if k == "fit-prop":
        from .fitting import fit_prop

        return fit_prop(a.plan, a.out)
    if k == "kit-library":
        from .kit import kit_library

        return kit_library(a.starter, a.out)
    if k == "build-prop":
        from .kit import build_prop, size_args

        aging = dict(wear=a.wear, damage=a.damage, seed=a.aging_seed)
        return build_prop(
            a.recipe,
            a.out,
            a.overrides,
            sizes=size_args(a.size),
            rest_on=a.rest_on,
            aging={k: v for k, v in aging.items() if v is not None} or None,
        )
    if k == "design-library":
        from .artdirection import library

        return library(a.guide)
    if k == "design":
        from .design import design

        return design(
            a.source,
            a.out,
            images=a.images,
            credits=a.credits,
            name=a.id,
            fps=a.fps,
            guide=a.guide,
            draft_only=a.draft_only,
            cache=a.cache,
            preview_height=a.preview_height,
            cameras_from=a.cameras_from,
            lock_mounts=a.lock_mounts,
            protect_views=a.protect_views,
            set_from=a.set_from,
            set_proof=a.set_proof,
        )
    if k == "brief":
        from .briefing import prepare

        return prepare(a.script, a.out, images=a.images, credits=a.credits, fps=a.fps, name=a.id)
    if k == "stage":
        from .staging import stage

        return stage(
            a.storyboard,
            a.out,
            plan_only=a.plan_only,
            cache=a.cache,
            match=a.match,
            carry=a.carry,
            cameras_from=a.cameras_from,
            lock_mounts=a.lock_mounts,
        )
    if k == "screen":
        from .screen import screen

        return screen(a.spec, a.out)
    if k == "orchestra-index":
        from .orchestra import index

        return index(a.library, a.out)
    if k == "orchestra":
        from .orchestra import perform

        return perform(a.score, a.library, a.index, a.out)
    if k == "mix":
        from .sound import mix

        return mix(a.video, a.track, a.out, a.title, a.credit)
    if k in ("catalog", "describe"):
        from .catalog import ASSETS, recipe

        if k == "describe":
            return recipe(a.asset).describe()
        if a.out is not None:
            from .indexer import catalogue

            return catalogue(a.out, a.assets)
        if a.assets is not None:
            raise ValueError("--assets needs --out for an illustrated catalogue")
        return dict(assets={name: g.doc for name, g in ASSETS.items()})
    if k == "pack-plate":
        from .plate import pack

        return pack(a.color, a.out, a.fps, a.depth)
    if k == "inspect-plate":
        from .plate import inspect_plate

        return inspect_plate(a.file)
    if k == "cast-add":
        from .casting import add

        return add(a.library, a.file, a.id, a.name, a.credit, a.rights, a.tag)
    if k == "cast":
        from .casting import cast

        return cast(a.library, tags=a.tag, scene=a.scene, replace=a.replace, out=a.out)
    if k == "prepare-glb":
        from .glb_prep import prepare

        return prepare(a.file, a.out, mask=a.mask, fallback=a.fallback, scatter=a.scatter, fiber=a.fiber)
    if k == "study":
        from .studies import study

        return study(a.file, a.out, a.window, a.count, a.columns, a.cycle)
    if k == "slots":
        from .coreslopper import Board
        from .director import suggest

        return suggest(None, Board(a.project, a.fps))
    if k == "schema":
        from .alignment import CameraFit
        from .artdirection import Guide
        from .assembly import Assembly, Prefabs
        from .blockout import Blockout
        from .briefing import Briefing, Credit
        from .check_plan import CheckPlan
        from .choreography import Choreography
        from .compare import Comparison
        from .coverage import Brief
        from .director import Direction, Move, Story

        if a.kind == "kit":
            from .kit import kit_schema

            return dict(schema=kit_schema())

        from .fit_views import PropFit
        from .orchestra import Orchestra
        from .plate import Header
        from .production import Production
        from .proof import Proof
        from .room_plan import FloorPlan
        from .score import Score
        from .shapecheck import ShapeCheck
        from .sourcing import ModelCatalog
        from .spec import Emitter, Reference, Scene
        from .staging import Storyboard
        from .titles import Title
        from .venue import Venue

        return dict(
            schema={
                "scene": Scene,
                "brief": Briefing,
                "design": Guide,
                "floorplan": FloorPlan,
                "self-check": CheckPlan,
                "model-catalog": ModelCatalog,
                "credit": Credit,
                "camera-fit": CameraFit,
                "shape-check": ShapeCheck,
                "prop-fit": PropFit,
                "blockout": Blockout,
                "proof": Proof,
                "stage": Storyboard,
                "score": Score,
                "orchestra": Orchestra,
                "compare": Comparison,
                "venue": Venue,
                "effect": Emitter,
                "story": Story,
                "title": Title,
                "choreography": Choreography,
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

    if k in ("proxy", "anchors"):
        from .anchors import anchors
        from .animatic import source
        from .proxy import proxy

        with source(a.project, a.cache, a.edit) as p:
            if k == "anchors":
                extra = a.extra
                if a.proof:
                    from .io import read as read_checks
                    from .proof import Proof

                    rules = Proof.model_validate(read_checks(a.proof))
                    rules.timing(p)
                    extra = ",".join([part for part in [a.extra, *map(str, rules.probes())] if part])
                return anchors(
                    p,
                    a.reference,
                    a.out,
                    profile(a),
                    extra=extra,
                    cached_only=a.cached_only,
                    portable=a.portable,
                )
            return proxy(
                p,
                a.out,
                height=a.height,
                portrait=a.portrait,
                shots=a.shots,
                frames=a.frames,
                guides=a.guides,
                near=a.near,
                far=a.far,
            )
    p = Project(a.project, a.cache)
    if k == "shot-guide":
        from .shot_guide import shot_guide

        return shot_guide(p, a.frame, a.target, a.span, into=a.into, out=a.out)
    if k == "reframe":
        from .tour import reframe

        return reframe(p, a.shot, a.camera, a.out, portrait=a.portrait, end=a.end, subject=a.subject)
    if k == "tour":
        from .tour import tour

        return tour(p, a.out, a.frame, a.portrait, a.rays)
    if k in RENDER:
        return visual(p, a)
    if k == "scout":
        from .io import write_yaml
        from .scout import scout

        if a.out and a.out.exists():
            raise ValueError("use a new path for the camera proposal")
        keys = "shot subject mode radius bias include yaw pitch sweep arc pitch_arc fov travel fill".split()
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
        from .workspace import freeze, freeze_props

        return (freeze_props if a.props else freeze)(p, a.out)
    if k == "references":
        return dict(references=p.refs)
    if k == "plan":
        if a.timing or a.timeline or a.film:
            from .timing import timing

            if a.timeline and a.out and a.timeline.resolve() == a.out.resolve():
                raise ValueError("use distinct HTML and JSON outputs")
            if a.film and a.film.resolve() in {x.resolve() for x in (a.timeline, a.out) if x}:
                raise ValueError("keep the input film separate from the timeline outputs")
            result = timing(p, a.timeline, a.film)
        else:
            result = p.describe()
    elif k == "compile":
        result = p.manifest()
        if a.instances:
            from .instances import plan

            result["instances"] = plan(p).stats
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
        result = p.rig.inspect(a.frame, a.portrait)
        if p.scene.environment.impressions:
            from .impressions import bake

            result["impressions"] = [mark.describe(a.frame) for mark in bake(p)]
        if a.height is not None and not (a.pixel or a.surface_map):
            raise ValueError("inspect --height needs --pixel X Y or --surface-map")
        size = 1080 if a.height is None else a.height
        if a.pixel:
            from .surfaces import query

            result["surfaces"] = query(p, a.frame, a.portrait, size, a.pixel)
        if a.surface_map:
            from .materialmap import export

            result["surface_map"] = export(p, a.frame, a.portrait, size, a.surface_map)
        return result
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
        from .device import render_device
        from .exposure import sampling
        from .pacing import Paused, limit_gpu, window

        options = parser().parse_args([a for a in argv if a != "--json"])
        if options.llvmpipe and options.command == "doctor" and options.cpu:
            raise ValueError("doctor --cpu skips OpenGL. To test Mesa, run --llvmpipe doctor")
        with (
            render_device(options.llvmpipe),
            limit_gpu(getattr(options, "gpu_duty", 100)),
            window(
                getattr(options, "work_limit", None),
                getattr(options, "pause_file", None),
                min_free_mib=getattr(options, "min_free_mib", None),
            ) as work,
            sampling(
                getattr(options, "checkpoint_samples", None),
                on_pause=work is not None and options.command != "bake",
            ) as progress,
        ):
            paused = False
            try:
                if work is not None:
                    work.poll("startup")
                response = execute(options)
            except Paused as exc:
                paused = True
                response = dict(ok=False, paused=True, reason=exc.reason, phase=exc.phase, next=exc.where)
        if work is not None:
            response = dict(response, work=work.report())
        if progress is not None:
            response = dict(response, sample_cache=progress.report())
        result = {"ok": True, **response}
        print(dumps(result, pretty))
        if paused:
            return 75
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
