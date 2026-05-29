# Todo Bot — Claude Code Instructions

## Loyiha haqida
Bu Telegram boti kunlik vazifalarni kuzatib boradi.
Python + SQLite + python-telegram-bot 20.x + APScheduler.

## Fayl tuzilmasi
```
todo_bot/
├── CLAUDE.md          ← siz o'qiyotgan fayl
├── bot.py             ← asosiy bot, handlerlar, scheduler
├── database.py        ← SQLite bilan barcha CRUD amallar
├── config.py          ← .env o'qish va validatsiya
├── settings.py        ← runtime sozlamalar (vaqt, xabar matni — DB da saqlanadi)
├── admin_handlers.py  ← admin buyruqlari va callbacklari
├── scheduler.py       ← APScheduler jobs
├── requirements.txt
├── .env               ← BOT_TOKEN, ADMIN_IDS (git ga qo'shilmaydi)
└── README.md
```

## Ishga tushirish
```bash
pip install -r requirements.txt
cp .env.example .env   # to'ldiring
python bot.py
```

## Muhim qoidalar
- Barcha DB amallari `database.py` da, boshqa fayllar import qiladi
- Vaqtlar va xabar matnlari `settings` jadvalida saqlanadi (`.env` da emas)
- Admin sozlamalarni `/admin` → Sozlamalar orqali o'zgartiradi (kod yozmasdan)
- Har bir job alohida try/except ichida — bir foydalanuvchi xatosi boshqasini to'xtatmaydi
- `today_str()` → `YYYY-MM-DD`, barcha DB so'rovlari shu formatda

## Extend qilish
- Yangi admin buyruq qo'shish: `admin_handlers.py` ga handler, `bot.py` ga `add_handler`
- Yangi job: `scheduler.py` ga funksiya, `bot.py` da `scheduler.add_job`
- Yangi sozlama: `settings.py` da `DEFAULT_SETTINGS` ga qo'shing, DB avtomatik yaratadi

## Test qilish
```bash
# Ertalabki jobni qo'lda ishga tushirish:
python -c "import asyncio; from scheduler import job_morning; ..."
# Yoki botga /test_morning (faqat admin)
```
