from fastapi.testclient import TestClient

from lan_pulse.server import app


def connect_agent(client):
    websocket = client.websocket_connect("/ws")
    websocket.__enter__()
    websocket.send_json({
        "v": 1, "type": "hello",
        "payload": {"device_id": "dev_testdevice1", "participant_id": "agent-test",
                    "display_name": "Test Agent", "client_kind": "agent"},
    })
    welcome = websocket.receive_json()
    assert welcome["type"] == "welcome"
    assert websocket.receive_json()["type"] == "presence_snapshot"
    assert websocket.receive_json()["type"] == "history_snapshot"
    return websocket, welcome["payload"]["conversation_id"]


def test_health_endpoint():
    with TestClient(app) as client:
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json()["status"] == "ok"


def test_websocket_handshake_and_message_broadcast():
    with TestClient(app) as client:
        with client.websocket_connect("/ws") as websocket:
            websocket.send_json({
                "v": 1, "type": "hello",
                "payload": {"device_id": "dev_testdevice1", "participant_id": "agent-test",
                            "display_name": "Test Agent", "client_kind": "agent"},
            })
            welcome = websocket.receive_json()
            assert welcome["type"] == "welcome"
            assert websocket.receive_json()["type"] == "presence_snapshot"
            assert websocket.receive_json()["type"] == "history_snapshot"
            websocket.send_json({
                "v": 1, "type": "message",
                "payload": {"message_id": "c7d8f1c0-83d4-4ef4-bb3b-9f5a4cb1f311",
                            "conversation_id": welcome["payload"]["conversation_id"],
                            "participant_id": "agent-test", "device_id": "dev_testdevice1",
                            "sent_at": "2026-12-01T12:00:00Z",
                            "content": "hello LAN Pulse", "content_type": "text"},
            })
            event = websocket.receive_json()
            assert event["type"] == "message"
            assert event["payload"]["content"] == "hello LAN Pulse"
            assert event["payload"]["sequence"] == 1


def test_sender_cannot_claim_another_device():
    with TestClient(app) as client:
        with client.websocket_connect("/ws") as websocket:
            websocket.send_json({
                "v": 1, "type": "hello",
                "payload": {"device_id": "dev_testdevice1", "participant_id": "agent-test",
                            "display_name": "Test Agent", "client_kind": "agent"},
            })
            welcome = websocket.receive_json()
            websocket.receive_json()
            websocket.receive_json()
            websocket.send_json({
                "v": 1, "type": "message",
                "payload": {"message_id": "c7d8f1c0-83d4-4ef4-bb3b-9f5a4cb1f312",
                            "conversation_id": welcome["payload"]["conversation_id"],
                            "participant_id": "agent-test", "device_id": "dev_otherdevice",
                            "sent_at": "2026-12-01T12:00:00Z",
                            "content": "spoof", "content_type": "text"},
            })
            event = websocket.receive_json()
            assert event["type"] == "error"
            assert event["payload"]["code"] == "invalid_event"


def test_duplicate_message_id_is_rejected():
    with TestClient(app) as client:
        with client.websocket_connect("/ws") as websocket:
            websocket.send_json({
                "v": 1, "type": "hello",
                "payload": {"device_id": "dev_testdevice1", "participant_id": "agent-test",
                            "display_name": "Test Agent", "client_kind": "agent"},
            })
            welcome = websocket.receive_json()
            websocket.receive_json()
            websocket.receive_json()
            message = {
                "v": 1, "type": "message",
                "payload": {"message_id": "c7d8f1c0-83d4-4ef4-bb3b-9f5a4cb1f313",
                            "conversation_id": welcome["payload"]["conversation_id"],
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
    with TestClient(app) as client:
        first, conversation_id = connect_agent(client)
        first.send_json({
            "v": 1, "type": "message",
            "payload": {"message_id": "c7d8f1c0-83d4-4ef4-bb3b-9f5a4cb1f314",
                        "conversation_id": conversation_id,
                        "participant_id": "agent-test", "device_id": "dev_testdevice1",
                        "sent_at": "2026-12-01T12:00:00Z",
                        "content": "history survives while server runs", "content_type": "text"},
        })
        assert first.receive_json()["type"] == "message"
        with client.websocket_connect("/ws") as second:
            second.send_json({
                "v": 1, "type": "hello",
                "payload": {"device_id": "dev_seconddevice", "participant_id": "agent-two",
                            "display_name": "Second Agent", "client_kind": "agent"},
            })
            assert second.receive_json()["type"] == "welcome"
            assert second.receive_json()["type"] == "presence_snapshot"
            history = second.receive_json()
            assert history["type"] == "history_snapshot"
            assert history["payload"]["messages"][0]["payload"]["content"] == (
                "history survives while server runs"
            )
        first.close()
