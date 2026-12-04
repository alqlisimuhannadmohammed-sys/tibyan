"""`domain` — طبقة نقية بلا I/O وبلا إطار عمل (مفروضة بـimport-linter في CI).

لا يُسمح لهذه الطبقة باستيراد `engines`/`ports`/`adapters`/`ingest`/
`public_api`/`agent_api`/`worker`، ولا أي مكتبة إطار عمل (fastapi,
sqlalchemy, httpx, psycopg, ...). الاستثناء الوحيد المسموح: مكتبات قياسية
أو أنواع نقية (pydantic للـ dataclasses عند الحاجة لاحقاً، بلا I/O).

B1: دالة مثال واحدة فقط (`is_closed_verdict`) تثبت أن الطبقة قابلة للاختبار
والفحص الصارم (mypy --strict) فعلياً. المنطق الحقيقي (التطبيع، البوابات،
decide_forward/decide_reverse) يُبنى في B4.
"""

from tibyan.domain.verdict_gate import is_closed_verdict

__all__ = ["is_closed_verdict"]
