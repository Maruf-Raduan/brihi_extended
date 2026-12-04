"""Plain-SQL migration runner.

Files live in migrations/ and are named NNNN_description.sql. Each file has two sections:

    -- migrate:up
    ...sql...
    -- migrate:down
    ...sql...

Applied versions are recorded in schema_migrations together with a sha256 of the up section; a
file that changes after it was applied is refused (write a new migration instead). A session-level
advisory lock stops two processes migrating at once. Every migration runs in one transaction.
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path

import psycopg

from agri.paths import MIGRATIONS_DIR

UP, DOWN = "-- migrate:up", "-- migrate:down"
LOCK_ID = 727_274_001
_NAME = re.compile(r"^(\d{4})_([a-z0-9_]+)\.sql$")


class MigrationError(RuntimeError):
    pass


@dataclass(frozen=True)
class Migration:
    version: str
    name: str
    path: Path
    up: str
    down: str | None

    @property
    def checksum(self) -> str:
        return hashlib.sha256(self.up.strip().encode()).hexdigest()


def parse(path: Path) -> Migration:
    m = _NAME.match(path.name)
    if not m:
        raise MigrationError(f"bad migration file name: {path.name} (expected 0001_name.sql)")
    text = path.read_text(encoding="utf-8")
    if UP not in text:
        raise MigrationError(f"{path.name}: missing '{UP}' marker")
    head, _, rest = text.partition(UP)
    if head.strip():
        raise MigrationError(f"{path.name}: nothing may appear before '{UP}'")
    up, _, down = rest.partition(DOWN)
    return Migration(m.group(1), m.group(2), path, up.strip(), down.strip() or None)


def load(directory: Path = MIGRATIONS_DIR) -> list[Migration]:
    migs = [parse(p) for p in sorted(directory.glob("*.sql"))]
    versions = [m.version for m in migs]
    if len(versions) != len(set(versions)):
        raise MigrationError("duplicate migration version numbers")
    return migs


def _check_encoding(conn: psycopg.Connection) -> None:
    enc = conn.execute("select pg_encoding_to_char(encoding) as e from pg_database where datname = current_database()").fetchone()["e"]
    conn.commit()
    if enc != "UTF8":
        raise MigrationError(f"database encoding is {enc}; Bengali text needs UTF8 "
                             "(create the database with ENCODING 'UTF8' TEMPLATE template0)")


def _ensure_table(conn: psycopg.Connection) -> None:
    _check_encoding(conn)
    conn.execute(
        """create table if not exists schema_migrations (
               version    text primary key,
               name       text not null,
               checksum   text not null,
               applied_at timestamptz not null default now())"""
    )
    conn.commit()


def _applied(conn: psycopg.Connection) -> dict[str, dict]:
    return {r["version"]: r for r in conn.execute("select * from schema_migrations order by version")}


def status(conn: psycopg.Connection, directory: Path = MIGRATIONS_DIR) -> list[dict]:
    _ensure_table(conn)
    done = _applied(conn)
    out = []
    for m in load(directory):
        row = done.get(m.version)
        state = "pending"
        if row:
            state = "applied" if row["checksum"] == m.checksum else "CHANGED"
        out.append({"version": m.version, "name": m.name, "state": state,
                    "applied_at": row["applied_at"] if row else None})
    known = {m.version for m in load(directory)}
    for v, row in done.items():
        if v not in known:
            out.append({"version": v, "name": row["name"], "state": "MISSING FILE", "applied_at": row["applied_at"]})
    return out


def migrate(conn: psycopg.Connection, directory: Path = MIGRATIONS_DIR, target: str | None = None) -> list[str]:
    """Apply pending migrations in order (up to `target` if given). Returns the versions applied."""
    _ensure_table(conn)
    conn.execute("select pg_advisory_lock(%s)", (LOCK_ID,))
    conn.commit()
    applied_now: list[str] = []
    try:
        done = _applied(conn)
        migs = load(directory)
        for m in migs:
            row = done.get(m.version)
            if row and row["checksum"] != m.checksum:
                raise MigrationError(f"{m.path.name} was changed after it was applied; add a new migration instead")
        for m in migs:
            if m.version in done:
                continue
            if target and m.version > target:
                break
            try:
                conn.execute(m.up)
                conn.execute("insert into schema_migrations (version, name, checksum) values (%s,%s,%s)",
                             (m.version, m.name, m.checksum))
                conn.commit()
            except Exception as exc:
                conn.rollback()
                raise MigrationError(f"{m.path.name} failed: {exc}") from exc
            applied_now.append(m.version)
    finally:
        conn.execute("select pg_advisory_unlock(%s)", (LOCK_ID,))
        conn.commit()
    return applied_now


def rollback(conn: psycopg.Connection, directory: Path = MIGRATIONS_DIR, steps: int = 1) -> list[str]:
    """Run the down section of the last `steps` applied migrations (newest first)."""
    _ensure_table(conn)
    conn.execute("select pg_advisory_lock(%s)", (LOCK_ID,))
    conn.commit()
    reverted: list[str] = []
    try:
        by_version = {m.version: m for m in load(directory)}
        done = sorted(_applied(conn), reverse=True)[:steps]
        for v in done:
            m = by_version.get(v)
            if m is None or not m.down:
                raise MigrationError(f"migration {v} has no down section; cannot roll back")
            try:
                conn.execute(m.down)
                conn.execute("delete from schema_migrations where version = %s", (v,))
                conn.commit()
            except Exception as exc:
                conn.rollback()
                raise MigrationError(f"rollback of {m.path.name} failed: {exc}") from exc
            reverted.append(v)
    finally:
        conn.execute("select pg_advisory_unlock(%s)", (LOCK_ID,))
        conn.commit()
    return reverted


def reset(conn: psycopg.Connection) -> None:
    """DEV ONLY: drop everything in the public schema."""
    conn.execute("drop schema public cascade")
    conn.execute("create schema public")
    conn.commit()


def create(name: str, directory: Path = MIGRATIONS_DIR) -> Path:
    if not re.fullmatch(r"[a-z0-9_]+", name):
        raise MigrationError("use lowercase letters, digits and underscores in the migration name")
    existing = [int(m.version) for m in load(directory)]
    nxt = (max(existing) + 1) if existing else 1
    path = directory / f"{nxt:04d}_{name}.sql"
    path.write_text(f"{UP}\n\n\n{DOWN}\n\n", encoding="utf-8")
    return path
