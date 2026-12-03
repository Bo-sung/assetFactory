"""로우폴리 캠핑용 의자 — 접이식 X-프레임 체어.

접이식 캠프체어 구조:
  - 좌우 양쪽면에 X자로 교차하는 각진(8면관) 파이프
  - 방석과 등판은 원단 슬링 — 얇은 판으로 low-poly 처리
  - 치수 mm, 의자 전체 높이 ~620, 앉는 면 ~320

실행:  .venv\\Scripts\\python.exe camping_chair.py
"""
import math
from pathlib import Path

import sand3d as s3d

SIDE = 250          # 좌우 프레임 y 위치
TUBE = 25           # 프레임 파이프 지름


def camping_chair():
    """목차: 프레임, 브레이스, 원단. 각 add_ 라인을 지우면 그 디테일만 사라진다."""
    frame = side_frames()
    seat = add_seat()
    back = add_backrest()
    return s3d.assembly("camping_chair", frame, seat, back)


def tube(name, p0, p1, y=0, d=TUBE, sides=8):
    """x·z 평면의 두 점 사이를 잇는 각진 파이프 (로우폴리: 8면 단면)."""
    dx, dz = p1[0] - p0[0], p1[1] - p0[1]
    ob = s3d.extrude(name, s3d.polygon(sides, d), math.hypot(dx, dz))
    return s3d.at(s3d.at(ob, y=y), x=p0[0], z=p0[1],
                  ry=math.degrees(math.atan2(dx, dz)))


def rail(name, x, z, length, d=TUBE, sides=8):
    """y 축을 따라 좌우 프레임을 잇는 가로대."""
    ob = s3d.extrude(name, s3d.polygon(sides, d), length)
    return s3d.at(ob, x=x, y=length / 2, z=z, rx=90)


def side_frames():
    """양쪽 X-프레임: 앞다리·뒷다리·등받이 튜브, 가로대 3개."""
    parts = []
    for y in (-SIDE, SIDE):
        parts += [
            tube(f"leg_front_{'l' if y < 0 else 'r'}", (250, 10), (120, 320), y),
            tube(f"leg_rear_{'l' if y < 0 else 'r'}", (-270, 10), (-40, 320), y),
            tube(f"back_{'l' if y < 0 else 'r'}", (-40, 320), (-175, 610), y),
        ]
    parts += [
        rail("rail_front", 120, 320, 2 * SIDE),
        rail("rail_rear", -40, 320, 2 * SIDE),
        rail("rail_top", -175, 610, 2 * SIDE),
    ]
    # 브레이스 — 접이식 X-프레임의 특징
    parts += [tube(f"brace_{'l' if y < 0 else 'r'}", (240, 40), (-40, 315), y, d=16)
              for y in (-SIDE, SIDE)]
    frame = s3d.group("frame", *parts)
    s3d.material(frame, "aluminium", color="#7d8590", roughness=0.45, metallic=0.8)
    return frame


def add_seat():
    """방석 원단: 앞뒤 레일 사이에 살짝 기운 얇은 판."""
    seat = s3d.at(s3d.box("seat", 175, 500, 8), x=40, z=306, ry=-4)
    s3d.material(seat, "fabric", color="#2f6f4f", roughness=0.95)
    return seat


def add_backrest():
    """등판 원단: 뒤 허브에서 등받이 튜브를 타고 25도 젖혀진 판."""
    back = s3d.at(s3d.box("backrest", 330, 440, 8), x=-105, z=452, ry=-115)
    s3d.material(back, "fabric", color="#2f6f4f", roughness=0.95)
    return back


if __name__ == "__main__":
    chair = camping_chair()
    out = Path(__file__).with_name("out") / "camping_chair"
    out.mkdir(parents=True, exist_ok=True)
    s3d.export(chair, out / "camping_chair.glb")
    s3d.export(chair, out / "camping_chair.usda")
    print(f"done -> {out}")
