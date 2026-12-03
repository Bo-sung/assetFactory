# 3D Asset Factory

[sand3d](https://github.com/Sandflow-ai/sand3d) 라이브러리로 게임용 로우폴리 3D 에셋(GLB)을 코드로 생성하는 작업 환경입니다.
[Sand3D 데이터셋](https://huggingface.co/collections/Sandflow/sand3d)을 참고 자료로 씁니다.
(참고: [Hugging Face 블로그 글](https://huggingface.co/blog/Sandflow/sand3d-106094-3d-objects-in-one-code-substrate-for))

이 저장소에는 **공용 파이프라인과 생성 템플릿만** 들어 있습니다. 생성된 에셋(`out/`)과 데이터셋(`data/`)은 포함하지 않으므로 아래 순서대로 직접 만들어야 합니다.

## 구성

| 항목 | 값 |
|---|---|
| Python | 3.13 (uv 가상환경 `.venv`) |
| sand3d | 1.6.3 |
| bpy | 5.2.x (sand3d 의존성으로 설치되는 Blender 엔진 — 시스템 Blender 설치와 무관) |
| 데이터셋 | `data/sand3d-{objaverse,cad,articraft,automate,simready}` (parquet) |

## 환경 세팅

```powershell
uv venv --python 3.13
uv pip install -r requirements.txt
powershell -File download_datasets.ps1        # 데이터셋 전체 (~수십 GB) → data/
.venv\Scripts\python.exe verify_datasets.py   # 데이터셋별 shard·행 수 확인
```

`requirements.txt`에는 직접 사용하는 패키지만 버전을 고정해 두었습니다. `bpy`는 `sand3d`의 의존성으로 함께 설치됩니다.

## 저장소 구조

| 경로 | 내용 | git |
|---|---|---|
| `asset_postprocess.py`, `glb_mesh_opt.py`, `mesh_overlap.py`, `process_assets.py` | GLB 겹침 검사·최적화 공용 파이프라인 | 추적 |
| `preview.py`, `render_views.py` | Blender(bpy) 범용 미리보기 렌더 | 추적 |
| `download_datasets.ps1`, `verify_datasets.py`, `inspect_dataset.py` | 데이터셋 다운로드·확인 | 추적 |
| `demo.py`, `camping_chair.py` | 템플릿 1: 단일 소품 | 추적 |
| `vehicle_kit.py` | 템플릿 2: 에셋 키트 | 추적 |
| `city_layout.py`, `city_facilities.py`, `lowpoly_city.py`, `render_lowpoly_city.py`, `city_layouts/` | 템플릿 3: 레이아웃 기반 도시 | 추적 |
| `tests/` | 추적 중인 코드의 테스트 | 추적 |
| `tools/Alley/BuildAlleyKit.cs` | Unity 골목 키트 빌드 스크립트 (에디터 전용) | 추적 |
| `out/` | 생성된 GLB·미리보기·매니페스트 | 제외 |
| `data/` | Sand3D 데이터셋 | 제외 |
| 그 밖의 루트 `*.py`, `*_layouts/` | 개별 에셋 생성·렌더 스크립트 | 제외 |

### 생성 스크립트 관리 규칙

`.gitignore`는 루트의 `*.py`를 **기본 제외**하고, 공용 도구와 템플릿만 `!/파일명.py`로 허용합니다. 새 생성 스크립트를 만들면 자동으로 git에서 빠지며, 템플릿으로 공유하려면 `.gitignore`에 허용 줄을 추가합니다. 이때 그 스크립트가 import하는 모듈도 함께 허용해야 저장소만으로 실행됩니다.

## 공용 파이프라인: GLB 겹침 검사와 최적화

템플릿 생성기(`vehicle_kit.py`, `lowpoly_city.py`)는 내보낸 뒤 기본으로 `audit`을 실행합니다. GLB의 면은 수정하지 않고, 옆에 `*.meshqa.json`(부품 경로·면 번호·좌표·전후 수치)과 `*.overlap.svg`(위치 지도)를 저장합니다. 이미 만든 GLB를 한꺼번에 처리하려면 다음과 같이 실행합니다.

```powershell
.venv\Scripts\python.exe process_assets.py out/lowpoly_city/lowpoly_city.glb                      # 검사만
.venv\Scripts\python.exe process_assets.py out/lowpoly_city/lowpoly_city.glb --postprocess safe   # 최적화 사본 + 검사
.venv\Scripts\python.exe lowpoly_city.py --postprocess reuse                                      # 생성 시 *_reuse.glb도 함께 생성
```

- `safe`: 같은 메시에 속한 동일 재질의 삼각형 중 방향·위치·노멀·UV 등 정점 데이터가 정확히 같은 경우만 제거합니다. 기존 파일은 덮어쓰지 않습니다.
- `reuse`: `safe`에 더해 정점과 재질이 같은 메시를 공유합니다. **개별 노드와 배치 원점은 유지**합니다. 메시 저장량은 줄지만, 엔진에서 드로 콜이 자동으로 줄어드는 것은 아닙니다.
- `off`: 새 모델 생성 때 검사도 생략합니다. `--qa-max-checks 0`은 완전 겹침 후보만 검사합니다. `partial_scan_complete: false`는 일부 겹침 검사 예산이 끝났거나 검사를 끈 경우입니다. 필요하면 `--qa-max-checks`를 높입니다.
- 간판·데칼·충돌·파괴용 부품은 이름 패턴으로 보호합니다. 이름이 다른 파괴 그룹은 생성 장면의 상위 오브젝트에 `qa_protect = true`를 지정하거나 `--qa-protect "이름 패턴*"`을 사용하세요. 두 면이 반대 방향이거나 일부만 겹치면 수정하지 않고 후보로만 남깁니다. 의도된 접합부도 보고될 수 있으므로, 보고서의 개수만 보고 맞닿은 면을 삭제하지 마세요. LOD와 파괴용 분리 메시 생성은 이 단계에 포함하지 않습니다.

`process_assets.py` 결과는 기본적으로 `out/_mesh_qa/` 아래에 원본 상대 경로를 따라 저장되고, `out/_mesh_qa/summary.csv`에서 대상과 결과를 비교할 수 있습니다. 이 단계에는 LLM 호출이 없습니다.

## 미리보기 렌더

```powershell
.venv\Scripts\python.exe preview.py <입력.glb> <출력.png> [yaw]   # workbench 엔진 단일 뷰
.venv\Scripts\python.exe render_views.py <입력.glb> <출력폴더>     # 3방향 뷰
```

## 템플릿 1: 단일 소품

```powershell
.venv\Scripts\python.exe demo.py            # out/bracket/bracket.glb — sand3d 최소 예제
.venv\Scripts\python.exe camping_chair.py   # out/camping_chair/camping_chair.{glb,usda}
```

sand3d 프로그램 규칙: 구조(목차 함수)를 먼저 쓰고, 부품마다 함수 하나를 둡니다.
API 전체는 [sand3d.sandflow.ai/api.html](https://sand3d.sandflow.ai/api.html),
LLM 시스템 프롬프트용 요약은 [docs/api.md](https://github.com/Sandflow-ai/sand3d/blob/main/docs/api.md) (약 3,600토큰)를 참고하세요.

## 템플릿 2: 에셋 키트 — 로우폴리 도시 차량 39종

여러 에셋을 사양 표에서 일괄 생성하고 `manifest.json`과 겹침 검사 결과를 함께 남기는 패턴입니다.

```powershell
.venv\Scripts\python.exe vehicle_kit.py                                # 39종 GLB + manifest (기본 audit) → out/vehicles/
.venv\Scripts\python.exe vehicle_kit.py --country kr jp                # 국가별 생성
.venv\Scripts\python.exe vehicle_kit.py --asset kr_ray kr_taxi_sonata  # 모델 ID 지정
```

차종은 한국·일본·미국·스페인의 **2024년 신차 판매**를 기준으로 골랐습니다. `manifest.json`의 `market` 항목에 국가별 브랜드 점유율, 차종별 판매 순위, 택시·버스·트럭의 실제 운용 차종이 함께 들어 있습니다.

| 국가 | 브랜드 점유율(2024) | 반영한 모델 |
|---|---|---|
| 한국 | Hyundai 35.4 %, Kia 33.3 %, Genesis 8.2 % | 경차 레이·모닝·캐스퍼 / 세단 그랜저·K5·쏘나타·G80 / 쏘나타 택시 / 포터 II / 시내버스 |
| 일본 | Toyota 30.7 %, Suzuki 16.3 %, Honda 15.1 %, Nissan 10.8 %, Daihatsu 8.3 % | 경차 N-BOX·스페이시아·탄토 / 세단 카롤라·프리우스·크라운 / JPN Taxi / 엘프·캐리(경트럭) / 에르가 |
| 미국 | Toyota 12.5 %, Ford 12.3 %, Chevrolet 10.9 %, Honda 8.1 %, Nissan 5.4 % | 소형 Versa·Civic·Corolla / 세단 Camry·Accord·Altima / Sienna 택시 / F-150·NPR 박스트럭 / Xcelsior |
| 스페인 | Toyota 9.4 %, Volkswagen 6.6 %, SEAT 6.4 %, Hyundai 6.4 %, Renault 6.3 %, Kia 5.9 %, Dacia 5.6 % | 소형 Sandero·Ibiza·500 / 세단 Corolla·León·Octavia / 프리우스+ 마드리드 택시 / 데일리 / 시타로 |

- 차체는 단면 로프트(loft) 하나로 만들어 **한 대당 700~1,000 삼각형**입니다. 창문·지붕·범퍼 색은 면 단위 재질로 칠하고, 별도 지오메트리는 램프·범퍼·거울·번호판·택시 표시등·버스 행선판 정도만 둡니다.
- 노드는 `Body`, `Trim`, 바퀴 4개(`Wheel_FL` …)로 분리되어 있어 엔진에서 바퀴만 회전시킬 수 있습니다. 버스는 후륜 복륜이라 바퀴가 6개입니다. 텍스처·본·애니메이션은 없습니다.
- 축은 저작 시 +Z 위·-Y 전방, GLB에서는 +Y 위·+Z 전방입니다. 원점은 바퀴가 닿는 지면이고, 타이어 아래 모서리가 정확히 `0`에 닿습니다.

## 템플릿 3: 레이아웃 기반 로우폴리 4×4 도시

블록 배치를 JSON으로 입력하고, 검사기로 확인한 뒤 공통 생성기로 도시 전체를 조립하는 패턴입니다.

```powershell
.venv\Scripts\python.exe city_layout.py             # 16블록 배치 검사 (블록 이름을 주면 해당 블록만)
.venv\Scripts\python.exe lowpoly_city.py            # out/lowpoly_city/lowpoly_city.glb
.venv\Scripts\python.exe render_lowpoly_city.py out/lowpoly_city/lowpoly_city.glb   # top·iso 미리보기 PNG
```

기준 블록과 도로 골격만 따로 확인할 수도 있습니다.

```powershell
.venv\Scripts\python.exe city_layout.py A1
.venv\Scripts\python.exe lowpoly_city.py --pilot     # A1 기준 블록 → out/lowpoly_city/drafts/
.venv\Scripts\python.exe lowpoly_city.py --grid      # 도로·보도·16블록 골격
.venv\Scripts\python.exe render_lowpoly_city.py out/lowpoly_city/drafts/lowpoly_city_pilot.glb --views iso
```

`city_layouts/`에는 블록별 건물 배치만 입력합니다. 건물 부품, 층고, 색상, 지붕, 창문은 `lowpoly_city.py`에서 공통으로 생성하고, `city_layout.py`가 용도·동수·보도 침범·건물 간격을 확인합니다. 16개 블록의 배치가 모두 유효하면 `lowpoly_city.py`를 인수 없이 실행해 통합 GLB를 만듭니다.

## 테스트

```powershell
.venv\Scripts\python.exe -m unittest tests.test_asset_postprocess   # 파이프라인 단위 테스트 (생성물 불필요)
.venv\Scripts\python.exe -m unittest tests.test_vehicle_kit         # out/vehicles/ 생성물 검증
```

`test_vehicle_kit`은 `vehicle_kit.py`로 만든 `out/vehicles/`를 읽으므로 먼저 생성기를 실행해야 합니다. 이 중 `test_previews_and_catalogues_exist`는 개별 프리뷰와 카탈로그 PNG를 확인하는데, 이를 만드는 `render_vehicle_kit.py`는 저장소에 없어 새로 받은 저장소에서는 실패합니다.

## Unity 골목 키트 (`tools/Alley/BuildAlleyKit.cs`)

URP Unity 프로젝트의 에디터 폴더에 넣고 `BuildAlleyKit.Build`를 실행하면 골목·보행로 스트립과 맨홀 뚜껑 메시·재질·프리팹을 만들고 `Alley_Kit.unitypackage`와 배치 미리보기를 내보냅니다. 프로젝트에 `Assets/Reference/Road_Asphalt.mat`(URP Lit)이 있어야 하며, 출력 폴더는 환경 변수 `ALLEY_OUTPUT`으로 지정합니다.

## 데이터셋

```powershell
.venv\Scripts\python.exe inspect_dataset.py sand3d-cad 3   # 데이터셋 이름, 출력할 행 수
```

| 데이터셋 | 개수 | 출처 |
|---|---|---|
| sand3d-objaverse | 66,887 | Objaverse |
| sand3d-cad | 24,495 | Zero-To-CAD, CADFS |
| sand3d-articraft | 9,209 | Articraft (관절 있음) |
| sand3d-automate | 3,169 | AutoMate |
| sand3d-simready | 2,334 | NVIDIA SimReady |

각 물체는 `program`(sand3d 프로그램), `entry`(진입 함수명), `usda_path`(OpenUSD 파일),
`render`(렌더), `f_score`(재구성 정확도) 컬럼을 가집니다.
