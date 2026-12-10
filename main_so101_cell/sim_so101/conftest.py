"""pytest가 `so101core` 패키지를 찾도록 sim_so101 폴더를 import 경로에 넣는다."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
