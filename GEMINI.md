---
description: Antigravity(Gemini) 전용 규칙 — 한국어 도구 요약, 토큰·할당량 잔여 80%/50%/20%(사용 80%) 알림, (Gemini) 커밋 표기
---

# GEMINI.md — Antigravity 전용 설정

공통 규칙(릴레이 운영, 현재 전제, 안전, 개발 규칙)은 모두 `AGENTS.md`에 있다. 여기에는 Antigravity에서 작업할 때만 해당하는 규칙을 적는다.

@AGENTS.md

## Antigravity 전용 규칙

1. **커밋·작업 로그 표기**
   - 세션을 시작하면 `AGENTS.md` 1절 순서대로 `git status` → `git pull --ff-only` → `docs/WORK_LOG.md`부터 확인한다.
   - 커밋 메시지 끝에는 `(Gemini)`를 붙여 Claude Code 작업(`(Claude)`)과 구분한다.
   - Claude Code가 동시에 열려 같은 파일을 수정하지 않도록 주의한다.

2. **승인 창 · 진행 표시 한국어 고정**
   - 명령 실행 승인 창에 뜨는 요약(`toolSummary`), 진행 상태(`update_focus`), 체크리스트(`update_steps`)는 **항상 쉬운 한국어**로 적는다.

3. **토큰 · 할당량(Quota) 알림 (잔여 80% / 50% / 20%)**
   - 세션을 시작할 때와 주요 작업 단계가 끝날 때마다 아래 방법으로 잔여량을 점검하고, **잔여 80% 이하, 50% 이하, 20% 이하(사용량 80% 이상)** 구간에 진입하면 응답 맨 위에 눈에 띄게 알린다.
   - **① 계정 할당량 (`agy` CLI가 설치된 경우 우선)**:
     - `agy usage --json` 명령(필요 시 `/opt/homebrew/bin`, `~/.local/bin` 등 PATH 포함)으로 현재 사용 중인 모델군의 5시간/주간 잔여 할당량(%)을 조회한다.
     - 잔여량이 **20% 이하(사용량 80% 이상)**이면 한도 임박을 경고하고 즉시 `docs/WORK_LOG.md` 갱신 + 커밋·push로 인계 상태를 만든다.
   - **② 대화방 컨텍스트 토큰 (`transcript.jsonl`, 항상 확인 가능)**:
     - 현재 대화의 `<appDataDir>/brain/<conversation-id>/.system_generated/logs/transcript.jsonl` 마지막 `MODEL` 항목에서 `input_tokens + cache_read_tokens`를 확인한다.
     - 모델 컨텍스트 한도(기본 1,000,000 토큰 기준) 대비 **50% 이상(500k, 잔여 50%)** 또는 **80% 이상(800k, 잔여 20%)** 사용 시 사용자에게 알리고 `/compact` 실행을 권장한다.
