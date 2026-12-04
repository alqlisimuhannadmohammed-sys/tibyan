# VERIFIED_FACTS.md — حقائق تحقَّقتُ منها فعلياً (مصدرها وتاريخ التحقق)

كل سطر هنا تحقَّقتُ منه بنفسي فعلياً (فتح ملف، تشغيل أمر، قراءة سطر بسطر) — لا نقلاً عن وصف تحليلي دون تحقق مباشر. تاريخ كل التحققات: 2026-11-18.

| الحقيقة | كيف تحقَّقت | المصدر |
|---|---|---|
| لا يوجد مستودع git في `G:\project\project` | `git` info في بيئة الجلسة ("Is a git repository: false") | بيئة الجلسة |
| كل ملفات `Analysis/*.txt` الثمانية موجودة فعلياً وقُرئت كاملة (سطراً بسطر، عبر فروع فرعية مخصَّصة لكل ملف) | `wc -l` + قراءة كاملة فعلية | `Analysis/*.txt` |
| `tools.txt.txt` يحوي 3 مفاتيح API فعلية (Gemini، DeepSeek، Grok/xAI) بترتيب أولوية صريح Gemini←DeepSeek←Grok، ومتطلب تبديل ديناميكي وتدوير سهل للمفاتيح | قراءة الملف كاملاً (49 سطراً) | `tools.txt.txt` (القيم نُقلت لـ`.env`، لم تُطبع هنا) |
| 13 أرشيف مرجعي موجودة فعلياً في `references/repos/`، بالأحجام الدقيقة من `ls -la` | أمر `ls -la` فعلي | `references/repos/` |
| تراخيص 11 من أصل 13 أرشيفاً متحقَّقة بقراءة ملف `LICENSE` الفعلي المستخرَج (`unzip -p`)؛ أرشيفان (TOS-Summary، Terms-and-Conditions-Summarizer) **لا يحويان ملف ترخيص إطلاقاً** (تحقَّق بالجرد الكامل لمحتوياتهما)؛ أرشيف `easylist` رخصته في صفحة خارجية لا داخل الأرشيف، وتحقَّقت منها بالفعل عبر WebFetch | `unzip -l`/`unzip -p` + WebFetch فعلي على `easylist.to/pages/licence.html` | `doc/licenses.md` |
| `PolicyGapper-main.zip` يحوي ترخيصين مختلفين فعلياً: MIT في الجذر، وGPLv3 منفصل في `PolicyGapper/Utils/ISDCAC/LICENSE` | `unzip -l` + `unzip -p` لكلا الملفين | `references/repos/PolicyGapper-main.zip` |
| `PolicyGapper-main.zip` يحوي مجلد `Dataset/` بملفات JSON/PDF تحمل أسماء حزم تطبيقات حقيقية (مثل `com.beetstra.licenseplate`)، بلا أي بيان ترخيص لهذه البيانات تحديداً داخل الأرشيف | `unzip -l` كامل على الأرشيف | نفس الأرشيف |
| محاولة جلب `https://laws.boe.gov.sa/` فشلت فعلياً بخطأ اتصال (`ECONNRESET`) | استدعاء WebFetch فعلي، 2026-11-18 | سجل هذه الجلسة |
| محاولة جلب `https://sdaia.gov.sa/ar/Research/Pages/DataProtection.aspx` أعادت صفحة "Request Rejected" صريحة من الخادم (معرّف دعم 4288719274526892119) | استدعاء WebFetch فعلي، 2026-11-18 | سجل هذه الجلسة |
| الثوابت I1–I12 معرَّفة حرفياً في البرومبت الرئيسي §3.2 وفي Analysis 1 §0.6؛ الثوابت I13–I19 معرَّفة حرفياً في Analysis 2 §3.18 | قراءة مباشرة لكلا الملفين | `البرومبات الرئيسيه.txt`, `Analysis/Detailed Analysis 2.txt` |
| تصحيحات C1–C6 موجودة فعلياً في `Detailed Analysis 4.txt` §5.14 (لا في أي ملف آخر)؛ C7–C12 في `Detailed Analysis 5.txt`؛ C13–C20 في `Detailed Analysis 6.txt` §9.1 | قراءة كاملة فعلية لكل ملف عبر فروع فرعية مخصَّصة | الملفات الثلاثة المذكورة |
| لا توجد مرحلة تحليل موثَّقة باسم "المرحلة 9" (أمن/خصوصية/أخلاقيات بالتفصيل الكامل) ولا "المرحلة 10" (مختبر/قياس بالتفصيل الكامل) ولا "المرحلة 12" (وثيقة نهائية موحَّدة لاحقة) في أي من الملفات الثمانية المقروءة | قراءة كاملة لكل الملفات الثمانية وتتبّع ترقيم المراحل الداخلي في كل منها | `Analysis/*.txt` (كل الملفات) |
| `New Text Document.txt` مزيج من محادثة Gemini سابقة (أسطر 1–109) ومسودة منتج مبكرة باسم "Bayyin" تستعمل SQLite (أسطر 110–654)، كلاهما أقدم من ومتجاوَز بقرارات `Detailed Analysis 1.txt` (D1–D5) | قراءة كاملة فعلية | `Analysis/New Text Document.txt` |

## Part G (B30 resume, 2026-11-27) — Groq provider, verified live

All rows below verified live this session, 2026-11-27, against the real Groq
API with the real key from `.env.local` (never printed/logged — see
`apps/api/tibyan/adapters/llm/redaction.py`'s `gsk_` key-shape pattern and
`apps/api/tests/test_adapters_llm_redaction.py::test_fake_groq_key_never_leaks_in_errors_or_logs`).

| Fact | How verified | Source |
|---|---|---|
| `GROQ_API_KEY` in `.env.local` is a real, working key (`gsk_` prefix — Groq, a separate company/API from xAI/Grok) | `GET https://api.groq.com/openai/v1/models` with `Authorization: Bearer <key>` returned HTTP 200 with 11 real model ids | live HTTP call, this session |
| The account's model list is: `allam-2-7b`, `canopylabs/orpheus-arabic-saudi`, `canopylabs/orpheus-v1-english`, `meta-llama/llama-prompt-guard-2-22m`, `meta-llama/llama-prompt-guard-2-86m`, `openai/gpt-oss-120b`, `openai/gpt-oss-20b`, `openai/gpt-oss-safeguard-20b`, `qwen/qwen3.8-27b`, `whisper-large-v3`, `whisper-large-v3-turbo` | same live `/models` call | live HTTP call, this session |
| `openai/gpt-oss-120b` was chosen as `GroqProvider`'s default model: the others are speech-to-text (`whisper-*`), text-to-speech (`canopylabs/orpheus-*`), small prompt-guard classifiers (`meta-llama/llama-prompt-guard-2-*`), or a smaller Arabic-specialized 7B model (`allam-2-7b`) judged too small for this task's structured-extraction accuracy bar; `openai/gpt-oss-120b` is the largest general-purpose model available and answered a real Arabic prompt correctly below | reasoning on the live model list above, plus the live call below | this session |
| Groq's chat-completions endpoint (`POST https://api.groq.com/openai/v1/chat/completions`) is OpenAI-compatible: request body `{"model", "messages", "response_format": {"type": "json_object"}}`, bearer auth, reply text at `choices[0].message.content` (same path `DeepSeekProvider`/`GeminiProvider` already read) | live call with an Arabic prompt + `response_format: json_object`; HTTP 200, reply was a valid Arabic JSON object (`{"relation":"CONFIRMS","note":"نحن لا نشارك بياناتك"}`) | live HTTP call, this session |
| `openai/gpt-oss-120b` is a reasoning model: the response's `message` object carries an extra `reasoning` field (chain-of-thought) alongside `content`; `content` itself stays the clean final JSON answer, never mixed with the reasoning text | live call inspecting `choices[0]["message"].keys()` -> `['content', 'reasoning', 'role']` | live HTTP call, this session |
| Groq documents HTTP 429 (rate limit) with a `Retry-After` header in seconds | https://console.groq.com/docs/rate-limits (checked live, 2026-11-27) | provider docs, this session |

## Part B31 (2026-11-28) — real Chromium third-party cookie behaviour, measured directly

| Fact | How verified | Source |
|---|---|---|
| A real third-party `Set-Cookie` with no `SameSite` attribute is dropped by the Playwright-bundled Chromium (131.0.6778.33) with `blockedReasons=["SameSiteUnspecifiedTreatedAsLax"]` — real Chrome-80-era SameSite-by-default, NOT a blanket "third-party cookies disabled" | isolated repro: two real local HTTP servers on genuinely different `.lab` eTLD+1 hosts, real CDP `Network.requestWillBeSentExtraInfo`/`responseReceivedExtraInfo` subscription | this session, `b31_repro.py` (scratch, not committed) |
| The SAME cookie, reissued as `SameSite=None; Secure` over a real HTTPS connection (self-signed cert, `--ignore-certificate-errors`), is NOT blocked (`blockedCookies=[]`) and appears in `context.cookies()` | same repro harness, HTTPS variant | this session, `b31_repro2.py` (scratch, not committed) |

## Part X (B32, 2026-11-28) — xAI (Grok), real paid key

All rows below verified live this session, 2026-11-28, against the real xAI
API with the real, now-paid `XAI_API_KEY` from `.env.local` (`xai-` prefix,
never printed — redaction pattern already covered by
`test_adapters_llm_redaction.py`).

| Fact | How verified | Source |
|---|---|---|
| `GET https://api.x.ai/v1/models` returns exactly 3 model ids: `grok-4.3`, `grok-4.5`, `grok-imagine-image`. The previous code default, `grok-4.7`, does not exist on this account | live HTTP call, this session | live HTTP call |
| `grok-4.5` was chosen as the new `GrokProvider.DEFAULT_MODEL`: `grok-imagine-image` is image generation (wrong modality), `grok-4.3` is the older text model; `grok-4.5` is the current flagship and answered a real Arabic JSON-extraction prompt correctly (see below) | reasoning on the live model list + the live call below | this session |
| `POST https://api.x.ai/v1/responses` with `{"model": "grok-4.5", "input": ...}` returns `output[].content[].{type:"output_text", text}` — the exact shape `GrokProvider._extract_output_text` already parses; no adapter change needed beyond the model name | live call, this session | live HTTP call |
| A real Arabic prompt asking for a JSON verdict on a policy-vs-behavior pair returned a clean, valid Arabic JSON object (`{"relation":"تناقض","note":"..."}`) over this same endpoint | live call, this session | live HTTP call |
| An invalid key gets **HTTP 400** (`{"code":"invalid-argument","error":"Incorrect API key provided..."}`), NOT 401/403 as `classify_status` previously assumed for xAI — this was a real misclassification gap (such a response fell through to the generic `LLMResponseError`, not `LLMAuthenticationError`); fixed in `base.py` via a body-wording check (`_AUTH_KEYWORDS`), same pattern as the existing `_QUOTA_KEYWORDS` check | live call with a deliberately invalid key, this session | live HTTP call |
| A model name xAI does not recognize (the old `grok-4.7` default) gets **HTTP 404** (`{"code":"not-found","error":"The model grok-4.7 does not exist or your team ... does not have access to it..."}`) — correctly classified today as a generic `LLMResponseError` (no change needed; this is not an auth/quota condition) | live call before the model-name fix was applied, this session (reproduced twice) | live HTTP call |
| Live E1 acceptance (lab's 8 scenarios, isolated `GrokProvider`, `test_b32_xai_live_e1_acceptance.py`) run TWICE: 7/8 scenarios succeed with correct ground-truth quote each time (one run had an extra/no-match on s1 instead), but **`s3_continues_after_reject` reliably times out at the 20s default (`httpx.ReadTimeout`) on both runs** — real, reproducible instability, not a one-off network blip. Per-call latency ranges 6.8s–18.2s (xAI's `grok-4.5` is a reasoning model with a visible `reasoning` field) vs Groq's 1.2s–12.8s on the same scenarios (`test_b30_groq_live_e1_acceptance.py`) | two live full runs of both acceptance tests, this session | this session |
| **Decision (evidence-based, per B32's own rule): xAI is NOT adopted as primary.** It is slower (2–6x higher per-call latency) and unstable at the current timeout (1/8 scenarios failed, reproducibly, on both runs) where Groq had zero failures across both the B30 and B32 runs. `AI_PROVIDER_PRIMARY` stays `groq`; `grok` (xAI) remains available as a configured fallback (`AI_PROVIDER_FALLBACK_3=grok`) — a correctly-configured extra provider in the chain, not the primary | reasoning on the two measured runs above | `doc/DECISIONS.md#D-ENG-B32-1` |
