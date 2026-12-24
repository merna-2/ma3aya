# Ma3aya Backend V3

ابدأ من فولدر backend بعد فك الضغط، وتأكّد إن Docker Desktop شغال. التشغيل الأول يحتاج إنترنت لتنزيل صور Docker والمكتبات.

```powershell
cd backend
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
$env:BACKEND_RELEASE = "3"
docker compose up -d --build --wait
```

افتح Swagger على http://localhost:8000/docs. الـ OpenAPI المرفق في docs/openapi-v3.json.
لو عندك نسخة سابقة شغالة، استخدم نفس إعدادات الاتصال وكلمة مرور PostgreSQL. الـ API بتطبّق `0005_aya_taxonomy` تلقائياً على قاعدة البيانات الموجودة.

Version 3 تعرض خمسة مسارات نشطة من Taxonomy Aya. Readiness تتحقق من المسار والتقييم؛ الدرجة الفعلية تحتاج ربط محرك الحساب ومصدر نتائج CV.

لإيقاف الخدمات مع الاحتفاظ ببيانات PostgreSQL استخدم `docker compose down`.

## AI Mentor (Version 4)

`BACKEND_RELEASE=4` يفتح `/api/v1/mentor/*` ويطبّق migration `0008_mentor`. محتاج `GEMINI_API_KEY` في `.env` وموديل الـ embeddings في فولدر `models/` (`python download_model.py`)؛ من غيرهم الـ Mentor بيرد بالـ safe fallback.

الـ score في رد الـ Mentor بيتحسب بنفس طريقة `GET /readiness`. الـ fairness statement والخطوة التالية بيطلعوا بلغة الرد من `docs/readiness/messages_catalog.json` (`core/readiness_texts.py`)، و`Employability Score: X/100` بيفضل بالإنجليزي في اللغتين.
