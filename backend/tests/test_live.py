from fastapi.testclient import TestClient

from agri.api import live


def test_live_tools_never_ask_the_model_who_is_calling():
    functions = live.declarations()[0].function_declarations
    assert {f.name for f in functions} >= {"get_fertilizer_advice", "get_irrigation_advice"}
    assert not any({"config", "user_id"} & set(f.parameters_json_schema.get("properties", {})) for f in functions)


def test_a_call_without_a_valid_token_is_refused(db_ready):
    from agri.api.app import create_app

    with TestClient(create_app()) as client, client.websocket_connect("/chat/live") as ws:
        ws.send_json({"token": "nonsense"})
        assert ws.receive_json() == {"type": "error", "code": "unauthorized"}
