# cad_parts — 3D 프린팅 시험 부품 (P3)

M2PJ(모듈 02 컨베이어 검사) 규격과 같은 부품을 코드로 정의하고 STL로 만든다. 같은 STL을 나중에 Isaac Sim SDG(합성 데이터)에도 쓴다.

## 부품 목록과 출력 권장 개수

모든 부품 두께 8 mm (마커만 2 mm). 단위 mm.

| 파일 (`stl/`) | 설명 | 크기 X×Y | 권장 개수 |
|---|---|---|---|
| `disc.stl` | 정상 DISC Ø25 | 25×25 | 3 |
| `washer.stl` | 정상 WASHER Ø30, 구멍 Ø12 | 30×30 | 3 |
| `block.stl` | 정상 BLOCK | 20×20 | 3 |
| `rod.stl` | 정상 ROD | 40×10 | 3 |
| `disc_broken.stl` | 불량 — 가장자리 V홈 (BROKEN) | 24.5×25 | 1 |
| `block_broken.stl` | 불량 — 변 가운데 V홈 (BROKEN) | 20×20 | 1 |
| `washer_no_hole.stl` | 불량 — 구멍 없음 (NO_HOLE) | 30×30 | 1 |
| `rod_oversize.stl` | 불량 — 길이 50 (OVERSIZE) | 50×10 | 1 |
| `l_bracket.stl` | 비대칭 L 브래킷, 긴 팔 끝 구멍 Ø6 (자세 추정용) | 40×28 | 2 |
| `marker_d20.stl` | M2PJ px/mm 기준 마커 Ø20 | 20×20×2 | 1 (부품과 **다른 색**) |

**왜 이렇게 정했나**
- 크기는 M2PJ와 같다 → 실물을 찍으면 M2PJ 판정 기준값(장단비 2.5, WASHER 27.5 mm, solidity 0.96, ROD 42 mm)을 그대로 쓸 수 있다 (팀 과제 재사용).
- 두께 8 mm: M2PJ는 위에서 본 2D 규격이라 두께가 없다. Depth 카메라(Astra S)에서 바닥과 구분되고, 나중에 그리퍼로 잡을 높이를 주려고 정했다.
- BLOCK 불량은 모서리를 자르지 않고 **변 가운데에 오목한 홈**을 냈다. 모서리를 자르면 모양이 여전히 볼록해서 solidity가 1에 가깝고, M2PJ가 BROKEN으로 못 잡는다.
- L 브래킷은 두 팔 길이가 다르고 한쪽 끝에만 구멍이 있어, 돌리거나 뒤집은 모습이 서로 겹치지 않는다(테스트로 확인) → 방향(Orientation) 추정 검증용.

## 출력 설정 (권장)

- 재료: **무광 PLA** (빛 반사가 적어 검출·깊이 측정에 유리). 부품은 한 가지 색, 마커는 대비되는 다른 색.
- 출력판에 바닥면(z = 0)이 닿게 그대로 놓는다. 서포트 불필요.
- 레이어 0.2 mm, 채움 15~20 % 정도면 충분하다 (시험용).
- 출력 후 캘리퍼스로 지름·변 길이를 재서 오차를 기록한다 → 실물 치수 오차가 판정·SDG에 주는 영향을 나중에 설명할 근거가 된다.

## 다시 만들기 · 테스트

```bash
# 저장소 루트에서 (가상환경: requirements.txt)
.venv/Scripts/python main_so101_cell/cad_parts/build_stl.py      # Windows
.venv/Scripts/python -m pytest main_so101_cell/cad_parts/tests -q
```
- 치수를 바꾸려면 `parts.py` 맨 위 상수를 고치고 다시 실행한다.
- `build_stl.py`는 각 부품의 크기·부피·watertight(구멍 없는 닫힌 메시) 여부를 출력한다.

## Isaac Sim에서 쓸 때

- STL 단위는 **mm**다. Isaac Sim(USD)은 기본 단위가 m라서 가져올 때 **0.001배**로 맞춘다.
