# مخطط قاعدة البيانات للباك إند

مواصفات المشروع فيها قائمة جداول أولية. المخطط ده مشتق منها لنطاق Auth وOnboarding وAssessment وSkill Gap وRoadmap وProgress. أسماء الجداول المتفق عليها في الـ ERD الرسمي ممكن تتراجع مع الفريق قبل اعتماد المخطط.

```mermaid
erDiagram
    STUDENTS ||--o{ AUTH_SESSIONS : signs_in
    STUDENTS ||--o| STUDENT_PROFILES : configures
    CAREERS o|--o{ STUDENT_PROFILES : targets
    STUDENTS ||--o{ ASSESSMENTS : takes
    CAREERS o|--o{ ASSESSMENTS : focuses
    STUDENTS ||--o{ STUDENT_SKILLS : develops
    SKILLS ||--o{ STUDENT_SKILLS : tracks
    SKILLS ||--o{ SKILL_ALIASES : resolves
    SKILLS ||--o{ SKILL_PREREQUISITES : prerequisite
    SKILLS ||--o{ SKILL_PREREQUISITES : dependent
    SKILLS ||--o{ CAREER_REQUIRED_SKILLS : belongs
    CAREERS ||--o{ CAREER_REQUIRED_SKILLS : requires
    SKILLS ||--o{ QUESTION_BANK : tests
    STUDENTS ||--o| ROADMAPS : follows
    CAREERS o|--o{ ROADMAPS : guides
    ROADMAPS ||--o{ ROADMAP_ITEMS : contains
    ROADMAPS ||--o{ ROADMAP_SNAPSHOTS : records
    SKILLS ||--o{ ROADMAP_ITEMS : practices
    STUDENTS ||--o{ CV_ANALYSES : uploads
    CV_ANALYSES ||--o{ CV_SKILLS : finds
    SKILLS ||--o{ CV_SKILLS : matches
```

| الإصدار | الجداول | ملاحظات |
| --- | --- | --- |
| 1 | `students`, `auth_sessions` | Email فريد وArgon2 للـ password. JWT بيرتبط بجلسة قابلة للإلغاء. |
| 2 | `student_profiles`, `careers`, `skills`, `skill_aliases`, `skill_prerequisites`, `career_required_skills`, `question_bank`, `assessments`, `student_skills` | المحاولة بتخزن IDs الأسئلة ومستويات المهارة الناتجة. مهارة الطالب تحتفظ بمستوى التشخيص ومستوى الـ Roadmap، والـ gap يستخدم الأعلى. |
| 3 | `roadmaps`, `roadmap_items`, `roadmap_snapshots` | خطة حالية واحدة لكل طالب، وكل حفظ للخطة أو للتقدم بيسجّل snapshot. |
| 3 (`0007`) | `cv_analyses`, `cv_skills` | صف لكل CV مرفوع ومعاه الحالة والـ step والنتيجة. الملف ونص الـ CV مابيتخزنوش. `cv_skills.cv_level` منفصل عن `student_skills.assessment_level`، والـ Readiness بيقرا الـ CV Score والمهارات من آخر analysis `DONE`. |

النسخة 3 تستورد [Taxonomy Aya](../migrations/data/0005_aya_taxonomy/) من خلال `0005_aya_taxonomy`. الاختيارات الجديدة خمسة مسارات نشطة، مع 56 مهارة و50 سؤال. قاعدة البيانات تحتفظ بالمعرّفات والأسئلة القديمة عشان المحاولات والخطط الموجودة تفضل قابلة للقراءة. الطالب اللي محتفظ بمسار قديم يقدر يقرأ ملفه ويستكمل شغله، والمسارات القديمة مخفية من قائمة الاختيارات الجديدة.

حقول `requirement_type` و`alternative_group` وترتيب صفوف CSV محفوظة في `career_required_skills`. في الـ Skill Gap والـ Roadmap بدائل نفس المجموعة بتتحسب كمتطلب واحد. `career_skill_demand` بيحفظ المصدر والقيمة، والقيم الفاضية في ملف Aya بتدخل `NULL` ومن غير مساهمة في الأولوية. إكمال خطوة Roadmap تحديث للتقدم. فحص Readiness الحالي يحصر دليل التقييم في نتائج الأسئلة لنفس المسار، والدرجة الفعلية تستنى محرك الحساب ومصدر CV.

الـ migration بتشتغل على اتصال حي بقاعدة البيانات. الرجوع لبيانات الكتالوج قبل الترقية يتم باستعادة نسخة احتياطية.

حالة الاستكشاف بتمثلها علاقة career اختيارية. خدمات اكتشاف التخصص، تحليل الـ CV، الـ Mentor، وباقي ميزات المنصة لها نطاق مستقل في مواصفات المشروع. المسار التأسيسي هنا جاهز للتجربة من غير CV أو خدمات خارجية.
