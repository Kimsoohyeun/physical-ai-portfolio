# P1 절차서 — LeRobot 설치 + ACT 시뮬 학습·평가 (데스크톱)

> **목표 (P1 완료 기준):** LeRobot 공식 시뮬 예제로 **ACT 학습 → 평가가 한 번에 돈다.** 성공률·학습 시간·VRAM을 기록한다.
> **실행 장비:** 데스크톱 Ubuntu 24.04 (RTX 4070 Ti SUPER 16 GB, 드라이버 620.73.04, Python 3.12.3). 화면 없이 SSH로 가능 — Isaac Sim은 필요 없다.
> **실행 주체:** 로봇 구동이 아니라 시뮬·설치라서, 데스크톱 Claude 세션(SSH)에서 에이전트가 실행할 수 있다. 단 패키지 설치와 장시간 학습은 **실행 전에 사용자 확인**을 받는다(로보틱스 가이드 2절 "확인 후 실행").
> **왜 ALOHA Transfer Cube인가:** 공식 데이터셋(`lerobot/aloha_sim_transfer_cube_human`, 50 에피소드)과 공식 사전학습 ACT(`lerobot/act_aloha_sim_transfer_cube_human`)가 있고, 모델 카드에 **500회 평가 성공률 83.0%** 가 적혀 있어 내 학습 결과를 비교할 기준선이 된다.

---

## ⚠️ 먼저 알아 둘 점 (2026-12-07 공식 문서 조사 결과)

- 현재 LeRobot(v0.7.x)은 명령이 `lerobot-train` / `lerobot-eval`로 바뀌었다.
- 그런데 **ALOHA 시뮬 + ACT 학습·평가 명령은 현재 문서에 없다.** 모델 카드에 있는 명령은 예전 형식(`python lerobot/scripts/train.py ...`)이다.
- 그래서 아래 명령은 **예전 명령의 인자를 새 CLI에 옮긴 것**이다. 실행 전에 **`--help`로 인자 이름을 확인**하고, 다르면 고쳐서 이 문서에 반영한다(`AGENTS.md` 4절: 모르는 API는 지어내지 않는다).
- `--help`로 확인한 실제 인자는 4단계 표에 기록한다.

---

## 1. 사전 확인 (데스크톱, SSH)

```bash
nvidia-smi --query-gpu=name,driver_version,memory.total,memory.used --format=csv
df -h ~            # 여유 공간 30 GB 이상 권장 (conda 환경 + PyTorch + 데이터셋 + 체크포인트)
python3 --version  # 3.12.x
```

## 2. 설치 (사용자 확인 후 실행)

**2-1. Miniforge (conda)** — LeRobot 문서가 권장하는 환경 관리 도구
```bash
cd ~
wget "https://github.com/conda-forge/miniforge/releases/latest/download/Miniforge3-$(uname)-$(uname -m).sh"
bash Miniforge3-$(uname)-$(uname -m).sh -b -p ~/miniforge3
~/miniforge3/bin/conda init bash
exec bash
```
- `-b`는 질문 없이 설치. 설치 위치 `~/miniforge3`.

**2-2. 전용 환경**
```bash
conda create -y -n lerobot python=3.12
conda activate lerobot
conda install -y ffmpeg -c conda-forge
```
- `ffmpeg`: 데이터셋 영상(AV1)을 디코딩하는 TorchCodec이 필요로 한다. LeRobot 문서: PyTorch 2.10 미만이면 conda의 ffmpeg를 쓴다.

**2-3. LeRobot (소스 설치, ALOHA 시뮬 포함)**
```bash
mkdir -p ~/tools && cd ~/tools
git clone https://github.com/huggingface/lerobot.git
cd lerobot
git describe --tags      # 받은 버전 기록 → ENV_LOCK
pip install -e ".[aloha,training]"
```
- **`training` 추가 필요 (12.07 확인):** `[aloha]`만 깔면 `lerobot-eval`은 되지만 `lerobot-train`이 `ImportError: 'accelerate' is required ... pip install 'lerobot[training]'`로 멈춘다.
- 소스를 프로젝트 저장소 밖(`~/tools/lerobot`)에 둔다. 우리 저장소에는 결과·설정만 넣는다.

**2-4. 설치 확인**
```bash
python -c "import torch; print(torch.__version__, torch.cuda.is_available(), torch.cuda.get_device_name(0))"
python -c "import lerobot, gym_aloha; print('lerobot', lerobot.__version__)"
which lerobot-train lerobot-eval
```
- `True`와 GPU 이름이 나와야 한다. `False`면 멈추고 원인부터 본다(드라이버·PyTorch CUDA 빌드).

**2-5. 화면 없이 렌더링**
```bash
echo 'export MUJOCO_GL=egl' >> ~/.bashrc && source ~/.bashrc
```
- ALOHA 시뮬은 MuJoCo로 그린다. SSH에는 화면이 없으므로 GPU(EGL)로 화면 없이 렌더링한다. LeRobot LIBERO 문서가 헤드리스 서버에 `MUJOCO_GL=egl`을 쓴다. ALOHA에도 같은지는 3단계에서 확인한다.

## ✅ 실행 결과 (2026-12-07, 데스크톱, Claude가 SSH 세션에서 실행)

- 설치: LeRobot 0.7.1 (`v0.7.0-66-g56d1c5b18`), PyTorch 2.15.0+cu132, CUDA 사용 가능. 상세는 `ENV_LOCK.md` 2절.
- **아래 명령의 인자 이름은 모두 그대로 동작했다** (`--policy.path`, `--env.type=aloha`, `--env.task`, `--eval.n_episodes`, `--eval.batch_size`, `--policy.type=act`, `--dataset.repo_id`, `--policy.device`, `--policy.push_to_hub=false`, `--steps`, `--output_dir`, `--job_name`). `--policy.*`는 `--help`에 다 나오지 않지만 받아들여진다.
- `MUJOCO_GL=egl`로 ALOHA 렌더링·영상 저장 정상.
- 3단계 연기 시험: 사전학습 ACT **7/10 성공 (70%, Wilson 95% 39.7~89.2%)**, 19 s. 시드 1000~1009. 영상 `~/lerobot_runs/eval/pretrained_smoke/videos/`.
- 4-1단계: 2,000 스텝 146 s(데이터셋 첫 다운로드 포함), **0.060 s/step**, 기본 batch size **8**, 학습 파라미터 52M, 학습 프로세스 메모리 `mem_gb` 2.09, GPU 전체 사용량 최대 3,088 MiB.
- 4-2단계: 80k 본 학습 tmux `act`, 12.07 22:00~23:28 (**1h28m**, 중간 평가 4회 포함; 22:40쯤 Isaac GUI를 같이 띄운 동안 16.7 → 10.4 step/s로 느려짐). 기본값 `env_eval_freq=20000`, `log_freq=200`, lr `1e-5` 고정. loss 0.124(16k) → 0.064(51k).
- 학습 중 자동 평가(각 50회, 시드 1000~1049): 20k **38%** → 40k **56%** → 60k **58%** → 80k **70%**.
- 5단계(12.08): 내 ACT 80k **68% (34/50, Wilson 54.2~79.2%)**, 사전학습 ACT **70% (35/50, 56.2~80.9%)**, 같은 시드 1000~1049. 쌍 비교: 내 것만 성공 9, 사전학습만 성공 10 → McNemar 정확 검정 p = 1.0 → **차이 없음**. 학습 중 80k 평가(70%)와 단독 평가(68%)가 1회 다른 것은 같은 시드에서도 GPU 연산이 완전히 결정적이지 않기 때문으로 보임(미검증).
- 영상: `~/lerobot_runs/eval/act_tc_80k/videos/`, `~/lerobot_runs/eval/pretrained_50/videos/`, 중간 평가 `~/lerobot_runs/outputs/train/act_tc_80k/eval/videos_step_0X0000/`.

## 3. 연기 시험 — 공식 사전학습 ACT 평가 (짧게)

학습 전에 **환경·렌더링·GPU·평가 파이프라인**이 도는지 먼저 본다. 실패하면 학습해도 평가를 못 한다.

```bash
lerobot-eval --help | less        # 인자 이름 확인 (policy.path, env.type, env.task, eval.n_episodes, eval.batch_size, output_dir 등)

lerobot-eval \
  --policy.path=lerobot/act_aloha_sim_transfer_cube_human \
  --env.type=aloha \
  --env.task=AlohaTransferCube-v0 \
  --eval.n_episodes=10 \
  --eval.batch_size=10 \
  --output_dir=$HOME/lerobot_runs/eval/pretrained_smoke
```
- 정상: 10 에피소드가 끝나고 성공률(`pc_success` 등)과 영상 파일이 `output_dir`에 생긴다.
- 사전학습 모델은 예전 LeRobot으로 만들어졌다. 새 버전에서 그대로 읽히는지는 **미확인**이다. 읽기 오류가 나면 LeRobot 저장소의 `examples/backward_compatibility`를 확인한다.
- 10회라 성공률은 흔들린다. 83% 근처면 정상으로 본다(모델 카드 500회 기준).

## 4. ACT 학습

**4-1. 인자 확인과 짧은 시험 학습 (약 2,000 스텝)** — 메모리·속도 측정용
```bash
lerobot-train --help | less       # dataset.repo_id, policy.type, env.type/env.task, steps, batch_size, eval_freq, save_freq, output_dir, policy.push_to_hub 확인

lerobot-train \
  --policy.type=act \
  --dataset.repo_id=lerobot/aloha_sim_transfer_cube_human \
  --env.type=aloha \
  --env.task=AlohaTransferCube-v0 \
  --policy.device=cuda \
  --policy.push_to_hub=false \
  --steps=2000 \
  --output_dir=outputs/train/act_tc_smoke \
  --job_name=act_tc_smoke
```
- `--output_dir`에는 `~` 대신 `$HOME`을 쓴다(`--x=~/...` 형태에서는 bash가 `~`를 펼치지 않는다). 시작 전에 `mkdir -p ~/lerobot_runs`.
- `--policy.push_to_hub=false`: Hugging Face에 모델을 올리지 않는다(올리려면 계정 토큰 필요).
- 작업 폴더는 `~/lerobot_runs`에서 실행한다(`cd ~/lerobot_runs`). 출력은 `outputs/train/<이름>/`에 생긴다.
- 별도 SSH 창에서 메모리를 본다: `watch -n 5 nvidia-smi` → **최대 VRAM 사용량** 기록.
- 로그의 스텝당 시간으로 본 학습 예상 시간을 계산한다.

| 확인 항목 | 값 |
|---|---|
| 실제 인자 이름 (`--help`) | 위 명령 그대로 동작 (12.07) |
| 기본 batch size / steps | 8 / (지정한 값) |
| 최대 VRAM | GPU 전체 3,088 MiB (`mem_gb` 2.09) |
| 2,000 스텝 걸린 시간 → 80k 예상 시간 | 146 s (0.060 s/step) → 약 80분 + 평가 |

**4-2. 본 학습 (tmux 안에서)** — 사용자 확인 후
```bash
tmux new -s act
conda activate lerobot && cd ~/lerobot_runs
lerobot-train \
  --policy.type=act \
  --dataset.repo_id=lerobot/aloha_sim_transfer_cube_human \
  --env.type=aloha \
  --env.task=AlohaTransferCube-v0 \
  --policy.device=cuda \
  --policy.push_to_hub=false \
  --steps=80000 \
  --output_dir=outputs/train/act_tc_80k \
  --job_name=act_tc_80k \
  2>&1 | tee act_tc_80k.log
# Ctrl-b, d 로 빠져나옴. 다시 보기: tmux attach -t act
```
- **80,000 스텝**: 모델 카드가 83% 성공률을 낸 설정과 맞춘다. 모델 카드는 A100에서 약 1시간 45분이 걸렸다. 4070 Ti SUPER에서는 더 걸린다(4-1에서 측정한 값으로 예상).
- VRAM이 부족하면 batch size를 줄인다. 줄였다면 반드시 기록한다(결과 비교 조건이 달라진다).

## 5. 내 모델 평가

```bash
lerobot-eval \
  --policy.path=outputs/train/act_tc_80k/checkpoints/last/pretrained_model \
  --env.type=aloha \
  --env.task=AlohaTransferCube-v0 \
  --eval.n_episodes=50 \
  --eval.batch_size=10 \
  --output_dir=$HOME/lerobot_runs/eval/act_tc_80k
```
- 50회 평가: 시간이 허락하면 100회. 사전학습 모델도 같은 횟수로 평가해 나란히 비교한다.
- 체크포인트 위치 형식: `outputs/train/<이름>/checkpoints/<스텝 또는 last>/pretrained_model` (공식 문서 확인).

## 6. 결과 기록

| 항목 | 사전학습 ACT (공식) | 내 ACT (80k) |
|---|---|---|
| 평가 에피소드 수 | 50 (시드 1000~1049) | 50 (같은 시드) |
| 성공률 | **70.0%** (56.2~80.9%) · 모델 카드 500회: 83.0% | **68.0%** (54.2~79.2%) |
| 학습 시간 | — (모델 카드 A100 약 1h45m) | 1h28m (RTX 4070 Ti SUPER, 중간 평가 포함) |
| 최대 VRAM | — | GPU 전체 약 3.1~3.6 GB |
| batch size / steps | — | 8 / 80,000 |

- 이 표를 `docs/04_ENGINEERING_LOG_TEMPLATE.md` 양식의 로그로 남기고, `PROGRESS.md` 5절 "ACT 공식 예제 성공률"을 채운다.
- 설치 결과(LeRobot 버전·설치 방식, PyTorch·CUDA 빌드, conda 환경 이름)는 `ENV_LOCK.md` 2절에 적는다.
- 성공·실패 영상 몇 개를 골라 둔다 — 실패 분석(P2)과 발표 자료에 쓴다.
- 학습 출력(`outputs/`)과 데이터셋은 **Git에 넣지 않는다**(`.gitignore`).

## 7. 문제가 생기면

| 증상 | 확인할 것 |
|---|---|
| `torch.cuda.is_available()` = False | PyTorch가 CPU 빌드인지, 드라이버 동작(`nvidia-smi`) |
| 렌더링 오류 (`GLFW`, `EGL`, `display`) | `echo $MUJOCO_GL` = `egl`, 안 되면 `osmesa` 시험 (미확인) |
| 인자 오류 (`unrecognized arguments`) | `--help`로 실제 이름 확인 후 이 문서 수정 |
| 데이터셋 영상 디코딩 오류 | `ffmpeg -version`, conda 환경 안에서 실행했는지 |
| VRAM 부족 (`CUDA out of memory`) | batch size 줄이기, 다른 GPU 프로세스(`nvidia-smi`) |

## 8. 다음 단계

- P1 남은 것: Isaac Sim 6.2 설치(데스크톱 앞에서), ROS 2 Jazzy(P2 연결 시).
- P2: 같은 ACT 파이프라인을 **Isaac 집기 장면 + 규칙 기반 시연 데이터**로 옮긴다. 이번에 확인한 인자·시간·VRAM이 P2 계획의 기준이 된다.

**참고 문서**
- LeRobot 설치: https://huggingface.co/docs/lerobot/installation
- ACT 문서: https://huggingface.co/docs/lerobot/act
- 사전학습 모델 카드: https://huggingface.co/lerobot/act_aloha_sim_transfer_cube_human
- 데이터셋: https://huggingface.co/datasets/lerobot/aloha_sim_transfer_cube_human
