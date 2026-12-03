"""Low-poly street vehicles for Korea, Japan, the United States and Spain.

The line-up follows the 2024 new-vehicle market: brand shares and best-selling
models per country decide which body shapes, liveries and light-commercial
vehicles exist here (the source numbers are kept in RESEARCH below).

Authoring axes: +X right, +Y backward (the nose points to -Y), +Z up, metres.
The origin sits on the ground between the wheels, so a vehicle drops straight
onto a road surface. Every body is a section loft, which keeps a whole car near
400-800 triangles: the silhouette carries the detail instead of trim geometry.

Run:  .venv\\Scripts\\python.exe vehicle_kit.py [--country kr jp] [--asset kr_ray]
"""
import argparse
import json
import math
from pathlib import Path

import bpy

from asset_postprocess import add_arguments, export_static, options


OUT = Path(__file__).resolve().parent / "out" / "vehicles"

COLORS = {
    "glass": ("#2f4150", .12, .0),
    "glass_tint": ("#1d2830", .18, .0),
    "tire": ("#1b1e21", .93, .0),
    "rim": ("#a8aeb2", .38, .72),
    "trim": ("#22262a", .72, .12),
    "chrome": ("#c6cbcf", .24, .85),
    "lamp_front": ("#fbf4dc", .22, .0),
    "lamp_rear": ("#c03028", .28, .0),
    "lamp_amber": ("#e09a35", .30, .0),
    "plate": ("#eceee9", .62, .0),
    "taxi_lamp": ("#f7e6b0", .22, .0),
    "sign_ink": ("#1f2429", .60, .0),
    "sign_white": ("#ecebe3", .55, .0),
    "roof_unit": ("#9aa1a4", .55, .10),
    "bed_liner": ("#3c4145", .85, .0),
    "arch_shadow": ("#191d21", .92, .0),
    "livery_red": ("#c1352c", .55, .0),
    "livery_blue": ("#2f5f9e", .55, .0),
    "livery_yellow": ("#e8b62c", .55, .0),
    "livery_green": ("#3c7a5c", .55, .0),
    "cargo_box": ("#e2e3db", .62, .0),
    "cargo_seam": ("#a9ada6", .70, .05),
    "cargo_rail": ("#4c545a", .68, .25),
}


# --------------------------------------------------------------------------- builder

class MeshBuilder:
    """Quads and triangles with one material name per face."""

    def __init__(self, name):
        self.name = name
        self.vertices = []
        self.faces = []
        self.materials = []
        self.smooth_faces = []

    def face(self, points, material, smooth=False):
        start = len(self.vertices)
        self.vertices.extend(points)
        self.faces.append(tuple(range(start, start + len(points))))
        self.materials.append(material)
        self.smooth_faces.append(smooth)

    def quad(self, a, b, c, d, material, smooth=False):
        self.face([a, b, c, d], material, smooth)

    def box(self, cx, cy, cz, sx, sy, sz, material, smooth=False):
        x0, x1 = cx - sx / 2, cx + sx / 2
        y0, y1 = cy - sy / 2, cy + sy / 2
        z0, z1 = cz - sz / 2, cz + sz / 2
        corners = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
                   (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
        for indices in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4),
                        (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
            self.face([corners[i] for i in indices], material, smooth)

    def slab(self, x0, x1, y0, y1, z0, z1, material, smooth=False):
        self.box((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2,
                 abs(x1 - x0), abs(y1 - y0), abs(z1 - z0), material, smooth)

    def loft(self, rings, faces_material, *, front_cap=None, rear_cap=None, smooth=False):
        """Connect equal-length rings; faces_material(gap, band) picks the colour."""
        for gap in range(len(rings) - 1):
            a, b = rings[gap], rings[gap + 1]
            for band in range(len(a)):
                nxt = (band + 1) % len(a)
                self.quad(a[band], b[band], b[nxt], a[nxt], faces_material(gap, band), smooth)
        if front_cap:
            self.face(rings[0], front_cap, smooth)
        if rear_cap:
            self.face(rings[-1][::-1], rear_cap, smooth)

    def cylinder_x(self, cx, cy, cz, radius, width, side_material, cap_material, sides=10):
        rings = []
        for x in (cx - width / 2, cx + width / 2):
            rings.append([(x, cy + radius * math.cos(math.tau * i / sides),
                           cz + radius * math.sin(math.tau * i / sides)) for i in range(sides)])
        for i in range(sides):
            j = (i + 1) % sides
            self.quad(rings[0][i], rings[1][i], rings[1][j], rings[0][j], side_material, True)
        self.face(rings[0], cap_material)
        self.face(rings[1][::-1], cap_material)

    def disc(self, cx, cy, cz, radius, material, sides=10):
        points = [(cx, cy + radius * math.cos(math.tau * i / sides),
                   cz + radius * math.sin(math.tau * i / sides)) for i in range(sides)]
        self.face(points, material)

    def object(self, materials):
        mesh = bpy.data.meshes.new(self.name + "_Mesh")
        mesh.from_pydata(self.vertices, [], self.faces)
        mesh.update()
        ob = bpy.data.objects.new(self.name, mesh)
        bpy.context.scene.collection.objects.link(ob)
        for material in materials.values():
            mesh.materials.append(material)
        slots = {material.name: index for index, material in enumerate(mesh.materials)}
        for poly, name, smooth in zip(mesh.polygons, self.materials, self.smooth_faces):
            poly.material_index = slots[name]
            poly.use_smooth = smooth
        return ob


def shade(hex_color, factor):
    """Multiply an sRGB colour to derive bumper and trim tones."""
    rgb = [int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return "#" + "".join(f"{min(255, round(c * 255 * factor)):02x}" for c in rgb)


def make_materials(spec):
    palette = dict(COLORS)
    body = spec["color"]
    palette["body"] = (body, spec.get("body_roughness", .38), .05)
    palette["body_dark"] = (shade(body, .74), .46, .05)
    palette["body_light"] = (shade(body, 1.14), .38, .05)
    palette.update(spec.get("colors", {}))
    result = {}
    for name, (hex_color, roughness, metallic) in palette.items():
        material = bpy.data.materials.new(name)
        rgba = (*tuple(int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5)), 1)
        material.diffuse_color = rgba
        material.use_nodes = True
        shader = material.node_tree.nodes["Principled BSDF"]
        shader.inputs["Base Color"].default_value = rgba
        shader.inputs["Roughness"].default_value = roughness
        shader.inputs["Metallic"].default_value = metallic
        if name in {"lamp_front", "lamp_rear"}:
            shader.inputs["Emission Color"].default_value = rgba
            shader.inputs["Emission Strength"].default_value = .55
        if name == "taxi_lamp":
            shader.inputs["Emission Color"].default_value = rgba
            shader.inputs["Emission Strength"].default_value = 1.5
        result[name] = material
    return result


# ------------------------------------------------------------------ section profiles

def station(u, spec, *levels, tag=None, overrides=None):
    """Cross-section at `u` of the length; widths are fractions of W/2, heights of H."""
    return {
        "y": -spec["L"] / 2 + u * spec["L"],
        "levels": [(w * spec["W"] / 2, z * spec["H"]) for w, z in zip(levels[0::2], levels[1::2])],
        "tag": tag,
        "overrides": overrides or {},
    }


def ring(st):
    """Right flank bottom-to-top, then the left flank top-to-bottom."""
    return ([(w, st["y"], z) for w, z in st["levels"]]
            + [(-w, st["y"], z) for w, z in reversed(st["levels"])])


def _interpolate(stations, y):
    """Section at an arbitrary station position, blended from the authored ones.

    The inherited tag keeps the glazing rule of the gap the section was cut from.
    """
    if y <= stations[0]["y"]:
        base = stations[0]
        return {"y": y, "levels": list(base["levels"]), "tag": base["tag"], "overrides": {}}
    if y >= stations[-1]["y"]:
        base = stations[-1]
        return {"y": y, "levels": list(base["levels"]), "tag": None, "overrides": {}}
    for a, b in zip(stations, stations[1:]):
        if a["y"] <= y <= b["y"]:
            t = 0.0 if b["y"] == a["y"] else (y - a["y"]) / (b["y"] - a["y"])
            return {"y": y, "tag": a["tag"], "overrides": {},
                    "levels": [(pa[0] + (pb[0] - pa[0]) * t, pa[1] + (pb[1] - pa[1]) * t)
                               for pa, pb in zip(a["levels"], b["levels"])]}
    return {"y": y, "levels": list(stations[-1]["levels"]), "tag": None, "overrides": {}}


def with_wheel_arches(stations, spec):
    """Pinch the lower flank inward around each axle so the tyre reads through an arch.

    Five sections per axle bend the lower levels inboard at the hub and release them
    at the arch edges; no extra materials are needed.
    """
    if not spec.get("arches", True):
        return stations
    length = spec["L"]
    radius = spec.get("wheel_r", .33)
    axles = spec.get("axles", (spec.get("front_axle", .20), spec.get("rear_axle", .80)))
    half, depth = 1.20 * radius, spec.get("arch_depth", .26)
    apex = 1.96 * radius
    merged = {round(st["y"], 5): st for st in stations}
    for u in axles:
        centre = -length / 2 + u * length
        # leading edge, shoulder, hub, shoulder; the trailing edge closes on the body
        for offset, factor in ((-1.0, 0.0), (-.55, .62), (0.0, 1.0), (.55, .62), (1.0, 0.0)):
            key = round(centre + half * offset, 5)
            section = merged.get(key)
            if section is None:
                if not factor:
                    continue          # a zero-depth edge adds nothing new
                section = _interpolate(stations, key)
                merged[key] = section
            elif not factor:
                continue
            section["levels"] = [(w * (1 - depth * factor * min(1.0, apex / max(z, .01))), z)
                                 if z < apex else (w, z)
                                 for w, z in section["levels"]]
            section["arch"] = True
    return [merged[key] for key in sorted(merged)]


GLASS_LEVELS = {
    # tag -> section levels painted as glass for the gap that starts here
    "windshield": (3,),
    "screen": (3,),
    "rear": (3,),
    "side": (2,),
    "bus_side": (1,),
    "bus_screen": (1,),
    "cab": (2,),
    "none": (),
}


def band_materials(count, spec, glass_levels=(), overrides=None, arch=False):
    n = count // 2
    materials = [spec.get("side_color", "body")] * count
    materials[n - 1] = spec.get("roof_color", "body")
    materials[count - 1] = "body_dark"
    if arch:
        # only the shadowed sill inside the arch, not a painted box around the tyre
        for band in (0, count - 2):
            materials[band] = "arch_shadow"
    for level_index in glass_levels:
        for band in (level_index, 2 * n - 2 - level_index):
            materials[band] = spec.get("glass", "glass")
    for band, material in (overrides or {}).items():
        materials[band] = material
    return materials


def loft_body(builder, spec, stations, *, caps=("body", "body")):
    rings = [ring(st) for st in stations]
    count = len(rings[0])
    gaps = []
    for st in stations[:-1]:
        gaps.append(band_materials(count, spec, GLASS_LEVELS.get(st["tag"], ()),
                                   st["overrides"], st.get("arch", False)))
    builder.loft(rings, lambda gap, band: gaps[gap][band], front_cap=caps[0], rear_cap=caps[1])
    return rings


# ----------------------------------------------------------------------- archetypes

def sedan_stations(spec):
    """Three-box saloon: bonnet to the cowl at ~1/3 of the length, boot deck aft."""
    roof_front = spec.get("roof_front", .46)
    roof_rear = spec.get("roof_rear", .68)
    return [
        station(0.000, spec, .72, .24, .82, .32, .92, .60, .86, .66),
        station(0.030, spec, .80, .21, .90, .31, .96, .64, .93, .70),
        station(0.110, spec, .81, .19, .92, .31, .99, .66, .97, .72),
        station(0.230, spec, .79, .18, .92, .31, .99, .67, .98, .735),
        station(0.320, spec, .79, .19, .92, .32, .99, .68, .96, .75, tag="windshield"),
        station(roof_front, spec, .78, .19, .91, .33, .99, .64, .81, .975, tag="side"),
        station(roof_rear, spec, .79, .20, .90, .34, .98, .64, .80, .985, tag="rear"),
        station(roof_rear + .10, spec, .78, .20, .90, .34, .97, .63, .90, .75),
        station(0.880, spec, .77, .19, .89, .32, .95, .60, .88, .73),
        station(1.000, spec, .68, .22, .78, .31, .88, .49, .78, .69),
    ]


def hatch_stations(spec):
    """Two-box hatchback: short bonnet, long cabin, near-vertical tailgate."""
    roof_front = spec.get("roof_front", .50)
    roof_rear = spec.get("roof_rear", .86)
    return [
        station(0.000, spec, .72, .24, .84, .32, .94, .60, .86, .66),
        station(0.035, spec, .80, .21, .92, .31, .97, .64, .93, .70),
        station(0.120, spec, .81, .19, .93, .30, .99, .66, .97, .72),
        station(0.250, spec, .79, .18, .92, .30, .99, .67, .98, .735),
        station(0.350, spec, .79, .19, .92, .31, .99, .68, .95, .76, tag="windshield"),
        station(roof_front, spec, .78, .19, .915, .32, .99, .64, .80, .975, tag="side"),
        station(roof_rear, spec, .79, .20, .90, .33, .98, .64, .80, .985, tag="rear"),
        station(0.930, spec, .80, .20, .90, .32, .96, .62, .92, .81),
        station(1.000, spec, .72, .22, .82, .31, .90, .51, .82, .75),
    ]


def tallbox_stations(spec):
    """Kei car, tall wagon and MPV: short nose, upright screen, vertical tail."""
    screen = spec.get("roof_front", .34)
    roof_rear = spec.get("roof_rear", .88)
    return [
        station(0.000, spec, .80, .22, .92, .32, .96, .42, .72, .48),
        station(0.050, spec, .90, .19, .98, .31, 1.0, .48, .96, .54),
        station(0.130, spec, .92, .18, .99, .30, 1.0, .55, .99, .66),
        station(0.200, spec, .92, .18, .99, .31, 1.0, .58, .99, .70, tag="windshield"),
        station(screen, spec, .92, .19, .99, .32, 1.0, .60, .90, .975, tag="side"),
        station(roof_rear, spec, .93, .20, .99, .33, 1.0, .60, .93, .99, tag="rear"),
        station(0.965, spec, .92, .21, .98, .33, .99, .59, .90, .87),
        station(1.000, spec, .84, .23, .92, .32, .94, .50, .74, .78),
    ]


def pickup_stations(spec):
    """Full-size pickup cab only; the bed is built from slabs."""
    roof_front = spec.get("roof_front", .37)
    roof_rear = spec.get("roof_rear", .52)
    rear = spec.get("cab_rear", .58)
    return [
        station(0.000, spec, .70, .20, .82, .28, .92, .38, .68, .44),
        station(0.030, spec, .78, .16, .90, .27, .96, .42, .86, .50),
        station(0.110, spec, .82, .13, .93, .26, .98, .48, .96, .57),
        station(0.220, spec, .83, .12, .94, .26, .99, .55, .98, .62),
        station(0.300, spec, .83, .13, .94, .27, .99, .58, .97, .68, tag="windshield"),
        station(roof_front, spec, .84, .14, .94, .28, .99, .60, .83, .965, tag="side"),
        station(roof_rear, spec, .85, .15, .94, .29, .98, .60, .83, .975, tag="rear"),
        station(rear, spec, .85, .16, .93, .29, .96, .58, .86, .60),
    ]


def cabover_stations(spec):
    """Cab-over light truck: flat face, upright screen, short body."""
    rear = spec.get("cab_rear", .30)
    return [
        station(0.000, spec, .72, .20, .84, .30, .92, .40, .80, .52),
        station(0.025, spec, .80, .15, .92, .28, .98, .40, .94, .55, tag="windshield"),
        station(0.075, spec, .84, .13, .94, .27, 1.0, .48, .96, .97, tag="side"),
        station(rear, spec, .86, .13, .95, .27, 1.0, .48, .94, 1.0),
    ]


def bus_stations(spec):
    """Low-floor city bus: bumper skirt, continuous window band, roof crown."""
    return [
        station(0.000, spec, .88, .06, .97, .49, .97, .86, .84, .95),
        station(0.045, spec, .93, .05, 1.0, .49, 1.0, .86, .92, .995, tag="bus_side"),
        station(0.920, spec, .93, .05, 1.0, .49, 1.0, .86, .92, .995),
        station(0.975, spec, .91, .06, .97, .50, .97, .85, .86, .97, tag="bus_side"),
        station(1.000, spec, .76, .08, .84, .52, .86, .83, .70, .93),
    ]


ARCHETYPES = {
    "sedan": sedan_stations,
    "hatch": hatch_stations,
    "tallbox": tallbox_stations,
    "pickup": pickup_stations,
    "cabover": cabover_stations,
    "bus": bus_stations,
}


# -------------------------------------------------------------------------- details

def add_wheels(root, spec, materials):
    """Four separately named wheels so an engine can spin them."""
    half = spec["W"] / 2
    radius = spec.get("wheel_r", .33)
    width = spec.get("wheel_w", spec["W"] * .12)
    inset = spec.get("wheel_inset", .012 * spec["W"])
    sides = spec.get("wheel_sides", 10)
    axles = spec.get("axles", (spec.get("front_axle", .20), spec.get("rear_axle", .80)))
    dual = spec.get("dual_rear", False)
    # The polygon rim's lowest edge, not its centre, sits on the road.
    hub_z = radius * math.cos(math.pi / sides)
    wheels = []
    for sign, label in ((-1, "L"), (1, "R")):
        for index, u in enumerate(axles):
            y = -spec["L"] / 2 + u * spec["L"]
            x = sign * (half - inset - width / 2)
            names = [("", x)]
            if dual and index:
                names.append(("_Inner", x - sign * width * 1.02))
            for suffix, cx in names:
                b = MeshBuilder(f"Wheel_{'F' if index == 0 else 'R'}{label}{suffix}")
                b.cylinder_x(cx, y, hub_z, radius, width, "tire", "tire", sides)
                b.cylinder_x(cx + sign * (width / 2 - .010), y, hub_z, radius * .62,
                             .025, "rim", "rim", sides)
                b.disc(cx + sign * (width / 2 + .004), y, hub_z, radius * .30, "trim", sides)
                ob = b.object(materials)
                ob.parent = root
                wheels.append(ob)
    return wheels


def add_front_trim(builder, spec):
    """Headlights, grille and bumper drawn on the sloped nose."""
    k = spec["H"] / 1.45
    lamp_z = spec.get("lamp_z", {"tallbox": .36, "pickup": .44, "cabover": .34}.get(
        spec["archetype"], .47)) * spec["H"]
    nose = -spec["L"] / 2
    builder.box(0, nose + .015, lamp_z, spec["W"] * .76, .09, .105 * k, "trim")
    for sign in (-1, 1):
        builder.box(sign * spec["W"] * .275, nose, lamp_z,
                    spec["W"] * .17, .11, .075 * k, "lamp_front")
    if spec.get("grille", True):
        builder.box(0, nose, lamp_z + .035 * k, spec["W"] * .30, .10,
                    .018 * k, "chrome")
    builder.box(0, nose + .02, spec.get("bumper_z", .24) * spec["H"],
                spec["W"] * .70, spec["W"] * .10, .10 * k, "trim")
    if spec.get("plate", True):
        builder.box(0, nose + .01, spec.get("plate_z", .27) * spec["H"],
                    spec["W"] * .24, .04, .12 * k, "plate")


def add_rear_trim(builder, spec):
    if spec["archetype"] == "pickup":
        add_pickup_lamps(builder, spec)
        return
    k = spec["H"] / 1.45
    tail = spec["L"] / 2
    builder.box(0, tail - .015, spec.get("rear_lamp_z", .54) * spec["H"],
                spec["W"] * .76, .09, .10 * k, "trim")
    for sign in (-1, 1):
        builder.box(sign * spec["W"] * .285, tail, spec.get("rear_lamp_z", .54) * spec["H"],
                    spec["W"] * .17, .10, .085 * k, "lamp_rear")
    builder.box(0, tail - .015, .24 * spec["H"], spec["W"] * .68, spec["W"] * .09,
                .11 * k, "trim")
    if spec.get("plate", True):
        builder.box(0, tail - .01, .32 * spec["H"], spec["W"] * .24, .04, .12 * k, "plate")


def add_pickup_lamps(builder, spec):
    """Vertical lamp stacks on the rear bed corners plus the step bumper."""
    k = spec["H"] / 1.45
    floor = spec.get("bed_floor", .42) * spec["H"]
    top = spec.get("bed_top", .64) * spec["H"]
    y = spec["L"] / 2 - .075 * spec["L"]
    for sign in (-1, 1):
        builder.box(sign * spec["W"] * .455, y, (floor + top) / 2,
                    .04, .10 * k, (top - floor) * .72, "lamp_rear")
        builder.box(sign * spec["W"] * .455, y, floor - .01,
                    .05, .14 * k, .03, "chrome")
    builder.box(0, spec["L"] / 2 - .02, .22 * spec["H"], spec["W"] * .62, .07,
                .12 * k, "chrome")
    builder.box(0, spec["L"] / 2 - .02, .30 * spec["H"], spec["W"] * .18, .04,
                .09, "plate")


def add_mirrors(builder, spec):
    y = -spec["L"] / 2 + spec.get("mirror_u", .38) * spec["L"]
    z = spec.get("mirror_z", .55) * spec["H"]
    for sign in (-1, 1):
        builder.box(sign * (spec["W"] * .50), y, z, .09, .055, .07, "trim")
        builder.box(sign * (spec["W"] * .47), y + .03, z - .012, .05, .08, .035, "trim")


def add_taxi_kit(builder, spec):
    """Roof lamp plus the side decal band used by each country's taxi fleets."""
    roof = spec["H"]
    lamp_z = roof + .10
    builder.box(0, spec.get("sign_y", .06) * spec["L"], lamp_z, .46, .20, .19, "sign_ink")
    builder.box(0, spec.get("sign_y", .06) * spec["L"], lamp_z + .085, .40, .16, .03, "taxi_lamp")
    if spec.get("taxi_stripe"):
        colour, z0, z1 = spec["taxi_stripe"]
        for sign in (-1, 1):
            builder.box(sign * spec["W"] * .494, spec["L"] * .02, (z0 + z1) / 2 * spec["H"],
                        .025, spec["L"] * .34, (z1 - z0) * spec["H"], colour)
    if spec.get("checker"):
        for sign in (-1, 1):
            for i in range(6):
                builder.box(sign * spec["W"] * .497, (-.24 + i * .085) * spec["L"],
                            .55 * spec["H"], .02, spec["L"] * .042, .05, "sign_ink"
                            if i % 2 else "sign_white")


def add_pickup_bed(builder, spec):
    """Open cargo bed: floor, two walls and a tailgate."""
    k = spec["H"] / 1.45
    y0 = -spec["L"] / 2 + spec.get("cab_rear", .60) * spec["L"] + .03
    y1 = spec["L"] / 2 - .02
    floor = spec.get("bed_floor", .42) * spec["H"]
    top = spec.get("bed_top", .64) * spec["H"]
    builder.slab(-spec["W"] * .44, spec["W"] * .44, y0, y1, floor - .05, floor,
                 "bed_liner")
    skirt = spec.get("bed_skirt", .26) * spec["H"]
    for sign in (-1, 1):
        builder.slab(sign * spec["W"] * .44, sign * spec["W"] * .48, y0, y1,
                     skirt, top, "body")
        builder.slab(sign * spec["W"] * .44, sign * spec["W"] * .48, y0, y1,
                     top, top + .025 * k, "body_light")
    builder.slab(-spec["W"] * .44, spec["W"] * .44, y0 - .03, y0, floor, top, "body")
    builder.slab(-spec["W"] * .44, spec["W"] * .44, y1 - .02, y1, floor, top, "body")
    builder.box(0, y1 - .04, (floor + top) / 2, spec["W"] * .22, .03, .12, "chrome")


def add_cargo_box(builder, spec):
    """Box body behind a cab-over cab, with frame rails, rear doors and a chassis."""
    k = spec["H"] / 1.45
    y0 = -spec["L"] / 2 + spec.get("cab_rear", .30) * spec["L"] + .06
    y1 = spec["L"] / 2 - .02
    floor = spec.get("box_floor", .38) * spec["H"]
    top = spec.get("box_top", .97) * spec["H"]
    if spec.get("bed") == "flat":
        builder.slab(-spec["W"] * .48, spec["W"] * .48, y0 - .02, y1, floor - .04, floor,
                     "cargo_rail")
        for sign in (-1, 1):
            builder.slab(sign * spec["W"] * .45, sign * spec["W"] * .48, y0, y1, floor,
                         floor + .22 * k, "body")
        builder.slab(-spec["W"] * .48, spec["W"] * .48, y1 - .03, y1, floor,
                     floor + .22 * k, "body")
        for sign in (-1, 1):
            builder.box(sign * spec["W"] * .40, y1 - .03, floor - .06,
                        spec["W"] * .12, .05, .08 * k, "lamp_rear")
        return
    # chassis rails and the load platform under the box
    builder.slab(-spec["W"] * .46, spec["W"] * .46, y0 - .10, y1, floor - .10, floor,
                 "cargo_rail")
    for sign in (-1, 1):
        builder.slab(sign * spec["W"] * .40, sign * spec["W"] * .46, y0 - .10, y1,
                     floor - .20, floor - .10, "cargo_rail")
    # the painted box, with a light frame instead of a dark outer skin
    builder.slab(-spec["W"] * .50, spec["W"] * .50, y0, y1, floor, top, "cargo_box")
    for sign in (-1, 1):
        for z0, z1 in ((floor, floor + .05), (top - .05, top)):
            builder.slab(sign * spec["W"] * .50, sign * spec["W"] * .508, y0, y1,
                         z0, z1, "cargo_seam")
    for y in (y0 + .03, y1 - .03):
        builder.slab(-spec["W"] * .50, spec["W"] * .50, y - .02, y, floor, top, "cargo_seam")
    # rear doors: two leaves divided by a centre seam
    builder.box(0, y1 - .01, (floor + top) / 2, spec["W"] * .92, .03,
                (top - floor) * .92, "cargo_seam")
    builder.box(0, y1 - .005, (floor + top) / 2, .04, .04, (top - floor) * .92, "cargo_rail")
    for u in (.28, .52, .76):
        builder.box(0, y0 + (y1 - y0) * u, (floor + top) / 2, spec["W"] * 1.002, .014,
                    (top - floor) * .90, "cargo_seam")
    for sign in (-1, 1):
        builder.box(sign * spec["W"] * .40, y1 - .03, floor - .05,
                    spec["W"] * .14, .05, .09 * k, "lamp_rear")


def add_bus_kit(builder, spec):
    """Window mullions, passenger doors, destination board and roof unit."""
    k = spec["H"] / 1.45
    waist = spec.get("window_bottom", .50) * spec["H"]
    crown = spec.get("window_top", .86) * spec["H"]
    for sign in (-1, 1):
        for u in spec.get("mullions", (.13, .30, .47, .64, .80, .90)):
            builder.box(sign * spec["W"] * .495, -spec["L"] / 2 + u * spec["L"],
                        (waist + crown) / 2, .03, .10, crown - waist, "body")
    door = spec.get("door_side", 1)
    for u in spec.get("doors", (.17, .60)):
        builder.box(door * spec["W"] * .497, -spec["L"] / 2 + (u + .055) * spec["L"],
                    (spec["H"] * .22 + crown) / 2, .03, spec["L"] * .11,
                    crown - spec["H"] * .22, "glass_tint")
        builder.box(door * spec["W"] * .499, -spec["L"] / 2 + (u + .005) * spec["L"],
                    (spec["H"] * .22 + crown) / 2, .02, .05, crown - spec["H"] * .22, "trim")
    builder.box(0, -spec["L"] / 2 + .035, (.49 + .86) / 2 * spec["H"], spec["W"] * .84,
                .10, (.86 - .49) * spec["H"], "glass")
    builder.box(0, -spec["L"] / 2 + .03, .93 * spec["H"], spec["W"] * .78, .06,
                .06 * k, "body")
    builder.box(0, spec["L"] / 2 - .035, .72 * spec["H"], spec["W"] * .52, .09,
                .14 * spec["H"], "glass")
    builder.box(0, -spec["L"] / 2 + .02, .24 * spec["H"], spec["W"] * .74, .09,
                .18 * k, "trim")
    builder.box(0, spec["L"] / 2 - .02, .30 * spec["H"], spec["W"] * .70, .07,
                .14 * k, "trim")
    builder.box(0, -spec["L"] / 2 + .04, .92 * spec["H"], spec["W"] * .52, .12,
                .10 * k, "sign_ink")
    builder.box(0, -spec["L"] / 2 + .04, .92 * spec["H"], spec["W"] * .42, .13,
                .05 * k, "sign_white")
    builder.box(0, spec.get("ac_y", -.10) * spec["L"], spec["H"] + .05 * k,
                spec["W"] * .34, spec["L"] * .16, .10 * k, "roof_unit")
    for sign in (-1, 1):
        builder.box(sign * spec["W"] * .36, -spec["L"] / 2 + .02, .30 * spec["H"],
                    spec["W"] * .12, .05, .12 * k, "lamp_front")
        builder.box(sign * spec["W"] * .38, spec["L"] / 2 - .02, .34 * spec["H"],
                    spec["W"] * .12, .05, .14 * k, "lamp_rear")


def add_light_bar(builder, spec):
    """Continuous LED strip used by modern saloons and all-electric buses."""
    y = -spec["L"] / 2 + .01
    builder.box(0, y, spec.get("bar_z", .43) * spec["H"], spec["W"] * .58, .07,
                .045, "lamp_front")


# --------------------------------------------------------------------------- assembly

CATEGORY_LABELS = {
    "light": {"kr": "경차", "jp": "경차", "us": "소형차", "es": "소형차"},
    "sedan": {"kr": "세단", "jp": "세단", "us": "세단", "es": "세단"},
    "taxi": {"kr": "택시", "jp": "택시", "us": "택시", "es": "택시"},
    "truck": {"kr": "트럭", "jp": "트럭", "us": "트럭", "es": "트럭"},
    "bus": {"kr": "버스", "jp": "버스", "us": "버스", "es": "버스"},
}


def build(spec):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    materials = make_materials(spec)
    root = bpy.data.objects.new(spec["id"], None)
    bpy.context.scene.collection.objects.link(root)

    body = MeshBuilder("Body")
    caps = (spec.get("nose_color", "body"), spec.get("tail_color", "body"))

    stations = with_wheel_arches(ARCHETYPES[spec["archetype"]](spec), spec)
    loft_body(body, spec, stations, caps=caps)
    if spec["archetype"] == "pickup":
        add_pickup_bed(body, spec)
    if spec["archetype"] == "cabover":
        add_cargo_box(body, spec)
    body_ob = body.object(materials)
    body_ob.parent = root

    trim = MeshBuilder("Trim")
    if spec["archetype"] in {"sedan", "hatch", "tallbox", "pickup"}:
        add_front_trim(trim, spec)
        add_rear_trim(trim, spec)
        add_mirrors(trim, spec)
    elif spec["archetype"] == "cabover":
        add_front_trim(trim, spec)
        for sign in (-1, 1):
            trim.box(sign * spec["W"] * .33, -spec["L"] / 2 + .02, .34 * spec["H"],
                     spec["W"] * .16, .05, .10, "lamp_front")
            trim.box(sign * spec["W"] * .30, spec["L"] / 2 - .03, .30 * spec["H"],
                     spec["W"] * .14, .05, .12, "lamp_rear")
        add_mirrors(trim, spec)
        trim.box(0, spec["L"] / 2 - .04, .22 * spec["H"], spec["W"] * .90, .12,
                 .10 * spec["H"] / 1.45, "cargo_rail")
    if spec["archetype"] == "bus":
        add_bus_kit(trim, spec)
    if spec.get("light_bar"):
        add_light_bar(trim, spec)
    if spec.get("taxi_sign"):
        add_taxi_kit(trim, spec)
    if trim.faces:
        trim_ob = trim.object(materials)
        trim_ob.parent = root

    add_wheels(root, spec, materials)
    bpy.context.view_layer.update()
    return root


def dimensions(root):
    corners = [ob.matrix_world @ v.co for ob in root.children_recursive
               if ob.type == "MESH" for v in ob.data.vertices]
    return [round(max(c[i] for c in corners) - min(c[i] for c in corners), 3) for i in range(3)]


def triangles(root):
    return sum(len(ob.data.loop_triangles) if ob.data.loop_triangles else
               sum(len(p.vertices) - 2 for p in ob.data.polygons)
               for ob in root.children_recursive if ob.type == "MESH")


def generate(specs, *, country_filter=None, asset_filter=None, qa=None, out=OUT):
    qa = qa or options(argparse.Namespace(postprocess="audit", qa_max_checks=600000,
                                         qa_protect=[]))
    assets = []
    for spec in specs:
        if country_filter and spec["country"] not in country_filter:
            continue
        if asset_filter and spec["id"] not in asset_filter:
            continue
        root = build(spec)
        target = out / spec["country"] / f"{spec['id']}.glb"
        export_static(root, target, qa=qa)
        row = {
            "id": spec["id"],
            "name": spec["name"],
            "brand": spec["brand"],
            "country": spec["country"],
            "category": spec["category"],
            "category_label": CATEGORY_LABELS[spec["category"]][spec["country"]],
            "represents": spec["represents"],
            "market_share": spec.get("share", ""),
            "model": f"{spec['country']}/{spec['id']}.glb",
            "preview": f"{spec['country']}/{spec['id']}.png",
            "dimensions_m": dimensions(root),
            "triangles": triangles(root),
            "wheels": 6 if spec.get("dual_rear") else 4,
        }
        assets.append(row)
        print(f"{spec['id']:<22} {row['triangles']:>5} tris  "
              f"{row['dimensions_m']}  {CATEGORY_LABELS[spec['category']][spec['country']]}")
    return assets


def write_manifest(assets, out=OUT):
    by_country = {}
    for row in assets:
        by_country.setdefault(row["country"], []).append(row)
    document = {
        "pack": "vehicles",
        "description": "로우폴리 도시 차량 키트 — 한국·일본·미국·스페인 2024년 신차 판매 기준",
        "units": "m",
        "authoring_axes": {"up": "+Z", "front": "-Y"},
        "glb_axes": {"up": "+Y", "front": "+Z"},
        "origin": "ground level between the wheels",
        "counts": {country: len(rows) for country, rows in by_country.items()},
        "total_assets": len(assets),
        "market": RESEARCH,
        "assets": assets,
    }
    path = out / "manifest.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(document, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


# --------------------------------------------------------------------------- line-up

def spec(**kwargs):
    base = {"color": "#c9ced2", "glass": "glass", "plate": True, "grille": True}
    base.update(kwargs)
    return base


LINEUP = [
    # ---------------------------------------------------------------- Korea 2024
    # Hyundai 35.4 %, Kia 33.3 %, Genesis 8.2 % of the domestic market.
    spec(id="kr_morning", name="모닝", brand="Kia", country="kr", category="light",
         archetype="tallbox", L=3.595, W=1.595, H=1.485, color="#e3ddce",
         wheel_r=.255, roof_front=.36, roof_rear=.87,
         represents="Kia Morning (Picanto) — 경차 3위권", share="Kia 33.3%"),
    spec(id="kr_ray", name="레이", brand="Kia", country="kr", category="light",
         archetype="tallbox", L=3.595, W=1.595, H=1.700, color="#a9c8d4",
         wheel_r=.255, roof_front=.32, roof_rear=.90, mirror_u=.40,
         represents="Kia Ray — 국내 경차 판매 1위", share="Kia 33.3%"),
    spec(id="kr_casper", name="캐스퍼", brand="Hyundai", country="kr", category="light",
         archetype="tallbox", L=3.595, W=1.595, H=1.575, color="#c8cf9a",
         wheel_r=.265, roof_front=.33, roof_rear=.86,
         represents="Hyundai Casper — 경차 SUV", share="Hyundai 35.4%"),
    spec(id="kr_grandeur", name="그랜저", brand="Hyundai", country="kr", category="sedan",
         archetype="sedan", L=5.035, W=1.875, H=1.470, color="#3f4d63",
         wheel_r=.335, light_bar=True,
         represents="Hyundai Grandeur — 2024 국내 5위 71,656대", share="Hyundai 35.4%"),
    spec(id="kr_k5", name="K5", brand="Kia", country="kr", category="sedan",
         archetype="sedan", L=4.905, W=1.860, H=1.445, color="#e6e8e6",
         wheel_r=.33, represents="Kia K5 — 국내 중형 세단", share="Kia 33.3%"),
    spec(id="kr_sonata", name="쏘나타", brand="Hyundai", country="kr", category="sedan",
         archetype="sedan", L=4.910, W=1.860, H=1.445, color="#5a6169",
         wheel_r=.33, light_bar=True,
         represents="Hyundai Sonata — 2024 국내 8위 57,355대", share="Hyundai 35.4%"),
    spec(id="kr_g80", name="G80", brand="Genesis", country="kr", category="sedan",
         archetype="sedan", L=5.005, W=1.925, H=1.465, color="#23262b",
         body_roughness=.22, wheel_r=.335,
         represents="Genesis G80 — 제네시스 8.2%", share="Genesis 8.2%"),
    spec(id="kr_taxi_sonata", name="쏘나타 택시", brand="Hyundai", country="kr",
         category="taxi", archetype="sedan", L=4.910, W=1.860, H=1.445,
         color="#c3c7c9", wheel_r=.33, taxi_sign=True, checker=True, light_bar=True,
         taxi_stripe=("livery_blue", .52, .60),
         represents="Hyundai Sonata 택시 — 서울 일반택시 주력", share="Hyundai 35.4%"),
    spec(id="kr_porter", name="포터 II", brand="Hyundai", country="kr", category="truck",
         archetype="cabover", L=5.120, W=1.740, H=2.240, color="#e9eae5",
         wheel_r=.355, wheel_w=.24, cab_rear=.34, box_floor=.40, box_top=.97,
         front_axle=.185, rear_axle=.80,
         represents="Hyundai Porter II — 2024 국내 6위 68,637대", share="Hyundai 35.4%"),
    spec(id="kr_city_bus", name="시내버스", brand="Hyundai", country="kr",
         category="bus", archetype="bus", L=11.000, W=2.490, H=3.200,
         color="#3b6fae", wheel_r=.50, wheel_w=.30, dual_rear=True,
         front_axle=.17, rear_axle=.78, door_side=1,
         colors={"glass": ("#33424b", .12, .0)},
         represents="Hyundai Elec City — 서울 간선버스(블루)", share="Hyundai 35.4%"),

    # ---------------------------------------------------------------- Japan 2024
    # Toyota 30.7 %, Suzuki 16.3 %, Honda 15.1 %, Nissan 10.8 %, Daihatsu 8.3 %.
    spec(id="jp_nbox", name="N-BOX", brand="Honda", country="jp", category="light",
         archetype="tallbox", L=3.395, W=1.475, H=1.790, color="#d9cfc4",
         wheel_r=.245, roof_front=.31, roof_rear=.91,
         represents="Honda N-BOX — 2024 일본 전체 1위 206,272대", share="Honda 15.1%"),
    spec(id="jp_spacia", name="スペーシア", brand="Suzuki", country="jp",
         category="light", archetype="tallbox", L=3.395, W=1.475, H=1.785,
         color="#b8c9d6", wheel_r=.245, roof_front=.32, roof_rear=.90,
         represents="Suzuki Spacia — 경자동차 2위", share="Suzuki 16.3%"),
    spec(id="jp_tanto", name="タント", brand="Daihatsu", country="jp", category="light",
         archetype="tallbox", L=3.395, W=1.475, H=1.750, color="#dcc2bd",
         wheel_r=.24, roof_front=.30, roof_rear=.92,
         represents="Daihatsu Tanto — 경자동차 3위", share="Daihatsu 8.3%"),
    spec(id="jp_corolla", name="カローラ", brand="Toyota", country="jp", category="sedan",
         archetype="sedan", L=4.495, W=1.745, H=1.460, color="#e8eae7",
         wheel_r=.315,
         represents="Toyota Corolla — 2024 일본 1위(登録車) 166,956대", share="Toyota 30.7%"),
    spec(id="jp_prius", name="プリウス", brand="Toyota", country="jp", category="sedan",
         archetype="sedan", L=4.600, W=1.780, H=1.430, color="#cfd4d8",
         wheel_r=.32, light_bar=True,
         represents="Toyota Prius — 2024 일본 6위 83,485대", share="Toyota 30.7%"),
    spec(id="jp_crown", name="クラウン", brand="Toyota", country="jp", category="sedan",
         archetype="sedan", L=4.930, W=1.840, H=1.540, color="#23262b",
         body_roughness=.24, wheel_r=.335,
         represents="Toyota Crown — 대형 세단(경찰·하이어)", share="Toyota 30.7%"),
    spec(id="jp_jpn_taxi", name="JPN Taxi", brand="Toyota", country="jp", category="taxi",
         archetype="tallbox", L=4.400, W=1.695, H=1.750, color="#2d3138",
         wheel_r=.30, roof_front=.36, roof_rear=.88, taxi_sign=True, mirror_u=.40,
         taxi_stripe=("livery_green", .50, .60),
         represents="Toyota JPN Taxi — 도쿄 택시 표준", share="Toyota 30.7%"),
    spec(id="jp_elf", name="エルフ", brand="Isuzu", country="jp", category="truck",
         archetype="cabover", L=6.200, W=1.900, H=2.900, color="#e4e6e1",
         wheel_r=.41, wheel_w=.26, cab_rear=.30, box_floor=.36, box_top=.96,
         front_axle=.14, rear_axle=.78,
         represents="Isuzu Elf 2t — 일본 소형 트럭 표준", share="Isuzu (경트럭 1위)"),
    spec(id="jp_carry", name="キャリイ", brand="Suzuki", country="jp", category="truck",
         archetype="cabover", L=3.395, W=1.475, H=1.780, color="#dfe3dc",
         wheel_r=.255, wheel_w=.17, cab_rear=.40, bed="flat", box_floor=.36,
         front_axle=.23, rear_axle=.80,
         represents="Suzuki Carry — 경트럭(軽トラ) 표준", share="Suzuki 16.3%"),
    spec(id="jp_erga", name="エルガ", brand="Isuzu", country="jp", category="bus",
         archetype="bus", L=10.500, W=2.490, H=3.100, color="#e7e9e4",
         wheel_r=.48, wheel_w=.29, dual_rear=True, front_axle=.16, rear_axle=.79,
         door_side=-1, colors={"glass": ("#2e3c44", .12, .0)},
         represents="Isuzu Erga — 도쿄 시내버스", share="Isuzu (버스 1위)"),

    # ------------------------------------------------------------- United States 2024
    # Toyota 12.5 %, Ford 12.3 %, Chevrolet 10.9 %, Honda 8.1 %, Nissan 5.4 %.
    spec(id="us_versa", name="Versa", brand="Nissan", country="us", category="light",
         archetype="hatch", L=4.490, W=1.740, H=1.455, color="#b6bcc0",
         wheel_r=.30,
         represents="Nissan Versa — 미국 최소형 세단(B세그먼트)", share="Nissan 5.4%"),
    spec(id="us_civic", name="Civic", brand="Honda", country="us", category="light",
         archetype="hatch", L=4.674, W=1.802, H=1.416, color="#3c5f96",
         wheel_r=.31,
         represents="Honda Civic — 미국 컴팩트 1위", share="Honda 8.1%"),
    spec(id="us_corolla", name="Corolla", brand="Toyota", country="us", category="light",
         archetype="hatch", L=4.630, W=1.780, H=1.435, color="#d3d6d3",
         wheel_r=.305,
         represents="Toyota Corolla — 미국 컴팩트 2위", share="Toyota 12.5%"),
    spec(id="us_camry", name="Camry", brand="Toyota", country="us", category="sedan",
         archetype="sedan", L=4.880, W=1.840, H=1.445, color="#a9b1b7",
         wheel_r=.33, light_bar=True,
         represents="Toyota Camry — 2024 미국 8위 309,876대", share="Toyota 12.5%"),
    spec(id="us_accord", name="Accord", brand="Honda", country="us", category="sedan",
         archetype="sedan", L=4.970, W=1.862, H=1.450, color="#3c4a5e",
         wheel_r=.33, represents="Honda Accord — 미국 중형 세단 2위", share="Honda 8.1%"),
    spec(id="us_altima", name="Altima", brand="Nissan", country="us", category="sedan",
         archetype="sedan", L=4.900, W=1.860, H=1.440, color="#6d7378",
         wheel_r=.33, represents="Nissan Altima — 미국 중형 세단", share="Nissan 5.4%"),
    spec(id="us_taxi_sienna", name="Sienna 택시", brand="Toyota", country="us",
         category="taxi", archetype="tallbox", L=5.170, W=1.990, H=1.745,
         color="#e9b62c", wheel_r=.33, roof_front=.40, roof_rear=.87,
         taxi_sign=True, checker=True, mirror_u=.40,
         represents="Toyota Sienna Hybrid — 뉴욕 옐로캡 주력", share="Toyota 12.5%"),
    spec(id="us_f150", name="F-150", brand="Ford", country="us", category="truck",
         archetype="pickup", L=5.885, W=2.030, H=1.950, color="#8f4a3c",
         wheel_r=.40, wheel_w=.30, cab_rear=.58, bed_floor=.43, bed_top=.66,
         front_axle=.20, rear_axle=.79, colors={"glass": ("#33414a", .12, .0)},
         represents="Ford F-Series — 2024 미국 1위 765,649대", share="Ford 12.3%"),
    spec(id="us_npr", name="NPR-HD", brand="Isuzu", country="us", category="truck",
         archetype="cabover", L=6.100, W=2.060, H=3.050, color="#e8eae5",
         wheel_r=.42, wheel_w=.28, cab_rear=.29, box_floor=.34, box_top=.96,
         front_axle=.14, rear_axle=.78,
         represents="Isuzu NPR-HD 박스트럭 — 미국 도심 배송", share="Isuzu (경트럭)"),
    spec(id="us_xcelsior", name="Xcelsior", brand="New Flyer", country="us",
         category="bus", archetype="bus", L=12.200, W=2.590, H=3.200,
         color="#dfe3e6", wheel_r=.51, wheel_w=.30, dual_rear=True,
         front_axle=.15, rear_axle=.77, door_side=1,
         colors={"glass": ("#2c3a43", .12, .0)},
         represents="New Flyer Xcelsior — 미국 시내버스 1위", share="New Flyer (버스 1위)"),

    # ---------------------------------------------------------------- Spain 2024
    # Toyota 9.4 %, Volkswagen 6.6 %, SEAT 6.4 %, Hyundai 6.4 %, Renault 6.3 %,
    # Kia 5.9 %, Dacia 5.6 %.
    spec(id="es_sandero", name="Sandero", brand="Dacia", country="es", category="light",
         archetype="hatch", L=4.088, W=1.848, H=1.499, color="#8fa4b3",
         wheel_r=.30,
         represents="Dacia Sandero — 2024 스페인 1위 32,994대", share="Dacia 5.6%"),
    spec(id="es_ibiza", name="Ibiza", brand="SEAT", country="es", category="light",
         archetype="hatch", L=4.059, W=1.780, H=1.445, color="#b03a30",
         wheel_r=.295,
         represents="SEAT Ibiza — 2024 스페인 3위 22,021대", share="SEAT 6.4%"),
    spec(id="es_500", name="500", brand="Fiat", country="es", category="light",
         archetype="hatch", L=3.570, W=1.627, H=1.488, color="#b7cdc2",
         wheel_r=.26,
         represents="Fiat 500 — 스페인 도심 소형차", share="Fiat (A세그먼트)"),
    spec(id="es_corolla", name="Corolla", brand="Toyota", country="es", category="sedan",
         archetype="sedan", L=4.630, W=1.780, H=1.435, color="#cfd3d5",
         wheel_r=.315,
         represents="Toyota Corolla — 2024 스페인 2위 22,129대", share="Toyota 9.4%"),
    spec(id="es_leon", name="León", brand="SEAT", country="es", category="sedan",
         archetype="hatch", L=4.368, W=1.800, H=1.456, color="#5f646a",
         wheel_r=.31,
         represents="SEAT León — 스페인 주력 해치백", share="SEAT 6.4%"),
    spec(id="es_octavia", name="Octavia", brand="Škoda", country="es", category="sedan",
         archetype="sedan", L=4.689, W=1.829, H=1.470, color="#2f4f74",
         wheel_r=.315,
         represents="Škoda Octavia — 스페인 택시·영업용 세단", share="Škoda (VW그룹 6.6%)"),
    spec(id="es_taxi_madrid", name="Prius+ 택시", brand="Toyota", country="es",
         category="taxi", archetype="tallbox", L=4.645, W=1.775, H=1.575,
         color="#eceee9", wheel_r=.30, roof_front=.38, roof_rear=.88,
         taxi_sign=True, mirror_u=.40,
         taxi_stripe=("livery_red", .48, .60),
         represents="Toyota Prius+ — 마드리드 택시 1위(흰색+빨강 사선)", share="Toyota 9.4%"),
    spec(id="es_daily", name="Daily", brand="IVECO", country="es", category="truck",
         archetype="cabover", L=7.000, W=2.010, H=2.900, color="#e6e8e3",
         wheel_r=.385, wheel_w=.26, cab_rear=.26, box_floor=.34, box_top=.96,
         front_axle=.13, rear_axle=.76,
         represents="IVECO Daily — 스페인 도심 배송 트럭", share="IVECO (경상용 1위)"),
    spec(id="es_citaro", name="Citaro", brand="Mercedes-Benz", country="es",
         category="bus", archetype="bus", L=12.000, W=2.550, H=3.100,
         color="#cfd4d3", wheel_r=.49, wheel_w=.29, dual_rear=True,
         front_axle=.15, rear_axle=.78, door_side=1,
         colors={"glass": ("#2b3940", .12, .0)},
         represents="Mercedes-Benz Citaro — 스페인 시내버스 표준", share="Mercedes-Benz"),
]

RESEARCH = {
    "year": 2024,
    "scope": "신차 승용·경상용차 판매 (AECA 기준 국가별 등록 대수)",
    "kr": {
        "market_units": 1622130,
        "brands": {"Hyundai": 35.4, "Kia": 33.3, "Genesis": 8.2, "BMW": 4.5,
                   "Mercedes-Benz": 4.1, "KG Mobility": 2.9},
        "top_models": [
            {"model": "Kia Sorento", "units": 94538, "segment": "중형 SUV"},
            {"model": "Kia Carnival", "units": 82748, "segment": "미니밴"},
            {"model": "Hyundai Santa Fe", "units": 77161, "segment": "중형 SUV"},
            {"model": "Kia Sportage", "units": 74255, "segment": "준중형 SUV"},
            {"model": "Hyundai Grandeur", "units": 71656, "segment": "준대형 세단"},
            {"model": "Hyundai Porter", "units": 68637, "segment": "1톤 트럭"},
            {"model": "Kia Seltos", "units": 61897, "segment": "소형 SUV"},
            {"model": "Hyundai Sonata", "units": 57355, "segment": "중형 세단"},
        ],
        "taxi": "쏘나타·K5 중형 세단(은색), 모범택시는 검정",
        "bus": "Hyundai Elec City 저상 시내버스(간선 파랑)",
        "truck": "Hyundai Porter II / Kia Bongo III 1톤",
    },
    "jp": {
        "market_units": 4421494,
        "brands": {"Toyota": 30.7, "Suzuki": 16.3, "Honda": 15.1, "Nissan": 10.8,
                   "Daihatsu": 8.3, "Mazda": 3.2},
        "top_models": [
            {"model": "Honda N-BOX", "units": 206272, "segment": "경자동차"},
            {"model": "Toyota Corolla", "units": 166956, "segment": "준중형 세단"},
            {"model": "Toyota Yaris", "units": 166162, "segment": "소형 해치백"},
            {"model": "Toyota Sienta", "units": 111090, "segment": "컴팩트 MPV"},
            {"model": "Nissan Note", "units": 101766, "segment": "소형 해치백"},
            {"model": "Toyota Prius", "units": 83485, "segment": "해치백 HEV"},
            {"model": "Nissan Serena", "units": 80899, "segment": "미니밴"},
            {"model": "Toyota Alphard", "units": 79374, "segment": "고급 미니밴"},
        ],
        "taxi": "Toyota JPN Taxi(전용 LPG 하이브리드)",
        "bus": "Isuzu Erga / Hino Blue Ribbon 시내버스",
        "truck": "Isuzu Elf 2톤, Suzuki Carry 경트럭",
    },
    "us": {
        "market_units": 15900000,
        "brands": {"Toyota": 12.5, "Ford": 12.3, "Chevrolet": 10.9, "Honda": 8.1,
                   "Nissan": 5.4, "Hyundai": 5.3, "Kia": 5.0},
        "top_models": [
            {"model": "Ford F-Series", "units": 765649, "segment": "풀사이즈 픽업"},
            {"model": "Chevrolet Silverado", "units": 542517, "segment": "풀사이즈 픽업"},
            {"model": "Toyota RAV4", "units": 475193, "segment": "컴팩트 SUV"},
            {"model": "Honda CR-V", "units": 402791, "segment": "컴팩트 SUV"},
            {"model": "Ram Pickup", "units": 373120, "segment": "풀사이즈 픽업"},
            {"model": "Tesla Model Y", "units": 372613, "segment": "전기 SUV"},
            {"model": "GMC Sierra", "units": 322946, "segment": "풀사이즈 픽업"},
            {"model": "Toyota Camry", "units": 309876, "segment": "중형 세단"},
        ],
        "taxi": "Toyota Sienna 하이브리드(뉴욕 옐로캡)",
        "bus": "New Flyer Xcelsior 40ft / Gillig Low Floor",
        "truck": "Ford F-150, Isuzu NPR-HD 박스트럭",
        "note": "미국에는 경차 등급이 없어 B세그먼트 컴팩트를 경차 자리에 배치",
    },
    "es": {
        "market_units": 1016885,
        "brands": {"Toyota": 9.4, "Volkswagen": 6.6, "SEAT": 6.4, "Hyundai": 6.4,
                   "Renault": 6.3, "Kia": 5.9, "Dacia": 5.6},
        "top_models": [
            {"model": "Dacia Sandero", "units": 32994, "segment": "소형 해치백"},
            {"model": "Toyota Corolla", "units": 22129, "segment": "준중형 세단"},
            {"model": "SEAT Ibiza", "units": 22021, "segment": "소형 해치백"},
            {"model": "Hyundai Tucson", "units": 21595, "segment": "컴팩트 SUV"},
            {"model": "MG ZS", "units": 20386, "segment": "소형 SUV"},
            {"model": "SEAT Arona", "units": 20269, "segment": "소형 SUV"},
            {"model": "Renault Clio", "units": 19705, "segment": "소형 해치백"},
            {"model": "Toyota C-HR", "units": 18582, "segment": "컴팩트 SUV"},
        ],
        "taxi": "마드리드 흰색+빨강 사선, Toyota Prius+ / Octavia / León",
        "bus": "Mercedes-Benz Citaro / MAN Lion's City",
        "truck": "IVECO Daily, Mercedes Sprinter",
    },
    "sources": [
        "KAMA / 국내 완성차 2024년 판매 실적",
        "JADA 2024년 차명별 판매(登録車·軽)",
        "Cox Automotive / Wards 2024년 미국 브랜드·차종 판매",
        "ANFAC 2024년 스페인 승용차 판매",
    ],
}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--country", nargs="+", choices=("kr", "jp", "us", "es"))
    parser.add_argument("--asset", nargs="+", help="generate only these model IDs")
    parser.add_argument("--out", type=Path, default=OUT)
    add_arguments(parser)
    args = parser.parse_args(argv)
    if args.asset:
        unknown = set(args.asset) - {s["id"] for s in LINEUP}
        if unknown:
            parser.error(f"unknown model ID: {', '.join(sorted(unknown))}")
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    assets = generate(LINEUP, country_filter=args.country, asset_filter=args.asset,
                      qa=options(args), out=out)
    if args.asset or args.country:
        existing = out / "manifest.json"
        if existing.is_file():
            kept = [row for row in json.loads(existing.read_text(encoding="utf-8"))["assets"]
                    if row["id"] not in {a["id"] for a in assets}]
            assets = kept + assets
    path = write_manifest(assets, out)
    print(f"{len(assets)} vehicles -> {path}")


if __name__ == "__main__":
    main()
