"""Database adapters: Alembic migrations, seed scripts, canonical hashing.

Per CLAUDE.md layering, this package is an *adapter* (infrastructure, I/O —
real psycopg connections, real file reads of packages/schemas/**), never
imported from tibyan.domain.*.
"""
