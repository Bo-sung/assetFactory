"""sand3d 데모 — README의 quickstart 예제.

실행:  .venv\\Scripts\\python.exe demo.py
"""
from pathlib import Path

import sand3d as s3d


def bracket(w=80, d=40, t=6, hole_d=6.6, pitch=50):
    plate = s3d.extrude("plate", s3d.rect(w, d, r=4), t)
    s3d.hole(plate, hole_d, on=s3d.grid(2, 1, pitch, 0))
    s3d.fillet(plate, 1, edges="top")
    return plate


if __name__ == "__main__":
    out = Path(__file__).with_name("out") / "bracket" / "bracket.glb"
    out.parent.mkdir(parents=True, exist_ok=True)
    s3d.export(bracket(), out)
    print(f"done -> {out}")
