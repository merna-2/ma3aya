# CV Score — Rubric (DRAFT للمراجعة)

**Owner:** Nayera · **Version:** `cv-score-0.2-draft` · **Code:** `cv_analyzer/scoring.py`
**Status:** ⏳ مستني موافقة الفريق. الكود متنفّذ وعليه tests، بس كل القيم المكتوب جنبها 🟡 **مقترحة** وتتغير بسهولة.

## الثابت من الـ master spec (§4.1)

| المعيار | النقط |
|---|---|
| GitHub Link Presence | 20 |
| Quantified Achievements | 30 |
| Spelling / Typo-Free | 20 |
| Section Completeness | 30 |
| **المجموع** | **100** |

- الـ CV Score منفصل عن الـ Skill Gap. الأول بيقيس جودة الـ document، والتاني بيقيس الـ role-fit (§4.1).
- **مفيش score جزئي** (Tracker الأسبوع 2): لو أي معيار ماتحسبش، مفيش score خالص، وبيرجع `CV_SCORE_UNAVAILABLE`.
- الـ spec بيقول إن توزيع النقط هيتظبط بعد ما CVs حقيقية تتقيّم (§13). عشان كده كل اللي تحت ده **draft**.

---

## 1. GitHub Link — 20 🟡

| الحالة | النقط |
|---|---|
| فيه لينك لـ GitHub profile أو repo (`github.com/<user>`)، سواء مكتوب في النص أو hyperlink مستخبي ورا كلمة | 20 |
| مفيش لينك | 0 |

- **معيار وجود بس (presence)** زي ما الـ spec بيسميه، فمفيش نص درجة.
- صفحات GitHub العامة زي `github.com/features` مش بتتحسب، وكلمة "GitHub" من غير لينك مش بتتحسب.
- ⚠️ **مابنتأكدش إن اللينك شغال**، لأن ده محتاج إنترنت وقت التحليل. ولو اتضاف بعدين، ده قرار جديد.
- ❓ **سؤال R1:** GitLab وBitbucket يتحسبوا؟ الـ spec بيقول GitHub، فدلوقتي **لأ**.

## 2. Quantified Achievements — 30 🟡

بنعدّ **السطور** اللي فيها رقم بيقيس نتيجة، في أقسام: Experience وProjects وAchievements وActivities وTraining وPublications.

| عدد السطور | النقط |
|---|---|
| 0 | 0 |
| 1 | 10 |
| 2 | 20 |
| 3 أو أكتر | 30 |

**يتحسب رقم:** `12 endpoints` · `35%` · `1,000+ downloads` · `3rd place` · `ranked 5th` · `from 48% to 76%`
**مايتحسبش:**
- التواريخ والسنين زي `Jul 2026` و`2023-2027` و`2024/08`
- الأرقام اللي جوه أسماء زي `ES6` و`S3` و`B2` و`F1`
- الـ GPA والـ grade
- الـ ordinal اللي مش ترتيب، زي "the **10th** Annual Conference". الـ ordinal بيتحسب بس لو جنبه كلمة ترتيب: بعده place أو position أو rank أو prize أو out of، أو قبله ranked أو placed أو finished أو won أو came (v0.6)

⚠️ **حدود معروفة:**
- الأرقام المكتوبة بالكلام زي "two availability zones" مش بتتحسب.

❓ **سؤال R2:** الحد ده (3 سطور للدرجة الكاملة) مناسب؟

## 3. Spelling — 20 🟡

| عدد الكلمات الغلط (المختلفة) | النقط |
|---|---|
| 0 | 20 |
| 1 | 15 |
| 2 | 10 |
| 3 | 5 |
| 4 أو أكتر | 0 |

**بيتعمل إزاي:**
- بنستخدم library اسمها `pyspellchecker` (MIT license). ⚠️ **الـ spec مش محدد أداة للإملاء**، فالـ library دي dependency جديدة ومحتاجة موافقة (**سؤال R3**).
- **بنفحص الكلمات اللي كلها حروف small بس، وطولها 3 حروف أو أكتر.** الكلمات اللي أولها capital أغلبها أسماء (ناس، وشركات، وجامعات، وأدوات)، وأي dictionary هيعتبرها غلط. ده بيقلل الظلم، بس معناه إن غلطة إملاء في كلمة capital مش هتتمسك.
- **مابنعاقبش على:**
  - مصطلحات الـ Taxonomy كلها
  - قايمة tech words في `data/tech_vocabulary.txt`، زي backend وdatasets وmicroservices
  - الكلمات اللي فيها `-` لو أجزاءها سليمة، زي co-ordinated وmulti-skilled
  - كلمة اتقسمت نصين بسبب الـ PDF، زي "nati onal"، لأن دي مش غلطة الطالب
- **مابنفحصش** الـ header وقسم الـ contact (فيهم أسماء وعناوين).

⚠️ **حدود معروفة:**
- اسم مكتوب small، زي "benha" أو "capcut"، بيتحسب غلطة **لو مش مكتوب capital في أي مكان تاني في نفس الـ CV**. من v0.6: لو "Benha University" موجودة في Education، "benha" مابتتحسبش غلطة.
- الكلمة الغلط اللي بتطلع كلمة صحيحة تانية مش بتتمسك. مثلًا "collage" بدل "college".

### ✅ P2 (Merna قررت): الـ CVs اللي اتقرت بالـ OCR

الـ OCR **مقفول** في الـ build ده (D3)، فالسؤال ده مش هيحصل دلوقتي. لو اتفعّل بعدين: الـ OCR بيعمل أخطاء مش موجودة في الأصل. في التجربة اتطلّعت كلمات زي `acommitted` (أصلها "a committed") و`jin` (أيقونة اتقرت كحروف). الخيارات:
- **(ب) — ✅ اتقرر (D4):** المعيار مايتحسبش، وبالتالي **مفيش score** والـ error بيقول السبب (`reason: text_from_ocr`).
- **(أ):** نطبّقه عادي. ده متنفّذ وبيتفعّل بسطر واحد (`OCR_SPELLING_POLICY = "apply"`).

## 4. Section Completeness — 30 🟡

5 عناصر، **كل عنصر بـ 6 نقط:**

| العنصر | يتحسب موجود لو |
|---|---|
| Contact | فيه email أو رقم تليفون في أي مكان |
| Summary | قسم Summary أو Profile أو Objective مش فاضي |
| Education | قسم Education مش فاضي |
| Skills | قسم Skills مش فاضي |
| Experience **أو** Projects | واحد منهم على الأقل مش فاضي. الطالب في سنة أولى ممكن مايكونش عنده Experience، فالمشاريع بتكفي |

❓ **سؤال R4:** الـ Summary يفضل إجباري؟ وقسم Certifications يتضاف؟

---

## Feedback (نصوص ثابتة، master §11 Constructive Framing)

لكل معيار ماخدش الدرجة الكاملة بترجع رسالة ثابتة مش متولّدة من LLM:

| المعيار | الرسالة |
|---|---|
| github_link | Add a link to your GitHub profile so reviewers can see your code. |
| quantified_achievements | Add numbers to your achievements — how many users, how much faster, what percentage, how many features. |
| spelling | Fix the spelling mistakes we found: *{الكلمات}*. |
| section_completeness | Add the missing CV sections: *{الأقسام}*. |

❓ **سؤال R5 (Salma/Nada):** محتاجين نسخة عربي من الرسايل دي؟

---

## النتايج على العينة (نفس الـ rubric)

| العينة | الـ scores |
|---|---|
| 8 CVs لطلاب CS (ATS، ببيانات وهمية) | 100 · 100 · 100 · 100 · **90** · 100 · 100 · 100. الـ 90 بسبب إن فيه سطرين بس فيهم أرقام |
| 7 CVs حقيقية نصها اتقرا مباشرة (طب وأسنان وهندسة) | 80 · 64 · 80 · 50 · 44 · 44 · 34. مفيش ولا واحد فيهم GitHub، وأغلبهم من غير أرقام |
| 3 CVs كانت محتاجة OCR | الـ OCR **مقفول** في الـ build ده (D3)، فبيرجعوا رسالة تطلب PDF نصي |

لما جربت الـ spelling على الـ CVs الحقيقية، الـ checker مسك أخطاء حقيقية زي `technal` و`writting` و`thef`. وفي نفس الوقت اتصلحت false positives كانت بتطلع زي `nati onal` و`co-ordinated` و`impactful`، وكلمات من لينكات مكسورة على سطرين.

⚠️ الـ 8 CVs اللي بياناتهم وهمية مكتوبة عشان تبقى ATS مثالية، فإنها تاخد 100 **مش دليل** إن الـ rubric كويس. الاختبار الحقيقي هيبقى على الـ 20 CV في الأسبوع 4.
