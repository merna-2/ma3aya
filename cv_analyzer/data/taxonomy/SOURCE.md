# Taxonomy files — source

| File | Rows | SHA-256 |
|---|---|---|
| `skills.csv` | 56 skills | `6935e2c4c0861f1896511028eb5bcf94de8e860a53dea8a4fe8073b33bdefe28` |
| `skill_aliases.csv` | 388 aliases (v3) | `77d9831e48b267de9585379d4c5b3824a5003c7be7a1acb33ab5cf1ae890e985` |
| `skill_ignore_phrases.csv` | 6 phrases (v3) | `2520591c6926b17fe82f2d21d19673acd8ef0b75eee40503965a51ca279e5a32` |

**المصدر:** الـ backend repo (V3) من المسار `migrations/data/0005_aya_taxonomy/`. ده نفس الـ Taxonomy اللي الـ readiness spec بتاعة Merna معتمدة عليه.
**المالك:** Aya. **ماتعدّليش الملفات دي هنا.** أي تعديل يحصل في المصدر عند Aya، وبعدين نسخة جديدة تتنقل هنا ويتحدّث الجدول ده.
**v3 (2026-12-21):** من `taxonomy_updated_2.zip` بتاع Aya، ونفس اللي migration `0006_skill_aliases` بتحطه في الـ DB. الـ aliases: اتشالوا `charts` و`provider` (كانوا بيعملوا false positives)، واتضافوا `flutter provider` و`provider package` و`node js`. واتضاف `skill_ignore_phrases.csv` (عمودين: phrase,reason): العبارات دي بتتمسح من النص قبل الـ matching، فمفيش مهارة تتمسك جواها (`SkillNormalizer`). `skills.csv` ماتغيرش (نفس المحتوى، الفرق في line endings بس).
**v2 (2026-12-16):** من `taxonomy_updated_1.zip` بتاع Aya. `skill_aliases.csv` بس اللي اتغير (+35 و−3)، وعدّى `load_taxonomy.py --validate-only`. الملفات التانية متطابقة مع v1.

**الحالة (v1):** ✅ اتأكدنا إنها آخر نسخة: الملفين متطابقين byte-by-byte مع `taxonomy_updated.zip` بتاع Aya، وكل ملفات الـ zip التانية متطابقة كمان مع الـ backend. والـ loader هنا بيطبّق نفس فحوصات `load_taxonomy.py`: مفيش alias مربوط بمهارتين، ومفيش اسم مهارة بيبقى alias لمهارة تانية.

بعد الربط مع الـ backend في الأسبوع 3، الـ analyzer هيقرا من جداول `skills` و`skill_aliases` في قاعدة البيانات بدل الملفات دي.
