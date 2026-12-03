"""Deterministic coverage for triangles, partial overlaps, and GLB preservation."""
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
import unittest

import bpy

from asset_postprocess import Options, existing_file, scan
import glb_mesh_opt as glb
from mesh_overlap import intersection_area


def two_mesh_glb(*, protect=False, flipped=False, uv_diff=False, blended=False):
    payload = bytearray()
    views, accessors = [], []

    def stream(vals, fmt, typ, size, target):
        payload.extend(b"\0" * (-len(payload) % 4))
        data = struct.pack("<" + fmt*len(vals), *vals)
        views.append({"buffer": 0, "byteOffset": len(payload), "byteLength": len(data), "target": target})
        payload.extend(data)
        accessors.append({"bufferView": len(views)-1, "componentType": {"f": 5126, "H": 5123}[fmt],
                          "count": len(vals)//size, "type": typ})
        return len(accessors)-1

    meshes = []
    for i in range(2):
        pos = stream([0, 0, 0, 2, 0, 0, 0, 2, 0] * 2, "f", "VEC3", 3, 34962)
        accessors[pos].update(min=[0,0,0], max=[2,2,0])
        uv1 = [0,0,1,0,0,1]
        uv2 = [0,0,1,0,.3,1] if uv_diff else uv1
        tex = stream(uv1 + uv2, "f", "VEC2", 2, 34962)
        indices = stream([0,1,2,4,3,5] if flipped else [0,1,2,4,5,3], "H", "SCALAR", 1, 34963)
        meshes.append({"name": f"mesh {i}", "primitives": [{"attributes": {"POSITION": pos,"TEXCOORD_0": tex},
                                                            "indices": indices, "material": 0}]})
    return glb.pack({"asset":{"version":"2.0"}, "scenes":[{"nodes":[0]}], "scene":0,
                     "nodes":[{"name":"Fragile", "children":[1,2], **({"extras":{"qa_protect":True}} if protect else {})},
                              {"mesh":0,"name":"Building A"}, {"mesh":1,"name":"Building B","translation":[3,0,0]}],
                     "meshes":meshes,"buffers":[{"byteLength":len(payload)}],"bufferViews":views,"accessors":accessors,
                     "materials":[{"name":"Stone","doubleSided":True,"alphaMode":"BLEND" if blended else "OPAQUE"}]}, payload)


class BinaryTests(unittest.TestCase):
    def test_duplicate_triangles_and_reusable_resources(self):
        raw = two_mesh_glb()
        safe, r = glb.optimize(raw)
        self.assertEqual((r["removed_triangles"], r["reused_meshes"]), (2, 0))
        self.assertEqual(glb.stats(safe)["triangle_instances"], 2)
        reuse, r = glb.optimize(raw, reuse=True)
        self.assertEqual((r["removed_triangles"], r["reused_meshes"]), (2, 1))
        doc, chunk, _ = glb.unpack(reuse)
        self.assertEqual(glb.stats(reuse)["unique_meshes"], 1)
        self.assertEqual([n.get("mesh") for n in doc["nodes"]], [None, 0, 0])
        self.assertEqual(doc["nodes"][2]["translation"], [3,0,0])
        self.assertEqual(doc["nodes"][0]["children"], [1,2])
        self.assertEqual(glb.optimize(reuse, reuse=True)[0], reuse)
        src, src_chunk, _ = glb.unpack(raw)
        for key in ("POSITION", "TEXCOORD_0"):
            def data(d, b):
                i = d["meshes"][0]["primitives"][0]["attributes"][key]
                view = d["bufferViews"][d["accessors"][i]["bufferView"]]
                return b[view["byteOffset"]:view["byteOffset"]+view["byteLength"]]
            self.assertEqual(data(doc, chunk), data(src, src_chunk))

    def test_reversed_uv_blended_and_protected_left_alone(self):
        for override in ({"flipped": True}, {"uv_diff": True}, {"blended": True}, {"protect": True}):
            with self.subTest(override=override):
                raw = two_mesh_glb(**override)
                self.assertEqual(glb.optimize(raw)[0], raw)
        raw = two_mesh_glb()
        optimized, report = glb.optimize(raw, reuse=True, protected_nodes=("Fragile",))
        self.assertEqual(optimized, raw)
        self.assertEqual(report["protected_meshes"], 2)

    def test_separate_output_from_cli_helper(self):
        with TemporaryDirectory() as t:
            root = Path(t)
            source = root / "source.glb"
            raw = two_mesh_glb()
            source.write_bytes(raw)
            report = existing_file(source, root / "out" / "source.glb", Options("reuse"))
            self.assertTrue(report["copy_written"])
            self.assertEqual(source.read_bytes(), raw)
            derived = root / "out" / "source_reuse.glb"
            self.assertEqual(glb.stats(derived.read_bytes())["unique_meshes"], 1)
            self.assertTrue((root/"out"/"source.overlap.svg").exists())


class ScanTests(unittest.TestCase):
    def test_touch_has_no_area(self):
        self.assertEqual(intersection_area(((0,0),(1,0),(0,1)), ((1,0),(2,0),(1,1))), 0)

    def test_visible_and_opposite_overlap_and_limit(self):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        def tri(name, points, order):
            mesh=bpy.data.meshes.new(name)
            mesh.from_pydata(points, [], [order])
            obj=bpy.data.objects.new(name, mesh)
            bpy.context.collection.objects.link(obj)
            return obj
        a=((0,0,0),(2,0,0),(0,2,0))
        items=[tri("Front",a,(0,1,2)),tri("Back",a,(0,2,1)),
               tri("Crossing",((1,.25,0),(3,.25,0),(1,2.25,0)),(0,1,2)),
               tri("Separate",((1,0,.025),(2,0,.025),(1,2,.025)),(0,1,2))]
        report=scan(items, Options())
        self.assertEqual(report["candidates"], {"same_surface":0,"material_conflict":0,"opposite_surface":1,
                                                "partial_overlap":1,"opposite_partial":1})
        self.assertTrue(report["partial_scan_complete"])
        exact=scan(items, Options(max_checks=0))
        self.assertFalse(exact["partial_scan_complete"])
        self.assertEqual(exact["candidates"]["opposite_surface"],1)
        self.assertEqual(exact["candidates"]["partial_overlap"],0)


if __name__ == "__main__":
    unittest.main()
