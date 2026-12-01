"""Tests for durable local conversation history."""
from lan_pulse.storage import HistoryStore


def event(message_id, content):
    return {"v": 1, "type": "message", "payload": {"message_id": message_id, "content": content}}


def test_history_store_survives_reopen(tmp_path):
    path = tmp_path / "history.sqlite3"
    store = HistoryStore(path)
    store.save_events([event("message-1", "persisted locally")])
    store.close()

    reopened = HistoryStore(path)
    assert reopened.load_messages() == [event("message-1", "persisted locally")]
    reopened.close()


def test_history_store_deduplicates_and_keeps_latest_limit(tmp_path):
    store = HistoryStore(tmp_path / "history.sqlite3", limit=2)
    store.save_events([
        event("message-1", "one"),
        event("message-2", "two"),
        event("message-2", "duplicate"),
        event("message-3", "three"),
    ])
    messages = store.load_messages()
    assert [item["payload"]["message_id"] for item in messages] == ["message-2", "message-3"]
    assert messages[0]["payload"]["content"] == "two"
    store.close()
