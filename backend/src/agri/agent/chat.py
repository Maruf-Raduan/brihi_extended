"""Chat sessions: persist messages in Postgres and run the agent."""
from __future__ import annotations

from datetime import date
from uuid import UUID

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from psycopg.types.json import Jsonb

from agri.agent.graph import SYSTEM_PROMPT, context_note
from agri.agent.numbers import unsupported
from agri.agent.tools import ALL_TOOLS, MAX_CHARS, TRUNCATED, land_context
from agri.config import get_settings
from agri.services.errors import NotFound

HISTORY = 20
TOOL_STORE_CHARS = MAX_CHARS + len(TRUNCATED)  # store exactly what the model saw (was 8000: stored copies were cut)


def run_chat(conn, user: dict, message: str, session_id: UUID | None, land_id: UUID | None, agent, weather=None,
             today: date | None = None) -> dict:
    """`today` replays a past date (evaluation with stored weather); the app leaves it None = the real date."""
    if session_id:
        sess = conn.execute("select * from chat_sessions where id=%s and user_id=%s", (session_id, user["id"])).fetchone()
        if not sess:
            raise NotFound("chat session not found")
    else:
        if land_id and not conn.execute("select 1 from lands where id=%s and user_id=%s", (land_id, user["id"])).fetchone():
            raise NotFound("land not found")
        sess = conn.execute("insert into chat_sessions(user_id, land_id, title) values (%s,%s,%s) returning *",
                            (user["id"], land_id, message[:60])).fetchone()
    past = conn.execute("select role, content from (select id, role, content from chat_messages where session_id=%s and role in ('user','assistant') and tool_calls is null "
                        "order by id desc limit %s) t order by id", (sess["id"], HISTORY)).fetchall()
    msgs = [HumanMessage(m["content"]) if m["role"] == "user" else AIMessage(m["content"]) for m in past]
    msgs.append(HumanMessage(message))
    conn.execute("insert into chat_messages(session_id, role, content) values (%s,'user',%s)", (sess["id"], message))

    cfg = {"recursion_limit": get_settings().agent_max_steps * 2 + 1,
           "configurable": {"user_id": str(user["id"]), "land_id": str(sess["land_id"]) if sess["land_id"] else None, "weather": weather,
                           "today": today.isoformat() if today else None}}
    result = agent.invoke({"messages": msgs}, cfg)
    new = result["messages"][len(msgs):]
    bad = _unsupported_numbers(msgs, new, cfg, today)
    if bad:  # one rewrite: the reply carries a number that no tool, context or message gave (e.g. 550.1 for 55.01)
        note = (f"{message}\n\n[Check before sending: these numbers in your draft answer are not in any tool result or in the "
                f"context: {', '.join(bad[:10])}. Rewrite the answer using only numbers that appear in the tool results or the "
                "context, copied exactly; leave out any number you do not have.]")
        base = msgs + new + [HumanMessage(note)]
        result = agent.invoke({"messages": base}, cfg)
        new = new + result["messages"][len(base):]
    trace = []
    for m in new:
        if isinstance(m, AIMessage) and m.tool_calls:
            conn.execute("insert into chat_messages(session_id, role, content, tool_calls) values (%s,'assistant',%s,%s)",
                         (sess["id"], _text(m), Jsonb(m.tool_calls)))
            trace += [{"tool": c["name"], "args": c["args"]} for c in m.tool_calls]
        elif isinstance(m, ToolMessage):
            conn.execute("insert into chat_messages(session_id, role, content) values (%s,'tool',%s)", (sess["id"], str(m.content)[:TOOL_STORE_CHARS]))
    final = next((m for m in reversed(new) if isinstance(m, AIMessage) and not m.tool_calls), None)
    reply = _text(final) if final else "I could not finish this request within the step limit."
    conn.execute("insert into chat_messages(session_id, role, content) values (%s,'assistant',%s)", (sess["id"], reply))
    return {"session_id": str(sess["id"]), "reply": reply, "tools_used": trace}


def _unsupported_numbers(msgs: list, new: list, cfg: dict, today: date | None) -> list[str]:
    final = next((m for m in reversed(new) if isinstance(m, AIMessage) and not m.tool_calls), None)
    if final is None:
        return []
    land = cfg["configurable"].get("land_id")
    try:
        facts = land_context(land, today or date.today()) if land else ""
    except Exception:
        facts = ""
    sources = [SYSTEM_PROMPT, context_note(msgs, cfg, facts), " ".join(t.description for t in ALL_TOOLS),
               *(_text(m) if not isinstance(m, ToolMessage) else str(m.content) for m in msgs),
               *(str(m.content) for m in new if isinstance(m, ToolMessage))]
    return unsupported(_text(final), *sources)


def _text(m) -> str:
    c = m.content
    if isinstance(c, list):
        return "".join(p.get("text", "") if isinstance(p, dict) else str(p) for p in c)
    return c or ""
