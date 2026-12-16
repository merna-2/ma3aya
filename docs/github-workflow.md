# GitHub والفريق

النسخ الثلاثة موجودة كـ Draft PRs متسلسلة في [ريبو Ma3aya](https://github.com/kamelfcis/m3aya.ai). البداية من الفرع `main`.

## بالبلدي

الـ branch نسخة شغل منفصلة جوّه نفس الريبو. كل نسخة بدأت من اللي قبلها، فـ PR 2 بيعرض الزيادة بعد Version 1، وPR 3 بيعرض الزيادة بعد Version 2.

**PR** اختصار Pull Request. هو طلب على GitHub لمراجعة الفرق وضمّه لفرع تاني بعد المراجعة. **Draft PR** معناه إن الطلب مفتوح وتتفرجوا على الكود وتعلّقوا عليه، وبيحتاج يتحوّل إلى **Ready for review** قبل الدمج. فرع `main` حالياً فيه ملف تعريف الريبو، وكود النسخ موجود على الفروع الموضحة تحت. GitHub بيحتفظ بالكود وتاريخ المراجعة، وتشغيل الـ API بيحصل على الجهاز من خطوات التشغيل.

| Branch | Draft PR | المطلوب في المراجعة |
| --- | --- | --- |
| `backend/v1-foundation` | [Backend v1](https://github.com/kamelfcis/m3aya.ai/pull/1) | Docker والـ health، migration 0001، Register/Login/Refresh/Logout، عقد Version 1 |
| `backend/v2-student-journey` | [Backend v2](https://github.com/kamelfcis/m3aya.ai/pull/2) | migration 0002، حسابات Version 1 بعد الترقية، رحلة الطالب والكتالوج وعقد Version 2 |
| `backend/v3-roadmap` | [Backend v3](https://github.com/kamelfcis/m3aya.ai/pull/3) | migration 0003، الـ graph، unit tests، حفظ التقدم، ومعاينة وتأكيد الخطة وعقد Version 3 |

راجعوا الـ PRs بالترتيب 1 ثم 2 ثم 3. بعد دمج كل مرحلة بـ merge commit، خلّوا الـ PR التالي يستهدف `main`. لو الفريق بيستخدم squash merge، اعملوا rebase للمرحلة التالية على `main` قبل التغيير. كل إصدار يتحدد بـ `BACKEND_RELEASE` في Docker.

## نقاط المراجعة مع الزملاء

- **Nour** تراجع فتح Swagger في كل مرحلة، الـ JSON body للـ Login، Bearer JWT، عرض الحقول من الـ Onboarding وآلية refresh في الـ frontend.
- **Aya** تراجع الـ 12 Career IDs والـ skill IDs والـ aliases، الأسئلة والاختيارات ومستوى كل سؤال. الاستكشاف يرسل `career_id: null` والصفحة تبدأ من مهارات تأسيسية.
- **Mayada** تراجع علاقات الـ prerequisites واتجاهها من الأساس للمهارة اللي تعتمد عليه، أوزان الـ Gap، انتقال الحالات، وحقول Focus View ومعاينة الخطة.

جاهز يتشارك مع الفريق بعد مراجعة الـ API contract. لكل PR أرفق رقم الـ release، إزاي اتجرّب بـ Docker، ورابط ملف OpenAPI الخاص بيه، ونتيجة `pytest`. البيانات المحلية و`.env` والـ virtualenv مستبعدة من Git.
