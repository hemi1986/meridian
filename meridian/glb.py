"""Strict subset of glTF 2.0 for props and skinned actors with embedded metallic-roughness materials.

Only binary, self-contained files are read. Unsupported features are errors, never
a reason to execute code, consult relative paths, or request a fallback asset.
"""

import io
import json
import struct
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.spatial.transform import Rotation

from . import geo, translucency
from .diffusion import profile as diffusion_profile

FIRST = 32
COMPONENTS = {5120: "i1", 5121: "u1", 5122: "<i2", 5123: "<u2", 5125: "<u4", 5126: "<f4"}
WIDTHS = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}
WRAP = {10497: 0, 33071: 1, 33648: 2}
MAX_MATERIALS = 128
CLEARCOAT = "KHR_materials_clearcoat"
TRANSFORM = "KHR_texture_transform"
EXTENSIONS = {"KHR_materials_emissive_strength", CLEARCOAT}
IDENTITY_UV = (1.0, 1.0, 0.0, 0.0, 0.0)


def require(test, reason):
    if not test:
        raise ValueError("GLB " + reason)


def take(rows, key):
    require(type(key) is int and 0 <= key < len(rows), "index out of range")
    return rows[key]


def vector(data, n):
    x = np.asarray(data, dtype="d")
    require(x.shape == (n,) and np.isfinite(x).all(), "invalid numeric vector")
    return x


def mapping(ref):
    """Resolve the UV set override and one shared transform per set of packed maps."""
    extensions = ref.get("extensions", {})
    require(isinstance(extensions, dict) and not set(extensions) - {TRANSFORM}, "unknown texture extension")
    transform = extensions.get(TRANSFORM, {})
    require(isinstance(transform, dict), "invalid KHR_texture_transform")
    channel = transform.get("texCoord", ref.get("texCoord", 0))
    angle = transform.get("rotation", 0)
    require(type(angle) in (float, int) and np.isfinite(float(angle)), "invalid texture rotation")
    scale = vector(transform.get("scale", [1, 1]), 2)
    offset = vector(transform.get("offset", [0, 0]), 2)
    return channel, (*scale, angle, *offset)


def mapped(uv, transform):
    if transform == IDENTITY_UV:
        return uv
    sx, sy, angle, x, y = transform
    c, s = np.cos(angle), np.sin(angle)
    # Row vectors. Apply scale, then rotation around the origin, then offset.
    result = (uv * [sx, sy]) @ np.array([[c, s], [-s, c]]) + [x, y]
    require(
        np.isfinite(result).all() and np.abs(result).max() <= np.finfo("f").max, "UV transform overflow"
    )
    return result


def put(node):
    if "matrix" in node:
        require(
            not any(k in node for k in ("rotation", "scale", "translation")), "matrix conflicts with TRS"
        )
        m = vector(node["matrix"], 16).reshape(4, 4).T
    else:
        m = np.eye(4)
        scale = vector(node.get("scale", [1, 1, 1]), 3)
        rot = Rotation.from_quat(vector(node.get("rotation", [0, 0, 0, 1]), 4))
        m[:3, :3] = rot.as_matrix() * scale
        m[:3, 3] = vector(node.get("translation", [0, 0, 0]), 3)
    require(
        np.allclose(m[3], [0, 0, 0, 1]) and abs(np.linalg.det(m[:3, :3])) > 1e-14,
        "non-affine or singular transform",
    )
    return m


class Material:
    def __init__(self, model, mat):
        self.model = model
        # Optional scalar optical properties on a standard metallic-roughness material.
        # No material name, model source, or character pipeline is involved.
        extra = mat.get("extras")
        optics = extra.get("meridian", {}) if isinstance(extra, dict) else {}
        require(isinstance(optics, dict), "material extras.meridian must be an object")

        def property_value(name, cap=1):
            v = optics.get(name, 0)
            require(type(v) in (float, int) and 0 <= v <= cap, f"invalid material {name}")
            return float(v)

        self.scatter, self.diffusion_mm = diffusion_profile(optics.get("scatter_mm", 0))
        self.fiber = property_value("fiber")
        self.coat = property_value("coat")
        mode = mat.get("alphaMode", "OPAQUE")
        require(
            mode in ("OPAQUE", "MASK"), "use OPAQUE or MASK materials. Continuous BLEND is not supported"
        )
        self.masked = mode == "MASK"
        self.translucency = translucency.profile(optics.get("translucency"))
        require(not self.masked or self.translucency is None, "translucency requires an opaque shell")
        self.cutoff = float(mat.get("alphaCutoff", 0.5))
        require(0.0 <= self.cutoff <= 1e6, "invalid alphaCutoff")
        extensions = mat.get("extensions", {})
        require(
            isinstance(extensions, dict) and not set(extensions) - EXTENSIONS,
            "unsupported material extension",
        )
        clear = extensions.get(CLEARCOAT, {})
        require(isinstance(clear, dict), "invalid clearcoat material")
        require(
            not (CLEARCOAT in extensions and self.coat),
            "use KHR_materials_clearcoat or extras.meridian.coat, not both",
        )

        def scalar(source, key, default, lo, hi):
            value = source.get(key, default)
            require(type(value) in (float, int) and lo <= value <= hi, f"invalid clearcoat {key}")
            return float(value)

        self.varnish = scalar(clear, "clearcoatFactor", 0, 0, 1)
        self.varnish_rough = scalar(clear, "clearcoatRoughnessFactor", 0, 0, 1)
        bump = clear.get("clearcoatNormalTexture", {})
        require(isinstance(bump, dict), "invalid clearcoat normal texture")
        self.varnish_scale = scalar(bump, "scale", 1, -32, 32)
        pbr = mat.get("pbrMetallicRoughness", {})
        factor = vector(pbr.get("baseColorFactor", [1] * 4), 4)
        self.factor = factor[:3]
        self.opacity = float(factor[3])
        require(0 <= self.opacity <= 1, "invalid alpha factor")
        self.metal = float(pbr.get("metallicFactor", 1.0))
        self.rough = float(pbr.get("roughnessFactor", 1.0))
        self.ao = float(mat.get("occlusionTexture", {}).get("strength", 1.0))
        self.scale = float(mat.get("normalTexture", {}).get("scale", 1.0))
        self.hot = vector(mat.get("emissiveFactor", [0, 0, 0]), 3)
        self.strength = float(
            mat.get("extensions", {})
            .get("KHR_materials_emissive_strength", {})
            .get("emissiveStrength", 1.0)
        )
        require(
            all(0 <= x <= 1 for x in (*self.factor, *self.hot, self.metal, self.rough, self.ao))
            and 0 <= self.strength <= 2048
            and -32 <= self.scale <= 32,
            "material factor out of bounds",
        )
        self.maps = {}
        self.mapping = self.ao_mapping = None
        self.normal_uv = (1.0, 1.0, 0.0, 0.0)
        self.ao_uv = 0
        self.ao_wrap = None
        self.wrap = None
        for key, pair in {
            "base": (pbr, "baseColorTexture"),
            "mr": (pbr, "metallicRoughnessTexture"),
            "ao": (mat, "occlusionTexture"),
            "normal": (mat, "normalTexture"),
            "hot": (mat, "emissiveTexture"),
            "top": (clear, "clearcoatTexture"),
            "top_rough": (clear, "clearcoatRoughnessTexture"),
            "top_normal": (clear, "clearcoatNormalTexture"),
        }.items():
            source, name = pair
            if name not in source:
                continue
            ref = source[name]
            require(isinstance(ref, dict) and type(ref.get("index")) is int, "invalid " + name)
            channel, transform = mapping(ref)
            require(
                type(channel) is int and (channel == 0 or key == "ao" and channel == 1),
                "use TEXCOORD_0 or a separate occlusion map on TEXCOORD_1",
            )
            tex = take(model.data["textures"], ref["index"])
            if "sampler" in tex:
                s = take(model.data["samplers"], tex["sampler"])
            else:
                s = {}
            modes = tuple(WRAP[s.get(axis, 10497)] for axis in ["wrapS", "wrapT"])
            if key == "ao":
                self.ao_uv = channel
                self.ao_wrap = modes
                self.ao_mapping = transform
            else:
                require(self.wrap in (None, modes), "material maps except occlusion need matching wrapping")
                if key == "normal" and self.mapping not in (None, transform):
                    # A woven normal may repeat much more often than the print.
                    # Positive axis scales preserve the base tangent orientation.
                    u, v, r, x, y = self.mapping
                    a, b, t, c, d = transform
                    require(
                        r == t == 0 and min(u, v, a, b) > 0 and not bump,
                        "rotated or coated normals need matching UV transforms",
                    )
                    self.normal_uv = (a / u, b / v, c - x * a / u, d - y * b / v)
                    require(
                        np.isfinite(self.normal_uv).all() and max(map(abs, self.normal_uv)) < 1e8,
                        "invalid normal UV transform",
                    )
                else:
                    require(
                        self.mapping in (None, transform),
                        "material maps except occlusion need matching UV transforms",
                    )
                    self.mapping = transform
                self.wrap = modes
            self.maps[key] = refid = tex["source"]
            take(model.image_sizes, refid)
        self.wrap = self.wrap or self.ao_wrap or (0, 0)
        self.ao_wrap = self.ao_wrap or self.wrap
        self.mapping = self.mapping or IDENTITY_UV
        self.ao_mapping = self.ao_mapping or self.mapping
        self.split_ao = bool(self.ao_uv or self.ao_mapping != self.mapping)

    def coverage(self, n):
        if "base" not in self.maps:
            return np.full((n, n), 255, np.uint8)
        source = take(self.model.data["images"], self.maps["base"])
        with Image.open(io.BytesIO(self.model.view(source["bufferView"]))) as image:
            return np.ascontiguousarray(
                image.convert("RGBA").getchannel("A").resize((n, n), Image.Resampling.LANCZOS),
                dtype=np.uint8,
            )

    def maps_at(self, n):
        def read(name, default):
            if name not in self.maps:
                return np.full((n, n, 3), default, np.uint8)
            return self.model.image(self.maps[name], n)

        base = read("base", 255)
        out = np.empty_like(base, dtype=np.uint8)
        out[..., 0] = np.rint(255 * (1.0 - self.ao) + read("ao", 255)[:, :, 0] * self.ao)
        mr = read("mr", 255)
        out[..., 1] = np.rint(mr[..., 1] * self.rough)
        out[..., 2] = np.rint(mr[..., 2] * self.metal)
        normal = read("normal", (128, 128, 255))
        hot = np.rint(read("hot", 255) * self.hot ** (1 / 2.2)).astype("u1")
        return base, out, normal, hot

    def film_maps(self, n, packed):
        """Use the spare alpha bytes of film layers. Coverage has its own texture."""
        maps = self.maps_at(n)
        if not packed:
            return maps
        result = []
        last_image = None
        image = None
        for i, (rgb, key, channel) in enumerate(
            zip(maps, ("top", "top_rough", "top_normal", "top_normal"), (0, 1, 0, 1), strict=True)
        ):
            rgba = np.empty((n, n, 4), np.uint8)
            rgba[:, :, :3] = rgb
            if key in self.maps:
                if self.maps[key] != last_image:
                    last_image = self.maps[key]
                    image = self.model.image(last_image, n)
                rgba[:, :, 3] = image[:, :, channel]
            else:
                rgba[:, :, 3] = 255 if i < 2 else 128
            result.append(rgba)
        return tuple(result)


def chunks(path):
    """Read the JSON data and preserve the original BIN chunk, including padding."""
    require(path.suffix.lower() == ".glb", "expected .glb")
    require(36 <= path.stat().st_size <= 256 * 1024**2, "file size outside 36 B – 256 MiB")
    blob = path.read_bytes()
    magic, version, length = struct.unpack_from("<4sII", blob)
    require(magic == b"glTF" and version == 2 and length == len(blob), "invalid 2.0 header")
    js, kind = struct.unpack_from("<II", blob, 12)
    require(
        kind == 0x4E4F534A and js % 4 == 0 and 0 < js <= 16 * 1024**2 and js + 28 <= length,
        "invalid JSON chunk",
    )
    doc = json.loads(blob[20 : 20 + js].decode("utf-8"))
    require(doc["asset"]["version"] == "2.0", "requires version 2.0")
    binary, kind = struct.unpack_from("<II", blob, 20 + js)
    require(
        kind == 0x004E4942 and binary % 4 == 0 and binary + js + 28 == length,
        "expected exactly one BIN chunk",
    )
    buffers = doc.get("buffers", [])
    require(len(buffers) == 1 and "uri" not in buffers[0], "embed the buffer")
    require(binary - 3 <= buffers[0]["byteLength"] <= binary, "invalid buffer length")
    return doc, memoryview(blob)[20 + js :]


class Model:
    def __init__(self, path):
        self.path = Path(path).resolve()
        self.data, chunk = chunks(self.path)
        doc = self.data
        self.buffer = chunk[8 : 8 + doc["buffers"][0]["byteLength"]]
        require(
            not set(doc.get("extensionsRequired", [])) - EXTENSIONS - {TRANSFORM},
            "unsupported required extension",
        )
        shapes = any(
            primitive.get("targets")
            for mesh in doc.get("meshes", [])
            for primitive in mesh.get("primitives", [])
        )
        require(
            not doc.get("animations") or doc.get("skins") or shapes,
            "animation requires an active skin or morph targets",
        )
        self.image_sizes = []
        for img in doc.get("images", []):
            require(
                "uri" not in img and img.get("mimeType") in ("image/png", "image/jpeg"),
                "embed PNG or JPEG maps",
            )
            with Image.open(io.BytesIO(self.view(img["bufferView"]))) as f:
                require(f.format in ("PNG", "JPEG") and f.width * f.height <= 8192**2, "invalid texture")
                self.image_sizes.append(f.size)
        materials = doc.get("materials", [])
        require(len(materials) <= MAX_MATERIALS, "too many materials")
        blends = [
            f"{i} ({str(m.get('name', ''))[:60]})"
            for i, m in enumerate(materials)
            if m.get("alphaMode") == "BLEND"
        ]
        require(
            not blends,
            "Continuous BLEND is not supported on "
            + ", ".join(blends)
            + ". Use opaque geometry or prepare-glb for explicit cutouts.",
        )
        self.materials = [Material(self, m) for m in materials]
        self._default = None
        self.offset = 0
        self.parts = []
        self.extra_parts = []
        self.separate_uv = False
        self.triangles = 0
        self.vertices = 0
        self.source_rows = 0
        scene = take(doc["scenes"], doc.get("scene", 0))
        seen = set()

        def visit(index, parent, depth):
            require(index not in seen and depth < 128, "node cycle or excessive depth")
            seen.add(index)
            node = take(doc["nodes"], index)
            require("skin" not in node, "unsupported skin")
            world = parent @ put(node)
            if "mesh" in node:
                mesh = take(doc["meshes"], node["mesh"])
                for prim in mesh["primitives"]:
                    self.add(prim, world)
            for child in node.get("children", []):
                visit(child, world, depth + 1)

        self.skin = None
        if doc.get("skins") or shapes:
            from .skin import Skeleton

            self.skin = Skeleton(self, scene)
        else:
            for node in scene.get("nodes", []):
                visit(node, np.eye(4), 0)
        require(self.parts, "no triangles in active scene")
        self.low = np.min([p[0].min(0) for p in self.parts], axis=0)
        self.high = np.max([p[0].max(0) for p in self.parts], axis=0)
        self.image_cache = {}
        self.masked = any(m.masked for m in self.materials)
        auxiliary = self.masked or any(mat.split_ao for mat in self.materials)
        self.auxiliary = np.concatenate(self.extra_parts) if auxiliary else None
        self.extra_parts.clear()

    def view(self, k):
        v = take(self.data["bufferViews"], k)
        start = v.get("byteOffset", 0)
        size = v["byteLength"]
        require(
            v.get("buffer") == 0 and 0 <= start < start + size <= len(self.buffer), "invalid bufferView"
        )
        require(not v.get("extensions"), "compressed views are not supported")
        return self.buffer[start : start + size]

    def array(self, k, width, integer=False, *, morph=False):
        a = take(self.data["accessors"], k)
        require(morph or "sparse" not in a, "expand sparse non-morph accessors")
        c = a["componentType"]
        if integer:
            require(c in (5121, 5123, 5125) and not a.get("normalized", False), "invalid index accessor")
        dtype = np.dtype(COMPONENTS[c])
        dim = WIDTHS[a["type"]]
        require(dim in width, "wrong accessor shape")
        n = a["count"]
        require(type(n) is int and 0 < n <= 6_000_000, "invalid accessor length")
        if "bufferView" in a:
            data = self.view(a["bufferView"])
            v = self.data["bufferViews"][a["bufferView"]]
            offset = a.get("byteOffset", 0)
            stride = v.get("byteStride", dim * dtype.itemsize)
            require(
                type(offset) is int
                and type(stride) is int
                and 0 <= offset
                and dim * dtype.itemsize <= stride <= 252
                and offset + stride * (n - 1) + dim * dtype.itemsize <= len(data),
                "accessor exceeds view",
            )
            matrix = np.ndarray(
                (n, dim), dtype, buffer=data, offset=offset, strides=(stride, dtype.itemsize)
            )
        else:
            require(morph and not a.get("byteOffset"), "missing bufferView")
            matrix = np.zeros((n, dim), dtype=dtype)
        if "sparse" in a:
            matrix = self.sparse_morph(matrix, a["sparse"])
        if integer:
            return matrix
        result = matrix.astype("d")
        if a.get("normalized"):
            require(dtype.kind in "ui", "only integer components may be normalized")
            result = np.maximum(-1, result / np.iinfo(dtype).max)
        require(np.isfinite(result).all(), "non-finite accessor")
        return result

    def sparse_morph(self, base, sparse):
        """glTF sparse overrides are tightly packed, unique and ascending."""
        rows, dim = base.shape
        count = sparse["count"]
        require(type(count) is int and 0 < count <= rows, "invalid sparse count")

        def block(kind, dtype, width):
            item = sparse[kind]
            view = self.view(item["bufferView"])
            require("byteStride" not in self.data["bufferViews"][item["bufferView"]], "strided sparse data")
            offset = item.get("byteOffset", 0)
            n = count * width
            require(
                type(offset) is int
                and offset >= 0
                and offset % dtype.itemsize == 0
                and offset + n * dtype.itemsize <= len(view),
                "invalid sparse block",
            )
            return np.frombuffer(view, dtype=dtype, count=n, offset=offset)

        c = sparse["indices"]["componentType"]
        require(c in (5121, 5123, 5125), "invalid sparse index component")
        indices = block("indices", np.dtype(COMPONENTS[c]), 1)
        require(
            indices[-1] < rows and np.all(indices[:-1] < indices[1:]), "invalid sparse index order or range"
        )
        out = base.copy()
        out[indices] = block("values", base.dtype, dim).reshape(count, dim)
        return out

    def add(self, prim, m, *, actor=False):
        require(
            prim.get("mode", 4) == 4 and (actor or not prim.get("targets")) and not prim.get("extensions"),
            "use uncompressed TRIANGLES and load morphs as library.actor@1",
        )
        attrs = prim["attributes"]
        xyz = self.array(attrs["POSITION"], (3,))
        n = len(xyz)
        # A tailored outfit often shares the entire garment across several
        # indexed material groups. Bound source work separately from live rows.
        self.source_rows += n
        require(n <= 2_000_000 and self.source_rows <= 12_000_000, "excessive source vertices")
        if "indices" in prim:
            ix = self.array(prim["indices"], (1,), True).ravel()
        else:
            ix = np.arange(n)
        self.triangles += len(ix) // 3
        require(
            self.triangles <= 2_000_000 and len(ix) % 3 == 0 and ix.max() < n,
            "invalid or excessive triangle indices",
        )
        faces = ix.reshape(-1, 3).astype("i")
        used = None
        if actor and "NORMAL" in attrs and "indices" in prim and not prim.get("targets"):
            unique, inverse = np.unique(ix, return_inverse=True)
            if len(unique) < n:
                used = unique
                faces = inverse.reshape(-1, 3).astype("i")
        self.vertices += len(used) if used is not None else n
        require(self.vertices <= 2_000_000, "too many vertices across nodes")
        if "material" not in prim and self._default is None:
            self._default = len(self.materials)
            self.materials.append(Material(self, {}))
        material = prim.get("material", self._default)
        mat = take(self.materials, material)
        if "top_normal" in mat.maps and "normal" not in mat.maps:
            require(
                "NORMAL" in attrs and "TANGENT" in attrs,
                "clearcoat normal needs a base normal map or NORMAL and TANGENT",
            )
            require(len(self.array(attrs["TANGENT"], (4,))) == n, "tangent length differs")
        require(
            not mat.maps or "TEXCOORD_0" in attrs or (set(mat.maps) == {"ao"} and mat.ao_uv == 1),
            "textured primitive is missing TEXCOORD_0",
        )
        uv = self.array(attrs["TEXCOORD_0"], (2,)) if "TEXCOORD_0" in attrs else np.zeros((n, 2))
        ao_uv = uv
        if mat.ao_uv == 1:
            require("TEXCOORD_1" in attrs, "occlusion map requires TEXCOORD_1")
            ao_uv = self.array(attrs["TEXCOORD_1"], (2,))
            require(len(ao_uv) == n, "secondary UV length differs")
            self.separate_uv = True
        uv = mapped(uv, mat.mapping)
        ao_uv = mapped(ao_uv, mat.ao_mapping) if mat.split_ao else uv
        color = self.array(attrs["COLOR_0"], (3, 4)) if "COLOR_0" in attrs else np.ones((n, 3))
        alpha = np.full(n, mat.opacity)
        if color.shape[1] == 4:
            require(len(color) == n, "vertex attributes differ in length")
            alpha *= np.clip(color[:, 3], 0.0, 1.0)
            color = color[:, :3]
        require(len(uv) == len(color) == n, "vertex attributes differ in length")
        color = np.clip(color * mat.factor, 0, 1) ** (1 / 2.2)
        A = m[:3, :3]
        xyz = xyz @ A.T + m[:3, 3]
        if np.linalg.det(A) < 0:
            faces = faces[:, ::-1]
        if used is not None:
            xyz, color, uv, ao_uv, alpha = (a[used] for a in (xyz, color, uv, ao_uv, alpha))
        if mat.translucency:
            translucency.closed_shell(xyz, faces)
        if "NORMAL" in attrs:
            normals = geo.unit(self.array(attrs["NORMAL"], (3,)) @ np.linalg.inv(A))
            require(len(normals) == n, "normal count mismatch")
            if used is not None:
                normals = normals[used]
        else:
            # Missing normals mean flat faces under glTF.
            xyz = xyz[faces.ravel()]
            color = color[faces.ravel()]
            uv = uv[faces.ravel()]
            ao_uv = ao_uv[faces.ravel()]
            alpha = alpha[faces.ravel()]
            faces = np.arange(len(xyz), dtype="i").reshape(-1, 3)
            normals = geo.unit(np.cross(xyz[1::3] - xyz[::3], xyz[2::3] - xyz[::3])).repeat(3, axis=0)
        self.extra_parts.append(np.column_stack((ao_uv, alpha)).astype("f"))
        self.parts.append((xyz, faces, normals, color, uv, material))
        return used

    def image(self, i, n):
        key = (i, n)
        if key in self.image_cache:
            return self.image_cache[key]
        img = take(self.data["images"], i)
        with Image.open(io.BytesIO(self.view(img["bufferView"]))) as f:
            f.draft("RGB", (n, n))
            out = np.asarray(f.convert("RGB").resize((n, n), Image.Resampling.LANCZOS, reducing_gap=3))
        if n <= 512:
            self.image_cache[key] = out
        return out

    def describe(self):
        return dict(
            kind="mesh",
            **(self.skin.describe() if self.skin else {}),
            triangles=self.triangles,
            vertices=self.vertices,
            materials=len(self.materials),
            images=self.image_sizes,
            occlusion_uv1=self.separate_uv,
            masked_materials=sum(m.masked for m in self.materials),
            clearcoat_materials=sum(m.varnish > 0 for m in self.materials),
            spectral_materials=sum(bool(m.diffusion_mm) for m in self.materials),
            translucent_materials=sum(bool(m.translucency) for m in self.materials),
            lower=self.low,
            upper=self.high,
            size_m=self.high - self.low,
        )


def alignment(model, origin, up="+y", front="+z"):
    """Remap authored axes with a proper rotation, then choose the support in that frame."""

    def axis(name):
        return np.eye(3)["xyz".index(name[1])] * (1 if name[0] == "+" else -1)

    y, z = axis(up), axis(front)
    require(not y @ z, "up and front axes must be perpendicular")
    matrix = np.stack((np.cross(y, z), y, z))
    endpoints = np.stack((model.low, model.high)) @ matrix.T
    low, high = endpoints.min(0), endpoints.max(0)
    pivot = (low + high) * 0.5
    if origin == "authored":
        pivot = np.zeros(3)
    elif origin in ("base", "foot"):
        pivot[1] = low[1]
        if origin == "foot":
            # Use the bottom footprint instead of centring an overhanging shade or arm.
            cutoff = low[1] + max(1e-8, (high[1] - low[1]) * 0.001)
            points = [xyz[xyz @ y <= cutoff] @ matrix.T for xyz, *_ in model.parts]
            plane = np.concatenate(points)[:, [0, 2]]
            pivot[[0, 2]] = (plane.min(0) + plane.max(0)) / 2
    return matrix, pivot, low, high


def material_report(model):
    """Only material slots actually referenced by the active mesh count as evidence."""
    active = sorted({part[-1] for part in model.parts})
    maps = {}
    for i in active:
        for slot, image in model.materials[i].maps.items():
            maps[slot] = max(maps.get(slot, 0), min(model.image_sizes[image]))
    return dict(
        slots=len(active),
        maps_px=maps,
        masked=sum(model.materials[i].masked for i in active),
        fallback=model._default in active,
    )


def build(source, model, origin, scale, up="+y", front="+z", **_):
    matrix, pivot, _, _ = alignment(model, origin, up, front)
    for xyz, f, n, c, uv, material in model.parts:
        if up != "+y" or front != "+z":
            xyz, n = xyz @ matrix.T, n @ matrix.T
        geo.emit((xyz - pivot) * scale, f, n, FIRST + model.offset + material, c, uv)


def actor(source, model, **_):
    """Vertex layout at bind time. Player supplies positions and normals at render time."""
    require(model.skin is not None, "actor needs a skin or morphs")
    build(source, model, "authored", 1.0)


def layer_plan(materials, limit):
    """Two bounded pools. Small attachments shouldn't evict a high-detail surface."""
    sizes = [max((max(m.model.image_sizes[i]) for i in m.maps.values()), default=1) for m in materials]
    wanted = min(4096, limit, 2 ** (max(sizes, default=1) - 1).bit_length())
    small = min(2048, wanted)
    budget = 16 * 1024**2
    while small * small * len(materials) > budget:
        small //= 2
    # Prefer large sources. Material index is the stable tie-breaker.
    high = sorted((i for i, size in enumerate(sizes) if size > small), key=lambda i: -sizes[i])
    large = wanted if high and wanted > small else 1
    high = high[: budget // (large * large)] if large > small else []
    detail = set(high)
    return (small, [i for i in range(len(sizes)) if i not in detail]), (large, high)


def gpu_layers(ctx, materials, limit):
    """Each pool has independent mip chains. The fourth metadata value selects its slice."""
    import moderngl as gl

    layers = max(1, len(materials))
    rows = 6
    metadata = np.zeros((rows, layers, 4), np.float32)
    textures = {}
    for pool, (n, indices) in enumerate(layer_plan(materials, limit)):
        size = (n, n, len(indices)) if indices else (1, 1, 1)
        packed = any(
            materials[i].varnish and {"top", "top_rough", "top_normal"}.intersection(materials[i].maps)
            for i in indices
        )
        arrays = [ctx.texture_array(size, 4 if packed else 3, dtype="f1", alignment=1) for _ in range(4)]
        prefix = "propDetail" if pool else "prop"
        for suffix, t in zip(("Base", "ORM", "Normal", "Emission"), arrays):
            textures[prefix + suffix] = t
        for slot, index in enumerate(indices):
            m = materials[index]
            metadata[0, index] = [*m.wrap, m.scale, m.strength]
            layer = -(slot + 1) if pool else slot
            metadata[1, index] = [*m.ao_wrap, float(m.split_ao or m.ao_wrap != m.wrap), layer]
            metadata[2, index] = [m.scatter, m.fiber, m.coat, float(bool(m.diffusion_mm))]
            metadata[5, index] = m.normal_uv
            metadata[3, index] = [
                m.varnish,
                m.varnish_rough,
                m.varnish_scale if "top_normal" in m.maps else 0,
                float(packed),
            ]
            if m.translucency:
                metadata[4, index] = m.translucency
            for t, arr in zip(arrays, m.film_maps(n, packed), strict=True):
                t.write(np.ascontiguousarray(arr), viewport=(0, 0, slot, n, n, 1), alignment=1)
    for t in textures.values():
        t.build_mipmaps()
        t.filter = (gl.LINEAR_MIPMAP_LINEAR, gl.LINEAR)
        t.anisotropy = min(4.0, ctx.max_anisotropy)
    textures["propLayers"] = ctx.texture((layers, rows), 4, metadata, dtype="f4")
    return textures
