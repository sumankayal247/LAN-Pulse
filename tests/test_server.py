import json

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from lan_pulse.hub import Hub
from lan_pulse.server import app


def handshake(websocket, device_id="dev_testdevice1", participant_id="agent-test",
              display_name="Test Agent", auth_token=None):
    websocket.send_json({
        "v": 1, "type": "hello",
        "payload": {"device_id": device_id, "participant_id": participant_id,
                    "display_name": display_name, "client_kind": "agent", "auth_token": auth_token},
    })
    welcome = websocket.receive_json()
    assert welcome["type"] == "welcome"
    assert websocket.receive_json()["type"] == "presence_snapshot"
    history = websocket.receive_json()
    assert history["type"] == "history_snapshot"
    messages = []
    for _ in range(history["payload"]["batch_count"]):
        batch = websocket.receive_json()
        assert batch["type"] == "history_batch"
        messages.extend(batch["payload"]["messages"])
    history["payload"]["messages"] = messages
    return welcome["payload"]["conversation_id"], history


def test_health_endpoint():
    with TestClient(app) as client:
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json()["status"] == "ok"


def test_websocket_handshake_and_message_broadcast():
    with TestClient(app) as client, client.websocket_connect("/ws") as websocket:
        conversation_id, _ = handshake(websocket)
        websocket.send_json({
            "v": 1, "type": "message",
            "payload": {"message_id": "c7d8f1c0-83d4-4ef4-bb3b-9f5a4cb1f311",
                        "conversation_id": conversation_id,
                        "participant_id": "agent-test", "device_id": "dev_testdevice1",
                        "sent_at": "2026-12-01T12:00:00Z",
                        "content": "hello LAN Pulse", "content_type": "text"},
        })
        event = websocket.receive_json()
        assert event["type"] == "message"
        assert event["payload"]["content"] == "hello LAN Pulse"
        assert event["payload"]["sequence"] == 1


def test_sender_cannot_claim_another_device():
    with TestClient(app) as client, client.websocket_connect("/ws") as websocket:
        conversation_id, _ = handshake(websocket)
        websocket.send_json({
            "v": 1, "type": "message",
            "payload": {"message_id": "c7d8f1c0-83d4-4ef4-bb3b-9f5a4cb1f312",
                        "conversation_id": conversation_id,
                        "participant_id": "agent-test", "device_id": "dev_otherdevice",
                        "sent_at": "2026-12-01T12:00:00Z",
                        "content": "spoof", "content_type": "text"},
        })
        event = websocket.receive_json()
        assert event["type"] == "error"
        assert event["payload"]["code"] == "invalid_event"


def test_duplicate_message_id_is_rejected():
    with TestClient(app) as client, client.websocket_connect("/ws") as websocket:
        conversation_id, _ = handshake(websocket)
        message = {
            "v": 1, "type": "message",
            "payload": {"message_id": "c7d8f1c0-83d4-4ef4-bb3b-9f5a4cb1f313",
                        "conversation_id": conversation_id,
                        "participant_id": "agent-test", "device_id": "dev_testdevice1",
                        "sent_at": "2026-12-01T12:00:00Z",
                        "content": "once only", "content_type": "text"},
        }
        websocket.send_json(message)
        assert websocket.receive_json()["type"] == "message"
        websocket.send_json(message)
        error = websocket.receive_json()
        assert error["type"] == "error"
        assert "Duplicate message ID" in error["payload"]["message"]


def test_new_peer_receives_current_in_memory_history():
    with TestClient(app) as client, client.websocket_connect("/ws") as first:
            conversation_id, _ = handshake(first)
            first.send_json({
                "v": 1, "type": "message",
                "payload": {"message_id": "c7d8f1c0-83d4-4ef4-bb3b-9f5a4cb1f314",
                            "conversation_id": conversation_id,
                            "participant_id": "agent-test", "device_id": "dev_testdevice1",
                            "sent_at": "2026-12-01T12:00:00Z",
                            "content": "history survives while server runs",
                            "content_type": "text"},
            })
            assert first.receive_json()["type"] == "message"
            with client.websocket_connect("/ws") as second:
                _, history = handshake(second, "dev_seconddevice", "agent-two", "Second Agent")
                assert history["type"] == "history_snapshot"
                assert history["payload"]["messages"][0]["payload"]["content"] == (
                    "history survives while server runs"
                )


def test_imported_history_is_broadcast_and_preserves_authorship():
    with TestClient(app) as client, client.websocket_connect("/ws") as importer:
            handshake(importer)
            with client.websocket_connect("/ws") as observer:
                handshake(observer, "dev_observer1", "agent-observer", "Observer")
                imported = {
                    "message_id": "c7d8f1c0-83d4-4ef4-bb3b-9f5a4cb1f315",
                    "conversation_id": "00000000-0000-0000-0000-000000000099",
                    "participant_id": "historical-agent",
                    "device_id": "dev_originaldevice",
                    "sent_at": "2026-11-30T12:00:00Z",
                    "content": "old imported message",
                    "content_type": "text",
                    "sender_name": "Original Agent",
                }
                importer.send_json({
                    "v": 1, "type": "history_import", "payload": {"messages": [imported]},
                })
                event = observer.receive_json()
                assert event["type"] == "history_update"
                payload = event["payload"]["messages"][0]["payload"]
                assert payload["participant_id"] == "historical-agent"
                assert payload["device_id"] == "dev_originaldevice"
                assert payload["sender_name"] == "Original Agent"


def test_single_conversation_and_history_survive_server_restart():
    with TestClient(app) as first_client, first_client.websocket_connect("/ws") as first_socket:
        first_conversation_id, _ = handshake(first_socket)
        first_socket.send_json({
            "v": 1,
            "type": "message",
            "payload": {
                "message_id": "c7d8f1c0-83d4-4ef4-bb3b-9f5a4cb1f316",
                "conversation_id": first_conversation_id,
                "participant_id": "agent-test",
                "device_id": "dev_testdevice1",
                "sent_at": "2026-12-01T12:00:00Z",
                "content": "survives server restart",
                "content_type": "text",
            },
        })
        assert first_socket.receive_json()["type"] == "message"
    with TestClient(app) as second_client, second_client.websocket_connect("/ws") as second_socket:
        second_conversation_id, history = handshake(second_socket)
        assert second_conversation_id == first_conversation_id
        assert history["payload"]["messages"][0]["payload"]["content"] == (
            "survives server restart"
        )



def test_history_batches_stay_within_utf8_frame_budget():
    events = [
        {"v": 1, "type": "message",
         "payload": {"message_id": str(index), "content": "🙂" * 2000}}
        for index in range(3)
    ]
    batches = Hub._split_history_batches(events)
    assert len(batches) > 1
    for batch in batches:
        frame = {"v": 1, "type": "history_batch", "payload": {"messages": batch}}
        assert len(json.dumps(frame, ensure_ascii=False).encode("utf-8")) <= 12 * 1024


def test_home_page_serves_the_chat_interface():
    with TestClient(app) as client:
        response = client.get("/")
        assert response.status_code == 200
        assert "LAN Pulse" in response.text
        assert "Export" in response.text
        assert "indexedDB" in response.text


def test_server_accepts_valid_shared_token(monkeypatch):
    monkeypatch.setenv("LAN_PULSE_TOKEN", "test-token-that-is-long-enough")
    with TestClient(app) as client, client.websocket_connect("/ws") as websocket:
        conversation_id, _ = handshake(websocket, auth_token="test-token-that-is-long-enough")
        assert conversation_id


def test_server_rejects_missing_shared_token(monkeypatch):
    monkeypatch.setenv("LAN_PULSE_TOKEN", "test-token-that-is-long-enough")
    with (
        TestClient(app) as client,
        pytest.raises(WebSocketDisconnect),
        client.websocket_connect("/ws") as websocket,
    ):
                websocket.send_json({
                    "v": 1,
                    "type": "hello",
                    "payload": {
                        "device_id": "dev_testdevice1",
                        "participant_id": "agent-test",
                        "display_name": "Test Agent",
                        "client_kind": "agent",
                    },
                })
                websocket.receive_json()
