"""Report coincident and partially overlapping coplanar triangles, in metres."""
from collections import defaultdict
from itertools import product
from math import floor

import numpy as np


PLANE_EPS = .0001  # 0.1 mm, not a vertex-weld distance
EXACT_EPS = .00001
ANGLE_EPS = .0001  # maximum relative normal deviation (radians)
MIN_AREA = .000001  # ignore edge contacts and sub-mm² slivers
ISSUE_KINDS = ("same_surface", "material_conflict", "opposite_surface", "partial_overlap", "opposite_partial")


def array(collection, prop, dtype, width=1):
    values = np.empty(len(collection) * width, dtype=dtype)
    if values.size:
        collection.foreach_get(prop, values)
    return values.reshape(-1, width) if width > 1 else values


def world_triangles(ob):
    mesh = ob.data
    mesh.calc_loop_triangles()
    matrix = np.asarray(ob.matrix_world, dtype=np.float64)
    verts = array(mesh.vertices, "co", np.float32, 3).astype(np.float64) @ matrix[:3, :3].T + matrix[:3, 3]
    tri = mesh.loop_triangles
    return (verts[array(tri, "vertices", np.int32, 3)], array(tri, "polygon_index", np.int32),
            array(tri, "material_index", np.int32))


def _cross(a, b, p):
    return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])


def intersection_area(a, b):
    """Clip one CCW triangle by another; an edge-only touch has zero area."""
    poly = a
    for p, q in zip(b, (*b[1:], b[0])):
        if not poly:
            return 0.
        clipped = []
        v = poly[-1]
        s = _cross(p, q, v)
        for w in poly:
            t = _cross(p, q, w)
            if (s < 0) != (t < 0):
                k = s / (s - t)
                clipped.append((v[0] + k * (w[0] - v[0]), v[1] + k * (w[1] - v[1])))
            if t >= 0:
                clipped.append(w)
            v, s = w, t
        poly = clipped
    return abs(sum(_cross(poly[0], p, q) for p, q in zip(poly[1:], poly[2:]))) / 2 if len(poly) >= 3 else 0.


def inspect(objects, *, examples=160, max_checks=600_000, label=None):
    """Return a bounded diagnostic; keep all edits and geometry ownership outside it."""
    names, mats, ids, poly_ids, points, mat_ids = [], [], [], [], [], []
    for ob in objects:
        xyz, polys, indices = world_triangles(ob)
        # Compare material identities, including per-object material overrides.
        slots = [s.material for s in ob.material_slots]
        for slot in slots:
            if slot is not None and slot.name not in mats:
                mats.append(slot.name)
        lookup = np.array([-1 if m is None else mats.index(m.name) for m in slots] + [-1], dtype=np.int32)
        points.append(xyz)
        poly_ids.append(polys)
        ids.append(np.full(len(xyz), len(names), dtype=np.int32))
        mat_ids.append(lookup[np.clip(indices, 0, len(slots))])
        names.append(label(ob) if label else ob.name)
    counts = dict.fromkeys(ISSUE_KINDS, 0)
    triangles = np.concatenate(points) if points else np.empty((0, 3, 3), dtype=np.float64)
    if not np.isfinite(triangles).all():
        raise ValueError("Mesh coordinates contain NaN or infinity")
    lo = triangles.min(axis=(0, 1)) if triangles.size else np.zeros(3)
    hi = triangles.max(axis=(0, 1)) if triangles.size else np.zeros(3)
    stats = {"mesh_objects": len(objects), "unique_meshes": len({ob.data.as_pointer() for ob in objects}),
             "triangles": len(triangles), "bounds_z_up_m": [lo.tolist(), hi.tolist()]}
    report = {"geometry": stats, "candidates": counts, "examples": [], "partial_scan_complete": True,
              "partial_pair_checks": 0, "plane_tolerance_m": PLANE_EPS, "min_overlap_area_m2": MIN_AREA}
    if not triangles.size:
        return report
    obj_id, polygon, material = map(np.concatenate, (ids, poly_ids, mat_ids))
    normals = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
    lengths = np.linalg.norm(normals, axis=1)
    valid = lengths > 1e-12
    stats["degenerate_triangles"] = int(np.count_nonzero(~valid))
    indices = np.flatnonzero(valid)
    normals[valid] /= lengths[valid, None]
    origin = (lo + hi) / 2
    tile = max(2., float(max(hi - lo)) / 120)
    axis = np.abs(normals).argmax(axis=1)
    winding = normals[np.arange(len(normals)), axis] >= 0
    canonical = normals * np.where(winding[:, None], 1, -1)
    plane_d = np.einsum("ij,ij->i", canonical, triangles[:, 0] - origin)
    area = lengths / 2
    # Keep examples of every issue type, even in scenes with many large contact faces.
    from heapq import heappush, heapreplace
    samples = {name: [] for name in counts}
    per_kind = (examples + len(counts) - 1) // len(counts)
    seq = 0

    def found(kind, i, j, overlap):
        nonlocal seq
        counts[kind] += 1
        seq += 1
        group = samples[kind]
        item = (overlap, seq, kind, int(i), int(j))
        if len(group) < per_kind:
            heappush(group, item)
        elif per_kind and overlap > group[0][0]:
            heapreplace(group, item)

    # Exact geometry lookup runs independently of the capped partial-overlap scan.
    exact = defaultdict(list)
    same_coords = np.rint(triangles / EXACT_EPS).astype(np.int64).tolist()
    for i in indices.tolist():
        key = tuple(sorted(map(tuple, same_coords[i])))
        for j in exact[key]:
            if obj_id[i] == obj_id[j] and polygon[i] == polygon[j]:
                continue
            kind = ("opposite_surface" if winding[i] != winding[j] else
                    "same_surface" if material[i] == material[j] else "material_conflict")
            found(kind, i, j, float(min(area[i], area[j])))
        exact[key].append(i)
    duplicate_id = np.empty(len(triangles), dtype=np.int64)
    for group in exact.values():
        duplicate_id[group] = group[0]
    del exact, same_coords

    # Group nearly parallel triangles by plane, then bucket their 2D bounding boxes.
    # Try adjacent distance buckets so a quantization boundary does not hide a pair.
    plane_key = np.rint(canonical / ANGLE_EPS).astype(np.int32).tolist()
    distance = np.floor(plane_d / PLANE_EPS).astype(np.int64).tolist()
    groups = defaultdict(list)
    idx_axes = axis.tolist()
    if max_checks:
        for i in indices.tolist():
            groups[(idx_axes[i], *plane_key[i])].append(i)
    del plane_key
    checked = 0
    exhausted = not max_checks
    for (ax, *_), members in groups.items():
        if len(members) < 2:
            continue
        u, v = (ax + 1) % 3, (ax + 2) % 3
        coords = triangles[members][:, :, (u, v)]
        bounds = np.column_stack((coords.min(axis=1), coords.max(axis=1))).tolist()
        coords = [tuple(map(tuple, t if winding[i] else t[::-1])) for i, t in zip(members, coords.tolist())]
        cells = defaultdict(list)
        obj_l, poly_l = obj_id[members].tolist(), polygon[members].tolist()
        dp = distance
        for k, i in enumerate(members):
            l, b, r, t = bounds[k]
            col = range(floor(l / tile), floor(r / tile) + 1)
            row = range(floor(b / tile), floor(t / tile) + 1)
            cell_keys = list(product(col, row))
            pile = set()
            for j in (dp[i] - 1, dp[i], dp[i] + 1):
                for c, f in cell_keys:
                    pile.update(cells.get((j, c, f), ()))
            for s in sorted(pile):
                j = members[s]
                if duplicate_id[i] == duplicate_id[j] or (obj_l[k] == obj_l[s] and poly_l[k] == poly_l[s]):
                    continue
                x0, y0, x1, y1 = bounds[s]
                if (min(r, x1) - max(l, x0)) * max(0, min(t, y1) - max(b, y0)) <= MIN_AREA * .5:
                    continue
                if checked >= max_checks:
                    exhausted = True
                    break
                checked += 1
                overlap = intersection_area(coords[k], coords[s])
                if overlap <= MIN_AREA * abs(canonical[i, ax]):
                    continue
                # Check both supporting planes at the actual triangle points.
                if (np.max(np.abs((triangles[i] - triangles[j, 0]) @ canonical[j])) > PLANE_EPS or
                    np.max(np.abs((triangles[j] - triangles[i, 0]) @ canonical[i])) > PLANE_EPS):
                    continue
                kind = "partial_overlap" if winding[i] == winding[j] else "opposite_partial"
                found(kind, i, j, float(overlap / abs(canonical[i, ax])))
            if exhausted:
                break
            for c, f in cell_keys:
                cells[(dp[i], c, f)].append(k)
        if exhausted:
            break
    report["partial_scan_complete"] = not exhausted
    report["partial_pair_checks"] = checked

    def part(i):
        return {"object": names[obj_id[i]], "face": int(polygon[i]), "material": mats[material[i]] if material[i] >= 0 else None,
                "triangle_z_up_m": triangles[i].round(6).tolist()}

    for overlap, _, kind, i, j in sorted((hit for group in samples.values() for hit in group), reverse=True):
        report["examples"].append({"kind": kind, "area_m2": round(overlap, 8), "a": part(i), "b": part(j),
                                   "location_z_up_m": ((triangles[i].mean(axis=0) + triangles[j].mean(axis=0)) / 2).round(6).tolist()})
    return report
