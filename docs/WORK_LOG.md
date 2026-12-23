# WORK_LOG.md — Claude ↔ Gemini 바통 터치 일지

> **사용법**: 작업을 **시작할 때** "진행 중" 한 줄을, **작은 단위가 끝날 때마다** 결과를 맨 위에 적고 커밋합니다. 한도는 갑자기 걸리므로 끝날 때만 적으면 늦습니다.
> 다음 에이전트는 이 파일 맨 위 항목 + `git log -5` + `git status`/`git diff`를 읽고 이어서 작업합니다. 형식과 규칙은 `AGENTS.md` 1절.

---

## [2026-12-23 09:00] 실물 결과 정리 → 시뮬 평가 준비 (by Claude)
- 상태: 진행 중
- 한 일: 실패 유형을 사용자 총평("대부분 잡으려다 밀어 막대가 도망")으로 채움 → A GRASP_MISS 10·PUSHED_AWAY 12, B PUSHED_AWAY 13. B 기본 15/15(시작 자세 고정 실행기, 첫 프레임 shoulder_lift −9.3~−10.6°로 일정 → LOG-031 조치 확인). README 결과 절, 07 문서 3.4 표, PROGRESS 갱신. 턱 간격 측정은 사용자가 하지 않기로 함.
- 사용자 관찰: A는 움직임이 부자연스럽고 B는 전반적으로 자연스러움. 아쉬움: 더 어려운 행동이었으면 차이가 더 분명했을 것.
- 다음 할 일: 시뮬에서 A·B를 같은 조건으로 평가(시뮬 ↔ 실물 격차표).

## [2026-12-22 20:55] 실물 평가 — 어려운 조건 A vs B 30회씩 (by Claude, 사용자 실행)
- 상태: 완료
- 결과 (주 지표, 어려운 조건 30회 합계): **A(실물 29) 8/30 vs B(실물 29×3 + 시뮬 200) 17/30, Fisher 양측 p = 0.035.** 세트별 A/B: 회전 30° 6/10 vs 9/10, 회전 60° 1/10 vs 4/10(시계 1/5 vs 0/5, 반시계 0/5 vs 4/5), 가장자리·바깥 1/10 vs 4/10. 세트마다 A 5 → B 5 → A 5 → B 5 번갈아. 결과표 `real_so101/eval/2026-12-22_{act80k,mix80k}_hard.csv`, 데이터셋 `rollout_eval_so101_bar_v1_{act80k,mix80k}_{rot30,rot60,edge}_*`.
- 바뀐 것: 바깥 30 mm는 팔 쪽 대신 **노트북 쪽**(팔 대기 자세가 팔 쪽 자리를 가림, A·B 같음). A 성공 사이클 약 11~22 s, B 약 10~36 s(사용자: B 움직임이 더 자연스러움).
- 사고: 포트를 바꿔 넣은 텔레옵에서 두 팔 캘리브레이션이 뒤바뀜 → 복구(LOG-029). 성공 `→`가 두 번 들어가 평가가 멈추고 채팅 한글이 키로 잡힘 → 단계별 키 실행기 `tools/so101_rollout.py`(LOG-030 예정).
- 남은 이슈: 실패 유형 다수가 "유형 확인 필요"(TIMEOUT 자리 채움) → `잡기(들림)` 열은 아직 믿을 수 없음. A 회전 30° 반시계 실패 하나의 순번 미확인.
- 21:05 B 기본 15회를 시작했으나 팔이 앞으로 고꾸라져 4회에서 멈춤(서보 차가움). 원인: rollout이 연결 때 자세를 시작 자세로 저장해 처짐이 실행마다 쌓임(LOG-031, 시작 shoulder_lift −3° → +24°). 어려운 조건 결과에도 시작 자세 변화가 섞임(12-23 첫 프레임 비교: A·B 영향 비슷, 방향 불명). B 기본 4회는 버림.
- 다음 할 일: 실행기 시작 자세 고정 → 다음 세션에서 B 기본 15회·턱 간격 측정. 실패 유형(사용자), 07 문서 3.4 표, README·PROGRESS.

## [2026-12-22 09:30] B 학습 — 실물 29개 ×3 + 시뮬 200개 (by Claude, 데스크톱 SSH)
- 상태: 완료
- 결정(사용자): 실물:시뮬 비율은 **실물 3배 복제**. 실물 29개(14,630프레임)를 merge에 3번 넣어 시뮬 200개(약 9만 프레임)와 합친다 → 실물 약 1/3. LeRobot 0.7.1에는 데이터셋 비율 옵션이 없다(`SampleWeighter`는 RA-BC 손실 가중용).
- 확인: 같은 실물 데이터셋을 3번 넣은 merge 시험(+시뮬 3개) → 90개·45,215프레임(=14,630×3+1,325), 복제 에피소드 4쌍의 같은 프레임(영상 2개·state·action)이 원본과 똑같이 읽힘, DataLoader action (8, 100, 6) 정상. 시험 사본은 지움.
- 시뮬 200개 결과: 시도 230 → 계획 통과 215 → **물리 성공 200/215 (93 %)**, 2시간 16분, 5.1 GB. 조건별 성공: 각도 <15° 88/97, 15~45° 67/71, >45° 45/47 / 시연 범위 84/93, 가장자리 53/57, 바깥 63/65. 실패 15개 중 9개는 막대를 놓지 못함(끝 높이 90~144 mm), 대부분 각도 <16°.
- 실행 중: 변환 `~/isaac_runs/convert200.log`(에피소드당 약 27 s) → 끝나면 `~/lerobot_runs/so101_act_real29x3_sim200_80k.sh`가 200개 확인 → merge(`~/lerobot_datasets/so101_real29x3_sim200`, 영상 이어 붙이기 끔 LOG-025) → A와 같은 설정(batch 8, seed 1000, lr 1e-5, chunk 100, 80k, save 20k)으로 학습. 로그 `~/lerobot_runs/so101_act_real29x3_sim200_80k.log`, 출력 `outputs/train/so101_act_real29x3_sim200_80k`. A는 2시간 26분.
- 남은 이슈: 같은 80k 스텝이라 실물 프레임을 보는 횟수는 A의 약 1/3(약 14번 vs 44번). 그리퍼 state 시뮬 5~6 % vs 실물 17 %는 그대로.
- 다음 할 일: 학습 끝나면 체크포인트를 노트북으로 → A와 같은 어려운 조건 세트로 B 평가(사용자 실행).
- 14:05 끝: 변환 200개·89,433프레임(1시간 42분) → merge 287개·133,323프레임(=14,630×3+89,433) → 학습 80k 2시간 29분, EXIT 0, 마지막 손실 0.067(A 0.054, B는 4.8 epoch vs A 43.8). 노트북 `C:\Users\Admin\lerobot_runs\so101_act_real29x3_sim200_80k\{080000,020000}\pretrained_model`(각 198 MB), 노트북에서 A·B 둘 다 불러오기 확인(51M, chunk 100, 입력 같음).
- 다음 할 일: 같은 세션에서 A·B를 5회씩 번갈아 어려운 세트 평가(07 문서 3.2의 6). 정책 이름 A `act80k`, B `mix80k`.

## [2026-12-21 23:00] 시뮬 생성기 넓히기 · 외형 맞추기 (by Claude, 데스크톱 SSH)
- 상태: 완료 (200개 결과는 12-22 09:30 항목)
- 한 일: 막대 각도 ±65°·가장자리·바깥까지 넓은 표본(`sample_spec(wide_frac)`, 기록기 기본 0.7) + 후보 계획 중 첫 통과(`plan_episode_best`) → 넓은 표본 45/48 통과(LOG-028). 외형: 팔 검정, 두 구역 테이프 검정(실물과 같음, 전에는 시작 구역 회색), 배경 벽·바닥, 에피소드마다 색·조명·정면 카메라(±20 mm, ±2°) 무작위(`cell_scene.Appearance`). 시험 3개 성공, 정면 밝기 위쪽 0.14~0.35·책상 0.53~0.72(실물 0.21·0.62).
- 23:40 쥐기 진단: 막대는 턱 면 사이에 바르게 쥐어짐(gripper_link x +2 mm), state만 5~6 % → 충돌 모양 차이로 두고 넘어감(LOG-022 추가). 손목 카메라: 실물과 견줘 초점 381 → **900 px**(화각 80° → 39°, 쥔 막대가 화면 폭 절반), 변환기에서 손목 영상 흐림 σ 1.5~4 px + 잡음 3. 기록기 manifest에 계획 시간·막대 각도·외형.
- 남은 이슈: 그리퍼 state 시뮬 5~6 % vs 실물 17 %(턱 간격 실측 필요). 실물 손목 카메라 화각·위치 미실측(900 px는 화면 비교로 정함). 실물 턱 끝은 회색·더 크게 보임.
- 23:55 시드 20개 시험: 시도 26 → 계획 통과 24 → 물리 성공 **20/24 (83 %)**, 15.5분(시연당 약 46 s). 조건별 성공: 각도 <15° 12/14, 15~45° 4/5, >45° 4/5 / 시연 범위 11/12, 가장자리 4/6, 바깥 5/6 — 어려운 조건에 몰린 실패 없음. 실패 4: 쥐기 전에 막대를 넘어뜨림 2, 옮기다 떨어뜨림 1, 놓지 못함 1(버림).
- **200개 생성 중** (데스크톱 `~/isaac_runs/so101_sim_raw`, 시드 10000~, 로그 `~/isaac_runs/sim200.log`, 예상 약 2.6시간, 시연당 약 28 MB → 약 5.6 GB, 남은 디스크 31 GB).
- 다음 할 일: 200개 끝나면 변환(`convert_scripted_to_lerobot.py`) → 실물:시뮬 비율 결정(사용자) → 합치기 → B 학습 80k.

## [2026-12-21 22:15] 다음 계획 — 어려운 조건 평가 → 실물 + 시뮬 (by Claude)
- 상태: 진행 중
- 결정(사용자, 왜·어떻게는 `docs/07_SO101_EVAL_REDESIGN.md`): 실물만 ACT가 기본 조건 14/14라 천장. 12-22에 A를 어려운 조건(막대 30°·60° 회전, 시작 구역 가장자리·바깥)에서 평가해 실패하는 조건을 찾고, 그 조건까지 넓힌 시뮬 200개로 B(실물 + 시뮬)를 학습해 같은 조건에서 비교한다. 셀은 그대로 두고 노트북만 가져감(테이프 표시, `--ref ..._2026-12-21_eval.png`).
- 다음 할 일 (시뮬, 데스크톱): 막대 각도·위치 범위를 어려운 조건까지 넓힘 → 팔 색·배경·조명 맞춤과 무작위화 → 쥐기 접촉(그리퍼 쥔 값 4 % vs 17 %) → 시드 20개로 성공률·시간 확인 → 200개 → 합치기(실물:시뮬 비율 결정) → B 학습.

## [2026-12-21 21:10] 실물 평가 세션 — 실물만 ACT 14/14 성공 (by Claude, 사용자 실행)
- 상태: 완료
- 22:00 결과: 사용자가 Goal 0 위험을 알고 첫 텔레옵을 12 V 잡고 실행(튐 보고 없음) → 평가. `rollout_eval_so101_bar_v1_act80k_run4` 15개 = 첫 시도 중단 1 + **성공 14/14**(95 % 78~100 %, 평균 14.1 s). 평가 데이터셋 이름은 `rollout_`로 시작해야 함(ROLLOUT 고침). 앞 실행 2개는 채팅 한글이 n·r·q 키로 잡혀 버려짐(LOG-027). 시연과 같은 조건이라 천장 → A/B 비교는 어려운 조건(막대 각도·위치·조명)에서 해야 함.
- 한 일: 사용자가 셀(구역·노트북)을 실측대로 세움, 팔로워 베이스 위치 안내(격자판 왼쪽 = 시작 구역 왼쪽 바깥 테이프 + 76 mm, 뒤 모서리 Y 88 mm). 팔로워가 COM12, 카메라 번호가 바뀜(0 = 손목, 1 = 노트북) → `ROLLOUT.md`에 확인 방법, `so101_preflight.py --wrist-index` 추가. 잘못된 번호로 `set`해 바뀐 노트북 카메라 밝기·채도를 되돌림. 손목 카메라 `set --index 0` [OK]. 정면 맞추기(`--index 1`) 8.8 px(NOT ALIGNED, 팔이 시작 자세가 아닐 때).
- 남은 이슈: 팔로워 Goal_Position이 12 V를 다시 넣어도 6개 모두 0 → 토크를 켜면 −180° 쪽으로 튈 수 있어 텔레옵·평가를 하지 않음(LOG-026).
- 다음 할 일: LOG-026 원인 확인(리더 원시값, STS3215 문서) → 안전한 토크 켜기 순서 → 실물만 ACT 30회.

## [2026-12-21 15:26] 시뮬 쥐기 마무리 · 시뮬 시연 자동 생성 시작 (by Claude, 데스크톱 SSH)
- 상태: 진행 중
- 15:35 정면 카메라: 기준 사진의 테이프 안쪽 모서리 6개 + 책상 앞 가장자리로 추정(`so101core/front_camera.py`) — 초점 590 px(수평 57°), 책상 좌표 (75, 594, 251) mm, 점 오차 3.1 px. Isaac 렌더(`isaac/render_front_check.py`)를 사진에 겹치니 테이프·책상 가장자리·팔 몸통이 몇 px 안에서 맞음 → 베이스 맞춤도 확인됨.
- 손목 카메라: 링크 +z가 광축, 화면 방향은 roll 0이 실물 구도(막대 세로, 턱 두 개 아래 좌우)와 같다. 그런데 실물은 막대(폭 2 cm)가 화면 폭의 절반 이상 → URDF 위치(손끝에서 약 10 cm)보다 훨씬 가깝거나 화각이 좁다. 정면 사진에서도 실물 마운트 브래킷이 시뮬과 반대쪽(왼쪽)에 보인다 → 실물 마운트·카메라 위치 사진·실측 필요(미확인).
- 16:30 생성기 1단계(`so101core/scripted.py`, 순수 numpy, 테스트 4개): 실물 29개 통계로 정한 규칙 시연 계획. 막대·놓는 곳·시작 자세·구간 길이를 무작위로 뽑고 IK(5관절, 위치 3 + 턱 방향 2)로 관절 목표를 만든다. 역변환(URDF → LeRobot deg·%)도 추가(왕복 테스트).
  고친 것: 높은 곳에서 쥘 때 기울기를 유지하면 wrist_flex 한계(108°) → 실물처럼 높이에 따라 턱을 수평 쪽으로, 들기는 위 80 + 바깥 20 mm, 놓으러 갈 때 낮게(놓는 높이 + 3 cm). 막대를 옮기며 돌리는 방향을 실물(+91°)대로 고정(짧은 쪽을 고르면 반대로 돌아 IK가 튐). 쥐기·놓기 IK 오차 2 mm 초과나 프레임당 8° 초과 계획은 버린다.
- 16:40 끝까지 한 번 통과: `isaac/record_scripted.py`(시드 1, 443프레임, 들림 9.5 cm, 목표에서 4 mm, 29 MB) → `tools/convert_scripted_to_lerobot.py`(실물 meta의 특징·작업 문장 복사) → `lerobot-edit-dataset merge`(LOG-025, 영상 이어 붙이기 끔) → DataLoader 배치 정상.
  눈에 띈 차이: 쥔 동안 그리퍼 state 시뮬 4 % vs 실물 17 % (LOG-022와 같은 문제), 정면 영상 평균 밝기 시뮬 0.81 vs 실물 0.43 → 200개 전에 조명·색 무작위화 필요. 시뮬 팔 추종 지연(손목 p95 6°)은 실물(5~6°)과 비슷.
- 다음: 실측(턱 간격·막대 무게·손목 카메라) 반영 → 쥐기 접촉 → 조명·색·카메라 무작위화 → 200개.
- 계획 변경(사용자): 오늘 밤은 셀 세팅·실측만. 시뮬 시연 200개를 먼저 만들고, 실물 평가는 나중에 "실물만 ACT"와 "실물+시뮬 ACT"를 같은 날 같은 세팅에서 번갈아 30회씩.
- 다음 단계: 실물 데이터셋 형식·LeRobot 데이터셋 합치기 방법 확인 → 정면 카메라 자세를 기준 사진에서 추정 → 시뮬 시연 1개로 끝까지(생성→변환→학습 로더) → 200개.
- 쥐기 판단 기준: 재생 통과 수가 아니라, 쥔 동안 시뮬 그리퍼 각도가 실물(약 17 %)에 가까워지는지. 턱 간격·막대 무게 실측을 받은 뒤 고친다.

## [2026-12-21] 실물 평가 세션을 12.21로 옮김 (by Claude, 노트북)
- 상태: 완료 (평가는 사용자가 저녁에 실행)
- 한 일: 12.11 평가를 하지 못해 빈 결과표를 `real_so101/eval/2026-12-21_act80k.csv`로 이름 바꿈. `ROLLOUT.md`, 집계 도구 예시, 테스트 경로 같이 고침.
- 다음 할 일: 저녁 셀 설치·평가 → 결과표 집계. 막대 무게, 턱 간격(닫힘·막대 쥠) 실측.

## [2026-12-16] README 최신화 (by Claude, 노트북)
- 상태: 완료
- 한 일: 12.04 이후 그대로였던 `README.md`를 지금 상태로 다시 썼다. 핵심 질문(실물만 vs 실물+시뮬 ACT), 진행 현황, P2 조건 4종 결과(`results/p2/*.jsonl`에서 직접 셈), 실물 SO-101(시연 29개·ACT 80k, 실물 평가는 아직), 시뮬 SO-101 셀(재생 24/29), TROUBLESHOOTING 예시, 실제 폴더 구조, 장비를 넣었다. SO-101 "미보유" 표기와 비어 있는 폴더 설명은 뺐다.
- 남은 이슈: `results/p2/report.md`는 아직 기본 조건만 있다(5단계 결과로 다시 만들어야 함). 실물 평가 결과가 나오면 README 3절을 채운다.

## [2026-12-11 10:20] 실물 평가 세션을 12.11로 옮김 (by Claude, 노트북)
- 상태: 완료 (평가는 사용자가 저녁에 실행)
- 한 일: 12.10 저녁 실물 평가를 하지 못해 빈 결과표를 `real_so101/eval/2026-12-11_act80k.csv`로 이름 바꿈. `ROLLOUT.md`, 집계 도구 예시, 테스트 경로도 같이 고침.
- 남은 이슈: 데스크톱이 꺼져 있어 Isaac 작업은 멈춤. 실물 평가는 노트북만으로 가능(모델 80k·20k 노트북에 있음).
- 다음 할 일: 저녁 평가 → 결과표 집계. 막대 무게·재질, 턱 간격(닫힘·막대 쥠) 실측.

## [2026-12-10 19:20] 시뮬 SO-101 시연 재생 29개 전체 (by Claude, 데스크톱 SSH)
- 상태: 진행 중 — **29개 중 24개 통과** (들림 ≥ 3 cm, 놓기 직전 위치 2 cm 안)
- 실패 5개: ep0은 4.9 cm 들었다가 막대가 빠짐. ep7·18·20·29는 11~18 cm 잘 들었지만 놓기 오차가 20~28 mm로 기준(20 mm)을 조금 넘음.
- 확인한 것: 쥔 뒤 5프레임에 막대 중심이 25 mm 넘게 올라가 있는 경우가 18/29개다(시작 20 mm). 그리퍼는 쥔 동안 전부 0.4° 이하로 닫혀 있다. 메시로는 2 cm 막대를 턱 면으로 쥐면 약 3°에서 멈춰야 한다. → 많은 재생이 막대를 턱 면 사이가 아니라 턱 끝 위에 얹거나 쐐기처럼 들고 있다. 그리퍼 눈금을 바꿔도(0 % = −19.5°, `--gripper-closed-deg`) 5개 중 3개 통과, 쥔 동안 −10°까지 닫혀 같은 현상 → 눈금이 아니라 턱 접촉 모양 문제로 보고, 마찰을 올려 덮지 않음.
- 다음 할 일: 쥐는 순간 막대·턱 접촉 위치 확인(턱 끝 곡면에서 막대가 위로 밀려 올라가는지), 실물 턱 간격 자 측정 결과 반영 → 시뮬 시연 자동 생성 설계.

## [2026-12-10 18:30] 시뮬 SO-101 시연 재생 ep0·ep1 (by Claude, 데스크톱 SSH)
- 상태: 진행 중 — **4/5 통과** (ep1 고침, ep0 남음)
- 한 일: 막대 높이 판정을 고정 턱 끝 기준으로(LOG-022 추가), 사진 찍을 때 물리 일시정지(LOG-023), `--snap-offsets`, 쥔 뒤 막대 기울기·잡은 높이 기록.
- 남은 이슈: ep0은 4.9 cm 들었다가 빠짐. 시뮬 그리퍼가 쥔 동안 −7.4°~0.4°로 실물(≈12.4°)보다 훨씬 닫혀, 막대를 턱 면으로 쥐지 못하고 턱 끝 위로 쐐기처럼 들고 있을 가능성(확인 중). 놓기 오차가 ep1·3·4 모두 13~14 mm로 2 cm 기준에 가깝다.
- 다음 할 일: 쥔 뒤 막대 높이 확인 → 그리퍼 눈금 민감도 시험 → 29개 전체 재생률.

## [2026-12-10 17:10] 시뮬 SO-101 셀 배치와 시연 재생 (by Claude, 노트북 + 데스크톱 SSH)
- 상태: 진행 중 — 셀·재생 도구는 동작, 재생 판정(5개 중 들림 ≥ 3 cm, 놓기 위치 2 cm 안)은 아직 통과 못 함
- 한 일: `so101core/cell.py`(책상↔월드 변환, 시연으로 베이스 맞춤, 막대 방향·쥔 중심·시작 자리), 테스트 13개. 막대 긴 축을 턱 방향으로 구하면(29개 평균) 두 점 맞춤 yaw와 3° 안에서 맞는다 → yaw는 확인됨. 베이스 원점은 책상 면 위 2.4 mm(메시 최저점). `isaac/asset.py`(변환·불러오기), `isaac/replay_demo.py`(책상·두 구역·막대·팔, state/action 재생, `--snap` 사진, `--probe` 정지 시험), `tools/export_trajectories.py`.
- 고친 것: LOG-021(콜라이더 convexHull → 분해), LOG-022(TCP가 고정 턱 면, 리더 추종 차이 → 팔은 state, 그리퍼 0 % = URDF −10°, 막대 시작 자리를 접근 경로에서). 정지 시험으로 턱 사이에 막대가 들어가 집혀 올라오는 것은 확인(ep0 32 mm, ep1 46 mm).
- 남은 이슈: 동적 재생에서 아직 못 집음(막대 시작 자리 추정), ep2는 정지 시험에서도 밀림. 그리퍼 각도 차(실물 22.5° vs 메시 13°)는 실물 턱 간격을 자로 재야 함. 막대 무게(가정 100 g)·재질 미확인. 팔 구동 상한 2.9 Nm는 가정.
- 재생 결과 (막대 시작 여유 0, 17:40): **3/5 통과** — ep2·3·4는 막대를 9~14 cm 들어 놓기 직전 위치 0.4~0.8 cm 안에 놓았고, 세 개 모두 끝 위치가 놓는 곳 안쪽(베이스 맞춤으로 옮긴 구역)이다. ep0은 턱이 막대 위에 얹혀 팔이 47 mm에서 멈췄고, ep1은 빈 곳을 닫았다(들림 1 cm). 쥐는 순간 시뮬 손끝이 실물보다 x로 8~27 mm 앞에 있다(접촉 때문인지 미확인).
- 다음 할 일: ep0·ep1 원인(막대 시작 자리 추정) → 29개 전체 재생률 → 시뮬 시연 자동 생성(규칙 기반) 설계.

## [2026-12-10 17:00] 시뮬 SO-101 — 손목 카메라 공식 마운트 판으로 전환 (by Claude, 노트북 + 데스크톱 SSH)
- 상태: 완료
- 한 일: 사용자 확인 — 실물 손목 카메라는 공식 출력 마운트. 시뮬 기본 URDF를 `so101_new_calib_camera.urdf`(팔은 같고 마운트·카메라 고정 link 2개만 더함)로 바꿨다(저장소 사본 추가, `make_wide_urdf`·`import_check` 기본값). `kinematics.link_pose`(아무 link 자세). Isaac 13자세 PASS: 손끝·카메라 link 위치 최대 0.68 mm, 회전 0.12°, 추종 최대 2.2°. 테스트 8개. 01 문서 결정 기록에 한 줄.
- 남은 이슈: `wrist_camera_link`의 어느 축이 보는 방향인지, 화각은 아직 모름 → 실물 손목 화면과 비교해 맞춘다.
- 다음 할 일: 셀 배치 → 시연 재생 → 카메라 2대.

## [2026-12-10 16:40] 시뮬 SO-101 셀 — 관절 한계 넓힘 (by Claude, 노트북 + 데스크톱 SSH)
- 상태: 완료
- 한 일 (LOG-020): 공식 URDF wrist_flex ±95°로는 시연 프레임 76 %(시작 자세 포함)를 못 낸다. 16:00 항목의 '대응이 Isaac에 그대로 쓰인다'는 한계 안 자세에서만 맞았다. 실물 캘리브레이션 범위로 넓힌 사본(`tools/make_wide_urdf.py` → `~/isaac_runs/so101_urdf/so101_new_calib_wide.urdf`)을 기본으로 쓰고, `import_check.py`에 한계 안·관절별 추종 오차 < 3° 판정을 더했다. 공식 URDF FAIL(wrist_flex −8.65°로 잘림), 넓힌 URDF PASS(0.59 mm, 0.10°, 추종 최대 1.7°). 테스트 7개.
- 남은 이슈: 넓힌 범위에서 링크끼리 겹치는지(자기 충돌)는 안 봤다(실물은 그 범위를 실제로 움직임).
- 다음 할 일: 16:00 항목과 같음 (셀 배치 → 시연 재생).

## [2026-12-10 16:00] 시뮬 SO-101 셀 2단계 — Isaac으로 불러오기와 정기구학 대조 (by Claude, 데스크톱 SSH)
- 상태: 완료
- 한 일: `sim_so101/isaac/import_check.py`. 공식 URDF(메시 있는 `~/tools/SO-ARM100`)를 Isaac 6.2 `URDFImporter`로 USD(`~/isaac_runs/so101_usd/`, Git 밖)로 바꾸고, `Physics=physx` 변형으로 불러온다(LOG-019). 0 자세·시연 3개의 쥔/놓기 자세·임의 5개 = 13자세에서 Isaac gripper_link와 `so101core` 정기구학 차이: 위치 최대 0.60 mm, 회전 0.10°, 관절 한계 차 1.2e-7 rad → PASS. 실물 deg → URDF rad 대응이 Isaac 관절에도 그대로 쓰인다.
- 남은 이슈: 구동 이득(800 Nm/rad, 40)에서 명령 대비 추종 오차가 놓기 자세에서 최대 8.8°(어느 관절인지 미확인) → 실물 서보에 맞춘 이득·최대 힘은 다음 단계. 그리퍼 0 % ↔ 턱 닫힘은 아직 화면으로 안 봤다.
- 다음 할 일: 셀 배치(책상, 두 구역, 4×2×18 cm 막대, 베이스 자리 = 1단계 맞춤값) → 시연 1개 관절 궤적 재생해 막대를 집는지 → 카메라 2대(노트북 정면·손목).

## [2026-12-10 15:30] 시뮬 SO-101 셀 1단계 — 공식 URDF와 실물 관절 대응 (by Claude, 노트북 + 데스크톱 SSH)
- 상태: 완료 (1단계), 다음은 Isaac 불러오기
- 한 일: 공식 `so101_new_calib.urdf`(SO-ARM100 `141aea7`, Apache-2.0)를 데스크톱 `~/tools/SO-ARM100`에 sparse clone하고 URDF만 `main_so101_cell/sim_so101/assets/so101/`에 넣었다. 이슈 #146은 정기구학에 영향 없음. `so101core/kinematics.py`(정기구학, deg↔rad, 평면 맞춤)와 테스트 6개. LeRobot DEGREES 0°는 범위 가운데라 관절마다 c(pan −4.09, lift 1.41, elbow 10.46, flex −1.14)를 뺀다. 시연 29개 쥔 순간 손끝 높이 표준편차는 부호 (+,+,+)에서 5.1 mm(다른 조합 15~76 mm), 놓기 직전 7.5 mm. pan +1(삼각형 돌림 방향). 두 점 맞춤으로 pan 축이 격자판 모서리 실측에서 약 20 mm. 전체 115개 통과.
- 남은 이슈: 쥔 곳→놓은 곳 거리 203 mm vs 구역 중심 260 mm(미확인). 그리퍼 0 %↔URDF 턱 각도, wrist_roll 부호 미검증. base_link 원점 높이 미실측. 손목 카메라가 공식 마운트(`so101_new_calib_camera.urdf`)와 같은지 사용자 확인 필요.
- 다음 할 일: 데스크톱 Isaac 6.2에서 URDF 불러오기(헤드리스), 시연 1개 관절 궤적 재생 → 셀(책상·구역·막대·카메라) 배치.

## [2026-12-10 오후] 실물 평가 결과 집계 스크립트 (by Claude, 노트북)
- 상태: 완료
- 한 일: `real_so101/tools/so101_eval_summary.py`를 만들었다. 결과표 CSV를 `p2core` `EpisodeRecord`로 바꿔 `summarize`·`to_markdown`을 그대로 쓴다(성공률, Wilson 95 % 구간, 들림, 실패 유형, 사이클). 그래서 시뮬과 같은 표가 나온다. 결과표가 2개 이상이면 Fisher 정확 검정(양측)으로 비교한다. `--dataset-root`를 주면 평가 데이터셋 에피소드 길이로 사이클 시간을 넣고, `--jsonl`이면 p2core jsonl로도 저장한다. 테스트 10개를 추가했다. Fisher 값은 분수 정확 계산과 맞췄다. 전체 109개 통과.
- 다음 할 일: 18시 평가 → 결과표 채우기 → 이 스크립트로 표 → 시뮬 SO-101 셀.

## [2026-12-10 10:50] 셀 재설치 준비 — 사진 실측 · rollout 명령 · 카메라 겹쳐 보기 (by Claude, 노트북)
- 상태: 완료 (18시 세션 준비 끝, 실행은 사용자)
- 한 일: 12.09 사진 15장(150 mm 자)으로 셀 배치를 쟀다. `main_so101_cell/real_so101/CELL_LAYOUT.md`, `camera_reference/cell_layout_2026-12-09.svg`. 축척은 사진마다 1 mm 눈금을 세어 구했다. 각 치수는 다른 사진과 맞춰 봤다. 시작 구역 앞 가장자리 Y는 두 경로(254, 249)가 5 mm 안에서 맞았다. 사진 원본은 넣지 않았다(와이파이 안내문).
- 한 일 2: `so101_preflight.py --follower-only`를 추가했다. 리더 대신 시연 첫 자세 범위와 비교한다. 범위는 29개 에피소드 첫 프레임의 최소~최대에 관절 ±10°, 그리퍼 ±5 %를 더했다. lerobot·카메라 import를 함수 안으로 옮겨, 판정 함수를 루트 `.venv`에서 테스트할 수 있게 했다. `tools/tests/test_so101_preflight.py`는 8개 통과했고, 전체 테스트는 99개 통과했다.
- 확인한 위험: LeRobot은 연결할 때 `configure()`에서 토크를 잠깐 껐다 켜고 Goal_Position은 쓰지 않는다. 그래서 토크가 꺼진 팔을 손으로 옮기면 옛 목표로 튄다. 시작 자세는 손이 아니라 리더 텔레옵(`--robot.disable_torque_on_disconnect=false`)으로 잡는다.
- 한 일 3: `tools/so101_camera_align.py`를 만들었다(`live`/`ref`/`selftest`). 기준 화면은 시연 29개 첫 프레임의 픽셀 중앙값(`camera_reference/front_ref_median_so101_bar_v1.png`)이고, 첫 자세가 평균에 가장 가까운 에피소드 25도 함께 넣었다. 책상 면(175행 아래)의 윤곽선을 세로·가로 선으로 나눠 좌우·위아래 어긋남(px)을 잰다. 녹화 화면 58장(첫·끝 프레임)은 모두 '맞음'으로 나왔다. lerobot 환경의 OpenCV는 headless라 창은 tkinter로 띄웠다. 실제 카메라(index 0)로 두 번 열고 닫아 봤다.
- 한 일 4 (LOG-017·018): 위상 상관 이동 안내는 1° 기울기·3 % 배율에서 틀린 방향을 냈다. 그래서 ECC(이동·회전·배율)로 바꿨다. 이제 추정을 기준에 적용해 실제로 줄 때만 안내한다. 합성 22가지는 모두 맞는 안내를 냈다. 녹화 화면 87장과 12.09 사진은 ALIGNED, 지금 빈 책상은 NO SCENE으로 나왔다. README에 쓰는 순서를 적었다.
- 한 일 5: `real_so101/ROLLOUT.md`에 세션 순서를 적었다. 셀·카메라 → 12 V 재인가·점검 → 텔레옵으로 시작 자세(`--robot.disable_torque_on_disconnect=false`) → `--follower-only` → 대화형 시험 3~5번 → episodic 30회(40 s, 리셋 20 s, `local/eval_so101_bar_v1_act80k`). 멈추는 방법별 동작과 `p2core` 실패 유형으로 쓴 판정 기준도 넣었다. 결과표 `real_so101/eval/2026-12-10_act80k.csv`. 세 명령(텔레옵·대화형·episodic)은 같은 CLI 파서로 설정 객체만 만들어 인자를 검사했다(하드웨어 연결 없음). 프리플라이트는 `_close()`로 닫아 토크를 건드리지 않는 것도 확인했다.
- 남은 이슈: 노트북을 실제로 옮기며 안내 방향을 확인하는 것은 18시 세션에서 한다(합성 시험에는 원근 효과가 없다). 80k는 학습 손실이 0에 가까워 과적합 가능성이 있다 → 이상하면 20k와 비교.
- 다음 할 일 (18시, 사용자 실행): `ROLLOUT.md` 1~7 → 결과표 채우기 → 다음 세션에서 결과 정리.

## [2026-12-10 확인] SO-101 실물 ACT 80k 학습 완료 · 체크포인트 노트북으로 (by Claude, 노트북)
- 상태: 완료
- 결과: 02:48 `EXIT=0`, 2시간 26분(9.1 step/s). 학습 loss 0.626(200) → 0.005(10K) → 0.002(20K) → 0.001(30K) → 0.000(40K~80K, 소수 셋째 자리). 검증 세트가 없어 과적합 여부는 실물 실행으로만 판단 가능.
- 노트북 복사: `C:\Users\Admin\lerobot_runs\so101_act_29ep_80k\{080000,020000}\pretrained_model`(각 198 MB). 노트북 GPU로 로드 확인: 51M 파라미터, chunk 100, 입력 state (6,)·front·wrist (3,480,640).
- 다음 할 일: 18시 전 `lerobot-rollout` 명령·안전 확인 사항, 노트북 카메라 기준 사진 겹쳐 맞추기 도구 준비 → 18~21시 셀 재설치·첫 실행(사용자). 80k가 이상하면 20k와 비교.

## [2026-12-10 00:35] P2 5단계 원본 결과 커밋 (by Claude, 데스크톱)
- 상태: 완료(원본 기록만) / 보고서·06 문서 갱신은 아직
- 한 일: `STEP5_DONE`을 확인하고 `results/p2/*_{lighting,distractors,unseen_placement}.jsonl` 6개(각 100회)를 커밋했다. 성공 수: 규칙 기반 조명 100 · 방해물 97 · 미지 배치 98 / ACT 조명 28 · 방해물 10 · 미지 배치 0.
- 다음 할 일: report 재생성 → 06 문서 9절 5단계·PROGRESS·인포그래픽 숫자 갱신 → 가림 측정(`occlusion_probe.py --n 100`).

## [2026-12-10 00:22] SO-101 실물 ACT 본 학습 80k 시작 (by Claude, 데스크톱)
- 상태: 진행 중 (tmux `so101_train`, 약 2.7시간 예상)
- 한 일: `~/lerobot_runs/so101_act_29ep_80k.sh`를 실행했다. 시험 학습과 같은 설정이고 `--steps=80000 --save_freq=20000 --log_freq=200`만 바꿨다. 출력은 `~/lerobot_runs/outputs/train/so101_act_29ep_80k`, 로그는 `~/lerobot_runs/so101_act_29ep_80k.log`. 끝나면 로그 끝에 `EXIT=` 줄이 찍힌다.
- 다음 할 일: 학습이 끝나면 `checkpoints/last/pretrained_model`을 노트북으로 옮긴다. 18~21시에는 셀을 다시 세우고, 사용자가 정책 첫 실행을 한다.

## [2026-12-09 23:55] SO-101 실물 ACT 시험 학습 200스텝 통과 (by Claude, 데스크톱)
- 상태: 완료
- 한 일: `lerobot-train --policy.type=act --dataset.repo_id=local/so101_bar_v1_29ep --dataset.root=~/lerobot_datasets/so101_bar_v1_29ep --steps=200 --batch_size=8 --num_workers=4 --seed=1000 --save_freq=200 --env_eval_freq=0`을 돌렸다(P2 시험 학습과 같은 설정). 출력은 `~/lerobot_runs/outputs/train/so101_act_smoke`, 로그는 `~/lerobot_runs/so101_act_smoke.log`. 종료 코드 0, 오류 0건.
- 결과: 전체 39.5 s, 안정 구간 `0.122 s/step`(8.2 step/s), `data_s 0.001`(AV1 디코딩이 병목이 아님), `mem_gb 3.72`, nvidia-smi 최대 5,199 MiB · GPU 97 %. loss `15.20 → 3.56`(step 50→200). 입력은 state (6,), front·wrist (3,480,640) 둘 다이고, 출력은 action (6,). 52M 파라미터. 체크포인트 저장 확인.
- 비교: P2(카메라 1대) 0.060 s/step의 약 2배다. 80k 스텝이면 약 2.7시간 걸린다.
- 다음 할 일: ACT 본 학습(tmux, 스텝 수 결정) → 체크포인트를 노트북으로.

## [2026-12-09 23:55] 에피소드 6을 뺀 사본 so101_bar_v1_29ep (by Claude, 데스크톱)
- 상태: 완료
- 한 일: `lerobot-edit-dataset --operation.type delete_episodes --operation.episode_indices "[6]"`(LeRobot 0.7.1)로 `~/lerobot_datasets/so101_bar_v1_29ep`를 만들었다(189 MB). 원본 `so101_bar_v1`은 그대로 두었다. 결과는 29에피소드 · 14,630프레임(15,138 − 에피소드 6의 508)이다.
- 검증: 원본에서 6번을 뺀 길이 목록이 사본과 같다. 원본 0·5·7·15·29번과 사본 0·5·6·14·28번의 처음·가운데·끝 프레임을 비교했더니 state·action이 같고, front·wrist 영상 픽셀 차이가 0이며, 번호도 다시 매겨졌다.
- 다음 할 일: 시험 학습(속도·VRAM·AV1 디코딩) → ACT 본 학습. `--dataset.repo_id=local/so101_bar_v1_29ep --dataset.root=~/lerobot_datasets/so101_bar_v1_29ep`.

## [2026-12-09 23:55] SO-101 실물 시연 데이터셋 배치·로드 확인 (by Claude, 데스크톱)
- 상태: 완료
- 한 일: `so101_bar_v1`(zip, 다운로드 폴더)을 `~/lerobot_datasets/so101_bar_v1`로 옮겼다. `LeRobotDataset` 로드 통과: v3.0, 30에피소드 · 15,138프레임 · 30 fps, 카메라 `front`·`wrist` 각 `(3,480,640)` AV1, `observation.state`/`action` `(6,)` float32(관절 위치, 그리퍼 0.86~82.7), 태스크 1개 "Pick up the bar and place it on the marked spot". 원본 zip은 다운로드 폴더에 백업으로 둔다.
- 다음 할 일: 12.10 계획(아래 21:45 항목)대로 에피소드 6을 뺀 사본 → 시험 학습 → ACT 본 학습(`--dataset.root`로 로컬 지정).

## [2026-12-09 21:45] 결정: 실물 30 vs 실물 30 + 시뮬 200 · 내일(12.10) 계획 (by Claude, 노트북)
- 상태: 결정 기록 완료
- 결정(사용자): 실물 시연은 30개(29개 사용)로 확정. 로봇은 18~21시만 쓸 수 있고 테이프를 떼야 해서 같은 구도로 더 모을 수 없다 → AGENTS 2절·01 문서 5절·PROGRESS 갱신. 셀은 매번 측정값·기준 사진으로 다시 세운다.
- 오늘 치우기 전에 할 것(사용자): 위에서 본 사진(줄자 포함), 팔로워 받침 중심 기준으로 시작 구역·놓을 곳·노트북 렌즈 위치와 높이, 옆에서 본 노트북 각도 사진 → 재설치와 Isaac 셀 카메라 배치에 쓴다.
- 확인: 노트북 `lerobot` 환경 torch 2.15 + CUDA 사용 가능(RTX 4070 Laptop) → 정책 실행은 노트북에서(팔이 노트북 USB에 붙어 있음). LeRobot 0.7.1 정책 실행 도구는 `lerobot-rollout`(`lerobot-record`는 수집 전용).
- 넘김: 데이터셋을 `C:\Users\Admin\Desktop\so101_bar_v1.zip`(195 MB)으로 묶어 사용자가 구글 드라이브에 올림(21:55). 셀 측정 사진(150 mm 자 포함)은 사용자 휴대폰에 있음, 드라이브에 함께 올리기로 함. 압축 항목 대조는 못 했음 → 데스크톱에서 풀어 `LeRobotDataset`으로 30개·15,138프레임 확인.
- 내일 계획: 18시 전(데스크톱, SSH) 데이터셋 받기 → 에피소드 6 뺀 사본 → 짧은 시험 학습(속도·VRAM·AV1 디코딩) → ACT 본 학습(tmux) → 체크포인트를 노트북으로. 18~21시 셀 재설치(측정값·기준 사진 겹쳐 맞추기) → 정책 첫 실행 3~5회(사용자 실행) → 실물 평가 30회 녹화.

## [2026-12-09 21:35] SO-101 본 시연 so101_bar_v1 2차 20개 — 30개로 오늘 마침 (by Claude, 노트북 · 실행은 사용자)
- 상태: 완료 (30개 녹화, 29개 사용 가능)
- 데이터: `C:\Users\Admin\lerobot_datasets\so101_bar_v1`(저장소 밖, 195 MB) — 30개·15,138프레임. 2차 20개(10~29번) 리셋 10 s, 29.97 Hz, 예산 초과 틱 0, 전부 시작 구역 → 놓을 곳 성공(장면 확인), 손 찍힘 없음. 시연 길이가 연습으로 줄어듦(초반 23~29 s → 끝 11~13 s).
- 결정(사용자): 오늘은 30개에서 멈춘다. 50개까지 더 모을지는 29개로 ACT 시험 학습·실물 시험을 해 보고 정한다(같은 조건이면 `--resume=true`로 이어 붙일 수 있음).
- 다음 할 일: 데이터셋을 데스크톱으로 복사 → 에피소드 6을 뺀 사본(`lerobot-edit-dataset delete_episodes`) → 실물 ACT 시험 학습(데스크톱). 셀 재설치 때는 기준 구도 사진·테이프 자리로 맞춘다.

## [2026-12-09 21:20] SO-101 본 시연 so101_bar_v1 1차 10개 (by Claude, 노트북 · 실행은 사용자)
- 상태: 진행 중 (10/50)
- 데이터: `C:\Users\Admin\lerobot_datasets\so101_bar_v1`(저장소 밖) — 대비 32, 기준 구도. 10개·6,090프레임, 15.7~29.0 s(평균 20.3 s), 29.97 Hz, 예산 초과 틱 0. 10개 모두 놓을 곳에서 끝남(장면 확인).
- 문제: 에피소드 6이 막대를 되돌리기 전에 시작돼 0~4 s에 손이 찍힘 → 나중에 빼고 1개 더 찍는다(LOG-016). 카메라 구도는 10개 모두 기준과 같음.
- 다음 할 일 (사용자 결정): 리셋 20 → 10 s, 20개씩 2번(두 번째는 21개 = 빠지는 1개 보충) → 에피소드 6을 뺀 사본 만들기.

## [2026-12-09 21:10] SO-101 손목 카메라 대비 고정 (by Claude, 노트북)
- 상태: 완료
- 한 일: 손목 카메라가 뿌연 원인 측정 — 과노출이 아님(녹화 289장 p95 206~207, 포화 0 %), 노출·게인 수동 조절 불가(DSHOW -1). 대비 28/32/36/40 비교 → **32 채택**(포화 0 %, 36부터 29 %). 새 도구 `real_so101/tools/so101_camera.py`(set/check), `so101_preflight.py`에 카메라 확인 추가(`--no-camera`). ENV_LOCK 손목 카메라 행, TROUBLESHOOTING LOG-015, 비교 사진 `docs/media/photos/2026-12-09_wrist_cam_contrast_sweep.jpg`.
- 확인: `check` NG(28) → `set` → `check` OK(p95 238). 새 프로세스로 다시 열어도 값 유지. 시작 전 점검 전체 실행 — 카메라 통과, 팔은 NG(텔레옵 뒤 처짐·shoulder_lift 옛 목표 55° → 다음 시작 때 12 V 재인가).
- 남은 이슈: USB 재연결·재부팅 뒤 값 유지 미확인 → 세션마다 `set`.
- 다음 할 일: 본 시연 50개 — 새 데이터셋 이름, 기준 구도 확인 → 12 V 재인가 → `so101_camera.py set` → 시작 전 점검 [OK] → 녹화.

## [2026-12-09 20:47] SO-101 시험 녹화 so101_bar_test2 — 집어 옮기기 2개 성공 (by Claude, 노트북 · 실행은 사용자)
- 상태: 완료 (3개 목표 중 2개)
- 데이터: `C:\Users\Admin\lerobot_datasets\so101_bar_test2`(저장소 밖) — 새 캘리브레이션·기준 구도(`real_so101/camera_reference/front_2026-12-09.jpg`). 에피소드 0 = 24.5 s, 1 = 23.7 s(1,444프레임), 둘 다 막대를 집어 놓을 곳에 놓음(프레임 확인). 29.96 Hz, 틱 작업 평균 7.5 ms. 시작 전 점검 [OK] 후 손목 돌진 없음.
- 3번째가 프레임 0개로 끝나 오류 → 저장 중에 → 키가 눌린 것(LOG-012에 코드 근거 추가).
- 포트폴리오: `docs/media/gifs/2026-12-09_so101_first_pick_place_front_wrist.gif`(4.4 MB, 10 s), `docs/media/photos/2026-12-09_so101_pick_place_sequence.jpg`.
- 결정(20:55, 사용자): 고정 카메라는 **노트북 내장**으로 본 시연 50개까지 간다(웹캠 구매 안 함, 01 문서 5절 기록). 손목 카메라 노출은 DSHOW에서 노출·게인 값이 -1(OpenCV로 못 읽음), 밝기만 113 — 조정 가능 여부 미확인.
- 다음 할 일: (선택) 손목 카메라 노출 조정 방법 확인 → 본 시연 50개(`so101_bar_v1` 같은 새 이름, 기준 구도 사진으로 맞춘 뒤).

## [2026-12-09 20:40] SO-101 손목 돌진 원인 확인 · 운용 규칙 (by Claude, 노트북 · 실행은 사용자)
- 상태: 완료(운용으로 해결) / 혼 재조립 보류
- 한 일: 재캘리브레이션 뒤 시작할 때마다 손목이 기구 끝으로 돌진(2회) → 읽기 전용 측정으로 엔코더 경계(원시 0↔4095)가 가운데 왼쪽 약 87°, 동작 범위 안임을 확인. 가운데에서 12 V 재인가 후 텔레옵 정상(59.7 Hz). 시작 전 점검 `so101_preflight.py`(두 팔 차이·손목 ±60°·온도·옛 목표), 실시간 표시 `so101_diag.py encoder` 추가. **사고**: Claude가 만든 목표 쓰기 도구가 토크를 켜 손목이 움직임(STS3215는 목표 쓰기 = 토크 켜짐) → 사용자가 12 V를 뽑아 멈춤, 도구 삭제. 상세 TROUBLESHOOTING LOG-013·014.
- 다음 할 일: 노트북 카메라 구도 다시 맞추기 → `so101_bar_test2` 시험 녹화. 나중에 혼 재조립(사진으로 나사 위치 확인).

## [2026-12-09 20:02] SO-101 두 팔 재캘리브레이션 — 손목 회전 기준을 가운데로 (by Claude, 노트북 · 실행은 사용자)
- 상태: 완료
- 원인: 이어 녹화 중 팔로워 손목이 멈추고 wrist_roll 48 °C → 손목 0°가 왼쪽 기구 끝이라 ±180° 경계가 동작 범위 안에 있었음(TROUBLESHOOTING LOG-013). 읽기 전용 실시간 표시로 두 손목을 가운데에 맞춘 뒤 다시 캘리브레이션.
- 결과: 두 팔 범위 정상, 서보 레지스터 = JSON 확인. 저장소 백업 `real_so101/calibration/` 갱신. 이전 데이터 `so101_bar_test`(2개)는 손목 기준이 달라 새 데이터와 섞지 않음.
- 다음 할 일: 새 데이터셋 이름으로 시험 녹화 2~3개(60 s).

## [2026-12-09 19:31] SO-101 시험 녹화 — 에피소드 2개 저장 (by Claude, 노트북 · 실행은 사용자)
- 상태: 완료 (3개 목표 중 2개)
- 데이터: `C:\Users\Admin\lerobot_datasets\so101_bar_test`(저장소 밖, hub 업로드 안 함), LeRobot v3.0 형식, 30 fps, 에피소드 0 = 899프레임(30.0 s, 시간 초과로 끝남), 1 = 196프레임(6.5 s, 불완전). 특징 `observation.state`·`action` (6,), `observation.images.front`·`wrist` (3,480,640). 영상 AV1(front 7.9 MB, wrist 5.4 MB). 녹화 루프 29.96 Hz, 틱 작업 평균 8.5 ms.
- 관찰: ① 30 s 안에 놓기까지 못 끝냄(28 s에 막대를 들고 이동 중) → 에피소드 시간 45~60 s 필요 ② 손목 화면이 흰 테이블에서 과노출, 막대 윤곽이 흐림 ③ 시작 프레임에 손목 카메라가 노트북 화면을, 전체 화면 위쪽에 사람 몸이 찍힘.
- 문제: 토크 시간 초과·폴더 중복·빈 에피소드 오류 → TROUBLESHOOTING LOG-012.
- 다음 할 일: 에피소드 시간 늘려 `--resume=true`로 이어 녹화, 손목 카메라 노출 확인.

## [2026-12-09 19:12] SO-101 카메라 2대 텔레옵 — 집었다 놓기 성공 (by Claude, 노트북 · 실행은 사용자)
- 상태: 완료
- 구성: 손목 카메라(index 1, 그리퍼 장착) + 노트북 내장(index 0, 임시 고정 카메라), 640×480·30 fps, `--display_data=true`(Rerun). 물체 = 4 × 2 × 18 cm 막대.
- 측정: 111.6 s, 실효 58.93 Hz, 틱 작업 평균 5.9 ms·최악 9.5 ms, 예산 초과 0%. 끝 무렵 elbow_flex 목표 114.5° → 101.8°로 잘림 반복(LOG-006과 같은 현상, 미확인).
- 문제: Rerun 뷰어를 못 찾음 → `conda activate lerobot` 후 해결(TROUBLESHOOTING LOG-011). 손목 카메라 확인은 LOG-010.
- 다음 할 일: `lerobot-record`로 시험 녹화 3~5개(로컬 저장, hub 업로드 안 함).

## [2026-12-09] SO-101 카메라 확인 — 손목 카메라였음 (by Claude, 노트북)
- 상태: 완료(인식) / 장착·구도는 사용자 진행
- 한 일: `lerobot-find-cameras opencv` → index 0 = 노트북 내장, **index 1 = USB 2.0 PC Cam**(640×480 YUY2, fps 0.0으로 보고). 고정 카메라로 놓고 찍었더니 서보만 가깝게 보임 → 사용자 확인 결과 케이스 없는 기판형에 나사 고정, 그리퍼에 장착 가능 → **손목 카메라**. `ENV_LOCK.md`·`AGENTS.md` 2절 반영. 내장 카메라 사진(사용자 얼굴)은 지움.
- 의미: 시뮬 ACT 실패 원인 가설(탑뷰 가림)을 손목 카메라가 직접 보완. LeRobot 표준 구성(고정 1 + 손목 1)을 맞추려면 고정 카메라 1대가 더 필요.
- 실물 물체: 직사각형 막대 4 × 2 × 18 cm(사용자 보유) → 옆으로 눕혀 2 cm 폭을 잡는 안 추천, 시뮬 물체도 이 크기로 맞출 예정.
- 다음 할 일: 손목 카메라 그리퍼 장착(전원 끈 상태, 사용자) → 케이블이 wrist_roll 회전에 걸리지 않는지 확인 → 손목 화면 촬영. 고정 카메라 구매 여부는 사용자 결정.

## [2026-12-09] 트러블슈팅 문서·포트폴리오 미디어 폴더 + 규칙 (by Claude, 노트북)
- 상태: 완료
- 한 일: `docs/TROUBLESHOOTING.md` 신설(LOG-001~009: 전제 오류, 전원, 보드 불량, 캘리브레이션 2건, 텔레옵 팔꿈치, Windows 환경 2건, ACT 잡기 실패). `docs/media/`(photos·gifs, README 목록·이름·크기 규칙) 신설. `AGENTS.md` 4절에 두 기록을 필수 규칙으로 추가.
- 다음 할 일: USB 카메라(`USB 2.0 PC Cam`, 인식됨) → `lerobot-find-cameras` → 구도. 실물 블록은 직사각형 블록 후보(크기 확인 후 시뮬 블록도 맞춤).

## [2026-12-09 17:05] 진행 현황 인포그래픽 갱신 (by Claude, 데스크톱)
- 상태: 완료
- 한 일: `docs/images/progress_2026-12-09.png`를 만들었다(원본 HTML `docs/images/src/`, Firefox 헤드리스로 렌더). P2 85%(4단계 완료, 5단계 5/6), 조건별 성공률 막대, 실패 원인 요약, P5 첫 텔레옵을 반영했다. ACT 미지 배치는 "실행 중"으로 표시했다.
- 다음 할 일: ACT 미지 배치 결과가 나오면 HTML 숫자를 고쳐 다시 렌더한다.

## [2026-12-09 14:50] 전역 규칙 공용화 — 보류 (by Claude, 데스크톱)
- 상태: 보류 (사용자 결정)
- 한 일: 비공개 저장소 `Kimsoohyeun/claude-global`(README + 자리 표시 파일)만 남겨 두었다. 프로젝트 `CLAUDE.md`·`MACBOOK_CONTINUE.md` 변경과 데스크톱 `~/.claude/CLAUDE.md` 연결은 되돌렸다.
- 다시 할 때: claude-global README 절차를 따른다.

## [2026-12-09 14:30] 탑뷰 가림 측정 도구 준비 (by Claude, 데스크톱)
- 상태: 완료(도구) / 측정 100회는 5단계 끝난 뒤
- 한 일: `isaac/occlusion_probe.py` — 규칙 기반 궤적으로 평가 시드를 돌리며 instance_id_segmentation으로 블록이 보이는 픽셀 비율을 30 Hz로 잰다(홈 자세 = 100%). 출력은 `results/p2/analysis/`(report.py가 `results/p2/*.jsonl`을 평가 기록으로 읽으므로 하위 폴더). `p2core/occlusion_report.py`(+테스트 6개) — ACT 기록과 시드로 맞춰 블라인드 시간·y의 상관과 3분위 구간별 성공률을 낸다.
- 시험 2시드: 둘 다 닫기 시작(1.7~1.8 s)보다 약 1 s 앞선 0.6~0.7 s부터 블록 0% → 시연에서도 잡는 장면은 카메라에 한 번도 안 찍힌다.
- 다음 할 일: 5단계(tmux `p2_step5`) 끝나면 `occlusion_probe.py --headless --n 100` 실행(약 20분) → `occlusion_report.py` → 분석 문서 갱신.

## [2026-12-09 13:50] P2 5단계 실행 시작 + ACT 실패 원인 분석 (by Claude, 데스크톱)
- 상태: 진행 중 (5단계 실행은 백그라운드)
- 5단계: tmux `p2_step5`에서 `~/isaac_runs/run_step5.sh`를 실행 중이다. 규칙 기반으로 조명·방해물·미지 배치를 돌린 뒤, ACT 서버를 띄워 같은 세 조건을 돌린다. 각 100회, 에피소드당 약 11 s. 진행 상황은 `~/isaac_runs/step5_status.log`에 남고, 끝나면 `STEP5_DONE`이 찍힌다. 방해물 장면은 실행 전에 2회 시험해 통과했다. 실행 중에는 `results/p2/*_{lighting,distractors,unseen_placement}.jsonl`이 계속 바뀌므로, 끝나기 전에는 커밋하지 않는다.
- 분석 결과는 `results/p2/act_base_failure_analysis.md`에 정리했다. 시연 분포 치우침 가설은 기각했다(y 구간별 시연 71/71/58으로 고르고, 가장 가까운 시연까지의 거리는 성공·실패 모두 0.36 cm). 탑뷰 가림 가설이 유력하다(잡기 구간 1~3.5 s 동안 손목이 블록을 완전히 덮음, 그림 `docs/images/p2_act_fail_seed1000015.jpg`). 가림 가설은 아직 확인하지 않았다.
- 다음 할 일: 5단계가 끝나면 report를 다시 만들고 06 문서 9절 5단계를 갱신한다. 그다음 가림 가설을 확인한다(성공 에피소드 프레임 저장, 손목 카메라 실험).

## [2026-12-09 12:40] P2 4단계 완료 — ACT 기본 조건 100회 50/100 (by Claude, 데스크톱)
- 상태: 완료
- 결과: ACT(`p2_act_block_200_80k`, 080000 체크포인트) **50/100 (95% 40~60%)** vs 규칙 기반 100/100. 실패 50개 **전부 GRASP_MISS**, 들어 올린 50개는 모두 성공(평균 6.0 s, 규칙 6.6 s보다 빠름). 같은 시드 McNemar: 규칙만 성공 50, ACT만 성공 0, p=1.8e-15. 추론 1.38 ms. 표 `results/p2/report.md`, 기록 `results/p2/act_base.jsonl`.
- 실패 분석(관찰, 원인 미확인): 블록 y(트레이 반대쪽 +, 트레이 쪽 −)에 따라 차이 — y > +2 cm 23/29(79%), ±2 cm 14/34, y < −2 cm 13/37(35%). x·yaw 구간별로는 뚜렷한 차이 없음. 실패 GIF: 팔이 블록 근처까지 갔다가 잡지 않고 트레이로 이동(시연 궤적 암기형). 실패 GIF `~/isaac_runs/p2_eval_media/act_base/`.
- 실행: tmux `p2_act_eval`에서 `~/isaac_runs/run_act_eval.sh`(서버 + 평가, 저장소 밖). 06 문서 9절 4단계 ✅, `PROGRESS`.
- 다음 할 일: ① 실패 원인 가설 확인(트레이 쪽 블록에서 탑뷰 가림? 시연 분포?) — 손목 카메라·시연 수·체크포인트 비교는 06 문서 8절 결정 3 / 5-② 데이터 양 실험 후보 ② 5단계 나머지 조건(lighting, distractors, unseen_placement) 규칙 기반 + ACT.

## [2026-12-08] SO-101 캘리브레이션 백업 · 진단 도구 (by Claude, 노트북)
- 상태: 완료
- 한 일: `main_so101_cell/real_so101/` 신설 — `calibration/`(LeRobot 캐시와 같은 구조로 `follower_arm.json`·`leader_arm.json` 복사, 원본과 동일 확인), `tools/so101_diag.py`(읽기 전용 `scan`·`voltage`·`link`, 포트만 닫아 토크 쓰기 없음), `README.md`(장비 표, 매일 시작 순서, 다시 캘리브레이션할 때, 증상별 점검). 실행 확인: `--help`, `voltage COM6` → 6.2 V. 저장소 테스트 85개 통과.
- 남은 이슈: Git Bash에서는 한글 출력이 깨져 보임(cp949) — PowerShell에서는 정상. 새로 캘리브레이션하면 백업도 다시 복사해 커밋.
- 다음 할 일: 카메라 연결(`lerobot-find-cameras`) → 실물 셀 배치 → `lerobot-record` 시험 녹화.

## [2026-12-08 19:48] SO-101 첫 텔레옵 성공 (by Claude, 노트북 · 실행은 사용자)
- 상태: 완료
- 명령(사용자 실행): `lerobot-teleoperate --robot.type=so101_follower --robot.port=COM7 --robot.id=follower_arm --robot.max_relative_target=10 --teleop.type=so101_leader --teleop.port=COM6 --teleop.id=leader_arm`
- 측정(LeRobot 요약): 68.8 s, 4,101틱, 실제 **59.6 Hz**(목표 60), 틱당 작업 평균 3.2 ms·최악 4.9 ms(읽기 1.05 / 리더 1.01 / 쓰기 1.11 ms), 예산 초과 0%.
- 관찰: 끝 무렵 elbow_flex 목표 113.7°가 매 틱 101.5°로 잘림(`max_relative_target` 10°) → 팔로워 팔꿈치가 따라가지 못한 자세(팔로워 범위 끝 또는 하중) 추정, 미확인.
- 다음 할 일: 카메라 연결·`lerobot-find-cameras` → 실물 셀 배치 → `lerobot-record`로 시연 수집 시험.

## [2026-12-08] Waveshare 보드 `5B3D042175` 불량 판정 → 교체 보드로 해결 (by Claude, 노트북)
- 상태: 완료 — 다른 보드 `5B3D046653`(COM7)에서 팔로워 모터 6개 응답·12.1 V, 리더는 `5B61034266`(COM6)·6.2 V. 두 팔 동시 연결 가능 → 텔레옵 준비 완료(사용자 실행).
- 점검: 점퍼 위치를 정상 보드와 같게 + 점퍼 캡 교환 + 서보 커넥터 반대 자리 → 세 경우 모두 19.2k~1M 무응답. 같은 시각 정상 보드 `5B61034266`은 모터 6개 응답. USB 쪽 CH343은 인식됨 → 서보 신호·전원 쪽 회로 문제로 판단.
- 영향: 캘리브레이션은 두 팔 모두 끝났지만 텔레옵(두 팔 동시 연결)은 보드 2개가 있어야 가능.
- 다음 할 일: 사용자 — 보드 교체 요청(Waveshare Bus Servo Adapter (A)). 그동안 시뮬(P2 ACT 평가, SO-101 URDF Isaac 셀).

## [2026-12-08] SO-101 팔로워·리더 캘리브레이션 완료 (by Claude, 노트북)
- 상태: 완료 (텔레옵은 보드 2개 필요 → 대기)
- 리더(흰 팔, 정상 보드 COM6, 6.1~6.2 V 확인 후): `--teleop.type=so101_leader --teleop.id=leader_arm` 정상 — pan 985~3008, lift 957~3167, elbow 794~2649, wrist_flex 897~3240, wrist_roll 0~4095, gripper 2033~3499. 파일 `~/.cache/huggingface/lerobot/calibration/teleoperators/so_leader/leader_arm.json`(노트북).
- 한 일: 정상 보드(`5B61034266`, COM6) + 12 V로 `lerobot-calibrate --robot.type=so101_follower --robot.id=follower_arm`. 첫 시도는 4번 모터 토크 켜기 시간 초과(읽기 200/200은 정상 → 일시적), 두 번째는 기준 자세가 가운데가 아니라 lift·elbow·wrist_flex 범위가 0~4095로 넘어감 → 기준 자세(위팔 수직, 아래팔 수평, 손목 일직선)로 다시 해서 정상: pan 809~3304, lift 802~3045, elbow 867~2948, wrist_flex 748~3164, wrist_roll 0~4095(전체 회전 관절), gripper 2014~3099. 파일 `~/.cache/huggingface/lerobot/calibration/robots/so_follower/follower_arm.json`(노트북).
- 남은 이슈: 보드 `5B3D042175` 무응답 미해결. 캘리브레이션 파일은 노트북에만 있음(다른 PC에서 쓰려면 복사).
- 다음 할 일: 문제 보드 `5B3D042175` 해결(점퍼·캡 교환·다른 커넥터, 안 되면 교체) → 보드 2개로 텔레옵(사용자 실행).

## [2026-12-08] SO-101 팔로워 무응답 원인 — Waveshare 보드 1개 문제 (by Claude, 노트북)
- 상태: 진행 중 (사용자 하드웨어 점검)
- 증상: `lerobot-calibrate --robot.type=so101_follower` → "Missing motor IDs 1~6, found {}".
- 확인 (읽기 전용 스캔·전압 읽기, 팔 움직임 없음): 보드 `5B61034266`은 리더에 꽂았을 때도, 팔로워(12 V)로 바꿔 꽂았을 때도 1 Mbaud에서 ID 1~6(모델 777 = STS3215) 응답, 팔로워에서 전압 12.2 V. 보드 `5B3D042175`은 어느 팔에 꽂아도 19.2k~1M 모든 속도에서 무응답 → **팔·어댑터·드라이버가 아니라 보드 `5B3D042175`(또는 그 점퍼·커넥터) 문제.**
- 남은 이슈: ENV_LOCK의 보드↔팔 표는 바꿔 꽂기 전 기준. 리더는 ID 1~6 이미 설정됨(`setup-motors` 불필요).
- 다음 할 일: 문제 보드 점퍼를 정상 보드와 같게, 다른 3핀 커넥터 시도, 점퍼 캡 교환 → 그래도 안 되면 보드 교체 요청. 그동안 정상 보드로 팔로워·리더 캘리브레이션을 하나씩 진행 가능.

## [2026-12-08] 노트북(Windows) LeRobot 설치 — SO-101 실물 연결 준비 (by Claude, 노트북)
- 상태: 완료 (팔 연결 전)
- 한 일: conda 환경 `lerobot`(conda-forge만, Python 3.12, ffmpeg 9.1) + PyTorch 2.15.0+cu132(CUDA True) + LeRobot 0.7.1 소스(데스크톱과 같은 커밋) `[feetech,core_scripts]` → `lerobot-find-port`·`calibrate`·`teleoperate`·`record` 실행 파일 확인. `ENV_LOCK.md` 1절에 기록.
- 확인한 하드웨어: 어댑터 **12 V 5 A = 팔로워(검은 팔)**, **6 V 3 A = 리더(흰 팔)** — 바꿔 꽂지 않기. 점퍼 위치(B = USB)는 사진으로 확정 못 해 사용자 확인 대기.
- 주의: `lerobot-find-port`는 `--help`를 받지 않고 바로 대화형으로 실행된다(EOF로 종료, 장치 없음).
- 포트 확인 (USB 하나씩 빼서): 팔로워 = 시리얼 `5B3D042175`(COM5), 리더 = 시리얼 `5B61034266`(COM6). `ENV_LOCK.md` 1절.
- 다음 할 일: 점퍼 B 확인 → 어댑터 연결(12 V 팔로워 / 6 V 리더) → 캘리브레이션(사용자가 팔을 잡고).

## [2026-12-08 18:49] 실물 = SO-101 확인 → 계획 문서 전제 수정 (by Claude, 노트북)
- 상태: 완료
- 결정 (사용자): 실물은 개인이 출력·조립한 **SO-101 리더·팔로워 세트**(사진 확인: 흰 리더 손잡이·트리거, 검은 팔로워, Waveshare Bus Servo Adapter (A), 어댑터 2개 중 하나 "팔로워암" 라벨, 클램프 2, USB 카메라). **A안 유지** — 시뮬도 공식 SO-101 URDF, 핵심 질문 "실물 50 vs 실물 50 + 시뮬 200". **개인 단독 프로젝트.**
- 바꾼 파일: `AGENTS.md` 2절(전제·주 결과·우선순위 P2 > P5 > P1 > P3 > P4), `docs/01`(제목·전제·아키텍처 그림·로드맵 P5·(4) 표·결정 기록), `docs/06` 8절 결정 1·변경 기록, `PROGRESS.md`(P5 🟡, 장비), `P5_CUSTOM_ARM_FIRST_DAY.md` 맨 위에 "전제 틀림" 표시(파일은 남김).
- 남은 이슈: 어댑터 2개 전압 라벨 미확인(보드가 입력 전압을 그대로 서보로 넘김 → 바꿔 꽂지 않기), 점퍼 B(USB) 위치 확인. 공식 new_calib URDF 이슈 #146. 데스크톱 ACT 80k는 건드리지 않음.
- 다음 할 일: 노트북 LeRobot 설치 → `lerobot-find-port` → 캘리브레이션(사용자가 팔을 잡고) → 텔레옵(사용자 실행). 데스크톱 — ACT 80k 완료 확인 → 100회 평가.

## [2026-12-08 17:38] P2 4단계 — ACT 80,000스텝 본 학습 시작 (by Gemini)
- 상태: 진행 중 (데스크톱 tmux `p2_act_80k` 실행 중, 예상 소요 ~1시간 20분 → ~19:00 완료 예정)
- 한 일 / 바꾼 파일: 데스크톱 `lerobot-train` 로컬 데이터셋 옵션(`--dataset.root`, `--env_eval_freq=0`) 확인 및 200스텝 스모크 학습 통과(28초, `0.060 s/step`, `16.7 step/s`, `mem_gb=2.09`, loss `4.807 → 3.547`, 체크포인트 저장 확인). 이어서 80,000스텝 본 학습 시작(`~/lerobot_runs/outputs/train/p2_act_block_200_80k`, `--save_freq=20000`, GPU 93%, VRAM 3,022 MiB).
- 다음 할 일: 학습 완료(`ACT_80K_ALL_OK`) 확인 → `act_server.py` + `evaluate.py --method act --condition base` 100회 평가 → `p2core/report.py`로 `rule_oracle` vs `act` McNemar 비교.

## [2026-12-08 17:25] P2 3단계 완료 — 성공 시연 200개 수집·LeRobot 데이터셋 변환 및 검증 (by Gemini)
- 상태: 완료
- 한 일 / 바꾼 파일: 데스크톱 tmux `p2_demos_200` 정상 종료(`DEMOS_200_ALL_OK`). 성공 시연 200에피소드 · 40,598프레임(30 fps, AV1 MP4, 132 MB)을 `~/lerobot_datasets/p2_franka_block_200`에 생성 완료. `LeRobotDataset` 로드 검증 통과(`observation.images.top` `(3,480,640)`, `observation.state`/`action` `(8,)`, `last_ep=199`, 그리퍼 0.0104~0.0404 m). `docs/06_P2_EXPERIMENT_DESIGN.md` 9절 3단계 ✅, `PROGRESS.md` 갱신.
- 다음 할 일: P2 4단계 — 데스크톱 `lerobot-train`으로 P2 ACT 학습(2k 시험 학습으로 속도·VRAM 확인 → 80k 본 학습, tmux) → `act_server.py` + `evaluate.py --method act --condition base` 100회 평가.

## [2026-12-08 16:12] P5 실물 셀 1단계 — ESP32 센서 읽기 전용 스케치·안전 배선·MQTT 파서 작성 (by Gemini)
- 상태: 완료 (실물 ESP32 업로드·센서 동작은 사용자가 배선 점검 후 직접 검증)
- 한 일 / 바꾼 파일: `main_so101_cell/cell_esp32/` 신설 — `README.md`(E18-D80NK 3.3V 출력 전압 사전 측정 경고, 핀 배치, MQTT 스키마, Arduino IDE 업로드 절차), `esp32_sensors_readonly/esp32_sensors_readonly.ino`(서보/PWM 출력 없는 100% 읽기 전용, E18-D80NK 디바운스 + VL53L0X mm 읽기 + 시리얼/MQTT JSON), `secrets.example.h`, `.gitignore`(`secrets.h` 추가), `sensor_schema.py` + 테스트 `test_sensor_schema.py`.
- 다음 할 일: 데스크톱 `p2_demos_200` 시연 200개 수집 완료 확인 → P2 3단계 마무리 → P2 4단계 ACT 학습.

## [2026-12-08 16:05] P2 결과 비교·McNemar 리포트 스크립트 구현 (by Gemini)
- 상태: 완료
- 한 일 / 바꾼 파일: `p2core/report.py` + 테스트 `test_report.py`(`results/p2/*.jsonl` 자동 집계, `*_repro.jsonl` 제외, 4조건 성공률 매트릭스·실패 유형 상세 표·기준 방식 대비 같은 시드 McNemar 정확 검정 표 자동 생성). 실제 `results/p2`에서 실행 확인(`rule_oracle` base 100/100 출력).
- 다음 할 일: 데스크톱 `p2_demos_200` 수집 완료 대기(그사이 P5 ESP32 센서 읽기 스케치 초안 가능).

## [2026-12-08 15:56] P2 5단계 준비 — 방해물(distractors) 조건 장면·판정 연동 구현 (by Gemini)
- 상태: 구현 완료 (Isaac 실행 검증은 200개 수집 종료 후)
- 한 일 / 바꾼 파일: `config/p2.yaml`(방해물 색상·풀 크기 3), `isaac/scene.py`(`build(with_distractors=True)` 시 `disc`·`washer`·`rod` 각 3개 풀을 카메라 밖 대기 선반에 생성, `apply_episode`에서 활성 방해물 배치·미사용분 회수), `isaac/episode_runner.py`(활성 방해물 궤적 기록 → `judge_episode(..., distractor_xyz=...)`로 `WRONG_OBJECT` 판정 연동), `isaac/evaluate.py`(`--condition distractors` 활성화).
- 남은 이슈: 데스크톱 `p2_demos_200` 실행 중이라 Isaac 방해물 장면 실행 검증은 수집 종료 후 수행 (미검증).
- 다음 할 일: ① 데스크톱 `p2_demos_200` 완료 확인 → 3단계 마무리 ② P2 4단계 ACT 학습·평가 ③ 5단계 나머지 조건(`lighting`, `distractors`, `unseen_placement`) 평가.

## [2026-12-08 15:52] P2 4단계 준비 — ACT 추론 서버·Isaac 평가 연동 구현 (by Gemini)
- 상태: 진행 중 (데스크톱 시연 200개 수집 완료 대기)
- 한 일 / 바꾼 파일: `p2core/act_protocol.py` + 테스트 `test_act_protocol.py`(로컬 TCP 바이너리 프로토콜), `act_server.py`(conda `lerobot` 환경에서 LeRobot 0.7.1 `ACTPolicy` + `make_pre_post_processors` GPU 추론·지연 ms 측정), `isaac/act_policy.py`(30 Hz 클라이언트), `isaac/episode_runner.py`·`evaluate.py`(`--method act`, `--policy-ckpt`, 성공 시 조기 종료 지원). `rule_oracle` 경로는 변경 없음.
- 다음 할 일: ① 데스크톱 `p2_demos_200` 완료 확인 → `LeRobotDataset` 검증 → 06 문서 9절 3단계 ✅ ② `lerobot-train`으로 P2 ACT 학습(2k 시험 학습 후 80k 본 학습) ③ `act_server.py` + `evaluate.py --method act --condition base` 100회 평가.

## [2026-12-08 15:34] Antigravity 전용 규칙 `GEMINI.md` 추가 (by Gemini)
- 상태: 완료
- 한 일 / 바꾼 파일: `GEMINI.md` 신설 (`AGENTS.md` 참조, 도구 승인 요약 한국어 고정, 토큰·할당량 잔여 80%/50%/20% 알림 규칙). 데스크톱 tmux `p2_demos_200` 시연 200개 수집은 백그라운드 계속 진행 중.
- 다음 할 일: 데스크톱 `p2_demos_200` 완료 확인 → P2 3단계 마무리 및 4단계 ACT 학습.

## [2026-12-08 15:28] P2 3단계 진행 — 5개 연기 시험 통과 · 시연 200개 본 수집 tmux 실행 중 (by Gemini)
- 상태: 진행 중
- 한 일 / 바꾼 파일: 데스크톱 `pytest` 79/79 통과. 5개 연기 시험(`record_demos.py` → `convert_to_lerobot.py`) 통과 — 5에피소드(1,018프레임, 30 fps, AV1 MP4), `LeRobotDataset` 로드 검증 완료(`observation.images.top` `(3,480,640)` `[0,1]`, `observation.state`·`action` `(8,)` float32, 그리퍼 0.0104~0.0400 m). 데스크톱 tmux `p2_demos_200`에서 200개 본 수집 → LeRobot 변환(`~/lerobot_datasets/p2_franka_block_200`, 로그 `~/isaac_runs/p2_demos_200.log`) 실행 시작 (~60~70분 예상).
- 남은 이슈: `lerobot-dataset-viz` 실행 시 `rerun-sdk` 미설치(`pip install 'lerobot[viz]'` 필요). 무작위화 적용 시 일부 시드에서 `TIMEOUT` 발생하나 `judge_episode`가 자동 필터링하여 성공 에피소드만 저장.
- 다음 할 일: ① `p2_demos_200` 완료 확인(`DEMOS_200_ALL_OK`) → `LeRobotDataset` 검증 + 필요 시 `rerun-sdk` 설치해 시각화 확인 → 06 문서 9절 3단계 ✅ ② P2 4단계 ACT 학습(`lerobot-train`) → 기본 조건 100회 평가.

## [2026-12-08 12:58] P2 3단계 진행 — 시연 수집·LeRobot 변환 스크립트 구현 및 연기 시험 (by Gemini)
- 상태: 진행 중
- 한 일 / 바꾼 파일: `config/p2.yaml`(`demo_collection` 절), 순수 모듈 `p2core/demo_format.py` + 테스트 `test_demo_format.py`, 데스크톱 수집기 `isaac/record_demos.py`(학습 시드 0~ · 30 Hz · 궤적 소폭 무작위화 · 성공 에피소드만 `.npz` 저장 · 중단 재개 지원), `convert_to_lerobot.py`(conda `lerobot` 환경에서 LeRobot 0.7.1 데이터셋 생성).
- 다음 할 일: ① 데스크톱 pytest + 5개 연기 시험(`record_demos.py` → `convert_to_lerobot.py` → `lerobot-dataset-viz`) 검증 ② 통과하면 tmux에서 200개 본 수집 → LeRobot 변환.

## [2026-12-08 12:53] P2 2단계 완료 — 규칙 기반 ①-a 100/100 + 재현성 10/10 일치 (by Gemini)
- 상태: 완료
- 한 일 / 바꾼 파일: 데스크톱 `--repro 10`(시드 1000000~1000009 × 2회, 225 s) 완료 → **10/10 완전 일치** (`differing_seeds: []`). `results/p2/rule_oracle_base_repro.jsonl`, `results/p2/rule_oracle_base_repro_summary.json` 수집, `docs/06_P2_EXPERIMENT_DESIGN.md` 9절 2단계 ✅·`PROGRESS.md` 갱신.
- 다음 할 일: P2 3단계 — 시연 200개 수집(`isaac/record_demos.py`, 학습 시드 0~ + 접근 높이·경유점 소폭 무작위화) → LeRobot 0.7.1 형식 변환(`convert_to_lerobot.py`, `lerobot` conda 환경 분리) → `lerobot-dataset-viz` 확인.

## [2026-12-08 12:48] P2 2단계 — 규칙 기반 ①-a 기본 조건 100/100 달성 · 재현성 시험 실행 중 (by Gemini)
- 상태: 진행 중
- 한 일 / 바꾼 파일: 데스크톱 `evaluate.py --headless --method rule_oracle --condition base` 완료 확인 → **100/100** (95% 구간 96%~100%, 잡기 100/100, 실패 0, 평균 사이클 6.6 s, 총 1089 s). `results/p2/rule_oracle_base.jsonl` 수집 및 `docs/06_P2_EXPERIMENT_DESIGN.md` 9절 2단계·`PROGRESS.md` 갱신. 데스크톱 tmux `p2_repro`에서 `--repro 10`(시드 10개 × 2회, 로그 `~/isaac_runs/eval_rule_base_repro.log`) 실행 시작.
- 다음 할 일: ① `--repro 10` 완료 후 `_repro_summary.json` 확인·문서 반영 및 P2 2단계 완료 처리 ② 3단계(시연 200개 → LeRobot 형식 `record_demos.py`) 설계·구현.

## [2026-12-08 12:50] 인계 — 규칙 기반 100회 평가 실행 중 (by Claude → Gemini, 한도 임박)
- 상태: 진행 중
- 실행 중: 데스크톱에서 `evaluate.py --method rule_oracle --condition base` (평가 시드 100개, ~11 s/에피소드). 로그 `~/isaac_runs/eval_rule_base.log`, 결과 `results/p2/rule_oracle_base.jsonl`(에피소드마다 갱신, **아직 커밋 안 함**), 실패 GIF `~/isaac_runs/p2_eval_media/`. 46/100까지 전부 성공. Claude 세션이 끝나면 이 프로세스도 끊길 수 있음 → `ps aux | grep evaluate.py`로 확인, 끊겼으면 아래 명령으로 다시(tmux 안에서).
  `cd ~/isaac_runs && ~/miniforge3/envs/isaacsim/bin/python ~/Project/main_so101_cell/sim_p2/isaac/evaluate.py --headless --method rule_oracle --condition base`
- 다음 할 일: ① 100회 끝나면 jsonl의 요약 표(로그 끝 `[eval] summary`)를 06 문서 9절 2단계·`PROGRESS`에 적고 jsonl 커밋. ② 재현성: 같은 명령에 `--repro 10` (시드 10개 × 2회) → `_repro_summary.json`. ③ 90% 이상이면 3단계(시연 200개 → LeRobot 형식).
- Isaac 명령은 저장소 밖(`~/isaac_runs`)에서 실행. `git add`는 파일을 지정해서(Isaac 덤프 `ucode.elf` 사고 재발 방지).

## [2026-12-08] P2 2단계 진행 — 규칙 기반 ①-a 첫 성공 (by Claude, 데스크톱 원격)
- 상태: 진행 중
- 한 일: `isaac/rule_policy.py`(Isaac 6.2 예제 `PickPlaceController` + cuMotion RMPflow + 손가락 관절 그리퍼를 우리 장면에 연결, block yaw를 ±45°로 접어 잡기 방향), `isaac/episode_runner.py`(시드 → 실행 → 궤적 → `judge`), `isaac/try_rule.py`, `config/p2.yaml` `episode`·`rule_policy` 절. 시드 0~4 **5/5 성공**, 트레이 중심 오차 < 1 mm, 에피소드 6.6 s(벽시계 ~12 s).
- 트러블슈팅: ① 잡기 지점을 부품 중심(4 mm)에 두면 손가락 끝이 테이블에 닿아 9.1 mm에서 하강 멈춤. ② 10 mm면 손가락 끝이 테이블 마찰에 걸려 간격 49 mm에서 못 닫힘 → **12 mm**(`grasp_z_offset_m` 0.008). ③ 예제 `gripper_dwell` 0.2 s면 손가락이 다 닫히기 전에 "완료" 판정(Franka 설정 속도 허용치 0.1 m/s > 실제 손가락 속도) → 0.6 s.
- 다음 할 일: `isaac/evaluate.py` → 기본 조건 평가 시드 100회(목표 90% 이상) + 재현성(시드 10개 × 2회).

## [2026-12-08 01:10] P2 1단계 — Isaac 장면 구성 완료 (by Claude, 데스크톱 원격)
- 상태: 완료
- 한 일 / 바꾼 파일: `sim_p2/isaac/scene.py`(P2Scene: 빈 장면 + 테이블·트레이 벽 4개·Franka(6.2 예제와 같은 에셋·변형·기본 자세)·block STL 강체(PLA 밀도, convexHull)·DistantLight+DomeLight·RtxCamera 640×480 탑뷰), `isaac/check_scene.py`, `config/p2.yaml`, 순수 모듈 `p2core/stl_mesh.py`·`geometry.py` + 테스트 7개(총 76 통과). 06 문서 9절 1단계 ✅·변경 기록, `PROGRESS`.
- 결과: 헤드리스 장면 준비 10 s. 같은 시드 2회 위치 차 0.4 mm·이미지 평균 차 0.33/255, 다른 시드 최소 1.04 cm, 조명 조건에서 그림자·색온도 변화 확인. 스크린샷 `~/isaac_runs/p2_scene_check/`(저장소 밖).
- 트러블슈팅: ① `default stage` 템플릿의 기본 조명이 겹쳐 과노출 → `empty` 템플릿 + 조명 직접. ② 부품을 0.5 mm 띄워 놓으면 착지 때 ~1 mm 미끄러짐 → 2 mm. ③ 부품 초기 위치가 월드 원점이면 로봇 받침과 겹침 → 영역 A 중심에서 시작.
- 남은 이슈: 방해물 조건은 장면에 아직 없음(`NotImplementedError`). 홈 자세의 로봇 팔이 화면 아래쪽(테이블 x < −0.17 m)을 가림 — 미지 배치 띠(−0.15 m까지)는 보임. 카메라 화각 60°는 가정.
- 다음 할 일: P2 2단계 — 규칙 기반 ①-a(정답 자세) 상태 기계 + 평가 스크립트. IK는 6.2 권장 `RmpFlowController`(cuMotion) 또는 예제 `pick_place` 컨트롤러를 먼저 확인.

## [2026-12-08 00:10] 원격(맥북 SSH) 동작 점검 (by Claude, 데스크톱)
- 상태: 완료
- 결과: 맥북 → Tailscale SSH 접속 정상. GPU 4070 Ti SUPER·드라이버 620.73.04 정상(유휴 461 MiB, 39℃), `/` 여유 159 GB, RAM 가용 27 GB, 절전 masked 유지, 시계 NTP 동기화. conda `lerobot`: LeRobot 0.7.1·torch 2.15.0+cu132 CUDA 행렬곱 정상. 루트 `.venv` pytest 69개 통과. **Isaac Sim 헤드리스 연기 시험**(`~/isaac_runs/smoke_headless.py`, 저장소 밖): 앱 시작 10.8 s, 바닥+큐브 물리 120스텝에서 큐브 1.000→0.025 m 낙하, 종료 코드 0, 총 114 s(장면 준비가 대부분 — 원인 미확인, 첫 에셋 로딩 추정).
- 남은 이슈: 스트리밍으로 화면 보기는 미검증. 이 Claude 세션은 tmux 밖에서 실행 중.
- 다음 할 일: P2 1단계 — Isaac에 Franka + block + 트레이 장면 구성(06 문서 9절), 헤드리스로 원격 진행 가능.

## [2026-12-07 22:30] 듀얼부팅 마무리 확인 (by Claude, 데스크톱)
- 상태: 완료
- 한 일 / 바꾼 파일: 사용자 확인 — Windows 부팅 정상, 시계 틀어짐 해결. `PROGRESS.md`, `docs/03` 듀얼부팅 체크.
- 다음 할 일: Isaac pip 설치 완료 → 데스크톱 앞에서 EULA·첫 GUI 실행·호환성 검사. ACT 학습 끝나면 50회 평가 ×2.

## [2026-12-07 22:20] 결정: 개인 포트폴리오와 팀 과제 분리 (by Claude, 데스크톱)
- 상태: 완료
- 한 일 / 바꾼 파일: 사용자 결정 — 이 저장소는 개인 포트폴리오(A안)로 진행, 팀 과제는 별도. `docs/01` 결정 기록, `PROGRESS.md` 4절·Team 행.
- 남은 이슈: ACT 80k 학습(12%, 23:45 전후 종료 예상)·Isaac 설치는 그대로 진행 중(건드리지 않음).
- 다음 할 일: 위 항목과 같음.

## [2026-12-08 00:00] P1 ACT 학습·평가 완료 (by Claude, 데스크톱)
- 상태: 완료
- 결과: 80k 학습 1h28m. 중간 평가 38→56→58→70%. 단독 50회: 내 ACT 68% (34/50), 사전학습 70% (35/50), 같은 시드 쌍 비교 McNemar p=1.0 → 공식 예제 재현 성공. `P1_LEROBOT_ACT.md` 결과 절·6단계 표, `PROGRESS`.
- 실수 정정: Isaac 실행 때 저장소 루트에 생긴 CUDA 덤프 `ucode.elf`가 `git add -A`로 커밋 2개(348c53f, b282f19)에 섞여 들어감 → 추적 해제 + `.gitignore`. 이력에는 남음(비밀 아님, 225 KB). 앞으로 `git add`는 파일 지정.
- 다음 할 일: P2 1단계 — Isaac에 Franka + block + 트레이 장면 구성(06 문서 9절). Isaac 명령은 저장소 밖 폴더에서 실행.

## [2026-12-07 22:05] 데스크톱 세팅 일괄 — LeRobot 설치·ACT 학습 시작 (by Claude, 데스크톱)
- 상태: 완료
- 한 일 / 바꾼 파일: Miniforge `~/miniforge3` + conda `lerobot`(py3.12, ffmpeg) + LeRobot 0.7.1 소스 `~/tools/lerobot` `[aloha,training]`, `MUJOCO_GL=egl`. 사전학습 ACT 연기 시험 7/10, 2k 시험 학습 0.060 s/step·VRAM 3.1 GB. `ENV_LOCK` 2절, `P1_LEROBOT_ACT.md`(실행 결과, `training` 추가 필요), `PROGRESS`.
- 루트 `.venv`: apt `python3.12-venv` 없이 conda `lerobot`의 Python 3.12.16으로 생성 → 테스트 69개 통과, `build_stl.py` 재생성 결과 git 차이 없음.
- 노트북 SSH 키: 사용자가 직접 등록(12.07).
- Isaac Sim 6.2 pip 설치 완료 — conda `isaacsim`(py3.12.16, 24 GB) + torch 2.11.0+cu130(CUDA True) + `isaacsim[all,extscache]==6.2.0.0`. 호환성 검사(사용자 실행): 빨간 항목 없음, 주황 = RAM 33.56 GB·저장 공간 172 GB·CPU governor powersave. 첫 GUI 실행(`isaacsim isaacsim.exp.full`) 사용자 확인 완료. 공식 테스트 드라이버 595.58.03 ≠ 설치 620.73.04, RAM 31 GiB(최소 32 GB) 경계.
- 다음 할 일: 학습 끝나면(`tmux attach -t act`, 로그 `~/lerobot_runs/act_tc_80k.log`) 절차서 5단계 50회 평가 + 사전학습 50회 → 6단계 표. 그 뒤 Isaac Sim 6.2 설치.

## [2026-12-07] 실물 팔 전제 변경 반영 — A안 (by Claude, 노트북)
- 상태: 완료
- 결정 (사용자): 실물 = **개인 제작 팔**(SO-101 아님, URDF 없음, 제작자 문의 불가, ~12.14부터 사용 가능) → **A안**: 현장 실측으로 URDF 작성 → Isaac 셀과 실물 셀을 같은 판정 코드로 시뮬 100회 ↔ 실물 30회. Franka는 파이프라인 검증·대안(B안). 문제는 현장에서 같이 해결.
- 한 일 / 바꾼 파일: `AGENTS.md` 2절(전제·주 결과·주변 장치·우선순위 P2 > P1 > P5 > P3 > P4), `docs/01`(로드맵 P5 12.14~, (4) 표 제목, 결정 기록 2건), `docs/06` 8절 결정 1·변경 기록, `PROGRESS.md`(P5 행·장비), 새 절차서 `docs/procedures/P5_CUSTOM_ARM_FIRST_DAY.md`(사진·서보 종류 가리기·치수·읽기 전용 통신·안전·FK 실측 검증).
- 아두이노 부품(12.07 수령): 우노 R3 호환, NodeMCU-ESP32, E18-D80NK, VL53L0X V2, SG90×3, MG90S×1 (DC 모터 없음 → 벨트 대신 경사 슈트 + 서보 게이트).
- 남은 이슈: 서보 외부 5V 전원 유무, E18-D80NK 출력 전압(ESP32 3.3V 입력) 측정 전 직결 금지. README·HANDOFF_CONTEXT의 "SO-101 보유" 표기는 아직 틀림. 서브 트윈 보류·π0.5 제외 제안은 사용자 결정 전이라 반영 안 함.
- 다음 할 일: 사용자 — 부품·슈트 출력, ~12.14 팔 첫날 점검(P5 절차서). 에이전트 — 데스크톱 켜지면 P1, ESP32 셀 스케치(센서 읽기부터).

## [2026-12-07] P2 p2core 순수 모듈 (by Claude, 노트북)
- 상태: 완료
- 한 일 / 바꾼 파일: `main_so101_cell/sim_p2/` — `p2core/episode.py`(시드→부품 자세·조명·방해물, 용도별 난수 흐름 분리로 같은 시드면 조건이 달라도 목표 자세 동일), `judge.py`(궤적 (T,3+) → 성공/실패 6종), `records.py`(jsonl, 모르는 키 거부), `metrics.py`(Wilson, McNemar 정확 검정, 요약 표), `conftest.py`, 테스트 44개(전체 69개 통과). `requirements.txt`에 numpy 2.5.5 명시. 06 문서 3절 판정 순서 수정(GRASP_MISS가 PUSHED_AWAY를 가리던 문제), 9절 0단계 완료.
- 남은 이슈: 임계값은 아직 모듈 상수 — Isaac 코드 만들 때 `config/p2.yaml`로. 작업 영역 크기·미지 배치 띠가 Franka 도달 범위 안인지 장면에서 확인 필요.
- 다음 할 일: 데스크톱 켜지면 키 등록 → LeRobot 절차서. P2 1단계(장면 구성)는 Isaac 설치 후.

## [2026-12-07] P2 실험 설계 문서 (by Claude, 노트북)
- 상태: 완료
- 한 일 / 바꾼 파일: `docs/06_P2_EXPERIMENT_DESIGN.md` — 과업(Franka, block → 트레이, 탑뷰 60 cm 640×480, 30 s), 성공 3조건 + 실패 유형 6종(코드 판정), 시드 분리(학습 0~99,999 / 평가 1,000,000~1,000,099, 전 방식 공통), 조건 4종(학습은 기본만), 규칙 기반 oracle/비전 분리, ACT 시연 200개, 지표(Wilson 95% 구간, McNemar), jsonl 기록, `sim_p2/p2core` 순수 모듈 구조, 단계별 완료 기준. PROGRESS·03·01 링크.
- 결정: 시뮬 로봇 **Franka 확정**(사용자, 12.07) — SO-101 모델은 P2 결과 뒤 재실험. 01 결정 기록 반영.
- 남은 이슈: Isaac IK·STL 가져오기·LeRobot 데이터셋 API는 설치 후 확인 필요.
- 다음 할 일: 노트북에서 가능 — `p2core`(시드·판정·지표) + 테스트(06 문서 9절 0단계).

## [2026-12-07] 노트북 SSH 키 · P3 부품 STL (by Claude, 노트북)
- 상태: 완료
- 한 일 / 바꾼 파일: 노트북 SSH 키 생성(`~/.ssh/id_ed25519`, ed25519, 암호 없음, 주석 `laptop`) + `~/.ssh/config`에 `Host desktop`(HostName `desktop`, User `sh`). 공개키: `ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIFR+A/j+Qqz3NFim1JbzbyEa4rAaJNTcGYgNmjrcVR+3 laptop`. P3 — `main_so101_cell/cad_parts/`(parts.py 형상 정의, build_stl.py, tests 25개, README 출력 안내), `stl/` 10종 생성(전부 watertight). 루트 `.venv` + `requirements.txt`(manifold3d 3.5.5, trimesh 5.2.2, pytest 9.2.0), CLAUDE.md 설치·실행·테스트 채움.
- 결정: 크기는 M2PJ 규격 그대로(사용자 선택), 두께 8 mm(깊이 카메라·그리퍼 고려), BLOCK 불량은 오목 V홈(모서리 절단은 볼록이라 M2PJ가 못 잡음).
- 남은 이슈: 노트북 공개키를 데스크톱 `~/.ssh/authorized_keys`에 등록(맥북 경유) — 데스크톱 켜진 뒤.
- 다음 할 일: 사용자 — 집에서 부품 출력(README 권장 개수), 데스크톱 전원 확인. 에이전트 — 데스크톱 켜지면 키 등록 → LeRobot 절차서 1~3단계.

## [2026-12-07] LeRobot + ACT 절차서 작성 (by Claude, 노트북)
- 상태: 완료 (실행은 데스크톱 켜진 뒤)
- 상황: 데스크톱이 꺼져 있고(Tailscale offline, 1일 전) 원격 전원도 안 켜짐 → 사용자가 귀가 후 스마트플러그 확인. 오늘 노트북 키 등록은 못 함.
- 한 일 / 바꾼 파일: `docs/procedures/P1_LEROBOT_ACT.md` 작성 — Miniforge·conda(py3.12)·ffmpeg·`pip install -e ".[aloha]"`, `MUJOCO_GL=egl`, 사전학습 ACT 연기 시험(10회) → 2k 스텝 시험 학습(VRAM·속도) → 80k 본 학습(tmux) → 50회 평가, 결과 표. 03·PROGRESS 링크.
- 남은 이슈: **현재 LeRobot 문서에 ALOHA+ACT의 `lerobot-train`/`lerobot-eval` 명령이 없음** → 모델 카드의 예전 명령을 새 CLI로 옮김, 실행 전 `--help`로 인자 검증 필요. 사전학습 모델(예전 버전) 호환성, ALOHA의 `MUJOCO_GL=egl` 동작도 미확인. 기준선: 공식 사전학습 ACT 83.0%(500회, 80k 스텝, A100 약 1h45m).
- 다음 할 일: 데스크톱 켜지면 — 노트북 키 등록(맥북 경유) → 이 절차서 1~3단계.

## [2026-12-05 04:56] 원격 접속 1~5단계 완료 (맥북 기준) (by Claude)
- 상태: 완료 (노트북만 남음)
- 한 일 / 바꾼 파일: 사용자가 `sudo reboot`(04:53 부팅) → 데스크톱 로그인 없이 맥북에서 `ssh desktop` 접속 성공(04:54, Tailscale IP 경유). 이 Claude 세션도 맥북 SSH로 실행 중. 비밀번호 거부·ufw 활성화는 앞 항목. `PROGRESS.md` 갱신.
- gh 토큰: 재부팅 후 SSH만으로는 키링이 잠겨 push 실패 → `gh auth login --insecure-storage`로 `~/.config/gh/hosts.yml`(600) 저장(사용자 실행 04:59), push 확인.
- 절전: 사용자 세션은 자동 절전 꺼짐(화면만 5분 뒤 꺼짐). 로그인 화면(GDM)은 기본 20분 절전이라 `sleep/suspend/hibernate/hybrid-sleep.target` mask(사용자 실행, 4개 masked 확인).
- 정전: BIOS 자동 켜짐은 설정 안 함(사용자 결정) — 사용자가 휴대폰 앱으로 원격 전원 켜기 가능.
- 남은 이슈: ufw 규칙 내용은 sudo 필요로 Claude 미확인(접속 성공으로 간접 확인).
- 다음 할 일: 월요일(12-07) 노트북 키를 맥북 경유로 등록. 다음 세션 — **LeRobot 설치 + ACT 공식 sim 예제 학습→평가 먼저**(Isaac 불필요, SSH로 가능, P1 완료 기준), 그다음 Isaac Sim 6.2(데스크톱 앞에서), ROS 2 Jazzy(P2 연결 시).

## [2026-12-05] 원격 접속 5단계·재부팅 테스트 (맥북 기준) (by Claude)
- 상태: 완료 (위 항목)
- 한 일 / 바꾼 파일: 결정 — 노트북은 학교에 있어 **월요일(12-07)에 연결**, 오늘은 맥북만 되면 완료로 본다. 데스크톱 `tailscaled`·`ssh.socket` 부팅 시 자동 시작(enabled) 확인.
- 남은 이슈: 5단계 뒤에는 비밀번호 로그인이 막히므로 노트북 키는 `ssh-copy-id`가 아니라 **맥북 경유로 등록**(`ssh desktop "cat >> ~/.ssh/authorized_keys"`에 노트북 공개키 붙여 넣기).
- 진행: 5단계 앞부분 완료 — `10-no-password.conf` 적용, 서버가 `publickey`만 제시함을 확인(04:42 적용, Claude 확인).
- 진행: ufw 활성화(`ENABLED=yes`, 규칙 04:52 저장, 사용자 실행). 규칙 내용은 sudo가 필요해 Claude 미확인. 맥북↔데스크톱 Tailscale direct 연결 active.
- 다음 할 일: 사용자 — 맥북에서 키 접속/비밀번호 거부 확인 → `sudo reboot` 후 로그인 없이 맥북 `ssh desktop`.

## [2026-12-05 04:35] 원격 접속 4단계 — 맥북 키 접속 성공 (by Claude)
- 상태: 진행 중 (노트북 키 등록 남음)
- 한 일 / 바꾼 파일: 맥북에 Tailscale 설치·로그인(사용자, 기기 `macbookpro`). 맥북 SSH 키(`~/.ssh/id_ed25519`, ed25519, 암호 없음) 생성, `~/.ssh/config`에 `Host desktop`(HostName `desktop` = MagicDNS, User `sh`) 추가, `ssh-copy-id`로 등록. `ssh -o BatchMode=yes desktop` 비밀번호 없이 접속 확인(24.04.5, RTX 4070 Ti SUPER, 드라이버 620.73.04).
- 남은 이슈: 노트북(`desktop-02fb9qj`, 당시 offline) 키 등록·별칭 미완. (Disable key expiry 켬 — 사용자 확인 04:40)
- 다음 할 일: 노트북에서 4단계 → 두 기기 키 접속 확인 후 데스크톱 앞에서 5단계(비밀번호 로그인 끄기·ufw).

## [2026-12-05] 원격 접속 1~3단계 완료, 4단계는 맥북에서 (by Claude)
- 상태: 진행 중 (4단계부터 사용자가 맥북 Claude와 진행)
- 한 일 / 바꾼 파일: 사용자가 데스크톱에 Tailscale 설치·로그인(기기 이름 `desktop`, online), openssh-server·tmux 설치. `ssh`가 `inactive`로 보이는 건 정상 — 24.04는 소켓 활성화라 `ssh.socket`이 active/enabled이고 22번 포트가 `SSH-2.0-OpenSSH_9.6p1`로 응답함(확인). 노트북 `desktop-02fb9qj`는 Tailscale에 등록돼 있음(당시 offline), 맥북은 아직 등록 안 됨.
- 남은 이슈: Tailscale **Disable key expiry** 켰는지 미확인. 데스크톱 Tailscale IP는 데스크톱에서 `tailscale ip -4`, 또는 Tailscale 관리 화면에서 확인(저장소에 적지 않음). 데스크톱 사용자 이름 `sh`.
- 다음 할 일: `P1_REMOTE_ACCESS.md` 4단계(맥북·노트북 SSH 키 등록, `~/.ssh/config`에 `Host desktop` 별칭) → 두 기기 모두 키 접속 확인 후 5단계(비밀번호 로그인 끄기·ufw, 데스크톱 앞에서).

## [2026-12-05] 원격 접속 세팅 시작 (by Claude)
- 상태: 진행 중 (명령 실행은 사용자)
- 한 일 / 바꾼 파일: 데스크톱 현재 상태 조회 — 사용자 `sh`, 호스트 `desktop`, tailscale·openssh-server·tmux 미설치, gh·저장소(~/Project) 있음(절차서 8단계 완료), 자동 절전 이미 꺼짐, GRUB_DEFAULT=0. 키보드 한/영: 오른쪽 Alt→Hangul, 오른쪽 Ctrl→Hanja(xkb 옵션) 설정.
- 남은 이슈: 없음.
- 다음 할 일: 사용자 — `P1_REMOTE_ACCESS.md` 1~3단계(Tailscale 계정·설치, SSH 서버).

## [2026-12-05 04:15] 데스크톱 설치 후 확인 · 기본 환경 설정 (by Claude)
- 상태: 완료 (Windows 쪽 확인만 사용자 몫)
- 한 일 / 바꾼 파일: 절차서 7·8단계 조회 → `ENV_LOCK.md` 2절 채움(24.04.5, 커널 7.0.0-44, 드라이버 **620.73.04 open**, `nvidia-smi` 정상, Secure Boot 꺼짐, `/` 230 GB). 데스크톱 사용자 설정: `~/.bashrc`에 `~/.local/bin` PATH 추가, Git 전역 작성자(Kimsoohyeun / noreply), GNOME 입력 소스를 `ibus hangul` 하나로 정리(한/영 = Hangul 키·Shift+Space). `PROGRESS.md` 갱신.
- 남은 이슈: ① 드라이버 620은 Isaac 6.2 테스트 버전(595.58.03)과 다름 — 일단 유지하고 Isaac 실행에 문제가 생기면 `nvidia-driver-595-open`으로 내림(사용자 실행). ② RTC가 UTC → Windows 시계가 9시간 어긋나면 `timedatectl set-local-rtc 1 --adjust-system-clock`(사용자 실행). ③ Windows 부팅 확인 안 됨.
- 다음 할 일: `docs/procedures/P1_REMOTE_ACCESS.md` (Tailscale·SSH) — 사용자 실행.

## [2026-12-05] Ubuntu 24.04 설치 완료, GRUB 확인 (by Claude)
- 상태: 진행 중 (설치 후 확인 단계)
- 한 일 / 바꾼 파일: 사용자가 설치 — 라이브 USB 기본 그래픽이 깨져 **safe graphics**로 부팅, 대화형·기본 설치, 서드파티(그래픽·Wi-Fi) 체크, 수동 설치로 D:(Ubuntu 표시 251 GB) → ext4 `/`. EFI·C: 유지. 재부팅 후 GRUB에 Ubuntu·Windows Boot Manager 모두 보임.
- 남은 이슈: NVIDIA 드라이버 버전·`nvidia-smi`, Windows 부팅 확인, 시계 9시간 차이 여부, ENV_LOCK 2절 기록.
- 다음 할 일: 절차서 7·8단계 → 원격 접속(`P1_REMOTE_ACCESS.md`).

## [2026-12-05 02:57] 맥북 세팅 · 듀얼부팅 사전 점검 결과와 설치 위치 결정 (by Claude)
- 상태: 진행 중 (설치는 사용자가 실행)
- 한 일 / 바꾼 파일: 맥북에 Homebrew·gh 설치, gh 로그인, `~/Project`로 clone. 데스크톱 1단계 점검 결과 — UEFI, Secure Boot **꺼짐**(MOK 단계 없음), BitLocker C:·D: 모두 꺼짐, 디스크 1개(Samsung 954 GB GPT), C: 718 GB(여유 241 GB), D: 234 GB(거의 빈 데이터 볼륨). → **B안, D:를 지우고 그 234 GB를 Ubuntu `/`로 사용**(사용자 결정, 부족하면 외장 디스크 추가). `PROGRESS.md` 갱신.
- 남은 이슈: D: 내용·파티션 순서 최종 확인 후 삭제. 권장 500 GB보다 작음 → 데이터셋·체크포인트 위치는 나중에 외장 디스크 고려. EFI 파티션 96 MB(여유 약 61 MB).
- 다음 할 일: 사용자 — D: 확인·삭제(할당되지 않음으로 둠), 빠른 시작 끄기, USB 부팅 → 수동 설치(빈 공간 ext4 `/`). 설치 후 7·8단계 결과를 ENV_LOCK에 기록.

## [2026-12-04 17:20] 맥북 이어가기 안내서 · ISO 출처 수정 (by Claude)
- 상태: 완료
- 한 일 / 바꾼 파일: `docs/procedures/MACBOOK_CONTINUE.md` 작성(도구 설치, gh 로그인·작성자, clone, Claude 첫 메시지, 맥북에서 빠지는 것). 듀얼부팅 절차서 4단계 ISO 출처를 releases.ubuntu.com/24.04로 수정 — ubuntu.com 메인은 26.04 LTS만 보여 줌(Isaac 6.2 비지원). 최신 24.04 ISO는 `ubuntu-24.04.5.1-desktop-amd64.iso`.
- 남은 이슈: 없음.
- 다음 할 일: 사용자 — 설치 USB 만들기(학교) → 집에서 듀얼부팅 1·3단계. 에이전트 — P1 후속 절차서 또는 P3 부품 STL 선정 (맥북 세션에서 이어갈 수 있음).

## [2026-12-04 16:50] P1 원격 접속 절차서 (by Claude)
- 상태: 완료 (실행은 사용자 대기)
- 한 일 / 바꾼 파일: 작업 방식 결정 — 강의실에서 노트북·MacBook으로 집 데스크톱(Ubuntu 24.04)에 접속, 무거운 작업·에이전트는 데스크톱에서. `docs/procedures/P1_REMOTE_ACCESS.md`(Tailscale, SSH 키·별칭 `desktop`, 비밀번호 로그인 끄기·ufw, GRUB·절전·정전 복구, tmux, 데스크톱 clone, Isaac 화면 보기) 작성. 03 체크리스트·듀얼부팅 절차서·PROGRESS에 링크.
- 남은 이슈: Claude 앱 SSH 세션, Antigravity 원격 작업, Isaac 6.2 스트리밍 실행 방법은 데스크톱 준비 후 실제 확인 필요(절차서에 미확인 표시).
- 다음 할 일: 사용자 — 데스크톱에서 듀얼부팅 1단계 사전 점검. 에이전트 — P1 후속 절차서(ROS 2 Jazzy·Isaac Sim 6.2·LeRobot + ACT sim 예제) 또는 P3 부품 STL 선정.

## [2026-12-04 16:30] P1 듀얼부팅 절차서 작성 · Ubuntu 24.04 결정 · 진행 현황판 (by Claude)
- 상태: 완료 (실행은 사용자 대기)
- 한 일 / 바꾼 파일: `PROGRESS.md`(진행 현황판) 추가 + AGENTS 갱신 규칙. 데스크톱 OS를 **Ubuntu 24.04**로 결정(Isaac Sim 6.2가 22.04 deprecated, 24.04+Jazzy 권장 / LeRobot은 Python ≥3.12 요구 → 24.04 기본 Python과 일치) → 01·03·ENV_LOCK·HANDOFF·AGENTS 반영. `docs/procedures/P1_DUALBOOT_UBUNTU2404.md` 작성(사전 점검 명령은 노트북에서 동작 확인).
- 확인한 기준값: Isaac 테스트 드라이버 595.58.03, LeRobot 휠 드라이버 ≥580.65, Isaac Linux 번들에 Zenoh 없음(Cyclone DDS 있음), LeRobot 공식 문서에 ACT의 sim 학습·평가 예제 명령은 못 찾음(LIBERO·ACT 문서 페이지 추가 확인 필요).
- 남은 이슈: 데스크톱에서 사용자가 절차서 1단계(점검) 실행 → 결과 표를 채워 설치 위치(A 별도 SSD / B 같은 디스크) 결정.
- 다음 할 일: 듀얼부팅 실행(사용자) 기다리는 동안 → P1 다음 절차서(ROS 2 Jazzy·Isaac Sim 6.2·LeRobot + ACT sim 예제) 작성, 또는 P3 부품 STL 선정.

## [2026-12-04 15:55] 릴레이 규칙에 pull·push 추가 (by Claude)
- 상태: 완료
- 한 일 / 바꾼 파일: `AGENTS.md` 1절 — 시작 시 `git status` → `git pull --ff-only`, 작은 단위마다 commit 후 바로 push, push 규칙(비밀 확인, 거절 시 처리, force push·이력 변경 금지) 추가.
- 남은 이슈: 없음.
- 다음 할 일: `docs/03_WEEK1_CHECKLIST.md` 1절 P1 — 듀얼부팅 절차서.

## [2026-12-04 15:45] GitHub 연동 (by Claude)
- 상태: 완료
- 한 일 / 바꾼 파일: GitHub CLI 2.106.1 설치, 사용자 로그인(Kimsoohyeun). Git 작성자 전역 설정(`Kimsoohyeun` / noreply 이메일), 기존 커밋 2개 작성자 교체. 비공개 저장소 `Kimsoohyeun/physical-ai-portfolio` 생성, `main` push(`origin` 추적). `ENV_LOCK.md`에 gh 버전 추가.
- 남은 이슈: 없음 (아래 항목의 "Git 작성자 미설정" 해결). 이제 커밋 후 `git push`까지 해야 다른 PC·에이전트가 최신 상태를 본다.
- 다음 할 일: `docs/03_WEEK1_CHECKLIST.md` 1절 P1 — 듀얼부팅 절차서.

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
