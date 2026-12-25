# Taxonomy files — source

| File | Rows | SHA-256 |
|---|---|---|
| `skills.csv` | 56 skills | `6935e2c4c0861f1896511028eb5bcf94de8e860a53dea8a4fe8073b33bdefe28` |
| `skill_aliases.csv` | 441 aliases (2026-12-24، `list_only` = 1 في 54) | `3090d6e63d6b5c8fe8797f2f408e4d20b2935343437c3da0589adeedbc99de7e` |
| `skill_ignore_phrases.csv` | 6 phrases (v3) | `2520591c6926b17fe82f2d21d19673acd8ef0b75eee40503965a51ca279e5a32` |

**المصدر:** الـ backend repo (V3) من المسار `migrations/data/0005_aya_taxonomy/`. ده نفس الـ Taxonomy اللي الـ readiness spec بتاعة Merna معتمدة عليه.
**المالك:** Aya. **ماتعدّليش الملفات دي هنا.** أي تعديل يحصل في المصدر عند Aya، وبعدين نسخة جديدة تتنقل هنا ويتحدّث الجدول ده.
**2026-12-24 (aliases v4، `taxonomy_2026-12-24_aliases_v4.zip`):** Aya ضافت 45 alias من كلمتين (كلهم `list_only = 0`) للجمل اللي كانت فايتة في تقييم الأسبوع 4 (A10)، زي `express api` و`responsive pages` و`using statistics` و`works offline` و`screen navigation` و`collected logs` و`database tables` و`cleaned and preprocessed` و`created visualizations` و`evaluated models` (لـ `model_evaluation`). مفيش حاجة اتشالت، و`skills.csv` و`skill_ignore_phrases.csv` ماتغيروش. عدّى `load_taxonomy.py --validate-only`. وللـ DB، Mayada & Nour يستخدموا `skill_aliases_changes_pr11_to_v4.csv` بتاع Aya في migration 0009.
**2026-12-23 (aliases v3، `taxonomy_2026-12-23_aliases_v3.zip`):** Aya راجعت الـ 22 كلمة (A8) وعلّمت 13 منهم `list_only = 1`: data science، app development، mobile apps، web basics، data preparation، data modeling، visualization، mobile ui، mobile ux، local storage، secure storage، transformers، cnn. وبعد تقييم الأسبوع 4 (A9) ضافت 9 aliases: `responsive layout(s)`، `responsive styling`، `offline support`، `frontend tests`، `front end tests`، `front-end tests`، `statistics and probability`، `scripts for automation`. و`shell scripting` اتنقلت من `linux_cli` لـ `scripting_automation`، و`command line` بقت `list_only`. عدّى `load_taxonomy.py --validate-only`، و`skills.csv` و`skill_ignore_phrases.csv` ماتغيروش.
**v4 (2026-12-22):** من `taxonomy_updated_3.zip` بتاع Aya. `skill_aliases.csv` بقى `skill_code,alias,list_only`، بنفس الـ 388 alias من غير أي تغيير، و**40** منهم `list_only = 1`. الـ analyzer بيقرا العمود ده، وبيبقى هو المرجع بدل `AMBIGUOUS_TERMS` (D24). عدّى `load_taxonomy.py --validate-only`. `skill_ignore_phrases.csv` و`skills.csv` ماتغيروش في المحتوى. ⚠️ جدول `skill_aliases` في الـ DB لسه مفيهوش العمود ده، والـ analyzer مش محتاجه هناك (S12).
**v3 (2026-12-21):** من `taxonomy_updated_2.zip` بتاع Aya، ونفس اللي migration `0006_skill_aliases` بتحطه في الـ DB. الـ aliases: اتشالوا `charts` و`provider` (كانوا بيعملوا false positives)، واتضافوا `flutter provider` و`provider package` و`node js`. واتضاف `skill_ignore_phrases.csv` (عمودين: phrase,reason): العبارات دي بتتمسح من النص قبل الـ matching، فمفيش مهارة تتمسك جواها (`SkillNormalizer`). `skills.csv` ماتغيرش (نفس المحتوى، الفرق في line endings بس).
**v2 (2026-12-16):** من `taxonomy_updated_1.zip` بتاع Aya. `skill_aliases.csv` بس اللي اتغير (+35 و−3)، وعدّى `load_taxonomy.py --validate-only`. الملفات التانية متطابقة مع v1.

**الحالة (v1):** ✅ اتأكدنا إنها آخر نسخة: الملفين متطابقين byte-by-byte مع `taxonomy_updated.zip` بتاع Aya، وكل ملفات الـ zip التانية متطابقة كمان مع الـ backend. والـ loader هنا بيطبّق نفس فحوصات `load_taxonomy.py`: مفيش alias مربوط بمهارتين، ومفيش اسم مهارة بيبقى alias لمهارة تانية.

بعد الربط مع الـ backend في الأسبوع 3، الـ analyzer هيقرا من جداول `skills` و`skill_aliases` في قاعدة البيانات بدل الملفات دي.
