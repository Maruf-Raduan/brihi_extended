import base64
import io
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from agri.clock import bd_today
from agri.services import disease
from agri.services.errors import Unprocessable

JPEG = b"\xff\xd8\xff\xe0 leaf"


def answer(**kw):
    return {"is_rice": True, "disease": "blast", "confidence": "high", "seen": "পাতায় চোখের মতো দাগ", "change": None, **kw}


def test_unsure_answers_go_to_the_officer():
    out = disease.decide(answer(confidence="low"), follow_up=False)
    assert out["disease"] == "unsure" and out["action"] == "see_officer"


def test_a_healthy_leaf_needs_no_follow_up():
    out = disease.decide(answer(disease="healthy"), follow_up=False)
    assert out["action"] == "none"


def test_a_worse_follow_up_goes_to_the_officer():
    assert disease.decide(answer(change="worse"), follow_up=True)["action"] == "see_officer"
    assert disease.decide(answer(change="better"), follow_up=True)["action"] == "follow_up"
    assert disease.decide(answer(change="worse"), follow_up=False)["change"] is None


def test_a_photo_without_rice_is_refused():
    with pytest.raises(Unprocessable, match="not_rice"):
        disease.decide(answer(is_rice=False), follow_up=False)


@pytest.mark.parametrize("local, gemini, expected", [
    (("blast", 0.9), {}, ("blast", "high")),
    (("tungro", 0.9), {}, ("unsure", "low")),
    (("other", 0.9), {}, ("unsure", "low")),
    (("blast", 0.9), {"disease": "unsure"}, ("blast", "medium")),
    (("blast", 0.7), {"disease": "unsure"}, ("unsure", "low")),
    (("tungro", 0.4), {}, ("blast", "medium")),
    (("tungro", 0.4), {"confidence": "medium"}, ("unsure", "low")),
    (None, {}, ("blast", "high")),
])
def test_both_readers_give_one_answer(local, gemini, expected):
    out = disease.combine(answer(**gemini), local)
    assert (out["disease"], out["confidence"]) == expected


def test_every_named_disease_has_advice_in_both_languages():
    advice = disease._advice()
    assert set(advice) == {"blast", "brown_spot", "bacterial_blight", "sheath_blight", "tungro"}
    assert all(len(a["bn"]) == len(a["en"]) > 0 and a["url"].startswith("https://") for a in advice.values())


def test_the_walk_gives_spread_and_trend():
    assert [disease.spread(["y"] * n + ["g"] * (5 - n)) for n in (0, 1, 3, 4)] == ["none", "one", "some", "most"]
    assert disease.trend(["y", "g"], ["r", "g"]) == "worse"
    assert disease.trend(["r", "g"], ["y", "y"]) == "same"
    assert disease.trend(None, ["g"]) is None


def test_the_model_reads_a_picture():
    if not disease.MODEL.exists():
        pytest.skip("model file not present")
    buffer = io.BytesIO()
    Image.new("RGB", (640, 480), (60, 140, 50)).save(buffer, "JPEG")
    name, p = disease.classify(buffer.getvalue())
    assert name in ("bacterial_blight", "blast", "brown_spot", "healthy", "other", "sheath_blight", "tungro")
    assert 0 < p <= 1
    with pytest.raises(Unprocessable, match="bad_image"):
        disease.classify(JPEG)


@pytest.mark.parametrize("bad", ["!!!", base64.b64encode(b"plain text").decode()])
def test_only_pictures_are_accepted(bad):
    with pytest.raises(Unprocessable, match="bad_image"):
        disease.decode_image(bad)


def test_diagnose_then_follow_up(db_ready, monkeypatch):
    from agri.api.app import create_app

    seen_previous = []
    replies = iter([answer(), answer(change="worse")])

    def fake_ask(photo, mime, previous):
        seen_previous.append(previous)
        return next(replies)

    monkeypatch.setattr(disease, "ask", fake_ask)
    monkeypatch.setattr(disease, "classify", lambda photo: None)
    body = {"image": base64.b64encode(JPEG).decode(), "spots": ["y", "g", "g", "g", "g"], "sign": "spot"}
    with TestClient(create_app()) as client:
        def signup(phone):
            token = client.post("/auth/register", json={"phone": phone, "full_name": "Leaf Farmer",
                                                        "password": "password123"}).json()["access_token"]
            return {"Authorization": f"Bearer {token}"}

        me, other = signup("+8801733333501"), signup("+8801733333502")
        land = client.post("/lands", headers=me, json={"name": "Leaf plot", "latitude": 24.6,
                                                       "longitude": 90.4, "area_decimal": 33}).json()["id"]
        url = f"/lands/{land}/disease"
        assert client.post(url, headers=other, json=body).status_code == 404

        first = client.post(url, headers=me, json=body)
        assert first.status_code == 201, first.text
        first = first.json()
        assert first["disease"] == "blast" and first["action"] == "follow_up"
        assert first["follow_up_on"] == (bd_today() + timedelta(days=7)).isoformat()
        assert first["image"].startswith("data:image/jpeg;base64,")
        assert first["advice"]["page"] == "10.9" and first["advice"]["bn"]
        assert client.get("/disease/follow-ups", headers=me).json() == []  # not due yet

        monkeypatch.setattr("agri.api.routers.bd_today", lambda: bd_today() + timedelta(days=7))
        due = client.get("/disease/follow-ups", headers=me).json()
        assert [(d["report_id"], d["land_name"]) for d in due] == [(first["id"], "Leaf plot")]

        second = client.post(url, headers=me, json={**body, "spots": ["r", "y", "g", "g", "g"], "parent_id": first["id"]}).json()
        assert second["change"] == "worse" and second["action"] == "see_officer"
        assert seen_previous == [None, (JPEG, "image/jpeg")]
        assert client.get("/disease/follow-ups", headers=me).json() == []  # answered
        assert [r["id"] for r in client.get(url, headers=me).json()] == [second["id"], first["id"]]
        assert second["spread"] == "some"

        fine = {"spots": ["g"] * 5}
        third = client.post(url, headers=me, json={**fine, "parent_id": second["id"]}).json()  # no photo needed
        assert third["disease"] == "healthy" and third["change"] == "better" and third["action"] == "none"
        assert third["image"] is None and third["follow_up_on"] is None
        no_photo = client.post(url, headers=me, json={"spots": ["r", "g", "g", "g", "g"]})
        assert no_photo.status_code == 422
