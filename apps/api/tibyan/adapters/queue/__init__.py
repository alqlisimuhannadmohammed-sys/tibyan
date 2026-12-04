"""B8: the one concrete `Queue` port implementation, PostgreSQL-backed."""

from __future__ import annotations

from tibyan.adapters.queue.postgres_queue import PostgresQueue

__all__ = ["PostgresQueue"]
