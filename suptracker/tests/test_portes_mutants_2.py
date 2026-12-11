"""Open days red team PO7 (mutation test) on the real warehouse, part 2/2: a file of its own so the CI shards spread the parts
(each mutant that rebuilds the agenda costs ~3 minutes; the whole test made one 45-minute shard, PR #203)."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import test_portes as T  # noqa: E402


@pytest.mark.skipif(not T.REAL_DB.exists(), reason="real warehouse not available")
def test_real_mutants_part_2():
    T.real_mutants(2)
