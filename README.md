# Physical AI & Robotics Engineering Portfolio

> **목표 직군**: 로보틱스 / 피지컬 AI 연구·개발 (Physical AI · Robot Vision · Manipulation · Autonomous Navigation)  
> **핵심 역량**: Computer Vision / Deep Learning · ROS 2 (Humble/Jazzy) · Edge AI (TensorRT on Jetson Orin Nano) · NVIDIA Isaac Sim 6.2 · MoveIt 2 · Nav2 · 모방학습·VLA (ACT / SmolVLA) · (입수 후) 실물 SO-101

---

## 1. 프로젝트 포트폴리오 한눈에 보기

| 구분 | 프로젝트명 | 핵심 키워드 | 사용 하드웨어 | 상태 |
|---|---|---|---|---|
| **Main (시뮬 · 주 결과)** | **Isaac 작업 셀: 규칙 기반 잡기 vs ACT vs SmolVLA vs Closed-Loop** | Isaac Sim 6.2 · LeRobot **ACT / SmolVLA** · 비전 실패 감지·재시도 · 고정 시드 100회 정량 비교 | 4070 Ti Super 16GB (+ Colab A100, 선택) | 🟡 Week 1: 환경 세팅(P1) |
| **Main (비전·엣지)** | **CAD-to-Real: 3D 프린팅 부품 Sim-to-Real 비전** | Isaac Replicator SDG · YOLO-Seg/Pose · **Orin Nano TensorRT(FP16/INT8)** · Schema Adapter · MQTT | 4070 Ti Super 16GB · Orin Nano 8GB · 3D프린터 · 웹캠 → Depth Cam | 🟡 Week 1: 부품 출력(P3) |
| **Main (실물)** | **실물 SO-101 이전 (텔레옵 → 실물 ACT, 30회 비교)** | LeRobot 텔레옵 · Hand-Eye Calibration · 실물 ACT | SO-101 (미보유) · Orin Nano 8GB | ⏸ SO-101 입수 후 |
| **Sub** | **대형 스마트 공장 이종 멀티 로봇 디지털 트윈** | Isaac Sim 6.2 · **Franka(MoveIt 2) + Nova Carter(Nav2)** · ROS 2 네임스페이스 격리 · Fleet Orchestrator & 웹 대시보드 | 4070 Ti Super 16GB · MacBook Pro M1 32GB | ⏳ 1월 예정 |

---

## 2. 디렉토리 구조

```text
Project/
├── README.md                                  # 전체 포트폴리오 마스터 개요
├── docs/
│   ├── 01_MAIN_SO101_CAD_TO_REAL_VLA.md       # 메인 프로젝트(시뮬 IL/VLA 비교 + CAD-to-Real 비전, 실물은 입수 후) 설계서
│   ├── 02_SUB_FACTORY_DIGITAL_TWIN.md         # 서브 프로젝트(트랙 B: 대형 공장 멀티 로봇 디지털 트윈) 설계서
│   ├── 03_WEEK1_CHECKLIST.md                  # 1주차 통합 체크리스트 (P1 환경 세팅 + P3 부품 출력)
│   ├── 04_ENGINEERING_LOG_TEMPLATE.md         # 정량 벤치마크 & 트러블슈팅 기록 템플릿
│   ├── 05_HANDOFF_FROM_WORKSPACE.md           # WorkSpace 세션 인수인계 (채용 조사, VLA 제약, P1~P5)
│   └── HANDOFF_CONTEXT.md                     # Study 세션 인수인계 (사용자 배경, 장비, 부트캠프 일정)
├── main_so101_cell/                           # [메인] Isaac 시뮬 셀 + Orin Nano 8GB 비전 (실물 SO-101은 입수 후)
│   ├── cad_parts/                             # 3D 프린팅 산업 부품 STL/USD & 카메라 마운트·지그
│   ├── sdg_isaac/                             # Isaac Sim Replicator 합성 데이터 생성 스크립트
│   ├── vision_edge/                           # YOLO 학습, ONNX → TensorRT 변환, Orin Nano 벤치마크
│   ├── ros2_ws/src/                           # ROS 2 패키지 (schema_adapter, hand_eye, so101_pick, verifier)
│   ├── vla_policy/                            # LeRobot ACT / SmolVLA 데이터 수집·학습·추론 (시뮬 우선)
│   └── dashboard/                             # 실시간 모니터링 & 공정 로그 웹 대시보드
└── sub_factory_twin/                          # [서브] 대형 스마트 공장 멀티 로봇 디지털 트윈
    ├── scenes/                                # Isaac Sim 대형 공장 USD & 장면 스크립트
    ├── ros2_ws/src/                           # /arm1, /amr1 네임스페이스 Launch & Fleet Orchestrator
    └── benchmarks/                            # 사이클 타임 · 처리량 · 장애 복구율 측정 스크립트
```

---

## 3. 보유 하드웨어 및 장비 입수 타임라인

| 장비 | 사양 / 역할 | 입수 시점 |
|---|---|---|
| **메인 데스크톱** | Ryzen 5600X · 32 GB RAM · **RTX 4070 Ti Super 16 GB** (Isaac Sim, SDG, VLA 학습·추론) | ✅ 보유 |
| **3D 프린터** | 부품·거치대·지그·캘리브레이션 보드 출력 | ✅ 보유 |
| **로봇팔** | **SO-101** (실물 매니퓰레이터, Feetech STS3215) | ❌ 미보유 (입수 시점 미정, 2026-12-04 확인) |
| **노트북 2대** | MacBook Pro M1 32 GB (관제 대시보드/문서) · RTX 4070 Laptop 8 GB (보조 개발) | ✅ 보유 |
| **초기 카메라** | 일반 USB 웹캠 (1주차 2D/평면 PnP 및 파이프라인 선행 검증) | ✅ 보유 |
| **엣지 AI & 3D 센서** | **Jetson Orin Nano 8 GB** (JetPack 6 · ROS 2 Humble · TensorRT) + **Depth 카메라** | 📦 1~2주 내 수령 예정 |

---

## 4. 문서 바로가기
- 메인 프로젝트 설계서: [`docs/01_MAIN_SO101_CAD_TO_REAL_VLA.md`](docs/01_MAIN_SO101_CAD_TO_REAL_VLA.md)
- 서브 프로젝트 설계서: [`docs/02_SUB_FACTORY_DIGITAL_TWIN.md`](docs/02_SUB_FACTORY_DIGITAL_TWIN.md)
- 1주차 즉시 실행 체크리스트: [`docs/03_WEEK1_CHECKLIST.md`](docs/03_WEEK1_CHECKLIST.md)
- 엔지니어링 로그 & 벤치마크 양식: [`docs/04_ENGINEERING_LOG_TEMPLATE.md`](docs/04_ENGINEERING_LOG_TEMPLATE.md)
- 진행 현황판: [`PROGRESS.md`](PROGRESS.md) · 작업 일지: [`docs/WORK_LOG.md`](docs/WORK_LOG.md)
- 맥북에서 이어서 작업하기: [`docs/procedures/MACBOOK_CONTINUE.md`](docs/procedures/MACBOOK_CONTINUE.md)
- WorkSpace 세션 인수인계 (채용 조사 · 큰 VLA 제약 · P1~P5 계획 · 팀 프로젝트 안): [`docs/05_HANDOFF_FROM_WORKSPACE.md`](docs/05_HANDOFF_FROM_WORKSPACE.md)
