from __future__ import annotations

import sand3d as s3d

import city_layout as layout


FLOOR = 3.05


def _pick(lots, kind):
    return next((lot for lot in lots if lot.kind == kind), None)


def _place(obj, lot, dx, dy, z, rz=0):
    ox, oy = layout.rotate(dx, dy, lot.face)
    return s3d.at(obj, x=lot.x + ox, y=lot.y + oy, z=z, rz=layout.FACING[lot.face] + rz)


def _group_at(name, parts, x, y, z, rz=0):
    return s3d.at(s3d.group(name, parts), x=x, y=y, z=z, rz=rz)


def _origin_box(kit, name, w, d, h, color):
    return kit.box(name, 0, 0, 0, w, d, h, color)


def _tree(kit, x, y, z, scale=1.0):
    parts = [
        kit.box("Tree trunk", 0, 0, 0.85 * scale, 0.26 * scale, 0.26 * scale, 1.7 * scale, "bark"),
        kit.box("Tree crown low", 0, 0, 2.0 * scale, 1.1 * scale, 1.1 * scale, 1.0 * scale, "leaf"),
        kit.box("Tree crown high", 0, 0, 2.8 * scale, 0.72 * scale, 0.72 * scale, 0.72 * scale, "leaf"),
    ]
    return _group_at("Tree", parts, x, y, z)


def _bench(kit, x, y, z, rz=0):
    parts = [
        kit.box("Bench seat", 0, 0, 0.18, 1.0, 0.3, 0.09, "wood"),
        kit.box("Bench back", 0, -0.08, 0.48, 1.0, 0.1, 0.42, "wood"),
        kit.box("Bench leg L", -0.38, 0, 0.04, 0.08, 0.08, 0.36, "slate"),
        kit.box("Bench leg R", 0.38, 0, 0.04, 0.08, 0.08, 0.36, "slate"),
    ]
    return _group_at("Bench", parts, x, y, z, rz=rz)


def _sign_pole(kit, x, y, z, color="pale_blue", pole="slate", w=0.9, h=0.9):
    parts = [
        kit.box("Pole", 0, 0, 0.95, 0.1, 0.1, 1.9, pole),
        kit.box("Sign", 0, 0, 2.1, w, 0.12, h, color),
    ]
    return _group_at("Sign pole", parts, x, y, z)


def _shield(kit, x, y, z, rz=0):
    outer = s3d.extrude(
        "Shield outer",
        s3d.poly([(0.0, 0.88), (0.58, 0.32), (0.48, -0.5), (0.0, -0.98), (-0.48, -0.5), (-0.58, 0.32)]),
        0.14,
        both=True,
    )
    inner = s3d.extrude(
        "Shield inner",
        s3d.poly([(0.0, 0.64), (0.38, 0.18), (0.3, -0.34), (0.0, -0.7), (-0.3, -0.34), (-0.38, 0.18)]),
        0.08,
        both=True,
    )
    star = kit.box("Shield star", 0, 0.02, 0.0, 0.24, 0.06, 0.24, "white")
    parts = [
        s3d.at(kit.tint(outer, "navy"), x=0, y=0, z=0),
        s3d.at(kit.tint(inner, "pale_blue"), x=0, y=0, z=0),
        star,
    ]
    return _group_at("Police shield", parts, x, y, z, rz=rz)


def _hospital(kit, lot, yard_z):
    w, d = layout.TYPES[lot.kind].size
    z = yard_z + lot.floors * FLOOR
    parts = []
    parts.append(_place(kit.box("Hospital canopy", 0, 0, 0, 4.8, 1.5, 0.24, "teal"), lot, 0, -d / 2 - 0.62, yard_z + 1.9))
    parts.append(_place(kit.box("Hospital trim", 0, 0, 0, 5.0, 0.16, 0.16, "white"), lot, 0, -d / 2 - 0.72, yard_z + 2.08))
    sign_z = z - 1.55
    parts.append(_place(kit.box("Hospital sign back", 0, 0, 0, 3.8, 0.16, 2.7, "white"), lot, 0, -d / 2 - 0.12, sign_z))
    parts.append(_place(kit.box("Hospital H bar L", 0, 0, 0, 0.24, 0.12, 1.8, "teal"), lot, -0.75, -d / 2 - 0.08, sign_z))
    parts.append(_place(kit.box("Hospital H bar R", 0, 0, 0, 0.24, 0.12, 1.8, "teal"), lot, 0.75, -d / 2 - 0.08, sign_z))
    parts.append(_place(kit.box("Hospital H cross", 0, 0, 0, 1.25, 0.12, 0.3, "teal"), lot, 0, -d / 2 - 0.08, sign_z + 0.05))
    return parts


def _police(kit, lot, yard_z):
    w, d = layout.TYPES[lot.kind].size
    z = yard_z + 1.05
    parts = []
    parts.append(_place(kit.box("Police garage door", 0, 0, 0, 5.9, 0.16, 2.7, "pale_blue"), lot, 0, -d / 2 - 0.08, z))
    parts.append(_place(kit.box("Police garage stripe", 0, 0, 0, 5.7, 0.06, 0.12, "navy"), lot, 0, -d / 2 - 0.02, z + 0.72))
    parts.append(_place(_shield(kit, 0, 0, 0), lot, -3.3, -d / 2 - 0.1, yard_z + 3.9))
    parts.append(_place(kit.box("Police beacon", 0, 0, 0, 0.9, 0.9, 0.18, "navy"), lot, 0, 0.0, yard_z + 9.0))
    parts.append(_place(kit.box("Police beacon light", 0, 0, 0, 0.36, 0.36, 0.18, "white"), lot, 0, 0.0, yard_z + 9.16))
    return parts


def _bus_shelter(kit, x, y, z):
    parts = [
        kit.box("Shelter pad", x, y, z + 0.02, 4.0, 1.6, 0.05, "walk"),
        kit.box("Shelter roof", x, y - 0.18, z + 2.5, 4.15, 1.0, 0.18, "navy"),
        kit.box("Shelter back", x, y - 0.55, z + 1.15, 4.0, 0.12, 2.0, "pale_blue"),
        kit.box("Shelter seat", x - 0.15, y - 0.15, z + 0.38, 1.4, 0.22, 0.1, "wood"),
        kit.box("Shelter sign pole", x + 2.1, y + 0.38, z + 0.95, 0.08, 0.08, 1.9, "slate"),
        kit.box("Shelter sign", x + 2.1, y + 0.38, z + 2.05, 0.72, 0.16, 0.72, "pale_blue"),
        kit.box("Bus stop mark", x + 1.25, y + 0.78, z + 0.03, 1.2, 0.16, 0.03, "white"),
    ]
    return parts


def _parking_lot(kit, yard_z):
    parts = [kit.box("Parking slab", -4.5, 0, yard_z + 0.02, 23.0, 32.0, 0.05, "asphalt")]
    for yy in (-12.0, -7.0, -2.0, 3.0, 8.0, 13.0):
        parts.append(kit.box(f"Line {yy}", 2.0, yy, yard_z + 0.05, 12.0, 0.12, 0.02, "white"))
    parts.append(kit.box("Driveway L", -7.0, -13.0, yard_z + 0.05, 0.12, 12.0, 0.02, "white"))
    parts.append(kit.box("Driveway R", -3.0, -13.0, yard_z + 0.05, 0.12, 12.0, 0.02, "white"))
    parts.append(kit.box("Driveway stop", -5.0, -15.0, yard_z + 0.05, 3.2, 0.16, 0.02, "white"))
    return parts


def _playground(kit, yard_z):
    parts = [kit.box("Play mat", 0, 0, yard_z + 0.02, 16.0, 11.0, 0.05, "walk")]
    # Slide tower
    parts += [
        kit.box("Slide post L", -4.85, 0.0, yard_z + 1.1, 0.12, 0.12, 2.2, "navy"),
        kit.box("Slide post R", -4.15, 0.0, yard_z + 1.1, 0.12, 0.12, 2.2, "navy"),
        kit.box("Slide deck", -4.5, 0.0, yard_z + 2.25, 1.05, 0.9, 0.18, "stripe"),
        kit.box("Slide roof", -4.5, 0.0, yard_z + 2.95, 1.35, 1.0, 0.2, "flower"),
        kit.box("Slide ramp", -3.65, -0.55, yard_z + 1.15, 1.1, 0.42, 1.0, "slate"),
    ]
    # Swing frame
    parts += [
        kit.box("Swing A", 2.8, -0.55, yard_z + 1.3, 0.12, 0.12, 2.6, "navy"),
        kit.box("Swing B", 4.1, -0.55, yard_z + 1.3, 0.12, 0.12, 2.6, "navy"),
        kit.box("Swing bar", 3.45, -0.55, yard_z + 2.55, 1.5, 0.12, 0.12, "navy"),
        kit.box("Swing seat", 3.45, -0.55, yard_z + 0.65, 0.5, 0.18, 0.08, "wood"),
    ]
    # Seesaw
    parts += [
        kit.box("Seesaw pivot", 0.0, 3.6, yard_z + 0.35, 0.4, 0.4, 0.7, "clay"),
        kit.box("Seesaw plank", 0.0, 3.6, yard_z + 0.78, 3.4, 0.18, 0.09, "wood"),
        kit.box("Seesaw end L", -1.45, 3.6, yard_z + 0.8, 0.35, 0.35, 0.35, "flower"),
        kit.box("Seesaw end R", 1.45, 3.6, yard_z + 0.8, 0.35, 0.35, 0.35, "stripe"),
    ]
    parts.append(_bench(kit, -6.0, -4.2, yard_z + 0.02, rz=90))
    parts.append(_bench(kit, 6.0, -4.2, yard_z + 0.02, rz=90))
    return parts


def _plaza(kit, yard_z):
    parts = [kit.box("Plaza paving", 0, 0, yard_z + 0.02, 17.0, 13.0, 0.05, "walk")]
    parts.append(kit.box("Plaza tile", 0, 0, yard_z + 0.04, 7.5, 5.0, 0.02, "curb"))
    parts.append(_bench(kit, -6.0, 3.8, yard_z + 0.02, rz=0))
    parts.append(_bench(kit, 6.0, 3.8, yard_z + 0.02, rz=180))
    parts.append(_bench(kit, -6.0, -3.8, yard_z + 0.02, rz=0))
    parts.append(_bench(kit, 6.0, -3.8, yard_z + 0.02, rz=180))
    parts.append(kit.box("Plaza planter L", -2.4, 0, yard_z + 0.14, 1.4, 1.4, 0.28, "park"))
    parts.append(kit.box("Plaza planter R", 2.4, 0, yard_z + 0.14, 1.4, 1.4, 0.28, "park"))
    return parts


def _park(kit, yard_z):
    parts = [kit.box("Park lawn", 0, 0, yard_z + 0.01, 18.0, 18.0, 0.03, "park")]
    parts.append(kit.box("Park path", 0, 0, yard_z + 0.04, 1.15, 14.5, 0.03, "walk"))
    parts.append(kit.box("Park path cross", 0, -1.8, yard_z + 0.04, 7.8, 1.0, 0.03, "walk"))
    for x, y, s in [(-7.8, 6.4, 0.9), (7.8, 6.4, 0.9), (-7.8, -4.7, 1.0), (7.8, -4.7, 1.0)]:
        parts.append(_tree(kit, x, y, yard_z, scale=s))
    parts.append(_bench(kit, -4.4, 6.6, yard_z + 0.02, rz=0))
    parts.append(_bench(kit, 4.4, -6.6, yard_z + 0.02, rz=180))
    return parts


def _c2(kit, lots, yard_z):
    parts = []
    parts.extend(_bus_shelter(kit, 8.6, 17.8, yard_z))
    parts.append(_sign_pole(kit, 10.1, 18.9, yard_z, color="pale_blue", w=0.78, h=0.78))
    return parts


def block_extras(kit, code, lots, yard_z):
    if code == "A4":
        return _park(kit, yard_z)
    if code == "B2":
        lot = _pick(lots, "hospital")
        return _hospital(kit, lot, yard_z) if lot else []
    if code == "B3":
        return _parking_lot(kit, yard_z)
    if code == "C2":
        return _c2(kit, lots, yard_z)
    if code == "C3":
        lot = _pick(lots, "police")
        return _police(kit, lot, yard_z) if lot else []
    if code == "D1":
        return _playground(kit, yard_z)
    if code == "D4":
        return _plaza(kit, yard_z)
    return []
