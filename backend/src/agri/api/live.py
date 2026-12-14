"""Voice call with the advisor over the Gemini Live API.

The browser sends 16 kHz PCM and plays back 24 kHz PCM; this relay keeps the API key on the server and runs the same
tools as the chat, so doses and water amounts still come from the deterministic services. Unlike the chat, a spoken
answer cannot be checked for invented numbers before the farmer hears it.
"""
from __future__ import annotations

import asyncio
import json
import logging
import socket
from datetime import date
from functools import lru_cache
from uuid import UUID

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from google import genai
from google.genai import live as genai_live
from google.genai import types
from langchain_core.messages import HumanMessage

from agri.agent.graph import SYSTEM_PROMPT, context_note
from agri.agent.tools import ALL_TOOLS, land_context
from agri.config import get_settings
from agri.db.pool import connection
from agri.security import decode_token
from agri.services.speech import VOICE
from agri.weather.factory import make_provider

log = logging.getLogger(__name__)
router = APIRouter()

MAX_CALL_S = 10 * 60  # an open microphone costs money
HISTORY = 10
VOICE_RULES = """
You are on a voice call with the farmer. Answer in one to three short spoken sentences, with no lists, symbols or
markdown. Ask one question at a time."""

# Without a named voice the model picks one itself, and the voice changed during a call. Same voice as chat playback.
SPEECH = types.SpeechConfig(voice_config=types.VoiceConfig(
    prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=VOICE)))
# With the default (high) sensitivity, light background noise counted as the farmer speaking: the model stopped
# talking and listened. Low sensitivity and a longer run of speech before it counts ignore short noises; a longer
# silence before the turn ends lets the farmer pause without being cut off.
LISTENING = types.RealtimeInputConfig(automatic_activity_detection=types.AutomaticActivityDetection(
    start_of_speech_sensitivity=types.StartSensitivity.START_SENSITIVITY_LOW,
    end_of_speech_sensitivity=types.EndSensitivity.END_SENSITIVITY_LOW,
    prefix_padding_ms=300,
    silence_duration_ms=800))

HOST = "generativelanguage.googleapis.com"
_sdk_connect = genai_live.ws_connect


@lru_cache
def _ipv6_works() -> bool:
    try:
        address = socket.getaddrinfo(HOST, 443, socket.AF_INET6, socket.SOCK_STREAM)[0][4]
        with socket.socket(socket.AF_INET6, socket.SOCK_STREAM) as s:
            s.settimeout(2)
            s.connect(address)
        return True
    except OSError:
        return False


def _connect(*args, **kwargs):
    """On a network with broken IPv6 every v6 address is tried first and the handshake times out. The SDK drops
    socket options given through http_options, so the address family is chosen here."""
    if not _ipv6_works():
        kwargs["family"] = socket.AF_INET
    return _sdk_connect(*args, **kwargs)


genai_live.ws_connect = _connect


def declarations() -> list[types.Tool]:
    """The chat's tools as Live function declarations (the caller's identity is never a parameter)."""
    return [types.Tool(function_declarations=[
        types.FunctionDeclaration(name=t.name, description=t.description,
                                  parameters_json_schema=t.tool_call_schema.model_json_schema())
        for t in ALL_TOOLS])]


def run_tool(name: str, args: dict, cfg: dict) -> str:
    tool = next((t for t in ALL_TOOLS if t.name == name), None)
    if tool is None:
        return f"unknown tool {name}"
    try:
        return str(tool.invoke(args, {"configurable": cfg}))
    except Exception as e:  # the call goes on; the model tells the farmer it could not look this up
        log.exception("tool %s failed during a call", name)
        return f"error: {type(e).__name__}"


def open_call(token: str, land_id: str | None, session_id: str | None, lang: str) -> dict:
    """Check who is calling and what they may see, and build the instruction. Raises PermissionError."""
    uid = decode_token(token) if token else None
    if not uid:
        raise PermissionError("unauthorized")
    with connection() as conn:
        user = conn.execute("select id, is_active from users where id=%s", (uid,)).fetchone()
        if not user or not user["is_active"]:
            raise PermissionError("unauthorized")
        past = []
        if session_id:
            sess = conn.execute("select * from chat_sessions where id=%s and user_id=%s", (UUID(session_id), uid)).fetchone()
            if not sess:
                raise PermissionError("not_found")
            land_id = str(sess["land_id"]) if sess["land_id"] else None
            past = conn.execute("select role, content from (select id, role, content from chat_messages where session_id=%s "
                                "and role in ('user','assistant') and tool_calls is null order by id desc limit %s) t order by id",
                                (sess["id"], HISTORY)).fetchall()
        elif land_id and not conn.execute("select 1 from lands where id=%s and user_id=%s", (UUID(land_id), uid)).fetchone():
            raise PermissionError("not_found")
    cfg = {"user_id": str(uid), "land_id": land_id, "weather": make_provider(), "today": None}
    facts = ""
    if land_id:
        try:
            facts = land_context(land_id, date.today())
        except Exception:  # the facts help the model; missing them must not stop the call
            log.warning("no land facts for a call", exc_info=True)
    hello = HumanMessage("বাংলা" if lang == "bn" else "English")  # context_note picks the reply language from it
    system = SYSTEM_PROMPT + "\n" + context_note([hello], {"configurable": cfg}, facts) + VOICE_RULES
    if past:
        system += "\nEarlier in this conversation:\n" + "\n".join(f"{m['role']}: {m['content']}" for m in past)
    return {"uid": uid, "land_id": land_id, "session_id": session_id, "cfg": cfg, "system": system}


def save_turn(call: dict, heard: str, said: str) -> None:
    """The call's words become ordinary chat history."""
    with connection() as conn:
        if not call["session_id"]:
            row = conn.execute("insert into chat_sessions(user_id, land_id, title) values (%s,%s,%s) returning id",
                               (call["uid"], call["land_id"], (heard or said)[:60])).fetchone()
            call["session_id"] = str(row["id"])
        for role, text in (("user", heard), ("assistant", said)):
            if text:
                conn.execute("insert into chat_messages(session_id, role, content) values (%s,%s,%s)",
                             (call["session_id"], role, text))


async def relay(ws: WebSocket, live, call: dict) -> None:
    async def upstream():
        while True:
            message = await ws.receive()
            if message["type"] == "websocket.disconnect":
                return
            if message.get("bytes"):
                await live.send_realtime_input(audio=types.Blob(data=message["bytes"], mime_type="audio/pcm;rate=16000"))
            elif message.get("text") and json.loads(message["text"]).get("type") == "end":
                return

    async def downstream():
        heard, said = "", ""
        while True:  # receive() ends after every turn
            async for m in live.receive():
                if m.tool_call:
                    await ws.send_json({"type": "thinking"})
                    answers = []
                    for fc in m.tool_call.function_calls:
                        out = await asyncio.to_thread(run_tool, fc.name, dict(fc.args or {}), call["cfg"])
                        answers.append(types.FunctionResponse(id=fc.id, name=fc.name, response={"result": out}))
                    await live.send_tool_response(function_responses=answers)
                content = m.server_content
                if not content:
                    continue
                if content.interrupted:
                    await ws.send_json({"type": "interrupted"})
                if content.input_transcription and content.input_transcription.text:
                    heard += content.input_transcription.text
                    await ws.send_json({"type": "heard", "text": heard})
                if content.output_transcription and content.output_transcription.text:
                    said += content.output_transcription.text
                    await ws.send_json({"type": "said", "text": said})
                for part in (content.model_turn.parts or []) if content.model_turn else []:
                    if part.inline_data and part.inline_data.data:
                        await ws.send_bytes(part.inline_data.data)
                # a turn that only called a tool also completes, with nothing said yet: keep the question for the answer
                if content.turn_complete and said:
                    await asyncio.to_thread(save_turn, call, heard.strip(), said.strip())
                    await ws.send_json({"type": "turn", "session_id": call["session_id"]})
                    heard, said = "", ""

    tasks = [asyncio.create_task(upstream()), asyncio.create_task(downstream())]
    done, pending = await asyncio.wait(tasks, timeout=MAX_CALL_S, return_when=asyncio.FIRST_COMPLETED)
    for task in pending:
        task.cancel()
    await asyncio.gather(*pending, return_exceptions=True)
    for task in done:
        task.result()


@router.websocket("/chat/live")
async def live_call(ws: WebSocket):
    """First message: {token, land_id, session_id, lang}. The token is sent here because a browser cannot set headers."""
    await ws.accept()
    settings = get_settings()
    try:
        start = await asyncio.wait_for(ws.receive_json(), 10)
        call = await asyncio.to_thread(open_call, start.get("token"), start.get("land_id"), start.get("session_id"),
                                       start.get("lang", "bn"))
        if not settings.google_api_key:
            raise PermissionError("unavailable")
        await asyncio.to_thread(_ipv6_works)  # checked once, off the event loop
        client = genai.Client(api_key=settings.google_api_key)
        config = types.LiveConnectConfig(response_modalities=["AUDIO"], system_instruction=call["system"],
                                         tools=declarations(), input_audio_transcription={},
                                         output_audio_transcription={}, speech_config=SPEECH,
                                         realtime_input_config=LISTENING)
        async with client.aio.live.connect(model=settings.gemini_live_model, config=config) as live:
            await ws.send_json({"type": "ready"})
            await relay(ws, live, call)
        await ws.close()
    except WebSocketDisconnect:
        pass
    except PermissionError as e:
        await ws.send_json({"type": "error", "code": str(e)})
        await ws.close()
    except Exception:  # quota, network or provider failure
        log.exception("live call failed")
        try:
            await ws.send_json({"type": "error", "code": "failed"})
            await ws.close()
        except Exception:
            pass  # the browser is already gone
