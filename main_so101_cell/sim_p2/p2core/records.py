"""에피소드 결과 기록 — 한 줄 = 한 에피소드 jsonl (06 문서 7-1)."""

from __future__ import annotations

import json
from collections.abc import Iterable
from dataclasses import asdict, dataclass, fields
from pathlib import Path

from p2core.judge import FailureType


@dataclass(frozen=True)
class EpisodeRecord:
    method: str  # 예: "rule_oracle", "rule_vision", "act"
    condition: str  # episode.Condition 값
    seed: int
    success: bool
    failure: str | None  # judge.FailureType 값, 성공이면 None
    lifted: bool
    duration_s: float  # 시작 ~ 놓기 완료(성공) 또는 종료(실패)
    retries: int = 0  # Closed-Loop 재시도 횟수
    policy_ckpt: str = ""  # 어느 모델로 낸 숫자인지 되짚기 위해
    sim_version: str = ""
    git_commit: str = ""

    def __post_init__(self) -> None:
        if self.success != (self.failure is None):
            raise ValueError(f"success={self.success}와 failure={self.failure}가 맞지 않는다 (seed {self.seed})")
        if self.failure is not None:
            FailureType(self.failure)  # 모르는 유형이면 ValueError


def write_jsonl(path: Path, records: Iterable[EpisodeRecord]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as f:
        for rec in records:
            f.write(json.dumps(asdict(rec), ensure_ascii=False) + "\n")


def read_jsonl(path: Path) -> list[EpisodeRecord]:
    """모르는 키가 있으면 오류 — 기록 형식이 바뀐 걸 조용히 넘기지 않는다."""
    known = {f.name for f in fields(EpisodeRecord)}
    records: list[EpisodeRecord] = []
    with path.open("r", encoding="utf-8") as f:
        for line_no, line in enumerate(f, start=1):
            if not line.strip():
                continue
            data = json.loads(line)
            unknown = set(data) - known
            if unknown:
                raise ValueError(f"{path}:{line_no} 모르는 키 {sorted(unknown)}")
            records.append(EpisodeRecord(**data))
    return records
