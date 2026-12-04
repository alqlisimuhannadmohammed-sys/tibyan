"""LAW-INTEGRATION (Phase 1): run this AFTER reviewing
`doc/legal/REVIEW-SHEET.md` line by line against the actual PDFs in
`doc/legal/sources/`. For every row id the owner approves, flips
`ref.legal_refs.pending_owner_review` to FALSE and sets
`verified_by`/`verified_at` to the owner's own name/today — never run by
an automated session on its own (`tibyan.domain.regulatory` would
otherwise keep treating every row as if zero references existed).

Usage (run by the OWNER, not by a Claude session):
    python tools/approve_legal_refs.py --dsn postgresql://... \\
        --verified-by "Muhannad" --approve 3 5 7 9
    python tools/approve_legal_refs.py --dsn postgresql://... --list
    python tools/approve_legal_refs.py --dsn postgresql://... \\
        --verified-by "Muhannad" --approve-all

This script never decides which rows are correct — it only flips the
column for ids the human caller passed on the command line.
"""

from __future__ import annotations

import argparse
import sys

import psycopg


def list_pending(conn: psycopg.Connection) -> None:
    rows = conn.execute(
        "SELECT legal_ref_id, law_name, article_ref, topic_id, "
        "       left(official_text_excerpt, 60) "
        "FROM ref.legal_refs WHERE pending_owner_review = TRUE ORDER BY law_name, article_ref"
    ).fetchall()
    if not rows:
        print("لا صفوف بانتظار المراجعة (pending_owner_review=TRUE صفر).")
        return
    for legal_ref_id, law_name, article_ref, topic_id, excerpt_preview in rows:
        print(f"{legal_ref_id}  [{topic_id}]  {law_name} — {article_ref}")
        print(f"    {excerpt_preview}...")


def approve(
    conn: psycopg.Connection, legal_ref_ids: list[str], verified_by: str
) -> int:
    with conn.cursor() as cur:
        cur.execute(
            "UPDATE ref.legal_refs "
            "SET pending_owner_review = FALSE, verified_by = %s, verified_at = CURRENT_DATE "
            "WHERE legal_ref_id = ANY(%s::uuid[])",
            (verified_by, legal_ref_ids),
        )
        count = cur.rowcount
    conn.commit()
    return count


def approve_all(conn: psycopg.Connection, verified_by: str) -> int:
    with conn.cursor() as cur:
        cur.execute(
            "UPDATE ref.legal_refs "
            "SET pending_owner_review = FALSE, verified_by = %s, verified_at = CURRENT_DATE "
            "WHERE pending_owner_review = TRUE",
            (verified_by,),
        )
        count = cur.rowcount
    conn.commit()
    return count


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dsn", required=True, help="PostgreSQL DSN")
    parser.add_argument("--list", action="store_true", help="اعرض الصفوف المعلّقة، لا تغيّر شيئاً")
    parser.add_argument(
        "--approve", nargs="*", default=None, metavar="LEGAL_REF_ID", help="موافقة على صفوف محددة"
    )
    parser.add_argument("--approve-all", action="store_true", help="موافقة على كل الصفوف")
    parser.add_argument("--verified-by", default=None, help="اسم المالك (مطلوب مع --approve/--approve-all)")  # noqa: E501
    args = parser.parse_args()

    with psycopg.connect(args.dsn, autocommit=False) as conn:
        if args.list or not (args.approve or args.approve_all):
            list_pending(conn)
            return 0

        if not args.verified_by:
            print("خطأ: --verified-by مطلوب مع --approve أو --approve-all.", file=sys.stderr)
            return 2

        if args.approve_all:
            count = approve_all(conn, args.verified_by)
        else:
            count = approve(conn, args.approve, args.verified_by)
        print(f"تمت الموافقة على {count} صفاً باسم {args.verified_by!r}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
