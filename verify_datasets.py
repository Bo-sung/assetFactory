from pathlib import Path
import pyarrow.parquet as pq

for name in ['sand3d-objaverse', 'sand3d-cad', 'sand3d-articraft', 'sand3d-automate', 'sand3d-simready']:
    files = sorted(Path('data/' + name).rglob('*.parquet'))
    if not files:
        print(name, ': parquet 없음!')
        continue
    rows = sum(pq.ParquetFile(f).metadata.num_rows for f in files)
    r = pq.ParquetFile(files[0]).read(['id', 'entry']).slice(0, 1).to_pylist()[0]
    print(f"{name}: {len(files)} shards, {rows:,} rows, sample id={r['id'][:40]} entry={r['entry']}")
