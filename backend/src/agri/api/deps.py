from collections.abc import Iterator
from uuid import UUID

import psycopg
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from agri.db.pool import open_pool
from agri.security import decode_token
from agri.weather.factory import make_provider
from agri.weather.openmeteo import WeatherProvider

bearer = HTTPBearer(auto_error=False)


def get_conn() -> Iterator[psycopg.Connection]:
    with open_pool().connection() as conn:   # commit on success, rollback on exception
        yield conn


def get_weather() -> WeatherProvider:
    return make_provider()


def current_user(cred: HTTPAuthorizationCredentials | None = Depends(bearer), conn=Depends(get_conn)) -> dict:
    uid = decode_token(cred.credentials) if cred else None
    user = None
    if uid:
        try:
            user = conn.execute("select id, phone, full_name, language, is_active from users where id=%s", (uid,)).fetchone()
        except psycopg.Error:
            user = None
    if not user or not user["is_active"]:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid or missing token", headers={"WWW-Authenticate": "Bearer"})
    return user


def owned_land(land_id: UUID, user=Depends(current_user), conn=Depends(get_conn)) -> dict:
    land = conn.execute("select * from lands where id=%s and user_id=%s", (land_id, user["id"])).fetchone()
    if not land:
        raise HTTPException(404, "land not found")
    return land


_agent = None


def get_agent():
    """Built lazily so the API starts (and everything but /chat works) without a Gemini key."""
    global _agent
    if _agent is None:
        from agri.agent.graph import build_agent
        try:
            _agent = build_agent()
        except RuntimeError as e:
            raise HTTPException(503, f"chat unavailable: {e}")
    return _agent
