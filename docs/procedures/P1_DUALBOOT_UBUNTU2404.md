# P1 절차서 — 데스크톱 Windows + Ubuntu 24.04 듀얼부팅

> **대상:** 데스크톱 (Ryzen 5600X · 32 GB · RTX 4070 Ti Super 16 GB)
> **실행:** 이 문서의 모든 명령과 클릭은 **사용자가 직접** 한다. 에이전트는 디스크·부트로더 작업을 실행하지 않는다(`AGENTS.md` 3절).
> **소요:** 약 2~3시간 (백업 제외)
> **왜 24.04인가:** Isaac Sim 6.2는 Ubuntu 22.04 지원을 deprecated로 두고 24.04 + ROS 2 Jazzy를 권장한다. LeRobot도 Python 3.12 이상을 요구하는데, 24.04 기본 Python이 3.12다 (01 문서 5절).

**위험:** 디스크 파티션 작업은 잘못하면 Windows와 데이터를 잃는다. **1~3단계(점검·백업)를 건너뛰지 않는다.** 확신이 없는 단계에서는 멈추고 결과를 가져와 함께 확인한다.

---

## 1. 사전 점검 (Windows, 관리자 PowerShell) — 읽기만 하는 명령

데스크톱에서 **관리자 권한 PowerShell**을 열고 하나씩 실행해, 결과를 아래 표에 적는다.

```powershell
Confirm-SecureBootUEFI
```
- `True` 또는 `False`가 나오면 **UEFI 부팅**이다 (정상). 오류("지원되지 않는 플랫폼")가 나오면 레거시 BIOS 모드라 이 절차서와 다르다 → 멈추고 알린다.
- `True` = Secure Boot 켜짐, `False` = 꺼짐.

```powershell
Get-Disk | Format-Table Number, FriendlyName, PartitionStyle, @{n='SizeGB';e={[math]::Round($_.Size/1GB)}}
```
- 디스크가 몇 개인지, Windows 디스크의 `PartitionStyle`이 **GPT**인지 본다.

```powershell
Get-Volume | Format-Table DriveLetter, FileSystemLabel, FileSystem, @{n='FreeGB';e={[math]::Round($_.SizeRemaining/1GB)}}, @{n='SizeGB';e={[math]::Round($_.Size/1GB)}}
```

```powershell
manage-bde -status
```
- `Protection Status`(보호 상태)가 **On**이면 BitLocker가 켜져 있다 → 3단계에서 복구 키를 먼저 확보한다.

| 항목 | 결과 |
|---|---|
| 부팅 모드 (UEFI / 레거시) | |
| Secure Boot | |
| 디스크 목록 (번호·이름·크기·GPT 여부) | |
| C: 여유 공간 | |
| BitLocker 보호 상태 | |

---

## 2. 설치 위치 정하기

| | A. 별도 SSD에 설치 (**권장**) | B. Windows 디스크를 나눠 설치 |
|---|---|---|
| 조건 | 빈 SSD가 있거나 새로 장착 | 디스크가 하나뿐 |
| 위험 | 낮음 — Windows 디스크를 건드리지 않음 | 중간 — C: 축소, 같은 EFI 파티션 공유 |
| 부팅 선택 | BIOS 부팅 메뉴 또는 GRUB | GRUB |

**Ubuntu 용량:** 최소 200 GB, 권장 500 GB 이상. Isaac Sim(설치·셰이더 캐시), 합성 데이터, LeRobot 데이터셋·체크포인트가 빠르게 쌓인다. Isaac Sim 6.2 문서의 "Good" 등급 저장 공간이 500 GB SSD다.

> A를 고르면 **설치하는 동안 Windows 디스크를 물리적으로 분리**하는 방법이 가장 안전하다. 실수로 Windows 디스크를 지울 수 없고, Ubuntu 부트로더가 새 SSD에만 설치된다. 설치 후 다시 연결하고 BIOS 부팅 메뉴로 고른다.

---

## 3. 백업과 Windows 쪽 준비

- [ ] **중요 파일 백업** — 외장 디스크나 클라우드. 특히 B를 고르면 필수.
- [ ] **BitLocker가 켜져 있다면 복구 키 확보** — 관리자 PowerShell에서 `manage-bde -protectors -get C:` 로 48자리 숫자 키를 확인해 **다른 기기**(휴대폰 사진, 종이)에 적어 둔다. 또는 https://aka.ms/myrecoverykey 에서 확인한다.
  - 그다음 **제어판 → BitLocker 드라이브 암호화 → 보호 일시 중단**. 부팅 구성이 바뀌어도 복구 키를 묻지 않게 하려는 것이다. 설치가 끝나면 다시 "보호 다시 시작"을 누른다.
- [ ] **Windows 빠른 시작 끄기** — 제어판 → 전원 옵션 → "전원 단추 작동 설정" → "현재 사용할 수 없는 설정 변경" → **빠른 시작 켜기 해제**.
  - 이유: 빠른 시작은 Windows 디스크를 반쯤 잠근 채 꺼져서, Ubuntu에서 Windows 파티션을 읽을 때 문제가 생기고 시계가 어긋나기 쉽다.
- [ ] **(B만)** 디스크 관리(`diskmgmt.msc`) → C: 우클릭 → **볼륨 축소** → 정한 용량(MB 단위, 500 GB ≈ 512000)만큼 줄인다. 생긴 공간은 **"할당되지 않음" 그대로 둔다** (포맷하지 않는다).

---

## 4. 설치 USB 만들기 (8 GB 이상, 내용이 지워짐)

1. **https://releases.ubuntu.com/24.04/** 에서 데스크톱 ISO를 받는다. 2026-12-04 기준 최신은 `ubuntu-24.04.5.1-desktop-amd64.iso`(5.8 GB, 2026-09-14)다.
   - **ubuntu.com/download/desktop 메인 페이지는 쓰지 않는다.** 지금은 26.04 LTS만 보이는데, Isaac Sim 6.2가 지원하는 Ubuntu는 22.04·24.04다.
2. 같은 폴더의 `SHA256SUMS` 파일에 적힌 값과 비교한다:
   ```powershell
   Get-FileHash $env:USERPROFILE\Downloads\ubuntu-24.04*-desktop-amd64.iso -Algorithm SHA256
   ```
3. **Rufus**(파티션 방식 GPT, 대상 시스템 UEFI) 또는 **balenaEtcher**로 USB에 굽는다.

---

## 5. BIOS/UEFI 설정

- 부팅 메뉴 키는 메인보드마다 다르다(보통 F8·F11·F12). 메인보드 설명서나 부팅 화면에서 확인한다.
- **Secure Boot는 켜 둔 채로 진행한다** (권장). Ubuntu 24.04는 Secure Boot를 지원한다. 다만 NVIDIA 드라이버를 쓰려면 설치 중 **MOK 비밀번호**를 정하고 재부팅 때 등록해야 한다(6단계).
- **CSM(레거시 호환)은 끈다.** UEFI로만 부팅해야 Windows와 같은 방식으로 설치된다.

---

## 6. Ubuntu 설치

1. USB로 부팅 → **Try or Install Ubuntu**.
2. 언어, 키보드, **인터넷 연결**.
3. **"그래픽 및 Wi-Fi 하드웨어용 서드파티 소프트웨어 설치"** 와 추가 미디어 형식 지원을 체크한다.
   - Secure Boot가 켜져 있으면 **MOK 비밀번호**를 정하라고 한다. 재부팅 때 한 번 입력하므로 적어 둔다.
4. **설치 형식** — 가장 중요한 단계. 화면에 나오는 디스크 이름과 크기를 1단계 표와 대조한다.
   - **A (별도 SSD, Windows 디스크 분리함):** 디스크가 새 SSD 하나만 보인다 → "디스크를 지우고 Ubuntu 설치"를 골라도 된다.
   - **A (분리 안 함) / B:** "Ubuntu를 Windows Boot Manager와 함께 설치(Install alongside)"가 보이면 그것을 고른다. 없으면 **수동 설치**:
     - 할당되지 않은 공간(또는 새 SSD) → `ext4`, 마운트 지점 `/`
     - 기존 **EFI 시스템 파티션(약 100~300 MB, FAT32)은 포맷하지 않는다.** 마운트 지점만 `/boot/efi`로 둔다 (A에서 새 SSD에 EFI 파티션을 따로 만들 수도 있다)
     - 부트로더 설치 장치: Ubuntu를 설치하는 디스크
   - **"디스크를 지우고"가 Windows 디스크를 가리키면 절대 진행하지 않는다.**
5. 지역 `Seoul`, 사용자 계정 생성 → 설치.
6. 재부팅 → USB 제거.
7. 파란 **MOK 관리 화면**이 나오면: `Enroll MOK` → `Continue` → `Yes` → 3번에서 정한 비밀번호 → `Reboot`.
   - 이 화면은 시간 제한이 있다. 놓쳤으면 Ubuntu에서 드라이버를 다시 설치할 때 다시 나온다.

---

## 7. 설치 후 확인 (Ubuntu 터미널)

```bash
sudo apt update && sudo apt full-upgrade -y
```

**NVIDIA 드라이버** — 기준: Isaac Sim 6.2 테스트 버전 **595.58.03**, LeRobot 기본 휠은 **580.65 이상**.
```bash
ubuntu-drivers list
```
- 목록에서 595 계열(없으면 가장 높은 production 계열)을 고른다. 예: `sudo apt install nvidia-driver-595` (실제 패키지 이름은 목록에서 확인)
- 재부팅 후:
```bash
nvidia-smi
```
- GPU 이름이 RTX 4070 Ti SUPER, 메모리 16 GB 안팎, 드라이버 버전이 나오면 정상.

**Windows와 시계 맞추기** (재부팅할 때마다 시간이 9시간 어긋나면):
```bash
timedatectl set-local-rtc 1 --adjust-system-clock
```
- 이유: Windows는 하드웨어 시계를 현지 시각으로, Ubuntu는 UTC로 읽는다. 이 명령은 Ubuntu가 Windows 방식을 따르게 한다.

**GRUB 메뉴에 Windows가 안 보이면:**
```bash
sudo nano /etc/default/grub      # GRUB_DISABLE_OS_PROBER=false 줄을 추가하거나 주석 해제
sudo update-grub
```

- [ ] BitLocker를 일시 중단했다면 Windows로 부팅해 **보호 다시 시작**.

---

## 8. 결과 기록 → `ENV_LOCK.md` 2절

Ubuntu에서 아래를 실행해 결과를 붙여 주면(또는 직접 적으면) ENV_LOCK에 기록한다.
```bash
lsb_release -ds; uname -r
nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv
mokutil --sb-state
df -h /; free -h; python3 --version
```

---

## 9. 문제가 생기면 / 되돌리기

- **Windows가 부팅 안 됨:** BIOS 부팅 메뉴에서 `Windows Boot Manager`를 직접 고른다. 부팅되면 GRUB 문제이므로 7단계 GRUB 항목을 본다.
- **BitLocker 복구 키를 물음:** 3단계에서 적어 둔 48자리 키를 입력한다.
- **Ubuntu를 지우고 싶음:** BIOS 부팅 순서를 `Windows Boot Manager` 우선으로 바꾼 뒤, Windows 디스크 관리에서 Ubuntu 파티션을 삭제하고 C:를 확장한다. EFI 파티션 안의 `ubuntu` 항목 정리는 별도 단계가 필요하니 그때 함께 확인한다.

---

## 10. 다음 단계

0. 원격 접속 세팅 → [`P1_REMOTE_ACCESS.md`](P1_REMOTE_ACCESS.md) (데스크톱 앞에 있을 때 이어서 하면 좋다)

아래는 별도 절차서로 작성 예정:
1. ROS 2 Jazzy 설치 (apt), `rmw_zenoh` 필요 여부 확인 — Isaac Sim Linux 번들에는 Zenoh가 없고 Cyclone DDS가 있다
2. Isaac Sim 6.2 설치·실행 확인 (내장 Python 3.12)
3. LeRobot — miniforge로 `python=3.12` 환경, `ffmpeg`, 시뮬 extra(`aloha`, `pusht`), ACT 공식 sim 예제 학습→평가 (P1 완료 기준)

**참고 문서**
- Isaac Sim 6.2 요구사항: https://docs.isaacsim.omniverse.nvidia.com/6.2.0/installation/requirements.html
- Isaac Sim 6.2 ROS 2 설치: https://docs.isaacsim.omniverse.nvidia.com/6.2.0/installation/install_ros.html
- LeRobot 설치: https://huggingface.co/docs/lerobot/installation
