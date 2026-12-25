# CV Analysis — Output Schema (DRAFT v0.2)

**Owner:** Nayera · **Last update:** 2026-12-16، بعد ردود Aya وNada
**Status:** الحقول اللي عليها ✅ متنفّذة ومتختبرة في `cv-0.2`. والـ API contract نفسه (§1) **مسودة** للاتفاق مع Mayada وNour (Backend) وSalma (Frontend) وMerna قبل التنفيذ. قاعدة الـ Tracker: أي تغيير في شكل البيانات يتفق عليه ويتوثق قبل التنفيذ.
**Conventions:** JSON keys بـ `snake_case` · المهارات بتتعرّف بـ `skill_code` من `skills.csv` بتاع Aya · الـ errors بالـ envelope بتاع master spec §9.
**مبدأ النصوص (Nada، D-20):** الـ backend بيرجّع `code` و`params`، والواجهة بتعرض النص المعتمد باللغة المناسبة. الـ `message` الإنجليزي **fallback بس**، وأي نص بيظهر للطالب لازم Merna توافق عليه.

الـ ⚠️ معناها إن البند مستني قرار.

---

## 1. API contract (اقتراح — ⚠️ Mayada & Nour)

| Method | Path | Response |
|---|---|---|
| `POST` | `/api/v1/cv` (multipart، field اسمه `file`) | `202` ← `{success: true, data: {job_id, status: "PROCESSING", step: "file_received"}}` · أو HTTP error **فورًا** في حالات §1.2 |
| `GET` | `/api/v1/cv/jobs/{job_id}` | `{job_id, status, step, cv_id?, error?}` |
| `GET` | `/api/v1/cv/latest` | آخر analysis **ناجح** (§2)، أو `404 NO_CV` |

### 1.1 الحالات (مطابقة لـ SEQ 2 والـ design B-06)

| `status` | المعنى |
|---|---|
| `PROCESSING` | شغال. و`step` بيقول إحنا في أنهي خطوة (تحت) |
| `DONE` | خلص. و`evaluation` ∈ `complete` · `partial` (RC3-a) |
| `FAILED` | فشل، ومعاه `error {code, message, details}` |

`step` ∈ `file_received` → `text_extracted` → `detecting_skills` → `evaluating_criteria`، وده بيطابق الـ 4 خطوات اللي في B-06.
✅ الـ module بيبلّغ بكل خطوة عن طريق `analyze_file(..., on_step=callback)`، والـ background job يحفظها.
⚠️ **Merna:** مفيش `queued`. الاقتراح إن الـ job أول ما يتعمل يبقى `PROCESSING` و`step = file_received` (Nada).

### 1.2 أنهي error بيرجع إمتى (اقتراح — ⚠️ Mayada & Nour)

| وقت الـ upload: HTTP error، الواجهة B-05 | جوه الـ job: `status = FAILED`، الواجهة B-06 |
|---|---|
| `UNSUPPORTED_FILE_TYPE` (415) · `FILE_EMPTY` (422) · `FILE_TOO_LARGE` (413) | `FILE_CORRUPTED` · `FILE_PASSWORD_PROTECTED` · `NO_TEXT_FOUND` · `CV_NOT_ENGLISH` |

✅ متعرّفين في الكود: `errors.UPLOAD_TIME_ERRORS` و`errors.JOB_TIME_ERRORS`.

---

## 2. Analysis — `DONE`

```json
{
  "success": true,
  "data": {
    "cv_id": 12,
    "status": "DONE",
    "evaluation": "complete",
    "analyzed_at": "2026-12-20T14:03:00Z",
    "analyzer_version": "cv-0.2",

    "file": {"filename": "cv.pdf", "file_type": "pdf", "size_bytes": 183421, "page_count": 2},
    "extraction": {"method": "text", "ocr_pages": [], "warnings": [], "ocr_quality": null, "extractor_version": "extract-0.5"},
    "links": ["https://github.com/example", "https://linkedin.com/in/example"],

    "sections_found": ["summary", "education", "experience", "projects", "skills"],

    "skills": [
      {"skill_code": "fastapi", "skill_name": "FastAPI", "category": "Web", "level": 2,
       "found_in": ["skills", "projects"], "matched_terms": ["FastAPI"]},
      {"skill_code": "javascript", "skill_name": "JavaScript", "category": "Programming", "level": 1,
       "found_in": ["skills"], "matched_terms": ["JS", "ES6"]}
    ],
    "unmatched_terms": ["Java", "Firebase"],

    "cv_score": {
      "value": 70,
      "max": 100,
      "evaluation": "complete",
      "display_text": "CV Score: 70/100",
      "scoring_version": "cv-score-0.2-draft",
      "breakdown": [
        {"criterion": "github_link",             "status": "evaluated", "points": 20, "max": 20, "reason": null, "details": {"url": "https://github.com/example"}},
        {"criterion": "quantified_achievements", "status": "evaluated", "points": 20, "max": 30, "reason": null, "details": {"quantified_lines": 2}},
        {"criterion": "spelling",                "status": "evaluated", "points": 15, "max": 20, "reason": null, "details": {"misspelled": ["recieve"]}},
        {"criterion": "section_completeness",    "status": "evaluated", "points": 24, "max": 30, "reason": null, "details": {"missing": ["summary"]}}
      ],
      "feedback": [
        {"criterion": "quantified_achievements", "code": "FEW_QUANTIFIED_ACHIEVEMENTS", "params": {"found": 2, "for_full_points": 3}, "message": "…"},
        {"criterion": "spelling",                "code": "POSSIBLE_MISSPELLINGS",       "params": {"words": ["recieve"]},           "message": "…"},
        {"criterion": "section_completeness",    "code": "SECTIONS_MISSING",            "params": {"sections": ["summary"]},        "message": "…"}
      ]
    },
    "cv_score_error": null
  }
}
```

### Partial evaluation (design CD-06 / RC3-a)

لو معيار ماتحسبش، **مفيش overall score**: `value` و`display_text` بيبقوا `null` و`evaluation = "partial"`. لكن **كل المعايير بترجع**: اللي اتحسب بنقطه، واللي ماتحسبش بـ `status: "not_evaluated"` ومعاه `reason`. كده الواجهة تعرض "Not evaluated — [reason]".

```json
{"criterion": "spelling", "status": "not_evaluated", "points": null, "max": 20, "reason": "ocr_low_quality", "details": {}}
```

`reason` ∈ `ocr_low_quality` (D21) · `spell_checker_not_installed`

**OCR (D20–D22):** لو الـ CV اتقرا بالـ OCR، `extraction.ocr_quality` بيبقى `{"words": 303, "mean_confidence": 95.1, "uncertain_share": 0.017, "low_quality": false}`، وفي حالة الـ low quality بيتضاف warning اسمه `OCR_LOW_QUALITY`. الكلمات اللي الـ OCR مش متأكد منها **مابتتخزنش**، لأنها من نص الـ CV.
`cv_score_error` فيه `reason` في الـ top level، زي `{"code": "CV_SCORE_UNAVAILABLE", "reason": "ocr_low_quality", "message": "…", "details": {"criterion": "spelling", "reason": "ocr_low_quality"}}`. ولما الـ reason يبقى `ocr_low_quality`، الواجهة تطلب من الطالب **نسخة أوضح** (Merna، 2026-12-22).
وفي الحالة دي كمان بيرجع `cv_score_error = {code: "CV_SCORE_UNAVAILABLE", details: {criterion, reason}}`.

> ✅ **اتحسم (D18، Merna):** الـ analysis اللي مفيهوش overall score بيخلص **`DONE` + `partial`**، و`analyzer.PARTIAL_POLICY = "partial"`. القرار القديم D2 (`FAILED`) اتلغى، وده متطابق مع RC3-a والـ design CD-06.

### Field notes

| Field | القاعدة |
|---|---|
| `skills[].level` | ✅ D1: المهارة اللي اتذكرت بس تاخد 1، واللي في Projects أو Experience أو Publications تاخد 2. الـ CV مابيدّيش 3 |
| `skills[].found_in` | الأقسام اللي المهارة اتلاقت فيها: `header`، و`summary`، و`education`، و`experience`، و`projects`، و`skills`، و`certifications`، و`training`، و`achievements`، و`activities`، و`publications`، و`other` |
| `matched_terms` | الكلام زي ما اتكتب في الـ CV، عشان الـ Explainability (master §11) |
| `unmatched_terms` | تقنيات مالهاش مكان في الـ Taxonomy، ومابنخمّنش ليها ID. **Aya (2026-12-16):** دي بتتعرض للطالب كـ "مهارات مش متقيّمة". ⚠️ النص نفسه محتاج موافقة Merna |
| `cv_score.feedback[]` | `code` + `params` للواجهة، و`message` إنجليزي fallback. مفيش feedback لمعيار `not_evaluated` |
| `links` | كل الـ links اللي اتلاقت (hyperlinks + نص)، والـ GitHub link بيتاخد منها في الـ score |
| `projects` / `experience` / `certificates` | ⚠️ **لسه مش متنفّذين.** مقترحين من master §4.1، ومرتبطين بـ Q7/SUP-2 |

---

## 3. Analysis — `FAILED`

```json
{
  "success": true,
  "data": {
    "job_id": "8f1c…",
    "status": "FAILED",
    "error": {
      "code": "NO_TEXT_FOUND",
      "message": "…(fallback)…",
      "details": {"reason": "scanned_pdf"}
    }
  }
}
```

### Error codes

الواجهة بتحط السبب جوه template معتمد: B-05 "This file can't be used: [reason]. Choose another file." · B-06 "We couldn't analyze this CV: [reason]. Nothing was saved." (Nada). فالواجهة بتعتمد على `code` و`details`، والـ `message` fallback بس.

| code | HTTP (مقترح) | إمتى | `details` |
|---|---|---|---|
| `UNSUPPORTED_FILE_TYPE` | 415 | الامتداد مش `.pdf` أو `.docx` أو `.png` أو `.jpg`/`.jpeg` | `extension`، `allowed`، و`reason: "image_file"` لو صورة بنوع تاني (HEIC وWEBP…) |
| `FILE_EMPTY` | 422 | الملف 0 bytes | — |
| `FILE_TOO_LARGE` | 413 | أكبر من الحد (5 MB مؤقتًا، ⚠️ Mayada & Nour) | `size_bytes`، `max_bytes`، `max_mb` ← للـ "max size [value]" في الـ design |
| `FILE_CORRUPTED` | 422 | المحتوى مش مطابق للامتداد، أو الملف بايظ | `reason` (للصور: `not_an_image` · `unreadable_image`) |
| `FILE_PASSWORD_PROTECTED` | 422 | الملف عليه password | — |
| `NO_TEXT_FOUND` | 422 | مفيش نص كفاية | `reason`: `too_little_text` · `ocr_found_no_text` (الـ OCR اشتغل ومالقاش نص) · `scanned_pdf` و`ocr_unavailable` (لو الـ OCR مقفول أو Tesseract مش متسطب) |
| `CV_NOT_ENGLISH` | 422 | CV مش بالإنجليزي (master §4.1). الصياغة المعتمدة للسبب في الجدول تحت (N2) | `arabic_letter_ratio` |

### الواجهة (Nada، D25 — DL-056 وDL-057)

- **سطر الـ helper في رفع الـ CV (B-05 / CD-08):** "PDF, DOCX, PNG or JPG · English · max 5 MB"، وإنجليزي بس دلوقتي.
- **CD-06 + `cv_score_error.reason = "ocr_low_quality"`:** بتظهر الرسالة المعتمدة اللي تحت، ومعاها زرار **"Upload a clearer CV"**، والـ Spelling بيظهر **"Not evaluated"**. فمش محتاجين صياغة قصيرة للـ reason ده.
- **`extraction.ocr_quality`** مابيتعرضش كعلامة لوحده، لأن الحالة متغطية بالـ state بتاعة OCR low-quality.

### نصوص معتمدة (Merna، N9، 2026-12-22)

| الحالة | English | العربي |
|---|---|---|
| `cv_score_error.reason = "ocr_low_quality"` | We couldn't read this file clearly enough to score it. Please upload a clearer copy of your CV — a text-based PDF works best. | تعذّرت قراءة الملف بوضوح كافٍ لحساب الدرجة. يُرجى رفع نسخة أوضح من السيرة الذاتية، ويُفضَّل ملف PDF نصي. |
| `UNSUPPORTED_FILE_TYPE` (أي نوع مش مدعوم، صور أو غيرها) | This file type isn't supported. Please upload your CV as a PDF, DOCX, PNG or JPG. | نوع الملف غير مدعوم. يُرجى رفع السيرة الذاتية بصيغة PDF أو DOCX أو PNG أو JPG. |

الإنجليزي ده هو كمان الـ `message` اللي بيرجع من الـ API. والعربي بيتعرض من الواجهة (D-20).

⚠️ **Merna:** باقي الأسباب محتاجة صياغة قصيرة معتمدة قبل ما تظهر في الواجهة (Nada).

### نصوص معتمدة (Merna، N2 وN3 وN7، 2026-12-23)

**أسباب رفض الملف (N2)** بتتحط مكان [السبب] جوه templates الـ B-05 والـ B-06:

| code / reason | English | العربي |
|---|---|---|
| `UNSUPPORTED_FILE_TYPE` | its file type isn't supported | نوع الملف غير مدعوم |
| `FILE_EMPTY` | the file is empty | الملف فارغ |
| `FILE_TOO_LARGE` | it's larger than {max_mb} MB | حجمه أكبر من {max_mb} ميجابايت |
| `FILE_CORRUPTED` | the file is damaged or can't be opened | الملف تالف أو لا يمكن فتحه |
| `FILE_PASSWORD_PROTECTED` | it's protected with a password | الملف محمي بكلمة مرور |
| `NO_TEXT_FOUND` · `too_little_text` | it has too little text to analyze | يحتوي على نص قليل جدًا لا يكفي للتحليل |
| `NO_TEXT_FOUND` · `ocr_found_no_text` | we couldn't find any text in it | لم نجد فيه أي نص |
| `NO_TEXT_FOUND` · `scanned_pdf` / `ocr_unavailable` | it's a scanned image we can't read right now | الملف صورة ممسوحة لا يمكن قراءتها حاليًا |
| `CV_NOT_ENGLISH` | it isn't written in English | غير مكتوب باللغة الإنجليزية |

الـ templates بالعربي:
- **B-05:** "لا يمكن استخدام هذا الملف: [السبب]. يُرجى اختيار ملف آخر."
- **B-06:** "تعذّر تحليل هذه السيرة الذاتية: [السبب]. لم يُحفظ أي شيء."

| code | English | العربي |
|---|---|---|
| `POSSIBLE_MISSPELLINGS` (N3) | Check these words — they may be misspelled: {words} | قد تحتوي هذه الكلمات على أخطاء إملائية: {words} |
| `unmatched_terms` (N7) | Skills we don't assess yet: {terms} | مهارات لا نقيّمها حاليًا: {terms} |
| `GITHUB_LINK_MISSING` (N10، 2026-12-24) | Add a link to your GitHub, GitLab or Bitbucket profile so reviewers can see your code. | إضافة رابط حسابك على GitHub أو GitLab أو Bitbucket تساعد مَن يراجع الـ CV على رؤية الكود الخاص بك. |
