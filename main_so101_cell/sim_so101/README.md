# sim_so101 — Isaac SO-101 셀 (실물 셀과 같은 로봇·같은 판정)

실물 시연 30개 + 시뮬 시연 200개 비교(A안)의 시뮬 쪽. Franka 셀(`sim_p2`)의 `p2core`(에피소드·판정·기록)를 그대로 쓰고, 로봇만 공식 SO-101 URDF로 바꾼다.

| 파일 | 내용 |
|---|---|
| `so101core/kinematics.py` | URDF 정기구학, LeRobot deg ↔ URDF rad 변환, 평면 강체 맞춤 (numpy만) |
| `so101core/tests/` | 루트 `.venv`에서 `pytest`. 실물 시연 29개의 쥔 순간·놓기 직전 상태(`data/`)로 대응을 검사 |
| `tools/extract_grasp_events.py` | 위 테스트 자료를 데이터셋에서 다시 뽑는다 (conda `lerobot`) |
| `tools/make_wide_urdf.py` | 관절 한계를 실물 캘리브레이션 범위로 넓힌 URDF 사본 (LOG-020) |
| `assets/so101/` | 공식 URDF 원본과 라이선스 (`SOURCE.md`) |
| `so101core/cell.py` | 책상(CELL_LAYOUT) ↔ 시뮬 월드 변환, 시연으로 베이스 자세 맞춤, 막대 방향·쥔 중심·시작 자리 |
| `isaac/asset.py` | URDF → USD 변환(콜라이더 분해, LOG-021)·불러오기 |
| `isaac/replay_demo.py` | 셀을 만들고 실물 시연 궤적을 재생 (`--snap` 사진, `--probe` 정지 시험). 진행 중 (LOG-022) |
| `tools/export_trajectories.py` | 시연 궤적 npz (Isaac 환경에 pyarrow가 없어서) |
| `isaac/import_check.py` | 데스크톱 Isaac 6.2: URDF → USD 변환, 13자세에서 Isaac과 정기구학 대조 (12.10 카메라 판 PASS: 손끝·카메라 0.68 mm, 0.12°, 추종 2.2°) |

## 실물 → URDF 관절 대응 (12.10 확인)

`q_urdf[rad] = radians(SIGN × (deg − c))`, `c = (2047 − (range_min + range_max)/2) × 360/4095` (실물 캘리브레이션 파일).
LeRobot DEGREES의 0°는 잰 범위의 가운데이고, URDF 0은 캘리브레이션 자세(원시 2047)이기 때문이다.

| 관절 | c (deg) | SIGN |
|---|---|---|
| shoulder_pan | −4.09 | +1 |
| shoulder_lift | 1.41 | +1 |
| elbow_flex | 10.46 | +1 |
| wrist_flex | −1.14 | +1 |
| wrist_roll | −0.04 | +1 (미검증: 막대를 쥐는 높이에 영향 없음) |

- 부호를 정한 방법: lift·elbow·flex 8가지 조합 중 쥔 순간 손끝 높이가 일정한 것은 (+,+,+) 하나뿐이었다(표준편차 5.1 mm, 다른 조합 15~76 mm). pan은 높이로 갈리지 않아, 베이스→시작 구역→놓는 곳 삼각형의 돌림 방향이 책상 좌표와 같은 +1로 정했다.
- 그 부호로 구한 베이스 자리(시작·놓는 곳 중심 두 점 맞춤): pan 축이 책상 좌표 (143, 98) mm로 격자판 모서리 실측 (126, 88)±8에서 약 20 mm. base 방향(yaw) 97.8°.
- 남은 차이: 쥔 곳 → 놓은 곳 평균 거리 203 mm, 두 구역 중심 거리 260 mm. 막대를 구역 중심에서 집고 놓지 않았을 수 있고(시작 구역은 205 mm로 넓다), URDF 길이와 실물 차이일 수도 있다. 미확인.
- 그리퍼: RANGE_0_100을 원시값으로 되돌려 deg로 바꾼다. 0 %가 URDF에서 닫힌 턱인지, 방향이 맞는지는 Isaac에서 메시로 확인해야 한다(미검증).

## Isaac으로 불러오기 (데스크톱)

```bash
cd ~/isaac_runs && ~/miniforge3/envs/isaacsim/bin/python ~/Project/main_so101_cell/sim_so101/isaac/import_check.py --headless
```

- 변환 결과는 `~/isaac_runs/so101_usd/so101_new_calib/so101_new_calib.usda`. 불러올 때 `variants=[("Physics", "physx")]`를 줘야 관절이 생긴다(LOG-019).
- 기본 URDF는 손목 카메라 공식 마운트 판(실물과 같음, 12.10 확인)의 한계를 넓힌 `~/isaac_runs/so101_urdf/so101_new_calib_camera_wide.urdf`(없으면 만든다). 공식 한계 wrist_flex ±95°로는 시연 프레임 76 %가 잘린다(LOG-020).
- 관절 이름·순서는 LeRobot과 같다: `shoulder_pan, shoulder_lift, elbow_flex, wrist_flex, wrist_roll, gripper`.
