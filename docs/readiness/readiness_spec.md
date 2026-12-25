# Readiness Spec — v0.3.8 (Employability Engine)

**Owner:** Merna (ML / Readiness) · **Status:** Draft for team review — **not yet implementation-approved** (see §10 Blockers)
**Baseline:** `Ma3aya_Project_Specification.pdf` (approved master spec) — §4.4, §6, §11, §13
**Data source:** Taxonomy من Aya (`taxonomy_updated.zip`، حل محل `aya_1.zip`) — `load_taxonomy.py --validate-only` passed: 56 skills · 5 careers (كلهم `is_active = 1`) · 85 requirements · 77 prerequisites · 50 assessment questions · 85 demand rows (كلهم فاضيين).
**Formula version:** `readiness-0.3` (v0.3.1 غيّرت الـ flow بس، مفيش معادلة اتغيرت)

> **Note on the master spec:** أي حاجة في الـ document ده بتختلف عن الـ master spec متعلّمة **⚖️ SUP** ومحتاجة موافقة المشرف. الـ document ده مابيغيّرش قرار من قرارات الـ master spec من غير ما يقول كده صريح.

---

## Change log — v0.2 → v0.3

| # | التغيير | السبب |
|---|---|---|
| C1 | الـ assessment بقى **شرط** للـ score، ولو ناقص يرجع `409 NO_ASSESSMENT`. اتشال إعادة توزيع الأوزان، واتشال المثال C′ | قرار Q4 (confirmed) |
| C2 | الـ General بقى اسمه **`general_rule_based`**، وبقى منفصل عن الـ Random Forest (`general_ml`). اتضاف §6 | حل التعارض مع master spec §4.4 و§6 |
| C3 | **اتصلح تعارض في التقريب:** v0.2 كانت بتقول "التقريب في الآخر بس"، لكن §1.1 كانت بتقرّب الـ `assessment_score` لـ integer قبل ما يدخل في الحساب. دلوقتي مفيش تقريب في النص خالص، والتقريب half-up في الآخر بس | Internal inconsistency |
| C4 | قيم وسطية اتغيرت في العرض بسبب C3: A: AS 83→83.3 وG 86.8→86.9 · C: AS 17→16.7 وG 22.6→22.5. **الـ Final integers مااتغيرتش** (88 / 52 / 20) | نتيجة C3 — مفيش خطأ حسابي في v0.2 تحت قاعدتها |
| C5 | الـ `assessment_score` بقى بيتحسب على **max points الـ attempt نفسه** بدل الرقم 18 الثابت | لو بنك الأسئلة اتغير، الحساب مايبوظش |
| C6 | اتضاف **Example D** (mobile) عشان يختبر الـ alternative group | v0.2 ماكانش فيها مثال بيختبرها |
| C7 | لو الـ track موجود بس ملوش requirements: بقى `409 TRACK_NOT_SUPPORTED` بدل `500` · ولو الـ track مش موجود أصلًا: `404 TRACK_NOT_FOUND` | الـ taxonomy مفتوحة (master §4.2)، فـ track من غير requirements ده وضع طبيعي، مش bug |
| C8 | `NO_SKILL_DATA` اتعرّف بدقة (§1.4) | v0.2 ماكانتش بتفرّق بين "مفيش بيانات" و"الطالب فعلًا معندوش مهارات مطابقة" |
| C9 | اتضافت قواعد الـ strengths والـ skill_gaps والـ next_action والـ tie-breaking (§2.6) | Master §4.4 بيطلبهم في كل score |
| C10 | اتضافوا Bias & Fairness Statement (§4)، والـ API contract (§5)، والـ taxonomy extensibility (§7)، والـ consistency review (§8)، والـ decision log، والـ blockers، وترتيب التنفيذ | Deliverables v0.3 |
| C34 (v0.3.8) | **D-C19:** الـ Skill Gap والـ Roadmap بيشوفوا مهارات الـ CV (قرار، والتنفيذ في PR جاي). **D-C20:** الـ research consent والـ export والحذف اتأجّلوا للترم الجاي، ولحد وقتها ممنوع استخدام بيانات الطلاب في البحث. مفيش تغيير في معادلات الـ readiness | Merna، 2026-12-25 |
| C33 (v0.3.8) | **PR #11 (تقييم الـ CV Analyzer) اتدمج** (2026-12-24، Docker عند Mayada: 213 passed في tests/cv_analyzer). ثوابت الـ OCR النهائية للإصدار ده (D30): ثقة ≥ 80 (بدل 85)، و`uncertain_share` > 0.30 أو أقل من 30 كلمة OCR = low quality، والصفحة اللي فيها أقل من 5 كلمات = فاضية. وتتراجع على عينة أكبر الترم الجاي. الـ low quality بيدّي DONE + partial، والـ readiness بيتخطّاها (D-C12). مفيش تغيير في الـ readiness score | Nayera، وموافقة Merna |
| C32 (v0.3.8) | **D-C18:** الإعلانات اللي من غير مهارات بتتشال قبل الفلاتر، والـ Full-Stack تفضل برة الإصدار ده. على v11 مفيش أي رقم اتغيّر (backend 4، data_ai 7، devops_cloud 11، frontend 3، mobile 2)، ومفيش score اتغيّر لأن الـ demand على الـ default | قرار الفريق، 2026-12-24 |
| C31 (v0.3.8) | **PR #8 (OCR) اتدمج** في `integration/readiness` (2026-12-24): Docker build بـ Tesseract 5.5.0، و366 passed و1 skipped عند Mayada، و174 passed جوه الـ container عند Nayera. SUP-5 بقى ✅ متنفّذ. مفيش تغيير في المعادلات ولا في الـ score | Merna |
| C30 (v0.3.8) | **إعلانات v11 (Ethar):** اتعاد الـ matching بالـ ignore phrases، فاتغيّر 7 إعلانات و5 خلايا في الـ demand، ومفيش score اتغيّر. واتضاف D-C17 (`list_only` في الإعلانات) | Ethar، ومراجعة Merna |
| C29 (v0.3.8) | **SUP-5 اتنفّذ في PR #8** (اتدمج 2026-12-24). واتضاف `docs/master_spec_amendments.md` (A1–A7)، لأن الـ master spec PDF مالوش نسخة source تتعدّل. مفيش تغيير في المعادلات ولا في الـ score | Merna |
| C28 (v0.3.8) | **تقييم الخبراء (SUP-6) اتأجل للترم الجاي** بقرار Merna. الأوزان تفضل defaults provisional في الإصدار ده، و`validation_plan.md` و`calibrate_weights.py` جاهزين للترم الجاي. ⚠️ المشرفة كانت طالبة التنفيذ الترم ده، فالتأجيل محتاج تأكيدها | قرار Merna |
| C27 (v0.3.8) | **SUP-2 وSUP-3 وSUP-7 وSUP-8 اتأجلوا (رد المشرفة 2026-12-21).** الـ build بيفضل على حاله: مفيش CGPA، والـ RF evaluation artifact، والـ demand على الـ default. مفيش تغيير في الكود ولا في الـ score | رد المشرفة |
| C26 (v0.3.8) | **رد المشرفة (2026-12-21):** SUP-1 وSUP-4 وSUP-6 اتوافق عليهم. SUP-5 اتغيّر لـ "الـ OCR يتعمل الترم ده". SUP-6 مطلوب ظبطه الترم ده بتقييم خبراء من الشركات (`validation_plan.md` و`scripts/readiness/calibrate_weights.py`). SUP-2 وSUP-3 وSUP-7 وSUP-8 لسه مااتردّش عليهم. ومفيش تغيير في المعادلات ولا في الـ score لحد نتيجة التقييم | رد المشرفة |
| C25 (v0.3.8) | **النصوص العربي (D-C16):** اتضاف `messages_catalog.json` (en/ar) و`messages_ar.md`، ومعاهم test بيتأكد إن الـ en هو نص الـ API بالظبط، وإن الـ ar فيه نفس الـ placeholders ومحايد. مفيش تغيير في الـ API ولا في الـ score | قرار Merna |
| C24 (v0.3.8) | **تعديل D-C14:** العنوان اللي فيه Senior/Sr./Lead/Principal بيخلّي الإعلان senior مهما كانت سنين الخبرة. على v7 بعد شيل الإعلان المتكرر `workable-436F5145F4`: الإعلانات اللي بتدخل الـ demand نزلت من 43 لـ 31 (backend 6→4، data_ai 10→7، devops_cloud 13→12، frontend 6→3، mobile 4→2، unknown 4→3). كل الـ tracks لسه على الـ default (SUP-8)، فمفيش تغيير في أي score | قرار Merna، وحساب Ethar اتراجع |
| C23 (v0.3.8) | **مراجعة الـ repo (2026-12-21):** (1) L3: الـ license بتاع الـ Kaggle dataset هو **MIT** (اتشاف على صفحة Kaggle 2026-12-16، ونفس اللي في `ml_experiment/data/README.txt`)، مش "not verified". (2) D-C12: مهارات الـ CV (`cv_level`) بتتاخد من **نفس** الـ analysis اللي طلع منه `cv_score` و`cv_source`، عشان الثلاثة يوصفوا نفس الـ CV. (3) الـ golden tests بتاعة المحرك بقت في الـ repo (`tests/readiness_engine/`). مفيش تغيير في المعادلات ولا في الـ score | مراجعة Merna |
| C22 (v0.3.8) | RF experiment rerun on 2026-12-20 using the same dataset and protocol. The 5-fold CV metrics reproduced the results recorded in section 6.5. The report and JSON were regenerated. No readiness-engine changes and no supervisor decisions were made | Merna run 2026-12-20 |
| C21 (v0.3.8) | **`cv_source` اتضاف للـ success response (§5.2، D-C15):** `{cv_id, analyzed_at}` أو `null`. ده كان متنفّذ في `backend_patch` (التحديث 7) بس ماكانش في المكتبة ولا في الـ spec، فبقى فيه نسختين من الـ engine. دلوقتي المكتبة والـ spec والـ patch نفس الكود. مفيش تغيير في الـ score | توحيد الـ engine (2026-12-19) |
| C20 (v0.3.8) | **الـ RF اتعاد تشغيله بالبروتوكول الجديد (§6.5):** `class_weight='balanced'` للـ LR والـ RF، و5-fold stratified CV على الملف كله بـ mean ± std، والـ PR-AUC مقابل الـ baseline هو الأساس في الشرح. النتيجة: `ma3aya_feasible` عنده PR-AUC حوالي 0.23 مقابل 0.166 (1.4×)، أي signal ضعيف مش صفر، والـ F1 بعد الـ balancing بقى 0.35 لـ 0.38 بس بسبب الـ threshold (الـ accuracy أقل من `majority_class`). ودي بتغيّر صيغة SUP-1 وSUP-2 (مش الاتجاه). مفيش تغيير في الـ engine | تشغيل Merna 2026-12-18 |
| C19 (v0.3.8) | **(اتحدّثت بـ C20)** **نتايج الـ RF offline (§6.5):** الـ RF وصل F1 = 0.685 على الـ dataset كامل، لكن 0 بالـ features اللي Ma3aya بيجمعها، و0.346 لما ضفنا الـ CGPA. واتضاف ROC-AUC وPR-AUC: 0.67 بالـ features بتاعة Ma3aya، يعني signal ضعيف. مفيش أي تغيير في الـ engine | تشغيل Merna على الـ Kaggle CSV |
| C18 (v0.3.8) | **الـ error contract اتحسم مع Mayada (U-1 لـ U-4، D-C11):** الـ backend بقى بيرجّع نفس الـ bodies اللي في §5.4 بالظبط، لأن الـ route بقى بيجمع البيانات بس والـ engine هو اللي يقرر. Q5 وB3 اتقفلوا، وD-P8 بقى confirmed. **وN1 اتسجل (D-C12):** الـ `cv_score` = الـ overall score بتاع آخر CV analysis فيه score، والـ analysis الـ partial مابيمسحش الـ score اللي قبله. **وD-C13:** الـ demand بيتحسب من إعلانات entry وjunior وmid بس، وبحد أقصى 3 لكل شركة في الـ track، وحد الـ 30 بعد الفلترة. مفيش أي معادلة ولا body اتغيّر | ردّ Mayada (2026-12-16)، وردّ Merna على Nayera، وموافقة الفريق على فلترة الإعلانات |
| C17 (v0.3.7) | **T-5 اتحسم (D-C10):** ترتيب الـ preconditions بقى زي الـ backend: track، وبعده assessment، وبعده CV، وبعده skill data. فلو الـ CV والـ assessment ناقصين مع بعض، بيرجع `NO_ASSESSMENT`. اتعدّل §1.2، ومثال §5.4 (2)، والـ fixture E6. مفيش أي معادلة اتغيرت | Test Plan rev2 §2.1، ويطابق الـ backend من غير ما نغيّر كوده |
| C16 (v0.3.6) | اتضاف `ml_experiment/rf_experiment.py`: تجربة offline بتقارن Random Forest بـ Logistic Regression (والـ baseline هو majority class) على 3 مجموعات features، وكلهم من غير IQ. السكريبت بيتشغل على الـ CSV الحقيقي من Kaggle على جهاز Merna. **لسه مفيش أي أرقام**، و`general_ml` لسه `not_deployed` | ميرنا عايزة الـ RF يتعمل دلوقتي، من غير ما يستنى |
| C15 (v0.3.5) | **Q1 وQ8 اتحسموا مع Aya:** الأوزان 3/2/1 اتأكدت، والـ alternative group بيتحسب requirement واحد (الـ mobile_framework وزنه 2). والـ demand بقى نسبة الإعلانات اللي بتطلب المهارة في الـ track، من 0 لـ 1، والـ DDL بتاع Aya بقى `NUMERIC(4,3)` بـ CHECK من 0 لـ 1. والـ track بيفضل على الـ default لحد ما يوصل 30 إعلان. مفيش معادلة اتغيرت | ردود Aya |
| C14 (v0.3.4) | **Q9 اتحسم:** تقدّم الـ roadmap مش بيدخل في الـ Employability Score. الـ engine بياخد مستوى المهارة من الـ CV (`cv_level`) والـ assessment (`assessment_level`) بس، ومابيقراش `roadmap_level` ولا `level` المجمّع | الطالب لما يعلّم خطوة completed بإيده، الـ `roadmap_level` بيبقى الـ target كامل من غير أي إثبات |
| C13 (v0.3.3) | الـ code بتاع "الطالب لسه مااختارش track" اتغير من `NO_TRACK` لـ **`TRACK_SELECTION_REQUIRED`** (409)، عشان يبقى زي اللي موجود في الـ backend والـ tests. و`TRACK_NOT_FOUND` (404) و`TRACK_NOT_SUPPORTED` (409) فضلوا لحالاتهم المختلفة، ومش بيحلوا محل الـ code ده. مفيش أي معادلة اتغيرت | توحيد الـ API contract بين الـ backend والـ frontend (I-4) |
| C12 (v0.3.2) | Taxonomy اتحدّثت: `careers.is_active` اتضاف، و`career_skill_demand.csv` اتضاف (scale من 1 لـ 5، وكل القيم فاضية دلوقتي). الـ requirements والأسئلة **زي ما هي**، فالـ fixtures مااتغيرتش. Q6 اتجاوب، واتضاف Q8 | ملفات Aya الجديدة |
| C11 (v0.3.1) | **T-1 اتحل بـ Option (أ):** الـ Diagnostic Assessment بيتعرض على **كل** الطلاب قبل الـ readiness profile، حتى اللي رافعين CV. مفيش تغيير في المعادلات ولا الكود ولا الـ fixtures | تعارض مع الـ Test Plan (TC7 وTC15) والـ UCD |

---

## 0. Conventions

| Item | القاعدة |
|---|---|
| **Naming** | الـ module اسمه `readiness` والـ class `EmployabilityEngine`. الـ endpoint هو `GET /api/v1/readiness` (من الـ Implementation Plan). في الواجهة الـ score بيتعرض بالصيغة **"Employability Score: X/100"** وبإطار "your current readiness profile" (master §7). |
| **JSON keys** | `snake_case` for JSON keys; the query parameter is `trackId` (D-C11). |
| **Track identifier** | `career_code` is a string (e.g. `backend`); the API exposes it through the `trackId` query parameter (D-C11). |
| **Scales** | `level` ∈ {0,1,2,3} int · `target_level` ∈ {1,2,3} int · `coverage` ∈ [0,1] float · كل الـ scores ∈ [0,100] |
| **Arithmetic** | كل الحسابات الوسطية float **من غير تقريب**. |
| **Rounding** | **Half-up** دايمًا. ⚠️ الـ `round()` بتاعة Python بتعمل banker's rounding، فلازم نستخدم `Decimal` مع `ROUND_HALF_UP`. الـ component scores بتتقرّب لـ **1 decimal**، والـ `coverage` في الـ output لـ **2 decimals**، والـ Final لـ **integer**. التقريب ده للعرض بس، ومابيدخلش في حساب تاني. |
| **Tie comparisons** | أي مقارنة بين قيم float في الترتيب بتحصل بعد تقريبها لـ 6 decimals. |
| **Language** | الـ `message` والـ `explanation` بيرجعوا بلغة الـ UI. النص الإنجليزي هو المرجع. |

---

## 1. Inputs & Preconditions

### 1.1 Inputs

| # | Input | المصدر | Type / Range | لو ناقص |
|---|---|---|---|---|
| 1 | `track_id` | Mayada (Onboarding) — الـ track بتاع الطالب، أو `trackId` لو اتبعت في الـ query | `career_code` string أو `null` (Not sure yet) | `null` → **409 `TRACK_SELECTION_REQUIRED`** · code مش موجود → **404 `TRACK_NOT_FOUND`** |
| 2 | `track_requirements` | Aya — `career_required_skills` | list of `{skill_code, requirement_type, target_level, alternative_group}` | الـ track موجود بس مفيش requirements أو مش active → **409 `TRACK_NOT_SUPPORTED`** |
| 3 | `cv_score` | Nayera — آخر CV اتحلل **بنجاح** | int 0–100 | مفيش أي CV analysis فيه overall score → **409 `NO_CV_SCORE`** (cold-start rule، master §4.4). لو آخر تحليل فشل، أو خلص (DONE) بـ partial evaluation من غير overall score، بنستخدم آخر تحليل قبله فيه score (D-C12) |
| 4 | `assessment_attempt` | Mayada (Assessment) — آخر attempt **مكتمل لنفس الـ track** | list of `{question_code, difficulty, is_correct}` | مفيش attempt مكتمل للـ track ده → **409 `NO_ASSESSMENT`** (Q4 ✅). أي سؤال مااتجاوبش جوه attempt مكتمل بيتحسب غلط |
| 5 | `student_skills` | Nayera (CV) + Mayada (Assessment) — `StudentSkill` | list of `{skill_code, level, source}` · `source` ∈ `CV`·`ASSESSMENT` | شوف §1.4 |

**مصدر المستوى (D-C8، v0.3.4):** الـ `level` بييجي من `cv_level` (من 1 لـ 2) ومن `assessment_level` (من 0 لـ 3)، وبناخد الأعلى فيهم. **`roadmap_level` مابيدخلش**، ولا `student_skills.level` المجمّع، لأنه بيشمل الـ roadmap. والطالب اللي اتعلم مهارة من الـ roadmap يقدر يثبتها لما يعيد الـ assessment أو يحدّث الـ CV.
| 6 | `skill_demand` | Aya — `career_skill_demand.csv` (`demand_score` من 1 لـ 5 أو فاضي، و`source`) | الـ engine بياخد float من 0 لـ 1 لكل `skill_code` | كل القيم فاضية دلوقتي → default (§1.3) و`demand_source: "default"`. ⚠️ تحويل الـ 1–5 لـ 0–1، والتعامل مع الملف لو بعضه بس متملي، مستنيين **Q8** |

**قواعد عامة:**
- أي مهارة مطلوبة للـ track ومش موجودة في `student_skills` قيمتها `level = 0`.
- لو المهارة جاية من أكتر من source، بناخد **أعلى level**.
- أي `skill_code` في `student_skills` مش مطلوب للـ track **بيتجاهل** في الحساب.
- أي `skill_code` مش موجود في الـ taxonomy **بيتجاهل ويتسجل warning**.
- لو `level` برة {0..3} يبقى ده data error → **500 `INTERNAL_ERROR`**. ده bug لازم يتصلح، ومش بنعمله clamp.

### 1.2 Preconditions — ترتيب الفحص

الـ engine بيفحص بالترتيب ده، وبيرجّع **أول** error يقابله:

```
1. track_id == null                     → 409 TRACK_SELECTION_REQUIRED
2. track_id مش موجود في careers           → 404 TRACK_NOT_FOUND
3. track ملوش requirements أو مش active  → 409 TRACK_NOT_SUPPORTED
4. مفيش assessment مكتمل للـ track ده     → 409 NO_ASSESSMENT
5. مفيش cv_score                         → 409 NO_CV_SCORE
6. مفيش StudentSkill خالص                 → 409 NO_SKILL_DATA
```

الخطوات من 4 لـ 6 بترجّع في `details.missing_prerequisites` **كل** الحاجات الناقصة مع بعض، زي `["cv", "assessment"]`. كده الواجهة تقدر توري الطالب كل اللي ناقصه مرة واحدة.

**الـ student مش محجوب:** أي error من دول بيمنع الـ Employability Score بس. الـ onboarding والـ roadmap وباقي الـ features بتفضل شغالة (Q4 ✅، master §4.4: "never a blank screen or an error state"). الواجهة بتوري الخطوة الجاية بدل الـ score.

**Assessment flow (D-C6، v0.3.1):** الـ Diagnostic Assessment بيتعرض على **كل** طالب اختار track، سواء رفع CV أو لأ. الطالب يقدر يأجّله ويكمّل الـ onboarding والـ roadmap عادي، لكن الـ Employability Score مش بيظهر غير بعد ما يكمّله. ده بيغيّر الـ UCD ("Take Diagnostic Assessment — only when no CV") وTC7 في الـ Test Plan.

### 1.3 Derived values

**Assessment Score (0–100)** — % correct متوزون بالصعوبة:

| difficulty | points |
|---|---|
| easy | 1 |
| medium | 2 |
| hard | 3 |

```
assessment_score = 100 × earned_points / max_points
max_points       = Σ points لكل أسئلة الـ attempt       # البنك الحالي: 4×1 + 4×2 + 2×3 = 18
```

**Requirement weight** ⚠️ *provisional — Q1 pending Aya*

| requirement_type | weight `w` | default demand `d` |
|---|---|---|
| must_have | 3 | 1.0 |
| should_have | 2 | 0.6 |
| nice_to_have | 1 | 0.3 |

قيم الـ default demand مؤقتة لحد ما بيانات الوظايف توصل (الأسبوع 3). وطول ما هي default، الـ Role Fit هيطلع قريب جدًا من الـ Skill Coverage (§4، L4).

### 1.4 `NO_SKILL_DATA` — التعريف

- **`409 NO_SKILL_DATA`**: لما **مايبقاش فيه ولا StudentSkill record** للطالب، من أي source. ده معناه إن الـ pipeline بتاع حفظ المهارات ماخلصش.
- **مش error**: لو الـ records موجودة بس مفيش ولا واحدة بتطابق الـ track، أو كلها `level = 0`. في الحالة دي الـ `skill_coverage = 0` ويطلع score عادي.
- ⚠️ **بيعتمد على Q3:** لو الـ assessment بيكتب records بـ `level 0` للمهارات اللي اتسألت عليها، يبقى الطالب اللي عمل assessment عمره ما هيقع في `NO_SKILL_DATA` غير لو حصل pipeline failure.

### 1.5 Skill level scale ⚠️ *provisional — Q2 (Nayera)، Q3 (Mayada)*

| level | المعنى | المصدر المقترح |
|---|---|---|
| 0 | مش موجودة | — |
| 1 | Beginner | مذكورة في الـ CV بس · أو سؤال easy عليها اتجاوب صح |
| 2 | Intermediate | مذكورة في Project أو Experience في الـ CV · أو سؤال medium اتجاوب صح |
| 3 | Advanced | سؤال hard عليها اتجاوب صح |

---

## 2. Formulas

### 2.1 Requirement units

- كل requirement من غير `alternative_group` بيتحسب **unit** واحدة، والـ key بتاعها هو الـ `skill_code`.
- كل `alternative_group` بيتحسب **unit** واحدة، والـ key بتاعها هو اسم الـ group:
  - `coverage(u)` = أعلى coverage بين أعضاء الـ group.
  - `w(u)` و`d(u)` = أعلى قيمة بين أعضاء الـ group.
  - في الـ output الـ group بتتمثل بالعضو اللي عنده أعلى coverage، ولو فيه تعادل بناخد أول عضو حسب ترتيب الـ CSV.
  - ⚠️ في البيانات الحالية كل أعضاء الـ group الواحد ليهم نفس الـ `requirement_type`. مقترح لـ Aya: الـ validator يفرض الشرط ده.

```
coverage(u) = min( level / target_level , 1 )        # target_level ≥ 1 → مفيش قسمة على صفر
```

### 2.2 Skill Coverage

```
skill_coverage = 100 × Σ w(u)·coverage(u) / Σ w(u)
```

### 2.3 General Employability — Rule-based (المستخدم في الـ build ده)

```
general_rule_based = 0.40 × skill_coverage + 0.30 × cv_score + 0.30 × assessment_score
```

- الأوزان 0.40 و0.30 و0.30 **provisional initial weights**. محتاجة calibration (master §13)، ومش approved ولا مستنتجة من بحث.
- **مفيش إعادة توزيع للأوزان** ومفيش "صفر" للـ assessment الناقص. الـ assessment شرط (§1.2).
- ⚖️ **SUP-1:** الـ master spec §4.4 بيقول إن الـ General يطلع من **Random Forest classifier**. استخدام المعادلة دي **بدلًا منه** في الـ Final محتاج موافقة المشرف. التفاصيل في §6.

### 2.4 Role Fit

```
role_fit = 100 × Σ d(u)·coverage(u) / Σ d(u)
```

ده الـ "Component 2 (rule-based)" في master §4.4، ومتوافق معاه.

### 2.5 Final

```
general = general_rule_based                                  # this build — pending SUP-1
final   = round_half_up( 0.70 × general + 0.30 × role_fit )   # α, β من master §4.4
```

**الوزن الفعلي لكل input على الـ Final:**
`final = 0.28·skill_coverage + 0.21·cv_score + 0.21·assessment_score + 0.30·role_fit`
ده مهم للـ Bias Statement، وتحديدًا L5 (double counting).

### 2.6 Strengths, skill gaps, next action

| Output | القاعدة |
|---|---|
| `strengths` | الـ units اللي `coverage ≥ 0.5`، مترتبة بـ `w·coverage` تنازلي، والتعادل بالـ unit key أبجديًا · **max 5** |
| `skill_gaps` | الـ units اللي `coverage < 1`، مترتبة بـ `w·(1 − coverage)` تنازلي، والتعادل بالـ unit key أبجديًا · **max 5** |
| `next_action` | أول عنصر في `skill_gaps`. لو `skill_gaps` فاضية: `{"type": "maintain", ...}` |
| `explanation` | جملة واحدة ثابتة الشكل: الـ score مبني على إيه + أقوى نقطة + أكبر gap |

- لو مفيش strengths خالص بترجع list فاضية، والـ explanation بتركّز على الـ next action. ده تطبيق لـ master §11 (Constructive Framing).
- ⚠️ **Provisional:** ترتيب الـ gaps هنا مختلف عن الـ Skill Gap priority formula (`0.45·gap + 0.35·demand + 0.20·dependency`، master §4.2). لو الطالب شاف ترتيبين مختلفين في شاشتين، ده هيلخبطه. **مقترح:** أول ما الـ Skill Gap API يجهز، الـ readiness ياخد ترتيبه من الـ ranked gaps بتاعته (D-P5).

---

## 3. Manual examples & unit-test fixtures

كل الأرقام دي اتحسبت بـ script منفصل على `career_required_skills.csv` الحقيقي. Assessment points: easy=1 · medium=2 · hard=3 · max=18.

### Backend track — الـ constants

20 unit: 9 must، و6 should، و5 nice، ومفيش groups.
`Σw = 9×3 + 6×2 + 5×1 = 44` · `Σd = 9×1.0 + 6×0.6 + 5×0.3 = 14.1`

### Example A — قوي (backend)

- **Skills:** كل الـ must عند الـ target (`rest_api`=3، والباقي=2) · الـ should كلها 2 ما عدا `docker`=1 · `redis_caching`=1 · `ci_cd`=1 · باقي الـ nice = 0
- **CV:** 85 · **Assessment:** 4/4 easy، و4/4 medium، و1/2 hard → 4+8+3 = **15/18**

| Step | الحساب | Raw | Display |
|---|---|---|---|
| Σw·cov | 27 + (5×2 + 2×0.5) + (1×1 + 1×1) | 40 | |
| skill_coverage | 100×40/44 | 90.909091 | 90.9 |
| assessment_score | 100×15/18 | 83.333333 | 83.3 |
| general | 0.40×90.909091 + 0.30×85 + 0.30×83.333333 | 86.863636 | 86.9 |
| Σd·cov | 9 + (5×0.6 + 0.6×0.5) + (0.3 + 0.3) | 12.9 | |
| role_fit | 100×12.9/14.1 | 91.489362 | 91.5 |
| **final** | 0.70×86.863636 + 0.30×91.489362 | 88.251354 | **88** |

### Example B — متوسط (backend)

- **Skills:** python=2 · git=2 · sql=2 · oop=2 · rest_api=2 (target 3، يعني 0.667) · http_web=1 · fastapi=1 · db_design=1 · auth_jwt=0 · linux_cli=1 · dsa=1 · الباقي 0
- **CV:** 65 · **Assessment:** 3/4 easy، و3/4 medium، و0/2 hard → 3+6+0 = **9/18**

| Step | الحساب | Raw | Display |
|---|---|---|---|
| Σw·cov | must 3×(4 + 0.666667 + 3×0.5) = 18.5 · should 2×(0.5+0.5) = 2 · nice 0 | 20.5 | |
| skill_coverage | 100×20.5/44 | 46.590909 | 46.6 |
| assessment_score | 100×9/18 | 50.0 | 50.0 |
| general | 0.40×46.590909 + 0.30×65 + 0.30×50 | 53.136364 | 53.1 |
| Σd·cov | 1.0×6.166667 + 0.6×1.0 | 6.766667 | |
| role_fit | 100×6.766667/14.1 | 47.990544 | 48.0 |
| **final** | 0.70×53.136364 + 0.30×47.990544 | 51.592618 | **52** |

### Example C — مبتدئ (backend)

- **Skills:** python=1 · git=1 · oop=1 · sql=1 (كلهم target 2، يعني 0.5) · الباقي 0
- **CV:** 40 · **Assessment:** 3/4 easy، و0/4 medium، و0/2 hard → **3/18**

| Step | الحساب | Raw | Display |
|---|---|---|---|
| Σw·cov | 3×(4×0.5) | 6 | |
| skill_coverage | 100×6/44 | 13.636364 | 13.6 |
| assessment_score | 100×3/18 | 16.666667 | 16.7 |
| general | 0.40×13.636364 + 0.30×40 + 0.30×16.666667 | 22.454545 | 22.5 |
| Σd·cov | 1.0×2 | 2.0 | |
| role_fit | 100×2/14.1 | 14.184397 | 14.2 |
| **final** | 0.70×22.454545 + 0.30×14.184397 | 19.973501 | **20** |

**Example C′ (نفس C من غير assessment):** بقى بيرجّع `409 NO_ASSESSMENT` (C1). في v0.2 الحالة دي كانت بتاخد score **أعلى** من C (22 مقابل 20)، وده كان سبب قرار Q4.

### Example D — mobile، بيختبر الـ alternative group

الـ mobile track فيه 17 requirement. الـ `mobile_framework` group (flutter_dart، android_kotlin، react_native) بيتحسب unit واحدة، فبيبقى عندنا **15 unit**: 6 must، و4 should (منهم الـ group)، و5 nice.
`Σw = 6×3 + 4×2 + 5×1 = 31` · `Σd = 6×1.0 + 4×0.6 + 5×0.3 = 9.9`

- **Skills:** mobile_fundamentals=2 (target 3، يعني 0.667) · oop=2 · git=2 · rest_api=2 · mobile_state_nav=1 · mobile_ui_guidelines=1 · **flutter_dart=2 · android_kotlin=1 · react_native=0** · local_storage_offline=1 · http_web=2 · app_release=0 · dsa=1 · sql=1 · الباقي 0
- **CV:** 70 · **Assessment:** 4/4 easy، و4/4 medium، و0/2 hard → 4+8+0 = **12/18**

| Step | الحساب | Raw | Display |
|---|---|---|---|
| group coverage | max(2/2, 1/2, 0/2) = 1.0 · w=2 · d=0.6 | 1.0 | |
| Σw·cov | must 3×(0.666667+1+1+1+0.5+0.5) = 14 · should 2×(1 + 0.5 + 0 + 1) = 5 · nice 1×(0+0+1+1+0) = 2 | 21 | |
| skill_coverage | 100×21/31 | 67.741935 | 67.7 |
| assessment_score | 100×12/18 | 66.666667 | 66.7 |
| general | 0.40×67.741935 + 0.30×70 + 0.30×66.666667 | 68.096774 | 68.1 |
| Σd·cov | 4.666667 + 0.6×2.5 + 0.3×2 | 6.766667 | |
| role_fit | 100×6.766667/9.9 | 68.350168 | 68.4 |
| **final** | 0.70×68.096774 + 0.30×68.350168 | 68.172792 | **68** |

**الـ group اتحسب صح:** طالب بيعرف Flutter بس واخد `coverage = 1.0` للـ unit كلها، ومش بيتحاسب على Kotlin أو React Native.
**لو حسبنا الأعضاء التلاتة كل واحد unit لوحده (غلط):** كان الـ Σw هيبقى 35، والـ skill_coverage كان هينزل لـ 62.9 بدل 67.7.

### 3.1 Fixtures — للـ unit tests

```json
{
  "formula_version": "readiness-0.3",
  "tolerance_raw": 1e-6,
  "cases": [
    {
      "id": "A_backend_strong",
      "track_id": "backend",
      "skills": {"python":2,"git":2,"sql":2,"rest_api":3,"http_web":2,"oop":2,"fastapi":2,"db_design":2,"auth_jwt":2,
                 "linux_cli":2,"dsa":2,"unit_testing":2,"web_security_basics":2,"orm":2,"docker":1,"redis_caching":1,"ci_cd":1},
      "cv_score": 85,
      "assessment": {"easy": [4,4], "medium": [4,4], "hard": [1,2]},
      "expected_raw":     {"skill_coverage": 90.909091, "assessment_score": 83.333333, "general": 86.863636, "role_fit": 91.489362, "final": 88.251354},
      "expected_display": {"skill_coverage": 90.9, "assessment_score": 83.3, "general": 86.9, "role_fit": 91.5, "employability_score": 88},
      "expected_strengths": ["auth_jwt","db_design","fastapi","git","http_web"],
      "expected_gaps": ["docker","mongodb_nosql","nodejs_express","system_design_basics"]
    },
    {
      "id": "B_backend_medium",
      "track_id": "backend",
      "skills": {"python":2,"git":2,"sql":2,"rest_api":2,"http_web":1,"oop":2,"fastapi":1,"db_design":1,"linux_cli":1,"dsa":1},
      "cv_score": 65,
      "assessment": {"easy": [3,4], "medium": [3,4], "hard": [0,2]},
      "expected_raw":     {"skill_coverage": 46.590909, "assessment_score": 50.0, "general": 53.136364, "role_fit": 47.990544, "final": 51.592618},
      "expected_display": {"skill_coverage": 46.6, "assessment_score": 50.0, "general": 53.1, "role_fit": 48.0, "employability_score": 52},
      "expected_strengths": ["git","oop","python","sql","rest_api"],
      "expected_gaps": ["auth_jwt","docker","orm","unit_testing","web_security_basics"]
    },
    {
      "id": "C_backend_beginner",
      "track_id": "backend",
      "skills": {"python":1,"git":1,"oop":1,"sql":1},
      "cv_score": 40,
      "assessment": {"easy": [3,4], "medium": [0,4], "hard": [0,2]},
      "expected_raw":     {"skill_coverage": 13.636364, "assessment_score": 16.666667, "general": 22.454545, "role_fit": 14.184397, "final": 19.973501},
      "expected_display": {"skill_coverage": 13.6, "assessment_score": 16.7, "general": 22.5, "role_fit": 14.2, "employability_score": 20},
      "expected_strengths": ["git","oop","python","sql"],
      "expected_gaps": ["auth_jwt","db_design","fastapi","http_web","rest_api"]
    },
    {
      "id": "D_mobile_alternative_group",
      "track_id": "mobile",
      "skills": {"mobile_fundamentals":2,"oop":2,"git":2,"rest_api":2,"mobile_state_nav":1,"mobile_ui_guidelines":1,
                 "flutter_dart":2,"android_kotlin":1,"local_storage_offline":1,"http_web":2,"dsa":1,"sql":1},
      "cv_score": 70,
      "assessment": {"easy": [4,4], "medium": [4,4], "hard": [0,2]},
      "expected_units": 15,
      "expected_raw":     {"skill_coverage": 67.741935, "assessment_score": 66.666667, "general": 68.096774, "role_fit": 68.350168, "final": 68.172792},
      "expected_display": {"skill_coverage": 67.7, "assessment_score": 66.7, "general": 68.1, "role_fit": 68.4, "employability_score": 68},
      "expected_strengths": ["git","oop","rest_api","http_web","mobile_framework"],
      "expected_gaps": ["app_release","mobile_state_nav","mobile_ui_guidelines","local_storage_offline","mobile_fundamentals"]
    }
  ],
  "error_cases": [
    {"id": "E1_no_track",          "track_id": null,       "expect": {"http": 409, "code": "TRACK_SELECTION_REQUIRED"}},
    {"id": "E2_unknown_track",     "track_id": "quantum",  "expect": {"http": 404, "code": "TRACK_NOT_FOUND"}},
    {"id": "E3_track_no_reqs",     "track_id": "<active career with 0 requirements>", "expect": {"http": 409, "code": "TRACK_NOT_SUPPORTED"}},
    {"id": "E4_no_cv",             "base": "B_backend_medium", "cv_score": null,   "expect": {"http": 409, "code": "NO_CV_SCORE", "missing": ["cv"]}},
    {"id": "E5_no_assessment",     "base": "C_backend_beginner", "assessment": null, "expect": {"http": 409, "code": "NO_ASSESSMENT", "missing": ["assessment"]}},
    {"id": "E6_no_cv_no_assess",   "base": "B_backend_medium", "cv_score": null, "assessment": null, "expect": {"http": 409, "code": "NO_ASSESSMENT", "missing": ["assessment","cv"]}},
    {"id": "E7_no_skills",         "base": "B_backend_medium", "skills": "<no StudentSkill records>", "expect": {"http": 409, "code": "NO_SKILL_DATA"}},
    {"id": "E8_assessment_other_track", "base": "B_backend_medium", "assessment_track": "frontend", "expect": {"http": 409, "code": "NO_ASSESSMENT"}}
  ],
  "property_tests": [
    "same input → identical output (determinism)",
    "all levels 0 with records present → skill_coverage = 0, valid score (not NO_SKILL_DATA)",
    "all units at target → skill_coverage = 100 and role_fit = 100",
    "level above target → coverage capped at 1",
    "half-up rounding: final_raw = 52.5 → 53 (not 52)",
    "skills not required by the track do not change the score"
  ]
}
```

`"assessment": {"easy": [correct, total], ...}`

---

## 4. Bias & Fairness Statement

### 4.1 Short statement — بيرجع مع كل score (`bias_fairness_statement.text`)

**English (canonical):**
> This Employability Score is an estimate of your current readiness for the selected track, based only on the skills, CV and assessment information you have given Ma3aya. It is not a probability of being hired and not a guarantee of employment. The scoring rules are initial values that have not yet been calibrated on data from Egyptian students or the Egyptian job market, and job-demand values are currently default estimates. Use the score to decide what to work on next, not to judge your worth.

**العربي:**
> درجة الـ Employability دي تقدير لمدى جاهزيتك الحالية للـ track اللي اخترته، ومبنية بس على المهارات والـ CV والـ assessment اللي إنت أدّيتهم لـ Ma3aya. هي مش احتمالية إنك تتوظف ومش ضمان لوظيفة. القواعد اللي بتحسبها لسه قيم مبدئية، مااتظبطتش على بيانات طلاب مصريين أو سوق العمل المصري، وقيم الطلب على المهارات حاليًا تقديرات افتراضية. استخدم الدرجة عشان تعرف تشتغل على إيه بعد كده، مش عشان تحكم على نفسك.

**Wording rules:** الصيغة الإلزامية **"Employability Score: X/100"**. ممنوع في أي حتة في المنتج، بما فيها ردود الـ Mentor، أي كلمة زي "chance" أو "probability" أو "likely to be hired" أو "%" مربوطة بالتوظيف (master §4.4 و§11).

### 4.2 Full statement — للتقرير والـ documentation

#### Known limitations — حاجات موجودة فعلًا دلوقتي

| # | الـ limitation | التأثير |
|---|---|---|
| L1 | **الأوزان مش متظبطة على بيانات:** الـ 0.40/0.30/0.30 والـ 3/2/1 والـ default demand اختيارات تصميم مبدئية، وماتشتقتش من بيانات. حتى α=0.70 وβ=0.30 الـ master spec نفسه بيقول عليهم initial defaults (§13) | الـ score بيرتّب الطلاب بشكل منطقي جوه نفس النظام، لكن مقداره مالوش معنى خارجي |
| L2 | **الـ General Employability في الـ build ده rule-based، مش ML** (§6) | مفيش أي validity إحصائية للـ score لحد دلوقتي |
| L3 | **الـ Kaggle dataset** (College Student Placement Factors)، اللي الـ master spec محدده لتدريب الـ classifier: **dataset synthetic**، يعني بيانات متولّدة مش طلاب حقيقيين. صفحة Kaggle بتقول إنه "synthetically generated and may not reflect real-world data"، ووصفه "Realistic Simulation". صاحبه Sahil Islam007، والـ license بتاعه MIT، وموصوف إنه مناسب لـ educational exercises. ومش جاي من جامعات مصرية ولا من سوق العمل المصري، والصفحة بتقول إن العلاقات بين المتغيرات "crafted to mimic authentic trends"، من غير ما تشرح قاعدة توليد الـ `Placement` ولا مصدر الـ trends دي (اتراجعت الصفحة كاملة 2026-12-16). والـ CGPA وPrev_Sem_Result على scale من 5 لـ 10، والـ projects من 0 لـ 5، و100 college | أي model يتدرب عليه بيتعلم **القواعد اللي اتولّدت بيها البيانات**، مش علاقات حقيقية. فأرقام §6.5 بتقيس قد إيه الـ model لقى القواعد دي، مش قد إيه بيتوقع التوظيف. حتى لو اتشغّل في المستقبل، الـ output بتاعه مش احتمالية توظيف لطالب مصري |
| L4 | **الـ default job-demand:** طول ما الـ demand مشتق من `requirement_type`، الـ Role Fit بيطلع شبه الـ Skill Coverage (الفرق ≤ 1.4 نقطة في أمثلة §3) | الـ Role Fit مش بيعكس السوق لحد ما بيانات الوظايف توصل |
| L5 | **Double counting:** المهارات داخلة في الـ Final من 3 طرق: Skill Coverage (0.28)، وRole Fit (0.30) اللي مبني على نفس الـ coverage، والـ Assessment Score (0.21). وكمان الـ assessment نفسه بيولّد StudentSkill levels اللي بتدخل في الـ Skill Coverage. يعني حوالي **79%** من الـ Final بيعتمد على نفس الإشارة، والـ CV quality واخد 21% بس | الطالب اللي كتب مهاراته كويس في الـ CV أو جاوب الـ assessment كويس بيستفيد مرتين |
| L6 | **الـ Assessment محدود:** 10 أسئلة MCQ لكل track، وبتغطي من 7 لـ 10 مهارات بس من 15–20 | الـ assessment_score بيقيس عيّنة صغيرة، ومهارات كتير مابتتقاسش بيه |
| L7 | **الـ CV English only** (master §4.1)، والتحليل rule-based بالـ aliases. أي مهارة مكتوبة بصيغة مش موجودة في الـ aliases بتتجاهل ومابتتخمنش | الطلاب اللي CVs بتاعتهم مكتوبة بصيغ غير شائعة ممكن الـ coverage بتاعهم يطلع أقل من الحقيقي |

#### Potential risks — حاجات ممكن تحصل ولازم نراقبها

| # | الـ risk | الـ mitigation |
|---|---|---|
| R1 | الـ score يتفهم كحكم نهائي أو كاحتمالية توظيف | الصيغة الإلزامية، والـ statement مع كل score، وnext action دايمًا موجود |
| R2 | فرق منهجي بين مجموعات طلاب، زي جامعات مختلفة أو اللي في سنة أولى مقارنة بالسنين الأخيرة، سببه شكل الـ CV مش المهارة نفسها | مراقبة توزيع الـ scores (§4.3) أول ما يبقى فيه مستخدمين حقيقيين |
| R3 | لو اتجمعت features زي الـ CGPA للـ ML، الـ score يبقى بيعاقب على حاجة الطالب مش قادر يغيرها قريب | قرار المشرف (SUP-2). وأي feature لازم يتعرض للطالب ليه بيأثر وإزاي يحسّنه |
| R4 | استخدام IQ أو features شبهه | **مستبعد** — شوف §6.3 |
| R5 | الطالب يتعلم يزوّد الـ score من غير ما يتحسن فعلًا، زي إنه يحشر أسماء مهارات في الـ CV | الـ assessment شرط، والـ level من الـ CV بيفضل منخفض (1) من غير project أو experience |

### 4.3 Evaluation & fairness monitoring

- **دلوقتي، مفيش ML:** الـ unit tests في §3.1، ومراجعة يدوية لـ 5 demo profiles (Aya، الأسبوع 4)، وإن الترتيب يبقى منطقي (monotonicity: لو المهارة زادت، الـ score مايقلّش).
- **لو الـ RF اتدرب (§6):** نبلّغ عن accuracy وprecision وrecall وF1 على test set منفصل، ونقارنه بـ Logistic Regression baseline (master §6 و§12 Phase 2.4). **ممنوع** نكتب أي رقم قبل ما يتقاس فعلًا.
- **تقييم الخبراء (SUP-6، اتأجل للترم الجاي):** 3 لـ 5 خبراء من شركات بيقيّموا 20 profile على الأقل من غير ما يشوفوا الـ score. بنقيس اتفاقهم (Kendall's W) وعلاقة الـ score بتقييمهم (Spearman ρ)، والأوزان ماتتغيّرش غير بقاعدة القرار. التفاصيل في `docs/readiness/validation_plan.md`.
- **بعد ما يبقى فيه مستخدمين حقيقيين:** نتابع توزيع الـ scores حسب الـ track وسنة الدراسة، ونراقب الـ fallback/stale rate.

### 4.4 Recalibration

لما تتوفر بيانات مصرية تمثيلية، زي نتايج تدريب أو توظيف فعلية لطلاب Ma3aya بموافقتهم، أو job postings مصرية (Ethar، شهري حسب master §4.3):
1. الـ demand الحقيقي يحل محل الـ default، ويتعمل bump للـ `demand_source` والـ formula version.
2. الأوزان (L1) تتظبط على البيانات، ويتعمل bump للـ version.
3. نعيد تقييم مدى صلاحية الـ Kaggle model، أو نستبدله بـ model متدرب على البيانات المصرية.

كل `formula_version` بيتسجل مع الـ score المحفوظ، فأي score قديم يفضل نقدر نفسّره.

---

## 5. API Output Contract

`GET /api/v1/readiness?trackId={career_code}` — الـ `trackId` optional، ولو مااتبعتش بنستخدم الـ track الحالي للطالب.
✅ الـ error codes والـ details اتأكدوا مع Mayada (D-C11). الـ `trackId` هو الـ `career_code` (string)، والـ success envelope بيرجع زي ما الـ engine بيبنيه. الـ `details` دايمًا object، وبيبقى `{}` لما يكون فاضي، في **كل** الـ API مش الـ readiness بس (Mayada، 2026-12-16). حتى الـ 422 بتاع الـ validation: أخطاء الـ fields بتبقى جوه `details.fields`.

### 5.1 HTTP status mapping

| HTTP | code | امتى |
|---|---|---|
| 200 | — | score اتحسب · أو آخر score محفوظ مع `is_stale: true` (§5.3) |
| 401 / 403 | من الـ Auth (Mayada) | مش logged in / مالوش صلاحية |
| 404 | `TRACK_NOT_FOUND` | الـ `trackId` مش موجود في الـ careers |
| 409 | `TRACK_SELECTION_REQUIRED` | الطالب لسه مااختارش track (Not sure yet) |
| 409 | `TRACK_NOT_SUPPORTED` | الـ track موجود بس ملوش requirements أو مش active |
| 409 | `NO_CV_SCORE` | مفيش CV اتحلل بنجاح |
| 409 | `NO_ASSESSMENT` | مفيش assessment مكتمل للـ track ده |
| 409 | `NO_SKILL_DATA` | مفيش ولا StudentSkill record (§1.4) |
| 503 | `READINESS_UNAVAILABLE` | الحساب فشل ومفيش نتيجة قديمة نرجّعها |
| 500 | `INTERNAL_ERROR` | data error (§1.1)، ومن غير ما نعرض أي تفاصيل داخلية |

### 5.2 Success — Example B

```json
{
  "success": true,
  "data": {
    "track_id": "backend",
    "track_name": "Backend Development",
    "employability_score": {
      "value": 52,
      "max": 100,
      "display_text": "Employability Score: 52/100"
    },
    "score_type": "rule_based",
    "components": {
      "general_employability": 53.1,
      "skill_coverage": 46.6,
      "cv_score": 65,
      "assessment_score": 50.0,
      "role_fit": 48.0
    },
    "general_model": {
      "method": "rule_based",
      "ml_component": "not_deployed"
    },
    "role_fit_method": "demand_weighted_skill_overlap",
    "demand_source": "default",
    "explanation": "Your score combines how many Backend skills you have at the required level, your CV quality and your assessment. Your strongest area is Git & GitHub; your biggest gap is Authentication & JWT.",
    "strengths": [
      {"skill_code": "git",      "skill_name": "Git & GitHub",                "alternative_group": null, "current_level": 2, "target_level": 2, "coverage": 1.0},
      {"skill_code": "oop",      "skill_name": "Object-Oriented Programming", "alternative_group": null, "current_level": 2, "target_level": 2, "coverage": 1.0},
      {"skill_code": "python",   "skill_name": "Python",                      "alternative_group": null, "current_level": 2, "target_level": 2, "coverage": 1.0},
      {"skill_code": "sql",      "skill_name": "SQL",                         "alternative_group": null, "current_level": 2, "target_level": 2, "coverage": 1.0},
      {"skill_code": "rest_api", "skill_name": "REST APIs",                   "alternative_group": null, "current_level": 2, "target_level": 3, "coverage": 0.67}
    ],
    "skill_gaps": [
      {"skill_code": "auth_jwt",            "skill_name": "Authentication & JWT", "requirement_type": "must_have",   "alternative_group": null, "current_level": 0, "target_level": 2, "coverage": 0.0},
      {"skill_code": "docker",              "skill_name": "Docker & Containers",  "requirement_type": "should_have", "alternative_group": null, "current_level": 0, "target_level": 2, "coverage": 0.0},
      {"skill_code": "orm",                 "skill_name": "…",                    "requirement_type": "should_have", "alternative_group": null, "current_level": 0, "target_level": 2, "coverage": 0.0},
      {"skill_code": "unit_testing",        "skill_name": "…",                    "requirement_type": "should_have", "alternative_group": null, "current_level": 0, "target_level": 2, "coverage": 0.0},
      {"skill_code": "web_security_basics", "skill_name": "…",                    "requirement_type": "should_have", "alternative_group": null, "current_level": 0, "target_level": 2, "coverage": 0.0}
    ],
    "next_action": {
      "type": "improve_skill",
      "skill_code": "auth_jwt",
      "skill_name": "Authentication & JWT",
      "current_level": 0,
      "target_level": 2,
      "message": "Start with Authentication & JWT — it is a must-have Backend skill you haven't covered yet."
    },
    "bias_fairness_statement": {
      "version": "bfs-0.3",
      "text": "This Employability Score is an estimate of your current readiness … (§4.1)"
    },
    "cv_source": {
      "cv_id": 482,
      "analyzed_at": "2026-12-11T18:20:00Z"
    },
    "is_stale": false,
    "formula_version": "readiness-0.3",
    "generated_at": "2026-12-11T19:50:00Z"
  }
}
```

**Field notes:**
- الـ `"…"` في `skill_name` معناها الاسم بييجي من `skills.csv`.
- `generated_at` (ISO-8601 UTC) هو وقت **حساب** الـ score. في حالة الـ stale result بيفضل الوقت الأصلي.
- `cv_source` (D-C15): الـ CV analysis اللي `components.cv_score` طالع منها (`cv_id` ووقت انتهاء التحليل `analyzed_at` بـ UTC)، عشان الواجهة تقدر تقول "من الـ CV اللي اتحلل يوم …" من غير ما تحسب حاجة. القيمة `null` لما الـ backend مايعرفش مصدر الـ score. الـ engine بيعرضه زي ما جاله، ومابيستخدمهوش في الحساب، و`analyzed_at` لازم يكون timezone-aware (لو لأ: 500 `InvalidDataError` زي `generated_at`).
- `score_type` ∈ `rule_based` · `hybrid_ml`. القيمة التانية متحجزة للمستقبل ومحتاجة SUP-1 وSUP-2.
- `ml_component` ∈ `not_deployed` · `active`.
- **مابيتعرضش للواجهة:** الأوزان، والـ Σ values، والـ raw floats، وأي تفاصيل عن الـ model. كل ده موجود في الـ docs وفي الـ DB، والواجهة مش محتاجاه.
- لو `skill_gaps` فاضية: `next_action` بيبقى `{"type": "maintain", "message": "…"}`.

### 5.3 Stale fallback

لو الحساب فشل بعد ما كل الـ preconditions عدّت (exception أو dependency واقع)، وفيه score محفوظ قبل كده لنفس الطالب ونفس الـ track: بنرجّع **200** بنفس الـ body بتاع الـ score القديم، مع `"is_stale": true` والـ `generated_at` الأصلي. ولو مفيش score قديم، بنرجّع **503 `READINESS_UNAVAILABLE`**.

### 5.4 Error responses

**(1) Missing assessment — 409**
```json
{
  "success": false,
  "error": {
    "code": "NO_ASSESSMENT",
    "message": "Complete the diagnostic assessment for this track to see your Employability Score.",
    "details": {"track_id": "backend", "missing_prerequisites": ["assessment"], "next_step": "start_assessment"}
  }
}
```

**(2) Missing CV score — 409** (الـ assessment متعمل، والـ CV بس هو الناقص)
```json
{
  "success": false,
  "error": {
    "code": "NO_CV_SCORE",
    "message": "Upload your CV so we can analyze it — your Employability Score appears after that.",
    "details": {"track_id": "backend", "missing_prerequisites": ["cv"], "next_step": "upload_cv"}
  }
}
```

لو الاتنين ناقصين، الـ code بيبقى `NO_ASSESSMENT`، و`missing_prerequisites` بتبقى `["assessment", "cv"]` (D-C10).

**(3) Missing track — 409**
```json
{
  "success": false,
  "error": {
    "code": "TRACK_SELECTION_REQUIRED",
    "message": "Pick a track first — or keep exploring. Your Employability Score is calculated for a specific track.",
    "details": {"missing_prerequisites": ["track"], "next_step": "choose_or_explore_track"}
  }
}
```

**(4) Missing skill data — 409**
```json
{
  "success": false,
  "error": {
    "code": "NO_SKILL_DATA",
    "message": "We don't have any skill data for you yet. This usually updates shortly after your CV and assessment are processed.",
    "details": {"track_id": "backend", "missing_prerequisites": ["skill_data"], "next_step": "retry_later"}
  }
}
```

**(5a) Unknown track — 404**
```json
{
  "success": false,
  "error": {
    "code": "TRACK_NOT_FOUND",
    "message": "This track doesn't exist.",
    "details": {"track_id": "quantum"}
  }
}
```

**(5b) Track exists but has no requirements yet — 409**
```json
{
  "success": false,
  "error": {
    "code": "TRACK_NOT_SUPPORTED",
    "message": "Employability Scores aren't available for this track yet. You can still use your roadmap and mentor.",
    "details": {"track_id": "ui_ux_engineering", "next_step": "choose_or_explore_track"}
  }
}
```

**(6) Unavailable — 503**
```json
{
  "success": false,
  "error": {
    "code": "READINESS_UNAVAILABLE",
    "message": "We couldn't calculate your score right now. Please try again in a few minutes.",
    "details": {}
  }
}
```

`next_step` ∈ `start_assessment` · `upload_cv` · `choose_or_explore_track` · `retry_later` — دي قيم ثابتة، والواجهة بتعمل map ليها على زرار أو شاشة.

---

## 6. General Employability — ML architecture & the master-spec conflict

### 6.1 التعارض

| | Master spec (§4.4، §6) | Implementation Plan (M4) | v0.2 |
|---|---|---|---|
| General Employability | **Random Forest classifier** متدرب على Kaggle College Student Placement Factors | معادلة rule-based في الشهر ده، والـ RF "لو فضل وقت" | `0.40·SC + 0.30·CV + 0.30·AS` كأنها هي الـ General |
| Logistic Regression | baseline للمقارنة بس | — | — |
| Role Fit | rule-based | rule-based | rule-based ✅ |
| Final | 0.70·General + 0.30·RoleFit | نفسه | نفسه ✅ |

**المشكلة:** v0.2 كانت بتحسب الـ General بمعادلة، وده مكانه في الـ master spec المفروض يبقى ML model. المعادلة **مش** هي الـ Random Forest، وممنوع تتقدّم في التقرير أو الـ demo على إنها هو.

### 6.2 الـ Architecture المقترحة

```
                    ┌─────────────────────────────┐
 student data  ───▶ │ general_rule_based (§2.3)   │──┐   ← this build
                    └─────────────────────────────┘  │
                    ┌─────────────────────────────┐  ├─▶ general ─┐
 ML features   ───▶ │ general_ml (Random Forest)  │──┘            │
                    │ status: not_deployed        │    (selected  ├─▶ final = 0.70·general + 0.30·role_fit
                    └─────────────────────────────┘    by config) │
 skills+demand ───▶   role_fit (§2.4) ──────────────────────────────┘
```

- الاتنين بيبقوا components **منفصلين**، وبيطلعوا نفس الـ range (0–100).
- فيه config واحد (`GENERAL_SOURCE = rule_based | ml`) بيحدد أنهي واحد يدخل في الـ Final، والـ output بيقول ده صريح في `score_type` و`general_model`.
- **في الـ build ده:** `GENERAL_SOURCE = rule_based`، و`ml_component = not_deployed`. ده ⚖️ **SUP-1**.
- الـ "rule-based" هنا معناه **transparent rule-based score**. ده مختلف عن **Logistic Regression baseline** اللي الـ master spec بيستخدمه لتقييم الـ RF. مفهومين مختلفين، ومش لازم الأسماء تتلخبط.

### 6.3 الـ Random Forest: نتائج التجربة ومتطلبات استخدامه

**الـ features الموجودة في Kaggle dataset:**

تم فحص ملف CSV وتشغيل التجربة الفعلية. أسماء الـ features ومجموعات البيانات التي تم اختبارها موضحة في §6.5. الجدول التالي يوضح مدى إمكانية جمع كل feature داخل Ma3aya، وليس مجرد وجوده في Kaggle.

| Kaggle feature | إمكانية جمعه في Ma3aya؟ | ملاحظات |
|---|---|---|
| IQ | ❌ | مستبعد من كل feature sets. لا يُنصح بجمعه لأسباب أخلاقية، وليس actionable للطالب. |
| CGPA | ⚠️ بموافقة | اختُبر فقط في `ma3aya_plus_cgpa`. يحتاج field واضحًا في onboarding وconsent، مع الانتباه لاختلاف الـ scales. |
| Previous semester result | ❌ حاليًا | غير متاح ضمن البيانات الحالية. |
| Academic performance rating | ❌ حاليًا | لا يوجد مصدر واضح لجمعه. |
| Internship experience | ⚠️ ممكن من CV | اختُبر في `ma3aya_feasible` و`ma3aya_plus_cgpa`، لكن استخراج هذه المعلومة من CV يحتاج دعمًا من Nayera وتحديث CV schema. |
| Extracurricular score | ❌ حاليًا | لا يوجد مصدر موثوق لجمعه. |
| Communication skills | ❌ حاليًا | Interview Simulator مؤجل. |
| Projects completed | ⚠️ ممكن من CV | اختُبر كعدد للمشروعات في `ma3aya_feasible` و`ma3aya_plus_cgpa`، ويحتاج دعمًا من Nayera. |
| Placement (label) | — | هو الـ target في Kaggle، وليس احتمال توظيف حقيقيًا يُعرض للطالب. |

**نتيجة التجربة بالنسبة إلى Ma3aya:** مجموعة `ma3aya_feasible`، التي تعتمد على internship experience وprojects completed، حققت نتائج محدودة مقارنةً بمجموعة features الكاملة. يجب تفسير النتائج باعتبارها offline evaluation على dataset اصطناعية، وليس دليلًا على صلاحية التنبؤ بتوظيف طلاب Ma3aya أو سوق العمل المصري. التفاصيل والمقاييس والقيود موضحة في §6.5.

**القرارات والخطوات المطلوبة قبل أي استخدام داخل Ma3aya:**

1. ⚖️ **SUP-2:** موافقة المشرف على feature subset الذي يمكن جمعه واستخدامه، مع استبعاد IQ. ويظل جمع CGPA مشروطًا بموافقة واضحة وتوحيد طريقة التعامل مع اختلاف الـ scales.
2. تحديد مصدر جمع internship experience وprojects completed، وتنسيق أي تعديلات مطلوبة في onboarding مع Mayada وفي CV schema مع Nayera. لا تُعتبر هذه البيانات متاحة في النظام لمجرد اختبارها على Kaggle.
3. تقييم النموذج مستقبلًا على بيانات مناسبة ومصرّح باستخدامها من Ma3aya، مع المقارنة بـ Logistic Regression وmajority baseline، وعدم الاعتماد على accuracy وحدها.
4. إذا تقرر استخدام classifier داخل `general_ml`، يجب اعتماد طريقة واضحة لتحويل مخرجاته إلى score في نطاق 0–100، مع توضيح أن هذا score ليس احتمال توظيف موثوقًا.
5. ⚖️ **SUP-3:** قرار المشرف بشأن استخدام `general_ml` داخل Final أو إبقائه evaluation artifact فقط ما زال معلقًا. حاليًا `ml_component = not_deployed`.

### 6.4 الخيارات قدام المشرف

| Option | الوصف | Pros | Cons |
|---|---|---|---|
| **A** (مقترح للـ build ده) | Final يستخدم `general_rule_based`. والـ RF يتدرب offline على Kaggle كـ evaluation artifact بس، لو الوقت سمح | شفاف، وقابل للتنفيذ في الوقت المتاح، ومتوافق مع الـ Implementation Plan | بيخالف master §4.4 في الـ build ده → محتاج SUP-1، ويتوثق كـ deviation مؤقت |
| **B** (مطابق للـ spec) | Final يستخدم `general_ml` | مطابق للـ spec | محتاج features مش بنجمعها، وشغل onboarding وCV جديد، ومش ممكن في الـ 4 أسابيع |
| **C** | Blend بين `general_ml` و`general_rule_based` | — | **مش مقترح:** هيحتاج وزن blend مالوش أي أساس من البيانات |

---

### 6.5 Offline experiment results (Merna, run 2026-12-20, protocol v3)

The experiment was run using `ml_experiment/rf_experiment.py` on `college_student_placement_dataset.csv`: 10,000 rows, 0 rows dropped for missing values, and an overall positive (`Placement`) rate of 16.6% (0.1659). IQ is excluded from all feature sets. `College_ID` is an identifier and is never used as a feature.

Environment: Python 3.14.6, scikit-learn 1.9.1, NumPy 2.5.5, pandas 3.1.2. Random seed: 42. Logistic Regression and Random Forest use `class_weight='balanced'`.

The protocol reports stratified 5-fold CV over the full dataset and one stratified 80/20 hold-out split (8,000 train rows / 2,000 test rows). The CV and hold-out results are two evaluation procedures on the same source dataset, not independent external validation. In particular, the CV runs include rows that also appear in the later hold-out test partition. The hold-out is therefore a secondary split check, not an untouched external test set.

**Full report:** `ml_experiment/report/rf_report.md`  
**Machine-readable results:** `ml_experiment/report/rf_results.json`

#### Primary metric: PR-AUC (5-fold stratified CV, mean ± std)

The no-skill baseline is the positive-class rate (approximately 0.166). Lift is PR-AUC divided by that baseline.

| Feature set | Model | PR-AUC | Lift |
|---|---|---:|---:|
| all_except_iq (7 features) | Logistic Regression | 0.659 ± 0.012 | 3.97× |
| all_except_iq | Random Forest | 0.774 ± 0.010 | 4.67× |
| ma3aya_feasible (internship + projects) | Logistic Regression | 0.233 ± 0.014 | 1.41× |
| ma3aya_feasible | Random Forest | 0.230 ± 0.007 | 1.38× |
| ma3aya_plus_cgpa | Logistic Regression | 0.409 ± 0.031 | 2.46× |
| ma3aya_plus_cgpa | Random Forest | 0.369 ± 0.026 | 2.23× |

The `majority_class` baseline has PR-AUC 0.166 for all feature sets.

#### Secondary check: one stratified hold-out split

The hold-out contains 2,000 rows. These are single-split results; no standard deviation is reported.

| Feature set | Model | PR-AUC | ROC-AUC | Accuracy | Precision | Recall | F1 |
|---|---|---:|---:|---:|---:|---:|---:|
| all_except_iq | majority_class | 0.166 | 0.500 | 0.834 | 0.000 | 0.000 | 0.000 |
| all_except_iq | Logistic Regression | 0.664 | 0.883 | 0.794 | 0.435 | 0.798 | 0.563 |
| all_except_iq | Random Forest | 0.785 | 0.928 | 0.890 | 0.700 | 0.590 | 0.641 |
| ma3aya_feasible | majority_class | 0.166 | 0.500 | 0.834 | 0.000 | 0.000 | 0.000 |
| ma3aya_feasible | Logistic Regression | 0.226 | 0.657 | 0.556 | 0.227 | 0.696 | 0.342 |
| ma3aya_feasible | Random Forest | 0.237 | 0.674 | 0.466 | 0.232 | 0.958 | 0.373 |
| ma3aya_plus_cgpa | majority_class | 0.166 | 0.500 | 0.834 | 0.000 | 0.000 | 0.000 |
| ma3aya_plus_cgpa | Logistic Regression | 0.417 | 0.807 | 0.732 | 0.359 | 0.783 | 0.492 |
| ma3aya_plus_cgpa | Random Forest | 0.358 | 0.778 | 0.774 | 0.379 | 0.563 | 0.453 |

#### Interpretation

1. With the broader `all_except_iq` feature set, Random Forest has the strongest measured result (CV PR-AUC 0.774; hold-out PR-AUC 0.785).
2. With currently feasible Ma3aya features (`Internship_Experience` and `Projects_Completed`), performance is weak: CV PR-AUC is 0.230-0.233 and hold-out PR-AUC is 0.226-0.237, compared with a baseline of approximately 0.166. Random Forest does not outperform Logistic Regression in CV; its hold-out PR-AUC advantage is small.
3. Adding CGPA improves measured PR-AUC on this dataset: CV results are 0.409 for Logistic Regression and 0.369 for Random Forest; hold-out results are 0.417 and 0.358 respectively. This is evidence about this dataset only, not proof of validity for Ma3aya students.
4. Threshold-dependent metrics must be interpreted cautiously. For `ma3aya_feasible`, Random Forest recall is 0.958 but precision is 0.232 and accuracy is 0.466, below the majority baseline accuracy of 0.834. F1 alone would give a misleading impression.
5. Hold-out permutation importance for `ma3aya_feasible` attributes the measured importance to `Projects_Completed` (mean F1 drop 0.101); `Internship_Experience` has mean importance 0.000. For `all_except_iq`, the largest values are `Communication_Skills` (0.278), `CGPA` (0.219), and `Projects_Completed` (0.131). Permutation-importance standard deviations describe variability across 10 repeats on this one hold-out split; they are not confidence intervals.

**Limitations:** The Kaggle dataset is synthetic and does not represent Egyptian students or the Egyptian job market. Its `Placement` label definition and collection method are not documented here. CV standard deviations describe fold-to-fold variation on this dataset, not uncertainty about real students. The experiment does not establish real-world predictive validity or group fairness.

#### Implications for supervisor decisions (proposals only; not approvals)

- **SUP-1 (Option A):** The weak signal from currently feasible features, together with the synthetic dataset limitation, supports caution about putting an ML model into a student-facing score. The experiment does not approve the proposed rule-based deviation; supervisor approval remains required.
- **SUP-2:** CGPA materially improves the measured results on this synthetic dataset. Whether to collect or use it remains a supervisor decision, including consideration of fairness, relevance, and compatibility with the Egyptian university context.
- **SUP-3:** The experiment remains an offline evaluation artifact. It does not justify deploying `general_ml` or including it in the Final score.
- **SUP-7:** The experiment is documented as an offline evaluation on the available synthetic dataset; no claim is made that it represents real placement outcomes.


## 7. Track taxonomy & extensibility

- الـ 5 tracks الحالية (`backend`، `frontend`، `data_ai`، `mobile`، `devops_cloud`) هي **seed data في v1**، مش limitation ثابت. الـ master spec §4.2 بيقول إن فيه 12 track في الـ seed list، وإن الـ taxonomy مفتوحة وتتوسع كـ data من غير ما الكود يتغير.
- **الـ engine ممنوع يعمل hard-code لأي career_code.** أي track بيتقرا من `careers` و`career_required_skills`.
- لو اتضاف track جديد (زي `ui_ux_engineering`) من غير requirements، بيرجع `409 TRACK_NOT_SUPPORTED`، ولما الـ requirements تتضاف بيشتغل لوحده من غير أي تعديل في الكود.
- لو اتضاف track من غير assessment questions، الطالب عمره ما هيكمّل الـ assessment ليه، فهيرجع `NO_ASSESSMENT`. ⚠️ لازم Aya تضمن إن أي track بيتعمله activate يبقى ليه requirements **وأسئلة**. مقترح: نضيف check في `load_taxonomy.py`.
- **"Not sure yet":** الـ `track_id = null` بيرجع `409 TRACK_SELECTION_REQUIRED` مع `next_step: choose_or_explore_track`. الـ Specialization Discovery Engine (master §4.2) مش في الـ build ده، فالواجهة بتوديه على اختيار الـ track.

---

## 8. Consistency review — اللي اتراجع واتصلح

| # | المشكلة | الحالة |
|---|---|---|
| 1 | General = formula ولا RF؟ (master §4.4) | ✅ اتفصلوا (§6) · ⚖️ SUP-1 |
| 2 | التقريب الوسطي في v0.2 (§1.1 مقابل §2) | ✅ اتصلح (C3) |
| 3 | `max_points = 18` ثابت | ✅ بقى بيتحسب من الـ attempt (C5) |
| 4 | الـ alternative group مالوش مثال | ✅ Example D |
| 5 | `500` لـ track من غير requirements، وده بيتعارض مع إن الـ taxonomy مفتوحة | ✅ بقى `409 TRACK_NOT_SUPPORTED` |
| 6 | `NO_SKILL_DATA` مش واضح | ✅ اتعرّف (§1.4) · ⚠️ بيعتمد على Q3 |
| 7 | Assessment لـ track مختلف | ✅ بيرجّع `NO_ASSESSMENT` (E8) |
| 8 | `track_id` maps to the string `career_code` (not an integer); the API query parameter is `trackId`. | Confirmed in D-C11: `career_code` is a string and `trackId` is the query parameter. |
| 9 | ترتيب الـ gaps مختلف عن Skill Gap priority formula (master §4.2) | ⚠️ D-P5 |
| 10 | "baseline" ممكن يتلخبط مع Logistic Regression baseline | ✅ اتوضح (§6.2) |
| 11 | Double counting | ✅ متوثق (L5) · قرار التخفيف pending (D-P6) |
| 12 | الـ tie-breaking في الترتيب مش معرّف | ✅ (§0، §2.6) |
| 13 | الـ master spec بيقول CV بس للـ cold start، والـ assessment بقى شرط كمان | ✅ أشد من الـ spec بس مش متعارض معاه. الـ student مش محجوب (§1.2). مقترح نبلّغ المشرف |
| 15 | الـ Test Plan/UCD: الـ assessment "only when no CV" (TC7)، وده بيخلّي TC15 يفشل | ✅ اتحل بـ D-C6 (v0.3.1) · ⚖️ SUP-4 |
| 14 | `level` برة الـ range | ✅ `500 INTERNAL_ERROR`، من غير clamp |

---

## 9. Decision log

### ✅ Confirmed
| ID | القرار |
|---|---|
| D-C1 | الـ assessment شرط · `409 NO_ASSESSMENT` · مفيش إعادة توزيع للأوزان · مفيش صفر للـ assessment الناقص · الطالب مش محجوب عن باقي الـ features (Q4) |
| D-C2 | α = 0.70 · β = 0.30 (master §4.4) |
| D-C3 | الصيغة الإلزامية "Employability Score: X/100"، ومفيش أي ادعاء باحتمالية توظيف (master §4.4 و§11) |
| D-C4 | الـ Role Fit rule-based (master §4.4) |
| D-C5 | الـ Error envelope `{success, error: {code, message, details}}` (master §9) |
| D-C14 | (v0.3.8) **مستوى الإعلان (seniority):** بيتحدد من سنين الخبرة المكتوبة في الإعلان لو موجودة (الخبرة الكلية: أكبر رقم مذكور، والحد الأدنى بتاعه لو كان range): 0–2 سنة junior، و3–4 mid، و5+ senior. ولو مش مكتوبة، بيتحدد من العنوان. الفريق وافق في 2026-12-16. **تعديل (Merna، 2026-12-21، C24):** لو العنوان فيه Senior أو Sr. أو Lead أو Principal، الإعلان senior على طول، وسنين الخبرة بتحدد المستوى بس لما العنوان مايقولش. السبب إن الـ demand لازم يعكس الوظايف اللي متخرج جديد يقدر يقدّم عليها، و"Senior X, 3+ years" مش منهم (`compute_demand.effective_level`) |
| D-C16 | (v0.3.8) **النصوص العربي:** الواجهة هي اللي بتعرضها من `docs/readiness/messages_catalog.json` حسب `code`/`type`/الـ fields، والـ `message` الإنجليزي fallback (نفس D11 بتاع الـ CV)، فمفيش اختيار لغة في الـ API. الصيغة محايدة (مفيش أمر ولا مضارع للمخاطَب). والـ label يتعرض LTR. Merna، 2026-12-21 |
| D-C17 | **الـ aliases اللي `list_only` في إعلانات الوظايف** (v11، Ethar، واتوافق عليه 2026-12-23): `raw_skills_text` عبارة عن قايمة متطلبات مفصولة بـ `;`، فكل عنصر بيتعامل كعنصر في قايمة، والـ `list_only` بيتطابق فيه مهما كان طوله. ده **مختلف عن الـ CV Analyzer**، اللي مابيطابقهوش غير في عناصر قصيرة (≤ 4 كلمات تقريبًا). على v11 الفرق ده حوالي 58 مهارة في 47 إعلان جاية من عناصر أطول من 5 كلمات، وأغلبها مطابقات صحيحة، زي "networking concepts (TCP/IP, routing, DNS…)". مالوش أثر على أي score لأن الـ demand على الـ default (SUP-8)، **ويتراجع لما الـ demand يتفعّل** |
| D-C18 | (v0.3.8) **إعلانات من غير مهارات، والـ Full-Stack** (Merna، والفريق وافق 2026-12-24): (1) الإعلان اللي `required_skills` بتاعه فاضي بيتشال قبل فلتر الـ seniority وقبل حد الـ 3 لكل شركة، فمابيتحسبش في عدد إعلانات الـ track ولا بياخد مكان شركة، لأنه مافيهوش دليل على أي مهارة، ولو اتحسب هيقلل كل نسب الـ track (`compute_demand.has_skills`). على v11 فيه إعلانين كده، والاتنين كانوا برة أصلًا (واحد `unknown` وواحد senior)، فمفيش رقم اتغيّر. (2) إعلانات الـ Full-Stack (4 من الـ 8 `unknown` في v11، اتنين منهم بس junior/mid) **تفضل برة** في الإصدار ده: مفيش track ليها في الـ taxonomy، وحسابها في backend وfrontend مع بعض بيعدّ الإعلان مرتين. يتراجع الترم الجاي لو اتعمل track Full-Stack. (3) فلتر الـ seniority (D-C13 وD-C14) اتأكد تاني. |
| D-C19 | (v0.3.8) **مهارات الـ CV في الـ Skill Gap والـ Roadmap** (Salma لاحظت، وMerna وافقت 2026-12-25): الـ Gap والـ Roadmap كانوا بيقروا `student_skills.level` بس، ومش شايفين الـ CV، فكانوا بيعارضوا الـ Readiness. **القرار:** الـ Gap والـ Roadmap ياخدوا الأعلى بين `student_skills.level` (اللي فيه `assessment_level` و`roadmap_level`) و`cv_level` من `latest_cv_skills`، يعني نفس الـ analysis بتاعة الـ Readiness (C23)، وأقصاه 2. الـ `roadmap_level` **يفضل** في الـ Gap والـ Roadmap عشان الطالب اللي خلّص خطوة مايتعلمهاش تاني، ومايدخلش في الـ Readiness (D-C8 زي ما هو). التنفيذ في PR منفصل، ومعاه tests وDocker test. |
| D-C20 | (v0.3.8) **بيانات الطلاب والبحث** (Merna، 2026-12-25): الـ research consent (FR-01) اتأجّل للترم الجاي، ومعاه export البيانات وحذف الحساب. **ولحد ما الـ consent يتعمل، ممنوع استخدام بيانات أي طالب (CVs، أو إجابات، أو scores) في بحث أو تقييم أو تدريب model.** البيانات بتتستخدم بس عشان تطلّع للطالب نتايجه هو. الـ RF متدرّب على بيانات synthetic، وتقييمات الـ CV Analyzer اتعملت بره السيستم، والـ repo فيه أرقام بس. |
| D-C13 | (v0.3.8) **فلترة إعلانات الـ demand:** الـ demand بيتحسب من إعلانات entry وjunior وmid بس (الـ senior والـ unspecified مستبعدين)، وبحد أقصى 3 إعلانات لكل شركة في الـ track (الأحدث). وحد الـ 30 إعلان (D-C9) بيتحسب **بعد** الفلترين. الفريق وافق في 2026-12-16 |
| D-C12 | (v0.3.8) **N1:** الـ CV analysis اللي اتقرا جزء منه بيخلص DONE بـ partial evaluation، مش FAILED، ومن غير overall score. والـ readiness بياخد الـ `cv_score` و`cv_source` ومهارات الـ CV كلهم من آخر analysis فيه overall score مش null (C23) |
| D-C11 | (v0.3.8) **U-1 لـ U-4 (Mayada):** U-1: مااختارش track ← `409 TRACK_SELECTION_REQUIRED`، والـ track مش موجود ← `404 TRACK_NOT_FOUND`، وموجود بس inactive ← `409 TRACK_NOT_SUPPORTED`. U-2: `missing_prerequisites` فيها أسماء (`track`، `assessment`، `cv`، `skill_data`)، والـ action في `next_step` بس. U-3: الـ details الفاضية `{}` مش `null`، في كل الـ API. U-4: `track_id` في الـ details لما يكون معروف |
| D-C10 | (v0.3.7) ترتيب الـ preconditions: track، بعده assessment، بعده CV، بعده skill data. ولو أكتر من حاجة ناقصة، الـ code بيبقى بتاع أول واحدة، و`missing_prerequisites` بتجمعهم كلهم |
| D-C9 | (v0.3.5) الـ demand = نسبة إعلانات الـ track اللي بتطلب المهارة (0–1). الـ track بيفضل على الـ default لحد ما يوصل 30 إعلان، وبعدها كل مهاراته بتتملا مرة واحدة. وأول ما الـ demand الحقيقي يتستخدم، الـ Bias Statement بياخد version جديد |
| D-C8 | (v0.3.4) **Q9:** تقدّم الـ roadmap مش بيرفع الـ Employability Score. المصادر هي `cv_level` و`assessment_level` بس |
| D-C7 | (v0.3.3) لو الطالب لسه مااختارش track: **`409 TRACK_SELECTION_REQUIRED`**. ولو الـ track مش موجود: `404 TRACK_NOT_FOUND`. ولو مش active أو مالوش requirements: `409 TRACK_NOT_SUPPORTED` |
| D-C6 | (v0.3.1) الـ Diagnostic Assessment بيتعرض على كل الطلاب، حتى اللي رافعين CV. Option (أ) لـ T-1 |

### 🟡 Provisional (قابل للتغيير، ومتوثق كده)
| ID | القرار |
|---|---|
| D-P1 | أوزان الـ General: 0.40 / 0.30 / 0.30. **Provisional initial weights**، مش research-derived. المشرفة وافقت عليها كـ defaults، والظبط بتقييم الخبراء اتأجل للترم الجاي (SUP-6، `validation_plan.md`) |
| D-P2 → ✅ | `requirement_type` → 3 / 2 / 1. Aya أكدتها في 2026-12-15 |
| D-P3 | الـ default demand: 1.0 / 0.6 / 0.3. بيفضل لحد ما الـ track يوصل 30 إعلان (D-C9) |
| D-P4 | الـ level scale والـ mapping بتاعه (§1.5) (مستني Q2 وQ3) |
| D-P5 | ترتيب الـ gaps بـ `w·(1−coverage)`، لحد ما يتربط بالـ Skill Gap API |
| D-P6 | Double counting متوثق ومش متعالج. البدائل: SkillCoverage من الـ CV skills بس، أو تقليل وزن الـ assessment. القرار عند Merna بعد Q2 وQ3 |
| D-P7 | Half-up rounding، وthresholds الـ strengths/gaps (0.5، max 5) |
| D-P8 → ✅ | `TRACK_NOT_SUPPORTED` (409) و`TRACK_NOT_FOUND` (404) اتأكدوا (D-C11). و`READINESS_UNAVAILABLE` (503) فضل زي ما هو |

### ⏳ Pending team confirmation — مفيش أي رد اتفرض
| ID | السؤال | لمين |
|---|---|---|
| Q1 ✅ | الأوزان 3/2/1: Aya وافقت | Aya |
| Q2 | الـ CV Analyzer بيطلّع level من 0 لـ 3، ولا presence بس (موجودة/مش موجودة)؟ | Nayera |
| Q3 | الإجابات الخام للـ assessment بتتخزن؟ والـ StudentSkill بيتعمل منها؟ وبيكتب `level 0` للإجابات الغلط؟ | Mayada |
| Q5 ✅ | اتجاوب (D-C11): الـ codes والـ details زي §5.1 و§5.4، و`trackId` = `career_code` | Mayada |
| Q6 ✅ | اتجاوب في البيانات الجديدة: الـ validator بقى بيتأكد من `is_active`، وإن كل track active ليه requirements وmust_have و10 أسئلة، وإن أعضاء الـ group ليهم نفس الـ type والـ target_level | Aya |
| Q8 ✅ | الـ demand = نسبة الإعلانات من 0 لـ 1، والـ DDL بتاع Aya بقى `NUMERIC(4,3)` بـ CHECK من 0 لـ 1 | Aya + Merna |
| Q7 | الـ CV schema يقدر يطلّع internship experience وعدد المشاريع؟ (لو SUP-2 اتوافق عليه بس) | Nayera |

### ⚖️ Requires supervisor approval

رد المشرفة (2026-12-21، شفهي، على ملف الأسئلة): SUP-1 وSUP-4 وSUP-6 ✅ اتوافق عليهم. SUP-5 وSUP-6 مطلوب **تنفيذهم الترم ده**. وسألت إيه اللي محتاج داتا حقيقية أو تقييم من شركات، وده اتجاوب بـ `docs/readiness/validation_plan.md`. SUP-2 وSUP-3 وSUP-7 وSUP-8 ⏸ **اتأجلوا** (رد المشرفة، 2026-12-21). لحد ما يتحسموا، الـ build ده بيفضل على حاله: مفيش CGPA بيتجمع، والـ RF evaluation artifact بس ومش داخل في الـ score، والتجربة بتتقدّم على إنها على بيانات synthetic، والـ demand على الـ default.

| ID | القرار |
|---|---|
| SUP-1 ✅ | **اتوافق (2026-12-21).** استخدام `general_rule_based` بدل الـ Random Forest في الـ Final للـ build ده (Option A)، كـ deviation مؤقت ومتوثق من master §4.4 و§6 |
| SUP-2 ⏸ | **اتأجل (2026-12-21).** الـ feature subset للـ RF: هل نجمع CGPA وغيره؟ وتأكيد استبعاد IQ |
| SUP-3 ⏸ | **اتأجل (2026-12-21).** هل `general_ml` يدخل في الـ Final بعد التقييم، ولا يفضل evaluation artifact؟ |
| SUP-4 ✅ | **اتوافق (2026-12-21).** الـ assessment بقى شرط للـ score **ومتعرض على كل الطلاب** (D-C6). الـ master spec §5 بيقول "Onboarding diagnostic assessment for students with no CV yet"، فده توسيع للـ flow بتاعه ومحتاج موافقة المشرف أو على الأقل إبلاغه |
| SUP-5 🔁✅ | **اتغيّر (2026-12-21): الـ OCR يتعمل الترم ده، مش يتأجل. واتنفّذ في PR #8، واتدمج في `integration/readiness` (2026-12-24) بعد ما الـ tests عدّت في Docker (366 passed، وTesseract 5.5.0):** OCR للـ PDF المتصوّر ولصور PNG/JPG، وD20 (الـ Spelling بيتحسب على الكلمات اللي ثقتها ≥ 80 بس، من غير rescale. الحد كان 85 واتغيّر لـ 80 بعد تقييم E5 (D30))، وD21 (`ocr_low_quality` → `DONE` + `partial`). الـ readiness بيتخطى الـ analysis الـ partial (D-C12). التعديل على الـ master spec اتسجّل في `docs/master_spec_amendments.md` (A1). ده في الـ CV Analyzer (Nayera). والشرط عشان مايأثرش على الـ readiness: أخطاء الـ OCR ماتتحسبش على الطالب في معيار الـ Spelling (قرار rubric بين Nayera وMerna)، والـ CV score يفضل من 0 لـ 100 |
| SUP-6 ✅⏸ | **اتوافق كـ defaults (2026-12-21). وتقييم الخبراء وظبط الأوزان اتأجلوا للترم الجاي (قرار Merna، 2026-12-21، ومحتاج تأكيد المشرفة لأنها كانت طالباه الترم ده).** الأوزان (0.40/0.30/0.30 و3/2/1) تفضل provisional (D-P1) لحد ما تتظبط بتقييم الخبراء في `validation_plan.md`، وبقاعدة القرار اللي فيه |
| SUP-7 ⏸ | **اتأجل (2026-12-21).** الـ dataset اللي في الـ master spec طلع synthetic (§4.2 L3، §6.5): الـ RF يتقدّم في التقرير كتجربة offline على بيانات synthetic، ومن غير ما ندوّر على dataset تاني في الإصدار ده |
| SUP-8 ⏸ | **اتأجل (2026-12-21).** الـ demand من السوق: بعد D-C13 وD-C14 (المعدّل)، كل الـ tracks أقل من 30 إعلان (من 117 إعلان في v9: devops_cloud 11، data_ai 7، backend 4، frontend 3، mobile 2). نفضل على الـ default demand في الإصدار ده ونوثّقه (L4)، ولا نخفّف فلتر الـ seniority؟ |

---

## 10. Implementation blockers

| # | الـ Blocker | بيوقّف إيه | Severity |
|---|---|---|---|
| B1 | Q3: شكل تخزين الـ assessment | حساب الـ `assessment_score` وتعريف `NO_SKILL_DATA` | 🔴 بيوقّف التكامل (مش بيوقّف المكتبة) |
| B2 | Q2: الـ CV بيطلّع levels ولا presence | الـ `student_skills` من الـ CV، وبالتالي الـ skill_coverage | 🔴 بيوقّف التكامل |
| B3 ✅ | Q5: اتحل (D-C11) | — | ✅ |
| B4 | SUP-1 | إن الـ score يتقدّم في التقرير أو الـ demo على إنه "Employability Engine" مطابق للـ spec | 🟠 بيوقّف التسليم النهائي، مش الكود |
| B5 | Q1: الأوزان | مفيش. شغالين بالـ provisional | 🟢 |
| B6 | Real demand data (الأسبوع 3) | مفيش. شغالين بالـ default | 🟢 |
| B7 | Offline RF experiment على Kaggle CSV | تم تنفيذ التجربة ومقارنة feature sets وتوثيق النتائج في §6.5؛ اعتماد features أو deployment ما زال مشروطًا بـ SUP-2 وSUP-3 | 🟢 التجربة مكتملة، والقرارات معلّقة |

**المكتبة نفسها (§2 و§3) مش محجوبة.** ممكن تتبني وتتختبر بالـ fixtures من النهارده، لأنها مش معتمدة على الـ DB.

---

## 11. Implementation order — بعد ما الـ spec ده يتراجع

1. **Units & coverage:** بناء الـ units، والـ alternative groups، والـ coverage capping. Tests: Example D وproperty tests.
2. **Assessment score:** من الـ attempt، مع max points ديناميكي.
3. **Skill coverage، general_rule_based، role_fit، final:** half-up rounding. Tests: A وB وC وD (raw مع tolerance 1e-6، والـ display exact).
4. **Preconditions & error mapping:** الترتيب في §1.2، و`missing_prerequisites`. Tests: E1 لـ E8.
5. **Strengths، gaps، next_action، explanation:** حسب §2.6. Tests: الـ expected lists في §3.1.
6. **Response builder:** §5، والـ bias statement كـ versioned constant، و`score_type` و`general_model`، والـ config `GENERAL_SOURCE`.
7. **Integration adapter مع Mayada** (بعد B1 وB2 وB3): بيجيب البيانات من الـ DB ويدخّلها للـ engine، ويحفظ الـ result مع `formula_version`، وفيه الـ stale fallback وحالة الـ 503.
8. **Offline RF experiment:** تم تنفيذ notebook وLogistic Regression baseline وRandom Forest وحساب المقاييس؛ راجع §6.5. أي جمع features إضافية أو دمج `general_ml` في Final يظل مشروطًا بقراري SUP-2 وSUP-3.
