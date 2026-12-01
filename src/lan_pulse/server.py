"""LAN Pulse HTTP and WebSocket server."""
from __future__ import annotations

import argparse
import json
import os
import hmac
import re
import socket
from pathlib import Path
from contextlib import asynccontextmanager
from urllib.parse import urlsplit

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import ValidationError
from zeroconf import ServiceInfo, Zeroconf

from .hub import Hub, utc_now
from .protocol import Envelope, HelloPayload, HistoryImportPayload, MessagePayload
from .storage import HistoryStore

hub = Hub()
MAX_FRAME_BYTES = 20 * 1024


@asynccontextmanager
async def lifespan(_: FastAPI):
    store = HistoryStore()
    hub.storage = store
    hub.peers.clear()
    hub.restore_messages(store.load_messages())
    try:
        yield
    finally:
        hub.peers.clear()
        hub.storage = None
        store.close()


app = FastAPI(title="LAN Pulse", version="0.1.0", lifespan=lifespan)


@app.get("/health")
async def health() -> JSONResponse:
    return JSONResponse({"status": "ok", "protocol_version": 1,
                         "connected": len(hub.peers), "messages_in_memory": len(hub.messages)})


@app.get("/")
async def index() -> HTMLResponse:
    page = Path(__file__).parent / "static" / "index.html"
    return HTMLResponse(page.read_text(encoding="utf-8"))


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket) -> None:
    peer = None
    origin = websocket.headers.get("origin")
    host = websocket.headers.get("host")
    allowed_origins = {
        item.strip().rstrip("/")
        for item in os.getenv("LAN_PULSE_ALLOWED_ORIGINS", "").split(",")
        if item.strip()
    }
    same_origin = bool(origin and host and urlsplit(origin).netloc == host)
    configured_origin = bool(origin and origin.rstrip("/") in allowed_origins)
    if origin and not (same_origin or configured_origin):
        await websocket.close(code=1008, reason="Origin is not allowed")
        return
    await websocket.accept()
    try:
        raw = await websocket.receive_text()
        if len(raw.encode("utf-8")) > MAX_FRAME_BYTES:
            await websocket.close(code=1009, reason="Frame too large")
            return
        hello_envelope = Envelope.model_validate_json(raw)
        if hello_envelope.type != "hello":
            await websocket.close(code=1008, reason="First event must be hello")
            return
        hello = HelloPayload.model_validate(hello_envelope.payload)
        expected_token = os.getenv("LAN_PULSE_TOKEN")
        if expected_token and not hmac.compare_digest(hello.auth_token or "", expected_token):
            await websocket.close(code=1008, reason="Authentication required")
            return
        peer = await hub.connect(websocket, hello.model_dump(exclude={"auth_token"}))
        while True:
            raw = await websocket.receive_text()
            if len(raw.encode("utf-8")) > MAX_FRAME_BYTES:
                await websocket.send_json({"v": 1, "type": "error",
                                           "payload": {"code": "frame_too_large",
                                                       "message": "Maximum frame size exceeded"}})
                continue
            try:
                envelope = Envelope.model_validate_json(raw)
                if envelope.type == "ping":
                    await websocket.send_json({"v": 1, "type": "pong",
                                               "payload": {"server_time": utc_now()}})
                elif envelope.type == "message":
                    message = MessagePayload.model_validate(envelope.payload)
                    if (message.device_id != peer.device_id or
                            message.participant_id != peer.participant_id):
                        raise ValueError("Sender identity does not match this connection")
                    if str(message.conversation_id) != hub.conversation_id:
                        raise ValueError("Message belongs to a different conversation")
                    if len(message.content.encode("utf-8")) > 8 * 1024:
                        raise ValueError("Message content exceeds the 8 KiB UTF-8 limit")
                    await hub.publish_message(peer, message.model_dump(mode="json"))
                elif envelope.type == "history_import":
                    history = HistoryImportPayload.model_validate(envelope.payload)
                    if any(len(message.content.encode("utf-8")) > 8 * 1024
                           for message in history.messages):
                        raise ValueError("Imported message exceeds the 8 KiB UTF-8 limit")
                    await hub.import_history(
                        [message.model_dump(mode="json") for message in history.messages]
                    )
                else:
                    raise ValueError("Unsupported client event")
            except (ValidationError, ValueError) as exc:
                await websocket.send_json({"v": 1, "type": "error",
                                           "payload": {"code": "invalid_event",
                                                       "message": str(exc)[:200]}})
    except WebSocketDisconnect:
        pass
    except (ValidationError, ValueError, json.JSONDecodeError):
        await websocket.close(code=1008, reason="Invalid handshake or protocol")
    finally:
        if peer is not None:
            await hub.disconnect(peer)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the LAN Pulse server")
    parser.add_argument("--host", default=os.getenv("LAN_PULSE_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.getenv("LAN_PULSE_PORT", "8765")))
    args = parser.parse_args()
    import uvicorn

    zeroconf = None
    service_info = None
    advertise_ip = args.host
    if args.host in {"0.0.0.0", "::"}:
        probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            probe.connect(("192.0.2.1", 80))
            advertise_ip = probe.getsockname()[0]
        except OSError:
            advertise_ip = ""
        finally:
            probe.close()
    if advertise_ip not in {"", "127.0.0.1", "localhost", "::1"}:
        try:
            address = socket.inet_aton(advertise_ip)
            host_label = re.sub(r"[^a-zA-Z0-9-]", "-", socket.gethostname().split(".")[0])
            service_name = f"LAN Pulse {host_label}._lan-pulse._tcp.local."
            service_info = ServiceInfo(
                "_lan-pulse._tcp.local.",
                service_name,
                addresses=[address],
                port=args.port,
                properties={"path": "/ws", "protocol": "1"},
                server=f"lan-pulse-{host_label}.local.",
            )
            zeroconf = Zeroconf()
            zeroconf.register_service(service_info)
        except Exception:  # noqa: BLE001 - mDNS is optional; never block server startup.
            if zeroconf is not None:
                zeroconf.close()
            zeroconf = None
            service_info = None

    try:
        uvicorn.run("lan_pulse.server:app", host=args.host, port=args.port, reload=False,
                    ws_max_size=MAX_FRAME_BYTES, ws_max_queue=16)
    finally:
        if zeroconf is not None:
            if service_info is not None:
                zeroconf.unregister_service(service_info)
            zeroconf.close()


if __name__ == "__main__":
    main()
