"""Rice leaf photo -> likely disease -> what to do -> follow-up photo after a few days.

Two readers look at the photo: our own model (data/model/leaf_model.onnx, trained by ml/train_leaf_model.py) and
Gemini. Gemini also checks that it is rice and describes the marks. Neither writes advice: the steps are fixed text
in data/model/disease_advice.json, taken from BRRI's rice disease fact sheets (training module 10). The sheets'
pesticide names and doses are left out on purpose; the farmer is sent to the agriculture office for those.
"""
from __future__ import annotations

import base64
import binascii
import io
import json
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Literal

import numpy as np
from PIL import Image, ImageOps
from pydantic import BaseModel

from agri.config import get_settings
from agri.services.errors import NotFound, Unprocessable

FOLLOW_UP_DAYS = 7  # our own choice, not from a guide
MAX_PHOTO_BYTES = 4 * 1024 * 1024
HISTORY = 10
MODEL = Path(__file__).resolve().parents[3] / "data" / "model" / "leaf_model.onnx"
MODEL_USABLE, MODEL_SURE = 0.6, 0.85  # on the test images: 89% and 95% correct above these
_MAGIC = {b"\xff\xd8\xff": "image/jpeg", b"\x89PNG": "image/png", b"RIFF": "image/webp"}
_COLUMNS = ("id, parent_id, disease, confidence, seen, change, action, follow_up_on, spots, sign, "
            "photo, photo_mime, created_at")
SPOT_SCORE = {"g": 0, "y": 1, "r": 2}

PROMPT = """You look at a photo from a rice field in Bangladesh.
- is_rice: false if the photo does not show a rice plant.
- disease: blast, brown_spot, bacterial_blight, sheath_blight, tungro, healthy, or unsure. Use unsure when the photo
  is blurred, the signs could be several things, or it is a disease or damage outside this list.
- confidence: high, medium or low.
- seen: one or two short sentences in simple Bangla describing only the marks visible in the photo.
  Never mention treatment, chemicals, fertilizer or any quantity.
- change: only when an earlier photo is given first: is the newest photo better, same, worse or unclear? Otherwise null."""


class Reading(BaseModel):
    is_rice: bool
    disease: Literal["blast", "brown_spot", "bacterial_blight", "sheath_blight", "tungro", "healthy", "unsure"]
    confidence: Literal["high", "medium", "low"]
    seen: str
    change: Literal["better", "same", "worse", "unclear"] | None = None


def decode_image(data: str) -> tuple[bytes, str]:
    try:
        photo = base64.b64decode(data, validate=True)
    except (binascii.Error, ValueError):
        raise Unprocessable("bad_image") from None
    mime = next((m for magic, m in _MAGIC.items() if photo.startswith(magic)), None)
    if not mime or len(photo) > MAX_PHOTO_BYTES:
        raise Unprocessable("bad_image")
    return photo, mime


def ask(photo: bytes, mime: str, previous: tuple[bytes, str] | None) -> dict:
    from google import genai
    from google.genai import types

    settings = get_settings()
    client = genai.Client(api_key=settings.google_api_key)
    parts = [PROMPT]
    if previous:
        parts += ["Earlier photo:", types.Part.from_bytes(data=previous[0], mime_type=previous[1]), "Newest photo:"]
    parts.append(types.Part.from_bytes(data=photo, mime_type=mime))
    response = client.models.generate_content(
        model=settings.gemini_chat_model,
        contents=parts,
        config=types.GenerateContentConfig(response_mime_type="application/json", response_schema=Reading, temperature=0),
    )
    return Reading.model_validate_json(response.text).model_dump()


@lru_cache
def _advice() -> dict:
    return json.loads(MODEL.with_name("disease_advice.json").read_text(encoding="utf-8"))


@lru_cache
def _model():
    if not MODEL.exists():
        return None
    import onnxruntime

    info = json.loads(MODEL.with_suffix(".json").read_text())
    return onnxruntime.InferenceSession(str(MODEL), providers=["CPUExecutionProvider"]), info["classes"], info["size"]


def classify(photo: bytes) -> tuple[str, float] | None:
    """(class, probability) from our own model, or None when the model file is not there."""
    loaded = _model()
    if not loaded:
        return None
    session, classes, size = loaded
    try:
        image = ImageOps.exif_transpose(Image.open(io.BytesIO(photo))).convert("RGB")
    except (OSError, Image.DecompressionBombError):
        raise Unprocessable("bad_image") from None
    image.thumbnail((320, 320))  # the same steps as training: change both together
    pixels = np.asarray(image.resize((size, size), Image.Resampling.BILINEAR), dtype=np.float32) / 255
    pixels = (pixels - [0.485, 0.456, 0.406]) / [0.229, 0.224, 0.225]
    logits = session.run(None, {"image": pixels.transpose(2, 0, 1)[None].astype(np.float32)})[0][0]
    probs = np.exp(logits - logits.max())
    probs /= probs.sum()
    best = int(probs.argmax())
    return classes[best], float(probs[best])


def combine(reading: dict, local: tuple[str, float] | None) -> dict:
    """One answer from both readers. When they name different things, neither is believed."""
    if local is None:
        return reading
    name, p = local
    gemini = "unsure" if reading["confidence"] == "low" else reading["disease"]
    if p < MODEL_USABLE:
        # the model has no view, so Gemini has to be very sure on its own
        disease, confidence = (gemini, "medium") if reading["confidence"] == "high" else ("unsure", "low")
    elif name == "other":  # a problem outside our list
        disease, confidence = "unsure", "low"
    elif gemini == name:
        disease, confidence = name, "high"
    elif gemini == "unsure" and p >= MODEL_SURE:
        disease, confidence = name, "medium"
    else:
        disease, confidence = "unsure", "low"
    return {**reading, "disease": disease, "confidence": "low" if disease == "unsure" else confidence}


def decide(reading: dict, follow_up: bool) -> dict:
    """What the farmer is told to do next. A shaky answer is never presented as a diagnosis."""
    if not reading["is_rice"]:
        raise Unprocessable("not_rice")
    disease = "unsure" if reading["confidence"] == "low" else reading["disease"]
    change = reading.get("change") if follow_up else None
    if disease == "unsure" or change == "worse":
        action = "see_officer"
    elif disease == "healthy":
        action = "none"
    else:
        action = "follow_up"
    return {"disease": disease, "confidence": reading["confidence"], "seen": reading["seen"].strip(),
            "change": change, "action": action}


def spread(spots: list[str] | None) -> str | None:
    if not spots:
        return None
    bad = sum(s != "g" for s in spots)
    return "none" if bad == 0 else "one" if bad == 1 else "some" if bad <= 3 else "most"


def trend(before: list[str] | None, after: list[str]) -> str | None:
    """Better or worse from the two walks. Counted, not asked from a model."""
    if not before:
        return None
    a, b = (sum(SPOT_SCORE[s] for s in spots) for spots in (before, after))
    return "same" if a == b else "worse" if b > a else "better"


def _public(row: dict) -> dict:
    out = dict(row)
    photo, mime = out.pop("photo"), out.pop("photo_mime")
    out["image"] = f"data:{mime};base64,{base64.b64encode(bytes(photo)).decode()}" if photo else None
    out["advice"] = _advice().get(out["disease"])  # none for healthy or unsure
    out["spread"] = spread(out["spots"])
    return out


def diagnose(conn, land_id, spots: list[str], sign: str | None, image: str | None, parent_id, today: date) -> dict:
    troubled = any(s != "g" for s in spots)
    if troubled and not image:
        raise Unprocessable("photo_needed")
    photo, mime = decode_image(image) if image else (None, None)
    parent = None
    if parent_id:
        parent = conn.execute("select photo, photo_mime, spots from disease_reports where id=%s and land_id=%s",
                              (parent_id, land_id)).fetchone()
        if not parent:
            raise NotFound("report not found")
    change = trend(parent["spots"], spots) if parent else None
    if photo:
        previous = (bytes(parent["photo"]), parent["photo_mime"]) if parent and parent["photo"] else None
        local = classify(photo)
        out = decide(combine(ask(photo, mime, previous), local), follow_up=previous is not None)
        out["change"] = change or out["change"]
        if out["disease"] == "healthy" and troubled:  # the leaf shows nothing but the walk did
            out.update(disease="unsure", confidence="low")
        if out["disease"] == "unsure" or out["change"] == "worse":
            out["action"] = "see_officer"
    else:  # every spot was fine: the farmer's own report, nothing to read
        out = {"disease": "healthy", "confidence": "high", "seen": "", "change": change, "action": "none"}
    due = today + timedelta(days=FOLLOW_UP_DAYS) if out["action"] != "none" else None
    return _public(conn.execute(
        "insert into disease_reports(land_id,parent_id,disease,confidence,seen,change,action,follow_up_on,spots,sign,"
        "photo,photo_mime) "
        f"values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) returning {_COLUMNS}",
        (land_id, parent_id, out["disease"], out["confidence"], out["seen"], out["change"], out["action"], due,
         spots, sign, photo, mime)).fetchone())


def reports(conn, land_id) -> list[dict]:
    rows = conn.execute(f"select {_COLUMNS} from disease_reports where land_id=%s order by created_at desc limit %s",
                        (land_id, HISTORY)).fetchall()
    return [_public(r) for r in rows]


def due_follow_ups(conn, user_id, today: date) -> list[dict]:
    """Reports whose follow-up day has come and that no newer photo answers."""
    return conn.execute(
        "select r.id as report_id, r.land_id, l.name as land_name, r.disease, r.follow_up_on "
        "from disease_reports r join lands l on l.id = r.land_id "
        "where l.user_id=%s and r.follow_up_on <= %s "
        "and not exists (select 1 from disease_reports c where c.parent_id = r.id) "
        "order by r.follow_up_on", (user_id, today)).fetchall()
