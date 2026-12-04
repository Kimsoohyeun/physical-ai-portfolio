# 인수인계: WorkSpace 세션(M2PJ 과제 → 진로·프로젝트 상담) 요약

> 작성: 2026-12-04, `Desktop\WorkSpace` 세션의 Claude.
> 목적: 그 세션에서 조사·결정한 내용을 `Desktop\Project` 세션이 이어받게 하는 것.
> 기존 `HANDOFF_CONTEXT.md`(Study 쪽 요약)와 겹치지 않는 내용 위주로 적었다. **8절에 기존 문서와 맞춰야 할 차이점**이 있다.

---

## 1. M2PJ (부트캠프 모듈 02 미니 프로젝트) — 완료

- 위치: `C:\Users\Admin\Desktop\WorkSpace\M2PJ` (venv `.venv`, Python 3.15, opencv-python 5.1, numpy, pandas)
- 내용: 컨베이어 영상에서 부품(DISC·WASHER·BLOCK·ROD)을 세고 종류·치수(mm)·OK/NG를 판정해 CSV로 기록. OpenCV·NumPy만 사용(딥러닝 금지 과제).
- 구조: `calibration.py`(30프레임 중앙값으로 벨트 영역, 20mm 마커로 px/mm) → `segmentation.py`(마커 기준 1차 이진화, 부품별 50% 2차 이진화, 3mm opening, 오목점 분리) → `measure.py`(minAreaRect·hull_fill·solidity·구멍, 다수결·중앙값 판정) → `tracker.py`(벨트 속도 예측 매칭, `이전 x < 320 ≤ 현재 x` + `counted`로 1회 계수, 유령 기억) → `main.py`/`ui.py`(실시간 화면, 재생/정지, NG JPG 저장 체크박스, 실시간 로그).
- 결과(연습 영상): 57/57 검출, 종류·판정·불량 57/57, 치수 평균오차 0.32mm. 2·3배속, 0.35배 암전, 13프레임 암전에서도 동일.
- 평가 영상(`conveyor_eval.mp4`): 46개 기록. "마지막 하나 놓침"은 영상 끝까지 기준선(x=320)에 못 닿은 DISC(x≈258)라 규칙상 정상.
- **팀 프로젝트 재사용 포인트:** 마커 기반 px/mm, 조명 적응 2단계 이진화, 추적·1회 계수 로직, CSV/NG 이미지 기록.
- 현업 확장 아이디어(미구현): 상태 감시·알람, 레시피 파일, SQLite 추적성, SPC(관리도·Cpk), 골든 샘플 회귀 테스트. NG 이미지는 원본 크롭 + 판정 근거 JSON, 경계 사례(borderline) 저장, 재검토 화면, 요약 시트.

## 2. 채용 시장 조사 (2026-12-04, 5개 사이트)

조사한 곳: 원티드, 사람인, 잡코리아, 점핏, 링크드인 (로켓펀치는 403으로 실패). 약 30개 공고, 19개 본문 확인.

- 진짜 신입 가능 공고는 적다: 엑스와이지(인턴, 양팔 모방학습·RL), 파이브레인에이아이(AI Robot Engineer S/W·H/W, 상시), 테솔로(로봇 AI 연구원), HD현대로보틱스(신입이지만 석사), SpaceVision AI(신입 표기, 요건은 실무 경험). 대부분 경력 2~6년+이고, 점핏 공고는 모두 마감.
- **자주 나온 역량 (19개 중 대략 횟수):** Python+C++(거의 전부) · IL/RL 구현(~10) · ROS/ROS 2(~10) · 시뮬레이터 Isaac Sim/Lab·MuJoCo(~9) · VLA/로봇 파운데이션 모델(~9, 주로 우대) · Sim-to-Real(~8) · 로봇 데이터 파이프라인·텔레옵·LeRobot 형식(~7) · 실물 로봇 경험(~7) · PyTorch(~7) · 기구학·동역학·제어(~5) · 비전·3D 인식(~5) · 모션 플래닝(~4) · Docker/Git(~4) · 정량 평가·실패 분석(~3) · 경량화/엣지(~3) · 포트폴리오(GitHub·데모 영상).
- **사용자 공백:** IL/VLA 직접 구현과 정량 평가(가장 큼), 기구학·동역학 이론, C++, 실물 로봇, Docker/Git.
- 주요 링크: [엑스와이지 인턴](https://www.wanted.co.kr/wd/336181) · [파이브레인 S/W](https://www.wanted.co.kr/wd/395998) · [테솔로](https://jumpit.saramin.co.kr/position/52635990) · [SpaceVision Robot Learning Engineer](https://kr.linkedin.com/jobs/view/robot-learning-engineer-at-spacevision-ai-inc-4471015149) · [HD현대로보틱스](https://www.saramin.co.kr/zf_user/jobs/view?rec_idx=53120931)

## 3. 큰 VLA 모델의 제약 (공식 문서 기준, 실제 실행은 안 해 봄)

| | GR00T N1.7 (NVIDIA, 3B) | π0.5 (openpi) |
|---|---|---|
| OS | Linux만 | Ubuntu 22.04만 테스트 |
| 추론 VRAM | 16GB+ (4070 Ti Super는 경계, 미검증) | 8GB 초과 |
| 미세조정 | 40GB+ 권장, 기본(액션 헤드만) 피크 약 35GB, LoRA 없음 | LoRA 22.5GB 초과, Full 70GB 초과 |
| 데이터 | LeRobot v2 + `meta/modality.json`, 새 로봇은 `NEW_EMBODIMENT` (SO100 예시 있음) | LeRobot + norm stats, 입출력 매핑 클래스 작성 |
| 기타 | 백본 Cosmos-Reason2-2B gated(HF 승인 필요). **Jetson 지원은 JetPack 7.2(Orin/Thor)** | JAX 기본, PyTorch판은 LoRA 미지원. LIBERO π0.5 평균 96.85% |
| 라이선스 | 코드 Apache-2.0, 가중치 NVIDIA Open Model License(상업 가능 명시) | 코드 Apache-2.0, 가중치 라이선스 미확인 |

- 결론: 데스크톱 16GB에서는 **ACT·Diffusion Policy·SmolVLA 학습 + 큰 모델 추론**, 큰 모델 미세조정은 클라우드.
- **Colab Pro+** ($49.99/월, 약 600 유닛): A100 40GB 약 5.4유닛/h(월 ~110h), 80GB 약 7.5유닛/h(월 ~80h). π0.5 LoRA는 A100 40GB, GR00T는 80GB 권장. 단점: GPU 배정 보장 없음, 최대 24h·디스크 휘발 → Drive 체크포인트·resume 필수, 데이터는 `/content`로 복사, 세션마다 재설치. Isaac Sim은 Colab 불가 → 데이터 생성·평가는 데스크톱.
- 출처: [Isaac-GR00T](https://github.com/NVIDIA/Isaac-GR00T) · [hardware_recommendation](https://github.com/NVIDIA/Isaac-GR00T/blob/main/getting_started/hardware_recommendation.md) · [GR00T-N1.7-3B](https://huggingface.co/nvidia/GR00T-N1.7-3B) · [openpi](https://github.com/Physical-Intelligence/openpi) · [Colab 가격 정리](https://mccormickml.com/2024/04/23/colab-gpus-features-and-pricing/)

## 4. 참고 사례: VESSL 블로그 GR00T 미세조정 실패담

[링크](https://vessl.ai/ko/blog/vla-fine-tuning-isaac-gr00t-ko). Isaac Sim Franka 큐브 pick-and-place, 규칙 기반 스크립트로 시뮬 데이터 수집 → GR00T 미세조정. 1차: 그리퍼가 큐브를 끌고 다님. 2차(단계적 과업): 위치와 무관하게 같은 방향으로 움직이며 실패. 저자 추정 원인: 데이터 부족, 액션 표현 불일치, 카메라/관측 형식 차이. 정량 지표 없음.

**교훈:** (1) 작은 모델(ACT)로 데이터·파이프라인부터 검증 (2) 규칙 기반 잡기 성공률부터 측정 (사용자는 Isaac II-5에서 Franka 손가락 힘 7.2→40N 등으로 해결한 경험 있음) (3) 액션·관측 형식을 사전학습 설정에 맞추기 (4) 고정 무작위 시드 50~100회 성공률로 평가.

## 5. 부트캠프 최종 팀 프로젝트(01.11~01.25, 88h) 안

**"실물 엣지 비전 + Isaac 디지털 트윈" + 사용자가 맡는 확장 모듈로 VLA 모방학습.**
팀 핵심(카메라 → Jetson → 판정 → 트윈 팔)은 VLA 없이도 완성되어야 한다.

```
[Jetson] 카메라 → YOLO(TensorRT FP16/INT8) → 판정 → Schema Adapter(JSON) ──MQTT──→ [데스크톱 Isaac Sim]
                                                     → 대시보드/CSV/(선택) 서보 게이트          트윈 팔(MoveIt, 또는 VLA 모드)이 NG 분류
```

- 모듈 매핑: 02 검사(M2PJ) · 03 YOLO · 04 Schema/MQTT · 05 Jetson 벤치마크 · 06 좌표·Hand-Eye·ROS 2 · 07 설계 문서.
- **장비 간 통신:** Orin Nano(JetPack 6 → ROS 2 Humble)와 데스크톱 Isaac(Jazzy + rmw_zenoh)은 배포판·RMW가 달라 ROS 2 직접 통신이 공식 지원되지 않음 → **장비 사이는 MQTT+JSON, 장비 안은 ROS 2**로 경계를 나눈다.
- 합성 데이터(Replicator) → 실제 카메라 sim-to-real YOLO 비교를 발표 포인트로.
- 범위 등급: 필수(실물 카메라+Jetson 검사·계수+MQTT+대시보드) / 권장(트윈 팔 분류) / 추가(sim-to-real 비교, Depth 3D 좌표, 서보 게이트, VLA 모드). 발표장 GPU PC 부재 대비 트윈 녹화 영상 준비.
- 팀 역할 예: 데이터·YOLO / Jetson 배포 / Schema·MQTT·대시보드 / ROS 2·Isaac 트윈·통합(사용자).
- 실제 장치(서보·로봇)를 움직이는 명령은 Claude가 실행하지 않는다(전역 규칙): 코드와 안전 절차만 쓰고 사용자가 실행.

## 6. 1월 전 개인 프로젝트 계획 (12/5 ~ 1/10)

| 주차 | 개인 프로젝트 | 완료 기준 |
|---|---|---|
| 1주 (12/5~12/13) | **P1** 데스크톱 Ubuntu 22.04 듀얼부팅, Isaac·LeRobot 세팅, ACT 확인 질문 1~7 마무리, LeRobot 공식 sim 예제로 ACT 학습·평가 | 공식 예제 ACT 학습→평가가 한 번에 돈다 |
| 2~3주 (12/14~12/27) | **P2 (핵심)** Isaac 집기 장면을 팀 셀 형태로 정리 → 규칙 기반 잡기 성공률 측정 → 시연 수백 개 LeRobot 저장 → ACT 학습 → 100회 성공률 | "규칙 기반 X% vs ACT Y%" + 실패 분석 |
| 2~3주 병행 | **P3** 3D 프린팅 시험 부품(M2PJ 규격 DISC·WASHER·BLOCK·ROD + 불량판), 실물 vs 합성 데이터 YOLO 비교, 카메라 거치대 | 1월 첫날 팀이 쓸 실물 부품 세트 + 라벨 데이터셋 |
| 4~5주 (12/28~1/10) | **P4** 같은 데이터로 SmolVLA(언어 지시) 데스크톱 학습, π0.5 LoRA는 Colab A100, GR00T는 80GB 잡히면 | ACT / SmolVLA / π0.5 성공률 비교표 |
| 장기 | **P5** SO-101 실물 텔레옵 데이터 → 실물 ACT | 실물 시연 |

우선순위: P2 > P1 > P3 > P4 > P5.

## 7. 사용자 작업 방식 (이 세션에서 확인)

- 한국어. 개념은 기초부터 단계별로, 실제 코드 줄과 연결해 설명하면 잘 이해한다(M2PJ 흐름을 본인 말로 요약 → Claude가 바로잡는 방식이 효과적이었다).
- 발표·면접 대비를 중시: "왜 이 값/조건인가"를 설명할 수 있어야 한다.

## 8. 기존 Project 문서와 맞춰야 할 차이 (Project 세션에서 결정)

1. **SO-101:** README는 "보유"라고 적혀 있다. 이 세션에서는 미보유로 알고 P5를 "선택·주문"으로 제안했다 → 보유가 맞다면 P5를 앞당겨 P2와 병행 가능.
2. **메인 프로젝트 구도:** 기존 문서는 메인 = 실물 SO-101 셀(Phase 1 CAD-to-Real 빈피킹 → Phase 2 Closed-Loop VLA), 서브 = 공장 멀티 로봇 트윈. 이 세션의 팀 프로젝트 안(실물 엣지 비전 + Isaac 트윈 + VLA 모듈)은 **부트캠프 팀 과제용**이다. 개인 포트폴리오(SO-101)와 팀 과제(컨베이어 검사 + 트윈)를 어떻게 나누거나 합칠지 정해야 한다. 공통 부품: Replicator SDG, YOLO TensorRT on Orin Nano, Hand-Eye, Schema Adapter, ACT/SmolVLA.
3. **Orin Nano 8GB + JetPack 6:** GR00T의 공식 Jetson 경로는 JetPack 7.2(Orin/Thor)라 JetPack 6에서는 공식 지원 밖. Orin Nano 8GB 메모리로 GR00T 3B 추론이 되는지도 미확인 → Jetson에는 YOLO·ACT 같은 작은 모델을 올리고, 큰 VLA는 데스크톱 추론 + 클라우드 학습으로 두는 것이 안전.
4. **ROS 2 배포판:** Orin Nano Humble ↔ Isaac Jazzy/zenoh → 5절의 MQTT 경계 설계를 메인 프로젝트에도 적용할지 결정.
5. **Week 1 체크리스트**(`03_WEEK1_CHECKLIST.md`)와 이 문서의 P1(Ubuntu 듀얼부팅·ACT 기초)·P3(3D 프린팅 부품)을 하나로 합칠 것.
