# 새 워크스페이스(`Desktop\Project`) 컨텍스트 인수인계 문서 (Handoff Context)

> 이 문서는 이전 대화(학습 워크스페이스 `Desktop\Study`)에서 논의한 사용자 배경, 보유 장비, 부트캠프 일정, 포트폴리오 전략을 새 `Project` 워크스페이스 세션에 그대로 이어받기 위한 요약입니다.
>
> **정정 (2026-12-04)**: SO-101은 **미보유**로 확인되었습니다. 그에 따라 3·4절의 전략과 다음 액션은 [`01_MAIN_SO101_CAD_TO_REAL_VLA.md`](01_MAIN_SO101_CAD_TO_REAL_VLA.md)와 [`03_WEEK1_CHECKLIST.md`](03_WEEK1_CHECKLIST.md)의 갱신본(시뮬 IL/VLA 우선, 실물은 입수 후)이 기준입니다. WorkSpace 세션 내용은 [`05_HANDOFF_FROM_WORKSPACE.md`](05_HANDOFF_FROM_WORKSPACE.md)를 보세요.

---

## 1. 사용자 배경 및 선행 완료 역량
- **강점**: 딥러닝 · 컴퓨터 비전(CV) 기초 및 실무 탄탄함.
- **이미 실습·학습 완료한 내용 (`C:\Users\Admin\Desktop\Study` 및 WSL `Ubuntu-22.04`)**:
  1. **로봇 통신 (WSL ROS 2 Humble)**: Topic/Service/Action/Param, DDS/RMW/QoS(RxO), Domain ID, WSL2 NAT & `cyclone_peer.xml`, Intra-Process Zero-Copy, SocketCAN(`vcan0`)/CANopen/CiA 402, `ros2_control` (Mock & C++ CAN 플러그인 `can_system.cpp`).
  2. **Isaac Sim 6.2 + ROS 2 Jazzy (`rmw_zenoh`)**: USD/PhysX/OmniGraph, Replicator SDG + 커스텀 YOLO26n 학습, 핀홀 3D 역투영 & TF2, MoveIt 2(OMPL/Pilz LIN, PCA 파지, 물리 튜닝, 고정+손목 카메라 Coarse-to-Fine), SLAM(`slam_toolbox`), Nav2(`AMCL/Costmap/DWB/BT`), 자율 순찰 & 3D 오브젝트 매핑.
  3. **Physical AI (`~/physicalai_tutorial`)**: MuJoCo, FK/IK, ACT, SmolVLA, LLM 로봇 에이전트 실습 경험.
- **현재 수강 중인 부트캠프**: 동국대 청년취업사관학교 대학+ **피지컬 AI Vision Edge 전문가 부트캠프** (`2026.11.16 ~ 2027.01.26`, 400h)
  - 현재 시점(12월 초): 모듈 03(Vision AI · YOLO 데이터셋) 진행 중
  - 향후 일정: 모듈 04(12.10~16 Schema Adapter/MQTT·Serial) → 모듈 05(12.17~23 ONNX/TensorRT Jetson 배포) → 모듈 06(12.24~31 Robot Vision/Hand-Eye/ROS 2) → 모듈 07~09(01.04~26 시스템 설계 & 96h 팀 프로젝트).

---

## 2. 보유 리소스 및 수령 예정 장비
- **메인 데스크톱**: Ryzen 5600X + 32 GB RAM + **RTX 4070 Ti Super 16 GB** (Isaac Sim, Replicator SDG, VLA 학습·추론 담당)
- **노트북**: MacBook Pro M1 32 GB (관제 대시보드/문서) + RTX 4070 Laptop 8 GB (보조 개발)
- **제작 장비**: **3D 프린터** (현재 보유)
- **실물 로봇**: **SO-101 미보유** (입수 시점 미정, 2026-12-04 확인)
- **카메라 & 엣지 보드**:
  - **현재**: 일반 USB 웹캠 보유 (1~2주차 선행 검증용)
  - **1~2주 내 수령 예정**: **Jetson Orin Nano 8 GB** (JetPack 6 · Ubuntu 22.04 · ROS 2 Humble · TensorRT 10, `NVENC` 없음 주의) + **Depth 카메라**

---

## 3. 확정된 포트폴리오 전략 (목표 직군: 로보틱스 / 피지컬 AI R&D)
1. **메인 프로젝트 (`main_so101_cell/`) — “Phase 1(트랙 C) → Phase 2(트랙 A)” 2단계 통합**:
   - **Phase 1 (12월, 부트캠프 모듈 03~06 직결)**: 3D 프린팅 산업 부품 CAD(STL) → Isaac Replicator SDG(실물 사진 0장) → YOLO-Seg/Pose 학습 → **Orin Nano 8 GB TensorRT(FP32/FP16/INT8) 벤치마크** → Hand-Eye Calibration + Depth 업그레이드 → **실물 SO-101 6D 빈피킹**!
   - **Phase 2 (1월)**: 동일한 SO-101 작업 셀에서 **Closed-Loop VLA (ACT/SmolVLA + Orin Nano 비전 실패 감지·자동 복구)** 구축 후, **고전 CAD-to-Real+IK vs Open-Loop VLA vs Closed-Loop VLA** 30회 반복 정량 비교!
2. **서브 프로젝트 (`sub_factory_twin/`) — 트랙 B**:
   - 4070 Ti Super 16 GB에서 **대형 스마트 공장 이종 멀티 로봇 디지털 트윈** (`Franka MoveIt 2` + `Nova Carter Nav2` + ROS 2 네임스페이스 격리 + 중앙 Fleet Orchestrator & 웹 대시보드).

---

## 4. 바로 이어서 진행할 다음 액션 (Week 1, 12.05~12.13)
- 갱신된 `docs/03_WEEK1_CHECKLIST.md` 기준:
  1. **P1**: 데스크톱 Ubuntu 24.04 듀얼부팅 (22.04에서 변경, 01 문서 5절), Isaac·LeRobot 세팅, LeRobot 공식 sim 예제로 ACT 학습→평가
  2. **P3 시작**: 시험 부품(M2PJ 규격 DISC·WASHER·BLOCK·ROD + 불량판 + 비대칭 1~2종, 3~6 cm) STL 선정·출력, 고정 웹캠 거치대, ChArUco 보드
  3. **모듈 03 연계**: 실물 사진 라벨 데이터셋(학습/테스트 분리), 웹캠 내부 캘리브레이션
- Replicator SDG(`sdg_cad_parts.py`)와 Isaac 규칙 기반 vs ACT 비교(P2)는 2주차부터.
