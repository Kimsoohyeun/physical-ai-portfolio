"""pytest가 `p2core` 패키지를 찾도록 sim_p2 폴더를 import 경로에 넣는다."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
