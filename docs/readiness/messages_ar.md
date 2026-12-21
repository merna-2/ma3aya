# Readiness — النسخة العربية من الرسايل (Draft للمراجعة)

**الحالة:** Draft من Merna، اتراجع 2026-12-21 · مااتضافتش للكود لسه · بتكمّل O-8 في `DECISIONS_AND_BLOCKERS.md`
**المرجع:** النص الإنجليزي في `docs/readiness/readiness_spec.md` (§4.1 و§5.4)، وفي `app/readiness_engine/ranking.py` و`app/readiness.py`. كل النصوص الإنجليزي هنا اتطابقت مع الكود يوم 2026-12-21.

## قواعد الكتابة
- **اللغة:** فصحى بسيطة، لأن دي لغة الـ UI. أسماء المهارات والـ tracks بتفضل بالإنجليزي زي ما هي في الـ taxonomy.
- **الأرقام:** أرقام غربية (0–9)، زي ما الـ master spec §4.3 بيقول.
- **الـ label:** `Employability Score: X/100` بيفضل **بالإنجليزي** حتى في الواجهة العربي، لأنه الصيغة الإلزامية في master §4.4. ⚠️ لو عايزين ترجمة، لازم ده يبقى قرار.
- **جوه الجمل:** بنقول "درجتك (Employability Score)" أول مرة، و"درجتك" بعد كده. مش "درجة Employability"، لأنها نص عربي ونص إنجليزي في نفس الاسم.
- **أسماء أجزاء المنتج:** `Roadmap` و`AI Mentor` بيفضلوا بالإنجليزي من غير "الـ"، لأن "الـ" عامية ومش مكانها في نص فصحى.
- **ممنوع:** "%" أو "نسبة" أو "فرصة" أو "احتمال" مربوطين بالتوظيف. الاستثناء الوحيد هو الـ bias statement، لأنه **بينفي** الاحتمالية.
- **المخاطبة:** الصيغ هنا بالمذكر لأنه الشائع في الـ UI العربي. ⚠️ قرار تصميم مع Nada.
- **الـ placeholders** بين `{ }`، ومابتتترجمش.

---

## 1. Bias & Fairness Statement — `bias_fairness_statement.text` (`bfs-0.3`)

| English (canonical) | العربي |
|---|---|
| This Employability Score is an estimate of your current readiness for the selected track, based only on the skills, CV and assessment information you have given Ma3aya. It is not a probability of being hired and not a guarantee of employment. The scoring rules are initial values that have not yet been calibrated on data from Egyptian students or the Egyptian job market, and job-demand values are currently default estimates. Use the score to decide what to work on next, not to judge your worth. | هذه الدرجة تقدير لمدى جاهزيتك الحالية للمسار الذي اخترته، وهي مبنية فقط على المهارات والسيرة الذاتية (CV) ونتيجة التقييم التي قدّمتها لـ Ma3aya. هي ليست احتمالًا للحصول على وظيفة، وليست ضمانًا للتوظيف. قواعد الحساب قيم مبدئية لم تُضبط بعد على بيانات طلاب مصريين أو على سوق العمل المصري، وقيم الطلب على المهارات حاليًا تقديرات افتراضية. استخدم الدرجة لتحدد ما تتعلّمه بعد ذلك، لا للحكم على قيمتك. |

## 2. رسايل الـ Errors — `error.message`

| Code | HTTP | English | العربي |
|---|---|---|---|
| `NO_ASSESSMENT` | 409 | Complete the diagnostic assessment for this track to see your Employability Score. | أكمِل التقييم التشخيصي لهذا المسار حتى تظهر درجتك (Employability Score). |
| `NO_CV_SCORE` | 409 | Upload your CV so we can analyze it — your Employability Score appears after that. | ارفع سيرتك الذاتية (CV) حتى نحللها، وستظهر درجتك (Employability Score) بعد ذلك. |
| `TRACK_SELECTION_REQUIRED` | 409 | Pick a track first — or keep exploring. Your Employability Score is calculated for a specific track. | اختر مسارًا أولًا، أو واصل الاستكشاف. تُحسب درجتك (Employability Score) لمسار محدد. |
| `NO_SKILL_DATA` | 409 | We don't have any skill data for you yet. This usually updates shortly after your CV and assessment are processed. | لا توجد لدينا بيانات عن مهاراتك حتى الآن. عادةً تتوفر بعد وقت قصير من معالجة سيرتك الذاتية والتقييم. |
| `TRACK_NOT_FOUND` | 404 | This track doesn't exist. | هذا المسار غير موجود. |
| `TRACK_NOT_SUPPORTED` | 409 | Employability Scores aren't available for this track yet. You can still use your roadmap and mentor. | درجة الجاهزية (Employability Score) غير متاحة لهذا المسار حتى الآن. ما زال بإمكانك استخدام Roadmap وAI Mentor. |
| `READINESS_UNAVAILABLE` | 503 | We couldn't calculate your score right now. Please try again in a few minutes. | تعذّر حساب درجتك الآن. حاول مرة أخرى بعد بضع دقائق. |
| `INTERNAL_ERROR` | 500 | Something went wrong on our side. | حدث خطأ من جهتنا. |
| `NO_ASSESSMENT` (تقييم قديم، `LEGACY_ASSESSMENT_MESSAGE`) | 409 | Start a new assessment with the current question bank. | ابدأ تقييمًا جديدًا بالأسئلة الحالية. |

## 3. الخطوة الجاية — `next_action.message`

| النوع | English | العربي |
|---|---|---|
| `improve_skill` (المستوى الحالي = 0) | Start with {skill_name} — it is a {type_label} {track_name} skill you haven't covered yet. | ابدأ بـ {skill_name}، فهي مهارة {type_label} في مسار {track_name} ولم تغطِّها بعد. |
| `improve_skill` (المستوى الحالي ≥ 1) | Strengthen {skill_name} — take it from level {current_level} to level {target_level}. | طوِّر مهارة {skill_name} من المستوى {current_level} إلى المستوى {target_level}. |
| `maintain` | You meet the target level for every {track_name} requirement. Keep practising to stay current. | أنت تحقق المستوى المطلوب في كل متطلبات مسار {track_name}. واصل التدريب لتبقى مهاراتك محدَّثة. |

**`{type_label}`**

| requirement_type | English | العربي |
|---|---|---|
| must_have | must-have | أساسية |
| should_have | should-have | مهمة |
| nice_to_have | nice-to-have | إضافية |

## 4. الشرح — `explanation`

بيتكوّن من **جملة أساسية** وبعدها **جملة واحدة** من التلاتة اللي تحتها، حسب الحالة.

| الجزء | English | العربي |
|---|---|---|
| الجملة الأساسية | Your score combines how many {track_name} skills you have at the required level, your CV quality and your assessment. | تجمع درجتك بين عدد مهارات {track_name} التي تمتلكها بالمستوى المطلوب، وجودة سيرتك الذاتية، ونتيجة التقييم. |
| فيه strengths وفيه gaps | Your strongest area is {strength}; your biggest gap is {gap}. | أقوى نقاطك هي {strength}، وأكبر فجوة لديك هي {gap}. |
| فيه gaps بس | Your biggest gap is {gap}. | أكبر فجوة لديك هي {gap}. |
| فيه strengths بس | Your strongest area is {strength}, and you meet every target level. | أقوى نقاطك هي {strength}، وأنت تحقق كل المستويات المطلوبة. |

## 5. للواجهة (Salma) — مش جاي من الـ API

| الحالة | العربي |
|---|---|
| `is_stale: true` | آخر تحديث: {generated_at} |
| عنوان الشاشة (master §7: "your current readiness profile") | ملف جاهزيتك الحالي |

---

## مثال كامل: طالب B (backend)

> **Employability Score: 52/100**
>
> تجمع درجتك بين عدد مهارات Backend Development التي تمتلكها بالمستوى المطلوب، وجودة سيرتك الذاتية، ونتيجة التقييم. أقوى نقاطك هي Git & GitHub، وأكبر فجوة لديك هي Authentication & JWT.
>
> **الخطوة التالية:** ابدأ بـ Authentication & JWT، فهي مهارة أساسية في مسار Backend Development ولم تغطِّها بعد.

## قبل ما يتضاف للكود

- [x] Merna: مراجعة الصياغة (2026-12-21).
- [ ] Salma: عنوان الـ label في المثال ده بالإنجليزي جوه صفحة RTL؛ لازم يتعرض LTR (`dir="ltr"`) عشان `52/100` مايتقلبش.
- [ ] Nada: المذكر ولا صيغة محايدة؟ والـ label يفضل إنجليزي ولا يتترجم؟
- [ ] Mayada (Q5): الـ API هيعرف لغة الطالب إزاي؟ (`Accept-Language` ولا إعداد في البروفايل؟)
- [ ] لما يتقرر: نزوّد message catalog (en/ar) في الكود، وtests إن الاتنين فيهم نفس الـ keys.
