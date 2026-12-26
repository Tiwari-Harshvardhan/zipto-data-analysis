import sys
from pathlib import Path

import pandas as pd
from streamlit.testing.v1 import AppTest

APP = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(APP))


def test_frontend_restores_conversation(tmp_path, monkeypatch):
    monkeypatch.setenv("ZIPTTO_CHAT_DB", str(tmp_path / "chats.sqlite3"))
    import agent
    from chat_store import ChatStore

    def answer(question, history_context=""):
        return agent.AgentResult("Example answer", "SELECT 1", "Example",
                                 "Example assumptions", "bar",
                                 pd.DataFrame({"city": ["Mumbai"], "value": [1]}))

    monkeypatch.setattr(agent, "ask", answer)
    app = AppTest.from_file(str(APP / "app.py"), default_timeout=20).run()
    assert not app.exception
    first = app.session_state["session_id"]
    app.chat_input[0].set_value("Compare cities").run()
    assert not app.exception
    assert len(ChatStore().messages(first)) == 2
    next(b for b in app.button if "New conversation" in b.label).click().run()
    assert not app.exception
    assert app.session_state["session_id"] != first
    next(b for b in app.button if b.key == f"session_{first}").click().run()
    assert not app.exception
    assert app.session_state["session_id"] == first
    assert any("Example answer" in m.value for m in app.markdown)
