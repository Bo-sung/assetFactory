"""Assemble one low-poly city from Sand3D parts and validated block layouts."""
import argparse
from collections import defaultdict
from math import cos, pi, sin
from pathlib import Path
import sand3d as s3d

from asset_postprocess import add_arguments, export_static, options
import city_layout as layout
from city_facilities import block_extras


PALETTE = {
    "base": "#9aaea4", "asphalt": "#434e58", "curb": "#bcc3b9", "walk": "#dfd7c6",
    "path": "#cbbba4", "lawn": "#9ebe7d", "park": "#80ac78", "white": "#faf4dd", "stripe": "#efc46f",
    "cream": "#f5deae", "sage": "#92bc9e", "peach": "#e8ad92", "gold": "#e9c477",
    "pale_blue": "#a5c9d0", "chalk": "#f4efe3", "navy": "#456684", "teal": "#387f7d",
    "clay": "#b7604c", "slate": "#46616b", "glass": "#436777", "glint": "#9dc3c7",
    "brick": "#a57460", "wood": "#9a6b52", "bark": "#83634d", "leaf": "#6a9b71",
    "sunleaf": "#8db86e", "pineleaf": "#568c72", "soil": "#876a56", "flower": "#dd876d",
}
ROAD_TOP = .06
SIDEWALK_TOP = .24
YARD_TOP = .255
FLOOR = 3.05
EAVE = .34
PARKING_CROSSING = -13.1


class Parts:
    """One material catalogue and shape vocabulary, regardless of layout author."""

    def __init__(self):
        self.colors = defaultdict(list)

    def tint(self, obj, color):
        self.colors[color].append(obj)
        return obj

    def box(self, name, x, y, z, w, d, h, color):
        return self.tint(s3d.at(s3d.box(name, w, d, h), x=x, y=y, z=z), color)

    def loft(self, name, bottom, top, h, x, y, z, color):
        solid = s3d.loft(name, s3d.at(bottom, z=0), s3d.at(top, z=h))
        return self.tint(s3d.at(solid, x=x, y=y, z=z), color)

    def finish(self):
        for key, objects in self.colors.items():
            for obj in objects:
                for face in obj.data.polygons:
                    face.use_smooth = False
            s3d.material(objects, "plastic" if key in ("glint", "glass") else "concrete",
                         color=PALETTE[key], roughness=.46 if key in ("glint", "glass") else .84)


def roof(kit, w, d, z, kind, color):
    b = kit.box
    ew, ed = w + 2 * EAVE, d + 2 * EAVE
    if kind == "gable":
        inner = s3d.poly([(-ew / 2, 0), (ew / 2, 0), (0, .29 * w)])
        shell = s3d.extrude("Pitched roof", inner, ed, both=True)
        return [kit.tint(s3d.at(shell, z=z, rx=90), color),
                b("Eave band", 0, 0, z - .16, ew, ed, .16, color),
                b("Chimney", .22 * w, .23 * d, z + .11 * w, .62, .58, 1.35, "brick"),
                b("Chimney cap", .22 * w, .23 * d, z + .11 * w + 1.35, .75, .69, .17, "slate")]
    if kind == "hip":
        return [kit.loft("Hipped roof", s3d.rect(ew, ed), s3d.rect(w * .62, d * .26),
                         .23 * w, 0, 0, z, color),
                b("Eave band", 0, 0, z - .16, ew, ed, .16, color)]
    return [b("Cap", 0, 0, z - .12, ew, ed, .30, color),
            b("Inset roof", 0, 0, z + .18, w - .54, d - .54, .12, "curb"),
            b("Roof vent", .24 * w, .22 * d, z + .30, w * .19, .86, .47, "slate")]


def window(kit, x, y, z, w, h, facing):
    """Painted frame, inset blue pane and one highlight, facing outwards."""
    b = kit.box
    parts = [b("Window sill", 0, -.045, -.04, w + .24, .28, .14, "chalk"),
             b("Window frame", 0, 0, 0, w + .16, .20, h + .16, "chalk"),
             b("Window pane", 0, -.11, .08, w, .06, h, "glass"),
             b("Window glint", -.29 * w, -.15, .17, .08 * w, .035, h - .18, "glint")]
    return s3d.at(s3d.group("Window module", parts), x=x, y=y, z=z, rz=facing)


def entrance(kit, w, d, oak, canopy):
    b = kit.box
    y = -d / 2
    entry = [b("Stoop", 0, y - .44, 0, w + .70, 1.06, .12, "path"),
             b("Door surround", 0, y, .12, w + .20, .19, 2.18, "chalk"),
             b("Door", 0, y - .10, .13, w, .075, 2.06, "wood" if oak else "teal"),
             b("Door glass", 0, y - .152, 1.34, w - .32, .045, .70, "glass"),
             b("Entry light", 0, y - .13, 2.44, .36, .20, .20, "stripe")]
    if canopy:
        entry += [b("Canopy", 0, y - .60, 2.58, w + .95, 1.60, .24, canopy),
                  b("Canopy trim", 0, y - 1.35, 2.55, w + .98, .13, .31, "chalk")]
    return entry


def building(kit, block, number, lot):
    b = kit.box
    w, d = layout.TYPES[lot.kind].size
    wall, top, trim = layout.SCHEMES[lot.scheme]
    z = lot.floors * FLOOR
    commercial = lot.kind in {"shop", "cafe", "pharmacy", "office", "clinic"}
    landmark = lot.kind in {"police", "hospital"}
    if landmark:
        wall, trim = ("chalk", "teal") if lot.kind == "hospital" else ("navy", "pale_blue")
    shell = [b("Foundation", 0, 0, 0, w + .13, d + .13, .22, "path"),
             b("Masonry", 0, 0, .22, w, d, z - .22, wall)]
    shell.extend(roof(kit, w, d, z, lot.roof, top))
    shell.extend(entrance(kit, 2.2 if landmark else (1.62 if commercial else 1.22), d,
                          lot.kind in {"house", "rowhouse"}, trim if commercial or landmark else None))
    wx, wh = (1.65, 1.35) if commercial or landmark else (1.17, 1.30)
    for f in range(lot.floors):
        sill = f * FLOOR + .91
        front_bays = (-.34 * w, -.17 * w, .17 * w, .34 * w) if landmark else (-.28 * w, .28 * w)
        for px in front_bays:
            shell.append(window(kit, px, -d / 2 - .018, sill, wx, wh, 0))
        if f:
            shell.append(window(kit, 0, -d / 2 - .018, sill, wx, wh, 0))
        for py in (-.24 * d, .24 * d):
            shell += [window(kit, w / 2 + .018, py, sill, wx, wh, 90),
                      window(kit, -w / 2 - .018, py, sill, wx, wh, 270)]
        for px in (-.24 * w, .24 * w):
            shell.append(window(kit, px, d / 2 + .018, sill, wx, wh, 180))
        if f:
            shell.append(b("Storey band", 0, 0, f * FLOOR + .03, w + .12, d + .12, .14, trim))
    name = f"{block} building {number:02} — {lot.kind}"
    return s3d.at(s3d.group(name, shell), x=lot.x, y=lot.y, z=YARD_TOP, rz=layout.FACING[lot.face])


def regular_polygon(sides, radius, turn=0):
    return s3d.poly([(radius * cos(2 * pi * k / sides + turn), radius * sin(2 * pi * k / sides + turn))
                     for k in range(sides)])


def tree(kit, x, y, size=1.0, leaf="leaf"):
    profile = regular_polygon(6, .19 * size)
    trunk = kit.tint(s3d.at(s3d.extrude("Trunk", profile, 2.25 * size), x=x, y=y, z=YARD_TOP), "bark")
    base = YARD_TOP + 1.45 * size
    shape = lambda r: regular_polygon(7, size * r, pi / 7)
    return s3d.group("Street tree", trunk,
                     kit.loft("Lower crown", shape(.89), shape(1.61), .95 * size, x, y, base, leaf),
                     kit.loft("Upper crown", shape(1.61), shape(.22), 1.62 * size,
                              x, y, base + .95 * size, leaf))


def front_walk(lot):
    _, depth = layout.TYPES[lot.kind].size
    dx, dy = layout.rotate(0, -depth / 2 - .20, lot.face)
    x, y = lot.x + dx, lot.y + dy
    edge = layout.HALF - layout.SIDEWALK + .18
    if lot.face in ("N", "S"):
        end = edge if lot.face == "N" else -edge
        mid, length = (y + end) / 2, abs(end - y)
        return x, mid, 1.65, length
    end = edge if lot.face == "E" else -edge
    mid, length = (x + end) / 2, abs(end - x)
    return mid, y, length, 1.65


def bounds(x, y, w, d):
    return x - w / 2, y - d / 2, x + w / 2, y + d / 2


def sidewalk(kit, parking=False):
    half = layout.HALF
    if parking:
        ramp_depth, left, right = layout.SIDEWALK, -7.7, -2.3
        strips = [(0, ramp_depth / 2, layout.BLOCK, layout.BLOCK - ramp_depth),
                  ((-half + left) / 2, -half + ramp_depth / 2, left + half, ramp_depth),
                  ((right + half) / 2, -half + ramp_depth / 2, half - right, ramp_depth)]
    else:
        strips = [(0, 0, layout.BLOCK, layout.BLOCK)]
    parts = []
    for x, y, w, d in strips:
        parts += [kit.box("Curb", x, y, ROAD_TOP, w, d, .10, "curb"),
                  kit.box("Sidewalk", x, y, .16, w, d, SIDEWALK_TOP - .16, "walk")]
    if parking:
        lo, hi = -ramp_depth / 2, ramp_depth / 2
        rise = YARD_TOP + .05 - ROAD_TOP
        ramp = s3d.extrude("B3 drive-in curb ramp",
                           s3d.poly([(lo, -.02), (hi, -.02), (hi, rise), (lo, 0)]), right - left, both=True)
        parts.append(kit.tint(s3d.at(ramp, x=(left + right) / 2, y=-half + hi,
                                     z=ROAD_TOP, rx=90, rz=90), "asphalt"))
    return parts


def parcel(kit, code, lots, x, y):
    b = kit.box
    core = layout.BLOCK - 2 * layout.SIDEWALK
    green = "park" if code in ("A4", "D1") else "lawn"
    parts = sidewalk(kit, parking=(code == "B3" and bool(lots)))
    parts.append(b("Inner lots", 0, 0, SIDEWALK_TOP, core, core, YARD_TOP - SIDEWALK_TOP, green))
    for i, lot in enumerate(lots, 1):
        px, py, pw, pd = front_walk(lot)
        parts += [b("Front walk", px, py, YARD_TOP, pw, pd, .016, "path"), building(kit, code, i, lot)]
    if lots:
        parts += block_extras(kit, code, lots, YARD_TOP)
        if code == "B2":
            parts.append(b("Walk to public parking", 6, PARKING_CROSSING, YARD_TOP, 24.0, 1.75, .018, "path"))
        elif code == "B3":
            parts += [b("Parking pedestrian entrance", -16.95, PARKING_CROSSING, YARD_TOP, 2.4, 1.75, .018, "path"),
                      b("Parking side walk", -16.9, -6.1, YARD_TOP, 1.70, 12.25, .018, "path")]
        elif code in ("A2", "A3", "B1", "B4", "C1", "C4", "D2", "D3"):
            blocked = [lot.footprint() for lot in lots] + [bounds(*front_walk(lot)) for lot in lots]
            for i, (tx, ty) in enumerate(((-15, 14), (14, -15), (0, 0), (-14, -14), (13, 12), (0, -13))):
                if not any(layout.intersects(bounds(tx, ty, 3.6, 3.6), area) for area in blocked):
                    parts.append(tree(kit, tx, ty, .81 + .06 * (i % 3), ("leaf", "sunleaf", "pineleaf")[i % 3]))
    if code == "A1" and lots:
        parts += [b("Garden walk", 0, 0, YARD_TOP, 1.85, core + .32, .015, "path"),
                  b("Shared garden", 3.00, 0, YARD_TOP, 3.05, 3.8, .08, "park")]
        for tx, ty, size, color in ((-14.9, -3.7, 1.0, "leaf"), (13.5, 1.2, 1.08, "sunleaf"),
                                   (-4.7, -1.8, .88, "pineleaf"), (4.8, 14.6, .94, "leaf"),
                                   (-15.4, 15.1, 1.0, "sunleaf"), (14.8, -16.2, .75, "pineleaf")):
            parts.append(tree(kit, tx, ty, size, color))
        for ty in (-1.10, 0, 1.10):
            parts += [b("Planter", 3, ty, YARD_TOP, 1.9, .78, .29, "wood"),
                      b("Planting", 3, ty, YARD_TOP + .27, 1.7, .62, .20, "leaf" if ty else "flower")]
    return s3d.at(s3d.group(f"Block {code}", parts), x=x, y=y)


def zebra(kit, x, y, width, horizontal):
    """A transverse crossing over an east/west (or a north/south) street."""
    n = int(width / 1.05)
    for i in range(n):
        offset = (i + .5 - n / 2) * 1.03
        if horizontal:
            yield kit.box("Zebra stripe", x, y + offset, ROAD_TOP, 2.10, .59, .012, "white")
        else:
            yield kit.box("Zebra stripe", x + offset, y, ROAD_TOP, .59, 2.10, .012, "white")


def road_grid(kit, cols, rows, xs, ys, pilot):
    b = kit.box
    w = layout.STREET
    surfaces, paint = [], []
    for x in xs:
        for y in rows:
            surfaces.append(b("North-south road", x, y, 0, w, layout.BLOCK, ROAD_TOP, "asphalt"))
            cross_to_parking = not pilot and x == 0 and y == layout.ROWS[1]
            for shift in (-12, -6, 0, 6, 12):
                if not cross_to_parking or shift != -12:
                    paint.append(b("Lane divider", x, y + shift, ROAD_TOP, .19, 2.85, .010, "stripe"))
            for shift in (-17.6, 17.6) + ((PARKING_CROSSING,) if cross_to_parking else ()):
                paint.extend(zebra(kit, x, y + shift, w, horizontal=False))
    for y, breadth in ys:
        for x in cols:
            surfaces.append(b("East-west road", x, y, 0, layout.BLOCK, breadth, ROAD_TOP, "asphalt"))
            cross_to_hospital = not pilot and x == layout.COLUMNS[1] and y == 0
            for shift in (-12, -6, 0, 6, 12):
                if shift or not cross_to_hospital:
                    paint.append(b("Lane divider", x + shift, y, ROAD_TOP, 2.85, .19, .010, "stripe"))
            for shift in (-17.6, 17.6) + ((0,) if cross_to_hospital else ()):
                paint.extend(zebra(kit, x + shift, y, breadth, horizontal=True))
        for x in xs:
            surfaces.append(b("Intersection", x, y, 0, w, breadth, ROAD_TOP, "asphalt"))
    return s3d.group("Road network", s3d.group("Road surfaces", surfaces), s3d.group("Road paint", paint))


def city(layouts, pilot=False):
    s3d.empty_scene()
    s3d.units("m")
    kit = Parts()
    if pilot:
        cols, rows, xs, ys = (0.0,), (0.0,), (-24.0, 24.0), ((-24.0, 8.0), (24.0, 8.0))
        lots = [parcel(kit, "A1", layouts["A1"], 0, 0)]
        name = "Low-poly city pilot"
    else:
        cols, rows, xs, ys = layout.COLUMNS, layout.ROWS, layout.VERTICAL_STREETS, layout.HORIZONTAL_STREETS
        lots = [parcel(kit, code, layouts.get(code, []), *layout.center(code)) for code in layout.PROGRAM]
        name = "Low-poly city" if layouts else "Low-poly city street grid"
    width = 2 * (max(abs(x) for x in xs) + layout.STREET / 2 + 1.75)
    depth = 2 * (max(abs(y) + w / 2 for y, w in ys) + 1.75)
    ground = kit.box("Diorama base", 0, 0, -.90, width, depth, .90, "base")
    root = s3d.group(name, ground, road_grid(kit, cols, rows, xs, ys, pilot), s3d.group("Blocks", lots))
    kit.finish()
    return root


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--pilot", action="store_true", help="export the A1 sample block")
    mode.add_argument("--grid", action="store_true", help="export the 4×4 street/sidewalk skeleton")
    parser.add_argument("--out", type=Path, help="output GLB path")
    add_arguments(parser)
    args = parser.parse_args()
    if args.pilot:
        layouts, suffix = {"A1": layout.load("A1")}, "_pilot"
    elif args.grid:
        layouts, suffix = {}, "_grid"
    else:
        missing = [block for block in layout.PROGRAM if not (layout.LAYOUT_DIR / f"{block}.json").is_file()]
        if missing:
            parser.error(f"full city layouts pending: {', '.join(missing)}. Try --pilot or --grid.")
        layouts, suffix = {code: layout.load(code) for code in layout.PROGRAM}, ""
    folder = Path(__file__).with_name("out") / "lowpoly_city"
    if suffix:
        folder /= "drafts"
    out = args.out or folder / f"lowpoly_city{suffix}.glb"
    out.parent.mkdir(parents=True, exist_ok=True)
    root = city(layouts, pilot=args.pilot)
    out = export_static(root, out, qa=options(args))
    print(f"{root.name}: {1 if args.pilot else len(layout.PROGRAM)} blocks, "
          f"{sum(map(len, layouts.values()))} buildings -> {out}")


if __name__ == "__main__":
    main()
