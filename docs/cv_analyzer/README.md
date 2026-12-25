# Ma3aya — CV Analyzer (NLP & CV)

**Owner:** Nayera · **Stages done:** 1 (Text Extraction) + 2 (Sections & Skills) + 3 (CV Score — draft) من 5 · **Versions:** `extract-0.5` · `cv-0.5` · `cv-score-0.5-draft` · Taxonomy v2

الـ module ده بياخد ملف CV (PDF أو DOCX أو صورة PNG/JPG)، ويطلّع منه النص، ويقسّمه لأقسام، ويستخرج المهارات كـ **Canonical Skill IDs** من الـ Taxonomy بتاعة Aya، ويطلّع كمان قايمة بالمصطلحات اللي مالقاش ليها مقابل (`unmatched_terms`). الـ extraction (Stage 1) مكتوب كجزء من الـ **Central Document Processing Service** (master spec §9)، فمابيعرفش حاجة عن المهارات، وينفع يتستخدم بعد كده في رفع الـ curriculum.

## التشغيل

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate    |  Linux/Mac: source .venv/bin/activate
pip install -r requirements-dev.txt
python -m pytest -q                    # المفروض: 141 passed, 1 skipped (الـ skip: Tesseract مش متسطّب)
python scripts/evaluate_skills.py      # precision/recall على الـ 8 CVs
```

**OCR (SUP-5، D20–D22):** الـ PDF المتصوّر scan وصور PNG/JPG بيتقروا بـ **Tesseract (English)**، والـ Docker image فيه `tesseract-ocr`. ولو بتشغّلي من غير Docker، لازم تسطّبي Tesseract (على Windows من صفحة UB Mannheim، وتضيفيه للـ PATH)، ومن غيره الـ tests بتاعة الـ OCR بيتعملها skip. الكلمات اللي الـ OCR مش متأكد منها (confidence أقل من 85) مابتتحسبش غلط إملاء، والملف اللي أكتر من 30% من كلماته كده بيتعلّم low quality. التفاصيل والأرقام في `ocr_eval.md`.

## تجربيه على CV حقيقي

```bash
python -m cv_analyzer path/to/cv.pdf              # التحليل الكامل: أقسام + مهارات + unmatched
python -m cv_analyzer path/to/cv.docx --extract   # Stage 1 بس
python -m cv_analyzer path/to/cv.docx --text      # النص بس
```

⚠️ أي CV حقيقي بتجربي عليه يتحط في فولدر `samples/` (متضاف في `.gitignore`) ويبقى من غير اسم أو تليفون أو إيميل. **ممنوع أي CV حقيقي يترفع على GitHub.**

## الاستخدام من الكود

```python
from cv_analyzer import extract_text, CVProcessingError

try:
    result = extract_text(file_bytes, "cv.pdf")
    result.text       # النص، والسطور محفوظة
    result.links      # hyperlinks + URLs من النص (مهمة لمعيار الـ GitHub)
    result.method     # "text" | "ocr" | "mixed"
except CVProcessingError as e:
    e.code, e.http_status, e.to_envelope()   # {success:false, error:{code,message,details}}
```

## Stage 2: الأقسام والمهارات

```python
from cv_analyzer.analyzer import analyze_file, analyze_text
a = analyze_file(file_bytes, "cv.pdf")
a.sections_found     # ["summary", "education", "experience", "projects", "skills", ...]
a.skills             # [SkillFound(skill_code="fastapi", level=2, found_in=["experience","projects"], matched_terms=["FastAPI"]), ...]
a.unmatched_terms    # ["Java", "C++", "Postman"]  ← مابنخمّنش، بتتراجع مع Aya
```

- **الأقسام:** العناوين المعروفة زي Education وWork Experience وProjects وTechnical Skills وCertifications، وبتتحوّل لأسماء موحّدة. الكلام اللي قبل أول عنوان هو الـ `header`.
- **المطابقة:** بتشمل الـ aliases واسم المهارة الرسمي. مش حساسة لحالة الحروف، وبتطابق الكلمة كاملة بس، فـ `js` مش هتطابق جوه `json`. والـ term الأطول هو اللي بيكسب، فـ "GitHub Actions" بتروح `ci_cd` مش `git`. وفيه تسامح مع الـ `-` والمسافات والجمع: "offline-first" وLLMs وWeb API.
- **Ambiguous terms** زي `rest` و`provider` و`caching`: دي كلمات عادية بالإنجليزي، فبتتحسب **بس** جوه قايمة مهارات (قسم Skills، أو سطر "Project — tech, tech")، مش جوه جملة. القايمة في `normalizer.py`، ومحتاجة مراجعة Aya.
- **الـ level (✅ اتقرر، D1):** المهارة اللي اتذكرت بس تاخد 1، واللي اتستخدمت في Projects أو Experience أو Publications تاخد 2. الـ CV مابيدّيش 3 أبدًا.
- **مفيش تخمين:** أي مصطلح مش في الـ Taxonomy بيروح `unmatched_terms`. والـ spoken languages والـ qualifiers زي "basic" والتواريخ مابتتحسبش.
- **الدقة على 8 CVs:** precision 1.00 وrecall 0.98 (الجولة 2). التفاصيل والحدود في `docs/skill_extraction_eval.md`.

## Stage 3: الـ CV Score (draft)

```python
a = analyze_file(file_bytes, "cv.pdf")
a.status           # "DONE" | "FAILED"   ·   a.evaluation: "complete" | "partial"
a.cv_score         # {"value": 80 أو None, "breakdown": [كل معيار + status/reason], "feedback": [{code, params, message}]}
a.cv_score_error   # None، أو {"code": "CV_SCORE_UNAVAILABLE", ...} لو معيار ماتحسبش (مفيش overall score)
analyze_file(data, name, on_step=print)   # file_received → text_extracted → detecting_skills → evaluating_criteria
```

الأوزان من الـ spec: GitHub 20، وAchievements 30، وSpelling 20، وSections 30. لكن **إزاي النقط بتتوزع جوه كل معيار ده draft** ومستني موافقة الفريق، والتفاصيل في `docs/cv_score_rubric.md`. الإملاء بيستخدم `pyspellchecker`، ودي dependency جديدة محتاجة موافقة.

## Stage 1: بيعمل إيه بالظبط

| الحالة | النتيجة |
|---|---|
| امتداد غير `.pdf` أو `.docx` (ومنهم `.doc` القديم) | `UNSUPPORTED_FILE_TYPE` |
| ملف فاضي | `FILE_EMPTY` |
| أكبر من 5 MB (مؤقت) | `FILE_TOO_LARGE` |
| محتوى مش PDF أو DOCX فعلًا، أو ملف مقطوع | `FILE_CORRUPTED` |
| PDF أو DOCX عليه password | `FILE_PASSWORD_PROTECTED` |
| PDF متصوّر scan | بيتقرا بـ Tesseract صفحة صفحة (`method: "ocr"` أو `"mixed"`)، ومعاه `ocr_quality`. ولو الـ OCR مقفول (`enable_ocr=False`): `NO_TEXT_FOUND` (`reason: scanned_pdf`) |
| صورة PNG أو JPG | بتتقرا بالـ OCR (D22)، بعد ما تتعدل حسب EXIF. وصورة بايظة أو امتدادها مش مطابق: `FILE_CORRUPTED` |
| صور تانية (HEIC وWEBP وGIF…) | `UNSUPPORTED_FILE_TYPE` (`reason: image_file`) |
| OCR مقروء وحش (> 30% كلمات مش متأكد منها) | `DONE` + `partial`، و`cv_score_error.reason = "ocr_low_quality"` (D21) |
| PDF معمول عمودين (sidebar) | بيتقرا عمود عمود، مش سطر بسطر |
| مفيش نص كفاية حتى بعد الـ OCR | `NO_TEXT_FOUND` |
| أكتر من 30% من الحروف عربي (مؤقت) | `CV_NOT_ENGLISH` (master spec §4.1) |

**DOCX:** بيقرا الـ body والجداول والـ text boxes والـ header والـ footer، ولو فيه text box متخزن مرتين بياخده مرة واحدة. وبيطلّع الـ hyperlinks المستخبية ورا كلام، زي لينك GitHub مكتوب عليه "My GitHub".
**التنظيف:** NFKC (بيفك الـ ligatures زي "ﬁ")، وكل أشكال الـ bullets بتبقى "- "، وبيشيل حروف `(cid:x)` البايظة مع warning، **ومحافظ على السطور** عشان الـ Section detection يعتمد عليها.

## Limitations معروفة

- الـ CVs اللي معمولة **عمودين** في PDF بتتقرا عمود عمود. اتجرب على عينة حقيقية (`docs/real_cv_check.md`)، بس التصميمات اللي فيها 3 أعمدة أو أكتر لسه مااتجربتش.
- في الـ CVs المعمولة صورة (OCR)، التواريخ ممكن تطلع بعيد عن البنود بتاعتها، والـ OCR ممكن يعمل أخطاء إملاء مش موجودة في الأصل.
- فحص الإنجليزي heuristic بسيط بيعتمد على نسبة الحروف العربي، ومش language detection.
- القيم المكتوب جنبها PROVISIONAL في `cv_analyzer/config.py` محتاجة موافقة الفريق. التفاصيل في `docs/open_questions.md`.

## الملفات

```
cv_analyzer/
  extraction.py   # Stage 1: extract_text + validation + OCR + cleaning
  sections.py     # Stage 2: تقسيم الـ CV لأقسام
  taxonomy.py     # تحميل skills.csv + skill_aliases.csv بتوع Aya
  normalizer.py   # SkillNormalizer: term → skill_code
  analyzer.py     # CVAnalyzer: أقسام + مهارات + levels + unmatched + cv_score
  scoring.py      # Stage 3: CV Score (draft rubric)
  data/taxonomy/  # نسخة من ملفات Aya + SOURCE.md
  data/tech_vocabulary.txt  # كلمات تقنية صحيحة مش موجودة في الـ dictionary
  errors.py       # error codes + الرسايل + HTTP mapping المقترح
  config.py       # كل الحدود في مكان واحد
  __main__.py     # CLI للتجربة
tests/            # 141 test. الملفات التجريبية بتتولّد in-memory، والـ 8 CVs في fixtures بياناتهم وهمية
scripts/evaluate_skills.py   # precision/recall
docs/
  output_schema.md    # مسودة شكل الـ JSON النهائي للـ CV Analysis
  decisions.md        # القرارات اللي اتاخدت (مين وإمتى وفين في الكود)
  open_questions.md   # الأسئلة اللي لسه مفتوحة
  real_cv_check.md        # Stage 1 على 10 CVs حقيقية (من غير بيانات شخصية)
  skill_extraction_eval.md  # Stage 2: الدقة وتحليل الأخطاء وunmatched لـ Aya
  cv_score_rubric.md        # Stage 3: قواعد الـ CV Score للمراجعة
```
