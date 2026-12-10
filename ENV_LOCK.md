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
| LeRobot (Windows, 12.08) | **0.7.1**, 소스 설치 `C:\Users\Admin\tools\lerobot` (데스크톱과 같은 커밋 `v0.7.0-66-g56d1c5b18`), `pip install -e ".[feetech,core_scripts]"` — SO-101 실물 연결용 | `lerobot.__version__`, `git describe --tags` |
| LeRobot conda 환경 (Windows) | `lerobot` (Miniconda 26.9.4, **conda-forge만** — defaults 약관 회피): Python 3.12, ffmpeg 9.1, PyTorch **2.15.0+cu132** (cu132 인덱스, `cuda.is_available()` = True), torchvision 0.29.2+cu132, torchcodec 0.17.0+cpu, rustypot 1.16.0, pyserial 3.5 | `python -c "import ..."` |
| SO-101 보드 ↔ 팔 (12.08 최종, 서보 전압으로 확인) | **리더(흰 팔, 6 V)** = 시리얼 `5B61034266` → COM6 / **팔로워(검은 팔, 12 V)** = 시리얼 `5B3D046653`(교체 보드) → COM7. 모두 WCH CH343(1A86:55D3). 불량 보드 `5B3D042175`(서보 무응답)는 쓰지 않는다. COM 번호는 다시 꽂으면 바뀔 수 있다 → 시리얼 번호로 다시 맞춘다 | `python -m serial.tools.list_ports -v`, 서보 `Present_Voltage` |
| SO-101 손목 카메라 (12.09) | 케이스 없는 기판형 USB 카메라(그리퍼 거치용, 나사 고정) `USB 2.0 PC Cam` VID:PID 090C:B371. LeRobot OpenCV **index 1**(0 = 노트북 내장), DSHOW, YUY2 640×480. 장치가 기본 fps를 0.0으로 보고 → 녹화 때 `fps: 30` 직접 지정(실제 30 fps는 미검증). USB를 다시 꽂으면 번호가 바뀔 수 있다. 영상 항목(DSHOW): 노출·게인·화이트밸런스 수동 없음(-1), 밝기 0~255(기본 113), 대비 0~100(기본 28 → **32로 사용**), 채도 0~100(40), 감마 1~2(2), 선명도 0~255(60), 역광 보정 0/1(0). 바꾼 값은 프로그램을 닫았다 열어도 유지 | `Get-PnpDevice -Class Camera`, `lerobot-find-cameras opencv`, OpenCV `cap.get`/`cap.set` (12.09) |

## 2. 데스크톱 — Ryzen 5600X + RTX 4070 Ti Super 16 GB (Isaac Sim, SDG, 학습)

조회: 2026-12-05, 데스크톱 Ubuntu 터미널에서 명령으로 확인. LeRobot 행은 2026-12-07.

| 항목 | 값 | 조회 명령 |
|---|---|---|
| OS | Ubuntu 24.04.5 LTS (듀얼부팅, Windows와 GRUB 공유) | `lsb_release -ds` |
| 커널 | 7.0.0-44-generic (HWE) | `uname -r` |
| CPU / RAM / 스왑 | Ryzen 5 5600X 6코어 / 31 GiB / 8 GiB | `lscpu`, `free -h` |
| 디스크 `/` | `/dev/nvme0n1p5` ext4 230 GB (사용 18 GB) | `df -h /` |
| GPU | RTX 4070 Ti SUPER, 16376 MiB | `nvidia-smi --query-gpu=...` |
| NVIDIA 드라이버 | **620.73.04** (`nvidia-driver-620-open`, 설치 시 서드파티 옵션으로 들어감) — Isaac 테스트 버전 595.58.03과 다름 | `nvidia-smi`, `dpkg -l` |
| 저장소 드라이버 후보 | 620/595/580 (각 open·proprietary·server) | `ubuntu-drivers list` |
| Secure Boot | 꺼짐 (Setup Mode) | `mokutil --sb-state` |
| 시계 | RTC = UTC (`RTC in local TZ: no`) | `timedatectl` |
| Python | 3.12.3 (시스템) | `python3 --version` |
| Git / gh | 2.43.0 / 2.45.0 (apt) | `--version` |
| Claude Code | 2.1.337 (`~/.local/bin`) | `claude --version` |
| 입력기 | IBus + ibus-hangul, 입력 소스 `hangul` 하나, 한/영 = Hangul 키 또는 Shift+Space | `gsettings get org.gnome.desktop.input-sources sources` |
| CUDA Toolkit / ROS 2 | 미설치 | — |
| SO-101 공식 URDF (12.10) | TheRobotStudio/SO-ARM100 `141aea7`, `~/tools/SO-ARM100` sparse clone (`Simulation/SO101`만) | `git -C ~/tools/SO-ARM100 log -1` |
| Isaac Sim | **6.2.0.0, pip 설치** (12.07), conda 환경 `isaacsim`(Python 3.12.16, 24 GB): `pip install torch==2.11.0 --index-url https://download.pytorch.org/whl/cu130` → `pip install "isaacsim[all,extscache]==6.2.0.0" --extra-index-url https://pypi.nvidia.com`. torch 2.11.0+cu130 CUDA True. EULA는 사용자가 동의 | `pip show isaacsim` |
| Isaac 호환성 검사 (12.07, 사용자 실행) | 빨간 항목 없음. 초록: 드라이버 620.73.4, GPU RTX 4070 Ti SUPER, VRAM 17.17 GB, CPU 5600X, 코어 12, OS 24.04.5, Display 사용 가능. **주황(최소 이상·권장 미만):** RAM 33.56 GB(권장 64), 저장 공간 여유 172.54 GB(권장 500), CPU governor `powersave` | `isaacsim isaacsim.exp.compatibility_check` |
| Isaac 첫 GUI 실행 (12.07, 사용자) | 정상 실행 — `conda activate isaacsim && isaacsim isaacsim.exp.full` | 데스크톱 화면에서 확인 |
| CPU 전원 | 드라이버 `amd-pstate-epp`, governor `powersave`, EPP `balance_performance`, `powerprofilesctl` = `balanced` | `/sys/.../cpufreq/*`, `powerprofilesctl get` |
| conda | Miniforge `~/miniforge3`, conda 26.9.4 (12.07 설치, `conda init bash` 적용) | `conda --version` |
| LeRobot | **0.7.1**, 소스 설치 `~/tools/lerobot` (`git describe` = `v0.7.0-66-g56d1c5b18`, 커밋 2026-12-03), `pip install -e ".[aloha,training]"` | `lerobot.__version__`, `git describe --tags` |
| LeRobot conda 환경 | `lerobot`: Python 3.12.16, ffmpeg 9.1(conda-forge), PyTorch **2.15.0+cu132** (`cuda.is_available()` = True), MuJoCo 3.8.1, gym-aloha 0.1.5, torchcodec 0.17.0, accelerate 1.16.0 | `python -c "import ..."` |
| `MUJOCO_GL` | `egl` (`~/.bashrc`) — SSH 화면 없이 ALOHA 렌더링 동작 확인 | `echo $MUJOCO_GL` |
| 루트 `.venv` | Python 3.12.16 — 시스템 `python3.12-venv`(apt)가 없어 **conda `lerobot` 환경의 Python으로 생성** (`~/miniforge3/envs/lerobot/bin/python -m venv .venv`). 테스트 69개 통과, STL 재생성 결과 동일 | `.venv/bin/python --version`, `pytest` |
기준값(공식 문서, 2026-12-04 확인): Isaac Sim 6.2 테스트 드라이버 Linux 595.58.03, 권장 ROS 2 = Jazzy, Isaac 내장 Python 3.12.
추가로 적을 것: Ubuntu 버전, 드라이버, CUDA, Isaac Sim 버전과 설치 방식, ROS 2(Jazzy) + `rmw_zenoh` 여부, LeRobot 버전·설치 방식, PyTorch·CUDA 빌드.

## 3. Jetson Orin Nano 8 GB

조회: _미수령_ — 수령 후 보드 모델, RAM, 저장 장치, JetPack/L4T, CUDA, TensorRT, OpenCV(CUDA 빌드 여부), PyTorch, ROS 2 배포판을 채운다.

---

## 3-1. Depth 카메라 — Orbbec **Astra S**

조회: _미수령_ (~12.18 예정) — 펌웨어 버전, 실제 USB 연결, 사용 드라이버·버전을 채운다.

**사양** (Orbbec 공식 Astra Series 페이지, 2026-12-04 확인)
| 항목 | 값 |
|---|---|
| 방식 | 구조광(Structured light), 850 nm, 실내 전용 |
| 깊이 범위 | **0.4 ~ 2 m** (정밀도 ±3 mm @ 1 m) |
| 깊이 | 640×480 @ 30 fps, FOV H58.4° × V45.5° |
| RGB | 640×480 @ 30 fps, FOV H63.1° × V49.4° |
| 연결 | USB 2.0 Type-A (데이터·전원), 평균 2.4 W 미만 |
| 공식 SDK | Orbbec OpenNI SDK (구형 OpenNI 프로토콜 장치) |

**드라이버 (위험 요소)**
- `OrbbecSDK` v2 / `OrbbecSDK_ROS2` v2: 구형 OpenNI 프로토콜 장치를 **지원하지 않는다** (README 명시). Astra S는 v2 목록에 없음.
- `OrbbecSDK` v1 / `OrbbecSDK_ROS2` v1(main): 장치 표에 Astra S 이름은 없음. v1 SDK는 "OpenNI 프로토콜 장치와 호환"이라고만 적혀 있음. v1 SDK의 Arm64 지원 목록에 Jetson Orin Nano 포함.
- `ros2_astra_camera`(레거시, OpenNI 기반): 장치 목록·Jetson 언급 없음. 예제는 Galactic 기준.
- → **Astra S가 Jetson(Humble)·데스크톱(Jazzy)에서 동작하는지는 공식 확인 안 됨.** 수령 직후 가장 먼저 시험한다.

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
