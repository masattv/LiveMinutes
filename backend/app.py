import asyncio, json, os, time, secrets
from typing import Dict, List, Optional, AsyncIterator
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from sqlalchemy import text as sql_text

ASR_PROVIDER = os.getenv("ASR_PROVIDER", "mock")
if ASR_PROVIDER == "deepgram":
    from asr.deepgram import DeepgramTranscriber as Provider
else:
    from asr.mock import MockTranscriber as Provider

from summarizer import RollingSummarizer

class Room:
    def __init__(self):
        self.viewers: List[WebSocket] = []
        self.host: Optional[WebSocket] = None
        self.summarizer = RollingSummarizer()
        self.seq = 0

rooms: Dict[str, Room] = {}

DB_URL = os.getenv("DB_URL", "sqlite+aiosqlite:///./app.db")
engine = create_async_engine(DB_URL, future=True, echo=False)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False)

async def init_db():
    async with engine.begin() as conn:
        await conn.execute(sql_text("""
        CREATE TABLE IF NOT EXISTS rooms(
            id TEXT PRIMARY KEY,
            pin TEXT,
            started_at REAL,
            ended_at REAL,
            retention_days INTEGER DEFAULT 7,
            save_audio INTEGER DEFAULT 0
        );"""))
        await conn.execute(sql_text("""
        CREATE TABLE IF NOT EXISTS subtitle_events(
            room_id TEXT, seq INTEGER, text TEXT, is_final INTEGER, ts REAL
        );"""))
        await conn.execute(sql_text("""
        CREATE TABLE IF NOT EXISTS summaries(
            room_id TEXT, type TEXT, text TEXT, created_at REAL
        );"""))
        await conn.execute(sql_text("""
        CREATE TABLE IF NOT EXISTS consents(
            room_id TEXT, acknowledged_by TEXT, ts REAL, ip TEXT
        );"""))

app = FastAPI(title="LiveMinutes API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True, allow_methods=["*"], allow_headers=["*"],
)

@app.on_event("startup")
async def on_startup():
    await init_db()

class CreateRoomReq(BaseModel):
    retention_days: int = 7
    save_audio: bool = False

class CreateRoomRes(BaseModel):
    room_id: str
    pin: str

@app.post("/rooms", response_model=CreateRoomRes)
async def create_room(req: CreateRoomReq):
    room_id = secrets.token_hex(4)
    pin = str(secrets.randbelow(900000) + 100000)
    async with engine.begin() as conn:
        await conn.execute(sql_text(
            "INSERT INTO rooms(id, pin, started_at, retention_days, save_audio) VALUES(:id,:pin,:ts,:rd,:sa)"
        ), {"id": room_id, "pin": pin, "ts": time.time(), "rd": req.retention_days, "sa": 1 if req.save_audio else 0})
    rooms[room_id] = Room()
    return CreateRoomRes(room_id=room_id, pin=pin)

class ConsentReq(BaseModel):
    room_id: str
    acknowledged_by: str = "host"

@app.post("/consent")
async def consent(req: ConsentReq):
    async with engine.begin() as conn:
        await conn.execute(sql_text(
            "INSERT INTO consents(room_id, acknowledged_by, ts, ip) VALUES(:r,:a,:ts,:ip)"
        ), {"r": req.room_id, "a": req.acknowledged_by, "ts": time.time(), "ip": "127.0.0.1"})
    return {"ok": True}

async def iter_ws_binary(ws: WebSocket):
    try:
        while True:
            msg = await ws.receive()
            if msg["type"] == "websocket.receive" and "bytes" in msg:
                yield msg["bytes"]
            elif msg["type"] == "websocket.disconnect":
                break
    except WebSocketDisconnect:
        return

async def broadcast(room_id: str, payload: dict):
    r = rooms.get(room_id)
    if not r: return
    dead = []
    for vw in r.viewers:
        try:
            await vw.send_text(json.dumps(payload, ensure_ascii=False))
        except Exception:
            dead.append(vw)
    for d in dead:
        r.viewers.remove(d)

@app.websocket("/ws/host")
async def ws_host(ws: WebSocket, room: str = Query(...), pin: str = Query(...)):
    await ws.accept()
    async with engine.begin() as conn:
        res = await conn.execute(sql_text("SELECT pin FROM rooms WHERE id=:id"), {"id": room})
        row = res.fetchone()
    if not row or row[0] != pin:
        await ws.send_text(json.dumps({"type":"error","message":"invalid room or pin"}))
        await ws.close(); return
    r = rooms.setdefault(room, Room())
    r.host = ws
    provider = Provider()

    async def handle_browser_stt_text():
        try:
            while True:
                msg = await ws.receive()
                if msg["type"] != "websocket.receive": continue
                if "text" in msg:
                    try: data = json.loads(msg["text"])
                    except Exception: continue
                    if data.get("type") == "transcript":
                        r.summarizer.add(data.get("text",""))
                        payload = {"type":"subtitle_event","seq":r.seq,"text":data.get("text",""),
                                   "is_final": bool(data.get("final", False)),"ts": time.time()}
                        async with engine.begin() as conn:
                            await conn.execute(sql_text(
                                "INSERT INTO subtitle_events(room_id, seq, text, is_final, ts) VALUES(:r,:s,:t,:f,:ts)"
                            ), {"r": room, "s": r.seq, "t": payload["text"], "f": 1 if payload["is_final"] else 0, "ts": payload["ts"]})
                        await broadcast(room, payload)
                        r.seq += 1
                        mini = r.summarizer.mini()
                        if mini: await broadcast(room, {"type":"summary_event","mode":"mini","text":mini,"ts":time.time()})
                        para = r.summarizer.para()
                        if para: await broadcast(room, {"type":"summary_event","mode":"para","text":para,"ts":time.time()})
                elif "bytes" in msg:
                    break
        except WebSocketDisconnect:
            return

    async def handle_binary_audio():
        try:
            async def chunks():
                async for c in iter_ws_binary(ws):
                    yield c
            async for ev in provider.stream(chunks()):
                r.summarizer.add(ev.get("text",""))
                payload = {"type":"subtitle_event","seq":r.seq,"text":ev.get("text",""),
                           "is_final": bool(ev.get("final", False)),"ts": time.time()}
                async with engine.begin() as conn:
                    await conn.execute(sql_text(
                        "INSERT INTO subtitle_events(room_id, seq, text, is_final, ts) VALUES(:r,:s,:t,:f,:ts)"
                    ), {"r": room, "s": r.seq, "t": payload["text"], "f": 1 if payload["is_final"] else 0, "ts": payload["ts"]})
                await broadcast(room, payload)
                r.seq += 1
                mini = r.summarizer.mini()
                if mini: await broadcast(room, {"type":"summary_event","mode":"mini","text":mini,"ts":time.time()})
                para = r.summarizer.para()
                if para: await broadcast(room, {"type":"summary_event","mode":"para","text":para,"ts":time.time()})
        except WebSocketDisconnect:
            return

    browser_task = asyncio.create_task(handle_browser_stt_text())
    binary_task = asyncio.create_task(handle_binary_audio())
    done, pending = await asyncio.wait({browser_task, binary_task}, return_when=asyncio.FIRST_COMPLETED)
    for t in pending: t.cancel()
    if rooms.get(room): rooms[room].host = None

@app.websocket("/ws/view")
async def ws_view(ws: WebSocket, room: str = Query(...)):
    await ws.accept()
    r = rooms.setdefault(room, Room())
    r.viewers.append(ws)
    try:
        while True:
            await asyncio.sleep(60)
    except WebSocketDisconnect:
        pass
    finally:
        if ws in r.viewers:
            r.viewers.remove(ws)
