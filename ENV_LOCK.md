# ENV_LOCK — 실제 환경 기록

> 값은 추측하지 않고 명령으로 조회해 적는다. 장비마다 조회한 날짜를 함께 적는다.
> 일반 Python/ROS 패키지 버전은 `requirements.txt` / `package.xml`에 맡기고, 여기에는 시스템 환경과 비표준 설치만 적는다.

---

## 1. 노트북 — RTX 4070 Laptop (보조 개발, 이 저장소가 있는 PC)

조회: 2026-12-04

| 항목 | 값 | 조회 명령 |
|---|---|---|
| OS | Windows 11 Pro 25H2 (10.0.26200) | `Get-CimInstance Win32_OperatingSystem` |
| CPU | Intel Core Ultra 9 185H | `Win32_Processor` |
| RAM | 31.5 GB | `Win32_OperatingSystem` |
| GPU | NVIDIA GeForce RTX 4070 Laptop GPU, 8188 MiB (+ Intel Arc 내장) | `nvidia-smi --query-gpu=...` |
| NVIDIA 드라이버 | 616.56 (CUDA UMD 13.4) | `nvidia-smi` |
| CUDA Toolkit (Windows) | 미설치 (`nvcc` 없음) | `nvcc --version` |
| 디스크 C: | 여유 766 GB / 사용 187 GB | `Get-PSDrive` |
| WSL | 3.0.5.0, 커널 6.18.58.1, WSLg 1.0.79 | `wsl --version` |
| WSL 배포판 | Ubuntu-22.04 (22.04.5 LTS), WSL2 | `wsl -l -v`, `lsb_release -ds` |
| WSL 네트워킹 | 기본 NAT (`.wslconfig` 없음) | `C:\Users\Admin\.wslconfig` 확인 |
| WSL GPU | RTX 4070 Laptop 인식됨 | WSL 안 `nvidia-smi` |
| WSL CUDA Toolkit | 미설치 (`nvcc` 없음) | WSL 안 `nvcc --version` |
| ROS 2 (WSL) | Humble, `~/.bashrc`에서 `/opt/ros/humble/setup.bash` source | `ls /opt/ros` |
| RMW 패키지 (WSL) | `rmw_cyclonedds_cpp` 1.3.6, `rmw_fastrtps_cpp` 6.2.11 | `dpkg -l` |
| `RMW_IMPLEMENTATION` / `ROS_DOMAIN_ID` | 설정 안 됨 (기본값) | `~/.bashrc` 확인 |
| Python (WSL) | 3.10.12 | `python3 --version` |
| Python (Windows) | 3.15.2 | `python --version` |
| Git (Windows) | 2.56.1 | `git --version` |
| GitHub CLI | 2.106.1 (winget, 2026-12-04 설치) | `gh --version` |
| Docker | 없음 | `docker --version` |

## 2. 데스크톱 — Ryzen 5600X + RTX 4070 Ti Super 16 GB (Isaac Sim, SDG, 학습)

조회: _미조회_ — 1주차 P1(Ubuntu 24.04 듀얼부팅) 후 같은 항목을 채운다.
기준값(공식 문서, 2026-12-04 확인): Isaac Sim 6.2 테스트 드라이버 Linux 595.58.03, 권장 ROS 2 = Jazzy, Isaac 내장 Python 3.12.
추가로 적을 것: Ubuntu 버전, 드라이버, CUDA, Isaac Sim 버전과 설치 방식, ROS 2(Jazzy) + `rmw_zenoh` 여부, LeRobot 버전·설치 방식, PyTorch·CUDA 빌드.

## 3. Jetson Orin Nano 8 GB

조회: _미수령_ — 수령 후 보드 모델, RAM, 저장 장치, JetPack/L4T, CUDA, TensorRT, OpenCV(CUDA 빌드 여부), PyTorch, ROS 2 배포판을 채운다.

---

## 3-1. Depth 카메라 — Orbbec Astra 계열

조회: _미수령_ (~12.18 예정) — 정확한 모델명, 펌웨어 버전(v1.x = OpenNI / v2.x = UVC), USB 연결 방식, 사용 드라이버·버전을 채운다.
참고(공식 저장소, 2026-12-04 확인):
- `OrbbecSDK_ROS2` v2-main: Humble·Jazzy 지원, Jetson Orin Nano에서 테스트됨. 지원 Astra 모델은 **Astra 2, Astra Mini Pro, Astra Mini S Pro**.
- Astra+ / Astra Pro Plus: SDK v1에서만 제한 유지보수, v2 미지원. 구형 Astra·Astra S·Astra Pro: v2 장치 목록에 없음 → 레거시 `ros2_astra_camera`(OpenNI 기반) 검토 필요.
- 깊이 측정 범위·해상도는 모델 데이터시트에서 확인 필요 (탁상 작업 거리 30~60 cm가 최소 측정 거리 안쪽인지가 핵심).

## 4. 통신 설정 (프로젝트 규칙)

| 항목 | 값 | 상태 |
|---|---|---|
| 장비 사이 | MQTT + JSON | 결정 (01 문서 5절) |
| 장비 안 | ROS 2 | 결정 |
| Humble 쪽 `RMW_IMPLEMENTATION` (노트북 WSL, Orin) | `rmw_cyclonedds_cpp` | **결정 (2026-12-04)** — 노트북 WSL에 이미 설치됨, Orin에도 같은 값 |
| `ROS_DOMAIN_ID` | 42 | **결정 (2026-12-04)** — 0~101 범위, 수업 장비와 겹치지 않게 |
| `~/.bashrc` 적용 | 노트북 WSL: 미적용 / Orin: 미수령 | 사용자가 적용 후 이 칸을 갱신 |

> 데스크톱 Isaac 쪽(Jazzy + `rmw_zenoh`)은 장비 사이를 MQTT로 잇기 때문에 이 값과 맞출 필요가 없다.

## 5. 비표준 설치

_아직 없음._ (Jetson 전용 휠, 소스 빌드 등이 생기면 이유와 함께 적는다.)
