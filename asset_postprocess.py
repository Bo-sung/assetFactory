"""Rule-based mesh QA shared by Sand3D exports and the existing-GLB batch CLI."""
from dataclasses import dataclass
from html import escape
from pathlib import Path
from tempfile import TemporaryDirectory
from hashlib import sha256
import json

import bpy

import glb_mesh_opt as glb
from mesh_overlap import inspect


MODES = ("off", "audit", "safe", "reuse")


@dataclass(frozen=True)
class Options:
    mode: str = "audit"
    max_checks: int = 600_000
    protect: tuple[str, ...] = ()

    def __post_init__(self):
        if self.mode not in MODES or self.max_checks < 0:
            raise ValueError("Unknown postprocess mode or negative pair-check budget")


def add_arguments(parser, *, existing=False):
    flags = MODES[1:] if existing else MODES
    parser.add_argument("--postprocess", choices=flags, default="audit",
                        help="audit only (default), safe triangle removal, or safe + identical mesh reuse")
    parser.add_argument("--qa-max-checks", type=int, default=Options.max_checks,
                        help="maximum number of partial-overlap pairs to check; 0 skips partial checks")
    parser.add_argument("--qa-protect", action="append", default=[], metavar="GLOB",
                        help="preserve matching part names and all their descendants; repeat as needed")


def options(args):
    return Options(args.postprocess, args.qa_max_checks, tuple(args.qa_protect))


def destination(path, mode):
    path = Path(path)
    return path.with_stem(path.stem + "_" + mode) if mode in {"safe", "reuse"} else path


def _node_path(ob):
    nodes = []
    while ob is not None:
        nodes.append(ob.name)
        ob = ob.parent
    return "/".join(reversed(nodes))


def scan(objects, opts):
    bpy.context.view_layer.update()
    meshes = [ob for ob in objects if ob.type == "MESH"]
    report = inspect(meshes, max_checks=opts.max_checks, label=_node_path)
    modifiers = [ob.name for ob in meshes if len(ob.modifiers)]
    if modifiers:
        report["notes"] = ["Overlap scan uses the base mesh for objects with modifiers", *modifiers]
    return report


def _measure(before, opts, protected=()):
    if opts.mode in {"safe", "reuse"}:
        output, result = glb.optimize(before, reuse=opts.mode == "reuse", patterns=opts.protect, protected_nodes=protected)
        if len(output) > len(before):
            result["notes"].append("Copy left unchanged: optimized stream would be larger")
            result.update(removed_triangles=0, reused_meshes=0)
            output = before
        _verify(before, output, result)
    else:
        output, result = before, {"removed_triangles": 0, "reused_meshes": 0}
    post = {"mode": opts.mode, "changes": result, "before": glb.stats(before), "after": glb.stats(output)}
    post["before_sha256"], post["after_sha256"] = sha256(before).hexdigest(), sha256(output).hexdigest()
    return output, post


def _verify(before, after, changes):
    if after is before or after == before:
        return
    original, _, _ = glb.unpack(before)
    candidate, _, _ = glb.unpack(after)
    # Node transforms, hierarchy, extras, scene selection and materials must not change.
    keep = {"meshes", "accessors", "bufferViews", "buffers", "nodes", "images"}
    pairs = ((k, v) for k, v in original.items() if k not in keep)
    if any(candidate.get(k) != v for k, v in pairs):
        raise ValueError("Optimization changed scene metadata or materials")
    def nodes(doc):
        return [({k: v for k, v in n.items() if k != "mesh"}, "mesh" in n) for n in doc.get("nodes", [])]
    if nodes(candidate) != nodes(original):
        raise ValueError("Optimization changed nodes, hierarchy or transforms")
    pre, post = glb.stats(before), glb.stats(after)
    if (pre["primitive_instances"] != post["primitive_instances"] or post["triangle_instances"] > pre["triangle_instances"]
            or post["unique_meshes"] > pre["unique_meshes"] or post["bytes"] > pre["bytes"]
            or (not changes["removed_triangles"] and post["triangle_instances"] != pre["triangle_instances"])):
        raise ValueError("Optimization failed the counts or size check")


def _atomic(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".mesh-qa-", dir=path.parent) as staging:
        tmp = Path(staging) / path.name
        tmp.write_bytes(data)
        tmp.replace(path)


def overview_svg(report, title):
    """Offline top/side locator: audit positions can be found without re-exporting a GLB."""
    display = {"same_surface": "#be3144", "material_conflict": "#ae4d06", "opposite_surface": "#456ba3",
               "partial_overlap": "#a45b18", "opposite_partial": "#327e82"}
    lo, hi = report["geometry"]["bounds_z_up_m"]
    content = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 438" role="img">',
               '<rect width="1000" height="438" fill="#f4f6f9"/>',
               f'<title>{escape(title)}</title>',
               f'<text x="24" y="34" font-size="19" font-family="sans-serif">{escape(title)}</text>']
    for start, ax2, name in ((16, 1, "XY plan"), (508, 2, "XZ elevation")):
        w, h, top = 472, 304, 67
        k = min((w - 24) / max(hi[0]-lo[0], .01), (h - 24) / max(hi[ax2]-lo[ax2], .01))
        x0 = start + (w - (hi[0]-lo[0])*k)/2
        y0 = top + (h + (hi[ax2]-lo[ax2])*k)/2
        content.append(f'<rect x="{start}" y="{top}" width="{w}" height="{h}" rx="4" fill="white" stroke="#d6dee8"/>')
        content.append(f'<text x="{start+8}" y="{top-7}" font-size="13" font-family="sans-serif">{name}</text>')
        content.append(f'<rect x="{x0:.2f}" y="{y0-(hi[ax2]-lo[ax2])*k:.2f}" width="{(hi[0]-lo[0])*k:.2f}" '
                       f'height="{(hi[ax2]-lo[ax2])*k:.2f}" fill="none" stroke="#a9b7c8" stroke-dasharray="4 4"/>')
        for hit in reversed(report["examples"]):
            rgb = display[hit["kind"]]
            desc = escape(f'{hit["kind"]}: {hit["a"]["object"]} face {hit["a"]["face"]} | {hit["b"]["object"]} face {hit["b"]["face"]}')
            pts = " ".join(f"{x0+(p[0]-lo[0])*k:.2f},{y0-(p[ax2]-lo[ax2])*k:.2f}"
                           for p in hit["a"]["triangle_z_up_m"])
            x, y, z = hit["location_z_up_m"]
            content.append(f'<g><title>{desc}</title><polygon points="{pts}" fill="{rgb}" fill-opacity=".065" '
                           f'stroke="{rgb}" stroke-opacity=".48" stroke-width=".7"/>'
                           f'<circle cx="{x0+(x-lo[0])*k:.2f}" cy="{y0-((y,z)[ax2-1]-lo[ax2])*k:.2f}" r="2" fill="{rgb}"/></g>')
    counts = report["candidates"]
    for k, (name, col) in enumerate(display.items()):
        x, y = 24 + (k % 3)*322, 396 + (k // 3)*21
        content.append(f'<circle cx="{x}" cy="{y-4}" r="4" fill="{col}"/>'
                       f'<text x="{x+9}" y="{y}" font-size="13" font-family="sans-serif">{name}: {counts[name]:,}</text>')
    content.append('</svg>')
    return "\n".join(content) + "\n"


def write_report(report, base):
    base = Path(base)
    _atomic(base.with_suffix(".meshqa.json"), (json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf-8"))
    _atomic(base.with_suffix(".overlap.svg"), overview_svg(report, base.stem).encode("utf-8"))


def _raw_export(root, path):
    scene, layer = bpy.context.scene, bpy.context.view_layer
    previous = scene.name
    selected = list(bpy.context.selected_objects)
    active = layer.objects.active
    try:
        scene.name = root.name
        for ob in selected:
            ob.select_set(False)
        for ob in (root, *root.children_recursive):
            ob.select_set(True)
        result = bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", export_extras=False, use_selection=True)
        if 'FINISHED' not in result or not path.is_file():
            raise RuntimeError(f"GLB export failed: {result}")
    finally:
        for ob in bpy.context.selected_objects:
            ob.select_set(False)
        for ob in selected:
            ob.select_set(True)
        layer.objects.active = active
        scene.name = previous


def export_static(root, out, *, qa=Options()):
    """Audit the metre-scale scene, stage the GLB, then optionally optimize its exact streams."""
    path = destination(out, qa.mode)
    path.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".city-export-", dir=path.parent) as tmp:
        raw = Path(tmp) / path.name
        report = scan(root.children_recursive + [root], qa) if qa.mode != "off" else None
        _raw_export(root, raw)
        if report is None:
            raw.replace(path)
        else:
            protected = [ob.name for ob in (root, *root.children_recursive)
                         if ob.get("qa_protect") or (ob.type == "MESH" and ob.data.get("qa_protect"))]
            payload, after = _measure(raw.read_bytes(), qa, protected)
            report.update(after, asset=path.name, input="Sand3D scene")
            _atomic(path, payload)
            write_report(report, path)
    return path


def existing_file(source, base, opts):
    """Use Blender for inspection, but never round-trip old GLBs through the exporter."""
    source, base = Path(source).resolve(strict=True), Path(base)
    output_path = destination(base, opts.mode)
    sidecars = (base.with_suffix(".meshqa.json"), base.with_suffix(".overlap.svg"))
    if any(path.resolve() == source for path in (*sidecars, output_path)):
        raise ValueError("Output must not target the source GLB")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if 'FINISHED' not in bpy.ops.import_scene.gltf(filepath=str(source)):
        raise ValueError(f"Could not import {source.name}")
    report = scan(list(bpy.context.scene.objects), opts)
    raw = source.read_bytes()
    doc, _, _ = glb.unpack(raw)
    payload, after = _measure(raw, opts)
    copy_written = False
    if opts.mode in {"safe", "reuse"}:
        external = any(item.get("uri") and not item["uri"].startswith("data:")
                       for key in ("buffers", "images") for item in doc.get(key, []))
        if external:
            after["changes"].setdefault("notes", []).append("No copy written: non-embedded resources would not follow the GLB")
            after["after"], after["after_sha256"] = after["before"], after["before_sha256"]
            after["changes"].update(removed_triangles=0, reused_meshes=0)
        else:
            _atomic(output_path, payload)
            copy_written = True
    if len(doc.get("scenes", [])) > 1:
        report.setdefault("notes", []).append("Overlap scan covers the scene imported by Blender")
    report.update(after, asset=output_path.name, input=str(source), input_bytes=len(raw), copy_written=copy_written)
    write_report(report, base)
    return report
