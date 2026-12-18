# Taxonomy files — source

| File | Rows | SHA-256 |
|---|---|---|
| `skills.csv` | 56 skills | `6935e2c4c0861f1896511028eb5bcf94de8e860a53dea8a4fe8073b33bdefe28` |
| `skill_aliases.csv` | 387 aliases (v2) | `6c52e9ddb9caf3cbd93fc1d95aa2c1288d5be60865cf3572dc116304261ac7b2` |

**المصدر:** الـ backend repo (V3) من المسار `migrations/data/0005_aya_taxonomy/`. ده نفس الـ Taxonomy اللي الـ readiness spec بتاعة Merna معتمدة عليه.
**المالك:** Aya. **ماتعدّليش الملفات دي هنا.** أي تعديل يحصل في المصدر عند Aya، وبعدين نسخة جديدة تتنقل هنا ويتحدّث الجدول ده.
**v2 (2026-12-16):** من `taxonomy_updated_1.zip` بتاع Aya. `skill_aliases.csv` بس اللي اتغير (+35 و−3)، وعدّى `load_taxonomy.py --validate-only`. الملفات التانية متطابقة مع v1.

**الحالة (v1):** ✅ اتأكدنا إنها آخر نسخة: الملفين متطابقين byte-by-byte مع `taxonomy_updated.zip` بتاع Aya، وكل ملفات الـ zip التانية متطابقة كمان مع الـ backend. والـ loader هنا بيطبّق نفس فحوصات `load_taxonomy.py`: مفيش alias مربوط بمهارتين، ومفيش اسم مهارة بيبقى alias لمهارة تانية.

بعد الربط مع الـ backend في الأسبوع 3، الـ analyzer هيقرا من جداول `skills` و`skill_aliases` في قاعدة البيانات بدل الملفات دي.
