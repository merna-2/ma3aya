# Ma3aya Backend

FastAPI + PostgreSQL + SQLAlchemy + Alembic. كود واحد بثلاث نسخ تراكمية، وكل نسخة بتفتح الـ APIs الخاصة بيها في Swagger.

| النسخة | اللي تقدر تجربه | Alembic revision |
| --- | --- | --- |
| 1 | Register، Login، JWT refresh، Logout، وبيانات الحساب | `0001_auth` |
| 2 | كل اللي سبق، مع Careers، Onboarding، Assessment، وSkill Gap | `0002_student_journey` |
| 3 | كل اللي سبق، مع Roadmap، Progress، ومعاينة وتأكيد إعادة الخطة. Readiness تفحص المسار والتقييم | `0004_readiness_evidence` |

الـ base path ثابت في النسخ الثلاث `/api/v1`. رقم النسخة في الجدول هو إصدار التسليم.

## التشغيل على جهاز كل طالب

لو هتشغّل Python وPostgreSQL مباشرة على Windows، اتبع [دليل التشغيل من غير Docker](docs/run-on-windows.md). الخطوات التالية للتشغيل بـ Docker.

1. ثبّت Docker Desktop وافتحه. على Windows استخدم Linux containers. لو الجهاز عنده Docker Engine وCompose بالفعل، تقدر تستخدمهم. [دليل Docker Compose](https://docs.docker.com/compose/install/)
2. من PowerShell افتح فولدر المشروع ثم نفّذ:

   ```powershell
   cd backend
   docker compose version
   Copy-Item .env.example .env
   ```

3. افتح `.env`، غيّر `JWT_SECRET` لقيمة عشوائية خاصة بيك، وعدّل `BACKEND_RELEASE` حسب النسخة. لتوليد قيمة من غير تثبيت Python على الجهاز:

   ```powershell
   docker run --rm python:3.13-slim python -c "import secrets; print(secrets.token_hex(32))"
   ```

4. شغّل النسخة المطلوبة. الأوامر دي مفيدة للتبديل المؤقت من PowerShell، وكل سطر إعداد بيتبعه نفس أمر التشغيل:

   | النسخة | اختارها من PowerShell | أول تجربة في Swagger |
   | --- | --- | --- |
   | 1 | `$env:BACKEND_RELEASE = "1"` | Register ثم Login ثم Authorize ثم `GET /auth/me` |
   | 2 | `$env:BACKEND_RELEASE = "2"` | Login ثم Careers ثم Onboarding ثم Assessment ثم Skill Gap |
   | 3 | `$env:BACKEND_RELEASE = "3"` | رحلة النسخة 2 ثم إنشاء Roadmap وتحديث أول خطوة |

   ```powershell
   docker compose up -d --build --wait
   docker compose ps
   ```

   على macOS/Linux انسخ الملف بـ `cp .env.example .env` واستخدم مثلاً `BACKEND_RELEASE=2 docker compose up -d --build --wait`. متغير PowerShell في الجدول بياخد الأولوية على `.env` في التيرمنال الحالي. للرجوع لإعداد الملف استخدم `Remove-Item Env:BACKEND_RELEASE`.

5. افتح [Swagger UI](http://localhost:8000/docs) أو [OpenAPI JSON](http://localhost:8000/openapi.json). [Health](http://localhost:8000/health) يعرض رقم النسخة وحالة قاعدة البيانات. وثائق Swagger بتستخدم ملفات JS وCSS من CDN، والـ JSON متاح مباشرة من التطبيق.

Docker يشغّل PostgreSQL ويستنى يكون جاهز، وبعدها التطبيق يعمل Alembic upgrade تلقائي لحد النسخة المختارة. الانتقال من 1 إلى 2 إلى 3 يحافظ على الحسابات والبيانات في Docker volume. لو شغّلت واجهة API أقدم بعد ترقية قاعدة البيانات، التطبيق يفتح الـ endpoints القديمة ويستخدم المخطط الأحدث.

```powershell
docker compose logs -f api
docker compose exec api python -m alembic current
docker compose down
```

`down` يوقف الحاويات ويحتفظ بالـ volume. لو المنفذ 8000 مشغول غيّر `API_PORT` في `.env` واستخدمه في الروابط. لو PostgreSQL اتعمل بالفعل، قيمة `POSTGRES_PASSWORD` في `.env` لازم تطابق الباسورد اللي اتعمل بيه الـ volume.

## التسليم والتجربة

- [عقد الـ APIs وخطوات تجربة رحلة الطالب](docs/api-handoff.md)
- OpenAPI للاستيراد في Swagger Editor أو Postman [Version 1](docs/openapi-v1.json) · [Version 2](docs/openapi-v2.json) · [Version 3](docs/openapi-v3.json)
- Postman Collections جاهزة للتجربة [Version 1](docs/ma3aya-v1.postman_collection.json) · [Version 2](docs/ma3aya-v2.postman_collection.json) · [Version 3](docs/ma3aya-v3.postman_collection.json)
- [المخطط العلاقي المقترح والجداول](docs/database.md)
- [خطة الـ GitHub branches والـ PRs ومراجعة الفريق](docs/github-workflow.md)

## الاختبارات

شغّل الـ stack قبل اختبار PostgreSQL. الأمر التالي بيعمل schema اختبار مؤقت لكل اختبار قاعدة بيانات، وبيشغّل كمان اختبارات الـ graph.

```powershell
docker compose exec -e MA3AYA_TEST_POSTGRES=1 api python -m pytest -q -p no:cacheprovider
```

لتشغيل نفس اختبارات التطبيق محلياً باستخدام SQLite للاختبارات:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -m pytest -q
```

`app/models.py` فيه الـ Models، و`migrations/versions/` تُطبّق تغييرات الجداول. كل مجموعة APIs في ملف باسمها تحت `app/`. حساب الـ Roadmap متقسّم بين `prerequisite_graph.py` و`roadmap_generator.py`.
