"""Data-only contract for the Sand3D city, in metres (X east, Y north, Z up)."""
from collections import Counter
from dataclasses import dataclass
import json
from math import isfinite
from pathlib import Path


BLOCK = 40.0
HALF = BLOCK / 2
SIDEWALK = 2.2  # Inside the 40 m block.
COLUMNS = (-72.0, -24.0, 24.0, 72.0)
ROWS = (74.0, 26.0, -26.0, -74.0)
VERTICAL_STREETS = (-96.0, -48.0, 0.0, 48.0, 96.0)
HORIZONTAL_STREETS = ((98.0, 8.0), (50.0, 8.0), (0.0, 12.0), (-50.0, 8.0), (-98.0, 8.0))
STREET = 8.0
MIN_GAP = 1.6
LAYOUT_DIR = Path(__file__).with_name("city_layouts")

PROGRAM = {
    "A1": ("house",) * 4,
    "A2": ("rowhouse",) * 3,
    "A3": ("shop",) * 3,
    "A4": ("cafe", "toilet"),
    "B1": ("house",) * 3,
    "B2": ("hospital", "clinic", "pharmacy"),
    "B3": ("admin", "cafe"),
    "B4": ("office",) * 3,
    "C1": ("cafe",) * 3,
    "C2": ("shop",) * 3,
    "C3": ("police", "service", "garage"),
    "C4": ("shop",) * 3,
    "D1": ("admin", "toilet"),
    "D2": ("house",) * 4,
    "D3": ("apartment",) * 3,
    "D4": ("cafe", "info"),
}

# (min_x, min_y, max_x, max_y); keep these areas free of buildings.
OPEN_SPACES = {"A4": (-10, -10, 8, 10), "B3": (-16, -16, 7, 16),
               "D1": (-10, -10, 10, 10), "D4": (-10, -10, 8, 10),
               "C2": (-5, 11, 5, 17.8)}

# Scheme -> (wall, roof, accent); geometry uses these same schemes in all districts.
SCHEMES = {
    "cream": ("cream", "clay", "teal"),
    "sage": ("sage", "slate", "cream"),
    "peach": ("peach", "clay", "cream"),
    "gold": ("gold", "slate", "cream"),
    "blue": ("pale_blue", "slate", "teal"),
    "white": ("chalk", "slate", "teal"),
    "navy": ("navy", "slate", "pale_blue"),
}
FACING = {"S": 0, "E": 90, "N": 180, "W": 270}


@dataclass(frozen=True)
class Archetype:
    size: tuple[float, float]
    floors: tuple[int, int]
    roofs: tuple[str, ...]


TYPES = {
    "house": Archetype((9.6, 9.0), (1, 2), ("gable", "hip")),
    "rowhouse": Archetype((8.2, 12.2), (2, 3), ("gable", "flat")),
    "shop": Archetype((9.8, 8.6), (1, 2), ("flat", "gable")),
    "cafe": Archetype((8.2, 7.2), (1, 2), ("flat", "hip")),
    "toilet": Archetype((5.0, 4.4), (1, 1), ("flat", "hip")),
    "hospital": Archetype((19.6, 15.0), (3, 4), ("flat",)),
    "clinic": Archetype((9.4, 7.4), (1, 2), ("flat",)),
    "pharmacy": Archetype((7.6, 6.8), (1, 1), ("flat",)),
    "admin": Archetype((5.6, 5.6), (1, 1), ("flat", "hip")),
    "office": Archetype((10.8, 9.0), (2, 4), ("flat",)),
    "police": Archetype((15.4, 12.0), (2, 3), ("flat",)),
    "service": Archetype((8.0, 6.8), (1, 2), ("flat",)),
    "garage": Archetype((9.2, 7.8), (1, 1), ("flat",)),
    "apartment": Archetype((10.2, 12.0), (3, 4), ("flat", "hip")),
    "info": Archetype((5.4, 4.4), (1, 1), ("flat", "hip")),
}


@dataclass(frozen=True)
class Lot:
    kind: str
    x: float
    y: float
    face: str
    floors: int
    roof: str
    scheme: str

    def footprint(self):
        """Envelope including eaves and front steps/canopy."""
        w, d = TYPES[self.kind].size
        corners = [(a, b) for a in (-w / 2 - .4, w / 2 + .4) for b in (-d / 2 - 1.6, d / 2 + .4)]
        points = [rotate(a, b, self.face) for a, b in corners]
        x, y = zip(*points)
        return self.x + min(x), self.y + min(y), self.x + max(x), self.y + max(y)


def rotate(x, y, face):
    return {"S": (x, y), "E": (-y, x), "N": (-x, -y), "W": (y, -x)}[face]


def center(block):
    return COLUMNS[int(block[1]) - 1], ROWS[ord(block[0]) - ord("A")]


def intersects(a, b, gap=0.0):
    return (a[0] < b[2] + gap and b[0] < a[2] + gap
            and a[1] < b[3] + gap and b[1] < a[3] + gap)


def validate(block, entries):
    if block not in PROGRAM or not isinstance(entries, list):
        raise ValueError(f"{block}: expected a known block and a list of buildings")
    buildings = []
    for i, entry in enumerate(entries, 1):
        try:
            b = Lot(**entry)
            t = TYPES[b.kind]
            if b.face not in FACING or b.roof not in t.roofs or b.scheme not in SCHEMES:
                raise ValueError("unknown face, roof or color scheme")
            if type(b.floors) is not int or not t.floors[0] <= b.floors <= t.floors[1]:
                raise ValueError(f"floors must be in {t.floors}")
            if not all(type(v) in (float, int) and isfinite(v) for v in (b.x, b.y)):
                raise ValueError("x and y must be finite numbers")
            a = b.footprint()
            edge = HALF - SIDEWALK
            if min(a[:2]) < -edge or max(a[2:]) > edge:
                raise ValueError("building envelope would enter the sidewalk")
            if block in OPEN_SPACES and intersects(a, OPEN_SPACES[block]):
                raise ValueError("building envelope enters the reserved open area")
            for j, old in enumerate(buildings, 1):
                if intersects(a, old.footprint(), MIN_GAP):
                    raise ValueError(f"building is less than {MIN_GAP} m from building {j}")
        except (TypeError, KeyError, ValueError, OverflowError) as exc:
            raise ValueError(f"{block} building {i}: {exc}") from exc
        buildings.append(b)
    if Counter(b.kind for b in buildings) != Counter(PROGRAM[block]):
        raise ValueError(f"{block}: expected use/count {dict(Counter(PROGRAM[block]))}")
    return buildings


def load(block):
    return validate(block, json.loads((LAYOUT_DIR / f"{block}.json").read_text(encoding="utf-8")))


if __name__ == "__main__":
    import sys

    for name in sys.argv[1:] or PROGRAM:
        print(f"{name}: {len(load(name))} buildings OK")
