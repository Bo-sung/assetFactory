r"""다운로드한 Sand3D 데이터셋을 훑어보는 스크립트.

실행:  .venv\Scripts\python.exe inspect_dataset.py [데이터셋이름] [개수]
예시:  .venv\Scripts\python.exe inspect_dataset.py sand3d-cad 3
"""
import sys
from pathlib import Path

import pandas as pd

name = sys.argv[1] if len(sys.argv) > 1 else "sand3d-cad"
n = int(sys.argv[2]) if len(sys.argv) > 2 else 2

root = Path("data") / name
files = sorted(root.rglob("*.parquet"))
if not files:
    sys.exit(f"{root} 에 parquet 파일이 없습니다. download_datasets.ps1 을 먼저 실행하세요.")

df = pd.read_parquet(files[0])
print(f"{name}: {len(files)}개 shard, 첫 shard {len(df):,}행")
print("columns:", list(df.columns), "\n")

for _, row in df.head(n).iterrows():
    print("=" * 70)
    print("id:", row.get("id"))
    if "f_score" in row and row["f_score"] is not None:
        print("f_score:", row["f_score"])
    entry = row.get("entry")
    print("entry:", entry)
    print("-" * 70)
    print(row["program"][:2000])
    print()
