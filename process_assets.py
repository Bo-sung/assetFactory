"""Audit existing Sand3D GLBs, optionally writing lossless copies and an index."""
import argparse
import csv
from io import StringIO
import json
from pathlib import Path

from asset_postprocess import _atomic, add_arguments, destination, existing_file, options


OUT = Path(__file__).resolve().with_name("out")


def finished_assets():
    for name in ("lowpoly_city", "dense_city", "metropolis_city"):
        path = OUT / name / (name + ".glb")
        if path.is_file():
            yield path
    for folder in (
        "korean_buildings",
        "korean_buildings/expansion",
        "world_landmarks",
        "tokyo_buildings",
        "barcelona_buildings",
        "giantess_buildings",
    ):
        base = OUT / folder
        manifest = base / "manifest.json"
        if manifest.is_file():
            for row in json.loads(manifest.read_text(encoding="utf-8"))["assets"]:
                candidate = (base / row["model"]).resolve(strict=True)
                if not candidate.is_relative_to(base.resolve()):
                    raise ValueError(f"Model escapes its asset pack: {row['model']}")
                yield candidate


def inputs(paths, dest):
    for arg in paths:
        path = arg.resolve(strict=True)
        if path.is_dir():
            for p in sorted(path.rglob("*.glb")):
                if not p.is_relative_to(dest) and not p.stem.endswith(("_safe", "_reuse")):
                    yield p.resolve(strict=True)
        elif path.suffix.lower() == ".glb":
            yield path
        else:
            raise ValueError(f"Not a GLB: {arg}")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("paths", type=Path, nargs="*", help="GLBs or folders; defaults to finished cities and building pack exteriors")
    p.add_argument("--out-dir", type=Path, default=OUT / "_mesh_qa", help="reports and copies are written here, never in place")
    add_arguments(p, existing=True)
    args = p.parse_args()
    dest = args.out_dir.resolve()
    opts = options(args)
    sources = list(dict.fromkeys(inputs(args.paths, dest) if args.paths else finished_assets()))
    if not sources:
        p.error("no GLB files matched")
    rows = []
    for source in sources:
        relative = source.relative_to(OUT) if source.is_relative_to(OUT) else Path("external", source.parent.name, source.name)
        target = dest / relative
        if target.resolve() in sources or destination(target, opts.mode).resolve() in sources:
            p.error("choose an output folder that does not overlap source models")
        if any(r.get("report") == target.with_suffix(".meshqa.json").relative_to(dest).as_posix() for r in rows):
            p.error(f"two input paths would write the same report: {target}")
        try:
            report = existing_file(source, target, opts)
        except Exception as exc:
            rows.append({"input": relative.as_posix(), "error": str(exc)})
            print(f"QA ERROR {relative.as_posix()}: {exc}", flush=True)
            continue
        before, after = report["before"], report["after"]
        row = {"input": relative.as_posix(), "report": target.with_suffix(".meshqa.json").relative_to(dest).as_posix(),
               "map": target.with_suffix(".overlap.svg").relative_to(dest).as_posix(),
               "output": destination(target, opts.mode).relative_to(dest).as_posix() if report.get("copy_written") else "",
               **report["candidates"], "partial_scan_complete": report["partial_scan_complete"],
               "triangles_before": before["triangle_instances"], "triangles_after": after["triangle_instances"],
               "unique_meshes_before": before["unique_meshes"], "unique_meshes_after": after["unique_meshes"],
               "bytes_before": before["bytes"], "bytes_after": after["bytes"], "error": ""}
        rows.append(row)
        print(f"QA {relative.as_posix()}: {sum(report['candidates'].values()):,} pairs; "
              f"{before['unique_meshes']:,} -> {after['unique_meshes']:,} mesh resources; "
              f"{before['bytes']:,} -> {after['bytes']:,} B", flush=True)
    fields = list(dict.fromkeys(k for r in rows for k in r))
    csv_data = StringIO()
    writer = csv.DictWriter(csv_data, fieldnames=fields)
    writer.writeheader()
    writer.writerows(rows)
    _atomic(dest / "summary.csv", csv_data.getvalue().encode("utf-8-sig"))
    print(f"QA {len(rows)} files; {sum(bool(r['error']) for r in rows)} failed; {dest/'summary.csv'}")
    return 1 if any(r["error"] for r in rows) else 0


if __name__ == "__main__":
    raise SystemExit(main())
