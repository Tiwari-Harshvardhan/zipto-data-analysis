import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from chat_store import ChatStore


def test_conversations_persist_and_stay_separate(tmp_path):
    path = tmp_path / "chats.sqlite3"
    store = ChatStore(path)
    first = store.create_session()
    second = store.create_session()
    store.add_message(first, "user", "Night margin by city")
    store.add_message(first, "assistant", "Results", {"frame": "example", "sql": "SELECT 1"})
    store.add_message(second, "user", "Refund rate")
    reopened = ChatStore(path)
    assert reopened.get_session(first)["title"] == "Night margin by city"
    assert [m["role"] for m in reopened.messages(first)] == ["user", "assistant"]
    assert reopened.messages(first)[1]["payload"]["sql"] == "SELECT 1"
    assert len(reopened.messages(second)) == 1
    reopened.rename(first, "City analysis")
    assert reopened.get_session(first)["title"] == "City analysis"
    assert len(reopened.list_sessions()) == 2
