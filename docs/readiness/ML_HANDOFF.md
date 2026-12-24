# Ma3aya.AI — جزء الـ ML / Readiness: ملف استكمال

> **آخر تحديث:** 2026-12-21 · **المالكة:** Merna (ML / Readiness) · **المرجع:** `docs/readiness/readiness_spec.md` v0.3.8
>
> الملف ده لأي حد (أو أي AI) هيكمّل جزء الـ ML من الـ repo ده. لو فيه تعارض بينه وبين الـ spec، الـ spec هو الصح.

## 0. قواعد الشغل

- ماتقولش إن حاجة شغالة غير لما تشغّل الـ checks بتاعتها. وقول إيه اللي اتشغل وإيه اللي لأ.
- ماتألفش أرقام ولا ردود من الفريق. أي رقم في تقرير لازم يكون طالع من تشغيل حقيقي.
- ماتدرّبش ولا تعمل deploy لـ Random Forest على features Ma3aya مابيجمعهاش. الـ RF هنا **evaluation artifact** بس.
- أي تغيير في معادلة أو في الـ contract: حدّث الـ spec (change log + decision log) والـ tests في نفس الـ PR.
- أي قرار بيغيّر الـ master spec يتعلّم **⚖️ SUP** ويستنى المشرفة.
- ملفات الإعلانات (`job_postings_*.csv`) **مابتترفعش** على الـ repo بسبب شروط المصادر. وكمان `.env` وأي CV حقيقي.

## 1. فين كل حاجة في الـ repo

| الجزء | المكان |
|---|---|
| الـ engine (المعادلات، والـ preconditions، والـ response) | `app/readiness_engine/` |
| الـ route `GET /api/v1/readiness` (بيجمع البيانات بس) | `app/readiness.py` |
| تحويل صفوف الـ DB لـ input الـ engine | `app/readiness_inputs.py` |
| الـ golden tests (الأمثلة A–D، والـ invariants، والـ error bodies) | `tests/readiness_engine/` |
| tests الـ mapping والـ journey | `tests/test_readiness_inputs.py`، `tests/test_readiness_journey.py` |
| أداة الـ demand (D-C9، D-C13) | `scripts/readiness/compute_demand.py` |
| 5 طلاب demo | `scripts/readiness/demo_profiles.py` → `docs/readiness/demo_profiles.md` |
| تجربة الـ RF (offline) | `ml_experiment/` (السكريبت، والـ Colab notebook، والتقرير) |
| الـ spec والقرارات | `docs/readiness/readiness_spec.md`، `docs/readiness/DECISIONS_AND_BLOCKERS.md`، والتعديلات على الـ master spec في `docs/master_spec_amendments.md` |
| تسليم الفرونت (mock + OpenAPI + Postman) | `docs/readiness/README.md` |

## 2. التشغيل

```
python -m pytest tests/readiness_engine          # engine فقط، مش محتاج DB ولا FastAPI (116 test)
python -m pytest                                  # كله، جوه Docker (الـ backend)
python scripts/readiness/demo_profiles.py         # backend 88, frontend 67, mobile 68, devops 44, data_ai 26
python scripts/readiness/compute_demand.py POSTINGS.csv migrations/data/0005_aya_taxonomy --preview
python ml_experiment/rf_experiment.py ml_experiment/data/college_student_placement_dataset.csv
```

## 3. المعادلات (readiness-0.3)

- `coverage = min(level/target, 1)`
- `SC = 100·Σw·cov/Σw` (must 3، should 2، nice 1)
- `AS = 100·earned/max` (easy 1، medium 2، hard 3)
- `General = 0.40·SC + 0.30·CV + 0.30·AS`
- `RoleFit = 100·Σd·cov/Σd` (الـ default: 1.0 / 0.6 / 0.3)
- `Final = half_up(0.70·General + 0.30·RoleFit)` بـ Decimal

ترتيب الـ preconditions (D-C10): `TRACK_SELECTION_REQUIRED` (409) → `TRACK_NOT_FOUND` (404) → `TRACK_NOT_SUPPORTED` (409) → `NO_ASSESSMENT` → `NO_CV_SCORE` → `NO_SKILL_DATA`، والتلاتة الأخيرين بيتجمّعوا في `missing_prerequisites`.

## 4. مصدر الـ CV (D-C12، D-C15، C23)

- الـ `cv_score` و`cv_source` ومهارات الـ CV (`cv_skills.cv_level`) **كلهم من نفس الـ analysis**: آخر analysis `DONE` فيه overall score.
- الـ analysis اللي اتقرا جزء منه بيخلص `DONE` بـ `evaluation: partial` ومن غير overall score (N1)، فالـ readiness بيتخطاه.

## 5. تجربة الـ RF (بروتوكول v3، تشغيل Merna 2026-12-20)

الـ dataset synthetic (Kaggle، Sahil Islam007، MIT): 10,000 صف، 16.6% placed. IQ مستبعد. `class_weight='balanced'`. المقياس الأساسي PR-AUC (5-fold stratified CV)، والـ baseline 0.166.

| Feature set | LR PR-AUC | RF PR-AUC |
|---|---:|---:|
| all_except_iq | 0.659 ± 0.012 | 0.774 ± 0.010 |
| ma3aya_feasible (internship + projects) | 0.233 ± 0.014 | 0.230 ± 0.007 |
| ma3aya_plus_cgpa | 0.409 ± 0.031 | 0.369 ± 0.026 |

الخلاصة: بالبيانات اللي Ma3aya بيجمعها الـ signal ضعيف (حوالي 1.4× الـ baseline)، وده بيدعم SUP-1 وSUP-3 (الـ rule-based يفضل، والـ RF evaluation artifact). التفاصيل في الـ spec §6.5 و`ml_experiment/report/rf_report.md`.

## 6. الـ demand

v9 من Ethar (2026-12-21): 117 إعلان. `required_skills` فيها مهارات الـ taxonomy (56) بس، والمهارات المقترحة (35) اتنقلت لـ `unmapped_skills` ولملف `proposed_skills_demand_v9.csv`. القاعدة (D-C14 المعدّل): العنوان اللي فيه Senior/Sr./Lead/Principal/Staff يبقى senior، وإلا سنين الخبرة، وإلا العنوان. بعد فلتر D-C13: devops_cloud 11، data_ai 7، backend 4، frontend 3، mobile 2، كلهم على الـ default (SUP-8). v10 (2026-12-22): `workable-182162F720` (Staff Platform Engineer) بقى senior، فالملف والأداة متطابقين (30 إعلان بعد الفلتر). v11 (2026-12-23): الـ matching اتعاد بالـ ignore phrases، فاتغيّر 7 إعلانات (اتشالت mobile_state_nav وnodejs_express وrest_api وgit اللي كانت جاية من عبارات زي "cloud provider"، واتضافت scripting_automation لإعلان واحد). الأعداد بعد الفلتر زي ما هي. والـ `list_only` بيتطبّق على كل عنصر في القايمة (D-C17).

## 7. المفتوح

| مين | إيه |
|---|---|
| المشرفة | SUP-2 وSUP-3 وSUP-7 وSUP-8 اتأجلوا (الـ build على حاله). SUP-1 وSUP-4 وSUP-6 ✅، وSUP-5 (OCR) يتنفّذ الترم ده. وظبط الأوزان (SUP-6) اتأجل للترم الجاي |
| Merna | (الترم الجاي) تنفيذ `validation_plan.md`: تقييم الخبراء وظبط الأوزان |
| Aya + Nayera | `match_mode` للـ aliases القصيرة، وبعدها Ethar تعيد الـ matching |
| Aya | قرار الـ taxonomy المقترحة (91 مهارة) |
| Merna | مراجعة `messages_ar.md` من Nayera؛ D-P5 (ترتيب الـ gaps) |
| الفريق | جدول `readiness_results` للـ stale fallback (spec §5.3) |
