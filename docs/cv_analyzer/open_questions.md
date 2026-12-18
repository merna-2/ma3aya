# الأسئلة المفتوحة — CV Analyzer

آخر تحديث: 2026-12-16، بعد ردود Merna وAya وNada. القرارات اللي اتاخدت في `decisions.md`.
⏳ = مستني رد · ✅ = اتحل (التفاصيل في `decisions.md`)

## 🔴 Merna: قرارات جديدة بعد رد Nada

| # | السؤال | ليه |
|---|---|---|
| N1 ⏳ | **تعارض:** لما معيار مايتحسبش ومفيش overall score، الـ analysis يبقى `FAILED` (قرارك D2)، ولا `DONE` بـ evaluation `partial` (RC3-a والـ design CD-06)؟ | الكود بيدعم الاتنين (`PARTIAL_POLICY`)، والـ default دلوقتي D2. وفي الحالتين المعايير بترجع كل واحد لوحده، وكل واحد ماتحسبش معاه سببه |
| N2 ⏳ | صياغة قصيرة لأسباب رفض الملف اللي بتتحط جوه templates الـ B-05/B-06. المعتمد دلوقتي "it isn't written in English" بس | `docs/output_schema.md` §3 فيه القايمة |
| N3 ⏳ | صياغة الـ Spelling feedback: Nada مقترحة "Check these words — they may be misspelled: {words}" بدل "Fix the spelling mistakes…"، لأن الـ checker ممكن يعلّم على أسامي صح | النص موجود كـ fallback بس، والواجهة بتعرض بالـ `code` |
| N4 ⏳ | مفيش `queued`: الـ job يبدأ `PROCESSING` + `step = file_received`. موافقة؟ | Nada اقترحت كده عشان يطابق SEQ 2 |
| N5 ⏳ | يتسجّل كقرار إن state الـ "OCR low-quality flag" (UC-51) **مش هتظهر** في الـ build ده، لأن الـ OCR مقفول (D3) | عشان الـ design والـ docs يفضلوا متطابقين |
| N6 ⏳ | مين اللي يكتب ويعتمد النصوص العربي في الـ catalogue (D-20)؟ | لحد ما يتحدد، ماحدش يترجم من عنده |
| N7 ⏳ | نص "مهارات مش متقيّمة" اللي هيظهر جنب الـ `unmatched_terms` (اقتراح Aya) | محتاج موافقتك زي أي نص للطالب |

## 🔴 Mayada & Nour (Backend)

اتعمل الربط في `feature/cv-analyzer` (D13–D16). الحاجات اللي لسه **PROVISIONAL** في الكود ومحتاجة مراجعة في الـ PR معلّمة تحت.

| # | السؤال | بيوقّف إيه |
|---|---|---|
| S2 🟡 | الـ API contract **اتنفّذ** زي `output_schema.md` §1: `POST /api/v1/cv` (202 + `job_id`)، و`GET /api/v1/cv/jobs/{job_id}`، و`GET /api/v1/cv/latest`. الـ body بـ `{success, data}` زي الـ Readiness | مراجعة في الـ PR |
| S3 ✅ | جدولين بس: `cv_analyses` (صف لكل CV مرفوع، والملف نفسه مابيتخزنش) و`cv_skills`. مفيش جدول `cvs` لوحده لأن مفيش بيانات ليه غير اللي في `cv_analyses` (D14) | — |
| S4 ✅ | `cv_skills.cv_level` (D13) | — |
| S10 🟡 | **PROVISIONAL:** الـ job شغال بـ FastAPI `BackgroundTasks` جوه الـ API process. لو الـ process وقف والـ job شغال، الصف بيفضل `PROCESSING` | لو عندكم queue تانية نغيّرها |
| S7 🟡 | اتنفّذ زي الاقتراح: `UNSUPPORTED_FILE_TYPE`/`FILE_EMPTY`/`FILE_TOO_LARGE` وقت الـ upload، والباقي `FAILED` جوه الـ job | مراجعة في الـ PR |
| S1 ✅ | 5 MB (D15) | — |
| S6 🟡 | 415 / 413 / 422 زي الاقتراح | مراجعة في الـ PR |
| S8 🟡 | اتضافوا في `requirements.txt` ومعاهم `python-multipart` (لازم لرفع الملفات)، و`reportlab` في `requirements-dev.txt` للـ tests | مراجعة في الـ PR |

## 🟠 الفريق كله: الـ CV Score rubric (`cv_score_rubric.md`)

| # | السؤال |
|---|---|
| R1 ⏳ | GitLab وBitbucket يتحسبوا في معيار الـ GitHub؟ (دلوقتي لأ، حسب نص الـ spec) |
| R2 ⏳ | Quantified: 1 سطر = 10، و2 = 20، و3 أو أكتر = 30. مناسب؟ |
| R3 ⏳ | **موافقة على `pyspellchecker`؟** لو اترفضت، معيار الإملاء محتاج طريقة تانية خالص |
| R4 ⏳ | Section Completeness: الـ Summary يفضل إجباري؟ |

## 🟢 Aya

| # | السؤال |
|---|---|
| A7 ⏳ | عرضك إنك تضيفي عمود `list_only` في `skill_aliases.csv`: **أيوه، ياريت.** الكود جاهز يقراه، ولما يتضاف بيبقى هو المرجع بدل القايمة اللي في الكود (`normalizer.AMBIGUOUS_TERMS`) |

## ⚖️ المشرف (عن طريق Merna)

| # | السؤال |
|---|---|
| SUP-5 ⏳ | الـ OCR مطلوب في الإصدار ده؟ |
| SUP-2 / Q7 ⏸️ | لو اتوافق على الـ ML features: نستخرج من الـ CV عدد المشاريع والـ internship؟ |

## ✅ اتحل

Q2 (D1) · M2 (D2) · P1 (D3) · P2 (D4) · A1 (D5) · A2–A6 (D6–D10) · F1 وF2 اتردّ عليهم من Nada، وطلّعوا N1–N7 وS7
