"""`GET /healthz` / `GET /readyz` (Analysis 3 §4.7.2, R0)."""

from __future__ import annotations

from typing import Any

import psycopg
from fastapi import APIRouter, Depends

from tibyan.public_api.deps import get_conn
from tibyan.public_api.errors import PROBLEM_JSON_RESPONSES

router = APIRouter(tags=["health"], responses=PROBLEM_JSON_RESPONSES)


@router.get("/healthz")
def healthz() -> dict[str, Any]:
    return {"status": "ok"}


@router.get("/readyz")
def readyz(conn: psycopg.Connection = Depends(get_conn)) -> dict[str, Any]:
    conn.execute("SELECT 1")
    return {"status": "ok"}


__all__ = ["router"]
