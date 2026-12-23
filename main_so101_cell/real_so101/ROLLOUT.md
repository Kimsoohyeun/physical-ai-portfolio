# 실물 정책 평가 (lerobot-rollout) — 세션 절차

> **팔이 움직이는 명령(텔레옵·rollout)은 사용자가 직접 실행한다** (AGENTS.md 3절). 에이전트는 인자만 검사했다.
> 명령은 노트북 터미널에서 `conda activate lerobot`을 한 뒤 실행한다. 경로는 이 폴더(`main_so101_cell/real_so101`) 기준이다.
> 인자 검사(12.10, LeRobot 0.7.1): 아래 세 명령을 하드웨어 없이 설정 객체로만 만들어 봤다. 정책 입력(상태·front·wrist), CUDA(RTX 4070 Laptop), 평가 폴더가 아직 없음을 확인했다.

## 포트·카메라 번호는 세션마다 확인 (12.21)
- USB를 다른 구멍에 꽂으면 번호가 바뀐다. 12.21에는 팔로워가 **COM12**(평소 COM7), 카메라가 **0 = 손목, 1 = 노트북**(평소 반대)이었다. 아래 명령의 `COM7`과 `index_or_path`를 그날 값으로 바꾼다.
- 포트: `Get-PnpDevice -Class Ports -PresentOnly` (CH343 두 개). 리더가 붙는 쪽(`leader_arm SOLeader connected`)이 리더.
- 카메라: `python tools/so101_camera.py check --index 0`, `--index 1` — **GAMMA가 1~2인 쪽이 손목 카메라**(노트북 카메라는 120). 그다음 `set --index <손목>`, `so101_preflight.py --wrist-index <손목>`, `so101_camera_align.py live --index <노트북>`.
- 번호를 잘못 알고 `set`을 하면 노트북 카메라 값이 바뀐다(GAMMA에서 실패하기 전에 밝기·대비·채도가 써짐). 녹화 때 노트북 카메라는 기본값(밝기 128, 대비 32, 채도 64)이었다. 되돌리기:
  `python -c "import cv2; c=cv2.VideoCapture(<노트북>, cv2.CAP_DSHOW); print(c.set(cv2.CAP_PROP_BRIGHTNESS,128), c.set(cv2.CAP_PROP_SATURATION,64)); c.release()"`
- **팔로워 Goal_Position이 전원을 넣은 뒤 0으로 남는 일이 있다(LOG-026, 원인 미확인).** 시작 전 점검이 옛 목표 [NG]를 내면 텔레옵·rollout을 켜지 않는다.

## 12-21 평가 셀로 노트북 되돌리기

<img src="../../docs/media/photos/2026-12-21_so101_bar_start.jpg" width="300" alt="시작 구역 테이프 안에 놓인 흰 막대">

12-21 평가 중 찍은 시작 구역의 막대(기본 조건).

- 기준 화면: `camera_reference/front_ref_median_2026-12-21_eval.png` (12-21 평가 14개 첫 프레임 중앙값, 팔이 시작 자세). 평가 직후 찍은 `front_2026-12-21_after_eval.png`과 윤곽선 차이 1.0 / 0.0 px.
- 노트북만 다시 놓을 때: 책상의 테이프 표시에 맞춘 뒤 화면 각도만 바꿔 가며
  `python tools/so101_camera_align.py live --index <노트북> --ref camera_reference/front_ref_median_2026-12-21_eval.png`
  에서 ALIGNED(초록)까지. 12-09 기준(학습 시연)과 비교하려면 창에서 `r`.

## 평가·녹화 중에는 아무 창에도 글자를 치지 않는다 (12.21, LOG-027)
- LeRobot 키 입력은 **전역**(pynput)이라 다른 창(채팅, 메모장)에서 친 키도 받는다. 방향키뿐 아니라 **`n` = 다음(→), `r` = 다시 하기(←), `q` = 끝(Esc)** 도 된다.
- 한글 두벌식에서 **ㅜ = n, ㄱ = r, ㅂ = q** 자리다. 평가 중 채팅에 한글을 치면 시도가 버려지거나(ㄱ) 평가가 끝난다(ㅂ).
- 결과 기록(CSV)·채팅은 rollout이 끝난 뒤에 하거나, 종이에 적어 두었다가 옮긴다.

## 비상 정지와 멈추는 방법
| 방법 | 무엇이 일어나나 | 언제 |
|---|---|---|
| **12 V 어댑터 뽑기** | 즉시 힘이 빠진다. **팔이 떨어진다** (아래에 손·물건 두지 않기) | 부딪힘, 케이블 당김, 손목이 기구 끝으로 감 — 위험하면 바로 |
| `Ctrl+C` / `/stop` | 바로 서지 않는다. 시작 자세로 **3 s 동안 돌아간 뒤** 끝난다 (토크는 켠 채) | 위험하지 않은 실패, 세션 끝 |
| `Esc` (30회 평가 중) | 기록을 저장하고 끝낸다 (위와 같이 돌아감) | 평가를 멈출 때 |

- 정책이 내는 명령도 녹화 때처럼 한 번에 10°까지만 움직인다(`--robot.max_relative_target=10`).
- 모든 명령에 `--robot.disable_torque_on_disconnect=false`를 붙인다. 프로그램이 끝나도 팔이 힘을 유지해 떨어지지 않는다. 이유: LeRobot은 연결할 때 서보의 목표 위치를 새로 쓰지 않는다. 그래서 팔이 떨어졌다가 다음 연결에서 토크가 켜지면, 남아 있던 목표 위치로 제한 없이 튄다(LOG-014).
- 연결할 때마다 LeRobot이 설정을 쓰느라 토크를 잠깐 껐다 켠다 → **팔이 살짝 처졌다가 돌아온다.** 정상이다. 연결하는 동안 팔에 손대지 않는다.

## 순서
### 1. 셀 세우기와 노트북 카메라 맞추기 (팔 전원 꺼진 채)
1. `CELL_LAYOUT.md` 순서대로 베이스 → 놓을 곳 → 시작 구역 → 노트북. 막대는 시작 구역에.
2. 카메라 맞추기 (README "노트북 카메라 맞추기"):
   ```
   python tools/so101_camera_align.py live
   ```
   ALIGNED(초록)까지, 안 되면 CLOSE(노랑)까지 맞춘다. 여기서는 대충 맞추고, 판정 기록은 4단계(팔이 시작 자세)에서 한다.
3. 막대는 시연 때처럼 시작 구역 안쪽 테이프에 맞춰, 긴 쪽이 테이블 앞 가장자리와 나란하게 놓는다(`camera_reference/front_ref_ep25_so101_bar_v1.png`). 매 시도 같은 자리.

### 2. 전원과 시작 전 점검
1. 손목을 가운데에 두고 팔로워 12 V를 뺐다 꽂는다(LOG-014). 리더 6 V, USB 두 개.
2. 두 팔 점검 → `[OK]`가 나와야 다음으로:
   ```
   python tools/so101_preflight.py
   ```

### 3. 시작 자세 잡기 (텔레옵, 팔이 움직인다)
```
lerobot-teleoperate --robot.type=so101_follower --robot.port=COM7 --robot.id=follower_arm --robot.max_relative_target=10 --robot.disable_torque_on_disconnect=false --teleop.type=so101_leader --teleop.port=COM6 --teleop.id=leader_arm
```
- 리더로 팔로워를 시연 첫 자세로 옮긴다. 그림: `camera_reference/front_ref_ep25_so101_bar_v1.png`. 숫자(29개 시연 평균): shoulder_pan 2°, shoulder_lift -12°, elbow_flex 18°, wrist_flex 98°, wrist_roll 3°, 그리퍼 닫힘(2 %).
- 자세가 맞으면 리더를 가만히 두고 `Ctrl+C`. **팔로워는 그 자세로 힘을 유지한다**(떨어지지 않음). 이제부터 팔로워에 손대지 않는다.

### 4. 팔로워만 점검 (읽기만, 팔은 그대로)
```
python tools/so101_preflight.py --follower-only
```
- 시작 자세가 시연 범위(± 10°) 밖이면 `[NG]` → 3으로 돌아가 다시 맞춘다.
- 손목 카메라 설정: `python tools/so101_camera.py set` (대비 32, LOG-015).
- **카메라 최종 확인:** 기준 화면은 팔이 시작 자세일 때 찍혔다. 그래서 지금(팔이 시작 자세로 힘 유지) `python tools/so101_camera_align.py live`를 한 번 더 열어, 그 `마지막 판정:` 줄을 평가 기록에 적는다. 1단계에서 자홍 선은 맞아 보이는데 NOT ALIGNED였다면 여기서 다시 본 뒤에 노트북을 옮긴다(쉬는 자세의 팔이 책상을 가렸을 수 있다).

### 5. 처음 3~5번 — 대화형 시험 (기록 안 함)
```
lerobot-rollout --strategy.type=base --interactive=true --duration=40 --robot.type=so101_follower --robot.port=COM7 --robot.id=follower_arm --robot.max_relative_target=10 --robot.disable_torque_on_disconnect=false --robot.cameras="{ front: {type: opencv, index_or_path: 0, width: 640, height: 480, fps: 30}, wrist: {type: opencv, index_or_path: 1, width: 640, height: 480, fps: 30}}" --policy.path=C:\Users\Admin\lerobot_runs\so101_act_29ep_80k\080000\pretrained_model --task="Pick up the bar and place it on the marked spot"
```
- 연결된 뒤에도 **`/start`를 치기 전에는 팔이 움직이지 않는다.** 연결된 순간의 자세가 "시작 자세"로 저장된다.
- `/start` → 정책이 최대 40 s 움직이고 그 자리에서 멈춘다.
- `/reset` → 시작 자세로 3 s 동안 돌아간다. **팔이 멈춘 뒤** 막대를 시작 구역에 다시 놓고 `/start`.
- 막대를 쥔 채 멈췄다면 아래 "막대를 쥔 채 끝났을 때"를 본다.
- `/stop` 또는 `Ctrl+C` → 시작 자세로 돌아간 뒤 끝난다(힘 유지).
- 이 시험은 30회에 넣지 않는다. 위험한 동작(테이블을 세게 누름, 케이블을 당김, 손목이 한쪽 끝으로 감)이 나오면 12 V를 뽑고 평가를 미룬다.
- 80k가 이상하게 움직이면 비교용 20k(`...\so101_act_29ep_80k\020000\pretrained_model`)로 같은 시험을 해 본다 (80k 학습 손실이 0에 가까워 과적합 가능성이 있다).

### 6. 평가 30회 — 기록 (episodic)
```
lerobot-rollout --strategy.type=episodic --robot.type=so101_follower --robot.port=COM7 --robot.id=follower_arm --robot.max_relative_target=10 --robot.disable_torque_on_disconnect=false --robot.cameras="{ front: {type: opencv, index_or_path: 0, width: 640, height: 480, fps: 30}, wrist: {type: opencv, index_or_path: 1, width: 640, height: 480, fps: 30}}" --policy.path=C:\Users\Admin\lerobot_runs\so101_act_29ep_80k\080000\pretrained_model --dataset.repo_id=local/rollout_eval_so101_bar_v1_act80k --dataset.root=C:\Users\Admin\lerobot_datasets\rollout_eval_so101_bar_v1_act80k --dataset.single_task="Pick up the bar and place it on the marked spot" --dataset.num_episodes=30 --dataset.episode_time_s=40 --dataset.reset_time_s=20 --dataset.fps=30 --dataset.push_to_hub=false
```
- 연결되자마자 1번째 시도가 시작된다(대화형과 다르다). 막대가 시작 구역에 있는지 먼저 본다.
- 한 번 = 정책이 최대 40 s 움직임(시연 길이 10.8~29.0 s, 중앙값 16.2 s).
- **`→`로 일찍 끝내는 것은 SUCCESS 조건이 눈으로 확실할 때만**(막대를 놓았고, 평평하고, 가운데가 놓을 곳 안). 그 밖에는 누르지 않고 40 s를 다 쓴다. 시뮬도 "성공 감지 또는 제한 시간"에 끝나므로 같게 맞춘다. 판정은 에피소드가 끝난 순간의 상태로 한다. 누르는 시점이 사람마다 달라지면 실물 vs 실물+시뮬 비교가 흔들린다.
- "Reset the environment" 소리가 나면 팔이 **1 s 만에** 시작 자세로 돌아간다 → **팔이 멈춘 뒤** 막대를 시작 구역에 놓는다. 리셋 20 s, 일찍 끝내려면 `→`.
- `←` = 이번 시도를 버리고 다시. **준비 실수(막대를 제때 못 놓음, 사람이 건드림)에만 쓴다.** 정책 실패에 쓰면 성공률이 부풀려진다.
- 결과는 시도마다 바로 `eval/2026-12-21_act80k.csv`에 적는다(아래 판정 기준).
- `Esc`로 멈추면 그때 진행 중이던 시도도 한 에피소드로 저장된다 → 결과표에 `ABORTED`로 적고 성공률 계산에서 뺀다.
- 중간에 끊기면 지우지 말고, 남은 횟수만큼 새 이름(`..._act80k_run2`, repo_id·root 둘 다)으로 다시 실행한다.

### 막대를 쥔 채 끝났을 때 (TIMEOUT 등)
- 돌아가기(episodic 1 s, `/reset`·`Ctrl+C` 3 s)는 그리퍼도 시작 값(닫힘 약 2 %)으로 보낸다. 그래서 **막대를 쥔 채로 휘둘러 돌아오고, 리셋 동안 막대를 꽉 쥐고 있다.** 돌아오는 동안 긴 막대가 닿을 곳에 손·물건을 두지 않는다.
- 그리퍼는 LeRobot이 연결할 때 힘을 제한해 둔다(최대 토크 50 %, 과부하면 25 %로 내려감, `so_follower.configure()`). 막대를 잡고 **집게가 벌어지는 방향으로 천천히** 빼 본다. 팔 전체를 당기지 않는다(다른 관절은 제한이 없다).
- 안 빠지면 억지로 당기지 않는다. `Esc`(episodic) 또는 `/stop`으로 끝낸 뒤, 한 손으로 팔을 받치고 12 V를 뽑으면 그리퍼가 풀린다. 그다음 2단계(12 V 재인가)부터 다시 한다.

### 7. 끝낼 때
팔은 시작 자세로 힘을 유지하고 있다. **한 손으로 팔을 받친 채** 팔로워 12 V를 뽑고 천천히 내려놓는다. 그다음 리더 6 V와 USB.

## 판정 기준 (시뮬 `p2core` 판정과 같은 기준을 눈으로 적용)
| 결과 | 조건 |
|---|---|
| `SUCCESS` | 막대를 놓았고, 바닥에 평평하게 누워 있으며, 막대 가운데가 놓을 곳 바깥 테이프 안에 있다 (시연 끝 모습처럼 테이프 위에 걸쳐도 됨) |
| `GRASP_MISS` | 한 번도 3 cm 넘게 들지 못했고, 막대가 3 cm 미만 움직임 |
| `PUSHED_AWAY` | 들지 못했는데 막대가 3 cm 이상 밀림 |
| `PLACE_MISS` | 들었다가 놓을 곳 가장자리 5 cm 안에 떨어뜨림(또는 놓았지만 가운데가 밖) |
| `SLIP` | 들었다가 놓을 곳에서 5 cm보다 먼 곳에 떨어뜨림 |
| `TIMEOUT` | 들었지만 시간이 끝날 때 아직 쥐고 있거나, 놓을 곳에 비스듬히 걸쳐 있음 |
| `ABORTED` | `Esc`·12 V로 중간에 멈춘 시도 (성공률 계산에서 빼고, 이유를 notes에) |

`lifted` 열은 한 번이라도 3 cm 넘게 들었으면 `y` (잡기 성공률 지표).

## 집계 (`tools/so101_eval_summary.py`)
시뮬과 같은 `p2core` 형식(성공률, Wilson 95 % 구간, 들림, 실패 유형)으로 표를 낸다. 결과표를 여러 개 주면 Fisher 정확 검정으로 성공률 차이도 비교한다. 실물 시도끼리는 짝이 없어 McNemar 대신 Fisher를 쓴다.
```
python tools/so101_eval_summary.py eval/2026-12-21_act80k.csv
python tools/so101_eval_summary.py eval/2026-12-21_act80k.csv --dataset-root C:\Users\Admin\lerobot_datasets\rollout_eval_so101_bar_v1_act80k   # + 사이클 시간 (lerobot 환경)
python tools/so101_eval_summary.py eval/A.csv eval/B.csv --jsonl eval/real.jsonl   # 비교 + p2core jsonl
```
- `lifted`는 비워도 된다(판정 결과로 정해진다). 적은 값이 판정과 어긋나거나 모르는 결과 이름이면 오류로 멈춘다.
- 사이클 시간은 `→`를 성공일 때만 누른다는 규칙을 전제로 한다(성공 에피소드 길이 = 걸린 시간).

## 평가 기록
| 날짜 | 체크포인트 | 카메라 맞춤 마지막 판정 | 시험(대화형) | 30회 결과 | 메모 |
|---|---|---|---|---|---|
| 2026-12-21 | act 29ep 80k | 시작 자세에서 다시 재지 않음 (그 전 8.8 px NOT ALIGNED) | 생략 | **14/14 성공** (95 % 78~100 %, 평균 14.1 s) + 첫 시도 1개 중단 — `eval/2026-12-21_act80k.csv`, 데이터셋 `..._act80k_run4` | COM12, 카메라 front 1·wrist 0. 앞 실행 `..._act80k`·`_run3`의 1개씩은 키 입력 문제(LOG-027)·준비 중이라 뺌. 시연과 같은 조건이라 너무 쉬움 → 어려운 조건 세트 필요 |
