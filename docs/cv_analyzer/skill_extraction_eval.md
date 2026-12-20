# تقييم استخراج المهارات

## الجولة 2 — 2026-12-16 (Taxonomy v2 بتاع Aya + قاعدة state management)

| | الجولة 1 | **الجولة 2** |
|---|---|---|
| صح | 90 | **94** |
| زيادة (FP) | 1 | **0** |
| ناقص (FN) | 5 | **2** |
| Precision / Recall | 0.989 / 0.947 | **1.000 / 0.979** |

- **اتحل بتعديل آية:** `orm` (Entity Framework)، و`scripting_automation` (bash scripts)، و`networking_basics` (Computer Networks).
- **اتحل بالقاعدة الجديدة (D9):** `state_management` الزيادة في CV الـ Flutter.
- **فاضل (analyzer):** `unit_testing` في 01 ("unit and integration test coverage")، و`data_cleaning` في 03 ("Cleaned and merged"). دول محتاجين قواعد أذكى، وهيتراجعوا في تقييم الأسبوع 4.
- **الـ expected اتعدل في حاجة واحدة:** CV 01 بقى متوقع فيه `networking_basics` من الـ coursework ("Computer Networks")، لأن آية ضافت الـ alias ده.
- **على الـ 7 CVs الحقيقية اللي مش CS:** بقى **مفيش ولا مهارة تقنية غلط** بعد ما `problem solving` اتشالت (D6).

⚠️ نفس الحدود: العينة صغيرة، وأنا اللي حطيت الـ labels. الأرقام الحقيقية هتطلع من تقييم الأسبوع 4.

---

# الجولة 1

**التاريخ:** 2026-12-15 · **Analyzer:** `cv-0.1` · **Taxonomy:** 56 skill و355 alias (`0005_aya_taxonomy`)
**طريقة إعادة الحساب:** `python scripts/evaluate_skills.py`

## العينة

8 CVs لطلاب علوم حاسب **ببيانات وهمية** (أسماء وإيميلات `example.com`). ملفاتهم في `tests/fixtures/cs_cvs/`، وبيغطوا: Backend وFrontend وData/ML وMobile وDevOps وCybersecurity و.NET وNLP.
المهارات المتوقعة لكل CV اتحددت يدويًا في `expected.json`: لكل CV، المهارات اللي قارئ مدقق هيربطه بيها حسب الـ Taxonomy بتاعة Aya.

## النتيجة

| CV | صح | زيادة (FP) | ناقص (FN) |
|---|---|---|---|
| 01 Backend (Node.js) | 15 | — | `unit_testing` |
| 02 Frontend (React) | 11 | — | — |
| 03 Data / ML | 13 | — | `data_cleaning` |
| 04 Mobile (Flutter) | 12 | `state_management` | — |
| 05 DevOps / Cloud | 13 | — | `scripting_automation` |
| 06 Cybersecurity | 5 | — | `networking_basics` |
| 07 Full-Stack (.NET) | 10 | — | `orm` |
| 08 AI / NLP | 11 | — | — |
| **الإجمالي** | **90** | **1** | **5** |

**Precision = 0.989 · Recall = 0.947**

⚠️ **حدود الرقم ده:** العينة صغيرة، والـ CVs مكتوبة بصيغة ATS نضيفة. وأنا اللي حطيت الـ labels وأنا اللي ظبطت القواعد على نفس الـ CVs، يعني الرقم ده **أعلى من اللي هيطلع على CVs حقيقية**. الأرقام الحقيقية هتطلع من تقييم الأسبوع 4 (20 CV)، ويُفضّل حد تاني غيري يعمل الـ labels.

## تحليل الأخطاء

| الخطأ | السبب | مين يحلّه |
|---|---|---|
| 07: `orm` ناقصة | "Entity Framework Core" مش alias لـ `orm` | **Aya** (taxonomy) |
| 05: `scripting_automation` ناقصة | "Bash scripts to automate": مفيش alias زي "bash scripting" | **Aya** |
| 06: `networking_basics` ناقصة | "Computer Networks" و"network analysis" مش aliases، و"networking" لوحدها ambiguous | **Aya** + قرار ambiguous |
| 01: `unit_testing` ناقصة | "unit and integration test coverage": الصياغة مش مطابقة لأي alias | analyzer: محتاج قواعد أذكى |
| 03: `data_cleaning` ناقصة | "Cleaned and merged datasets": فعل مش اسم | analyzer: محتاج lemmatization |
| 04: `state_management` زيادة | "state management" alias لمهارة Frontend، والطالب Flutter | **Aya**: هل الـ alias ده مكانه هنا؟ |

## على CVs غير الـ CS (العينة الأولى، 10 CVs حقيقية)

- مفيش ولا CV طلع فيه مهارات تقنية غلط، **ما عدا** `problem solving` → `dsa`. ده طلع في **4 من 10** CVs، وكلهم طلاب طب أو أسنان كاتبينها كـ soft skill. الـ alias ده في ملفات Aya، فالـ analyzer بيطبّقه زي ما هو. → **سؤال A3 لـ Aya.**
- `unmatched_terms` في الـ CVs دي أغلبها soft skills، زي Teamwork وLeadership وCommunication. ده متوقع، وAya هتشوفهم وهي بتراجع القايمة.

## Unmatched terms من الـ 8 CVs (لمراجعة Aya)

دي تقنيات حقيقية مالهاش مكان في الـ Taxonomy الحالية:

- **لغات برمجة:** Java، وC++، وC#، وC، وR
- **Frameworks:** Angular، وASP.NET Core، وEntity Framework Core، وSignalR، وLINQ، وRxJS، وGraphQL، وSocket.IO، وLangChain
- **Firebase:** "Firebase" لوحدها مش مطابقة لأي حاجة. الموجود بس "firebase firestore" و"firebase cloud messaging"
- **Cloud:** VPC، وRDS، وEKS، وCloudWatch، وNginx
- **ML/NLP:** LightGBM، وSHAP، وFine-tuning، وPrompt engineering، وRAG، وVector databases، وFAISS، وChromaDB
- **Tools:** Postman، وFigma، وVite، وWebpack، وJupyter، وVS Code، وVisual Studio
- **Cybersecurity:** المسار ده كله مش موجود (5 tracks بس)، فكل مهاراته طلعت unmatched
