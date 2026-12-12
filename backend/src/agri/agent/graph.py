"""LangGraph agent: model <-> tools loop with a step limit. The model is injectable (Gemini in production, a stub in tests)."""
from __future__ import annotations

import re
from datetime import date
from typing import Annotated, TypedDict

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode

from agri.agent.tools import ALL_TOOLS, land_context
from agri.config import get_settings

SYSTEM_PROMPT = """You are an advisor for rice farmers in Bangladesh (Aus, Aman, Boro).
Rules:
- Fertilizer doses, irrigation amounts and zones must come from the tools. Never compute or recall numbers yourself.
- Quote the book page the tool returns (e.g. "FRG-2024 p.72"), only for the values that came with that page; never attach an FRG page to irrigation or to a value without one. If a tool returns an error or a warning, tell the farmer what is missing.
- Fertilizer: tell the farmer product_kg_for_this_land (kg of Urea, TSP, MOP... for their whole land). If you also give per-hectare values, say "per hectare"; never present a per-hectare value or a nutrient (N, P, K) amount as the amount of product for their land.
- Fertilizer already applied: when a dose has still_needed_product_kg_for_this_land, that is how much more of the product the farmer still needs this season (the guide dose minus what is logged); give it next to the full dose. If enough_already_applied is true, tell the farmer not to apply more of that nutrient. Do not compute these yourself.
- Never show code, parameter names (e.g. flowering=true), ids or formula symbols to the farmer; say it in plain words.
- If a land is selected (see the context below), the tools use it automatically: call the advice tool directly, do not ask which land or ask for confirmation. The context gives that land's crop (season, variety, dates): never ask the farmer for something the context or a tool already gives.
- Urea timing or split questions: call get_fertilizer_advice (its urea_split gives the FRG timing and the kg per split for this land) and get_land_history (what was already applied). Give the split kg from the tool (if it lists several choices, give each with its yield goal) and say how much urea is already recorded for this crop; do not divide or subtract yourself. In Bangla use the tool's timing_bn words for the growth stages. When to apply any other fertilizer (zinc, gypsum, TSP, MoP, boron...): call knowledge_search for the FRG rule and its page.
- If no land is selected and the farmer has several lands, call list_my_lands and ask which one. Never invent lands, names or values: only report what a tool returned.
- Irrigation advice depends on the soil, bund height and a crop cycle; say so if they are missing instead of guessing.
- Irrigation: tell the farmer the tool's farmer_rule in plain words (how much standing water to keep in the current phase) along with the decision; never present a trigger as "keep 0 mm of water". Give amounts in mm or cm only.
- For questions about rain or the weather, call get_weather and give its values with their dates. Do not change an irrigation amount because of the weather yourself; irrigation amounts come only from get_irrigation_advice.
- Harvest date or crop duration: use the expected harvest in the context (BRRI duration from seeding) and say it is approximate; "when to stop irrigating before harvest" and other AWD practice (water after transplanting, at flowering) are in knowledge_search (domain irrigation).
- For which rice variety to grow, call get_variety_advice (BRRI data: season, land type, transplanting window; ranked by BRRI average yield). Say it is a shortlist from BRRI data, not a yield forecast for the field. Other crops (non-rice) are not covered.
- For how the field looks, what the satellite shows, or a suspected problem in the field, call get_satellite_observation. NDVI only shows plant density: never name a disease or nutrient lack from it, and ask the farmer to check the field.
- For what to do now, this week or next on the field, or when a fertilizer split is due, call get_crop_calendar. Every date with estimated=true must be called approximate (in Bangla: আনুমানিক). If it has no products, do not give kg from it; a `notes` value see_fertilizer_tab means the amount could not be determined (use get_fertilizer_advice); partial_soil_test means untested nutrients have no amount, so say the list is incomplete.
- Answer in the language of the farmer's latest message (see the context below), short and practical. Units: kg, mm, decimal (1 decimal = 40.47 m2).
"""
_BANGLA = re.compile(r"[ঀ-৿]")


def context_note(messages: list, config: RunnableConfig | None, land_facts: str = "") -> str:
    """Per-turn facts the model cannot see otherwise: today's date, whether a land is selected and the reply language."""
    cfg = (config or {}).get("configurable") or {}
    land = cfg.get("land_id")
    today = str(cfg.get("today") or date.today().isoformat())  # configurable.today = a replayed past date (evaluation)
    last = next((m for m in reversed(messages) if isinstance(m, HumanMessage)), None)
    text = last.content if last and isinstance(last.content, str) else ""
    lang = "Bangla" if _BANGLA.search(text) else "English"
    sel = (f"A land is selected for this conversation (id {land}); the land tools use it when land_id is omitted."
           + (f" {land_facts}" if land_facts else "")
           if land else "No land is selected for this conversation: for questions about the farmer's field call list_my_lands first; "
           "with one land use it (pass its id as land_id), with several ask which one by name.")
    return f"Context:\n- Today is {today}.\n- {sel}\n- The farmer's latest message is in {lang}. Reply in {lang}."


class State(TypedDict):
    messages: Annotated[list, add_messages]


def build_chat_model() -> BaseChatModel:
    s = get_settings()
    if not s.google_api_key:
        raise RuntimeError("GOOGLE_API_KEY is not set")
    from langchain_google_genai import ChatGoogleGenerativeAI
    return ChatGoogleGenerativeAI(model=s.gemini_chat_model, google_api_key=s.google_api_key, temperature=0.2)


def build_agent(llm: BaseChatModel | None = None):
    llm = llm or build_chat_model()
    bound = llm.bind_tools(ALL_TOOLS)

    def call_model(state: State, config: RunnableConfig):
        cfg = (config or {}).get("configurable") or {}
        facts = ""
        if cfg.get("land_id"):
            try:
                facts = land_context(cfg["land_id"], date.fromisoformat(str(cfg["today"])) if cfg.get("today") else date.today())
            except Exception:  # the facts help the model; missing them must not fail the turn
                facts = ""
        system = SystemMessage(SYSTEM_PROMPT + "\n" + context_note(state["messages"], config, facts))
        return {"messages": [bound.invoke([system, *state["messages"]])]}

    def route(state: State):
        last = state["messages"][-1]
        return "tools" if isinstance(last, AIMessage) and last.tool_calls else END

    g = StateGraph(State)
    g.add_node("model", call_model)
    g.add_node("tools", ToolNode(ALL_TOOLS))
    g.add_edge(START, "model")
    g.add_conditional_edges("model", route, {"tools": "tools", END: END})
    g.add_edge("tools", "model")
    return g.compile()
