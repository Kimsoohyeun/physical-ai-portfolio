# [Sub Project] 대형 스마트 공장 이종 멀티 로봇 디지털 트윈

> **핵심 스토리**: RTX 4070 Ti Super 16 GB VRAM 환경에서 기존에 개별 실습했던  
> **고정 매니퓰레이터(Franka + MoveIt 2 + YOLO)**와 **자율주행 물류 로봇(Nova Carter + SLAM + Nav2)**을  
> **하나의 대형 공장 USD 장면**에 통합하고, ROS 2 네임스페이스 격리와 중앙 관제(Fleet Orchestrator)로 완전 자동화 공정을 구현한다.

---

## 1. 공정 시나리오 (End-to-End 자율 물류·선별)

```text
[스테이션 1: 검사·분류 셀 (/arm1)]                  [물류 구역 (/amr1, /amr2)]
  컨베이어/작업대 제품 도착
        │
        ▼
  상단 카메라 (/arm1/top_cam) ─▶ YOLO (TensorRT)
        ├─ FAIL (불량품) ──▶ Franka(MoveIt 2)가 불량 통으로 리젝트
        └─ PASS (정상품) ──▶ Franka가 대기 중인 Nova Carter 적재 트레이에 탑재
                                    │
                          적재 완료 신호 (ROS 2 Action / MQTT)
                                    ▼
                        Nova Carter (/amr1, Nav2 + AMCL)
                        창고 구역 A/B로 자율 운반 (동적 장애물 회피·복구)
                                    │
                                    ▼
                    [중앙 관제 서버 & 웹 대시보드 (MacBook M1)]
                    실시간 상태 · 작업 큐 · 처리량 · 사이클타임 · 복구 로그
```

---

## 2. 이 프로젝트로 증명하는 핵심 엔지니어링 역량

1. **멀티 로봇 ROS 2 네임스페이스 격리**: `/arm1/tf`, `/amr1/cmd_vel`, `/amr1/scan` 등 토픽·TF 충돌 방지 설계.
2. **이종 로봇 간 태스크 오케스트레이션**: MoveIt 2 Action(파지·적재) ↔ Nav2 Action(도킹·운반·복귀)을 상태 머신/Behavior Tree로 연동.
3. **고부하 통신 최적화**: 다중 카메라/LiDAR 환경에서 QoS(Best-Effort), 확인 영상 쓰로틀링, `use_composition=False` 및 `rmw_zenoh` 안정화 실전 적용.
4. **정량 운영 지표(KPI) 계측**: 시간당 처리량(UPH), 평균 사이클 타임, 동적 장애물(작업자/지게차) 출현 시 Nav2 복구 성공률 측정.

---

## 3. 실행 일정 (메인 Phase 1 안정화 후 2주 집중 완성)

- **Step 1 (장면 통합)**: 대형 창고 USD에 컨베이어/작업대 + Franka(`/arm1`) + Nova Carter(`/amr1`) 배치 및 30+ FPS 최적화.
- **Step 2 (네임스페이스 분리 기동)**: MoveIt 2(`/arm1`)와 Nav2(`/amr1`)를 동시에 충돌 없이 기동 및 TF 검증.
- **Step 3 (Fleet Orchestrator & 대시보드)**: Python 상태 머신으로 `검사 → 적재 → 운반 → 복귀` 자동 루프 + 동적 장애물 주입 테스트.
- **Step 4 (포트폴리오 패키지)**: 2분 데모 영상 + 멀티 로봇 시퀀스 다이어그램 + KPI 벤치마크 표 작성.
