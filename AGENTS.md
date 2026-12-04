---
description: Claude Code·Antigravity 공통 규칙 — 한 번에 하나씩 릴레이(시작 시 pull, WORK_LOG + 잦은 커밋·push), SO-101 미보유·시뮬 우선 전제, 로봇 구동·파티션 명령은 에이전트가 실행 금지
---

# AGENTS.md — 공통 작업 규칙 (Claude Code · Antigravity 공용)

> 이 파일이 **유일한 공통 규칙**이다. 도구별 파일(`CLAUDE.md` 등)은 이 파일을 불러오거나 가리키기만 하고, 같은 규칙을 따로 적지 않는다.
> 사용자와는 한국어로 소통한다.

---

## 1. 운영 방식 — 한 번에 하나씩, 릴레이

- **한 번에 한 에이전트만 작업한다.** Claude Code와 Antigravity를 동시에 열어 같은 파일을 고치지 않는다.
- 한쪽이 5시간 제한·토큰 한도에 걸리면 다른 쪽이 이어받는다.
- **프로젝트 순서:** `main_so101_cell/`(메인)을 먼저 끝낸 뒤 `sub_factory_twin/`(서브)로 넘어간다.

### 세션을 시작할 때
1. `git status` — 미커밋 변경이 있으면(같은 PC에서 한도로 끊긴 작업) `git diff`로 먼저 확인하고, pull 전에 이어서 마무리하거나 커밋한다.
2. `git pull --ff-only` — 다른 PC·에이전트가 push한 최신 상태를 받는다. 실패하면(이력이 갈라짐) 병합·리베이스를 임의로 하지 말고 사용자에게 알린다.
3. `docs/WORK_LOG.md` 맨 위 항목 — 진행 중인 일, 다음 할 일 (전체 현황은 `PROGRESS.md`)
4. `git log -5 --oneline` — 최근 작업 흐름
5. 필요할 때: `docs/01_MAIN_SO101_CAD_TO_REAL_VLA.md`(설계·로드맵·결정 기록), `docs/03_WEEK1_CHECKLIST.md`(이번 주 할 일), `ENV_LOCK.md`(장비별 환경)

### 작업하는 동안 (한도는 갑자기 걸리므로 끝날 때가 아니라 계속 저장한다)
- **시작 전에** `WORK_LOG.md` 맨 위에 "진행 중: 무엇을, 다음 단계"를 한 줄 적는다.
- **작은 단위 하나가 끝날 때마다** (스크립트 하나, 설정 하나, 실험 하나) `WORK_LOG.md`를 갱신하고 `git commit` 한 뒤 **바로 `git push`** 한다. push해야 다른 PC(노트북 ↔ 데스크톱)와 다른 에이전트가 최신 상태를 본다.
- 마일스톤이나 체크 항목의 상태가 바뀌면 같은 커밋에서 루트 `PROGRESS.md`(진행 현황판)도 고친다. 시간순 기록은 `WORK_LOG.md`, 현재 상태 한눈 보기는 `PROGRESS.md`다.
- 커밋 메시지에 어느 에이전트가 했는지 적는다. 예: `docs: Week1 체크리스트 갱신 (Claude)`

### push 규칙
- 원격: `origin` = `github.com/Kimsoohyeun/physical-ai-portfolio` (비공개), 브랜치 `main`.
- push 전에 `git status`로 올라갈 파일을 보고, 비밀(`.env`, 키, 토큰)·데이터셋·모델 가중치가 섞이지 않았는지 확인한다.
- push가 거절되면(원격이 앞섬) `git pull --ff-only`를 한 번 시도한다. 그래도 안 되면 멈추고 사용자에게 알린다.
- **`git push --force`, `git reset --hard`, 이미 push한 커밋의 이력 변경(`--amend`, `rebase`)은 하지 않는다.** 꼭 필요하면 이유를 말하고 사용자의 승인을 받는다.

### WORK_LOG 항목 형식 (맨 위에 추가, 5줄 안팎)
```
## [YYYY-MM-DD HH:MM] 제목 (by Claude | Gemini)
- 상태: 완료 | 진행 중
- 한 일 / 바꾼 파일:
- 남은 이슈:
- 다음 할 일:
```

---

## 2. 현재 전제 (바뀌면 이 절과 01 문서 5절 결정 기록을 같이 고친다)

- **SO-101 실물 로봇팔: 미보유** (2026-12-04 확인). 실물 로봇 단계는 모두 "입수 후"다.
- **주 결과:** Isaac 시뮬에서 규칙 기반 / ACT / SmolVLA / Closed-Loop 잡기 성공률을 고정 시드 100회로 비교 (P2).
- **우선순위:** P2(시뮬 ACT) > P1(환경 세팅) > P3(3D 프린팅 부품·SDG) > P4(SmolVLA·π0.5) > P5(실물 SO-101).
- **장비:** 데스크톱 4070 Ti Super 16 GB = Isaac Sim·SDG·학습, **Ubuntu 24.04 + ROS 2 Jazzy 듀얼부팅 예정** / 노트북 4070 Laptop 8 GB = 보조 개발(이 저장소가 처음 만들어진 PC) / Jetson Orin Nano 8 GB·Depth 카메라(**Orbbec Astra S**, 깊이 0.4~2 m·640×480·USB 2.0, 구형 OpenNI 장치라 드라이버 지원 미확인, ~12.18 수령 예정) = 수령 전.
  - 카메라는 부품에서 **40 cm 이상** 떨어져야 깊이가 잡힌다 → 탁상 위 고정 카메라(약 50~70 cm 높이)로 설계하고, 손목 카메라 근접 촬영에는 쓰지 않는다.
  - 무거운 작업(Isaac Sim, SDG, 학습)을 안내할 때는 어느 장비에서 돌릴지 밝힌다.
- **통신:** 장비 사이는 MQTT + JSON, 장비 안은 ROS 2. (Orin = Humble, 데스크톱 Isaac = Jazzy + `rmw_zenoh`라 ROS 2 직접 통신 불가)
  - Humble 장비: `RMW_IMPLEMENTATION=rmw_cyclonedds_cpp`, `ROS_DOMAIN_ID=42`.
- **큰 VLA(GR00T, π0.5)는 Jetson에 올리지 않는다.** 데스크톱 추론, 미세조정은 클라우드(Colab A100).
- **카메라 교체 호환:** USB 웹캠 → Depth 카메라로 바꿔도 아래 코드가 그대로 돌도록 표준 출력 `/target_pose`(`geometry_msgs/PoseStamped`)를 유지한다.
- **Orin Nano:** `NVENC` 없음 → 모니터링 영상은 `compressed`(JPEG)나 축소·프레임 솎기.

---

## 3. 안전 규칙 (예외 없음)

- **로봇팔·서보·모터를 움직이는 명령은 에이전트가 실행하지 않는다.** (구동 토픽 발행, 시리얼 서보 명령, GPIO/PWM/CAN 출력, 구동 노드 launch)
  명령, 관절 한계·속도 제한·비상 정지 확인 사항, 원상복구 방법을 적어 **사용자가 직접 실행**한다.
- **듀얼부팅·디스크 파티션, 장치 플래싱, 네트워크 설정, 커널·부트로더, `udev`·`usermod`, 전원 모드 변경**도 실행하지 않고 절차서만 쓴다.
- 구동 코드에는 종료 시 정지 명령과 통신 끊김 워치독을 넣는다.
- 원격 장치(SSH)에서 끝나지 않을 수 있는 명령은 `timeout`을 붙인다.
- 비밀(`.env`, 키, 토큰)은 코드·커밋·로그 어디에도 넣지 않는다.

---

## 4. 개발 규칙 (요점)

- **먼저 읽고, 요청한 것만 고친다.** 보너스 기능, 요청 없는 리팩터링·포매팅은 하지 않고 제안만 한다.
- **모르는 API·버전은 지어내지 않는다.** 설치된 패키지 소스, `--help`, 공식 문서로 확인한다. 환경 값은 `ENV_LOCK.md`에 명령으로 조회한 값만 적는다.
- **추론·영상 처리·제어 계산은 ROS 2에 의존하지 않는 순수 모듈**로 두고, 노드는 토픽 입출력만 하는 얇은 껍데기로 만든다. 그래야 하드웨어 없이 PC에서 `pytest`로 테스트할 수 있다.
- 장치 경로·해상도·임계값·모델 경로는 `config/*.yaml`, `launch/*.launch.py`로 넣는다.
- 카메라 같은 고주파 토픽은 QoS를 명시하고, 결과 메시지 `header.stamp`에는 원본 프레임의 캡처 시각을 복사한다.
- 데이터의 형태(shape, dtype, 단위 m/mm·rad/deg, BGR/RGB, 좌표계)를 이름·타입·주석으로 드러낸다.
- 경로는 `pathlib`, 인코딩은 항상 명시(기본 `utf-8`). 빈 `except`로 오류를 숨기지 않는다.
- 고친 뒤에는 실행·테스트로 확인하고, 확인 못 한 것은 "미검증"으로 적는다.
- Jetson 빌드: `colcon build --symlink-install --parallel-workers 1` (8 GB RAM).
- 데이터셋, 모델 가중치(`*.pt`, `*.onnx`, `*.engine`), bag 파일은 Git에 넣지 않는다(`.gitignore`).
- 사용자에게는 기초부터 단계별로, 실제 코드 줄과 연결해 설명한다. "왜 이 값인가"를 설명할 수 있게 한다(발표·면접 대비).
- 정량 결과와 트러블슈팅은 `docs/04_ENGINEERING_LOG_TEMPLATE.md` 양식으로 남긴다.
