from fastapi.testclient import TestClient

from agri.services import speech


def test_markdown_marks_are_not_read_aloud():
    said = speech.plain("## **ইউরিয়া**\n| সার | কেজি |\n|---|---|\n[সূত্র](http://x)")
    assert not any(mark in said for mark in ("#", "*", "|", "---", "http"))
    assert "ইউরিয়া" in said and "সূত্র" in said


def test_raw_samples_get_a_wav_header():
    assert speech.as_wav(b"\x00\x00" * 4).startswith(b"RIFF")
    assert speech.as_wav(b"RIFFdata") == b"RIFFdata"


def test_speech_needs_a_signed_in_farmer_and_returns_audio(db_ready, monkeypatch):
    from agri.api.app import create_app

    monkeypatch.setattr(speech, "synthesize", lambda text: b"RIFF" + text.encode())
    with TestClient(create_app()) as client:
        assert client.post("/chat/speech", json={"text": "ধান"}).status_code in (401, 403)
        token = client.post("/auth/register", json={"phone": "+8801722222301", "full_name": "Voice Farmer",
                                                    "password": "password123"}).json()["access_token"]
        r = client.post("/chat/speech", headers={"Authorization": f"Bearer {token}"}, json={"text": "**ধান**"})
        assert r.status_code == 200 and r.headers["content-type"] == "audio/wav"
        assert r.content == b"RIFF" + "**ধান**".encode()
