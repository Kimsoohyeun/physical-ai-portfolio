# 1주차 통합 체크리스트 (12.05~12.13) — P1 환경 세팅 + P3 부품 출력 시작

> **목표**: 주말까지 **LeRobot 공식 sim 예제로 ACT 학습→평가가 한 번에 돌고**(P1 완료 기준),
> 3D 프린팅 시험 부품 세트와 웹캠 거치대가 손에 있어서 2주차부터 **P2(Isaac 규칙 기반 vs ACT)**와
> **P3(SDG → YOLO)**를 바로 시작할 수 있게 한다.
>
> **전제**: SO-101 실물은 아직 없다(2026-12-04 확인). Orin Nano·Depth 카메라는 1~2주 내 수령 예정이다.
> 전체 로드맵은 [`01_MAIN_SO101_CAD_TO_REAL_VLA.md`](01_MAIN_SO101_CAD_TO_REAL_VLA.md) 2절, 배경은 [`05_HANDOFF_FROM_WORKSPACE.md`](05_HANDOFF_FROM_WORKSPACE.md) 6절.

---

## 0. 프로젝트 기본 세팅 (Day 1, 30분)
- [ ] 프로젝트 `CLAUDE.md` 작성 (`@~/.claude/guides/robotics.md` 포함, 설치·실행·테스트 명령)
- [ ] `ENV_LOCK.md` 작성: Windows 버전, GPU, WSL2 배포판, (듀얼부팅 후) Ubuntu·드라이버·CUDA·Isaac Sim·LeRobot 버전을 명령으로 조회해 기록
- [ ] `.gitattributes`(LF 고정) + `.gitignore`(`build/`, `install/`, `log/`, 데이터셋, 체크포인트) + `git init`

## 1. P1 — 데스크톱 Ubuntu 24.04 듀얼부팅 & 학습 환경 (Day 1~4) · 우선
- [ ] **듀얼부팅** — 절차서 [`procedures/P1_DUALBOOT_UBUNTU2404.md`](procedures/P1_DUALBOOT_UBUNTU2404.md) (사용자가 직접 실행)
  - 중요 파일 백업, BitLocker 사용 시 복구 키 확보, 디스크 여유 공간 확인
  - Windows에서 파티션 축소 → Ubuntu 24.04 설치 → 부팅 메뉴 확인
  - 24.04로 정한 이유: Isaac Sim 6.2가 22.04 지원을 deprecated로 두고 24.04 + Jazzy를 권장 (01 문서 5절)
- [ ] **원격 접속 세팅** — 절차서 [`procedures/P1_REMOTE_ACCESS.md`](procedures/P1_REMOTE_ACCESS.md) (사용자가 직접 실행)
  - Tailscale VPN + SSH 키 인증, 데스크톱 항상 Ubuntu로 켜짐(GRUB·절전·정전 복구), tmux, 데스크톱에 저장소 clone
  - 이후 작업 방식: 강의실에서 노트북·MacBook으로 접속하고, 무거운 작업과 에이전트는 데스크톱에서 돌린다
- [ ] NVIDIA 드라이버·CUDA 설치 후 `nvidia-smi`로 4070 Ti Super 인식 확인
- [ ] Isaac Sim 6.2 실행 확인 (기존 Franka 집기 장면이 열리는지)
- [ ] LeRobot 설치 + ACT 시뮬 학습·평가 — 절차서 [`procedures/P1_LEROBOT_ACT.md`](procedures/P1_LEROBOT_ACT.md) (데스크톱 SSH, 버전은 `ENV_LOCK.md`에 기록)
- [ ] WorkSpace 세션의 **ACT 확인 질문 1~7** 마무리
- [ ] **완료 기준**: LeRobot 공식 sim 예제로 ACT **학습 → 평가**가 한 번에 돈다. 성공률·학습 시간을 `04_ENGINEERING_LOG_TEMPLATE.md` 양식으로 기록

## 2. P3 시작 — 3D 프린팅 시험 부품 & 거치대 (Day 1~7, 프린터 대기 시간 활용)
- [x] **부품 STL 선정 → `main_so101_cell/cad_parts/`** (2026-12-07, 코드로 설계 → `stl/` 10종, 출력 안내는 `cad_parts/README.md`)
  - M2PJ 규격 4종: DISC · WASHER · BLOCK · ROD
  - 불량판 1~2종 (깨짐·구멍 누락 등, NG 판정용)
  - 비대칭 부품 1~2종 (예: L자 브래킷 — 방향 추정 검증용)
  - 크기 3~6 cm (너무 작으면 검출이, 너무 크면 나중 SO-101 그리퍼가 어렵다)
- [ ] 무광 PLA로 출력 (빛 반사 감소)
- [ ] **고정 웹캠 거치대** 출력 (탁자 위 고정 높이 — Homography/`solvePnP` 1차 3D 추정용). 손목 마운트는 SO-101 입수 후
- [ ] **ChArUco 캘리브레이션 보드** 인쇄 + 평판에 부착 (웹캠 내부 캘리브레이션, 모듈 06 대비)

## 3. 부트캠프 모듈 03 연계 — 실물 기준 데이터셋 (Day 5~7)
- [ ] 출력한 부품을 웹캠으로 촬영해 **실물 사진 데이터셋** 라벨링 (모듈 03 과제와 겸용)
  - 나중에 "실물만 vs 합성만 vs 합성+실물" 비교의 **기준선·테스트셋**이 된다 (01 문서 4절 (2) 표)
  - 테스트셋은 학습에 섞지 않도록 처음부터 분리해 둔다
- [ ] 웹캠 내부 캘리브레이션(`K`, 왜곡계수 `D`) 수행 후 결과 파일 저장

---

## 1주차 완료 기준 요약
| 항목 | 완료 기준 |
|---|---|
| P1 | 공식 sim 예제 ACT 학습→평가 성공, 결과 기록 |
| P3 | 부품 세트(정상 4 + 불량 1~2 + 비대칭 1~2) + 웹캠 거치대 + ChArUco 보드 실물 확보 |
| 모듈 03 | 실물 사진 라벨 데이터셋 (학습/테스트 분리) |
| 기본 세팅 | `CLAUDE.md`, `ENV_LOCK.md`, `.gitattributes`, git 저장소 |

## 2주차 미리보기 (12.14~)
- **P2 (핵심)**: Isaac 집기 장면을 작업 셀 형태로 정리 → 규칙 기반 잡기 성공률 측정 → 시연 수백 개를 LeRobot 형식으로 저장 → ACT 학습 → 고정 시드 100회 평가 — 설계: [`06_P2_EXPERIMENT_DESIGN.md`](06_P2_EXPERIMENT_DESIGN.md)
- **P3**: STL → USD 변환, `sdg_isaac/sdg_cad_parts.py` 작성
  - 도메인 랜덤화 6요소 (부품 위치·회전, 겹침/가림, 무라벨 방해물, 바닥 텍스처·색, 조명 세기·색·방향, 카메라 시점)
  - `clippingRange = (0.01, 100.0)` 적용
  - 마스크와 함께 키포인트 라벨도 출력 (YOLO-Seg + YOLO-Pose, `solvePnP`용)
- **모듈 04 연계**: 비전 출력 표준 JSON 스키마(`class_id`, `confidence`, `pose_3d`, `status: PASS/FAIL/RETRY`) + MQTT 발행 뼈대
