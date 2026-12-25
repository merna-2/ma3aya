# Decision log — CV Analyzer

كل قرار هنا مكتوب: مين اتخذه، وإمتى، والكود اللي بيطبّقه فين.

## ✅ اتقرر

| ID | القرار | مين / إمتى | فين في الكود |
|---|---|---|---|
| D1 (Q2) | **Skill level من الـ CV:** المهارة اللي اتذكرت بس (في Skills أو Summary أو Certifications أو غيرهم) تاخد 1، واللي اتستخدمت في Projects أو Experience أو Publications تاخد 2، والـ CV **مابيدّيش 3 أبدًا**. و`found_in` بيرجع مع كل مهارة، عشان القاعدة تتغير بعدين لو احتجنا | Merna · 2026-12-15 (مطابق للـ readiness spec §1.5) | `analyzer.py`: `APPLIED_SECTIONS` |
| D2 (M2) | **`cv_score`:** int من 0 لـ 100، بييجي من آخر analysis **نجح**، ومفيش score جزئي. ولو الـ score ماتحسبش: **اتعدّل بـ D18** (`DONE` + `partial`) | Merna · 2026-12-15 | `analyzer.py`: `CVAnalysis.status` · `scoring.py`: `CVScoreError` |
| D3 (P1) | ⛔ **اتلغى بـ D22 (2026-12-22).** كان: **PDF وDOCX بس** زي الـ spec §4.1. الصور بترجع رسالة تقول للطالب يصدّر الـ CV كـ PDF. **الـ OCR مقفول في الـ build ده** (متأجل في الـ Implementation Plan)، والـ PDF المتصوّر scan بيرجع رسالة تطلب PDF نصي | Merna · 2026-12-15 · ⚖️ مستني تأكيد المشرف (SUP-5) | `config.py`: `enable_ocr = False` · `errors.py`: `MESSAGE_IMAGE_FILE` و`MESSAGE_SCANNED_PDF` |
| D4 (P2) | ⛔ **اتلغى بـ D20 وD21 (2026-12-22).** كان: لو الـ OCR اتفعّل بعدين، معيار الـ Spelling على نص طالع من OCR **مش قابل للحساب**، يعني مفيش score والـ analysis بيبقى `failed`. السبب إن ده أعدل من إن الطالب يتعاقب على أخطاء الـ OCR | Merna · 2026-12-15 · سؤال مفتوح للترم الجاي | `scoring.py`: `OCR_SPELLING_POLICY = "unavailable"` |
| D5 (A1) | الـ Taxonomy المستخدمة هي `taxonomy_updated.zip` بتاع Aya، ومتطابقة مع الـ backend | اتأكد · 2026-12-15 | `data/taxonomy/SOURCE.md` |
| D6 (A3) | `problem solving` اتشالت من aliases الـ `dsa` | Aya · 2026-12-16 | `data/taxonomy/skill_aliases.csv` (v2) |
| D7 (A4) | الكلمات العادية والاختصارات القصيرة **بتتحسب جوه قايمة مهارات بس**، مش جوه جملة. Aya وافقت وضافت `hig` و`rag` على القايمة، والباقي اللي ذكرته كان موجود أصلًا | Aya · 2026-12-16 | `normalizer.py`: `AMBIGUOUS_TERMS`. ولو اتضاف عمود `list_only` في الـ CSV، هو اللي بيبقى المرجع |
| D8 (A5) | aliases جديدة: Entity Framework وEF Core → `orm` · bash scripts → `scripting_automation` · Computer Networks → `networking_basics` · Postman → `rest_api` · LangChain وRAG وvector databases → `nlp_basics`، وغيرهم (v2 فيها 387 alias). `firebase` لوحدها **مش** بتتربط بحاجة | Aya · 2026-12-16 | `data/taxonomy/skill_aliases.csv` (v2) |
| D9 (A5) | **قاعدة state management:** لو الـ CV فيه `flutter_dart` أو `react_native` أو `android_kotlin`، ومفيهوش `react` ولا `javascript`، الكلمة العامة "state management" بتتحسب `mobile_state_nav`. "Redux" وأمثالها بتفضل Frontend | Aya · 2026-12-16 | `analyzer.py`: `_apply_mobile_state_rule` |
| D10 (A6) | Java وC++ وC# وAngular وASP.NET Core وGraphQL وFigma **مش هتتضاف** للـ Taxonomy (كل واحدة محتاجة requirements وأسئلة). بتفضل في `unmatched_terms` وبتتعرض كـ "مهارات مش متقيّمة" | Aya · 2026-12-16 · ⚠️ النص محتاج موافقة Merna (N7) | `unmatched_terms` |
| D11 | **النصوص:** الـ backend بيرجّع `code` + `params`، والواجهة بتعرض النص المعتمد. الـ `message` الإنجليزي fallback بس، وأي نص للطالب بيعدّي على Merna | Nada · 2026-12-16 (D-20) | `scoring.py`: `feedback[].code/params` · `errors.py` |
| D12 | **الحالات** متطابقة مع SEQ 2 / B-06: `DONE` / `FAILED`، و`step` من 4 خطوات، و`evaluation` = `complete` أو `partial`. وكل معيار بيرجع لوحده ومعاه `status` و`reason` | Nada · 2026-12-16 (الـ design المعتمد) | `analyzer.py`: `STEPS` و`on_step` · `scoring.py`: `CriterionResult.status/reason` |
| D13 (S4) | **`cv_level` منفصل:** بيتخزن مع بيانات الـ CV analysis (`cv_skills.cv_level`)، ومابيلمسش `student_skills.assessment_level`. الـ Readiness بيقراه من **نفس** الـ analysis اللي طالع منه الـ `cv_score` (آخر `DONE` فيه overall score، D18) | Mayada · 2026-12-16 | `app/models.py`: `CvSkill` · `app/readiness.py`: `latest_cv_skills` · `app/readiness_inputs.py`: `cv_skills_from_rows` |
| D14 (S3) | الـ migration بتاعة الـ CV هي `0007_cv_analyzer`، و`down_revision = "0006_skill_aliases"` | Mayada · 2026-12-16 | `migrations/versions/0007_cv_analyzer.py` |
| D15 (S1) | حد الحجم **5 MB** اتأكد، ومعاه partial evaluation والـ timeout والخصوصية | Mayada · 2026-12-16 | `config.py`: `max_file_bytes` |
| D16 (S9) | الشغل على branch `feature/cv-analyzer` من `integration/readiness`، والـ PR موجّه لـ `integration/readiness` مش `main` | Mayada · 2026-12-18 | GitHub |
| D17 (S10) | **الـ background jobs:** FastAPI `BackgroundTasks` جوه الـ API process، **مؤقتًا في المرحلة دي** لحد ما الفريق يتفق على نظام الـ jobs النهائي | Mayada · 2026-12-18 | `app/cv.py`: `run_analysis` |
| D18 (N1) | **لو مفيش overall score:** الـ analysis بيخلص `DONE` بـ `evaluation = partial` (RC3-a وCD-06)، مش `FAILED`، ومن غير `overall_score`. الـ Readiness بيتخطاه وبياخد الـ `cv_score` و`cv_source` ومهارات الـ CV كلهم من آخر analysis فيه overall score (readiness spec D-C12، C23) | Merna · 2026-12-16 | `analyzer.py`: `PARTIAL_POLICY = "partial"` · `app/readiness.py`: `build_input` و`cv_skills_of` |
| D19 | **Taxonomy v3 في الـ CV Analyzer:** النسخة اللي جوه `cv_analyzer/data/taxonomy` بقت `taxonomy_updated_2` بتاعة Aya (نفس الـ DB بعد migration 0006)، و`skill_ignore_phrases.csv` بيتطبّق في الـ matching في الـ free text وفي الـ skill lists. قبل كده الـ CV كان شغال بـ aliases v2 فيها `charts` و`provider` | Aya · 2026-12-16 (الملفات) · Nayera وافقت 2026-12-21 | `taxonomy.py`: `ignore_phrases` · `normalizer.py`: `_ignore` |
| D20 (SUP-5) | **Spelling على نص OCR:** الكلمة اللي الـ OCR قراها بـ confidence أقل من **`OCR_MIN_CONFIDENCE = 85`** (ومااتقرتش بثقة أعلى في مكان تاني) مابتتحسبش غلطة. باقي الكلمات بتتفحص عادي، و**مفيش rescale** للمعايير التانية. الـ 85 **مؤقت لحد تقييم الأسبوع 4** (`ocr_eval.md`). بيحل محل D4 | Nayera اقترحت · Merna وافقت 2026-12-22 (بدل اقتراح الـ rescale) | `config.py`: `OCR_MIN_CONFIDENCE` · `extraction.py`: `_ocr_quality` · `scoring.py`: `misspelled_words(skip=…)` |
| D21 (SUP-5) | **OCR low quality (UC-51):** لو **أكتر من 30%** من كلمات الـ OCR ثقتها أقل من 85 (`OCR_LOW_QUALITY_MAX_UNCERTAIN_SHARE = 0.30`)، الـ Spelling بيبقى `not_evaluated` بسبب `ocr_low_quality`، والـ analysis بيخلص `DONE` + `partial` من غير overall score (D18). `cv_score_error.reason = "ocr_low_quality"` بيبقى في الـ top level، عشان الواجهة تقول "ارفع نسخة أوضح" بدل "ارفع الـ CV". الحد اتقاس على 3 CVs و9 نسخ وحشة منهم، ومؤقت لحد الأسبوع 4 | Merna · 2026-12-22 | `config.py` · `scoring.py`: `REASON_OCR_LOW_QUALITY` و`CVScoreError.to_dict` · `extraction.py`: `WARN_OCR_LOW_QUALITY` |
| D22 (SUP-5) | **الـ OCR شغال، وصور PNG/JPG مقبولة:** المشرفة طلبت الـ OCR الترم ده (2026-12-21)، وMerna وافقت على قبول الصور (الـ CV الوحيد لطالب CS في العينة كان صورة). نفس حد الـ 5 MB. الصور بتتقرا بالـ OCR بعد ما تتعدل حسب EXIF. أنواع الصور التانية (HEIC وWEBP…) بترجع `UNSUPPORTED_FILE_TYPE` + `reason: image_file`. وTesseract **English بس** (`tesseract-ocr-eng`). ⚠️ ده **بيعدّل master spec §4.1** ("PDF/DOCX")، ولازم Merna تحدّث نسختها من الـ spec | المشرفة (SUP-5) + Merna · 2026-12-22 | `config.py`: `enable_ocr = True`، و`SUPPORTED_EXTENSIONS` · `extraction.py`: `_extract_image` · `Dockerfile` |
| D23 (N9) | **نصوص معتمدة:** `ocr_low_quality`: "We couldn't read this file clearly enough to score it. Please upload a clearer copy of your CV — a text-based PDF works best."، والأنواع المش مدعومة: "This file type isn't supported. Please upload your CV as a PDF, DOCX, PNG or JPG." والعربي في `output_schema.md` | Merna · 2026-12-22 | `scoring.py`: `_ERROR_MESSAGES` · `errors.py`: `MESSAGES` و`MESSAGE_IMAGE_FILE` |
| D24 (A7) | **`list_only` من الداتا:** Aya ضافت عمود `list_only` في `skill_aliases.csv` (taxonomy v4، فيه 40 alias قيمتها 1)، وبقى **هو المرجع**. أما `AMBIGUOUS_TERMS` في الكود، فبيتستخدم بس لو العمود مش موجود. التطبيق في الـ **CV Analyzer بس**. Aya نبّهت إن الـ job postings مفيهاش قسم Skills، فأي matcher للإعلانات مايستخدمش العمود ده كده. الفرق بين قايمتها وقايمة الكود اتبعتلها تراجعه (A8). التقييم ماتغيرش (precision 1.00، recall 0.98)، ومفيش مهارات غلط في الـ 10 CVs الحقيقية | Aya · 2026-12-22 | `taxonomy.py`: `Taxonomy.list_only` · `normalizer.py` · `data/taxonomy/SOURCE.md` |
| D25 (UI) | **الواجهة (Nada، DL-056 وDL-057 في الـ Owner Decision Log):** سطر الـ helper في رفع الـ CV (B-05 / CD-08) بقى "PDF, DOCX, PNG or JPG · English · max 5 MB"، وإنجليزي بس دلوقتي. في CD-06، لما `reason = ocr_low_quality` بتظهر الرسالة المعتمدة (D23) وزرار "Upload a clearer CV"، والـ Spelling بيظهر "Not evaluated"، فمش محتاجين صياغة قصيرة للـ reason ده. والـ `extraction.ocr_quality` **مابيتعرضش** كعلامة لوحده | Nada + Merna · 2026-12-22 | مفيش تغيير في الكود، والـ contract زي ما هو · `output_schema.md` |
| D26 (A8/A9) | **Taxonomy 2026-12-23:** 54 alias `list_only` (+13 من مراجعة A8)، و9 aliases جديدة من تقييم الأسبوع 4، و`shell scripting` بقت لـ `scripting_automation`، و`command line` بقت `list_only`. Aya **مش هتشيل** `statistics` و`navigation` و`monitoring` و`node` و`express` و`ts` من `list_only`، لأنهم كلمات عادية برة المجال، وبدل كده هتضيف aliases من كلمتين للجمل اللي فاتت (A10). وماضافتش `python scripts` لوحدها لأنها عامة جدًا | Aya · 2026-12-23 | `data/taxonomy/` · `SOURCE.md` |
| D27 (R1) | **معيار الـ GitHub بقى "public code profile":** لينك profile أو repo على GitHub أو GitLab أو Bitbucket بياخد الـ 20. اسم المعيار في الـ contract فضل `github_link`. صفحات المواقع العامة (`gitlab.com/explore`، `bitbucket.org/product`…) مش بتتحسب. ⚠️ Merna هتحدّث master spec §4.1 | Merna · 2026-12-23 | `scoring.py`: `_CODE_PROFILE` و`_CODE_HOST_RESERVED` |
| D28 (R2–R4) | **الـ rubric اتعتمد:** Quantified: سطر = 10، سطرين = 20، 3 أو أكتر = 30 (R2). الـ Spelling بـ `pyspellchecker==0.9.1` (MIT، offline) (R3). الـ Summary section إجباري (R4). كلهم كانوا متطبقين، فمفيش تغيير في الكود | Merna · 2026-12-23 | `scoring.py` · `requirements.txt` |
| D29 (N2–N7) | **النصوص والحالات:** من غير `queued`، والـ job يبدأ `PROCESSING` + `file_received` (N4، وده المتطبق). Merna بتكتب العربي وبتعتمده، وNada بتراجع شكله، بقواعد D-C16: فصحى وصيغة محايدة (N6). نص الـ Spelling (N3) ونص المهارات المش متقيّمة (N7) وأسباب رفض الملف (N2) في `output_schema.md`. الـ fallback بتاع الـ Spelling في الكود بقى نص N3 | Merna · 2026-12-23 | `scoring.py`: `_FEEDBACK` · `output_schema.md` |
| D30 (M11–M13) | **ثوابت الـ OCR النهائية للـ release ده، وتتراجع على عينة أكبر الترم الجاي:** `OCR_MIN_CONFIDENCE = 80`، وده بيلغي الـ 85 (D20)، لأنه بيمسك 17 غلطة حقيقية بدل 15 من غير ولا غلطة غلط زيادة. `OCR_LOW_QUALITY_MAX_UNCERTAIN_SHARE = 0.30` و`OCR_BLANK_PAGE_MAX_WORDS = 5` و`OCR_LOW_QUALITY_MIN_WORDS = 30`. وقاعدتين الـ Spelling (F-08 وF-09) اتوافق عليهم، بشرط إن أول كلمة في الـ bullet ماتتفحصش لو الكلمة اللي بعدها capital ("Benha University") | Merna · 2026-12-24 | `config.py` · `scoring.py`: `misspelled_words` |
| D31 (A10) | **Taxonomy 2026-12-24 (aliases v4):** 441 alias، 54 منهم `list_only`، و+45 alias من كلمتين. Aya ماعملتش alias لـ "in Node" و"and TS"، لأن الغموض في الكلمة نفسها، وأي alias هيطلّع مهارات غلط. وسابت درجة "B.Sc. Statistics and Computer Science" قرار للـ analyzer. **القرار:** اسم الدرجة في Education مش دليل على المهارة، فمش بيتحسب، والكود ماتغيرش | Aya · Nayera · 2026-12-24 | `data/taxonomy/` · `SOURCE.md` |
| D32 (A11) | **Taxonomy 2026-12-25 (aliases v5):** 451 alias، و54 منهم `list_only`. اتضافوا 10 aliases من جمل الـ held-out ومن الإعلانات. وقبل التثبيت اتجربوا على 41 ملف حقيقي، وماطلّعوش ولا مهارة غلط ولا غيّروا level، فـ linear regression وdecision tree مش `list_only`. وماضافتش `compared models`. **وبعد الدفعة دي، CV-11 وCV-19 مش held-out**، والرقم الرسمي ليهم فضل أول تشغيل (§10) | Aya · 2026-12-25 | `data/taxonomy/` · `SOURCE.md` |

## ⚠️ تعارض مستني Merna

| ID | الموضوع | الوضع في الكود |
|---|---|---|
| N1 ✅ | اتحسم: D18 | — |

## 🛠️ إصلاحات (مش قرارات، بتصلّح الكود عشان يطابق القاعدة المكتوبة)

| ID | الإصلاح | إمتى | فين |
|---|---|---|---|
| F-01 | Quantified: ordinal مش ترتيب ("10th Annual Conference") كان بيتحسب. دلوقتي بيتحسب بس جنب كلمة ترتيب | v0.6 · 2026-12-16 | `scoring.py`: `_ORDINAL` و`_is_rank` |
| F-02 | Spelling: اسم مكتوب small ومكتوب capital في مكان تاني في نفس الـ CV كان بيتحسب غلطة | v0.6 · 2026-12-16 | `scoring.py`: `misspelled_words` (`names`) |
| F-03 | test الـ scanned PDF كان بيقع على Windows بسبب مسار font | v0.6 · 2026-12-16 | `tests/conftest.py`: `_font` |
| F-04 | `GitHub: github.com/x` في الـ header كان بيطلّع `git`. الكلمة اللي قبل link على طول بقت اسم للـ link مش مهارة (`eval_week4.md`) | eval week 4 · 2026-12-23 | `analyzer.py`: `_LINK_LABEL` |
| F-05 | "screenshots" كانت بتتحسب غلطة إملائية | eval week 4 · 2026-12-23 | `data/tech_vocabulary.txt` |
| F-06 | صفحة template فاضية في PDF نصي كانت بتخلي الـ CV كله `ocr_low_quality`. الصفحة اللي الـ OCR يلاقي فيها أقل من 5 كلمات بتعتبر فاضية. ثابت مؤقت `OCR_BLANK_PAGE_MAX_WORDS = 5`، ✅ Merna وافقت (M10، 2026-12-23) | eval week 4 · 2026-12-23 | `config.py` · `extraction.py`: `_extract_pdf` |
| F-07 | الـ OCR ماكانش بيقرا العناوين الملوّنة، ولا النص الأبيض على خلفية ملوّنة، في صور الـ templates. الصورة بتتحوّل grayscale قبل Tesseract (`ocr_eval.md` §4) | E4 · 2026-12-24 | `extraction.py`: `_ocr_image` |
| F-08 | ✅ **Merna وافقت (M11، D30):** العنوان المكتوب capital واللي فيه غلطة صغيرة ("EDUCTION") بيتقرا كعنوان، والغلطة بتتحسب في الـ Spelling | E4 · 2026-12-24 | `sections.py`: `fuzzy_heading` · `scoring.py`: `misspelled_words` |
| F-09 | ✅ **Merna وافقت (M11، D30):** أول كلمة في الـ bullet بتتفحص حتى لو capital، إلا لو نفس الكلمة مكتوبة capital في مكان تاني في الـ CV، أو الكلمة اللي بعدها capital ("Benha University") | E4 · 2026-12-24 | `scoring.py`: `misspelled_words` |
| F-10 | الكلمات اللي فيها حروف accented ("Française") كانت بتتقسم أجزاء وتطلع أخطاء | E4 · 2026-12-24 | `scoring.py`: `_NON_ENGLISH_WORD` |
| F-11 | باقي link اتكسر على سطرين كان بيتحسب غلطة إملائية | E4 · 2026-12-24 | `scoring.py`: `misspelled_words` |
| F-12 | Summary من غير عنوان في الـ header مكانش بيتفحص. سطر الـ header اللي فيه 8 كلمات أو أكتر، ومفيهوش أرقام ولا "\|" ولا "@"، بيتفحص (`ocr_eval.md` §5) | E5 · 2026-12-24 | `scoring.py`: `HEADER_PROSE_MIN_WORDS` |
| F-13 | كلمة اتقسمت بـ "-" في آخر السطر بتتجمع قبل الفحص، والـ compound ("decision-making") مش غلطة | E5 · 2026-12-24 | `scoring.py`: `misspelled_words` |
| F-14 | ✅ **Merna وافقت (M13، D30):** الـ CV اللي اتقرا بـ OCR وطلع منه أقل من 30 كلمة يعتبر low quality (`OCR_LOW_QUALITY_MIN_WORDS = 30`) | E5 · 2026-12-24 | `config.py` · `extraction.py`: `_ocr_quality` |

## ⏸️ متأجل

| ID | الموضوع | ليه |
|---|---|---|
| Q7 | استخراج عدد المشاريع والـ internship عشان الـ Random Forest | مستني قرار المشرف على الـ ML (SUP-2). Merna هترجع لو اتوافق عليه |

## ⚖️ مستني المشرف (من ملف Merna)

| ID | الموضوع | الأثر على الـ CV Analyzer |
|---|---|---|
| SUP-5 ✅ | هل الـ OCR مطلوب في الإصدار ده؟ | **أيوه (المشرفة، 2026-12-21).** اتنفّذ في D20 وD21 وD22. الـ Dockerfile فيه `tesseract-ocr`، وMayada وNour أكدوا إن الـ image بتتبني والـ tests بتعدّي جوه Docker (2026-12-24) |
