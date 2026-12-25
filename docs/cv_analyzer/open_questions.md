# الأسئلة المفتوحة — CV Analyzer

آخر تحديث: 2026-12-16، بعد ردود Merna وAya وNada. القرارات اللي اتاخدت في `decisions.md`.
⏳ = مستني رد · ✅ = اتحل (التفاصيل في `decisions.md`)

## 🔴 Merna: قرارات جديدة بعد رد Nada

| # | السؤال | ليه |
|---|---|---|
| N1 ✅ | اتحسم (Merna، 2026-12-16): `DONE` + `partial`. شوف D18 في `decisions.md` | — |
| N2 ✅ | صياغة قصيرة لأسباب رفض الملف اللي بتتحط جوه templates الـ B-05/B-06. المعتمد دلوقتي "it isn't written in English" بس | `docs/output_schema.md` §3 فيه القايمة → ✅ اتحسم (D29)، النصوص في `output_schema.md` |
| N3 ✅ | صياغة الـ Spelling feedback: Nada مقترحة "Check these words — they may be misspelled: {words}" بدل "Fix the spelling mistakes…"، لأن الـ checker ممكن يعلّم على أسامي صح | النص موجود كـ fallback بس، والواجهة بتعرض بالـ `code` → ✅ اتحسم (D29) |
| N4 ✅ | مفيش `queued`: الـ job يبدأ `PROCESSING` + `step = file_received`. موافقة؟ | Nada اقترحت كده عشان يطابق SEQ 2 → ✅ اتحسم (D29): من غير `queued` |
| N5 ✅ | state الـ "OCR low-quality flag" (UC-51) **بقت بتظهر**: `extraction.ocr_quality.low_quality` + warning `OCR_LOW_QUALITY` + `cv_score_error.reason = "ocr_low_quality"` (D21) | — |
| N6 ✅ | مين اللي يكتب ويعتمد النصوص العربي في الـ catalogue (D-20)؟ | لحد ما يتحدد، ماحدش يترجم من عنده → ✅ اتحسم (D29): Merna بتكتب العربي، وNada بتراجع |
| N7 ✅ | نص "مهارات مش متقيّمة" اللي هيظهر جنب الـ `unmatched_terms` (اقتراح Aya) | محتاج موافقتك زي أي نص للطالب → ✅ اتحسم (D29) |

## 🔴 Mayada & Nour (Backend)

اتعمل الربط في `feature/cv-analyzer` (D13–D16). الحاجات اللي لسه **PROVISIONAL** في الكود ومحتاجة مراجعة في الـ PR معلّمة تحت.

| # | السؤال | بيوقّف إيه |
|---|---|---|
| S2 🟡 | الـ API contract **اتنفّذ** زي `output_schema.md` §1: `POST /api/v1/cv` (202 + `job_id`)، و`GET /api/v1/cv/jobs/{job_id}`، و`GET /api/v1/cv/latest`. الـ body بـ `{success, data}` زي الـ Readiness | مراجعة في الـ PR |
| S3 ✅ | جدولين بس: `cv_analyses` (صف لكل CV مرفوع، والملف نفسه مابيتخزنش) و`cv_skills`. مفيش جدول `cvs` لوحده لأن مفيش بيانات ليه غير اللي في `cv_analyses` (D14) | — |
| S4 ✅ | `cv_skills.cv_level` (D13) | — |
| S10 ✅ مؤقت | `BackgroundTasks` اتوافق عليها للمرحلة دي (D17). لو الـ process وقف والـ job شغال، الصف بيفضل `PROCESSING` | نظام الـ jobs النهائي لما الفريق يتفق عليه |
| S7 🟡 | اتنفّذ زي الاقتراح: `UNSUPPORTED_FILE_TYPE`/`FILE_EMPTY`/`FILE_TOO_LARGE` وقت الـ upload، والباقي `FAILED` جوه الـ job | مراجعة في الـ PR |
| S1 ✅ | 5 MB (D15) | — |
| S6 🟡 | 415 / 413 / 422 زي الاقتراح | مراجعة في الـ PR |
| S8 🟡 | اتضافوا في `requirements.txt` ومعاهم `python-multipart` (لازم لرفع الملفات)، و`reportlab` في `requirements-dev.txt` للـ tests | مراجعة في الـ PR |

## 🟠 الفريق كله: الـ CV Score rubric (`cv_score_rubric.md`)

| # | السؤال |
|---|---|
| R1 ✅ | GitLab وBitbucket يتحسبوا في معيار الـ GitHub؟ (دلوقتي لأ، حسب نص الـ spec) → ✅ اتحسم (D27): GitLab وBitbucket بيتحسبوا |
| R2 ✅ | Quantified: 1 سطر = 10، و2 = 20، و3 أو أكتر = 30. مناسب؟ → ✅ اتحسم (D28) |
| R3 ✅ | **موافقة على `pyspellchecker`؟** لو اترفضت، معيار الإملاء محتاج طريقة تانية خالص → ✅ اتحسم (D28): `pyspellchecker==0.9.1` |
| R4 ✅ | Section Completeness: الـ Summary يفضل إجباري؟ → ✅ اتحسم (D28): الـ Summary إجباري |

## 🟢 Aya

| # | السؤال |
|---|---|
| A7 ✅ | عمود `list_only` **اتضاف** (taxonomy v4، 40 alias) وبقى هو المرجع (D24) |

## ⚖️ المشرف (عن طريق Merna)

| # | السؤال |
|---|---|
| SUP-5 ✅ | الـ OCR مطلوب في الإصدار ده؟ **أيوه، واتنفّذ (D20–D22)** |
| SUP-2 / Q7 ⏸️ | لو اتوافق على الـ ML features: نستخرج من الـ CV عدد المشاريع والـ internship؟ |

## ✅ اتحل

Q2 (D1) · M2 (D2) · P1 (D3) · P2 (D4) · A1 (D5) · A2–A6 (D6–D10) · F1 وF2 اتردّ عليهم من Nada، وطلّعوا N1–N7 وS7

## 🟠 جديد بعد الـ OCR (2026-12-22)

| # | لمين | السؤال |
|---|---|---|
| S11 ✅ | Mayada & Nour | ✅ **اتأكد (Mayada & Nour، 2026-12-24):** الـ image بتتبني بـ `tesseract-ocr` و`tesseract-ocr-eng` (Tesseract 5.5.0، إنجليزي بس). جوه الـ container: `pytest tests/cv_analyzer` → 174 passed، 0 skipped، و`test_ocr.py` → 20 passed، 0 skipped. وموافقين على الـ merge |
| N8 ✅ | Merna | تحديث master spec §4.1 بإن الـ CV ممكن يبقى PDF أو DOCX أو PNG أو JPG (D22). **Merna هتحدّثه بنفسها** (2026-12-22)، وهتعلّم SUP-5 done في الـ readiness spec بعد الـ merge |
| N9 ✅ | Merna + Salma | النصوص **اتعتمدت (Merna، 2026-12-22)**: `ocr_low_quality` والأنواع المش مدعومة. الإنجليزي اتحط في الـ fallback، والإنجليزي والعربي الاتنين في `output_schema.md` عشان Salma |
| E4 ✅ | Nayera | تقييم الأسبوع 4: صور CVs حقيقية أكتر، منها صور موبايل، عشان نأكد الـ 85 والـ 0.30 → ✅ اتعمل 2026-12-24 على 18 ملف حقيقي، منهم 12 OCR (`ocr_eval.md` §4) |
| A8 ✅ | Aya | **(اختياري)** توفيق القايمتين: 22 كلمة كانت list-only في الكود ومش عندها: android، app development، app navigation، cnn، cron jobs، data modeling، data preparation، data science، feature extraction، feature selection، firewalls، local storage، material design، mobile apps، mobile ui، mobile ux، rnn، secure storage، transformers، viewmodel، visualization، web basics. دول بقوا بيتحسبوا جوه الجمل، والتقييم ماتأثرش، فده للمراجعة بس → ✅ Aya علّمت 13 من الـ 22 (D26) |
| S12 ⏳ | Mayada & Nour | جدول `skill_aliases` في الـ DB مفيهوش `list_only`. الـ CV Analyzer مش محتاجه (بيقرا الـ CSV). Aya بتعمله `ALTER TABLE` في الـ loader بتاعها، بس لو أي حاجة في الـ backend هتحتاجه، يبقى محتاج Alembic migration (0008)، ودي تبقى عندكم → Mayada & Nour أكدوا (2026-12-24): مش محتاجينه دلوقتي، ولو احتاجوه هتبقى migration 0008 |
| M10 ✅ | Merna | موافقة على `OCR_BLANK_PAGE_MAX_WORDS = 5` (F-06): الصفحة اللي الـ OCR يلاقي فيها أقل من 5 كلمات تعتبر فاضية، عشان صفحة template مليانة أشكال ماتشيلش الـ score من CV نصي. الأدلة في `eval_week4.md` §2 → ✅ Merna وافقت 2026-12-23 (مؤقت زي الـ 85 والـ 30%) |
| A9 ✅ | Aya | aliases ناقصة من تقييم الأسبوع 4 (`eval_week4.md` §4): `responsive layout(s)`، `responsive styling`، `offline support`، `python scripts`، `automation scripts`، `frontend tests`، `statistics and probability`، و`shell scripting` هل يبقى لـ `scripting_automation` كمان. وهل `command line` يبقى `list_only` (§5) → ✅ Aya ضافت الـ aliases (D26) |
| K1 ✅ | Nayera | أخطاء الـ answer key (`eval_week4.md` §3) اتصلحت في `answer_key.json`، والأصل في `answer_key.original.json`. لو صاحب الـ key عنده اعتراض على أي تصحيح، يقول |
| A10 ✅ | Aya | aliases من كلمتين للجمل اللي لسه فايتة بعد taxonomy 2026-12-23 (القايمة في `eval_week4.md` §8) → ✅ Aya ضافت 45 alias (D31) |
| A11 ✅ | Aya | aliases للجمل اللي فوّتت الـ level في أول CVs held-out (`eval_week4.md` §10): network traffic وnetwork protocols لـ `networking_basics`، وlinear regression وdecision tree لـ `ml_fundamentals`، و"compared … models" لـ `model_evaluation`، وهل clustering جوه جملة تتحسب → **Aya (2026-12-25):** هتضيف 10 aliases في الدفعة الجاية، بعد merge الـ migration 0009: offline storage، وoffline functionality، وnetwork traffic، وnetwork protocol(s)، وlinear regression، وdecision tree(s)، وclustering techniques، وclustering algorithms. وماضافتش compared models، لأنها مش هتمسك الجملة، وعامة جدًا. **اختبار Nayera قبل التثبيت (2026-12-25):** الـ 10 aliases اتجربت محليًا على 41 ملف حقيقي، منهم الـ 10 الأصليين وE4 وE5. النتيجة: **ولا مهارة جديدة ولا level اتغير على أي ملف حقيقي.** التغيير الوحيد إن clustering algorithms بقت كلمة إضافية لـ `ml_fundamentals` كانت طالعة أصلًا في ملفين. وعلى الـ synthetic: CV-11 بقى `ml_fundamentals` = 2، وCV-19 بقى `networking_basics` = 2. فـ linear regression وdecision tree مش محتاجين `list_only`. ورقم أول تشغيل للـ held-out (§10) متسجل قبل الدفعة، وبعدها الملفين بيطلعوا من الـ held-out → ✅ اتطبقت (D32، aliases v5) |
| K2 ✅ | Aya أو Amina | مراجعة عمياء لتصحيحات key الـ held-out (`eval_week4.md` §10)، من غير ما يشوفوا نتيجة الـ analyzer. لحد ما ترجع، الرقم الرسمي هو الخام (Merna، 2026-12-25) → ✅ Amina (2026-12-25): 4 من 5 متفقين، والخامسة سؤال rubric (R5). التفاصيل في `eval_week4.md` §10 |
| R5 ✅ | Merna | `quantified_lines`: الـ rubric بيقول "رقم بيقيس **نتيجة**"، بس أمثلته المعتمدة فيها أرقام حجم، زي `12 endpoints` و`1,000+ downloads`، والـ analyzer بيعدّها. Amina لاحظت إن CV-11 فيه 3 أرقام، 1 بس منهم نتيجة ("18%"). **الاقتراح:** نعدّل صياغة الـ rubric لـ "رقم بيقيس الشغل أو نتيجته" عشان تطابق الأمثلة والكود. التاني إننا نعد النتايج بس، وده محتاج فهم للمعنى، وصعب يتعمل بقواعد → ✅ **Merna (2026-12-25): "رقم بيقيس الشغل أو نتيجته"**. الـ rubric اتعدّل يطابق الأمثلة والكود، والكود ماتغيرش. وبكده CV-11 فيه 3 سطور زي التصحيح، والنقطة الخامسة في K2 اتقفلت |
| A12 ✅ | Aya | كتابة "Postman" في Skills كفاية تدّي `rest_api` level 1؟ حاليًا `postman` alias لـ `rest_api` و`list_only = 0` (سؤال Amina) → ✅ **Aya (2026-12-25): `postman` يفضل alias لـ `rest_api`، ومش `list_only`.** Postman أداة بيتمارس بيها جزء من المهارة، زي matplotlib لـ data_viz وgrafana لـ monitoring_logging. وذكرها في Skills بيدّي level 1، وده الوزن الصح لدليل ضعيف. و`list_only` للكلمات الغامضة، وPostman مش غامضة. **هيتراجع لو:** (1) الـ held-out أظهر حالات Postman فيها مكتوبة من غير ما صاحب الـ CV استخدم REST فعلًا، أو (2) اتعملت قاعدة labeling إن "أداة لوحدها = مش مهارة"، وساعتها تتطبق على كل الأدوات مع بعض. ولو حصل شيل، يبقى في دفعة الـ aliases الجاية، عشان migration 0009 اتعملت على v4 |
| N10 ✅ | Merna | نص الـ feedback بتاع معيار الـ GitHub لسه "Add a link to your GitHub profile so reviewers can see your code." يتغيّر لـ GitLab وBitbucket كمان بعد D27؟ ماغيرتهوش لأنه نص للطالب → ✅ اتغيّر (Merna، 2026-12-24): النص EN/AR في `output_schema.md`. اسم المعيار `github_link` والـ code `GITHUB_LINK_MISSING` زي ما هما |
| M11 ✅ | Merna | موافقة على قاعدتين جداد في الـ Spelling من E4 (F-08 وF-09): (1) العنوان الـ capital اللي فيه غلطة صغيرة بيتقرا كعنوان، والغلطة بتتحسب. (2) أول كلمة في الـ bullet بتتفحص حتى لو capital، إلا لو نفس الكلمة مكتوبة capital في مكان تاني. على الـ 31 CV synthetic والـ 18 الحقيقيين: صفر أخطاء غلط اتضافت → ✅ اتوافق مع شرط "Benha University" (D30) |
| M12 ✅ | Merna | **(اتحدّث بعد E5)** الثوابت النهائية: `OCR_MIN_CONFIDENCE` يبقى **80 بدل 85**، لأنه بيمسك أخطاء حقيقية أكتر (17 بدل 15) من غير ولا غلطة غلط زيادة على 13 ملف OCR حقيقي. و`OCR_LOW_QUALITY_MAX_UNCERTAIN_SHARE = 0.30` و`OCR_BLANK_PAGE_MAX_WORDS = 5` يتعتمدوا. الأدلة في `ocr_eval.md` §4 و§5. الكود لسه على 85 لحد موافقتك → ✅ 80 و0.30 و5 نهائيين للـ release ده (D30) |
| M13 ✅ | Merna | موافقة على `OCR_LOW_QUALITY_MIN_WORDS = 30` (F-14): لو الـ OCR طلّع أقل من 30 كلمة، يبقى ضيّع معظم الـ CV، فيتعلّم low quality. صورة ضلمة قرا منها 14 كلمة بس (العناوين) كانت بتاخد score 26. وأقل CV حقيقي مقروء كان فيه 42 كلمة → ✅ اتوافق (D30) |
