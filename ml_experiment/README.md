# Random Forest experiment (offline)

تجربة الـ Random Forest اللي الـ master spec طالبها في §4.4 و§6، ومعاها Logistic Regression كـ baseline.

> **دي تجربة للتقييم بس.** مش داخلة في الـ Employability Score، والـ response لسه بيقول `ml_component: not_deployed`، لحد ما المشرف يقرر في SUP-1 وSUP-2 وSUP-3. والـ output بتاع الموديل عمره ما بيتعرض للطالب كاحتمالية توظيف.

## التشغيل على جهازك
1. نزّلي الـ dataset من Kaggle، واسمه **College Student Placement Factors Dataset**. هتلاقي فيه ملف CSV واحد.
2. حطي الـ CSV في أي مكان، مثلًا جوه `ml_experiment\data\`.
3. من فولدر `ma3aya`، شغّلي:
   ```powershell
   pip install pandas scikit-learn
   python ml_experiment\rf_experiment.py ml_experiment\data\<اسم الملف>.csv
   ```
   (الـ default دلوقتي `class_weight='balanced'`. والرقم القديم unweighted: ضيفي `--class-weight none` في تشغيل منفصل واحفظي الـ report بعيد بـ `--out`.)
4. النتايج بتتكتب في `ml_experiment\report\rf_report.md` و`rf_results.json`.

**لو أسماء الأعمدة طلعت مختلفة:** السكريبت هيقف ويطبع الأسماء الموجودة في الملف فعلًا. ساعتها عدّلي الـ configuration block اللي في أول `rf_experiment.py` بس.

## السكريبت بيعمل إيه (النسخة v2، 2026-12-18)
- **`class_weight='balanced'`** للـ LR والـ RF (الـ placed 16.6% بس، فمن غيره الموديل ممكن يتوقع "not placed" للكل عند threshold 0.5 ويطلع F1 = 0). لو عايزة التشغيل القديم: `--class-weight none`.
- **5-fold stratified CV على الملف كله** (الـ seed 42): كل الـ metrics (accuracy، وprecision، وrecall، وF1، وROC-AUC، وPR-AUC) بتتسجل **mean ± std** عبر الـ folds. ده الجدول الأساسي في الـ report.
- **الـ PR-AUC هو الـ metric اللي بنشرح بيه القرار**، ومعاه الـ baseline (= نسبة الـ placed) والـ lift. لأنه مابيعتمدش على الـ threshold، عكس الـ F1.
- **الـ hold-out 80/20 stratified** لسه موجود كـ check تاني (split واحد، من غير std)، ومنه الـ confusion matrices والـ permutation importance.
- **بيقارن 3 موديلات:** `majority_class` كأقل مستوى لازم أي موديل يعدّيه، وLogistic Regression كـ baseline، وRandom Forest.
- **على 3 مجموعات features:**

| المجموعة | الـ features | ليه |
|---|---|---|
| `all_except_iq` | كل الـ features ما عدا IQ | أحسن أداء ممكن من غير IQ (SUP-2) |
| `ma3aya_feasible` | الـ internship وعدد المشاريع | دول الحاجتين اللي Ma3aya يقدر ياخدهم من الـ CV (Q7) |
| `ma3aya_plus_cgpa` | اللي فوق + CGPA | لو المشرف وافق نسأل الطالب عن الـ CGPA |

- **بيطلّع:** accuracy وprecision وrecall وF1 على الـ test set، والـ confusion matrices، والـ permutation importance للـ Random Forest.

## المقارنة دي بتجاوب على إيه
- **الفرق بين `all_except_iq` و`ma3aya_feasible`** بيوري إحنا بنخسر قد إيه لما نستخدم بس اللي نقدر نجمعه. وده الدليل اللي هتعرضيه على المشرف في SUP-1 وSUP-2.
- **لو `ma3aya_feasible` مابيعدّيش `majority_class` بفرق واضح،** يبقى الـ ML مش هيضيف حاجة لطلاب Ma3aya، والمعادلة الـ rule-based هي الاختيار الصح.

## ⚠️ قبل ما تكتبي أي رقم في التقرير
- الأرقام بتوصف الـ dataset ده بس، مش طلاب مصريين.
- اكتبي الأرقام **زي ما طلعت بالظبط** من `rf_report.md`.
- الـ test اللي في `tests/test_rf_experiment.py` بيستخدم **بيانات عشوائية** عشان يتأكد إن الكود شغال بس. ماتاخديش منه أي رقم.

## Colab
`Ma3aya_RF_Experiment_Colab.ipynb` بيعمل نفس التجربة (نفس الـ seed والـ CV والـ metrics) على Google Colab: ارفعي الـ CSV في الخلية 6 وشغّلي `Run all`. بيطلّع الجداول والرسومات (PR-AUC مقابل الـ baseline، وPR curves، وأهمية الـ features) ويحمّل `rf_outputs.zip` فيه `rf_results.json` والـ CSV والـ PNG. الأرقام لازم تطابق `report/rf_results.json`.

## Reproducibility
- The report and JSON record the Python, scikit-learn, numpy, and pandas versions. PR-AUC does not depend on a fixed classification threshold, so it is more suitable for comparing ranking performance than precision, recall, and F1 at threshold 0.5. However, results may still vary across library versions and environments.
- الأرقام اللي في `report/` اتحسبت بـ scikit-learn الحديث، واتأكدنا إنها بتطلع **نفس الأرقام** (الفرق أقل من 0.00001) على جهاز تاني بـ scikit-learn 1.9.1، والـ notebook كمان بيطلّع نفس الأرقام في نفس البيئة. الـ notebook فيه خلية بتثبّت 1.9.1 عشان Colab يطلّع نفس الرقم.
- `requirements.txt` هنا لتجربة الـ ML بس، ومش جزء من الـ backend.

## Dataset
ملف الـ CSV موجود في `data/` عشان أي حد يقدر يعيد التجربة. المصدر: College Student Placement Factors Dataset على Kaggle (Sahil Islam007، MIT License). الـ dataset synthetic حسب صفحته، فالأرقام بتقيس قواعد التوليد، مش توظيف حقيقي.
