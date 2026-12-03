"""Lossless edits to plain embedded GLBs: repeated triangles and optional mesh reuse."""
from collections import Counter
from fnmatch import fnmatchcase
from hashlib import sha256
import json
import re
import struct


JSON, BIN, ELEMENTS = 0x4E4F534A, 0x004E4942, 34963
WIDTHS = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}
COMPONENTS = {5120: 1, 5121: 1, 5122: 2, 5123: 2, 5125: 4, 5126: 4}
INDEX_FORMAT = {5121: "B", 5123: "H", 5125: "I"}
SAFE_EXTENSIONS = {"KHR_materials_emissive_strength", "KHR_materials_unlit", "KHR_materials_clearcoat",
                   "KHR_materials_specular", "KHR_materials_ior", "KHR_materials_transmission",
                   "KHR_materials_volume", "KHR_texture_transform", "KHR_lights_punctual"}
PROTECTED_NAME = re.compile(r"fractur|destruct|break[ _.-]?(?:group|able)|debris|collider|collision|hitbox|"
                            r"\bsign\b|signboard|signage|lettering|decal|billboard|\blod[ _.-]?\d", re.I)


def unpack(raw):
    if len(raw) < 20:
        raise ValueError("Truncated GLB")
    magic, version, length, n, fmt = struct.unpack_from("<4s4I", raw)
    if (magic, version, length, fmt) != (b"glTF", 2, len(raw), JSON) or 20 + n > len(raw):
        raise ValueError("Invalid GLB 2.0 header")
    doc = json.loads(raw[20:20+n])
    offset = 20+n
    payload = b""
    extra = False
    seen_bin = False
    while offset < len(raw):
        if offset + 8 > len(raw):
            raise ValueError("Truncated GLB chunk")
        size, kind = struct.unpack_from("<II", raw, offset)
        offset += 8
        if offset + size > len(raw):
            raise ValueError("Truncated GLB data")
        if kind == BIN and not seen_bin:
            payload = raw[offset:offset+size]
            seen_bin = True
        else:
            extra = True
        offset += size
    return doc, payload, extra


def pack(doc, payload):
    block = json.dumps(doc, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")
    block += b" " * (-len(block) % 4)
    binary = bytes(payload) + b"\x00" * (-len(payload) % 4)
    result = struct.pack("<4s4I", b"glTF", 2, 28 + len(block) + len(binary), len(block), JSON)
    return result + block + struct.pack("<II", len(binary), BIN) + binary


def named_protection(name, patterns=()):
    return bool(PROTECTED_NAME.search(name) or any(fnmatchcase(name.casefold(), p.casefold()) for p in patterns))


def protected_resources(doc, patterns=(), protected_nodes=()):
    nodes = doc.get("nodes", [])
    explicit = set(protected_nodes)
    def marked(record):
        extras = record.get("extras")
        return isinstance(extras, dict) and extras.get("qa_protect")
    blocked = {i for i, node in enumerate(nodes)
               if node.get("name", "") in explicit or named_protection(node.get("name", ""), patterns)
               or marked(node) or "skin" in node}
    pending = list(blocked)
    while pending:
        for i in nodes[pending.pop()].get("children", []):
            if i not in blocked:
                pending.append(i)
                blocked.add(i)
    return {nodes[i]["mesh"] for i in blocked if "mesh" in nodes[i]} | {
        i for i, mesh in enumerate(doc.get("meshes", []))
        if named_protection(mesh.get("name", ""), patterns) or marked(mesh)}


def _accessor_references(doc):
    """Locations of accessor IDs in glTF core geometry (animation/skin handled conservatively)."""
    for mesh in doc.get("meshes", []):
        for prim in mesh["primitives"]:
            if "indices" in prim:
                yield prim, "indices"
            for stream in (prim.get("attributes", {}), *prim.get("targets", [])):
                for key in stream:
                    yield stream, key
    for skin in doc.get("skins", []):
        if "inverseBindMatrices" in skin:
            yield skin, "inverseBindMatrices"
    for anim in doc.get("animations", []):
        for sampler in anim["samplers"]:
            yield sampler, "input"
            yield sampler, "output"


def _view_references(value):
    if isinstance(value, dict):
        for key, item in value.items():
            if key == "bufferView" and isinstance(item, int):
                yield value, key
            elif key != "extras":
                yield from _view_references(item)
    elif isinstance(value, list):
        for item in value:
            yield from _view_references(item)


def _view_bytes(view, binary):
    start = view.get("byteOffset", 0)
    end = start + view["byteLength"]
    if view.get("buffer") != 0 or not 0 <= start <= end <= len(binary):
        raise ValueError("Invalid embedded bufferView range")
    return memoryview(binary)[start:end]


def _stream(doc, binary, index, overrides):
    acc = doc["accessors"][index]
    if "sparse" in acc or "bufferView" not in acc or acc.get("extensions"):
        return None
    stride = COMPONENTS.get(acc["componentType"], 0) * WIDTHS.get(acc["type"], 0)
    view = doc["bufferViews"][acc["bufferView"]]
    if not stride or view.get("extensions"):
        return None
    data = memoryview(overrides[acc["bufferView"]]) if acc["bufferView"] in overrides else _view_bytes(view, binary)
    byte_stride, offset = view.get("byteStride", stride), acc.get("byteOffset", 0)
    count = acc["count"]
    end = offset if not count else offset + stride + (count - 1) * byte_stride
    if not (count >= 0 and byte_stride >= stride and 0 <= offset <= end <= len(data)):
        raise ValueError("Invalid accessor byte range")
    return data, offset, byte_stride, stride


def _material_ok(doc, prim):
    mat = doc.get("materials", [])[prim["material"]] if "material" in prim else {}
    return mat.get("alphaMode", "OPAQUE") == "OPAQUE" and not (
        {"KHR_materials_transmission", "KHR_materials_volume"} & mat.get("extensions", {}).keys())


def _eligible(doc, i, mesh, protected):
    return (i not in protected and not mesh.get("weights") and not mesh.get("extras") and not mesh.get("extensions")
            and all(not p.get("targets") and not p.get("extras") and not p.get("extensions") and _material_ok(doc, p)
                    for p in mesh["primitives"]))


def stats(raw):
    doc, _, _ = unpack(raw)
    meshes = doc.get("meshes", [])
    refs = [o["mesh"] for o in doc.get("nodes", []) if "mesh" in o]
    used = set(refs)
    def tri(p):
        return (doc["accessors"][p["indices"] if "indices" in p else p["attributes"]["POSITION"]]["count"] // 3
                if p.get("mode", 4) == 4 else 0)
    return {"bytes": len(raw), "nodes": len(doc.get("nodes", [])), "mesh_nodes": len(refs), "unique_meshes": len(used),
            "mesh_primitives": sum(len(meshes[i]["primitives"]) for i in used),
            "primitive_instances": sum(len(meshes[i]["primitives"]) for i in refs),
            "triangle_instances": sum(tri(p) for i in refs for p in meshes[i]["primitives"])}


def optimize(raw, *, reuse=False, patterns=(), protected_nodes=()):
    """Preserve scene graph and every vertex stream; edit only proven compatible indices."""
    doc, binary, extra = unpack(raw)
    meshes, views = doc.get("meshes", []), doc.get("bufferViews", [])
    info = {"removed_triangles": 0, "reused_meshes": 0, "protected_meshes": 0, "notes": []}
    buffers = doc.get("buffers", [])
    if (extra or len(buffers) != 1 or buffers[0].get("uri") or not binary or doc.get("animations") or doc.get("skins")
            or (set(doc.get("extensionsUsed", [])) | set(doc.get("extensionsRequired", []))) - SAFE_EXTENSIONS
            or any(v.get("extensions") for v in views)):
        info["notes"].append("Unsupported layout, animation/skin, external buffer or extension: no geometry changed")
        return raw, info
    protected = protected_resources(doc, patterns, protected_nodes)
    info["protected_meshes"] = len(protected)
    eligible = [i for i, mesh in enumerate(meshes) if _eligible(doc, i, mesh, protected)]
    view_refs = Counter(owner[key] for owner, key in _view_references(doc))
    acc_refs = Counter(owner[key] for owner, key in _accessor_references(doc))
    overrides = {}
    for mesh_id in eligible:
        for prim in meshes[mesh_id]["primitives"]:
            if prim.get("mode", 4) != 4 or "indices" not in prim or "POSITION" not in prim.get("attributes", {}):
                continue
            acc_id = prim["indices"]
            acc = doc["accessors"][acc_id]
            vi = acc.get("bufferView")
            if (vi is None or acc_refs[acc_id] != 1 or view_refs[vi] != 1 or acc.get("sparse") or acc.get("byteOffset", 0)
                    or acc.get("extensions") or acc.get("type") != "SCALAR" or acc.get("normalized")):
                continue
            view, fmt = views[vi], INDEX_FORMAT.get(acc["componentType"])
            count = acc["count"]
            if not fmt or count % 3 or view.get("target") != ELEMENTS or view.get("byteStride") or view["byteLength"] != struct.calcsize(fmt)*count:
                continue
            streams = [_stream(doc, binary, i, overrides) for i in prim["attributes"].values()]
            if any(s is None for s in streams):
                continue
            indices = [row[0] for row in struct.iter_unpack("<" + fmt, _view_bytes(view, binary))]
            if not indices or max(indices) >= min(doc["accessors"][i]["count"] for i in prim["attributes"].values()):
                continue
            # Use full byte equality, not spatial tolerance; each UV, normal, color, etc. must match.
            cache = {}
            def vertex(i):
                if i not in cache:
                    cache[i] = b"".join(s[off+i*step:off+i*step+width] for s, off, step, width in streams)
                return cache[i]
            known, kept = set(), []
            for a, b, c in zip(indices[::3], indices[1::3], indices[2::3]):
                x, y, z = vertex(a), vertex(b), vertex(c)
                # A cyclic permutation keeps winding; a mirror is a distinct triangle.
                key = min((x, y, z), (y, z, x), (z, x, y))
                if key not in known or len(set(key)) < 3:
                    kept.extend((a, b, c))
                    known.add(key)
            if len(kept) < count:
                info["removed_triangles"] += (count - len(kept)) // 3
                overrides[vi] = struct.pack("<" + fmt*len(kept), *kept)
                acc["count"] = len(kept)
                if "min" in acc:
                    acc["min"] = [min(kept)]
                if "max" in acc:
                    acc["max"] = [max(kept)]

    if reuse:
        remap = _reuse_map(doc, eligible, binary, overrides)
        if remap:
            for node in doc.get("nodes", []):
                if node.get("mesh") in remap:
                    node["mesh"] = remap[node["mesh"]]
            info["reused_meshes"] = len(remap)
            kept = [i for i in range(len(meshes)) if i not in remap]
            mesh_index = {old: new for new, old in enumerate(kept)}
            for node in doc.get("nodes", []):
                if "mesh" in node:
                    node["mesh"] = mesh_index[node["mesh"]]
            doc["meshes"] = [meshes[i] for i in kept]
            refs = list(_accessor_references(doc))
            subset = sorted({a[k] for a, k in refs})
            id_map = {old: new for new, old in enumerate(subset)}
            for a, k in refs:
                a[k] = id_map[a[k]]
            doc["accessors"] = [doc["accessors"][i] for i in subset]
    if not overrides and not info["reused_meshes"]:
        return raw, info

    refs = list(_view_references(doc))
    subset = sorted({owner[key] for owner, key in refs})
    index = {old: new for new, old in enumerate(subset)}
    for owner, key in refs:
        owner[key] = index[owner[key]]
    data, compact = bytearray(), []
    for i in subset:
        v = views[i]
        chunk = overrides[i] if i in overrides else _view_bytes(v, binary)
        data.extend(b"\0" * (-len(data) % 4))
        compact.append({**v, "byteOffset": len(data), "byteLength": len(chunk)})
        data.extend(chunk)
    doc["bufferViews"] = compact
    buffers[0]["byteLength"] = len(data)
    return pack(doc, data), info


def _reuse_map(doc, eligible, binary, overrides):
    """Match identical complete mesh streams, materials and primitive modes only."""
    stream_keys = {}
    def key(index):
        if index not in stream_keys:
            acc = doc["accessors"][index]
            stream = _stream(doc, binary, index, overrides)
            if stream is None or acc.get("extras"):
                stream_keys[index] = None
            else:
                data, off, step, width = stream
                desc = {k: v for k, v in acc.items() if k not in {"bufferView", "byteOffset", "name"}}
                digest = sha256()
                if step == width:
                    digest.update(data[off:off + step * acc["count"]])
                else:
                    for i in range(acc["count"]):
                        digest.update(data[off+i*step:off+i*step+width])
                stream_keys[index] = (json.dumps(desc, sort_keys=True), digest.digest())
        return stream_keys[index]

    seen, mapping = {}, {}
    for i in eligible:
        parts = []
        for p in doc["meshes"][i]["primitives"]:
            attr = tuple((k, key(a)) for k, a in sorted(p.get("attributes", {}).items()))
            index = key(p["indices"]) if "indices" in p else "non_indexed"
            if index is None or any(a is None for _, a in attr):
                break
            parts.append((p.get("mode", 4), p.get("material", -1), attr, index))
        else:
            signature = tuple(parts)
            if signature in seen:
                mapping[i] = seen[signature]
            else:
                seen[signature] = i
    return mapping
