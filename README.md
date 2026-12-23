# Physical AI & Robotics Engineering Portfolio

> **목표 직군**: 로보틱스 / 피지컬 AI 연구·개발 (Physical AI · Robot Vision · Manipulation)
> **핵심 역량**: NVIDIA Isaac Sim 6.2 · LeRobot 모방학습(ACT) · 실물 SO-101 텔레옵·데이터 수집·정책 학습 · Computer Vision · ROS 2 · Edge AI (Jetson Orin Nano, 수령 전)
> **마지막 갱신**: 2026-12-16 · 상세 현황은 [`PROGRESS.md`](PROGRESS.md), 날짜별 기록은 [`docs/WORK_LOG.md`](docs/WORK_LOG.md)

---

## 1. 핵심 질문

**실물 시연만으로 학습한 정책과, 시뮬 시연을 더해 학습한 정책 중 실물 로봇에서 어느 쪽이 더 잘 집는가?**

- 실물 SO-101 시연 29개로만 학습한 ACT ↔ 실물 29개 + Isaac 시뮬 시연 200개로 학습한 ACT
- 시뮬 셀과 실물 셀은 **같은 로봇(SO-101), 같은 과업(막대 집어 옮기기), 같은 판정 코드(`p2core`)** 로 채점한다.
- 결과물: 실물 어려운 조건 30회 성공률 비교(A vs B), 시뮬 100회 ↔ 실물 30회 격차표

> **결과 (2026-12-22, 실물):** 어려운 조건(막대 30°·60° 회전, 시작 구역 가장자리·바깥) 30회에서 **실물만 8/30 vs 실물+시뮬 17/30** (Fisher 양측 p = 0.035). 시연과 같은 기본 조건에서는 14/14 vs 15/15로 둘 다 성공했다.

```text
 실물 텔레옵 시연 29개 ──┬──────────────────────────► ACT (실물만) ──┐
                       │                                          ├─► 실물 30회 평가 · 비교
 Isaac SO-101 셀 ──► 시뮬 시연 200개 ──► (+ 실물) ──► ACT (실물+시뮬) ─┘
        ▲
        └ 실물 시연 궤적을 재생해 셀·로봇 모델을 검증
```

---

## 2. 진행 현황

| 구분 | 내용 | 상태 |
|---|---|---|
| **P2 시뮬 기준선** (Franka) | Isaac 셀에서 규칙 기반 잡기 vs ACT, 조건 4종 × 100회 | ✅ 평가 완료 · 보고서 갱신 남음 |
| **P5 실물 SO-101** | 조립 팔 캘리브레이션·텔레옵 → 시연 29개 → ACT 학습 → 실물 평가 (기본 + 어려운 조건 30회) | ✅ A vs B 실물 비교 완료 |
| **P5 시뮬 SO-101 셀** | 공식 URDF ↔ 실물 관절 대응 검증 → Isaac 셀 → 실물 시연 재생 → 시뮬 시연 생성 | ✅ 시뮬 시연 200개 · 🟡 시뮬 평가(격차표) |
| P1 환경 | Ubuntu 24.04 듀얼부팅 · Isaac Sim 6.2 · LeRobot 0.7.1 · ACT 공식 예제 재현 | ✅ |
| P3 부품·합성 데이터 | 3D 프린팅 부품 STL 10종 → Replicator 합성 데이터 → YOLO | 🟡 STL 완성, 출력 대기 |
| 엣지 | Orin Nano TensorRT 벤치 · MQTT | ⏸ 장비 수령 전 |
| P4 · Sub | SmolVLA·π0.5 비교 · 공장 멀티 로봇 디지털 트윈 | ⏳ 메인 이후 |

---

## 3. 지금까지의 결과

### P2 시뮬 기준선 — Franka 블록 집기 (각 100회, 고정 시드)

| 조건 | 규칙 기반 | ACT (시연 200개, 80k 스텝) |
|---|---|---|
| 기본 | **100/100** | 50/100 |
| 조명 변화 | 100/100 | 28/100 |
| 방해물 | 97/100 | 10/100 |
| 처음 보는 배치 | 98/100 | 0/100 |

- 기본 조건 ACT 실패 50개는 모두 `GRASP_MISS`이다. 잡기 직전 손목이 블록을 가리는 장면이 확인됐다 ([`TROUBLESHOOTING.md`](docs/TROUBLESHOOTING.md) LOG-009).
- 같은 시드 짝 비교(McNemar): 기본 조건 규칙 기반 vs ACT, p = 1.8e-15
- 원본 기록: [`results/p2/`](results/p2/) (`*.jsonl`, 회당 한 줄)

### P5 실물 SO-101

- 공개 설계로 직접 출력·조립한 리더·팔로워 세트로, LeRobot 공식 절차를 따랐다. 첫 텔레옵은 59.6 Hz로 돌았다.
- 고정 카메라와 손목 카메라로 **막대 집어 옮기기 시연 30개**를 녹화하고, 그중 29개를 학습에 썼다(`so101_bar_v1`, 14,630프레임).
- 데스크톱에서 ACT 80k 스텝을 학습했다. 평가 절차(비상 정지, 판정 기준, 결과표)는 [`real_so101/ROLLOUT.md`](main_so101_cell/real_so101/ROLLOUT.md)에 있다.

#### 실물 평가: 실물만(A) vs 실물 + 시뮬(B)

A = 실물 시연 29개로 학습한 ACT, B = 실물 29개(3배 복제, 학습 샘플의 약 1/3) + 시뮬 시연 200개로 학습한 ACT. 학습 설정(80k 스텝, batch 8, lr 1e-5, chunk 100)은 같다. 같은 날 같은 셀에서 세트마다 A 5회 → B 5회를 번갈아 평가했다.

| 조건 | A: 실물만 | B: 실물 + 시뮬 |
|---|---|---|
| 기본 (시연과 같은 자리·방향) | 14/14 | 15/15 |
| 막대 30° 회전 (시계·반시계 각 5) | 6/10 | **9/10** |
| 막대 60° 회전 (시계·반시계 각 5) | 1/10 | **4/10** |
| 시작 구역 가장자리 40 mm · 바깥 30 mm | 1/10 | **4/10** |
| **어려운 조건 합계** | **8/30 (27 %, 95 % 14~44 %)** | **17/30 (57 %, 95 % 39~73 %)** |

- 어려운 조건 합계 차이: Fisher 정확 검정 양측 **p = 0.035**.
- 실패는 대부분 잡으려다 막대를 밀어낸 경우였다. A는 막대를 옆으로 옮기면 그쪽으로 가지 않고 시연 때 자리로 갔다(시연 궤적을 외운 모습).
- 평가한 사람의 관찰: A는 움직임이 끊기고 부자연스러웠고, B는 전반적으로 자연스럽게 움직였다. 기본 조건 성공 사이클은 A 14.1 s, B 13.8 s.
- 60°는 방향에 따라 갈렸다: 반시계 A 0/5 vs B 4/5, 시계 A 1/5 vs B 0/5.
- 한계:
  - 어려운 조건 평가 동안 시작 자세가 실행마다 조금씩 처졌다(LOG-031, 2시간에 어깨 +28°). 세트별 첫 프레임과 시연 평균 시작 자세의 최대 관절 차이는 A 31·28·33°, B 28·30·35°(30°·60°·가장자리)로 비슷했고, 어깨는 B가 조금 더, 팔꿈치는 A가 조금 더 벗어났다. A·B 모두 비슷하게 영향을 받았고, 어느 쪽에 유리했는지는 알 수 없다. 고친 뒤 B 기본 15회는 시작 자세가 일정했다.
  - 기본 조건은 시작 자세가 다르다: A(12-21)는 접힌 쉬는 자세에서, B(12-22)는 시연 평균 자세에서 시작했다.
  - 바깥 30 mm 자리를 노트북 쪽으로 옮겼는데, 시뮬 시연은 반대쪽(팔 쪽) 바깥까지만 뽑았다. 그 자리(B 3/4)는 시뮬 표본 범위 밖이다.
- 결과표: [`real_so101/eval/`](main_so101_cell/real_so101/eval/) (`2026-12-22_*_hard.csv`, `_base.csv`), 설계와 이유: [`docs/07_SO101_EVAL_REDESIGN.md`](docs/07_SO101_EVAL_REDESIGN.md)

![SO-101 첫 집어 옮기기 (왼쪽 고정 카메라, 오른쪽 손목 카메라)](docs/media/gifs/2026-12-09_so101_first_pick_place_front_wrist.gif)

### P5 시뮬 SO-101 셀 ([`sim_so101/`](main_so101_cell/sim_so101/README.md))

| 단계 | 결과 |
|---|---|
| 공식 URDF ↔ LeRobot 관절 대응 | 시연 29개로 검증 |
| Isaac 정기구학 대조 (13자세) | 손끝·카메라 link 위치 최대 0.68 mm, 회전 0.12° |
| 관절 한계 | 공식 URDF의 wrist_flex ±95° 밖에 시연 프레임 76 %가 있었다 → 실물 캘리브레이션 범위로 넓힘 (LOG-020) |
| 셀 배치 | 시연의 쥔 곳·놓은 곳으로 베이스 자세를 맞춤. 막대 방향으로 따로 구한 yaw와 3° 안에서 일치 |
| 실물 시연 궤적 재생 | **24/29 통과** (들림 3 cm 이상, 놓기 직전 위치 2 cm 안) |

| 규칙 시연 생성기 | 막대 각도 ±65°·가장자리·바깥까지, 팔 색·조명·카메라 무작위. 계획 통과 215개 중 물리 성공 **200개** (93 %) |

남은 차이: 쥔 동안 그리퍼 값이 시뮬 5~6 % vs 실물 17 %(LOG-022), 실물 손목 카메라 화각은 화면 비교로만 맞췄다.

### P1 환경 검증

- ACT 공식 예제(ALOHA Transfer Cube)를 직접 학습했다: 내 ACT 68 % (34/50), 사전학습 모델 70 % (35/50), 공식 보고 83.0 % (500회)

---

## 4. 엔지니어링 기록

문제를 만나면 **증상 → 가설·검증 → 원인 → 조치 → 결과(숫자)** 순서로 [`docs/TROUBLESHOOTING.md`](docs/TROUBLESHOOTING.md)에 남긴다(LOG-001~023). 예:

- Isaac URDF 변환기가 `collision_type`을 무시하고 볼록 껍질로 만들어 그리퍼 턱 사이가 막혀 있었다 → `collision_from_visuals=True`로 해결 (LOG-021)
- 실물 팔로워는 리더보다 5~6°(p95) 늦게 따라간다 → 시연 재생은 팔로워 실측 궤적을 쓴다 (LOG-022)
- 손목 카메라 대비를 28·32·36·40으로 바꿔 흰 테이블 포화율을 재서 32를 골랐다 (LOG-015)

---

## 5. 디렉토리 구조

```text
Project/
├── README.md · PROGRESS.md · ENV_LOCK.md      # 개요 · 진행 현황판 · 장비별 실제 환경
├── AGENTS.md · CLAUDE.md · GEMINI.md          # AI 에이전트 공통 작업·안전 규칙
├── docs/
│   ├── 01_MAIN_SO101_CAD_TO_REAL_VLA.md       # 메인 설계서 · 결정 기록
│   ├── 06_P2_EXPERIMENT_DESIGN.md             # P2 실험 설계 (판정·시드·조건·지표)
│   ├── TROUBLESHOOTING.md · WORK_LOG.md       # 문제 해결 기록 · 작업 일지
│   ├── procedures/                            # 듀얼부팅·원격 접속·LeRobot 설치 절차서
│   └── media/                                 # 포트폴리오용 사진·움짤
├── results/p2/                                # P2 평가 원본 기록 (jsonl)
├── main_so101_cell/
│   ├── sim_p2/                                # P2 Franka 셀: p2core(시드·판정·지표), Isaac 장면·평가, LeRobot 변환
│   ├── real_so101/                            # 실물 SO-101: 캘리브레이션, 셀 배치 실측, 점검·카메라 맞춤·집계 도구, 평가 절차
│   ├── sim_so101/                             # 시뮬 SO-101 셀: 기구학·셀 좌표, URDF 사본, Isaac 불러오기·시연 재생
│   ├── cell_esp32/                            # ESP32 센서(도착 감지·거리) 읽기 전용 스케치 + MQTT 스키마
│   ├── cad_parts/                             # 3D 프린팅 부품 STL 생성 (파라메트릭)
│   └── ros2_ws/                               # ROS 2 패키지 (예정)
└── sub_factory_twin/                          # 서브: 공장 멀티 로봇 디지털 트윈 (메인 이후)
```

테스트(하드웨어 없이): `.venv/Scripts/python -m pytest main_so101_cell -q`

---

## 6. 장비

| 장비 | 역할 | 상태 |
|---|---|---|
| 데스크톱 Ryzen 5600X · RTX 4070 Ti Super 16 GB | Isaac Sim, 학습 (Ubuntu 24.04 듀얼부팅, SSH 원격) | ✅ |
| 노트북 RTX 4070 Laptop 8 GB | 실물 SO-101 연결·텔레옵·정책 실행, 개발 | ✅ |
| SO-101 리더·팔로워 (Feetech STS3215, Waveshare 보드) | 실물 매니퓰레이터 · 손목 카메라 | ✅ 12.08 확보 |
| 3D 프린터 · USB 웹캠 | 부품·지그 출력, 고정 카메라 | ✅ |
| NodeMCU-ESP32 · E18-D80NK · VL53L0X · 서보 | 실물 셀 주변 장치 | ✅ |
| Jetson Orin Nano 8 GB · Orbbec Astra S | 엣지 추론 · 깊이 카메라 | 📦 수령 전 |

---

## 7. 문서 바로가기

- 메인 설계서: [`docs/01_MAIN_SO101_CAD_TO_REAL_VLA.md`](docs/01_MAIN_SO101_CAD_TO_REAL_VLA.md) · P2 실험 설계: [`docs/06_P2_EXPERIMENT_DESIGN.md`](docs/06_P2_EXPERIMENT_DESIGN.md)
- 실물 셀: [`CELL_LAYOUT.md`](main_so101_cell/real_so101/CELL_LAYOUT.md) · [`ROLLOUT.md`](main_so101_cell/real_so101/ROLLOUT.md) · [`real_so101/README.md`](main_so101_cell/real_so101/README.md)
- 시뮬 SO-101 셀: [`sim_so101/README.md`](main_so101_cell/sim_so101/README.md)
- 서브 프로젝트 설계서: [`docs/02_SUB_FACTORY_DIGITAL_TWIN.md`](docs/02_SUB_FACTORY_DIGITAL_TWIN.md)
- 진행 현황판: [`PROGRESS.md`](PROGRESS.md) · 작업 일지: [`docs/WORK_LOG.md`](docs/WORK_LOG.md) · 엔지니어링 로그 양식: [`docs/04_ENGINEERING_LOG_TEMPLATE.md`](docs/04_ENGINEERING_LOG_TEMPLATE.md)
