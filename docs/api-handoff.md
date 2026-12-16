# تسليم الـ API للـ Frontend

في التطوير المحلي استخدم `http://localhost:8000/api/v1` كـ API base URL، وافتح [Swagger](http://localhost:8000/docs) لمراجعة الـ request والـ response. الـ React origins الافتراضية على المنافذ 5173 و3000. لو عنوان الفرونت مختلف، ضيف الـ origin في `CORS_ORIGINS` في `.env` وأعد تشغيل خدمة API.

## جرّب واحدة واحدة

في Swagger افتح الـ endpoint، اضغط **Try it out**، واختار مثال الـ body لو فيه أكتر من مثال. حقول الـ path في أعلى الطلب، والـ query بتتبعت مع عنوان الطلب، والـ body هو الـ JSON أسفلهم. اضغط **Execute** عشان تشوف الرد الحقيقي. تحت **Responses** فيه كمان أمثلة جاهزة.

ابدأ بـ `GET /health`. اعمل Register بإيميل جديد، بعدها Login بنفس الإيميل والباسورد، واضغط **Authorize** والصق `access_token`. لو عملت Refresh الصق الـ access الجديد. سيب Logout للآخر عشان باقي الطلبات تستخدم نفس الجلسة.

### Postman

1. من **Import** اختار ملف الإصدار اللي شغّال [V1](ma3aya-v1.postman_collection.json) · [V2](ma3aya-v2.postman_collection.json) · [V3](ma3aya-v3.postman_collection.json).
2. افتح **Variables**. قيمة `base_url` تبدأ بـ `http://127.0.0.1:8000`. عدّل المنفذ هناك لو شغلت السيرفر على منفذ مختلف.
3. دوس **Run collection** أو ابعت الطلبات بالترتيب. الـ collection بتعمل حساب ديمو بإيميل جديد، وتحفظ الـ tokens، `assessment_id`، `step_id` و`preview_id` من الردود. اختبارات الطلبات بتعرض حالة HTTP وتتحقق من القيم اللي الطلب التالي محتاجها.
4. لو بتجرّب بإيدك، استخدم الـ IDs اللي رجعت لك في نفس الجلسة. طلب تسليم التقييم في الـ runner بيختار الخيار الأول كإجابة تجريبية لكل سؤال، والـ Swagger فيه مثال كامل لمجموعة أسئلة Backend.

[طريقة استيراد Collection في Postman](https://learning.postman.com/docs/getting-started/importing-and-exporting/importing-data/)

## Version 1 · الحساب والجلسة

| Method | Path | الاستخدام |
| --- | --- | --- |
| GET | `/health` | حالة السيرفر والاتصال بقاعدة البيانات. مسار مباشر قبل `/api/v1` |
| POST | `/auth/register` | إنشاء حساب، ويرجع بيانات الطالب بـ 201 |
| POST | `/auth/login` | تسجيل دخول بالـ email والـ password، ويرجع JWT pair |
| POST | `/auth/refresh` | استبدال refresh token وتحديث الـ access token |
| POST | `/auth/logout` | إلغاء الجلسة الحالية، ويرجع 204 |
| GET | `/auth/me` | بيانات الحساب الحالي |

جرّب Register بـ `{"name":"Test Student","email":"student@example.com","password":"DemoPass123!"}`. ابعت الـ email والـ password في Login. في Swagger اضغط **Authorize** والصق قيمة `access_token`. في الـ frontend ابعت `Authorization: Bearer <access_token>` للطلبات المحمية.

الـ access token مدته 30 دقيقة. الـ refresh token مدته 14 يوم من إصداره، وبيتبدل بعد كل refresh. ابعت `{"refresh_token":"..."}` واستبدل الـ token pair في الـ frontend. لو أكتر من طلب رجع 401 في نفس الوقت، شارك محاولة refresh واحدة بينهم. Logout يلغي الـ access والـ refresh لنفس الجلسة.

## Version 2 · رحلة الطالب

| Method | Path | الاستخدام |
| --- | --- | --- |
| GET | `/careers` | الـ 12 مسار الأوليين |
| GET | `/skills` | المهارات بالـ canonical IDs |
| GET | `/skills/resolve?name=React.js` | تحويل alias لمهارة موحدة |
| PUT / GET | `/onboarding` | حفظ/قراءة ملف الطالب |
| POST | `/assessments` | بدء محاولة تشخيص وإرجاع الأسئلة |
| GET | `/assessments/{id}` | استكمال قراءة نفس المحاولة |
| POST | `/assessments/{id}/submit` | تسليم كل الإجابات وحفظ مستوى كل مهارة |
| GET | `/assessments/{id}/result` | قراءة النتائج بعد التسليم |
| GET | `/skill-gap` | مقارنة المستوى الحالي بالمستوى المطلوب |

ابدأ بـ `GET /careers` ثم احفظ Onboarding:

```json
{
  "career_id": "backend",
  "academic_year": "first",
  "background": "beginner",
  "goal": "Build my first API",
  "market": "local",
  "mentor_tone": "friendly",
  "has_cv": false,
  "hours_per_week": 5,
  "language": "ar"
}
```

`career_id: null` هو «ساعدوني أستكشف». الاستجابة فيها `next_action: "specialization_discovery"`، والـ Assessment والـ Gap بيشتغلوا على مهارات تأسيسية. اختيار تخصص فعلي يبدأ من قائمة Careers.

اعمل `POST /assessments`، وخد `id` و`questions`. اعرض الخيارات بالترتيب اللي وصل. ابعت عنصر لكل سؤال في `answers` بالشكل `{"question_id":"python-1","option_index":0}`، والـ index يبدأ من صفر. نتيجة التشخيص مستويات من 0 إلى 3 لكل skill. بنك البداية يقيس 1 و2، والنتيجة بتستخدم أعلى مستوى لإجابة صحيحة لنفس المهارة. ارفع مستوى أسئلة البنك بالتعاون مع Aya، والتشخيص بيغذّي نفس جدول المهارات اللي بيقرأه الـ Gap والـ Roadmap.

في Gap، كل مهارة حالتها `missing` أو `partial` أو `met`. الأولوية للمهارات الناقصة هي `0.45 × gap + 0.35 × market_demand + 0.20 × dependency_importance`. الـ gap هو الفرق النسبي بين المطلوب والحالي. الـ dependency importance مبني على عدد المهارات المعتمدة مباشرة على المهارة مقارنة بأكبر عدد في الـ taxonomy. قيم السوق بيانات ديمو وواضح مصدرها في `demand_source`.

## Version 3 · Roadmap وProgress

| Method | Path | الاستخدام |
| --- | --- | --- |
| POST | `/roadmaps` | إنشاء الخطة من المستوى الحالي والمسار المختار |
| GET | `/roadmaps/current` | عرض الخطوات، التقدم وFocus View |
| PATCH | `/roadmaps/current/steps/{step_id}` | تحديث حالة خطوة من الخطة الحالية |
| POST | `/roadmaps/current/replan/preview` | معاينة تواريخ وترتيب جديد بعد التأخير |
| POST | `/roadmaps/current/replan/apply` | حفظ الخطة بعد تأكيد نفس المعاينة |

- اعرض `focus_step` للمهمة المقترحة، و`blocked_by` للمهارات المطلوبة قبل خطوة. الحالات `not_started` و`in_progress` و`completed` و`delayed`. خطوة جاهزة واحدة تقدر تكون نشطة في نفس الوقت.
- مثال التحديث `{"status":"completed"}`. إكمال خطوة بيثبت المستوى المستهدف في `student_skills`، وبعدها الـ Gap بيعكس التقدم. علّم خطوة متأخرة بـ `{"status":"delayed","delay_reason":"time"}` أو سيب الخطة تعرض التأخير تلقائياً لو الموعد عدّى.
- عند `replan_available: true` اسأل عن السبب والوقت. مثال المعاينة `{"delay_reason":"time","hours_per_week":7,"deadline":"2027-02-01"}`، بدّل التاريخ بحيث يكون بعد النهارده. لو فيه خطوات هتخلص بعد الموعد اعرض `steps_after_deadline`. بعد موافقة الطالب، ابعت نفس البيانات مع `preview_id` إلى `apply`. لو رجع خطأ `stale_preview` اعرض معاينة جديدة.
- `POST /roadmaps` يرجع الخطة الموجودة لنفس المسار. لو الطالب غيّر مساره، نفس الطلب يكوّن خطة للمسار الجديد باستخدام المهارات المحفوظة.

## Version 3 · Readiness

`GET /api/v1/readiness` بياخد access token و`trackId` اختياري في الـ query. حالياً بيقرأ مسار الطالب وآخر تقييم فعلي لنفس المسار. لو محتاج يختار مسار أو يبدأ تقييم، بيرجع `409` مع `error.details.next_step` و`missing_prerequisites`. لو اختار مسار مختلف في `trackId`، حدّث الـ Onboarding لنفس المسار قبل بدء التقييم.

بعد توافر أدلة التقييم، الحالة الحية `503 READINESS_UNAVAILABLE` لحد استلام وربط محرك الحساب ومصدر نتائج الـ CV. [حزمة Readiness](readiness/README.md) فيها Postman وOpenAPI للمراجعة وأمثلة الدرجات التجريبية.

## التعامل مع الأخطاء

```json
{
  "success": false,
  "error": {
    "code": "onboarding_required",
    "message": "Complete onboarding to continue.",
    "details": null
  }
}
```

استخدم `error.code` لاختيار الرسالة العربية في الـ frontend. الحقول غير الصالحة ترجع 422 و`details` فيها مكان كل حقل. البيانات الخاصة بحساب تاني ترجع 404. Swagger يعرض الـ response schema لكل endpoint.
