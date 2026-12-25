# CV Score — Rubric (DRAFT للمراجعة)

**Owner:** Nayera · **Version:** `cv-score-0.3-draft` · **Code:** `cv_analyzer/scoring.py`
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

## 1. GitHub Link (public code profile) — 20 ✅ (D27)

| الحالة | النقط |
|---|---|
| فيه لينك لـ profile أو repo على GitHub أو GitLab أو Bitbucket (`github.com/<user>`، `gitlab.com/<user>`، `bitbucket.org/<user>`)، سواء مكتوب في النص أو hyperlink مستخبي ورا كلمة | 20 |
| مفيش لينك | 0 |

- **معيار وجود بس (presence)** زي ما الـ spec بيسميه، فمفيش نص درجة.
- صفحات المواقع العامة زي `github.com/features` و`gitlab.com/explore` و`bitbucket.org/product` مش بتتحسب، وكلمة "GitHub" من غير لينك مش بتتحسب.
- ⚠️ **مابنتأكدش إن اللينك شغال**، لأن ده محتاج إنترنت وقت التحليل. ولو اتضاف بعدين، ده قرار جديد.
- ✅ **R1 (Merna، 2026-12-23):** GitLab وBitbucket بيتحسبوا، واسم المعيار في الـ contract فضل `github_link`.

## 2. Quantified Achievements — 30 ✅ (R2، R5)

بنعدّ **السطور** اللي فيها رقم بيقيس **الشغل أو نتيجته** (R5، Merna 2026-12-25)، زي "Reduced load time by 40%" و"12 endpoints" و"5,000 records"، في أقسام: Experience وProjects وAchievements وActivities وTraining وPublications.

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

## 3. Spelling — 20 ✅ (R3، `pyspellchecker==0.9.1`)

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

### ✅ الـ CVs اللي اتقرت بالـ OCR (SUP-5، D20 وD21، Merna 2026-12-22)

بيحل محل P2/D4. التفاصيل والأرقام في `ocr_eval.md`.
- **D20:** الـ Spelling بيتحسب عادي، بس الكلمة اللي الـ OCR قراها بـ confidence أقل من **85** (`config.OCR_MIN_CONFIDENCE`) مابتتحسبش غلطة. في التجربة اتشالت أخطاء الـ OCR (`jin` بثقة 50، و`acommitted` بثقة 75)، وفضلت أخطاء الطالبة الحقيقية (`technal` و`writting` و`thef`، بثقة من 90 لـ 92). **مفيش rescale** للمعايير التانية، لأن الـ rescale اتجرب وكان بيظلم الـ CV النضيف.
- **D21:** لو أكتر من **30%** من كلمات الـ OCR ثقتها أقل من 85 (`config.OCR_LOW_QUALITY_MAX_UNCERTAIN_SHARE`)، الـ Spelling بيبقى `not_evaluated` بسبب `ocr_low_quality`، ومفيش overall score، والـ analysis `DONE` + `partial`.
- الرقمين **مؤقتين لحد تقييم الأسبوع 4**.

## 4. Section Completeness — 30 ✅ (R4: الـ Summary إجباري)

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
| github_link | Add a link to your GitHub, GitLab or Bitbucket profile so reviewers can see your code. (N10) |
| quantified_achievements | Add numbers to your achievements — how many users, how much faster, what percentage, how many features. |
| spelling | Check these words — they may be misspelled: *{words}* (N3) |
| section_completeness | Add the missing CV sections: *{الأقسام}*. |

❓ **سؤال R5 (Salma/Nada):** محتاجين نسخة عربي من الرسايل دي؟

---

## النتايج على العينة (نفس الـ rubric)

| العينة | الـ scores |
|---|---|
| 8 CVs لطلاب CS (ATS، ببيانات وهمية) | 100 · 100 · 100 · 100 · **90** · 100 · 100 · 100. الـ 90 بسبب إن فيه سطرين بس فيهم أرقام |
| 7 CVs حقيقية نصها اتقرا مباشرة (طب وأسنان وهندسة) | 80 · 64 · 80 · 50 · 44 · 44 · 34. مفيش ولا واحد فيهم GitHub، وأغلبهم من غير أرقام |
| 3 CVs محتاجة OCR (scan وPNG وJPG) | 44 · 29 · 44، نفس اللي كانوا هياخدوه لو اترفعوا PDF نصي (D20، `ocr_eval.md`) |

لما جربت الـ spelling على الـ CVs الحقيقية، الـ checker مسك أخطاء حقيقية زي `technal` و`writting` و`thef`. وفي نفس الوقت اتصلحت false positives كانت بتطلع زي `nati onal` و`co-ordinated` و`impactful`، وكلمات من لينكات مكسورة على سطرين.

⚠️ الـ 8 CVs اللي بياناتهم وهمية مكتوبة عشان تبقى ATS مثالية، فإنها تاخد 100 **مش دليل** إن الـ rubric كويس. الاختبار الحقيقي هيبقى على الـ 20 CV في الأسبوع 4.
