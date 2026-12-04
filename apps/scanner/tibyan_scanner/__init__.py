"""عامل الفحص (Playwright). لا دور قاعدة بيانات (انظر doc/ARCHITECTURE.md §2).

ممنوع هيكلياً استيراد `tibyan` (apps/api) من هذه الحزمة — مفروض بـ
import-linter (.importlinter, contract "scanner never imports api").
B1: هيكل فقط. المنطق الفعلي (الجلسات الخمس، egress-guard، SSRF) يُبنى في B7.
"""

from tibyan_scanner.stub import scanner_identity

__all__ = ["scanner_identity"]
