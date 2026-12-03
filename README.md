# 3D Asset Factory — Sand3D 설정

[sand3d](https://github.com/Sandflow-ai/sand3d) 라이브러리와 [Sand3D 데이터셋](https://huggingface.co/collections/Sandflow/sand3d)
환경 설정입니다. (참고: [Hugging Face 블로그 글](https://huggingface.co/blog/Sandflow/sand3d-106094-3d-objects-in-one-code-substrate-for))

## 구성

| 항목 | 값 |
|---|---|
| 가상환경 | `.venv` (uv, Python 3.13.18) |
| sand3d | 1.6.3 |
| bpy | 5.2.4 (Blender 엔진 내장 — 시스템의 Blender 설치와 무관) |
| 데이터셋 | `data/sand3d-{objaverse,cad,articraft,automate,simready}` (parquet) |

## 에셋 폴더

`out/`에서 완성 모델과 미리보기를 에셋별로 찾을 수 있습니다. 도시 시안은 각 도시의 `drafts/`, 렌더 테스트는 `out/_tests/`에 따로 보관합니다.

| 폴더 | 내용 |
|---|---|
| [`out/lowpoly_city/`](out/lowpoly_city/) | 4×4 로우폴리 도시와 미리보기 |
| [`out/dense_city/`](out/dense_city/) | 4×4 고밀도 도시와 미리보기 |
| [`out/metropolis_city/`](out/metropolis_city/) | 4×4 초고밀도 도심과 주간·야간 미리보기 |
| [`out/korean_buildings/`](out/korean_buildings/) | 한국식 빌라·상가·랜드마크 9종 개별 에셋 |
| [`out/korean_buildings/expansion/`](out/korean_buildings/expansion/) | 한국식 단층 건물 5종과 가상 도시 랜드마크 4종 |
| [`out/tokyo_buildings/`](out/tokyo_buildings/) | 도쿄풍 랜드마크·일반 상가·골목 상가·주택 12종 |
| [`out/barcelona_buildings/`](out/barcelona_buildings/) | 바르셀로나풍 주택·상가·시그니처 9종 |
| [`out/giantess_buildings/`](out/giantess_buildings/) | 거인 체급 도심 3단계(Lv.1~3, 72종) + 교외·연담화 단독/저층 주택(필지형 24종·본체형 24종) 총 120종 |
| [`out/korean_buildings/destruction_pilot/`](out/korean_buildings/destruction_pilot/) | 내부 4층이 있는 한빛빌라 동적 파괴용 시범 에셋 |
| [`out/world_landmarks/`](out/world_landmarks/) | 9개국의 도시 건축에서 영감을 받은 가상 랜드마크 9종 |
| [`out/vehicles/`](out/vehicles/) | 한국·일본·미국·스페인 로우폴리 차량 39종(경차·세단·택시·트럭·버스)과 카탈로그·라인업 |
| [`out/ba_aircraft/`](out/ba_aircraft/) | 블루아카이브(Kivotos) 풍 전투기 F-16C와 수송기 C-130H, 프리뷰·카탈로그 |
| [`out/_mesh_qa/`](out/_mesh_qa/) | 기존 도시·건물 에셋의 겹침 검사 및 최적화 사본 |
| [`out/camping_chair/`](out/camping_chair/) | 캠핑 의자 모델과 미리보기 |
| [`out/bracket/`](out/bracket/) | 브래킷 예제 모델 |
| [`out/mp18/`](out/mp18/) | MP18 에셋과 미리보기 |
| [`out/_tests/`](out/_tests/) | 렌더 테스트 이미지 |

## 사용법

### GLB 겹침 검사와 최적화

도시와 건물 생성기는 기본으로 `audit`을 실행합니다. GLB의 면은 수정하지 않고, 옆에 `*.meshqa.json`(부품 경로·면 번호·좌표·전후 수치)과 `*.overlap.svg`(위치 지도)를 저장합니다. 기존 GLB를 한꺼번에 처리하려면 다음과 같이 실행합니다.

```powershell
.venv\Scripts\python.exe process_assets.py                              # 기존 도시·건물 검사
.venv\Scripts\python.exe process_assets.py --postprocess reuse          # 별도 최적화 사본 + 검사
.venv\Scripts\python.exe process_assets.py out/metropolis_city/metropolis_city.glb --postprocess safe
.venv\Scripts\python.exe dense_city.py --postprocess reuse             # 새 *_reuse.glb 생성
```

- `safe`: 같은 메시에 속한 동일 재질의 삼각형 중 방향·위치·노멀·UV 등 정점 데이터가 정확히 같은 경우만 제거합니다. 기존 파일은 덮어쓰지 않습니다.
- `reuse`: `safe`에 더해 정점과 재질이 같은 메시를 공유합니다. **개별 노드와 배치 원점은 유지**합니다. 메시 저장량은 줄지만, 엔진에서 드로 콜이 자동으로 줄어드는 것은 아닙니다.
- `off`: 새 모델 생성 때 검사도 생략합니다. `--qa-max-checks 0`은 완전 겹침 후보만 검사합니다. `partial_scan_complete: false`는 일부 겹침 검사 예산이 끝났거나 검사를 끈 경우입니다. 필요하면 `--qa-max-checks`를 높입니다.
- 간판·데칼·충돌·파괴용 부품은 이름 패턴으로 보호합니다. 이름이 다른 파괴 그룹은 생성 장면의 상위 오브젝트에 `qa_protect = true`를 지정하거나 `--qa-protect "이름 패턴*"`을 사용하세요. 두 면이 반대 방향이거나 일부만 겹치면 수정하지 않고 후보로만 남깁니다. 의도된 접합부도 보고될 수 있으며, 맞닿은 면을 보고서 개수만 보고 삭제하지 마세요. LOD와 파괴용 분리 메시 생성은 이 단계에 포함하지 않습니다.

`process_assets.py` 결과는 기본적으로 `out/_mesh_qa/`의 원본 상대 경로 아래에 저장됩니다. [요약 CSV](out/_mesh_qa/summary.csv)에서 대상과 결과를 비교할 수 있습니다. 이 단계에는 LLM 호출이 없습니다.

### 게임용 한빛빌라: 내부 4층과 분리 부품

```powershell
.venv\Scripts\python.exe hanbit_destruction.py
.venv\Scripts\python.exe render_hanbit_pilot.py
```

- `hanbit_intact.glb`: 평상시에 쓰는 외관. 작은 반복 타일 텍스처로 줄눈을 표현합니다. `hanbit_lod.glb`는 더 먼 거리용입니다.
- `hanbit_chunks.glb`: 내부 바닥과 계단실, 두 세대의 내벽·문 개구부가 층마다 있습니다. 벽·바닥·지붕은 분리 가능한 노드이고, 창틀과 실내 소품은 해당 부품을 따라갑니다. 접합면은 부품이 떨어진 뒤에도 안쪽이 닫히도록 유지합니다. 한 부품 안에서만 맞닿은 내부 면을 만들지 않습니다.
- `hanbit_parts.json`: 개별 회전 원점, 로컬 박스·볼록 경사면 충돌 정보, 단순 인접 관계를 기록합니다. 단위는 m, 좌표는 내보낸 GLB의 `+Y` 위 방향입니다. 별도의 엔진 통합이 필요하며 물리·파괴 연출은 GLB에 들어 있지 않습니다. 두 외관을 동시에 그리지 말고, 내부 접근 또는 파괴가 필요할 때 외관을 분리 모델로 교체한 뒤 필요한 부품만 물리 상태로 전환합니다.

### 로우폴리 4×4 도시

```powershell
.venv\Scripts\python.exe city_layout.py             # 전체 16블록 배치 검사
.venv\Scripts\python.exe lowpoly_city.py            # out/lowpoly_city/lowpoly_city.glb
.venv\Scripts\python.exe render_lowpoly_city.py out/lowpoly_city/lowpoly_city.glb
```

기준 블록과 도로 골격만 별도로 확인할 수도 있습니다.

```powershell
.venv\Scripts\python.exe city_layout.py A1
.venv\Scripts\python.exe lowpoly_city.py --pilot     # A1 기준 블록
.venv\Scripts\python.exe lowpoly_city.py --grid      # 도로·보도·16블록 골격
.venv\Scripts\python.exe render_lowpoly_city.py out/lowpoly_city/drafts/lowpoly_city_pilot.glb --views iso
```

`city_layouts/`에는 블록별 건물 배치만 입력합니다. 건물 부품, 층고, 색상, 지붕, 창문은 `lowpoly_city.py`에서 공통 생성하며, `city_layout.py`가 용도·동수·보도 침범·건물 간격을 확인합니다. 16개 블록의 배치가 모두 유효하면 `lowpoly_city.py`를 인수 없이 실행해 통합 GLB를 생성합니다.

### 고밀도 로우폴리 4×4 도시

```powershell
.venv\Scripts\python.exe dense_city_layout.py        # 16블록의 건물·보도·진입로 배치 검사
.venv\Scripts\python.exe dense_city.py               # out/dense_city/dense_city.glb
.venv\Scripts\python.exe render_dense_city.py out/dense_city/dense_city.glb --views iso top detail
```

기존 도시와 동일한 40m 블록과 도로망에 88동을 배치한 별도 변형입니다. `dense_city_layouts/`에서 블록 배치를 바꾸고 `dense_city.py --pilot`으로 기준 블록만 생성할 수 있습니다. Sand3D 부품과 재질을 공유하며 반복 창과 외벽은 건물별 메시로 묶습니다.

### 초고밀도 로우폴리 도심

```powershell
.venv\Scripts\python.exe metropolis_layout.py
.venv\Scripts\python.exe metropolis_city.py
.venv\Scripts\python.exe render_metropolis.py out/metropolis_city/metropolis_city.glb --views iso night top detail
```

64m 블록 16개에 뉴욕·도쿄·서울의 도심 요소를 조합한 가상 도시입니다. `metropolis_layouts/`에 16개 블록의 배치가 있고, `metropolis_buildings.py`에서 건물의 공통 재질과 외벽을 생성합니다. `--pilot`은 기준 블록을 `out/metropolis_city/drafts/`에 내보냅니다.

### 한국식 건물 에셋

```powershell
.venv\Scripts\python.exe korean_buildings.py
.venv\Scripts\python.exe render_korean_buildings.py
```

[전체 미리보기](out/korean_buildings/catalog.png) · [규격과 파일 목록](out/korean_buildings/manifest.json)

`out/korean_buildings/` 아래 `villas/`, `shops/`, `landmarks/`에 개별 GLB와 미리보기가 있습니다. 가상의 건물을 미터 단위로 제작했고, 원점은 지면에 있습니다. 한글 간판은 메시로 저장되어 GLB를 열 때 글꼴이나 텍스처가 필요하지 않습니다. 재생성 시 기본 한글 글꼴을 찾지 못하면 `--font`에 글꼴 파일을 지정할 수 있습니다.

**단층 건물·가상 랜드마크 확장팩** ([전체 미리보기](out/korean_buildings/expansion/catalog.png))

```powershell
.venv\Scripts\python.exe korean_buildings_expansion.py
.venv\Scripts\python.exe render_korean_buildings.py --folder out/korean_buildings/expansion
```

확장팩에는 가상의 한옥·단독주택·분식집·이발소·꽃집과 중앙역·대관람차·교량·종합운동장이 들어 있습니다. 실존 랜드마크의 복제품이나 정치·종교 시설을 넣지 않았습니다. 교량은 양 끝 도로 접속부의 높이가 약 6.30m이며, 물과 접근 도로는 포함하지 않습니다.

### 해외 도시 랜드마크

```powershell
.venv\Scripts\python.exe world_landmarks.py
.venv\Scripts\python.exe render_korean_buildings.py --folder out/world_landmarks
```

[전체 미리보기](out/world_landmarks/catalog.png) · [규격과 파일 목록](out/world_landmarks/manifest.json)

미국의 아르데코 극장부터 싱가포르의 공중정원까지, 실존 건물이나 국기·정치·종교 상징을 사용하지 않은 가상 에셋입니다. 국가별 폴더에는 미터 단위 개별 GLB와 미리보기가 있고, 간판은 모델에 포함되어 있습니다.

### 로우폴리 도시 차량 39종 (한국·일본·미국·스페인)

```powershell
.venv\Scripts\python.exe vehicle_kit.py                       # 39종 GLB + manifest (기본 audit)
.venv\Scripts\python.exe vehicle_kit.py --country kr jp       # 국가별 생성
.venv\Scripts\python.exe vehicle_kit.py --asset kr_ray kr_taxi_sonata
.venv\Scripts\python.exe render_vehicle_kit.py                # 개별 프리뷰 + 카탈로그 + 라인업
.venv\Scripts\python.exe render_vehicle_kit.py --catalog-only # 프리뷰 재생성 없이 카탈로그만
```

[전체 카탈로그](out/vehicles/catalog.png) · [한국](out/vehicles/catalog_kr.png) · [일본](out/vehicles/catalog_jp.png) · [미국](out/vehicles/catalog_us.png) · [스페인](out/vehicles/catalog_es.png) · [규격과 판매 근거](out/vehicles/manifest.json)

차종은 **2024년 신차 판매**를 기준으로 골랐습니다. `manifest.json`의 `market` 항목에 국가별 브랜드 점유율(상위 6~7개), 차종별 판매 순위, 택시·버스·트럭의 실제 운용 차종이 함께 들어 있습니다.

| 국가 | 브랜드 점유율(2024) | 반영한 모델 |
|---|---|---|
| 한국 | Hyundai 35.4 %, Kia 33.3 %, Genesis 8.2 % | 경차 레이·모닝·캐스퍼 / 세단 그랜저·K5·쏘나타·G80 / 쏘나타 택시 / 포터 II / 시내버스 |
| 일본 | Toyota 30.7 %, Suzuki 16.3 %, Honda 15.1 %, Nissan 10.8 %, Daihatsu 8.3 % | 경차 N-BOX·스페이시아·탄토 / 세단 카롤라·프리우스·크라운 / JPN Taxi / 엘프·캐리(경트럭) / 에르가 |
| 미국 | Toyota 12.5 %, Ford 12.3 %, Chevrolet 10.9 %, Honda 8.1 %, Nissan 5.4 % | 소형 Versa·Civic·Corolla / 세단 Camry·Accord·Altima / Sienna 택시 / F-150·NPR 박스트럭 / Xcelsior |
| 스페인 | Toyota 9.4 %, Volkswagen 6.6 %, SEAT 6.4 %, Hyundai 6.4 %, Renault 6.3 %, Kia 5.9 %, Dacia 5.6 % | 소형 Sandero·Ibiza·500 / 세단 Corolla·León·Octavia / 프리우스+ 마드리드 택시 / 데일리 / 시타로 |

- 요청한 다섯 종류를 모두 넣었고, **경차(소형차)와 세단은 국가별 3종 이상**입니다. 미국은 경차 등급이 없어 B세그먼트 컴팩트를 그 자리에 배치했습니다.
- 차체는 단면 로프트(loft) 하나로 만들어 **한 대당 700~1,000 삼각형**입니다. 창문·지붕·범퍼 색은 면 단위 재질로 칠하고, 별도 지오메트리는 램프·범퍼·거울·번호판·택시 표시등·버스 행선판 정도만 둡니다.
- 세단은 실제 차종 비율을 따릅니다. 카울(본닛과 앞유리 경계)이 전장의 32%, 루프가 46~68%, 트렁크가 22%이고, 본닛은 거의 수평입니다. 해치백은 카울 35%, 루프 50~86%로 꼬리가 거의 수직입니다.
- 휠 아치는 하부 단면을 축 위치에서 안쪽으로 조여 5개 단면으로 만들었습니다. 아치 안쪽 하단만 어두운 재질로 칠해 타이어가 파인 곳에 들어가 보이고, 삼각형은 한 대당 40개 정도만 늘어납니다.
- 노드는 `Body`, `Trim`, 그리고 바퀴 4개(`Wheel_FL` …)로 분리되어 있어 엔진에서 바퀴만 회전시킬 수 있습니다. 버스는 후륜 복륜이라 6개입니다. 텍스처·본·애니메이션은 없습니다.
- 축은 저작 시 +Z 위·-Y 전방(차 앞이 -Y), GLB에서는 +Y 위·+Z 전방입니다. 원점은 바퀴가 닿는 지면이고, 타이어는 10각 기둥의 아래 모서리가 정확히 `0`에 닿도록 내려 앉혔습니다.
- 겹침 검사는 다른 생성기와 같이 `*.meshqa.json` / `*.overlap.svg`로 남으며, 현재 39종 모두 완전 겹침·중복 삼각형 0건입니다.
- 택시는 국가별 실제 도색을 따랐습니다(서울 은색+블루 밴드, 도쿄 검정 JPN Taxi, 뉴욕 옐로캡 체커, 마드리드 흰색+빨강 사선). 바르셀로나식 검정+노랑은 `es_taxi_madrid`의 `color`와 `taxi_stripe`만 바꿔 만들 수 있습니다.

### 블루아카이브 풍 항공기 (F-16C 전투기 · C-130H 수송기)

```powershell
.venv\Scripts\python.exe ba_aircraft.py                       # 2종 GLB + manifest (기본 audit)
.venv\Scripts\python.exe ba_aircraft.py --asset f16           # 전투기만
.venv\Scripts\python.exe render_ba_aircraft.py --size 1000    # 히어로·평면·전방 뷰 + 카탈로그
.venv\Scripts\python.exe render_ba_aircraft.py --catalog-only # 뷰 재생성 없이 시트만
.venv\Scripts\python.exe render_ba_silhouette.py               # 측면·평면·정면 정사영 실루엣
```

[전체 카탈로그](out/ba_aircraft/catalog.png) · [전투기](out/ba_aircraft/ba_f16.png) · [수송기](out/ba_aircraft/ba_c130.png) · [뷰 시트](out/ba_aircraft/views.png) · [규격 매니페스트](out/ba_aircraft/manifest.json)

- 키보토스 톤은 차량·건물과 같은 `blue_archive_textures.generate_texture_pack`을 그대로 씁니다. 512px 절차적 패널 텍스처 10장을 GLB에 내장하고, UV는 미터 단위 박스 투영(`tile_m`)이라 기체 크기가 달라도 패널 심 간격이 일정합니다.
- 후광 마크(`halo_ring`)와 기체 번호·유닛명(`KIVOTOS`)은 텍스처가 아니라 **기하**입니다. 폰트를 메시로 변환해 좌우 양쪽에 붙였기 때문에 확대해도 뭉개지지 않고, 게임에서 마킹만 따로 끌 수 있습니다.
- F-16C Block 50은 **비행 상태(기어 업)** 로 내보냅니다. 원점은 동체 중심선이고, 8,432삼각형·전장 15.0m·날개폭 9.96m(윙팁 사이드와인더 포함)입니다. 동체 로프트 + 복부 인테이크 + 캐노피 + LERX + 날개/수평미익/수직미익 + 노즐 + 윙팁 AIM-9·드롭탱크로 구성됩니다.
- C-130H는 **주기 상태(기어 다운)** 로 내보냅니다. 원점은 지면이고 바퀴가 정확히 `0`에 닿습니다. 11,874삼각형·전장 29.8m·날개폭 40.4m이고, 어깨날개 4발 나셀·4엽 프롭(노란 팁)·동체 창렬·후방 램프가 들어 있습니다.
- 공통으로 좌/우 날개는 한쪽만 만들어 미러(`merge(mirror_x=True)`)하고, 노드는 `Airframe`·`Wings`·`Stores`·`Markings`(+ 마킹 텍스트 4개)로 나눴습니다. 축은 저작 시 +Z 위·-Y 전방, GLB에서는 +Y 위·+Z 전방입니다.
- 조종석 유리와 창문은 동체 단면을 그대로 1~2% 부풀린 판을 얹어 만들었습니다. 별도 상자로 넣으면 곡면을 뚫고 나오기 때문에, 단면 보간(`section_at`)으로 곡률을 따라가게 했습니다.
- 겹침 검사는 차량과 동일하게 `*.meshqa.json` / `*.overlap.svg`로 남으며, 2종 모두 완전 겹침·중복 삼각형 0건입니다(마킹 판과 동체가 맞닿는 자리는 후면 중첩으로만 집계).
- 실루엣은 공개된 제원과 3면도 비율로 다시 잡았습니다. F-16은 날개 앞전 후퇴각 40°(직선 뒤전), 수평미익 40°, 수직미익 48°, 날개폭 9.14m(윙팁 레일 제외)·기준면적 27.87m²·테이퍼 0.21을 따랐고, 동체 옆면을 따라 앞으로 뻗는 **LERX(leading-edge root extension)** 를 넣어 위에서 본 평면형이 실제 기체와 같아졌습니다. 기수는 살짝 처진 blunt cone, 인테이크 턱은 더 깊게, 노즐은 0.9m로 길게 잡았습니다.
- C-130은 **앞전 후퇴각 0°(직선 앞전) + 뒤전 테이퍼**라는 실제 평면형으로 바꿨습니다. 날개 면적 162m²(기준 1,745ft²)·상반각 2.5°·수평미익 폭 16.05m(52ft 8in)를 맞췄고, 수직미익 뿌리 코드를 8.3m로 늘려 **등쪽 dorsal fillet**이 동체 능선에서 자연스럽게 이어지도록 했습니다(이전에는 미익 앞전이 뚝 끊겼습니다). 날개 두께도 14% t/c로 올려 수송기 날개다운 두께를 냈습니다.
- 참고 자료: F-16 제원은 Wikipedia·Aerospaceweb·F-16.net(Klaus Huenecke 《Modern Combat Aircraft Design》 인용: 날개폭 9.14m, 면적 27.87m², AR 3, 테이퍼 0.21, 앞전 40°, 수평미익 40°, 수직미익 48°), NASA TP-3355의 F-16C 모델 형상표(수직미익 앞전 47.5°)를 봤습니다. C-130 제원은 Wikipedia·FAS(날개폭 132ft 7in, 전장 97ft 9in, 높이 38ft 5in, 수평미익 52ft 8in)·NAVAIR·C-130 조사핸드북(객실 10ft×9ft)을 따랐습니다.
- 비율 검증은 전용 정사영 실루엣 렌더(측면·평면·정면)로 확인했습니다. 눈으로만 보던 이전 버전과 달리, 날개폭/전장/미익 스팬을 실제 치수와 픽셀 단위로 대조했습니다.


### 도쿄풍 건물 에셋

```powershell
.venv\Scripts\python.exe tokyo_buildings.py
.venv\Scripts\python.exe render_tokyo_buildings.py
```

[전체 카탈로그](out/tokyo_buildings/catalog.png) · [주택 내부 절개도](out/tokyo_buildings/housing_cutaways.png) · [파일 목록과 규격](out/tokyo_buildings/manifest.json)

가상의 전망탑·미디어 상가·고가역, 일반 상가 3종, 골목 상가 3종, 단독주택 및 다세대주택 3종입니다. 각 에셋의 외관 `.glb`, 층별 내부·분리 부품 `_interior.glb`, 원거리용 `_lod.glb`는 서로 대체해서 사용하세요. `*.parts.json`에 부품 원점과 박스·볼록 충돌 형상이 미터 단위의 glTF 로컬 좌표로 들어 있습니다. Unity의 Collider·Rigidbody·LODGroup 설정과 파괴 동작은 별도 연결이 필요합니다. 일본어 간판은 GLB에 메시로 들어 있으며, 재생성에 필요한 일본어 글꼴은 `--font`로 지정할 수 있습니다. 일반 배치용 배치 검사는 외관만 대상으로 하며, 개별 생성 시에는 세 가지 버전 모두 겹침 검사를 수행합니다.

### 거인 체급 4개 도시 도심·교외 건물 에셋 (120종)

```powershell
.venv\Scripts\python.exe giantess_buildings.py                      # 4개 도시 120종 GLB + manifest 생성
.venv\Scripts\python.exe giantess_buildings.py --postprocess reuse  # *_reuse.glb 최적화 사본 생성
.venv\Scripts\python.exe render_giantess_buildings.py               # 개별 프리뷰 120장 + 도시/티어/통합 카탈로그
```

- [전체 120종 통합 카탈로그](out/giantess_buildings/catalog.png) · [교외 필지형 (24종)](out/giantess_buildings/catalog_suburb.png) · [교외 본체형 (24종)](out/giantess_buildings/catalog_suburb_compact.png) · [Lv.1 (40m)](out/giantess_buildings/catalog_lv1.png) · [Lv.2 (70~80m)](out/giantess_buildings/catalog_lv2.png) · [Lv.3 (150m)](out/giantess_buildings/catalog_lv3.png) · [통합 매니페스트](out/giantess_buildings/manifest.json)
- 도시별 카탈로그(각 30종 — 교외필지·교외본체·Lv.1·Lv.2·Lv.3 각 6종): [서울](out/giantess_buildings/seoul/catalog.png) · [도쿄](out/giantess_buildings/tokyo/catalog.png) · [뉴욕](out/giantess_buildings/newyork/catalog.png) · [바르셀로나](out/giantess_buildings/barcelona/catalog.png)
- 각 에셋은 `Building_Envelope`, `Rooftop_Layer`, `Street_And_Facade_Props`, `Signboards_And_Lettering` 및 도시별 옥상·가로·마당 시그니처 구조물 노드가 분리된 미터 단위 무텍스처 GLB입니다.

### 기본 예제

```powershell
# 3D 프로그램 실행 예시
.venv\Scripts\python.exe demo.py

# 데이터셋 훑어보기
.venv\Scripts\python.exe inspect_dataset.py sand3d-cad
```

sand3d 프로그램 규칙: 구조(목차 함수)를 먼저 쓰고, 부품마다 함수 하나.
API 전체는 [sand3d.sandflow.ai/api.html](https://sand3d.sandflow.ai/api.html),
LLM 시스템 프롬프트용 요약은 [docs/api.md](https://github.com/Sandflow-ai/sand3d/blob/main/docs/api.md) (약 3,600토큰).

## 다시 세팅해야 한다면

```powershell
uv venv --python 3.13
uv pip install sand3d "huggingface_hub[cli]"
powershell -File download_datasets.ps1   # 데이터셋 전체 (~수십 GB)
```

## 데이터셋 한눈에

| 데이터셋 | 개수 | 출처 |
|---|---|---|
| sand3d-objaverse | 66,887 | Objaverse |
| sand3d-cad | 24,495 | Zero-To-CAD, CADFS |
| sand3d-articraft | 9,209 | Articraft (관절 있음) |
| sand3d-automate | 3,169 | AutoMate |
| sand3d-simready | 2,334 | NVIDIA SimReady |

각 물체는 `program`(sand3d 프로그램), `entry`(진입 함수명), `usda_path`(OpenUSD 파일),
`render`(렌더), `f_score`(재구성 정확도) 컬럼을 가집니다.
