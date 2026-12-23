# real_so101 — 실물 SO-101 (리더·팔로워) 운용

실물 SO-101 세트(개인이 출력·조립)를 LeRobot으로 쓰기 위한 캘리브레이션 백업과 진단 도구.
환경: 노트북 Windows conda `lerobot` (LeRobot 0.7.1, `ENV_LOCK.md` 1절).

## 장비 표 (12.08 확인)

| 팔 | 어댑터 | 보드 시리얼 | LeRobot id |
|---|---|---|---|
| 리더 (흰 팔, 손잡이·방아쇠) | **6 V 3 A** | `5B61034266` | `leader_arm` (`so101_leader`) |
| 팔로워 (검은 팔, 그리퍼) | **12 V 5 A** ("팔로워암" 라벨) | `5B3D046653` | `follower_arm` (`so101_follower`) |

- Waveshare 보드는 입력 전압을 그대로 서보로 넘긴다 → **어댑터를 바꿔 꽂지 않는다.**
- 점퍼는 B(USB) 쪽. 불량 보드 `5B3D042175`(서보 무응답)는 쓰지 않는다.
- COM 번호는 다시 꽂으면 바뀐다 → 시리얼 번호로 찾는다:
  `C:\Users\Admin\miniconda3\envs\lerobot\python.exe -m serial.tools.list_ports -v`

<img src="../../docs/media/photos/2026-12-09_so101_teleop_desk.jpg" width="360" alt="텔레옵 중인 책상: 검은 팔로워, 흰 리더, 노트북, 서보 보드">

12-09 시연 녹화 날의 책상. 왼쪽 위 검은 팔이 팔로워, 오른쪽 아래 흰 팔이 리더, 가운데 작은 초록 보드 2개가 Waveshare 서보 보드다(노트북 화면은 흐리게 처리).

## 매일 시작할 때

1. 두 팔 클램프 고정 → 어댑터(12 V 팔로워 / 6 V 리더) → USB
2. 위 명령으로 COM 번호 확인
3. 텔레옵 (**팔로워가 실제로 움직인다 — 사용자가 실행**, 비상 정지 = Ctrl+C 또는 12 V 어댑터 뽑기):
   ```
   lerobot-teleoperate --robot.type=so101_follower --robot.port=<팔로워 COM> --robot.id=follower_arm --robot.max_relative_target=10 --teleop.type=so101_leader --teleop.port=<리더 COM> --teleop.id=leader_arm
   ```
   "Press ENTER to use provided calibration file…"이 나오면 **그냥 Enter** (`c`는 새로 캘리브레이션).
4. 학습한 정책을 실물에서 돌릴 때(평가 세션): [`ROLLOUT.md`](ROLLOUT.md) 순서대로. 셀 배치 치수는 [`CELL_LAYOUT.md`](CELL_LAYOUT.md).

## 캘리브레이션 백업 (`calibration/`)

LeRobot 캐시 폴더와 같은 구조로 복사해 두었다 (12.08, 기준 자세: 위팔 수직·아래팔 수평·손목 일직선).

| 파일 | 캐시 위치 |
|---|---|
| `calibration/robots/so_follower/follower_arm.json` | `~/.cache/huggingface/lerobot/calibration/robots/so_follower/` |
| `calibration/teleoperators/so_leader/leader_arm.json` | `~/.cache/huggingface/lerobot/calibration/teleoperators/so_leader/` |

- **다시 캘리브레이션이 필요한 때:** 관절 나사를 풀어 분해·재조립, 서보 교체, 세게 부딪혀 기어가 튐. USB·어댑터를 뺐다 꽂거나 클램프를 풀었다 고정하는 것은 필요 없다.
- **다른 PC에서 쓸 때:** 위 두 파일을 그 PC의 캐시 위치로 복사한다 (다시 캘리브레이션하지 않는다).
- 새로 캘리브레이션하면 이 폴더도 다시 복사해 커밋한다 (모터 안의 값과 파일이 같아야 한다).

## 카메라 기준 구도
- 고정(노트북 내장, OpenCV index 0, **실물 시연도 이 카메라** — 12.09 사용자 결정): `camera_reference/front_2026-12-09.jpg`. 다시 설치하면 아래 맞추기 도구로 같은 구도로 맞춘다. 셀 배치 치수는 `CELL_LAYOUT.md`.
- 손목(index 1): 그리퍼 장착. 손목 카메라 케이블은 작업 구역을 지나간다(배선 한계, 12.09 사용자 결정).
- 손목 카메라 영상 설정 (`tools/so101_camera.py`, LOG-015): 노출·게인 수동 조절이 없어 **대비만 32로 고정**(기본 28, 36부터 흰 테이블이 포화). 세션마다 녹화 전에 `python tools/so101_camera.py set` — USB를 다시 꽂거나 재부팅하면 기본값으로 돌아갈 수 있다. 모터와 무관하다.

### 노트북 카메라 맞추기 (`tools/so101_camera_align.py`, 모터와 무관, LOG-017)
셀을 다시 세운 뒤, 정책을 돌리기 전에 노트북 카메라를 녹화 때 구도로 되돌린다. 기준 화면은 시연 29개 첫 프레임의 중앙값(`camera_reference/front_ref_median_so101_bar_v1.png`)이다.
1. `CELL_LAYOUT.md` 치수대로 베이스 → 놓을 곳 → 시작 구역 → 노트북(오른쪽 면 맞춤, 앞 가장자리 145 mm, 화면 약 18° 앞으로) 순서로 놓는다. 막대는 시작 구역에.
2. 팔은 시연 첫 자세 근처(텔레옵으로)에 둔다. 팔과 케이블은 판정에서 크게 영향을 주지 않지만, 화면을 덜 가릴수록 좋다.
3. LeRobot이 카메라를 쓰고 있지 않을 때 창을 연다:
   ```
   C:\Users\Admin\miniconda3\envs\lerobot\python.exe tools/so101_camera_align.py live
   ```
4. 자홍 선(기준 윤곽선)이 지금 화면의 테이프·책상 가장자리에 겹치도록 노트북을 옮긴다. 화면 위 글자:
   - 첫 줄 판정: **ALIGNED**(초록, 목표) / **CLOSE**(노랑, 더 못 맞추면 받아들임) / **NOT ALIGNED**(빨강) / **NO SCENE**(셀이 안 보임).
     - ALIGNED: 윤곽선 어긋남 2 px 이하, 이동 2 px 이하, 회전 1° 이하, 배율 1.5 % 이하.
     - CLOSE: 5 px, 2°, 3 %.
     - 회전·배율 문턱이 큰 것은 녹화 화면끼리도 팔·케이블 때문에 0.8°·0.8 %까지 흔들리기 때문이다.
   - `pose` 줄과 `->` 안내: 뒤에서 계산한 이동·회전·배율과 고칠 방향이다. 추정한 변환이 화면을 실제로 설명할 때만 나온다. 안 나오면 자홍 선을 눈으로 맞춘다.
   - 안내 방향은 합성 영상으로만 확인했다(실제 셀에서는 아직). 안내대로 옮겼는데 `pose` 숫자가 커지면 반대로 옮기고 기록해 둔다(도구를 고친다).
   - 키: `b` 반투명 겹침, `d` 차이, `r` 기준 바꾸기(중앙값 ↔ 에피소드 25 한 장), `s` 지금 화면 저장(`~/lerobot_runs/camera_align/`, 저장소 밖), `q` 끝.
5. 끝낼 때 터미널에 찍힌 **마지막 판정 줄을 평가 기록에 적는다.** 카메라 위치 오차가 평가 결과에 섞이기 때문이다(A안 전제).
- 판정 확인: `python tools/so101_camera_align.py selftest`. 합성 22가지(이동 최대 40 px, 회전 3°, 배율 ±3 %)에서 판정과 안내 방향을 확인한다. 기준 화면을 다시 만들 때는 `ref`를 쓴다.

## 손목 회전 운용 규칙 (LOG-014)
팔로워 손목 서보의 엔코더 경계(원시 0↔4095)가 가운데에서 왼쪽 약 87°에 있다. 경계를 넘긴 뒤 전원 재인가 없이 토크를 켜면 손목이 기구 끝으로 돌진한다.
1. 세션 시작: 손목을 가운데에 두고 팔로워 12 V를 뺐다 꽂는다.
2. 그 뒤로 손목은 왼쪽 60° 넘게 돌리지 않는다(토크가 꺼져 있어도, 리더도).
3. 시작 전 점검 [OK] 후 시작.

## 시작 전 점검 (`tools/so101_preflight.py`, 읽기 전용) — 텔레옵·녹화 전에 매번
```
python tools/so101_preflight.py      # [OK]가 나와야 시작. [NG]면 이유대로 고치고 다시
python tools/so101_preflight.py --follower-only   # 정책 평가 전: 리더 대신 시연 첫 자세 범위와 비교
```
- `--follower-only`: 팔로워만 읽는다(포트를 닫을 때 토크를 건드리지 않아, 힘을 유지한 팔에도 쓸 수 있다). 시작 자세 범위는 시연 29개 첫 프레임의 최소~최대에 관절 ±10°, 그리퍼 ±5 %를 더한 값이다. 아래 항목 중 리더 비교만 빠지고 나머지는 같다.
- 두 팔 관절 차이 ±15° 안: 시작하면 팔로워가 초당 약 300°로 리더를 따라잡으므로, 차이가 크면 "확" 돈다.
- 두 팔 wrist_roll ±60° 안: -180°와 +180°가 같은 자리라 경계 근처면 반대로 한 바퀴 돌려 한다(`docs/TROUBLESHOOTING.md` LOG-013).
- 팔로워 서보 온도 45 °C 이하.
- 손목 카메라 설정이 `so101_camera.py`의 정한 값과 같고 포화 5 % 이하(`--no-camera`로 건너뜀).
- 팔로워 서보에 남은 옛 목표(Goal_Position)가 현재 위치와 10° 안 — 아니면 토크가 켜지는 순간 옛 목표로 달려간다(LOG-014).
  [NG]면 팔로워 12 V를 뺐다 꽂은 뒤 다시 점검. **Goal_Position을 직접 쓰지 않는다** — STS3215는 토크가 꺼져 있어도 목표를 쓰면 토크가 켜진다(LOG-014).

## 진단 도구 (`tools/so101_diag.py`, 읽기 전용 — 팔이 움직이지 않는다)

```
python tools/so101_diag.py scan COM6      # 통신 속도별로 응답한 모터 ID (정상: 1000000 baud에서 {1..6: 777})
python tools/so101_diag.py voltage COM6   # 서보 전압 → 6 V면 리더, 12 V면 팔로워
python tools/so101_diag.py link COM6      # 위치 200번 읽기 실패 횟수 → 케이블 접촉
```

| 증상 | 먼저 볼 것 |
|---|---|
| `Missing motor IDs 1~6`, 어떤 속도에서도 무응답 | 어댑터 전원 → 점퍼 B → 보드↔베이스 서보 케이블 → 보드를 정상 보드와 바꿔 끼워 보기 |
| 일부 모터만 무응답 | 그 모터 앞뒤 케이블 (데이지 체인) |
| `Failed to enable torque ... timed out` (가끔) | `link`가 200/200이면 일시적 → 다시 실행 |
| 캘리브레이션 범위가 0~4095에 붙음 (wrist_roll 제외) | 첫 Enter 때 기준 자세가 아니었음 → `c`로 다시 |

하드웨어가 있어야 돌아가므로 pytest 대상이 아니다.
