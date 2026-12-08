---
description: Antigravity(Gemini) 전용 규칙 — 한국어 도구 요약, (Gemini) 커밋 표기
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
