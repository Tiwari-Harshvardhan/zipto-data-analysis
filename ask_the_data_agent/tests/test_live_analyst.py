import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


@pytest.mark.skipif(os.getenv("RUN_OPENROUTER_INTEGRATION") != "1",
                    reason="Live OpenRouter calls are opt-in and may incur charges.")
def test_live_analyst():
    from agent import ask
    result = ask("Which city has the lowest historical night_cm in cm_by_city?")
    assert result.queries, result.answer
    assert result.df is not None and not result.df.empty
