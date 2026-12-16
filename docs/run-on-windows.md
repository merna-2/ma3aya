# شغّل Ma3aya على Windows مباشرة

اللي هيتشغّل على جهازك هو PostgreSQL كخدمة Windows، والـ Backend كبرنامج Python. افتح Swagger من المتصفح على نفس الجهاز. اختار رقم النسخة اللي عايز تجرّبها، وممكن ترقي نفس قاعدة البيانات من 1 إلى 2 إلى 3.

## 1. ثبّت البرامج

- ثبّت [Python 3.13 لـ Windows](https://www.python.org/downloads/windows/). على جهاز فيه Python بالفعل جرّب `python --version`، واستخدم `py -3.13 -m venv .venv` لو عندك أكتر من إصدار.
- ثبّت [PostgreSQL 17 لـ Windows](https://www.postgresql.org/download/windows/) مع pgAdmin أو SQL Shell. سيب المنفذ `5432` لو فاضي واختار باسورد حساب الإدارة `postgres`.

## 2. اعمل قاعدة البيانات مرة واحدة

في pgAdmin اتصل بالسيرفر المحلي بحساب `postgres`، وافتح **Query Tool** على قاعدة `postgres`. نفّذ الأمرين بشكل منفصل. بدّل `YOUR_OWN_DB_PASSWORD` بباسورد تختاره لحساب التطبيق.

```sql
CREATE ROLE ma3aya LOGIN PASSWORD 'YOUR_OWN_DB_PASSWORD';
```

```sql
CREATE DATABASE ma3aya OWNER ma3aya;
```

التشغيل المباشر بيستخدم قاعدة Windows اللي عملتها. بيانات Docker القديمة محفوظة في الـ volume بتاعها، ولو محتاج نفس السجلات هتحتاج تنقلها بتصدير واستيراد PostgreSQL.

## 3. نزّل مكتبات المشروع مرة واحدة

افتح PowerShell في جذر المشروع ونفّذ:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

الأوامر تستخدم Python من الـ virtual environment مباشرة. ده بيشتغل كمان لو تفعيل `Activate.ps1` مقفول على الجهاز.

## 4. شغّل النسخة اللي عايزها

من نفس فولدر `backend`:

```powershell
$env:BACKEND_RELEASE = "3"
$env:POSTGRES_HOST = "127.0.0.1"
$env:POSTGRES_DB = "ma3aya"
$env:POSTGRES_USER = "ma3aya"
$env:POSTGRES_PASSWORD = [System.Net.NetworkCredential]::new("", (Read-Host "PostgreSQL app password" -AsSecureString)).Password
$env:JWT_SECRET = & .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))"
$env:API_HOST = "127.0.0.1"
$env:API_PORT = "8000"
.\.venv\Scripts\python.exe -m app.run
```

بدّل `BACKEND_RELEASE` إلى `1` للحسابات، `2` لرحلة الطالب، أو `3` لكل الـ APIs. الأمر بيتصل بقاعدة البيانات ويطبّق الـ migrations المطلوبة تلقائياً. لما يشتغل، افتح [Health](http://127.0.0.1:8000/health) وبعدها [Swagger](http://127.0.0.1:8000/docs).

خلي التيرمنال مفتوح أثناء الاستخدام. استخدم **Ctrl+C** لإيقاف الـ Backend. لو فتحت تيرمنال جديد، اضبط المتغيرات تاني. استخدم نفس `JWT_SECRET` بين مرات التشغيل لو عايز التوكنات القديمة تفضل شغالة، واحفظه في مكان آمن خارج Git.

## تجربة من جهاز تاني على نفس الشبكة

نفّذ نفس خطوات التشغيل مع `$env:API_HOST = "0.0.0.0"` قبل تشغيل Python. اعرف عنوان Windows من `ipconfig` واستخدم `http://عنوان-الجهاز:8000/docs` من الجهاز التاني. لو Firewall مانع الاتصال، اسمح لمنفذ الـ API على الشبكة الخاصة فقط. ثبّت عنوان الـ Frontend في `CORS_ORIGINS` لو هيبعت الطلبات من origin مختلف. قاعدة البيانات تفضل متصلة بالـ Backend محلياً عبر `127.0.0.1`.

`127.0.0.1` بيخلي التطبيق متاح على نفس جهاز Windows وقت ما عملية Python شغّالة. `0.0.0.0` بيسمح بالوصول عبر الشبكات اللي Windows سامح بيها. تشغيل الـ API بالخطوات دي هو تشغيل تطوير على الجهاز.
