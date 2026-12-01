"""LAN Pulse HTTP and WebSocket server."""
from __future__ import annotations

import argparse
import json
import os
from uuid import uuid4
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import ValidationError

from .hub import Hub, utc_now
from .protocol import Envelope, HelloPayload, HistoryImportPayload, MessagePayload

hub = Hub()
MAX_FRAME_BYTES = 20 * 1024


@asynccontextmanager
async def lifespan(_: FastAPI):
    hub.peers.clear()
    hub.messages.clear()
    hub.message_ids.clear()
    hub.sequence = 0
    hub.conversation_id = str(uuid4())
    yield
    hub.peers.clear()
    hub.messages.clear()
    hub.message_ids.clear()
    hub.sequence = 0


app = FastAPI(title="LAN Pulse", version="0.1.0", lifespan=lifespan)


@app.get("/health")
async def health() -> JSONResponse:
    return JSONResponse({"status": "ok", "protocol_version": 1,
                         "connected": len(hub.peers), "messages_in_memory": len(hub.messages)})


@app.get("/")
async def index() -> HTMLResponse:
    return HTMLResponse("""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>LAN Pulse</title><style>
*{box-sizing:border-box}body{margin:0;background:#efeae2;font:15px system-ui;color:#17202a}
header{background:#075e54;color:white;padding:16px 20px}main{max-width:900px;margin:24px auto;background:#fff;border-radius:12px;overflow:hidden;box-shadow:0 4px 24px #0002}
#status{font-size:12px;opacity:.8}#feed{height:65vh;min-height:320px;overflow:auto;padding:20px;background:#efeae2}
.msg{max-width:78%;background:#fff;border-radius:10px;padding:10px 13px;margin:8px 0;white-space:pre-wrap;overflow-wrap:anywhere}
.msg.mine{margin-left:auto;background:#d9fdd3}.meta{font-size:11px;color:#667}
form{display:flex;gap:8px;padding:12px}input{min-width:0;flex:1;padding:13px;border:1px solid #ccd;border-radius:8px}button{border:0;border-radius:8px;background:#128c7e;color:white;padding:0 20px;cursor:pointer}
</style></head><body><main><header><strong>LAN Pulse</strong><div id="status">Connecting…</div></header>
<div id="feed" aria-live="polite"></div><form id="send"><input id="text" maxlength="16384" placeholder="Message the shared session…" autocomplete="off"><button>Send</button></form></main>
<script>
const feed=document.querySelector('#feed'),status=document.querySelector('#status'),input=document.querySelector('#text');
const deviceId='web-'+crypto.randomUUID(),participantId='human-'+crypto.randomUUID();
const ws=new WebSocket((location.protocol==='https:'?'wss://':'ws://')+location.host+'/ws');
function add(p,mine=false){const el=document.createElement('div');el.className='msg'+(mine?' mine':'');const meta=document.createElement('div');meta.className='meta';meta.textContent=(p.display_name||p.participant_id||'Participant')+' · '+(p.received_at||'');const body=document.createElement('div');body.textContent=p.content||'';el.append(meta,body);feed.append(el);feed.scrollTop=feed.scrollHeight}
ws.onopen=()=>{status.textContent='Connected';ws.send(JSON.stringify({v:1,type:'hello',payload:{device_id:deviceId,participant_id:participantId,display_name:'Browser user',client_kind:'human'}}))};
ws.onclose=()=>status.textContent='Disconnected · refresh to reconnect';
ws.onerror=()=>status.textContent='Connection error';
ws.onmessage=e=>{const m=JSON.parse(e.data);if(m.type==='message')add(m.payload,m.payload.participant_id===participantId);if(m.type==='presence_snapshot')status.textContent='Connected · '+m.payload.participants.length+' other participant(s)'};
document.querySelector('#send').addEventListener('submit',e=>{e.preventDefault();const content=input.value.trim();if(!content||ws.readyState!==WebSocket.OPEN)return;ws.send(JSON.stringify({v:1,type:'message',payload:{message_id:crypto.randomUUID(),participant_id:participantId,device_id:deviceId,sent_at:new Date().toISOString(),content,content_type:'text'}}));input.value=''});
</script></body></html>""")


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket) -> None:
    peer = None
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
        peer = await hub.connect(websocket, hello.model_dump())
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
                    await hub.publish_message(peer, message.model_dump(mode="json"))
                elif envelope.type == "history_import":
                    history = HistoryImportPayload.model_validate(envelope.payload)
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

    uvicorn.run("lan_pulse.server:app", host=args.host, port=args.port, reload=False)


if __name__ == "__main__":
    main()
