# PROGRESS — 프로젝트 진행 현황판

> 한눈에 보는 현황판이다. 시간순 작업 기록은 [`docs/WORK_LOG.md`](docs/WORK_LOG.md), 상세 계획은 [`docs/01_MAIN_SO101_CAD_TO_REAL_VLA.md`](docs/01_MAIN_SO101_CAD_TO_REAL_VLA.md) 2절.
> **갱신 규칙**: 마일스톤이나 체크 항목의 상태가 바뀌면 그 커밋에서 이 파일도 같이 고친다(`AGENTS.md` 1절).
> 상태 표시: ✅ 완료 · 🟡 진행 중 · ⏳ 대기 · ⏸ 보류(조건 충족 전) · ❌ 막힘 · ❎ 하지 않기로 함

**마지막 갱신:** 2026-12-23 · **지금 단계:** **메인 프로젝트 종료** — P1·P2·P5 완료. 결론은 [`README.md`](README.md) 1절. 아래 ❎는 하지 않기로 한 것(12.23 사용자 결정)

---

## 1. 마일스톤 (우선순위 P2 > P5 > P1 > P3 > P4)

| ID | 마일스톤 | 기간 | 상태 | 완료 기준 | 진척 |
|---|---|---|---|---|---|
| P0 | 프로젝트 기반 (문서·규칙·Git·GitHub) | 12.04 | ✅ | AGENTS/CLAUDE/WORK_LOG, GitHub 저장소 push(12.23 확인: 공개) | 100% |
| P1 | 데스크톱 Ubuntu 24.04 듀얼부팅 + Isaac·LeRobot + ACT 예제 | 12.05~12.13 | ✅ | LeRobot 공식 sim 예제로 ACT 학습→평가가 한 번에 돈다 | Ubuntu 설치·드라이버(620) 확인 완료, 원격 접속 맥북 기준 완료(노트북 12.07) |
| P2 | **Isaac 셀: 규칙 기반 vs ACT 100회 비교 (핵심)** | 12.14~12.27 | ✅ | "규칙 기반 X% vs ACT Y%" + 실패 분석 | 1단계 장면 · 2단계 규칙 100/100 · 3단계 시연 200개(40,598프레임) 완료(12.08) · 4단계 ACT 50/100 (12.09) · 5단계 조명 28·방해물 10·미지 배치 0 → [보고서](results/p2/report.md) 완료(12.23) |
| P3 | 3D 프린팅 부품 + SDG → YOLO, 실물 vs 합성 비교 | 12.05~12.27 | ❎ | 부품 세트 + 라벨 데이터셋 + 비교표 | STL 10종 완성. 합성 데이터는 다른 프로젝트에서 (12.23) |
| Edge | Orin Nano TensorRT FP32/FP16/INT8 벤치 + Schema/MQTT | 12.17~12.27 | ❎ | 벤치 표 채움, MQTT로 판정 전송 | Orin 미수령 |
| P4 | SmolVLA(데스크톱) · π0.5 LoRA(Colab) | 12.28~01.10 | ❎ | ACT / SmolVLA / π0.5 성공률 비교표 | 하지 않음. SmolVLA는 다른 프로젝트에서 (12.23) |
| Team | 부트캠프 팀 프로젝트 (엣지 비전 + Isaac 트윈) — 개인 포트폴리오와 별도 | 01.11~01.25 | ⏳ | 팀 시연 | 0% |
| P5 | 실물 SO-101: 설치·캘리브레이션·텔레옵 → 실물 셀(ESP32 게이트·센서) → 시연 30개(29개 사용) → 실물 ACT 30회 → 시뮬 SO-101 셀 → 실물 30 vs 실물 30 + 시뮬 200 | 12.08~12.23 | ✅ | 시뮬 100회 ↔ 실물 30회 격차표 + 시뮬 데이터 효과 | SO-101 확보(12.08) → 노트북 LeRobot 설치·캘리브레이션 두 팔·**첫 텔레옵 성공(59.6 Hz)** 12.08 → 카메라 2대(노트북 고정·손목)·시작 전 점검 도구·**본 시연 30개 녹화(29개 사용, `so101_bar_v1`)** 12.09 → 데스크톱에 6번 뺀 사본 `so101_bar_v1_29ep`(14,630프레임) 12.09 → 실물 ACT 시험 학습 → 80k 본 학습 완료(12.10 확인) → 셀 사진 실측(`CELL_LAYOUT.md`)·노트북 카메라 맞춤 도구·평가 절차(`ROLLOUT.md`) 12.10 → **시뮬 SO-101 셀 시작**(`sim_so101/`): 공식 URDF ↔ 실물 관절 대응 시연 29개로 검증, Isaac 불러오기·정기구학 대조 PASS, 관절 한계를 실물 범위로 넓힘 12.10 → 셀 배치·시연 재생 **24/29 통과**(쥐는 방식은 턱 끝 얹힘이 많아 확인 중) 12.10 → 정면 카메라를 기준 사진으로 맞춤, **규칙 시연 생성기 끝까지 1개 통과**(계획→Isaac 기록→LeRobot 변환→실물과 합치기→학습 로더) 12.21 → **실물만 ACT 평가 14/14 성공**(평균 14.1 s, 시연과 같은 조건이라 천장 → 비교는 어려운 조건 세트로) 12.21 → 넓힌 시뮬 생성기(각도 ±65°·가장자리·바깥, 외형 무작위) **시뮬 200개 생성(물리 성공 93 %)**, 실물 ×3 + 시뮬 200 합쳐 **B 학습 80k 완료**·노트북으로 12.22 → **실물 비교: 어려운 조건 A 8/30 vs B 17/30 (p = 0.035), 기본 14/14 vs 15/15** 12.22 → **시뮬 평가 100회씩·격차표**: A 0/100, B 51/100(어려운 조건 44/90) 12.23. 실물 셀 주변 장치(ESP32 게이트·센서) 연결은 하지 않음 |
| Sub | 공장 멀티 로봇 디지털 트윈 | 메인 완료 후 | ⏸ | 02 문서 기준 | 0% |

## 2. 이번 주 (1주차) — [`docs/03_WEEK1_CHECKLIST.md`](docs/03_WEEK1_CHECKLIST.md)

| 항목 | 상태 | 메모 |
|---|---|---|
| 0. 기본 세팅 (CLAUDE.md, ENV_LOCK, .gitattributes, git) | ✅ | GitHub `Kimsoohyeun/so101-sim2real-act` |
| 1. P1 듀얼부팅 절차서 | ✅ | [`docs/procedures/P1_DUALBOOT_UBUNTU2404.md`](docs/procedures/P1_DUALBOOT_UBUNTU2404.md) |
| 1. P1 듀얼부팅 실행 (사용자) | ✅ | 점검 완료: UEFI·Secure Boot 꺼짐·BitLocker 꺼짐·디스크 1개 → B안, 빈 D:(234 GB)를 Ubuntu에 사용 → 설치 완료, GRUB 정상, 드라이버 620.73.04·`nvidia-smi` 정상 , Windows 부팅·시계 틀어짐 해결 확인(사용자, 12.07) |
| 1. P1 원격 접속 절차서 | ✅ | [`docs/procedures/P1_REMOTE_ACCESS.md`](docs/procedures/P1_REMOTE_ACCESS.md) |
| 1. P1 원격 접속 세팅 (사용자) | ✅ | 맥북 기준 1~5단계·재부팅 후 접속 완료, 노트북 키 데스크톱에서 직접 등록(12.07) |
| 1. P1 LeRobot·ACT 절차서 | ✅ | [`docs/procedures/P1_LEROBOT_ACT.md`](docs/procedures/P1_LEROBOT_ACT.md) — 새 CLI 인자는 `--help`로 확인 필요 |
| 1. P1 LeRobot 설치 (데스크톱) | ✅ | 12.07 — LeRobot 0.7.1, conda `lerobot`, PyTorch 2.15 CUDA 정상, 사전학습 ACT 연기 시험 7/10 |
| 1. P1 Isaac Sim 6.2 설치 | ✅ | 12.07 pip 설치(conda `isaacsim`), 호환성 검사 통과(빨강 없음), 첫 GUI 실행 확인 |
| 1. P1 ACT 공식 예제 학습→평가 | ✅ | 12.08 내 ACT 80k 68% vs 사전학습 70% (각 50회, McNemar p=1.0), 1h28m, VRAM ~3.5 GB · 1주차 완료 기준 · ALOHA Transfer Cube, 기준선 83.0%(공식 500회) |
| 2. P3 부품 STL 설계 | ✅ | [`main_so101_cell/cad_parts/`](main_so101_cell/cad_parts/README.md) — M2PJ 정상 4 + 불량 4 + L 브래킷 + 마커, 두께 8 mm, 테스트 25개 통과 |
| 2. P2 실험 설계 문서 | ✅ | [`docs/06_P2_EXPERIMENT_DESIGN.md`](docs/06_P2_EXPERIMENT_DESIGN.md) — 과업·성공/실패 판정·시드·조건 4종·지표·기록 형식·단계별 완료 기준. 시뮬 로봇 Franka 확정(12.07) |
| 2. P2 p2core (시드·판정·기록·지표) | ✅ | [`main_so101_cell/sim_p2/p2core/`](main_so101_cell/sim_p2/p2core/) — Isaac 없이 테스트 44개 통과 (06 문서 9절 0단계) |
| 2. P2 1단계 Isaac 장면 (Franka·block·트레이·탑뷰·조명) | ✅ | [`main_so101_cell/sim_p2/isaac/`](main_so101_cell/sim_p2/isaac/) — 시드 재현 확인(같은 시드 0.4 mm), 헤드리스 장면 준비 10 s |
| 2. P2 2단계 규칙 기반 ①-a + 기본 100회 평가 + 재현성 | ✅ | `rule_oracle` 기본 **100/100** (95% 구간 96%~100%, 평균 6.6 s, [`rule_oracle_base.jsonl`](results/p2/rule_oracle_base.jsonl)), 재현성 10/10 일치([`_repro_summary.json`](results/p2/rule_oracle_base_repro_summary.json)) |
| 2. P2 3단계 시연 200개 수집 → LeRobot 형식 | ✅ | 200에피소드 · 40,598프레임(30 fps, 132 MB, `~/lerobot_datasets/p2_franka_block_200`), `LeRobotDataset` 로드 검증 완료 |
| 2. P3 부품 출력 (사용자) | ⏳ | README의 권장 개수·설정대로, 출력 후 캘리퍼스 측정 |
| 2. P3 웹캠 거치대 · ChArUco 보드 | ⏳ | |
| 2. 실물 팔 전제 변경 반영 (A안) · 첫날 점검 절차서 | ✅ | 개인 제작 팔(URDF 없음) — AGENTS 2절·01 결정 기록·06 결정 1 갱신, [`P5_CUSTOM_ARM_FIRST_DAY.md`](docs/procedures/P5_CUSTOM_ARM_FIRST_DAY.md) |
| 3. 모듈 03 실물 사진 데이터셋 · 웹캠 캘리브레이션 | ⏳ | |

## 3. 장비

| 장비 | 상태 |
|---|---|
| 데스크톱 4070 Ti Super 16 GB | ✅ 보유 · Ubuntu 24.04.5 듀얼부팅 완료 (드라이버 620) |
| 노트북 4070 Laptop 8 GB | ✅ 보유 · WSL Ubuntu 22.04 + Humble |
| 3D 프린터 · USB 웹캠 | ✅ 보유 |
| Jetson Orin Nano 8 GB | 📦 1~2주 내 수령 예정 |
| Depth 카메라: **Orbbec Astra S** (0.4~2 m, 640×480, USB 2.0) | 📦 약 2주 뒤(~12.18) 수령 예정 · 드라이버 지원 미확인 |
| 아두이노 부품: 우노 R3 호환, NodeMCU-ESP32, E18-D80NK, VL53L0X V2, SG90×3, MG90S×1, 빵판·LED | ✅ 수령 (12.07) · 서보 외부 5V 전원 필요 여부 확인 |
| SO-101 리더·팔로워 세트 (개인 출력·조립, Waveshare 보드 2, 어댑터 2, 클램프, USB 카메라) | ✅ 확보 (12.08) · 교육장 · 첫 가동 전 — 어댑터 바꿔 꽂지 않기 |

## 4. 결정 대기 · 막힌 것

| 항목 | 상태 |
|---|---|
| SO-101 텔레옵: Waveshare 보드 `5B3D042175` 불량(점퍼·캡·커넥터 바꿔도 무응답) | ✅ 12.08 다른 보드(`5B3D046653`)로 교체해 해결 — 두 팔 동시 연결 가능 |
| 개인 포트폴리오와 팀 과제를 나눌지 합칠지 | ✅ 12.07 결정: 나눈다 — 이 저장소는 개인 포트폴리오 |
| Astra S 드라이버 (OrbbecSDK v1 / ros2_astra_camera)가 Jetson Humble·데스크톱 Jazzy에서 동작하는지 | 수령 후 첫 시험 — 안 되면 RGB + 평면 Homography로 진행 |
| 노트북 WSL `~/.bashrc`에 RMW·Domain 적용 | 사용자 적용 대기 |

## 5. 핵심 수치 (채워지는 대로 갱신)

| 지표 | 값 | 출처 |
|---|---|---|
| ACT 공식 예제 성공률 (ALOHA Transfer Cube) | **내 ACT 68% (34/50)** · 사전학습 70% (35/50) · 공식 83.0%(500회) | P1 |
| Isaac 규칙 기반 잡기 성공률 (N=100) | **100/100** (95% CI 96%~100%, 평균 6.6 s, `rule_oracle` 기본) | P2 |
| Isaac ACT 성공률 (N=100) | 기본 50 · 조명 28 · 방해물 10 · 미지 배치 0 (각 100회) | P2 |
| SO-101 실물 어려운 조건 (30회): 실물만 A / 실물+시뮬 B | **8/30 / 17/30** (Fisher p = 0.035) | P5 |
| SO-101 시뮬 (100회): A / B | 0/100 / 51/100 (어려운 조건 0/90 / 44/90) | P5 |
| YOLO mAP50: 실물만 / 합성만 / 합성+실물 | — | P3 |
| Orin TensorRT FP16 지연·FPS | — | Edge |
