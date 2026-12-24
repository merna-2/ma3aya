# Ma3aya Readiness · تسليم للـ Frontend

حزمة Mock محلي وعقد API للمراجعة، جاهزة لتجربة الشاشات من غير قاعدة بيانات. الدرجات والتواريخ بيانات اختبار ثابتة. العقد الحقيقي ينتظر اعتماد المالكين وربط الـ Backend بالمحرك.

## المتاح من الـ Backend على 8000

`GET /api/v1/readiness` موجود في Swagger بتاع النسخة 3، ويستخدم توكن الحساب الحقيقي ويتحقق من المسار وآخر تقييم مكتمل لنفس الطالب ونفس المسار. التقييمات الجديدة على Version 3 تحفظ مستوى السؤال ونتيجته وقت التسليم. المحاولات الأقدم تحتفظ بنتيجتها القديمة، ويطلب Readiness محاولة جديدة لو محتاج دليل كل سؤال.

لو الطالب محتاج يختار مسار أو يكمل تقييم أو يرفع CV، الرد الحقيقي `409` مع `next_step`. الـ endpoint دلوقتي مربوط بالـ engine (`app/readiness_engine`) وبآخر CV analysis فيه overall score من جداول الـ CV Analyzer (migration `0007_cv_analyzer`)، فلما المتطلبات تكتمل بيرجّع `200` بالـ score الحقيقي ومعاه `cv_source`. الـ `503 READINESS_UNAVAILABLE` لسه موجود في العقد كحالة احتياطية، بس الـ backend الحالي مابيرجّعوش؛ أي خطأ غير متوقع بيرجّع `500 INTERNAL_ERROR`. الـ Mock على 8010 لسه مفيد لتجربة كل الحالات من غير قاعدة بيانات.

## تشغيل وتجربة

1. فكّ الضغط وافتح Terminal في الفولدر اللي فيه `mock.mjs`.
2. شغّل `node mock.mjs` باستخدام Node.js 18 أو أحدث. أوقفه بـ Ctrl+C لما تخلص.
3. اعمل Import لملف `readiness.postman_collection.json` واضغط Run. استورد `readiness.openapi.json` في Swagger Editor لعرض العقد والأمثلة.
4. جرّب من React على `http://127.0.0.1:8010/api/v1/readiness`. استخدم توكن الديمو:

```js
const response = await fetch("http://127.0.0.1:8010/api/v1/readiness?trackId=backend", {
  headers: {
    Authorization: "Bearer readiness-demo-token",
    "X-Readiness-Mock-Scenario": "multiple"
  }
});
const body = await response.json();
```

قيمة هيدر السيناريو بتختار الرد. لو حذفته هتاخد `fresh`. الـ Mock يسمح بالـ origins المحلية على 3000 و5173. لو عنوان React مختلف، اضبط `READINESS_MOCK_ORIGINS` بقائمة origins مفصولة بفواصل. غيّر المنفذ من `READINESS_MOCK_PORT` وعدّل `base_url` في Postman لو محتاج.

## الشاشات

| سيناريو الاختبار | HTTP | عرض الـ Frontend |
| --- | --- | --- |
| `fresh` | 200 | اعرض `data.employability_score.display_text` مع `data.bias_fairness_statement.text` تحت سياق «مستوى جاهزيتك الحالي». |
| `stale` | 200 | نفس العرض ومعاه «آخر تحديث» من `data.generated_at` عند `data.is_stale = true`. |
| `assessment` | 409 | `start_assessment` يفتح التقييم، حتى لو الطالب سبق ورفع CV. |
| `cv` | 409 | `upload_cv` يفتح رفع الـ CV. |
| `track` | 409 | `choose_or_explore_track` يفتح اختيار المسار أو الاستكشاف. |
| `processing` | 409 | `retry_later` يعرض Processing. |
| `multiple` | 409 | وجّه حسب `error.details.next_step` واعرض كل المطلوب في `error.details.missing_prerequisites`. |
| `no_skill_data` | 409 | جرّب `NO_SKILL_DATA` مع توجيه الطالب للتقييم. |
| من غير توكن | 401 | اطلب تسجيل الدخول. |
| `forbidden` | 403 | اعرض حالة عدم السماح للحساب الحالي. |
| `unavailable` | 503 | اعرض رسالة هادية وإجراء إعادة المحاولة. |
| `unexpected` | 500 | اعرض رسالة خطأ عامة. |

## عقد الربط الحقيقي المقترح

`GET /api/v1/readiness` بتوكن JWT، و`trackId` اختياري في الـ query، ومن غير body. عند حذف `trackId`، الـ Backend يستخدم مسار الـ Onboarding. عند الربط الحقيقي، استخدم عنوان الباك إند وتوكن الدخول واحذف هيدر السيناريو. اعتمد على `next_step` لتوجيه المستخدم في 409. درجة الجاهزية تُعرض من `display_text` كنص جاهز.

نوع `trackId` كـ career code، وشكل الـ JSON، وقائمة `error.code`، وتمثيل `missing_prerequisites` كقائمة مفاتيح إجراءات اقتراحات للمراجعة مع Mayada. القيم المقترحة لأكواد الأخطاء في الـ Mock لتجربة الشاشات.

## النصوص العربي (D-C16)

الواجهة هي اللي بتعرض العربي من `messages_catalog.json`، حسب `error.code` و`next_action.type` والـ fields. والـ `message` الإنجليزي اللي جاي من الـ API fallback بس. الصيغة محايدة. واعرض `display_text` جوه `<bdi dir="ltr">` عشان `52/100` مايتقلبش في الصفحة RTL. التفاصيل في `messages_ar.md`.

## حالة الربط مع الـ Backend (2026-12-21)

- **المحرك:** `app/readiness_engine/`، ونفس الكود في المكتبة. الـ tests بتاعته في `tests/readiness_engine/` (الأمثلة A–D، والـ invariants، وكل الـ error bodies).
- **الـ Assessment:** آخر تقييم مكتمل لنفس المسار، ومعاه صعوبة كل سؤال ونتيجته (migration `0004_readiness_evidence`).
- **الـ CV:** الـ score و`cv_source` والمهارات كلهم من نفس الـ analysis: آخر analysis `DONE` فيه overall score (D-C12 / N1).
- **الـ demand:** `skill_demand = None` (الأوزان الـ default) لحد قرار المشرفة SUP-8.
- **لسه مفتوح:** تخزين النتائج حسب الطالب والمسار وإصدار المعادلة (proposal جدول `readiness_results`).
