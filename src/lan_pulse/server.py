"""LAN Pulse HTTP and WebSocket server."""
from __future__ import annotations

import argparse
import json
import os
from contextlib import asynccontextmanager
from urllib.parse import urlsplit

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
<html lang="en">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>LAN Pulse</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#e9edef;color:#17202a;font:15px system-ui,-apple-system,sans-serif}
main{width:min(980px,100%);height:100dvh;margin:auto;background:#fff;display:flex;flex-direction:column;box-shadow:0 0 24px #0001}
header{background:#075e54;color:#fff;padding:14px 18px;display:flex;align-items:center;gap:12px}
.brand{font-weight:700;font-size:18px}.status{font-size:12px;opacity:.85;margin-top:2px}
.actions{margin-left:auto;display:flex;gap:8px}button,.file-button{border:0;border-radius:7px;padding:9px 12px;background:#128c7e;color:#fff;cursor:pointer;font:inherit}
#feed{flex:1;overflow:auto;padding:18px;background-color:#efeae2;background-image:radial-gradient(#d7d0c5 0.6px,transparent 0.6px);background-size:16px 16px}
.msg{width:fit-content;max-width:min(78%,680px);background:#fff;border-radius:9px;padding:8px 11px;margin:7px 0;box-shadow:0 1px 1px #0001;overflow-wrap:anywhere}
.msg.mine{margin-left:auto;background:#d9fdd3}.meta{font-size:11px;color:#667;margin-bottom:4px}.body{white-space:pre-wrap;line-height:1.4}
form{display:flex;gap:9px;padding:12px;background:#f0f2f5}input[type=text]{min-width:0;flex:1;padding:12px 14px;border:0;border-radius:22px;font:inherit;outline:none}
#notice{padding:5px 14px;background:#fff7db;color:#66521c;font-size:12px;display:none}
@media(max-width:600px){.msg{max-width:90%}header{padding:12px}.actions button,.file-button{padding:8px;font-size:12px}#feed{padding:12px}}
</style>
</head>
<body><main>
<header><div><div class="brand">LAN Pulse</div><div class="status" id="status">Connecting…</div></div>
<div class="actions"><button id="export">Export</button><label class="file-button" for="import">Import</label><input id="import" type="file" accept="application/json,.json" hidden></div></header>
<div id="notice"></div><div id="feed" aria-live="polite"></div>
<form id="send"><input id="text" type="text" maxlength="8192" placeholder="Message the shared session…" autocomplete="off"><button>Send</button></form>
</main>
<script>
const feed=document.querySelector('#feed'),status=document.querySelector('#status'),input=document.querySelector('#text'),notice=document.querySelector('#notice');
function uuid(){if(crypto.randomUUID)return crypto.randomUUID();const bytes=new Uint8Array(16);crypto.getRandomValues(bytes);bytes[6]=(bytes[6]&15)|64;bytes[8]=(bytes[8]&63)|128;const hex=[...bytes].map(x=>x.toString(16).padStart(2,'0'));return hex.slice(0,4).join('')+'-'+hex.slice(4,6).join('')+'-'+hex.slice(6,8).join('')+'-'+hex.slice(8,10).join('')+'-'+hex.slice(10).join('')}
const deviceId='web-'+uuid(),participantId='human-'+uuid();
let conversationId=null,db=null,ws=null,reconnectDelay=1000,historyBatchCount=0,historyBatchReceived=0,remoteHistoryIds=new Set(),remoteHistoryCount=0,remoteOldestTimestamp=null;
function openDatabase(){if(db)return Promise.resolve(db);return new Promise((resolve,reject)=>{const request=indexedDB.open('lan-pulse-local',1);request.onupgradeneeded=()=>{if(!request.result.objectStoreNames.contains('messages'))request.result.createObjectStore('messages',{keyPath:'message_id'})};request.onsuccess=()=>{db=request.result;resolve(db)};request.onerror=()=>reject(request.error)})}
function allMessages(){return new Promise((resolve,reject)=>{const request=db.transaction('messages','readonly').objectStore('messages').getAll();request.onsuccess=()=>resolve(request.result);request.onerror=()=>reject(request.error)})}
function saveMessage(message){return new Promise((resolve,reject)=>{const tx=db.transaction('messages','readwrite'),store=tx.objectStore('messages'),request=store.get(message.message_id);request.onsuccess=()=>{if(!request.result)store.add(message)};tx.oncomplete=()=>resolve();tx.onerror=()=>reject(tx.error);tx.onabort=()=>reject(tx.error)})}
function renderMessage(p){if(document.querySelector('[data-message-id="'+CSS.escape(p.message_id)+'"]'))return;const el=document.createElement('div');el.className='msg'+(p.participant_id===participantId?' mine':'');el.dataset.messageId=p.message_id;const meta=document.createElement('div');meta.className='meta';meta.textContent=(p.sender_name||p.participant_id||'Participant')+' · '+new Date(p.sent_at||p.received_at||Date.now()).toLocaleTimeString();const body=document.createElement('div');body.className='body';body.textContent=p.content||'';el.append(meta,body);feed.append(el);feed.scrollTop=feed.scrollHeight}
async function showAllLocal(){const items=await allMessages();items.sort((a,b)=>new Date(a.sent_at||0)-new Date(b.sent_at||0));feed.replaceChildren();items.forEach(renderMessage)}
async function storeEvents(events){for(const event of events){if(event&&event.payload&&event.payload.message_id){await saveMessage(event.payload);renderMessage(event.payload)}}}
function sendHistoryBatches(messages){if(ws.readyState!==WebSocket.OPEN)return;let batch=[];for(const message of messages){const candidate=batch.concat([message]);const frame=JSON.stringify({v:1,type:'history_import',payload:{messages:candidate}});if(batch.length&&(new TextEncoder().encode(frame).length>12*1024||candidate.length>500)){ws.send(JSON.stringify({v:1,type:'history_import',payload:{messages:batch}}));batch=[message]}else{batch=candidate}}if(batch.length)ws.send(JSON.stringify({v:1,type:'history_import',payload:{messages:batch}}))}
async function syncLocalHistory(){const local=(await allMessages()).sort((a,b)=>new Date(a.sent_at||0)-new Date(b.sent_at||0));let missing=local.filter(x=>!remoteHistoryIds.has(x.message_id)&&(remoteHistoryCount<10000||remoteOldestTimestamp===null||Date.parse(x.sent_at)>=remoteOldestTimestamp));const capacity=remoteHistoryCount<10000?10000-remoteHistoryCount:10000;sendHistoryBatches(missing.slice(-capacity));status.textContent='Connected · conversation synced'}
function connectSocket(){
ws=new WebSocket((location.protocol==='https:'?'wss://':'ws://')+location.host+'/ws');
ws.onopen=async()=>{reconnectDelay=1000;try{await openDatabase();await showAllLocal();status.textContent='Connected · syncing conversation';ws.send(JSON.stringify({v:1,type:'hello',payload:{device_id:deviceId,participant_id:participantId,display_name:'Browser user',client_kind:'human'}}))}catch(error){notice.textContent='Local history unavailable: '+error.message;notice.style.display='block'}};
ws.onclose=()=>{status.textContent='Disconnected · reconnecting…';setTimeout(connectSocket,reconnectDelay);reconnectDelay=Math.min(reconnectDelay*2,15000)};
ws.onerror=()=>status.textContent='Connection error';
async function handleServerMessage(m){
if(m.type==='welcome'){conversationId=m.payload.conversation_id}
if(m.type==='presence_snapshot'){status.textContent='Connected · '+m.payload.participants.length+' other participant(s)'}
if(m.type==='history_snapshot'){historyBatchCount=m.payload.batch_count;historyBatchReceived=0;remoteHistoryIds=new Set();remoteHistoryCount=m.payload.total_messages;remoteOldestTimestamp=null;if(historyBatchCount===0)await syncLocalHistory()}
if(m.type==='history_batch'){for(const event of m.payload.messages||[]){if(event.payload){remoteHistoryIds.add(event.payload.message_id);const stamp=Date.parse(event.payload.sent_at||0);if(!Number.isNaN(stamp)&&(remoteOldestTimestamp===null||stamp<remoteOldestTimestamp))remoteOldestTimestamp=stamp}}await storeEvents(m.payload.messages||[]);historyBatchReceived++;if(historyBatchReceived>=historyBatchCount)await syncLocalHistory()}
if(m.type==='history_update'){for(const event of m.payload.messages||[]){if(event.payload&&!remoteHistoryIds.has(event.payload.message_id)){remoteHistoryIds.add(event.payload.message_id);remoteHistoryCount=Math.min(10000,remoteHistoryCount+1)}}await storeEvents(m.payload.messages||[])}
if(m.type==='message'){if(!remoteHistoryIds.has(m.payload.message_id)){remoteHistoryIds.add(m.payload.message_id);remoteHistoryCount=Math.min(10000,remoteHistoryCount+1)}await storeEvents([m])}
if(m.type==='presence_joined'||m.type==='presence_left'){status.textContent='Connected · participant activity updated'}
if(m.type==='error'){notice.textContent=m.payload.message||'A protocol error occurred';notice.style.display='block'}
}
let messageQueue=Promise.resolve();
ws.onmessage=e=>{messageQueue=messageQueue.then(()=>handleServerMessage(JSON.parse(e.data))).catch(error=>{notice.textContent='Message processing failed: '+error.message;notice.style.display='block'})};
}
connectSocket();
document.querySelector('#send').addEventListener('submit',e=>{e.preventDefault();const content=input.value.trim();if(!content||ws.readyState!==WebSocket.OPEN||!conversationId)return;if(new TextEncoder().encode(content).length>8192){notice.textContent='Message exceeds the 8 KiB UTF-8 limit';notice.style.display='block';return}ws.send(JSON.stringify({v:1,type:'message',payload:{message_id:uuid(),conversation_id:conversationId,participant_id:participantId,device_id:deviceId,sent_at:new Date().toISOString(),content,content_type:'text'}}));input.value=''});
document.querySelector('#export').addEventListener('click',async()=>{const messages=(await allMessages()).sort((a,b)=>new Date(a.sent_at||0)-new Date(b.sent_at||0)).slice(-10000);const data={format:'lan-pulse-export',version:1,exported_at:new Date().toISOString(),messages};const blob=new Blob([JSON.stringify(data,null,2)],{type:'application/json'});const url=URL.createObjectURL(blob);const a=document.createElement('a');a.href=url;a.download='lan-pulse-conversation.json';a.click();URL.revokeObjectURL(url)});
document.querySelector('#import').addEventListener('change',async e=>{const file=e.target.files[0];if(!file)return;try{if(file.size>100*1024*1024)throw new Error('Import file exceeds the 25 MB limit');const data=JSON.parse(await file.text());if(data.format!=='lan-pulse-export'||data.version!==1||!Array.isArray(data.messages))throw new Error('This is not a supported LAN Pulse export');const messages=data.messages;if(messages.length>10000)throw new Error('Import contains more than 10,000 messages');for(const m of messages){if(!m||! /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i.test(m.message_id)||! /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i.test(m.conversation_id)||typeof m.participant_id!=='string'||m.participant_id.length>80||typeof m.device_id!=='string'||m.device_id.length<8||m.device_id.length>80||typeof m.content!=='string'||!m.content.length||m.content.length>8192||new TextEncoder().encode(m.content).length>8192||[...m.content].some(ch=>{const n=ch.charCodeAt(0);return n<32&&n!==9&&n!==10&&n!==13})||typeof m.sent_at!=='string'||Number.isNaN(Date.parse(m.sent_at))||(m.content_type!=='text'))throw new Error('Import contains an invalid message');await saveMessage(m)}await showAllLocal();if(ws.readyState===WebSocket.OPEN)sendHistoryBatches(messages);notice.textContent='Imported '+messages.length+' messages. Original authors and device IDs were preserved.';notice.style.display='block'}catch(error){notice.textContent='Import failed: '+error.message;notice.style.display='block'}finally{e.target.value=''}});

</script></body></html>""")


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket) -> None:
    peer = None
    origin = websocket.headers.get("origin")
    host = websocket.headers.get("host")
    if origin and (not host or urlsplit(origin).netloc != host):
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

    uvicorn.run("lan_pulse.server:app", host=args.host, port=args.port, reload=False,
                ws_max_size=MAX_FRAME_BYTES, ws_max_queue=16)


if __name__ == "__main__":
    main()
