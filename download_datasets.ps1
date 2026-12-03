# Sand3D 5개 데이터셋을 data/ 아래로 다운로드
$env:HF_HUB_ENABLE_HF_TRANSFER = "0"
$datasets = @(
    "Sandflow/sand3d-objaverse",
    "Sandflow/sand3d-cad",
    "Sandflow/sand3d-articraft",
    "Sandflow/sand3d-automate",
    "Sandflow/sand3d-simready"
)
foreach ($d in $datasets) {
    $name = $d.Split("/")[1]
    Write-Host "=== downloading $d -> data/$name ==="
    .venv\Scripts\hf.exe download $d --repo-type dataset --local-dir "data/$name"
    if ($LASTEXITCODE -ne 0) { Write-Host "FAILED: $d"; exit 1 }
}
Write-Host "=== all done ==="
