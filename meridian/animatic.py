"""Source mapping for a fast preview of a multi-world production on one GPU context at a time."""

import tempfile
from contextlib import contextmanager
from pathlib import Path

from .coverage import coverage
from .io import local, read
from .production import Edit, Production, _audio
from .project import Project


@contextmanager
def source(path, cache, edit):
    """Keep transient shots from a coverage brief alive for the lifetime of the preview."""
    if not edit:
        yield Project(path, cache)
        return
    path = Path(path).resolve()
    root = path.parent
    plan = Production.model_validate(read(path))
    home = Path(cache).resolve() if cache else local(root, ".meridian")
    projects = {}
    with tempfile.TemporaryDirectory(prefix=".animatic-") as work:
        for key, setting in plan.sets.items():
            src = local(root, setting.project)
            store = cache
            if setting.coverage:
                base = src.parent if src.is_file() else src
                if src.is_file() and base.name == "studio":
                    base = base.parent
                store = home if cache else local(base, ".meridian")
                search = coverage(src, local(root, setting.coverage), Path(work) / key / "set", store)
                if not search["ok"]:
                    raise ValueError(f"{key}: coverage failed, {search.get('message', 'check the brief')}")
                src = search["folder"]
            projects[key] = Project(src, store)
        timeline = Edit(plan, projects, home)
        if plan.audio:
            sound = local(root, plan.audio)
            if sound.suffix.lower() != ".wav":
                raise ValueError("use a local PCM WAV in a production")
            _audio(sound, timeline.scene)
        yield timeline


def camera_exists(p, frame, portrait):
    if isinstance(p, Edit):
        world, frame = p.locate(frame)
        p = p.projects[world]
    return (p.rig.shot(frame), portrait) in p.rig.lenses


def mounts(p):
    def pairs(project, prefix):
        for obj in project.scene.objects:
            if obj.attach:
                yield prefix + obj.id, prefix + obj.attach.split(":")[0]

    if isinstance(p, Edit):
        return {k: v for world, project in p.projects.items() for k, v in pairs(project, world + "/")}
    return dict(pairs(p, ""))


class SequenceRaster:
    """Use global shot IDs for cuts and local time for the actual lens, rig and shadow bounds."""

    def __init__(self, edit, profile, frames, guides):
        self.edit, self.profile, self.guides = edit, profile, guides
        self.world = self.active = None
        self.buffers = set()
        self.tags = {}
        self.times = {k: set() for k in edit.projects}
        for frame in frames:
            world, tick = edit.locate(frame)
            self.times[world].add(tick)
        # IDs are independent of selection, chronology, and repeats of the same shot.
        for key, project in sorted(edit.projects.items()):
            project.compile()
            names = [*project.nodes, *(name for _, _, name in project.rig.shoes)]
            for name in names:
                self.tags[key + "/" + name] = len(self.tags) + 1
        if len(self.tags) > 65535:
            raise ValueError("too many objects for uint16, split the edit into smaller productions")

    def __enter__(self):
        return self

    def close(self):
        if self.active is not None:
            self.active.close()
            self.active = None

    def __exit__(self, *exc):
        self.close()

    def frame(self, i):
        from .proxy import Raster

        world, tick = self.edit.locate(i)
        if world != self.world:
            self.close()
            self.active = Raster(
                self.edit.projects[world], self.profile, sorted(self.times[world]), self.guides
            )
            self.world = world
            self.active.tags = {k: self.tags[world + "/" + k] for k in self.active.tags}
            self.buffers.update(self.active.buffers)
        sample = self.active.frame(tick)
        sample.frame = i
        sample.shot = self.edit.shot(i)
        return sample
