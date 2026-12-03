"""Verify the low-poly vehicle pack: manifests, model coverage, GLB hygiene, previews."""
import json
from pathlib import Path
import unittest

import glb_mesh_opt as glb


ROOT = Path(__file__).resolve().parent.parent
PACK = ROOT / "out" / "vehicles"
COUNTRIES = ("kr", "jp", "us", "es")
CATEGORIES = ("light", "sedan", "taxi", "truck", "bus")
MAX_TRIANGLES = 1200


def manifest():
    return json.loads((PACK / "manifest.json").read_text(encoding="utf-8"))


class VehiclePackTests(unittest.TestCase):
    def setUp(self):
        self.data = manifest()
        self.assets = self.data["assets"]

    def test_market_research_is_recorded_for_every_country(self):
        market = self.data["market"]
        self.assertEqual(market["year"], 2024)
        for country in COUNTRIES:
            block = market[country]
            self.assertGreater(len(block["brands"]), 5, country)
            self.assertGreaterEqual(len(block["top_models"]), 8, country)
            self.assertGreater(sum(block["brands"].values()), 40, country)
            self.assertTrue(block["taxi"] and block["bus"] and block["truck"], country)

    def test_every_country_covers_the_five_categories(self):
        for country in COUNTRIES:
            rows = [a for a in self.assets if a["country"] == country]
            categories = {a["category"] for a in rows}
            self.assertEqual(categories, set(CATEGORIES), country)
            light = [a for a in rows if a["category"] == "light"]
            sedan = [a for a in rows if a["category"] == "sedan"]
            self.assertGreaterEqual(len(light), 3, f"{country} needs 3+ light cars")
            self.assertGreaterEqual(len(sedan), 3, f"{country} needs 3+ sedans")

    def test_lineup_size_and_unique_ids(self):
        ids = [a["id"] for a in self.assets]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(self.data["total_assets"], len(self.assets))
        self.assertEqual(sum(self.data["counts"].values()), len(self.assets))
        self.assertEqual(len(self.assets), 39)

    def test_models_exist_and_are_low_poly(self):
        for asset in self.assets:
            path = PACK / asset["model"]
            self.assertTrue(path.is_file(), asset["model"])
            statistics = glb.stats(path.read_bytes())
            self.assertLessEqual(statistics["triangle_instances"], MAX_TRIANGLES, asset["id"])
            self.assertGreater(statistics["triangle_instances"], 300, asset["id"])
            self.assertEqual(statistics["triangle_instances"], asset["triangles"])

    def test_single_scene_root_with_separate_wheels(self):
        for asset in self.assets:
            doc, _, _ = glb.unpack((PACK / asset["model"]).read_bytes())
            roots = [node for node in doc["nodes"]
                     if not any(node is doc["nodes"][c] for c in
                                [i for n in doc["nodes"] for i in n.get("children", [])])]
            self.assertEqual(len(roots), 1, asset["id"])
            names = [node.get("name", "") for node in doc["nodes"]]
            wheels = [name for name in names if name.startswith("Wheel_")]
            self.assertEqual(len(wheels), asset["wheels"], asset["id"])
            self.assertIn("Body", names, asset["id"])

    def test_wheels_touch_the_ground_and_size_matches_manifest(self):
        for asset in self.assets:
            doc, _, _ = glb.unpack((PACK / asset["model"]).read_bytes())
            lo = [1e9] * 3
            hi = [-1e9] * 3
            for node in doc["nodes"]:
                if "mesh" not in node:
                    continue
                translation = node.get("translation", [0, 0, 0])
                for primitive in doc["meshes"][node["mesh"]]["primitives"]:
                    accessor = doc["accessors"][primitive["attributes"]["POSITION"]]
                    for axis in range(3):
                        lo[axis] = min(lo[axis], accessor["min"][axis] + translation[axis])
                        hi[axis] = max(hi[axis], accessor["max"][axis] + translation[axis])
            # Mesh-local axes follow the export orientation, so compare sorted extents.
            size = sorted(round(hi[axis] - lo[axis], 3) for axis in range(3))
            expected = sorted(asset["dimensions_m"])
            for got, want in zip(size, expected):
                self.assertAlmostEqual(got, want, delta=.02, msg=asset["id"])
            # Exported meshes are Y-up: the polygon tyres must rest on y = 0.
            self.assertAlmostEqual(lo[1], 0.0, delta=.01, msg=f"{asset['id']} floats")
            self.assertGreater(size[2], size[1], asset["id"])
            self.assertGreater(size[2], 1.4, asset["id"])

    def test_overlap_reports_are_clean(self):
        for asset in self.assets:
            report = PACK / asset["model"].replace(".glb", ".meshqa.json")
            self.assertTrue(report.is_file(), asset["model"])
            data = json.loads(report.read_text(encoding="utf-8"))
            self.assertEqual(data["geometry"]["degenerate_triangles"], 0, asset["id"])
            self.assertEqual(data["candidates"]["same_surface"], 0, asset["id"])
            self.assertAlmostEqual(data["geometry"]["bounds_z_up_m"][0][2], 0.0, delta=.01)

    def test_previews_and_catalogues_exist(self):
        for asset in self.assets:
            self.assertTrue((PACK / asset["preview"]).is_file(), asset["preview"])
        for name in ("catalog.png", "catalog_kr.png", "catalog_jp.png",
                     "catalog_us.png", "catalog_es.png", "lineup_kr.png",
                     "lineup_jp.png", "lineup_us.png", "lineup_es.png"):
            self.assertTrue((PACK / name).is_file(), name)

    def test_every_asset_cites_a_real_model_and_market_share(self):
        for asset in self.assets:
            self.assertTrue(asset["represents"], asset["id"])
            self.assertTrue(asset["market_share"], asset["id"])
            self.assertIn(asset["category_label"], {"경차", "소형차", "세단", "택시", "트럭", "버스"})


if __name__ == "__main__":
    unittest.main()
