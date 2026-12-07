# Study Lock

اپ دسکتاپ پرتابل برای **قفل تمرکز مطالعه** روی ویندوز — با فرانت وب مدرن، تاریخ شمسی، برنامه‌ریزی هفتگی و آمار پیشرفت.

## امکانات

- **قفل تمرکز:** فقط پنجره‌های مجاز؛ بلاک Win / Alt+Tab / Alt+F4
- **داشبورد:** امتیاز تمرکز، حلقه هدف، نکته روز، هدف هفتگی، خط زمانی
- **برنامه‌ریزی هفتگی** با ویرایش، کپی به فردا، یادآوری toast
- **تاریخچه** با جستجو، یادداشت جلسه، حذف با Undo
- **آمار:** streak، تفکیک درس، heatmap ماه شمسی
- **پومودورو** + استراحت خودکار بعد از تکمیل جلسه
- **علاقه‌مندی درس‌ها** (Shift+کلیک روی چیپ)
- **میانبرها:** کلیدهای ۱–۶ برای صفحات، Ctrl+Enter شروع، Ctrl+Z بازگردانی
- **تم روشن / تاریک**، فونت فارسی Vazirmatn
- **بکاپ:** خروجی / ورودی JSON و CSV
- **پرتابل:** داده کنار برنامه در پوشه `data/`

## تست

```bat
python -m unittest tests.test_core -v
```

## اجرا از سورس

پیش‌نیاز: Python 3.10+ روی ویندوز

```bat
pip install -r requirements.txt
run.bat
```

یا:

```bat
python app\main.py
```

## نصب روی ویندوز (پیشنهادی)

1. فایل `StudyLock-Setup-1.0.0.exe` را از [Releases](https://github.com/MoeinSp/study-lock/releases) دانلود کن
2. ویزارد نصب را طی کن (مسیر، شورتکات دسکتاپ، منوی استارت)
3. از شورتکات **Study Lock** برنامه را باز کن
4. حذف نصب از Settings → Apps یا Uninstall در منوی استارت

داده مطالعه بعد از نصب اینجا ذخیره می‌شود:

`%LocalAppData%\StudyLock\data`

## ساخت نصب‌کننده و نسخه پرتابل

پیش‌نیاز: Python + [Inno Setup 6](https://jrsoftware.org/isinfo.php) (`winget install JRSoftware.InnoSetup`)

```bat
build_all.bat
```

خروجی‌ها:
- `dist\StudyLock-Setup-1.0.0.exe` — نصب‌کننده کامل با شورتکات
- `dist\StudyLock\StudyLock.exe` — نسخه پرتابل

شورتکات برای نسخه پرتابل:

```bat
powershell -ExecutionPolicy Bypass -File installer\create-portable-shortcut.ps1
```

## ساختار

```
app/          بک‌اند پایتون (قفل Win32، Store، API)
web/          فرانت HTML/CSS/JS
data/         study_data.json
build.spec    بسته‌بندی PyInstaller
```

## داده

فایل `data/study_data.json` همه جلسات، برنامه‌ها و تنظیمات را نگه می‌دارد. از داخل تنظیمات می‌توانی بکاپ بگیری یا داده قدیمی را وارد کنی.

## مجوز

MIT
