# تقييم الأسبوع 4 — CV Analyzer

> ⚠️ **العينة synthetic:** كل الـ CVs دي اتعملت للتقييم، والبيانات كلها وهمية (`@example.com`، `+20 100 000 00xx`).
> الأرقام دي بتقيس الـ analyzer على CVs مكتوبة بعناية، ومش بتقول قد إيه هيشتغل كويس على CVs الطلبة الحقيقية.
> مفيش CV حقيقي اترفع على GitHub.

- **التشغيل:** `python scripts/evaluate_week4.py --details` (ومعاه `--json out.json` لو عايز نتيجة للمقارنة).
- **الملفات:** `tests/cv_analyzer/fixtures/eval_week4/`
  - `set_a/`: 20 CV (8 PDF و12 DOCX) و`answer_key.json`.
  - `set_b/`: 11 CV (4 PDF و7 DOCX) و`answer_key.json`. الـ key فيه 20 CV، بس الملفات من CV-11 لـ CV-19 ماوصلتش، فالسكريبت بيتخطاهم ويقول ده.
- **النسخة:** `cv-0.3` و`cv-score-0.3-draft`، وtaxonomy v4.

## 1. النتيجة

**الخام** هو المقارنة بالـ key الأصلي. و**الحالي** هو المقارنة بالـ key بعد تصحيح أخطاءه الواضحة (القسم 3)، وبعد إصلاحات الـ analyzer (القسم 2).
الـ key الأصلي محفوظ في `answer_key.original.json` جنب كل set.

| المقياس | Set A خام | Set A حالي | Set B خام | Set B حالي |
|---|---|---|---|---|
| النتيجة (analyzed أو `CV_NOT_ENGLISH`) | 20/20 | 20/20 | 11/11 | 11/11 |
| Skill precision | 1.000 | 1.000 | 0.949 | 0.987 |
| Skill recall | 0.936 | 0.936 | 0.987 | 0.987 |
| Level accuracy | 0.973 | 0.973 | 0.851 | 0.932 |
| Expected unmatched recall | 0.783 | 0.947 | 0.455 | 1.000 |
| Planted typos | 9/9 | 9/9 | — | — |
| False typos | 1 | 0 | 0 | 0 |
| `quantified_lines` بالظبط | 18/19 | 19/19 | 7/10 | 10/10 |
| GitHub link | 19/19 | 19/19 | 10/10 | 10/10 |
| Sections | مفيش حاجة فاتت | — | مفيش حاجة فاتت | — |

**الخلاصة:**
- الـ precision عالية.
- كل الـ skills اللي فاتت سببها taxonomy ناقصها aliases، أو كلمات `list_only` اتكتبت جوه جملة. ده مش محتاج تغيير في الكود، ومحتاج Aya (القسم 4).
- الـ key نفسه فيه أخطاء كتير، خصوصًا في set B.

## 2. اللي اتصلّح في الـ analyzer (قواعد عامة، وكل واحدة ليها test)

| ID | المشكلة | الإصلاح | الأثر |
|---|---|---|---|
| F-04 | `GitHub: github.com/x` في الـ header كان بيطلّع مهارة `git`، لأن الـ URL كان بيتشال وكلمة "GitHub" بتفضل | الكلمة اللي قبل link على طول (GitHub وGitLab وLinkedIn وKaggle وPortfolio وWebsite) بقت اسم للـ link، ومش مهارة. وكلمة "GitHub" في جملة أو في قايمة Skills لسه بتتحسب | 3 FP راحوا في set B (CV-04 وCV-05 وCV-09) |
| F-05 | "screenshots" كانت بتتحسب غلطة إملائية | اتضافت `screenshot` و`screenshots` لـ `tech_vocabulary.txt` | false typo راح في set A (CV-01) |
| F-06 | **CV نصي معمول من template صفحته الأخيرة أشكال بس** (set B CV-08). الـ OCR على الصفحة دي لقى كلمة واحدة "noise" بثقة 35، فالـ uncertain share بقى 100%، والـ CV كله بقى `ocr_low_quality` وخسر الـ score | الصفحة اللي الـ OCR يلاقي فيها **أقل من 5 كلمات** (`OCR_BLANK_PAGE_MAX_WORDS`) تعتبر فاضية، والـ OCR بتاعها بيتشال. الصفحة لسه بتتسجل في `ocr_pages` | الـ CV بقى بياخد score (50) بدل ما يبقى من غير score. ✅ ثابت مؤقت، Merna وافقت (M10) |

**الـ tests:**
- قبل الإصلاحات: 372.
- بعدها: 380 passed (Tesseract 5.3.4 local).
- `evaluate_skills.py` على الـ 8 CVs القديمة ماتغيرش: precision 1.000 وrecall 0.979.

## 3. أخطاء في الـ answer key (الـ analyzer صح) — ✅ اتصلحت في `answer_key.json`

كل التصحيحات دي اتعملت في `answer_key.json`، والأصل محفوظ في `answer_key.original.json`.
اللي تحت عنوان "مختلف عليه" بس ماتغيرش.

### الـ `expected_unmatched` فيه كلمات هي أصلًا aliases في الـ taxonomy

| الكلمة | بتتحسب كـ | الـ CVs |
|---|---|---|
| Postman | `rest_api` | A: 01 و02 · B: 02 و04 |
| PyTorch وTensorFlow | `deep_learning` | A: 09 و11 |
| PostgreSQL | `sql` | B: 01 و04 |
| SQLAlchemy | `orm` | B: 04 |
| Docker Compose | `docker` | B: 02 |

### Level 2 من غير ما اسم المهارة يتذكر في Projects أو Experience

القاعدة D1 هي: level 2 لما المهارة **نفسها** تتذكر في Projects أو Experience. الـ key استنتجها في الحالات دي:

| الـ CV | الـ level المتوقع في الـ key | السبب |
|---|---|---|
| B-02 | `javascript` = 2 | من "Node.js" |
| B-07 | `javascript` و`typescript` = 2 | المشروع فيه "React.js" بس |
| B-08 | `react` = 2 | المشروع "HTML, CSS, and JavaScript" |
| B-09 | `python` = 2 | المشروع فيه "Pandas"، و"Python" جاية في اسم course |
| B-10 | `python` = 2 | Python في قايمة Skills بس |

### `quantified_lines`

| الـ CV | الـ key | الـ analyzer | السبب |
|---|---|---|---|
| B-04 | 4 | 3 | الـ CV فيه 3 سطور بس فيها أرقام |
| B-06 | 3 | 2 | الـ CV فيه سطرين بس |
| B-09 | 2 | 3 | "Identified 3 high-performing product categories" فيها رقم |
| A-01 | 7 | 8 | الـ 8 سطور كلهم فيهم أرقام، ومش واضح الـ key شال أنهي سطر |

### Level من عنوان الوظيفة (مختلف عليه)

- **A-14:** `mobile_fundamentals` جه من "App Development Intern" في Experience.
- **A-09:** `ml_fundamentals` جه من Experience.

الـ analyzer بيعتبر عنوان الوظيفة استخدام (level 2)، والـ key بيقول 1. مااتغيرش حاجة، لأن ده قرار في D1 مش bug.

## 4. اللي فات الـ analyzer، ومحتاج Aya (taxonomy)

| الجملة في الـ CV | المهارة المتوقعة | الاقتراح |
|---|---|---|
| "responsive layouts" (A-05، B-06)، "responsive styling" (B-08)، "made every page responsive" (A-06) | `responsive_design` | aliases: `responsive layout(s)` و`responsive styling` |
| "offline support using a local SQL database" (A-13) | `local_storage_offline` | `offline support` |
| "Python scripts for automation" (A-17، A-19) | `scripting_automation` | `python scripts` و`automation scripts` |
| "shell scripting tasks for automation" (A-16) | `scripting_automation` | `shell scripting` حاليًا alias لـ `linux_cli` بس. محتاجين قرار: يبقى للاتنين؟ |
| "frontend tests" (B-07) | `frontend_testing` | `frontend tests` |
| "Cleaned and preprocessed a dataset" (B-09) | `data_cleaning` | `data preprocessing` موجودة؛ ممكن `preprocessed`/`cleaned data` |
| "Evaluated models using accuracy, precision…" (B-09) | `ml_fundamentals` | `model evaluation` موجودة؛ ممكن `evaluated models` |
| "Statistics and Probability for Data Work" (A-09) | `statistics` | `probability and statistics` موجودة، بس الترتيب العكسي لأ |
| "Designed PostgreSQL tables" (B-01) | `db_design` | صعب كـ alias. نسيبه |

**تمن `list_only` (D24):** الكلمات دي جت جوه جمل، فمااتحسبتش. والـ key كان متوقعها:
- `statistics`: A-09 وA-10
- `navigation`: A-14
- `monitoring`: A-17
- `node` و`express`: A-02، الـ level نزل لـ 1
- `ts`: A-05، الـ level نزل لـ 1

ده التمن المقصود عشان نتجنب FP. ولو Aya عايزة تراجع واحدة منهم، دي الأمثلة.

## 5. FP واحد فاضل

**B-01:** "Created a command-line task tracker using Python" بتطلّع `linux_cli`، لأن "command-line" = "command line".
- عمل برنامج CLI مش زي مهارة Linux CLI، بس الفرق ده محتاج فهم للمعنى.
- هنسيبه limitation، ومحتاج رأي Aya: هل `command line` يبقى `list_only`؟

## 6. `unmatched_terms` من الجمل

**A-07:** "Jira" جاية في جملة في Experience، والـ key متوقعها في `unmatched`. الـ analyzer بيطلّع الكلمات اللي مش في الـ taxonomy **من قوايم الـ Skills بس**، لأن الجمل فيها كلمات كتير مش مهارات، وده بالقصد.

## 7. الثوابت المؤقتة

- **`OCR_MIN_CONFIDENCE = 85` و`OCR_LOW_QUALITY_MAX_UNCERTAIN_SHARE = 0.30`:** العينة دي مافيهاش CVs متصورة أو scanned، غير صفحة الـ template في B-08. يعني مفيش دليل جديد، **ومش بقترح تغيير**. والتأكيد محتاج صور CVs حقيقية (E4 لسه مفتوح).
- **`OCR_BLANK_PAGE_MAX_WORDS = 5`:** جديد (F-06)، ✅ Merna وافقت عليه كثابت مؤقت (M10).

## 8. بعد taxonomy 2026-12-23 (رد Aya على A8 وA9)

| المقياس | Set A قبل | Set A بعد | Set B قبل | Set B بعد |
|---|---|---|---|---|
| Skill precision | 1.000 | 1.000 | 0.987 | **1.000** |
| Skill recall | 0.936 | **0.968** | 0.987 | 0.987 |
| Level accuracy | 0.973 | **0.980** | 0.932 | **0.959** |

**اللي اتحسّن:**
- 5 مهارات بقت بتتمسك في set A، من aliases `responsive layouts` و`offline support` و`scripts for automation`، ومن نقل `shell scripting`.
- الـ FP بتاع "command-line task tracker" راح، لأن `command line` بقت `list_only`.

**اللي اتأثر بتعليمات `list_only` الجديدة:**
- A-14 "Saved entries in local storage" بقت مابتتمسكش، لأن `local storage` بقت `list_only`.
- B-09 "Created visualizations": الـ level نزل لـ 1، لأن `visualization` بقت `list_only`.

**الجمل اللي لسه فايتة (A10، لـ Aya عشان aliases من كلمتين):**

| الـ CV | الجملة | المهارة المتوقعة | اللي فات |
|---|---|---|---|
| A-02 | "Wrote RESTful services in Node for a parcel tracking screen." · "Built an Express API with MongoDB…" | `nodejs_express` | level 2 |
| A-05 | "…using ReactJS and TS" | `typescript` | level 2 |
| A-06 | "Made every page responsive on phones and tablets." | `responsive_design` | المهارة |
| A-09 | "…explained seasonal patterns using statistics." | `statistics` | level 2 |
| A-10 | "B.Sc. Statistics and Computer Science" (Education) | `statistics` | المهارة |
| A-14 | "Saved entries in local storage so the app works offline." | `local_storage_offline` | المهارة |
| A-14 | "Organized screen navigation with a tab layout." | `mobile_state_nav` | المهارة |
| A-17 | "Collected logs from 12 servers into one place for monitoring." | `monitoring_logging` | المهارة |
| B-01 | "Designed PostgreSQL tables…" | `db_design` | المهارة |
| B-09 | "Cleaned and preprocessed a dataset…" | `data_cleaning` | level 2 |
| B-09 | "Created visualizations to analyze monthly sales trends." | `data_viz` | level 2 |
| B-09 | "Evaluated models using accuracy, precision, recall, and F1-score." | `ml_fundamentals` | level 2 |

## 9. بعد taxonomy 2026-12-24 (aliases v4، رد Aya على A10)

| المقياس | Set A قبل | Set A بعد | Set B قبل | Set B بعد |
|---|---|---|---|---|
| Skill precision | 1.000 | 1.000 | 1.000 | 1.000 |
| Skill recall | 0.968 | **0.994** | 0.987 | **1.000** |
| Level accuracy | 0.980 | **0.994** | 0.959 | **1.000** |

> ⚠️ **الأرقام دي متفائلة:** Aya ضافت الـ aliases من جمل في نفس الـ CVs دي، فالتحسّن مش بيقيس CVs جديدة. الرقم الحقيقي هيطلع من عينة جديدة محدش عدّل عليها.
> وعلى الـ CVs الحقيقية (E4 وE5 والقديمة)، الـ aliases الجديدة **ماطلّعتش ولا مهارة جديدة ولا غيّرت level**، يعني مفيش FP جديد.

**تصحيح في الـ key:**
- B-09: الـ key كان عاطي `ml_fundamentals` level 2، بس جملة "Evaluated models using accuracy, precision…" بتاعة `model_evaluation`، زي ما Aya قالت. التصنيف في §8 كان غلط مني.
- مفيش جملة في المشاريع بتذكر ML fundamentals بالاسم، فالـ level اتصحح لـ 1 (D1). الأصل محفوظ في `answer_key.original.json`.

**اللي لسه فاضل (قرار في الـ analyzer، مش alias):**
- **A-05 "ReactJS and TS":** الـ level بيطلع 1 بدل 2. "TS" لوحدها غامضة، فمش هنتعامل معاها جوه الجمل.
- **A-10 "B.Sc. Statistics and Computer Science":** اسم الدرجة مش دليل على المهارة (D31)، فده مقصود.

## 10. أول CVs محدش شافها (held-out): CV-11 وCV-19 (2026-12-25)

الملفين دول من set B. الـ answer key بتاعهم كان عندنا من الأول، بس الملفات نفسها ماوصلتش غير بعد ما كل التعديلات خلصت. يعني **ولا قاعدة ولا alias اتعمل وإحنا شايفينهم**. اتشغّلوا على `cv-0.5` وtaxonomy aliases v4 **من غير أي تعديل**.

- الملفات synthetic (`@example.com`، `+20 100 000 00xx`)، وموجودين في `tests/cv_analyzer/fixtures/eval_week4/heldout/`.
- التشغيل: `python scripts/evaluate_week4.py --set heldout --details`

> **الرقم الرسمي للـ held-out هو الخام (Merna، 2026-12-25): precision 0.947، recall 1.000، level accuracy 0.611.**
> الـ key اتصحح **بعد** ما شفنا نتيجة الـ analyzer، فالرقم المعدّل ممكن يبقى متحيّز حتى لو التصحيحات نفسها صح. الرقم بعد المراجعة مكتوب جنبه للتوضيح بس، والتصحيحات بتتراجع مراجعة عمياء (K2).

| المقياس | **الخام (الرسمي)** | بعد المراجعة (للتوضيح) |
|---|---|---|
| النتيجة صح | **2/2** | 2/2 |
| Skill precision | **0.947** | 1.000 |
| Skill recall | **1.000** | 1.000 |
| Level accuracy | **0.611** | 0.842 |
| GitHub · الأقسام · false typos | 2/2 · مفيش حاجة فاتت · 0 | — |
| `quantified_lines` بالظبط | 1/2 | 2/2 |

**التصحيحات المقترحة على الـ key** (الأصل في `heldout/answer_key.original.json`)، ومستنية مراجعة عمياء من Aya أو Amina (K2)، يعني من غير ما يشوفوا نتيجة الـ analyzer:
- **CV-19:** Postman اتحطت `unmatched`، وهي alias لـ `rest_api`. فاتضاف `rest_api` level 1، وراحت المهارة "الزيادة" الوحيدة.
- **CV-11:** Python وPandas/NumPy واخدين level 2، وولا واحدة فيهم اتذكرت في المشاريع، فالصح 1 (D1).
- **CV-19:** HTTP جاية من قسم Training بس، وده بيدّي level 1 (D1). و"Studied SQL injection" مفهوم أمان، مش استخدام لـ SQL، فالصح 1.
- **CV-11:** فيه 3 سطور بأرقام مش 2: "5,000 property records" و"18%" و"4 customer segments".

**الـ analyzer فوّت 3 levels**، لأن الجملة بتوصف الشغل من غير اسم المهارة:

| الجملة | المهارة | السبب |
|---|---|---|
| "Analyzed network traffic in a lab environment" · "Identified 5 common network protocols" | `networking_basics` | مفيش alias لـ network traffic ولا network protocols |
| "Compared Linear Regression, Decision Tree, and Random Forest models" | `ml_fundamentals` · `model_evaluation` | linear regression وdecision tree مش aliases. وrandom forest بتروح لـ `scikit_learn` |
| "Applied clustering techniques to customer purchase data" | `ml_fundamentals` | `clustering` متعلّمة `list_only`، فمابتتحسبش جوه جملة |

اتبعتوا لـ Aya (A11).

**المعنى:**
- على الرقم الرسمي: الـ analyzer **مافوّتش ولا مهارة** (recall 1.000)، وطلّع مهارة واحدة الـ key ماكانش متوقعها، `rest_api` من Postman (precision 0.947). ده بيأكد إن الـ recall العالي في §9 مش بس نتيجة إننا ضبطنا على العينة.
- **الضعف الحقيقي في الـ level:** لما الطالب يوصف شغله من غير ما يقول اسم المهارة، الـ level بيطلع 1 بدل 2. ده نفس اللي ظهر في الـ raw بتاع set B (0.851).
- ⚠️ دول **2 CVs بس**، فده مؤشر مش رقم نهائي. ولو Aya ضافت aliases من الجمل دي، الملفين مش هيفضلوا held-out. فالأرقام اللي في الجدول ده هي رقم "أول تشغيل"، ومتسجلة كده.

### نتيجة المراجعة العمياء (K2، Amina، 2026-12-25)

Amina قرت نص الـ CVين والـ taxonomy بس، ومن غير ما تشوف نتيجة الـ analyzer ولا التصحيحات.

| النقطة | التصحيح المقترح | رأي Amina | النتيجة |
|---|---|---|---|
| CV-11: Python | level 1 | level 1: في Skills بس | ✅ متفقين |
| CV-11: Pandas & NumPy | level 1 | level 1: مفيش pandas ولا numpy ولا alias ليهم في Projects | ✅ متفقين |
| CV-19: HTTP & Web Fundamentals | level 1 | level 1: Skills وTraining بس | ✅ متفقين |
| CV-19: SQL | level 1 | level 1: "SQL injection" alias لـ `web_security_basics`، والأطول يكسب | ✅ متفقين. والـ analyzer طلّع `sql` = 1 و`web_security_basics` = 2، فمفيش الـ bug اللي هي حذّرت منه |
| CV-19: Postman | `rest_api` level 1 | `rest_api` level 1: alias و`list_only = 0` | ✅ متفقين. وسؤالها للـ taxonomy (A12) اتحسم: Aya خلّت postman alias لـ `rest_api` |
| CV-11: سطور الأرقام | 3 | **3 لو "أي رقم"، و1 لو "رقم بيقيس نتيجة"** | ✅ اتحسم (R5): الـ rubric بقى "رقم بيقيس الشغل أو نتيجته"، فالصح 3 |

**الخلاصة:**
- **4 من 5 تصحيحات اتأكدت بمراجعة مستقلة.** يعني رقم المهارات بعد المراجعة (precision 1.000، recall 1.000، level 0.842) ليه أساس. بس **الرقم الرسمي فضل الخام** زي ما Merna قررت.
- **التصحيح الخامس اختلاف في الـ rubric مش في الـ CV:** الـ rubric (`cv_score_rubric.md` §2) بيقول "رقم بيقيس نتيجة"، بس أمثلته المعتمدة فيها أرقام بتوصف حجم الشغل، زي `12 endpoints` و`1,000+ downloads`. والـ analyzer ماشي على الأمثلة، فبيعد كل رقم مش تاريخ ولا GPA ولا جزء من اسم. والقرار لـ Merna (R5).

### بعد aliases v5 (2026-12-25): CV-11 وCV-19 مابقوش held-out

Aya ضافت aliases من جمل الملفين دول (D32)، فهما **مابقوش held-out**. الرقم الرسمي ليهم فضل **أول تشغيل** في الجدول اللي فوق (0.947 / 1.000 / 0.611). أما الرقم بعد v5 فمكتوب للتوضيح بس: precision 1.000، وrecall 1.000، وlevel 0.947 (على الـ key بعد المراجعة). `model_evaluation` في CV-11 لسه فايتة، وده مقصود.

ومفيش أي تغيير في set A (recall 0.994) ولا set B (1.000)، ولا مهارة غلط جديدة على أي ملف حقيقي. والرقم الأمين الجاي لازم ييجي من CVs جديدة.
