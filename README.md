# Physical AI & Robotics Engineering Portfolio

> **목표 직군**: 로보틱스 / 피지컬 AI 연구·개발 (Physical AI · Robot Vision · Manipulation)
> **핵심 역량**: NVIDIA Isaac Sim 6.2 · LeRobot 모방학습(ACT) · 실물 SO-101 텔레옵·데이터 수집·정책 학습 · Computer Vision · ROS 2 · Edge AI (Jetson Orin Nano, 수령 전)
> **마지막 갱신**: 2026-12-16 · 상세 현황은 [`PROGRESS.md`](PROGRESS.md), 날짜별 기록은 [`docs/WORK_LOG.md`](docs/WORK_LOG.md)

---

## 1. 핵심 질문

**실물 시연만으로 학습한 정책과, 시뮬 시연을 더해 학습한 정책 중 실물 로봇에서 어느 쪽이 더 잘 집는가?**

- 실물 SO-101 시연 29개로만 학습한 ACT ↔ 실물 30개 + Isaac 시뮬 시연 200개로 학습한 ACT
- 시뮬 셀과 실물 셀은 **같은 로봇(SO-101), 같은 과업(막대 집어 옮기기), 같은 판정 코드(`p2core`)** 로 채점한다.
- 결과물: 시뮬 100회 ↔ 실물 30회 성공률, 실패 유형별 Sim-to-Real 격차표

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
| **P5 실물 SO-101** | 조립 팔 캘리브레이션·텔레옵 → 시연 29개 → ACT 학습 → 실물 30회 평가 | 🟡 학습 완료, 실물 평가 대기 |
| **P5 시뮬 SO-101 셀** | 공식 URDF ↔ 실물 관절 대응 검증 → Isaac 셀 → 실물 시연 재생 → 시뮬 시연 생성 | 🟡 시연 재생 24/29 |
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
- **실물 30회 평가는 아직 하지 않았다.**

![SO-101 첫 집어 옮기기 (왼쪽 고정 카메라, 오른쪽 손목 카메라)](docs/media/gifs/2026-12-09_so101_first_pick_place_front_wrist.gif)

### P5 시뮬 SO-101 셀 ([`sim_so101/`](main_so101_cell/sim_so101/README.md))

| 단계 | 결과 |
|---|---|
| 공식 URDF ↔ LeRobot 관절 대응 | 시연 29개로 검증 |
| Isaac 정기구학 대조 (13자세) | 손끝·카메라 link 위치 최대 0.68 mm, 회전 0.12° |
| 관절 한계 | 공식 URDF의 wrist_flex ±95° 밖에 시연 프레임 76 %가 있었다 → 실물 캘리브레이션 범위로 넓힘 (LOG-020) |
| 셀 배치 | 시연의 쥔 곳·놓은 곳으로 베이스 자세를 맞춤. 막대 방향으로 따로 구한 yaw와 3° 안에서 일치 |
| 실물 시연 궤적 재생 | **24/29 통과** (들림 3 cm 이상, 놓기 직전 위치 2 cm 안) |

남은 문제: 통과한 재생 중 상당수가 막대를 턱 면 사이가 아니라 턱 끝 위에 얹어 들었다. 실물 그리퍼와 접촉하는 방식이 다르다는 뜻이라, 시뮬 시연을 만들기 전에 확인하고 있다(LOG-022).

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
