# Readiness — النصوص العربي (للواجهة)

**الحالة:** معتمدة من Merna (2026-12-21) · **المصدر الوحيد للنصوص:** `docs/readiness/messages_catalog.json`، والملف ده نسخة مقروءة منه · الـ test `tests/readiness_engine/test_engine_messages_catalog.py` بيتأكد إن الـ `en` هو بالظبط اللي الـ API بيبعته، وإن الـ `ar` فيه نفس الـ placeholders ومحايد.

## القرارات (D-C16)

- **مين بيعرض العربي:** الواجهة، مش الـ API. الـ API بيبعت `code` و`type` والـ fields، و`message` الإنجليزي fallback بس. ده نفس المبدأ اللي اتقرر للـ CV في D11 (Nada). فمفيش `Accept-Language` ولا إعداد لغة في الـ backend في الإصدار ده، والطالب يقدر يغيّر لغة الواجهة من غير ما يطلب الـ API تاني.
- **المخاطبة:** صيغة محايدة (Merna، 2026-12-21). مفيش أفعال أمر ولا مضارع للمخاطَب: بنستخدم "يلزم…"، و"يُرجى…"، و"الخطوة المقترحة: …"، والمصادر. الضمائر المتصلة من غير تشكيل (درجتك، مهاراتك، اخترته) مكتوبة نفس الشكل للمذكر والمؤنث، فمسموحة.
- **الـ label:** `Employability Score: X/100` بيفضل بالإنجليزي (master §4.4)، ولازم يتعرض **LTR** جوه الصفحة العربي (`<bdi dir="ltr">`)، وإلا `52/100` بيتقلب.
- **جوه الجمل:** "درجتك (Employability Score)". وأسماء المهارات والـ tracks وأجزاء المنتج (Roadmap، AI Mentor) بالإنجليزي زي ما هي.
- **ممنوع:** "%" أو "نسبة" أو "فرصة" أو "احتمال" مربوطين بالتوظيف، إلا في الـ bias statement لأنه بينفي الاحتمالية. الأرقام غربية (0–9).

## 1. Bias & Fairness Statement

| المفتاح | English | العربي | من أنهي field |
|---|---|---|---|
| `bfs-0.3` | This Employability Score is an estimate of your current readiness for the selected track, based only on the skills, CV and assessment information you have given Ma3aya. It is not a probability of being hired and not a guarantee of employment. The scoring rules are initial values that have not yet been calibrated on data from Egyptian students or the Egyptian job market, and job-demand values are currently default estimates. Use the score to decide what to work on next, not to judge your worth. | هذه الدرجة تقدير لمدى جاهزيتك الحالية للمسار الذي اخترته، وهي مبنية فقط على المهارات والسيرة الذاتية (CV) ونتيجة التقييم التي قدمتها إلى Ma3aya. هي ليست احتمالًا للحصول على وظيفة، وليست ضمانًا للتوظيف. قواعد الحساب قيم مبدئية لم تُضبط بعد على بيانات طلاب مصريين أو على سوق العمل المصري، وقيم الطلب على المهارات حاليًا تقديرات افتراضية. الهدف من الدرجة تحديد الخطوة التالية في التعلّم، لا الحكم على قيمتك. | `data.bias_fairness_statement.version` |

## 2. رسايل الـ errors (حسب `error.code`)

| المفتاح | English | العربي | من أنهي field |
|---|---|---|---|
| `TRACK_SELECTION_REQUIRED` | Pick a track first — or keep exploring. Your Employability Score is calculated for a specific track. | يلزم اختيار مسار أولًا، ويمكنك مواصلة الاستكشاف حتى ذلك الحين. تُحسب درجتك (Employability Score) لمسار محدد. |  |
| `TRACK_NOT_FOUND` | This track doesn't exist. | هذا المسار غير موجود. |  |
| `TRACK_NOT_SUPPORTED` | Employability Scores aren't available for this track yet. You can still use your roadmap and mentor. | درجة الجاهزية (Employability Score) غير متاحة لهذا المسار حتى الآن. ما زال بإمكانك استخدام Roadmap وAI Mentor. |  |
| `NO_ASSESSMENT` | Complete the diagnostic assessment for this track to see your Employability Score. | يلزم إكمال التقييم التشخيصي لهذا المسار حتى تظهر درجتك (Employability Score). |  |
| `NO_ASSESSMENT_LEGACY`<br>(fallback إنجليزي بس: الـ code لسه `NO_ASSESSMENT`، فالواجهة العربي بتعرض نص `NO_ASSESSMENT`، والاتنين بيودّوا لـ `start_assessment`) | Start a new assessment with the current question bank. | يلزم بدء تقييم جديد بالأسئلة الحالية. |  |
| `NO_CV_SCORE` | Upload your CV so we can analyze it — your Employability Score appears after that. | يلزم رفع سيرتك الذاتية (CV) لتحليلها، وبعدها تظهر درجتك (Employability Score). |  |
| `NO_SKILL_DATA` | We don't have any skill data for you yet. This usually updates shortly after your CV and assessment are processed. | لا توجد لدينا بيانات عن مهاراتك حتى الآن. عادةً تتوفر بعد وقت قصير من معالجة سيرتك الذاتية والتقييم. |  |
| `READINESS_UNAVAILABLE` | We couldn't calculate your score right now. Please try again in a few minutes. | تعذّر حساب درجتك الآن. يُرجى المحاولة مرة أخرى بعد بضع دقائق. |  |
| `INTERNAL_ERROR` | Something went wrong on our side. | حدث خطأ من جهتنا. |  |

## 3. الخطوة التالية (حسب `next_action.type`)

| المفتاح | English | العربي | من أنهي field |
|---|---|---|---|
| `improve_skill_new`<br>(type == improve_skill and current_level == 0) | Start with {skill_name} — it is a {type_label} {track_name} skill you haven't covered yet. | البداية المقترحة: {skill_name}، وهي مهارة {type_label} في مسار {track_name} لم تُغطَّ بعد. | `{skill_name}` ← `data.next_action.skill_name`، `{type_label}` ← `type_label[data.skill_gaps[0].requirement_type]`، `{track_name}` ← `data.track_name` |
| `improve_skill_level_up`<br>(type == improve_skill and current_level >= 1) | Strengthen {skill_name} — take it from level {current_level} to level {target_level}. | الخطوة المقترحة: تطوير مهارة {skill_name} من المستوى {current_level} إلى المستوى {target_level}. | `{skill_name}` ← `data.next_action.skill_name`، `{current_level}` ← `data.next_action.current_level`، `{target_level}` ← `data.next_action.target_level` |
| `maintain`<br>(type == maintain) | You meet the target level for every {track_name} requirement. Keep practising to stay current. | مستواك يحقق المطلوب في كل متطلبات مسار {track_name}. الاستمرار في التدريب يحافظ على حداثة مهاراتك. | `{track_name}` ← `data.track_name` |

## 4. `{type_label}`

| المفتاح | English | العربي | من أنهي field |
|---|---|---|---|
| `must_have` | must-have | أساسية |  |
| `should_have` | should-have | مهمة |  |
| `nice_to_have` | nice-to-have | إضافية |  |

## 5. الشرح (`explanation`)

الجملة الأساسية، وبعدها مسافة، وبعدها جملة واحدة بالكتير من دول (strength = data.strengths[0].skill_name, gap = data.skill_gaps[0].skill_name)

| المفتاح | English | العربي |
|---|---|---|
| `base` | Your score combines how many {track_name} skills you have at the required level, your CV quality and your assessment. | تجمع درجتك بين عدد مهارات {track_name} المتوفرة لديك بالمستوى المطلوب، وجودة سيرتك الذاتية، ونتيجة التقييم. |
| `strength_and_gap` | Your strongest area is {strength}; your biggest gap is {gap}. | أقوى نقاطك هي {strength}، وأكبر فجوة لديك هي {gap}. |
| `gap_only` | Your biggest gap is {gap}. | أكبر فجوة لديك هي {gap}. |
| `strength_only` | Your strongest area is {strength}, and you meet every target level. | أقوى نقاطك هي {strength}، ومستواك يحقق كل المستويات المطلوبة. |

## 6. للواجهة بس

| المفتاح | English | العربي | من أنهي field |
|---|---|---|---|
| `stale` | Last updated: {generated_at} | آخر تحديث: {generated_at} | `{generated_at}` ← `data.generated_at` |
| `title` | Your current readiness profile | ملف جاهزيتك الحالي |  |

## مثال كامل: طالب B (backend)

> <bdi dir="ltr">**Employability Score: 52/100**</bdi>
>
> تجمع درجتك بين عدد مهارات Backend Development المتوفرة لديك بالمستوى المطلوب، وجودة سيرتك الذاتية، ونتيجة التقييم. أقوى نقاطك هي Git & GitHub، وأكبر فجوة لديك هي Authentication & JWT.
>
> **الخطوة التالية:** البداية المقترحة: Authentication & JWT، وهي مهارة أساسية في مسار Backend Development لم تُغطَّ بعد.

## لسه مفتوح
- [ ] Salma: تطبيق الـ catalog في الواجهة (اختيار النص حسب `code`/`type`، وعرض الـ label LTR).
