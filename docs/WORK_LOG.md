# WORK_LOG.md — Claude ↔ Gemini 바통 터치 일지

> **사용법**: 작업을 **시작할 때** "진행 중" 한 줄을, **작은 단위가 끝날 때마다** 결과를 맨 위에 적고 커밋합니다. 한도는 갑자기 걸리므로 끝날 때만 적으면 늦습니다.
> 다음 에이전트는 이 파일 맨 위 항목 + `git log -5` + `git status`/`git diff`를 읽고 이어서 작업합니다. 형식과 규칙은 `AGENTS.md` 1절.

---

## [2026-12-04 15:25] Antigravity에 공통 규칙 연결 (by Claude)
- 상태: 완료
- 한 일 / 바꾼 파일: `agy changelog`로 Antigravity가 작업 폴더의 `AGENTS.md`·`GEMINI.md`를 규칙 파일로 읽는 것을 확인(위 항목의 이슈 ③ 해결). `AGENTS.md`에 YAML `description` 머리말 추가.
- 남은 이슈: Antigravity가 실제로 규칙을 읽는지 사용자가 첫 세션에서 확인 필요. Git 작성자(`user.name`/`user.email`) 미설정 → Antigravity 커밋 전 설정 필요.
- 다음 할 일: (변경 없음) `docs/03_WEEK1_CHECKLIST.md` 1절 P1 — 듀얼부팅 절차서.

## [2026-12-04 15:10] 공통 규칙·릴레이 체계 정리 (by Claude)
- 상태: 완료
- 한 일 / 바꾼 파일: SO-101 **미보유** 확인 → `docs/01`(시뮬 우선 로드맵·결정 기록), `docs/03`(1주차 통합 체크리스트 12.05~12.13), `README.md`, `docs/HANDOFF_CONTEXT.md`(정정 안내) 갱신. `ENV_LOCK.md`(노트북 환경 조회값, RMW `rmw_cyclonedds_cpp`·`ROS_DOMAIN_ID=42` 결정), `AGENTS.md`(공통 규칙), `.gitattributes`, `.gitignore`, `git init` + 첫 커밋.
- 남은 이슈: ① 노트북 WSL `~/.bashrc`에 RMW·Domain 미적용(사용자 적용 예정) ② 개인 포트폴리오와 팀 과제를 나눌지 합칠지 미정 ③ Antigravity가 자동으로 읽는 규칙 파일 이름 확인 필요 ④ 아래 Gemini 항목의 장비 상태(SO-101 보유)와 다음 할 일은 옛 계획이라 이 항목이 우선.
- 다음 할 일: `docs/03_WEEK1_CHECKLIST.md` 1절 **P1** — 데스크톱 Ubuntu 22.04 듀얼부팅 절차서 작성(실행은 사용자) → Isaac·LeRobot 세팅 → LeRobot 공식 sim 예제 ACT 학습·평가. 병행: 3D 프린팅 부품 STL 선정(2절).

## [2026-12-04] 프로젝트 초기 세팅 완료 (by Gemini)
- **현재 집중 프로젝트**: `main_so101_cell/` (Phase 1: CAD-to-Real 빈피킹)
- **완료한 일**: `Desktop\Project` 폴더 구조, `README.md`, 메인/서브 설계서(`docs/01~04`), `HANDOFF_CONTEXT.md`, `CLAUDE.md`, `WORK_LOG.md` 생성 완료.
- **현재 보유 장비 상태**: 데스크톱(4070 Ti Super 16 GB) + SO-101 + 3D 프린터 + 일반 USB 웹캠 (Depth 카메라 & Jetson Orin Nano 8 GB는 1~2주 내 수령 예정).
- **남은 이슈**: 없음.
- **바로 다음 할 일 (Week 1 Step 1)**:
  1. 3D 프린팅 테스트용 산업 부품 3~4종 STL 선정 및 `main_so101_cell/cad_parts/` 배치
  2. Isaac Sim Replicator 합성 데이터 생성 스크립트(`main_so101_cell/sdg_isaac/sdg_cad_parts.py`) 작성
  3. USB 웹캠 내부 캘리브레이션 & Zero-Shot YOLO 추론 검증
