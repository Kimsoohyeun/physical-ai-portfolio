# CLAUDE.md — Claude Code 전용 설정

공통 규칙(릴레이 운영, 현재 전제, 안전, 개발 규칙)은 모두 `AGENTS.md`에 있다. 여기에는 Claude Code에만 해당하는 것만 적는다.

@AGENTS.md
@~/.claude/guides/robotics.md

## Claude Code 전용
- 세션을 시작하면 `AGENTS.md` 1절 순서대로 `docs/WORK_LOG.md`와 git 상태부터 확인한다.
- 커밋 메시지 끝에는 `(Claude)`를 붙여 Antigravity 쪽 작업과 구분한다.
- Antigravity(Gemini)가 실행 중일 때는 같은 파일을 고치지 않는다. 열려 있는지 모르면 사용자에게 묻는다.
- 세션 안에서 Gemini에게 의견만 물을 때는 `agy-consult`(전역 규칙 7절)를 쓴다. 이것은 릴레이와 별개다.

## 설치 · 실행 · 테스트
아직 코드가 없다. 첫 코드를 넣을 때 채운다.
- 설치: _TBD_ (가상환경 위치, `requirements.txt`)
- 실행: _TBD_
- 테스트: _TBD_ (하드웨어 없이 PC에서 도는 `pytest`)
- ROS 2 빌드 (WSL/Jetson): `cd main_so101_cell/ros2_ws && colcon build --symlink-install` (Jetson은 `--parallel-workers 1`)
