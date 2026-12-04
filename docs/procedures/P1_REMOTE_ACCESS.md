# P1 절차서 — 데스크톱(Ubuntu 24.04) 원격 접속 세팅

> **목표:** 강의실·외부에서 노트북(Windows)이나 MacBook으로 집 데스크톱에 안전하게 접속해, Isaac Sim·SDG·학습을 데스크톱에서 돌린다.
> **선행:** [`P1_DUALBOOT_UBUNTU2404.md`](P1_DUALBOOT_UBUNTU2404.md) 완료 (데스크톱에 Ubuntu 24.04 + NVIDIA 드라이버).
> **실행:** 네트워크·SSH 서버·방화벽·부팅 설정이라 **모든 명령은 사용자가 직접** 한다(`AGENTS.md` 3절). **2~5단계는 데스크톱 앞에 앉아서** 한다 — 원격에서 하다 잘못되면 접속이 끊긴다.
> **가정:** 데스크톱은 집에 있다.

```
[노트북 / MacBook]  ──Tailscale(VPN, 암호화)──▶  [데스크톱 Ubuntu 24.04]
  ssh desktop                                     openssh-server (키 인증만)
  Claude 앱 · Antigravity                         tmux 안에서 학습
  브라우저(Isaac 스트리밍)                         Isaac Sim (headless / 스트리밍)
```

**왜 Tailscale인가:** 공유기 포트포워딩 없이 기기끼리 사설 네트워크를 만들어 준다. SSH 포트를 인터넷에 열지 않으니 무작위 공격 대상이 되지 않고, 학교 Wi-Fi처럼 NAT 뒤에서도 대부분 동작한다.

---

## 1. Tailscale 계정 · 노트북/맥북 설치

1. https://tailscale.com 에서 계정을 만든다 (GitHub·Google 계정 로그인 가능). 개인용 무료 플랜으로 충분하다.
2. **노트북(Windows)**: https://tailscale.com/download 에서 설치 → 로그인.
3. **MacBook**: 같은 페이지(또는 App Store)에서 설치 → 같은 계정으로 로그인.

## 2. 데스크톱: Tailscale 설치 (데스크톱 앞에서)

```bash
curl -fsSL https://tailscale.com/install.sh | sh
sudo tailscale up
```
- 출력되는 링크를 브라우저로 열어 **같은 계정**으로 승인한다.
- 확인:
```bash
tailscale status        # 노트북·맥북·데스크톱이 모두 보이면 정상
tailscale ip -4         # 데스크톱의 100.x.y.z 주소 → 아래 표에 기록
```
- Tailscale 관리 화면(https://login.tailscale.com/admin/machines)에서 데스크톱 기기 메뉴 → **Disable key expiry**를 켜 둔다. 켜지 않으면 일정 기간 뒤 재인증이 필요해 원격에서 갑자기 접속이 끊긴다.

| 항목 | 값 |
|---|---|
| 데스크톱 Tailscale 이름 (MagicDNS) | |
| 데스크톱 Tailscale IP (100.x.y.z) | |
| 데스크톱 Ubuntu 사용자 이름 | |

## 3. 데스크톱: SSH 서버 (데스크톱 앞에서)

```bash
sudo apt install -y openssh-server
systemctl status ssh --no-pager      # active 이면 정상
```

## 4. 노트북·맥북: SSH 키 만들고 등록

**노트북 (PowerShell):**
```powershell
ssh-keygen -t ed25519 -C "laptop"
```
```powershell
type $env:USERPROFILE\.ssh\id_ed25519.pub | ssh <사용자>@<Tailscale IP> "mkdir -p ~/.ssh && cat >> ~/.ssh/authorized_keys && chmod 700 ~/.ssh && chmod 600 ~/.ssh/authorized_keys"
```
- 이때 한 번은 Ubuntu 비밀번호를 묻는다.

**MacBook (터미널):**
```bash
ssh-keygen -t ed25519 -C "macbook"
ssh-copy-id <사용자>@<Tailscale IP>
```

**별칭 만들기** — 노트북 `C:\Users\Admin\.ssh\config`, 맥북 `~/.ssh/config`에 추가:
```
Host desktop
    HostName <Tailscale IP 또는 MagicDNS 이름>
    User <사용자>
    IdentityFile ~/.ssh/id_ed25519
    ServerAliveInterval 30
```
- 확인: `ssh desktop` 이 **비밀번호 없이** 접속되면 성공. `ServerAliveInterval`은 Wi-Fi에서 연결이 조용히 끊기는 것을 줄인다.

## 5. 데스크톱: 비밀번호 로그인 끄기 · 방화벽 (데스크톱 앞에서, 권장)

**먼저 4단계의 키 접속이 노트북과 맥북 모두에서 되는지 확인한 뒤에** 한다. 키가 안 되는 상태에서 끄면 원격 접속이 막힌다.

```bash
echo "PasswordAuthentication no" | sudo tee /etc/ssh/sshd_config.d/10-no-password.conf
sudo systemctl restart ssh
```
- 원상복구: `sudo rm /etc/ssh/sshd_config.d/10-no-password.conf && sudo systemctl restart ssh`

**방화벽 (SSH는 Tailscale로만 받기):**
```bash
sudo ufw allow in on tailscale0 to any port 22 proto tcp
sudo ufw enable
sudo ufw status verbose
```
- 원상복구: `sudo ufw disable`

## 6. 데스크톱이 항상 Ubuntu로 켜져 있게 (데스크톱 앞에서)

**부팅 순서**
- GRUB 메뉴의 기본값이 Ubuntu인지 확인한다 (보통 첫 항목). 바꾸려면:
  ```bash
  sudo nano /etc/default/grub     # GRUB_DEFAULT=0 (첫 항목), GRUB_TIMEOUT=5
  sudo update-grub
  ```
- Ubuntu를 별도 SSD에 설치했다면 **BIOS 부팅 순서 1순위를 `ubuntu`** 로 둔다.
- 주의: Windows 업데이트가 BIOS 부팅 순서를 `Windows Boot Manager`로 되돌리는 경우가 있다. Windows를 쓴 뒤에는 Ubuntu로 재부팅해 두는 습관을 들인다.

**절전 끄기**
- 설정 → 전원 → **자동 절전(Automatic Suspend) 끄기**. 또는:
  ```bash
  sudo systemctl mask sleep.target suspend.target hibernate.target hybrid-sleep.target
  ```
- 원상복구: 같은 명령에서 `mask` → `unmask`

**정전 후 자동 켜짐**
- BIOS에서 `Restore on AC Power Loss`(이름은 보드마다 다름) → **Power On**. 외출 중 정전이 나도 다시 켜진다.

## 7. 장시간 작업은 tmux 안에서

```bash
sudo apt install -y tmux
tmux new -s train          # 세션 시작 → 이 안에서 학습 실행
# Ctrl-b 를 누른 뒤 d → 세션에서 빠져나옴 (학습은 계속 돈다)
tmux ls                    # 세션 목록
tmux attach -t train       # 다시 붙기
```
- SSH가 끊기거나 노트북을 덮어도 tmux 안의 작업은 계속 돈다.

## 8. 코드 동기화 · 에이전트 실행 위치

**데스크톱에 저장소 받기:**
```bash
sudo apt install -y git gh
gh auth login --hostname github.com --git-protocol https --web
gh auth setup-git
git clone https://github.com/Kimsoohyeun/physical-ai-portfolio.git ~/Project
git -C ~/Project config user.name "Kimsoohyeun"
git -C ~/Project config user.email "92854883+Kimsoohyeun@users.noreply.github.com"
```
- apt의 `gh`가 너무 오래된 버전이면 GitHub CLI 공식 저장소 설치 방법을 따른다.

**에이전트는 데스크톱 위에서 작업하게 한다** (Isaac·학습 결과를 직접 확인할 수 있게):
- **Claude 데스크톱 앱:** SSH 연결로 원격 PC에서 세션을 여는 기능이 있다. `desktop` 별칭으로 연결을 추가하고 작업 폴더를 `~/Project`로 연다. 원격 쪽에 필요한 설치는 앱 안내를 따른다. *(데스크톱 준비 후 실제로 확인)*
- **Antigravity:** 원격 작업 방법은 Antigravity 문서에서 확인한다. 최소한 `ssh desktop` 접속 후 데스크톱에 설치한 `agy` CLI로 작업할 수 있다. *(미확인)*
- 가벼운 문서 작업은 노트북에서 해도 된다. 어느 쪽이든 `AGENTS.md`의 **시작 시 pull · 작업마다 commit+push** 규칙으로 맞춘다.
- **같은 시간에 노트북과 데스크톱 두 곳에서 같은 저장소를 고치지 않는다.**

## 9. Isaac Sim 화면 보기 (Isaac 설치 후 확인)

- **기본은 화면 없이(headless)** 돌린다. SDG·학습·100회 평가는 화면이 필요 없고, 결과는 로그·영상 파일로 확인한다.
- 장면을 직접 봐야 할 때:
  1. **Isaac Sim 스트리밍** — Isaac Sim은 원격 스트리밍 실행 방식과 전용 클라이언트를 제공한다. 6.2에서의 정확한 실행 방법은 Isaac 설치 절차서에서 공식 문서로 확인한다.
  2. **원격 데스크톱** — Ubuntu 24.04 설정 → 시스템 → 원격 데스크톱(RDP). 노트북은 Windows 기본 "원격 데스크톱 연결", 맥은 Windows App으로 접속.
- 학교 Wi-Fi에서는 화질·지연이 떨어질 수 있다. 무거운 장면은 짧게 확인하고, 시연용 영상은 데스크톱에서 녹화한다.

---

## 10. 확인 체크리스트

- [ ] 강의실(또는 휴대폰 테더링) 네트워크에서 노트북으로 `ssh desktop` 접속 성공
- [ ] MacBook으로 `ssh desktop` 접속 성공
- [ ] 비밀번호 로그인 꺼짐 확인: `ssh -o PubkeyAuthentication=no desktop` 이 **거부**되어야 정상
- [ ] 데스크톱 재부팅 후 Ubuntu로 켜지고, 다시 원격 접속 됨
- [ ] tmux 세션에서 `sleep 600` 실행 → SSH 끊었다가 다시 붙어도 살아 있음
- [ ] 데스크톱 `~/Project`에서 `git pull` / `git push` 동작

결과(Tailscale 이름·IP 제외 가능)를 `ENV_LOCK.md` 2절 데스크톱 항목에 기록한다.

## 11. 문제가 생기면

| 증상 | 확인할 것 |
|---|---|
| `ssh desktop` 시간 초과 | 데스크톱이 켜져 있나, Ubuntu로 부팅됐나, `tailscale status`에서 데스크톱이 online인가 |
| `Permission denied (publickey)` | 4단계 키 등록, `~/.ssh/config`의 `User`·`IdentityFile` |
| 원격에서 갑자기 영영 접속 불가 | Tailscale 키 만료(2단계 Disable key expiry), 정전·Windows 부팅 → 집에 있는 사람에게 재부팅 부탁 또는 귀가 후 확인 |
| 학교 Wi-Fi에서만 안 됨 | 휴대폰 테더링으로 시험해 학교 네트워크 차단인지 구분 |

**참고:** Tailscale 다운로드 https://tailscale.com/download
