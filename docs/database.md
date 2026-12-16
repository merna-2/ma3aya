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
```

| الإصدار | الجداول | ملاحظات |
| --- | --- | --- |
| 1 | `students`, `auth_sessions` | Email فريد وArgon2 للـ password. JWT بيرتبط بجلسة قابلة للإلغاء. |
| 2 | `student_profiles`, `careers`, `skills`, `skill_aliases`, `skill_prerequisites`, `career_required_skills`, `question_bank`, `assessments`, `student_skills` | المحاولة بتخزن IDs الأسئلة ومستويات المهارة الناتجة. مهارة الطالب تحتفظ بمستوى التشخيص ومستوى الـ Roadmap، والـ gap يستخدم الأعلى. |
| 3 | `roadmaps`, `roadmap_items`, `roadmap_snapshots` | خطة حالية واحدة لكل طالب، وكل حفظ للخطة أو للتقدم بيسجّل snapshot. |

بيانات البداية في [catalog migration](../migrations/data/0002_catalog.json) فيها 12 مسار، 27 مهارة و35 سؤال، مع aliases ومتطلبات بين المهارات. راجعوا IDs المهارات، الأسئلة، المدد، والعلاقات مع Aya وMayada. تغييرات بيانات الكتالوج بعد ما الفريق يطبّق النسخة 2 تنزل في migration جديدة عشان باقي الأجهزة تاخد نفس التحديث.

حالة الاستكشاف بتمثلها علاقة career اختيارية. خدمات اكتشاف التخصص، تحليل الـ CV، الـ Mentor، وباقي ميزات المنصة لها نطاق مستقل في مواصفات المشروع. المسار التأسيسي هنا جاهز للتجربة من غير CV أو خدمات خارجية.
