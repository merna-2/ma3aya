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
