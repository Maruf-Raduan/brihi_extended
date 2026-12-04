"""Agent loop with a scripted stand-in for Gemini (no network). Checks tool wiring, identity scoping and persistence."""
from typing import Any

from fastapi.testclient import TestClient
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from tests.test_api import FakeWeather


class ScriptedModel(BaseChatModel):
    script: list[Any]
    i: int = 0

    @property
    def _llm_type(self):
        return "scripted"

    def bind_tools(self, tools, **kw):
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kw):
        step = self.script[min(self.i, len(self.script) - 1)]
        self.i += 1
        msg = step(messages) if callable(step) else step
        return ChatResult(generations=[ChatGeneration(message=msg)])


def _client(db_ready, model):
    from agri.agent.graph import build_agent
    from agri.api.app import create_app
    from agri.api.deps import get_agent, get_weather
    app = create_app()
    app.dependency_overrides[get_agent] = lambda: build_agent(model)
    app.dependency_overrides[get_weather] = lambda: FakeWeather()
    return TestClient(app)


def test_chat_calls_tools_and_stores_messages(db_ready):
    model = ScriptedModel(script=[
        AIMessage("", tool_calls=[{"name": "list_my_lands", "args": {}, "id": "c1"}]),
        lambda msgs: AIMessage("Your land: " + [m for m in msgs if isinstance(m, ToolMessage)][-1].content),
    ])
    with _client(db_ready, model) as c:
        tok = c.post("/auth/register", json={"phone": "+8801733333333", "full_name": "Chat Farmer", "password": "password123"}).json()["access_token"]
        h = {"Authorization": f"Bearer {tok}"}
        land = c.post("/lands", headers=h, json={"name": "Chat plot", "latitude": 24.6, "longitude": 90.4, "area_decimal": 20}).json()
        r = c.post("/chat", headers=h, json={"message": "which lands do I have?", "land_id": land["id"]})
        assert r.status_code == 200, r.text
        j = r.json()
        assert j["tools_used"][0]["tool"] == "list_my_lands" and "Chat plot" in j["reply"]
        msgs = c.get(f"/chat/sessions/{j['session_id']}/messages", headers=h).json()
        assert [m["role"] for m in msgs] == ["user", "assistant", "tool", "assistant"]
        # another user cannot read it
        tok2 = c.post("/auth/register", json={"phone": "+8801744444444", "full_name": "Other", "password": "password123"}).json()["access_token"]
        assert c.get(f"/chat/sessions/{j['session_id']}/messages", headers={"Authorization": f"Bearer {tok2}"}).status_code == 404
        assert c.post("/chat", headers=h, json={"message": "hi", "land_id": "00000000-0000-0000-0000-000000000000"}).status_code == 404


def test_agent_cannot_read_other_users_land(db_ready):
    other_land = {}
    model = ScriptedModel(script=[
        lambda msgs: AIMessage("", tool_calls=[{"name": "get_land_history", "args": {"land_id": other_land["id"]}, "id": "c1"}]),
        lambda msgs: AIMessage([m for m in msgs if isinstance(m, ToolMessage)][-1].content),
    ])
    with _client(db_ready, model) as c:
        a = c.post("/auth/register", json={"phone": "+8801755555555", "full_name": "A", "password": "password123"}).json()["access_token"]
        b = c.post("/auth/register", json={"phone": "+8801766666666", "full_name": "B", "password": "password123"}).json()["access_token"]
        other_land.update(c.post("/lands", headers={"Authorization": f"Bearer {a}"},
                                 json={"name": "A plot", "latitude": 24.6, "longitude": 90.4, "area_decimal": 20}).json())
        r = c.post("/chat", headers={"Authorization": f"Bearer {b}"}, json={"message": "show history"})
        assert "land not found" in r.json()["reply"]


def test_chat_503_without_key(db_ready, monkeypatch):
    import agri.api.deps as deps
    from agri.api.app import create_app
    from agri.config import get_settings
    monkeypatch.setenv("GOOGLE_API_KEY", "")
    get_settings.cache_clear()
    deps._agent = None
    with TestClient(create_app()) as c:
        tok = c.post("/auth/register", json={"phone": "+8801777777777", "full_name": "N", "password": "password123"}).json()["access_token"]
        assert c.post("/chat", headers={"Authorization": f"Bearer {tok}"}, json={"message": "hi"}).status_code == 503


def test_context_note_language_and_selected_land():
    from langchain_core.messages import HumanMessage

    from agri.agent.graph import context_note
    en = context_note([HumanMessage("Should I irrigate today?")], {"configurable": {"land_id": "abc"}})
    assert "Reply in English" in en and "land is selected" in en and "abc" in en
    bn = context_note([HumanMessage("আজ কি সেচ লাগবে?")], {"configurable": {}})
    assert "Reply in Bangla" in bn and "No land is selected" in bn


def test_compact_keeps_every_number():
    from agri.agent.tools import _compact
    out = {"land_id": "x", "options": [{"table_id": "t", "note": None, "doses": [
        {"nutrient": "N", "min_kg_ha": 174.0, "max_kg_ha": 174.0, "for_land_product_kg_min": 50.43, "for_land_product_kg_max": 50.43},
        {"nutrient": "P", "min_kg_ha": 13.0, "max_kg_ha": 18.0, "product_factor": 5.0}]}]}
    c = _compact(out)
    assert c == {"options": [{"doses": [{"nutrient": "N", "kg_ha": 174.0, "for_land_product_kg": 50.43},
                                        {"nutrient": "P", "min_kg_ha": 13.0, "max_kg_ha": 18.0}]}]}


def test_fertilizer_view_names_land_and_hectare_amounts():
    from agri.agent.tools import _fertilizer_view
    out = {"land_id": "x", "area_decimal": 33.0, "season": "Boro", "options": [{"method": "soil_test", "yield_goal_t_ha": 6.0, "doses": [
        {"nutrient": "N", "soil_class": "Low", "min_kg_ha": 93.0, "max_kg_ha": 138.0, "as_printed": "93-138", "page": "72", "note": None,
         "product": "Urea", "product_min_kg_ha": 201.8, "product_max_kg_ha": 299.5, "product_factor": 2.17,
         "for_land_nutrient_kg_min": 12.42, "for_land_nutrient_kg_max": 18.43, "for_land_product_kg_min": 26.95, "for_land_product_kg_max": 40.0}]}]}
    v = _fertilizer_view(out)
    d = v["options"][0]["doses"][0]
    assert d["product_kg_for_this_land"] == "26.95-40.0" and d["product_kg_per_ha"] == "201.8-299.5"
    assert d["nutrient_kg_per_ha"] == "93.0-138.0" and d["nutrient_kg_for_this_land"] == "12.42-18.43"
    assert "33.0 decimal" in v["how_to_read"] and "land_id" not in v


def test_context_note_states_today_or_the_replayed_date():
    from datetime import date

    from langchain_core.messages import HumanMessage

    from agri.agent.graph import context_note
    assert f"Today is {date.today().isoformat()}." in context_note([HumanMessage("hi")], {"configurable": {}})
    assert "Today is 2025-02-15." in context_note([HumanMessage("hi")], {"configurable": {"today": "2025-02-15"}})


def test_weather_tool_uses_the_replayed_date(db_ready):
    from agri.agent.tools import get_weather
    from agri.db.pool import connection
    with _client(db_ready, ScriptedModel(script=[AIMessage("ok")])) as c:
        tok = c.post("/auth/register", json={"phone": "+8801788888888", "full_name": "W", "password": "password123"}).json()["access_token"]
        land = c.post("/lands", headers={"Authorization": f"Bearer {tok}"},
                      json={"name": "W plot", "latitude": 24.6, "longitude": 90.4, "area_decimal": 20}).json()
    with connection() as conn:
        uid = conn.execute("select user_id from lands where id=%s", (land["id"],)).fetchone()["user_id"]
    cfg = {"configurable": {"user_id": str(uid), "land_id": land["id"], "weather": FakeWeather(rain=12.0), "today": "2025-02-15"}}
    import json
    out = json.loads(get_weather.invoke({"days_ahead": 2, "days_back": 1}, config=cfg))
    assert out["today"] == "2025-02-15"
    assert [(d["date"], d["when"]) for d in out["days"]] == [("2025-02-14", "past"), ("2025-02-15", "today"),
                                                             ("2025-02-16", "forecast"), ("2025-02-17", "forecast")]
    assert out["days"][0]["rain_mm"] == 12.0 and "no_data_for" not in out


def test_fertilizer_view_adds_the_urea_split_schedule():
    from agri.agent.tools import _fertilizer_view
    out = {"area_decimal": 33.0, "options": [{"method": "zone_pattern", "yield_goal_t_ha": 6.0, "doses": [
        {"nutrient": "N", "product": "Urea", "for_land_product_kg_min": 30.0, "for_land_product_kg_max": 30.0, "page": "172"},
        {"nutrient": "K", "product": "MOP", "for_land_product_kg_min": 9.0, "for_land_product_kg_max": 9.0}]},
        {"method": "soil_test", "yield_goal_t_ha": 7.5, "doses": [{"nutrient": "N", "product": "Urea", "for_land_product_kg_min": 27.0, "for_land_product_kg_max": 36.0}]},
        {"method": "zone_pattern", "yield_goal_t_ha": 6.0, "doses": [{"nutrient": "N", "product": "Urea", "for_land_product_kg_min": 30.0, "for_land_product_kg_max": 30.0}]}]}
    s = _fertilizer_view(out, "transplanted", 6.0)["urea_split"]
    assert s["page"] == "72" and len(s["timing"]) == len(s["timing_bn"]) == 3 and s["urea_kg_already_applied_this_crop"] == 6.0
    assert [(c["yield_goal_t_ha"], c["options"], c["urea_kg_per_split_for_this_land"]) for c in s["choices"]] == [(6.0, [1, 3], 10.0), (7.5, [2], "9.0-12.0")]
    assert "yield goal" in s["note"]
    only = _fertilizer_view(out, "transplanted", None, 7.5)["urea_split"]
    assert [c["yield_goal_t_ha"] for c in only["choices"]] == [7.5] and "note" not in only
    assert len(_fertilizer_view(out, "direct_seeded")["urea_split"]["timing"]) == 2


def test_land_context_gives_the_active_crop(db_ready):
    from datetime import date

    from agri.agent.tools import land_context
    from agri.db.pool import connection
    with _client(db_ready, ScriptedModel(script=[AIMessage("ok")])) as c:
        tok = c.post("/auth/register", json={"phone": "+8801799999999", "full_name": "C", "password": "password123"}).json()["access_token"]
        land = c.post("/lands", headers={"Authorization": f"Bearer {tok}"},
                      json={"name": "C plot", "latitude": 24.6, "longitude": 90.4, "area_decimal": 33}).json()
    assert "No active crop" in land_context(land["id"], date(2025, 2, 28))
    with connection() as conn:
        conn.execute("insert into crop_cycles(land_id,variety_id,season,sowing_date,transplanting_date,status) "
                     "values (%s,'BRRI_028','Boro','2024-12-10','2025-01-15','active')", (land["id"],))
    t = land_context(land["id"], date(2025, 2, 28))
    assert "Boro rice, BRRI dhan28, transplanted" in t and "transplanted 2025-01-15 (44 days ago)" in t and "33.00 decimal" in t
    assert "140 days from seeding" in t and "expected harvest around 2025-04-29 (60 days from today)" in t


def test_transplanted_aman_drops_broadcast_patterns():
    from agri.agent.tools import _match_aman
    out = {"season": "Aman", "options": [{"season": "B. Aman"}, {"season": "T. Aman"}, {"season": "T.Aman"}]}
    assert [o["season"] for o in _match_aman(out, "transplanted")["options"]] == ["T. Aman", "T.Aman"]
    assert [o["season"] for o in _match_aman(out, "direct_seeded")["options"]] == ["B. Aman"]
    assert _match_aman(out, None) is out and _match_aman({**out, "season": "Boro"}, "transplanted")["options"] == out["options"]


def test_unsupported_numbers_in_bangla_digits():
    from agri.agent.numbers import unsupported
    assert unsupported("মোট ৫৫০.১ কেজি ইউরিয়া", '{"urea": 55.01}') == ["550.1"]
    assert unsupported("মোট ৫৫.০১ কেজি, কিস্তি ২: ১৮.৩৪ কেজি", '{"urea": 55.01, "split": 18.34}') == []


def test_reply_with_an_unsupported_number_is_rewritten_once(db_ready):
    model = ScriptedModel(script=[AIMessage("Apply 999 kg urea today."), AIMessage("Apply the urea dose from the guide.")])
    with _client(db_ready, model) as c:
        tok = c.post("/auth/register", json={"phone": "+8801700000099", "full_name": "N", "password": "password123"}).json()["access_token"]
        r = c.post("/chat", headers={"Authorization": f"Bearer {tok}"}, json={"message": "how much urea?"})
        assert r.status_code == 200 and r.json()["reply"] == "Apply the urea dose from the guide."
        assert model.i == 2  # exactly one rewrite
