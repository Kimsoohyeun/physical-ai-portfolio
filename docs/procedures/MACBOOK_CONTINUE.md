# 맥북에서 이어서 작업하기

> **이 파일 보는 법 (맥북에서 처음):** 브라우저로 https://github.com/Kimsoohyeun/physical-ai-portfolio 에 로그인 → `docs/procedures/MACBOOK_CONTINUE.md`
> **핵심:** 노트북의 Claude 대화는 맥북으로 넘어오지 않는다. 대신 결정·규칙·진행 상황이 모두 저장소 파일에 있으므로, 맥북에서 저장소를 받고 새 세션이 그 파일을 읽게 하면 이어진다.

---

## 0. 시작 전에 — 노트북 쪽 정리

- [ ] 노트북의 Claude 세션(또는 Antigravity)을 **닫는다**. 두 곳에서 동시에 작업하지 않는다.
- [ ] 노트북에서 마지막 작업이 push됐는지 확인한다 (`git status`가 `## main...origin/main`이고 변경 없음).
  - 오늘(2026-12-04) 작업은 모두 push되어 있다.

## 1. 맥북에 도구 설치 (처음 한 번)

**터미널** 앱을 연다 (Spotlight에서 "터미널").

1. **Homebrew** (맥 패키지 관리자) — 없으면 https://brew.sh 의 설치 명령을 붙여 넣는다. 설치 끝에 안내하는 `PATH` 설정 명령 2줄도 실행한다.
2. **git, GitHub CLI**:
   ```bash
   brew install git gh
   ```
3. **Claude 앱** — https://claude.ai/download 에서 macOS용을 받아 설치하고 로그인한다.
4. (선택) **Antigravity** — 릴레이로 쓸 거라면 설치한다.

## 2. GitHub 로그인 · Git 작성자 설정 (처음 한 번)

```bash
gh auth login --hostname github.com --git-protocol https --web
```
- 8자리 코드 → 브라우저 승인. "Configure Git to use GitHub CLI as a credential helper?" → **Yes**.

```bash
git config --global user.name "Kimsoohyeun"
git config --global user.email "92854883+Kimsoohyeun@users.noreply.github.com"
```
- 노트북과 같은 값이다. 커밋이 같은 GitHub 계정으로 묶인다.

## 3. 저장소 받기 (처음 한 번)

```bash
git clone https://github.com/Kimsoohyeun/physical-ai-portfolio.git ~/Project
```
- 이후에는 매번 `cd ~/Project && git pull --ff-only` 로 최신 상태를 받는다.

## 4. Claude 앱에서 이어가기

1. Claude 앱 → **Code** 탭 → 새 세션 → 작업 폴더 `~/Project` 선택.
2. 첫 메시지로 아래를 그대로 보낸다:

> `AGENTS.md`를 따라. `git pull --ff-only` 하고 `docs/WORK_LOG.md` 맨 위 항목과 `PROGRESS.md`를 읽고, 지금 상태와 다음 할 일을 요약해 줘. 그다음 이어서 하자.

3. 답에 아래가 나오면 맥락을 제대로 읽은 것이다:
   - SO-101 **미보유**, 시뮬(P2) 우선
   - 데스크톱은 **Ubuntu 24.04** 듀얼부팅 예정, ISO는 `24.04.5.1` (releases.ubuntu.com/24.04)
   - 장비 사이 MQTT, 로봇 구동 명령은 에이전트가 실행하지 않음
   - 다음 할 일: 데스크톱 듀얼부팅(사용자) / P1 후속 절차서 또는 P3 부품 STL 선정

## 5. 맥북 세션에서 빠지는 것 (알고만 있으면 됨)

| 노트북에만 있는 것 | 영향 | 필요하면 |
|---|---|---|
| 전역 규칙 `~/.claude/CLAUDE.md`(어드바이저 규칙 포함) | 세 기기 공용 비공개 저장소 `Kimsoohyeun/claude-global`로 옮기는 중(2026-12-09). 노트북에서 원본을 push하기 전까지는 다른 기기에 적용되지 않음 | `claude-global` README 절차: 노트북 = 원본 push, 데스크톱·맥북 = clone + `~/.claude/CLAUDE.md`에 `@~/claude-global/CLAUDE.md` 한 줄. `agy-consult`는 Windows 경로라 노트북 전용 |
| 로보틱스 가이드 | 같은 저장소 `guides/robotics.md`로 옮김. 프로젝트 `CLAUDE.md`는 `@~/claude-global/guides/robotics.md`를 불러옴 | 위와 같음 |
| 노트북 Claude의 메모리 | 내용(SO-101 미보유)은 `AGENTS.md`에 이미 있음 | 없음 |

## 6. 맥북에서 할 만한 일 (지금 단계 기준)

- 데스크톱 원격 접속 준비: [`P1_REMOTE_ACCESS.md`](P1_REMOTE_ACCESS.md) 1단계(맥북에 Tailscale 설치) — 데스크톱 Ubuntu 설치 후 이어서
- P1 후속 절차서(ROS 2 Jazzy · Isaac Sim 6.2 · LeRobot · ACT 예제) 작성
- P3 부품 STL 선정
- 문서·진행 현황 확인 (`PROGRESS.md`)

> 맥북은 Apple Silicon이라 Isaac Sim·CUDA 학습은 못 돌린다. 무거운 작업은 데스크톱에서 한다 (`AGENTS.md` 2절).

## 7. 다시 노트북(또는 데스크톱)으로 돌아갈 때

1. 맥북 세션에서 작업을 커밋·push했는지 확인 (`git status` 깨끗, `## main...origin/main`)
2. 맥북 세션을 닫는다
3. 다른 기기에서 `git pull --ff-only` 후, 4단계와 같은 첫 메시지로 시작한다
