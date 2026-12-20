from pathlib import Path

p = Path("docs/readiness/readiness_spec.md")
content = p.read_text(encoding="utf-8")

start_marker = "### 6.3"
end_marker = "### 6.4"

assert content.count(start_marker) == 1, "6.3 heading is not unique"
assert content.count(end_marker) == 1, "6.4 heading is not unique"

start = content.index(start_marker)
end = content.index(end_marker)

section = """### 6.3 الـ Random Forest: نتائج التجربة ومتطلبات استخدامه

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

"""

content = content[:start] + section + content[end:]

lines = content.splitlines()
b7 = [i for i, line in enumerate(lines) if line.startswith("| B7 |")]
step8 = [i for i, line in enumerate(lines) if line.startswith("8. **Offline RF experiment:**")]

assert len(b7) == 1, f"Expected one B7 row, found {len(b7)}"
assert len(step8) == 1, f"Expected one implementation step 8, found {len(step8)}"

lines[b7[0]] = "| B7 | Offline RF experiment على Kaggle CSV | تم تنفيذ التجربة ومقارنة feature sets وتوثيق النتائج في §6.5؛ اعتماد features أو deployment ما زال مشروطًا بـ SUP-2 وSUP-3 | 🟢 التجربة مكتملة، والقرارات معلّقة |"

lines[step8[0]] = "8. **Offline RF experiment:** تم تنفيذ notebook وLogistic Regression baseline وRandom Forest وحساب المقاييس؛ راجع §6.5. أي جمع features إضافية أو دمج `general_ml` في Final يظل مشروطًا بقراري SUP-2 وSUP-3."

content = "\n".join(lines) + "\n"
p.write_text(content, encoding="utf-8", newline="")

# Verify the written file by reading it back.
check = p.read_text(encoding="utf-8")
assert "### 6.3 الـ Random Forest" in check
assert "نتائج التجربة" in check
assert "التجربة ومقارنة feature sets" in check
assert "تم تنفيذ notebook" in check
assert "?" not in next(line for line in check.splitlines() if line.startswith("### 6.3"))
assert "SUP-2" in check and "SUP-3" in check

print("Updated §6.3, B7, and implementation step 8.")
print("UTF-8 read-back: PASS")
print("Arabic text verification: PASS")
print("SUP-2 and SUP-3 remain pending: PASS")
