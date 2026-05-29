# Telegram Todo Bot — To'liq qo'llanma

## Loyiha maqsadi
Xodimlar uchun kunlik vazifa kuzatuvchi Telegram bot.
- Ertalab: "Bugun nima qilasiz?" so'rovi
- Kechqurun: har bir vazifani "Bajardingizmi?" tekshiruvi  
- Admin: kun oxirida kimlar nima qildi/qilmadi hisoboti
- Bajarilmaganlar ertangi kunga avtomatik o'tadi

---

## BIRINCHI QADAM — Kerakli narsalar

### 1. BOT_TOKEN olish
1. Telegramda **@BotFather** ni oching
2. `/newbot` yozing
3. Bot ismi yozing (masalan: `Ishchi Vazifalar`)
4. Bot username yozing (masalan: `ishchi_vazifa_bot`) — oxiri `bot` bilan tugashi shart
5. BotFather token beradi: `1234567890:ABCdefGhIJKlmNoPQRsTUvWxYZ`

### 2. ADMIN_IDS olish
1. Telegramda **@userinfobot** ga `/start` yozing
2. `Your ID: 123456789` — shu raqam sizning ID ingiz
3. Bir nechta admin bo'lsa, har biri @userinfobot dan o'z ID sini olsin

### 3. Python o'rnatish (agar yo'q bo'lsa)
- https://python.org dan yuklab o'rnating
- O'rnatishda "Add to PATH" ni belgilang

---

## IKKINCHI QADAM — Loyihani yaratish

Quyidagi barcha fayllarni **bir papkaga** yarating (masalan `D:\botlar\kasb-bot\`):

### `requirements.txt`
```
python-telegram-bot==20.7
apscheduler==3.10.4
pytz==2024.1
python-dotenv==1.0.0
```

### `.env`
```
BOT_TOKEN=bu_yerga_botfather_dan_olingan_token
ADMIN_IDS=bu_yerga_sizning_telegram_id
```
Bir nechta admin: `ADMIN_IDS=111111111,222222222`

### `database.py`
```python
import sqlite3
import logging
from datetime import date, timedelta
from collections import defaultdict

DB_PATH = "todo_bot.db"
logger = logging.getLogger(__name__)

def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn

def init_db():
    with get_conn() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                user_id   INTEGER PRIMARY KEY,
                username  TEXT DEFAULT '',
                full_name TEXT DEFAULT '',
                is_admin  INTEGER DEFAULT 0,
                is_active INTEGER DEFAULT 1,
                created_at TEXT DEFAULT (datetime('now'))
            );
            CREATE TABLE IF NOT EXISTS tasks (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id      INTEGER NOT NULL,
                task_date    TEXT NOT NULL,
                text         TEXT NOT NULL,
                done         INTEGER DEFAULT 0,
                carried_over INTEGER DEFAULT 0,
                created_at   TEXT DEFAULT (datetime('now'))
            );
            CREATE TABLE IF NOT EXISTS daily_submissions (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id      INTEGER NOT NULL,
                sub_date     TEXT NOT NULL,
                confirmed    INTEGER DEFAULT 0,
                UNIQUE(user_id, sub_date)
            );
            CREATE TABLE IF NOT EXISTS settings (
                key        TEXT PRIMARY KEY,
                value      TEXT NOT NULL,
                label      TEXT DEFAULT '',
                updated_at TEXT DEFAULT (datetime('now'))
            );
        """)
    logger.info("Database initialized.")

DEFAULT_SETTINGS = {
    "morning_time":      ("08:00",           "Ertalab so'rov vaqti (HH:MM)"),
    "evening_time":      ("20:00",           "Kechki tekshiruv vaqti (HH:MM)"),
    "report_time":       ("22:00",           "Admin hisoboti vaqti (HH:MM)"),
    "timezone":          ("Asia/Tashkent",   "Vaqt mintaqasi"),
    "morning_msg":       ("🌅 Xayrli tong, {name}!\n\nBugun nima qilmoqchisiz?\nBarcha vazifalaringizni *bir xabarda* yozing 👇", "Ertalabki xabar"),
    "evening_intro":     ("🌙 *Kechki tekshiruv vaqti!*\nKeling, bugungi vazifalarni birma-bir ko'rib chiqamiz.", "Kechki kirish xabari"),
    "carried_over_msg":  ("📌 *Kecha bajarilmagan vazifalar* (bugunga o'tkazildi):\n\n{tasks}", "O'tkazilgan vazifalar xabari"),
}

def init_settings():
    with get_conn() as conn:
        for key, (value, label) in DEFAULT_SETTINGS.items():
            conn.execute("INSERT OR IGNORE INTO settings (key, value, label) VALUES (?,?,?)", (key, value, label))

def get_setting(key):
    with get_conn() as conn:
        row = conn.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        if row:
            return row["value"]
        d = DEFAULT_SETTINGS.get(key)
        return d[0] if d else ""

def set_setting(key, value):
    with get_conn() as conn:
        conn.execute("INSERT INTO settings (key,value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=datetime('now')", (key, value))

def get_all_settings():
    with get_conn() as conn:
        return conn.execute("SELECT key, value, label FROM settings ORDER BY key").fetchall()

def upsert_user(user_id, username, full_name):
    with get_conn() as conn:
        conn.execute("INSERT INTO users (user_id, username, full_name) VALUES (?,?,?) ON CONFLICT(user_id) DO UPDATE SET username=excluded.username, full_name=excluded.full_name", (user_id, username or "", full_name or ""))

def set_admin(user_id, is_admin=True):
    with get_conn() as conn:
        conn.execute("UPDATE users SET is_admin=? WHERE user_id=?", (1 if is_admin else 0, user_id))

def is_admin(user_id):
    with get_conn() as conn:
        row = conn.execute("SELECT is_admin FROM users WHERE user_id=?", (user_id,)).fetchone()
        return bool(row and row["is_admin"])

def get_all_users():
    with get_conn() as conn:
        return conn.execute("SELECT * FROM users WHERE is_active=1 ORDER BY full_name").fetchall()

def get_admins():
    with get_conn() as conn:
        return conn.execute("SELECT * FROM users WHERE is_admin=1 AND is_active=1").fetchall()

def has_submitted_today(user_id, today):
    with get_conn() as conn:
        return conn.execute("SELECT id FROM daily_submissions WHERE user_id=? AND sub_date=?", (user_id, today)).fetchone() is not None

def mark_submission(user_id, today):
    with get_conn() as conn:
        conn.execute("INSERT INTO daily_submissions (user_id, sub_date, confirmed) VALUES (?,?,1) ON CONFLICT(user_id, sub_date) DO UPDATE SET confirmed=1", (user_id, today))

def save_tasks(user_id, task_date, texts):
    with get_conn() as conn:
        conn.execute("DELETE FROM tasks WHERE user_id=? AND task_date=?", (user_id, task_date))
        conn.executemany("INSERT INTO tasks (user_id, task_date, text) VALUES (?,?,?)", [(user_id, task_date, t.strip()) for t in texts if t.strip()])

def get_tasks(user_id, task_date):
    with get_conn() as conn:
        return conn.execute("SELECT * FROM tasks WHERE user_id=? AND task_date=? ORDER BY id", (user_id, task_date)).fetchall()

def get_pending_tasks(user_id, task_date):
    with get_conn() as conn:
        return conn.execute("SELECT * FROM tasks WHERE user_id=? AND task_date=? AND done=0 ORDER BY id", (user_id, task_date)).fetchall()

def mark_task(task_id, done):
    with get_conn() as conn:
        conn.execute("UPDATE tasks SET done=? WHERE id=?", (1 if done else 0, task_id))

def carry_over_tasks(user_id, from_date, to_date):
    with get_conn() as conn:
        pending = conn.execute("SELECT text FROM tasks WHERE user_id=? AND task_date=? AND done=0", (user_id, from_date)).fetchall()
        if not pending:
            return 0
        existing = {r["text"] for r in conn.execute("SELECT text FROM tasks WHERE user_id=? AND task_date=?", (user_id, to_date)).fetchall()}
        new = [r["text"] for r in pending if r["text"] not in existing]
        if new:
            conn.executemany("INSERT INTO tasks (user_id, task_date, text, carried_over) VALUES (?,?,?,1)", [(user_id, to_date, t) for t in new])
        return len(new)

def get_all_tasks_for_date(task_date):
    with get_conn() as conn:
        return conn.execute("SELECT t.*, u.full_name, u.username FROM tasks t JOIN users u ON t.user_id=u.user_id WHERE t.task_date=? ORDER BY u.full_name, t.id", (task_date,)).fetchall()

def get_users_without_tasks(task_date):
    with get_conn() as conn:
        return conn.execute("SELECT u.* FROM users u WHERE u.is_active=1 AND u.user_id NOT IN (SELECT DISTINCT user_id FROM tasks WHERE task_date=?)", (task_date,)).fetchall()

def build_report(report_date):
    tasks    = get_all_tasks_for_date(report_date)
    no_tasks = get_users_without_tasks(report_date)
    if not tasks and not no_tasks:
        return f"📊 *{report_date} hisoboti*\n\nHali ma'lumot yo'q."
    by_user = defaultdict(list)
    for t in tasks:
        by_user[t["user_id"]].append(t)
    lines = [f"📊 *{report_date} hisoboti*\n"]
    for uid, utasks in by_user.items():
        name = utasks[0]["full_name"] or utasks[0]["username"] or str(uid)
        done = sum(1 for t in utasks if t["done"])
        lines.append(f"\n👤 *{name}*  ({done}/{len(utasks)} ✅)")
        for t in utasks:
            icon = "✅" if t["done"] else "❌"
            co   = " _(o'tkazilgan)_" if t["carried_over"] else ""
            lines.append(f"  {icon} {t['text']}{co}")
    if no_tasks:
        lines.append("\n\n📭 *Hech narsa kiritmagan:*")
        for u in no_tasks:
            lines.append(f"  — {u['full_name'] or u['username'] or str(u['user_id'])}")
    return "\n".join(lines)
```

### `scheduler.py`
```python
import logging
from datetime import date, timedelta
import pytz
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from telegram import InlineKeyboardButton, InlineKeyboardMarkup
import database as db

logger = logging.getLogger(__name__)

def today_str():    return date.today().strftime("%Y-%m-%d")
def yesterday_str():return (date.today()-timedelta(days=1)).strftime("%Y-%m-%d")

async def job_morning(app):
    logger.info("Ertalabki xabarlar...")
    today, yesterday = today_str(), yesterday_str()
    for user in db.get_all_users():
        uid  = user["user_id"]
        name = user["full_name"] or user["username"] or str(uid)
        try:
            pending = db.get_pending_tasks(uid, yesterday)
            if pending:
                n = db.carry_over_tasks(uid, yesterday, today)
                if n:
                    task_list = "\n".join(f"  ⚠️ {t['text']}" for t in pending)
                    await app.bot.send_message(uid, db.get_setting("carried_over_msg").format(tasks=task_list), parse_mode="Markdown")
            await app.bot.send_message(uid, db.get_setting("morning_msg").format(name=name), parse_mode="Markdown")
            app.bot_data.setdefault("waiting_tasks", set()).add(uid)
        except Exception as e:
            logger.warning(f"Ertalab ({uid}): {e}")

async def job_evening(app):
    logger.info("Kechki tekshiruv...")
    today = today_str()
    for user in db.get_all_users():
        uid   = user["user_id"]
        tasks = db.get_tasks(uid, today)
        if not tasks:
            continue
        try:
            await app.bot.send_message(uid, db.get_setting("evening_intro"), parse_mode="Markdown")
            app.bot_data.setdefault("evening_tasks", {})[uid] = [dict(t) for t in tasks]
            app.bot_data.setdefault("evening_idx",   {})[uid] = 0
            await _send_evening_task(app, uid, [dict(t) for t in tasks], 0)
        except Exception as e:
            logger.warning(f"Kechki ({uid}): {e}")

async def _send_evening_task(app, chat_id, tasks, idx):
    task = tasks[idx]
    kb = [[
        InlineKeyboardButton("✅ Ha",  callback_data=f"ev_done_{task['id']}"),
        InlineKeyboardButton("❌ Yo'q", callback_data=f"ev_skip_{task['id']}"),
    ]]
    await app.bot.send_message(
        chat_id,
        f"🌙 *Kechki tekshiruv* ({idx+1}/{len(tasks)})\n\n📌 {task['text']}\n\nBajardingizmi?",
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(kb)
    )

async def evening_next(app, uid):
    tasks = app.bot_data.get("evening_tasks", {}).get(uid)
    if not tasks:
        return
    idx = app.bot_data.get("evening_idx", {}).get(uid, 0) + 1
    app.bot_data["evening_idx"][uid] = idx
    if idx < len(tasks):
        await _send_evening_task(app, uid, tasks, idx)
    else:
        all_tasks  = db.get_tasks(uid, today_str())
        done_count = sum(1 for t in all_tasks if t["done"])
        await app.bot.send_message(uid, f"🎉 Kechki tekshiruv tugadi!\n\nNatija: *{done_count}/{len(all_tasks)}* vazifa bajarildi.", parse_mode="Markdown")
        app.bot_data.get("evening_tasks", {}).pop(uid, None)
        app.bot_data.get("evening_idx",   {}).pop(uid, None)

async def job_report(app):
    logger.info("Admin hisoboti...")
    report = db.build_report(today_str())
    for admin in db.get_admins():
        try:
            await app.bot.send_message(admin["user_id"], report, parse_mode="Markdown")
        except Exception as e:
            logger.warning(f"Hisobot ({admin['user_id']}): {e}")

def _parse_time(t):
    h, m = t.strip().split(":")
    return int(h), int(m)

def create_scheduler(app):
    tz = pytz.timezone(db.get_setting("timezone"))
    s  = AsyncIOScheduler(timezone=tz)
    _add_jobs(s, app)
    return s

def _add_jobs(s, app):
    mh,mm = _parse_time(db.get_setting("morning_time"))
    eh,em = _parse_time(db.get_setting("evening_time"))
    rh,rm = _parse_time(db.get_setting("report_time"))
    s.add_job(job_morning, "cron", hour=mh, minute=mm, args=[app], id="morning", replace_existing=True)
    s.add_job(job_evening, "cron", hour=eh, minute=em, args=[app], id="evening", replace_existing=True)
    s.add_job(job_report,  "cron", hour=rh, minute=rm, args=[app], id="report",  replace_existing=True)
    logger.info(f"Jobs: {db.get_setting('morning_time')} / {db.get_setting('evening_time')} / {db.get_setting('report_time')}")

def reload_scheduler(s, app):
    for jid in ("morning","evening","report"):
        j = s.get_job(jid)
        if j: j.remove()
    _add_jobs(s, app)
    logger.info("Scheduler qayta yuklandi.")
```

### `admin_handlers.py`
```python
import logging
from datetime import date, timedelta
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
import database as db
from scheduler import reload_scheduler

logger = logging.getLogger(__name__)
S_EDIT = "editing_setting_key"

def today_str():     return date.today().strftime("%Y-%m-%d")
def yesterday_str(): return (date.today()-timedelta(days=1)).strftime("%Y-%m-%d")

def is_admin_user(user_id):
    from config import ADMIN_IDS
    return user_id in ADMIN_IDS or db.is_admin(user_id)

async def cmd_admin(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not is_admin_user(update.effective_user.id):
        await update.message.reply_text("⛔ Ruxsat yo'q.")
        return
    await update.message.reply_text("🔧 *Admin Panel*", parse_mode="Markdown", reply_markup=_admin_kb())

def _admin_kb():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📊 Bugungi hisobot",    callback_data="adm_report_today")],
        [InlineKeyboardButton("📅 Kechagi hisobot",    callback_data="adm_report_yesterday")],
        [InlineKeyboardButton("⚙️ Sozlamalar",         callback_data="adm_settings")],
        [InlineKeyboardButton("👥 Foydalanuvchilar",   callback_data="adm_users")],
        [InlineKeyboardButton("🔔 Test: ertalab",      callback_data="adm_test_morning")],
        [InlineKeyboardButton("🌙 Test: kechki",       callback_data="adm_test_evening")],
    ])

async def admin_callback(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q    = update.callback_query
    data = q.data
    await q.answer()
    if not is_admin_user(q.from_user.id):
        return

    if data == "adm_report_today":
        await q.edit_message_text(db.build_report(today_str()), parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ Orqaga", callback_data="adm_back")]]))

    elif data == "adm_report_yesterday":
        await q.edit_message_text(db.build_report(yesterday_str()), parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ Orqaga", callback_data="adm_back")]]))

    elif data == "adm_settings":
        settings = db.get_all_settings()
        lines = ["⚙️ *Sozlamalar*\n"]
        kb    = []
        for s in settings:
            lines.append(f"• `{s['key']}` = `{s['value']}`")
            kb.append([InlineKeyboardButton(f"✏️ {(s['label'] or s['key'])[:40]}", callback_data=f"adm_edit_{s['key']}")])
        kb.append([InlineKeyboardButton("⬅️ Orqaga", callback_data="adm_back")])
        await q.edit_message_text("\n".join(lines), parse_mode="Markdown", reply_markup=InlineKeyboardMarkup(kb))

    elif data.startswith("adm_edit_"):
        key = data[len("adm_edit_"):]
        ctx.user_data[S_EDIT] = key
        cur   = db.get_setting(key)
        label = next((s["label"] for s in db.get_all_settings() if s["key"]==key), key)
        await q.edit_message_text(
            f"✏️ *{label}*\n\nHozirgi qiymat: `{cur}`\n\nYangi qiymatni yozing:",
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("❌ Bekor", callback_data="adm_settings")]])
        )

    elif data == "adm_users":
        users = db.get_all_users()
        lines = ["👥 *Foydalanuvchilar:*\n"]
        kb    = []
        for u in users:
            role = "👑" if u["is_admin"] else "👤"
            name = u["full_name"] or u["username"] or str(u["user_id"])
            lines.append(f"{role} {name} (`{u['user_id']}`)")
            lbl  = ("Admin olish: " if u["is_admin"] else "Admin qilish: ") + name[:20]
            kb.append([InlineKeyboardButton(lbl, callback_data=f"adm_toggle_{u['user_id']}")])
        kb.append([InlineKeyboardButton("⬅️ Orqaga", callback_data="adm_back")])
        await q.edit_message_text("\n".join(lines), parse_mode="Markdown", reply_markup=InlineKeyboardMarkup(kb))

    elif data.startswith("adm_toggle_"):
        uid = int(data[len("adm_toggle_"):])
        db.set_admin(uid, not db.is_admin(uid))
        users = db.get_all_users()
        lines = ["👥 *Foydalanuvchilar:*\n"]
        kb    = []
        for u in users:
            role = "👑" if u["is_admin"] else "👤"
            name = u["full_name"] or u["username"] or str(u["user_id"])
            lines.append(f"{role} {name} (`{u['user_id']}`)")
            lbl  = ("Admin olish: " if u["is_admin"] else "Admin qilish: ") + name[:20]
            kb.append([InlineKeyboardButton(lbl, callback_data=f"adm_toggle_{u['user_id']}")])
        kb.append([InlineKeyboardButton("⬅️ Orqaga", callback_data="adm_back")])
        await q.edit_message_text("\n".join(lines), parse_mode="Markdown", reply_markup=InlineKeyboardMarkup(kb))

    elif data == "adm_test_morning":
        from scheduler import job_morning
        await q.edit_message_text("⏳ Ertalabki xabarlar yuborilmoqda...")
        await job_morning(ctx.application)
        await q.message.reply_text("✅ Ertalabki xabarlar yuborildi.")

    elif data == "adm_test_evening":
        from scheduler import job_evening
        await q.edit_message_text("⏳ Kechki tekshiruv boshlanmoqda...")
        await job_evening(ctx.application)
        await q.message.reply_text("✅ Kechki tekshiruv boshlandi.")

    elif data == "adm_back":
        await q.edit_message_text("🔧 *Admin Panel*", parse_mode="Markdown", reply_markup=_admin_kb())

async def handle_setting_input(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    key = ctx.user_data.get(S_EDIT)
    if not key:
        return False
    import re
    value = update.message.text.strip()
    if key in ("morning_time","evening_time","report_time"):
        if not re.match(r"^\d{1,2}:\d{2}$", value):
            await update.message.reply_text("⚠️ Format: `HH:MM` — masalan `09:30`", parse_mode="Markdown")
            return True
    db.set_setting(key, value)
    ctx.user_data.pop(S_EDIT, None)
    if key in ("morning_time","evening_time","report_time","timezone"):
        s = ctx.bot_data.get("scheduler")
        if s:
            reload_scheduler(s, ctx.application)
            await update.message.reply_text(f"✅ `{key}` = `{value}` saqlandi.\n🔄 Jadval qayta yuklandi!", parse_mode="Markdown")
            return True
    await update.message.reply_text(f"✅ `{key}` = `{value}` saqlandi.", parse_mode="Markdown")
    return True
```

### `config.py`
```python
import os
from dotenv import load_dotenv
load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
_raw      = os.getenv("ADMIN_IDS", "")
ADMIN_IDS = [int(x.strip()) for x in _raw.split(",") if x.strip().isdigit()]

if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN .env faylida yo'q!")
```

### `bot.py`
```python
import re, logging
from datetime import date, timedelta
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, ContextTypes, filters
import config, database as db
from scheduler import create_scheduler, evening_next
from admin_handlers import cmd_admin, admin_callback, handle_setting_input, is_admin_user

logging.basicConfig(format="%(asctime)s | %(levelname)-8s | %(message)s", level=logging.INFO)
logger = logging.getLogger(__name__)

S_WAITING = "waiting_tasks"
S_RAW     = "raw_tasks"

def today_str(): return date.today().strftime("%Y-%m-%d")

def parse_tasks(text):
    tasks = []
    for line in text.splitlines():
        line    = line.strip()
        cleaned = re.sub(r"^(\d+[\.\)]\s*|[-•*►]\s*)", "", line).strip()
        if cleaned:
            tasks.append(cleaned)
    return tasks

async def cmd_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    db.upsert_user(user.id, user.username or "", user.full_name or "")
    if user.id in config.ADMIN_IDS:
        db.set_admin(user.id, True)

    if db.get_tasks(user.id, today_str()):
        await cmd_tasks(update, ctx)
        return

    await update.message.reply_text(
        f"Salom, {user.first_name}! 👋\n\n"
        "Bu korporativ vazifa kuzatuvchi bot.\n"
        "Har kuni ertalab sizdan kunlik rejalaringizni so'rayman, "
        "kechqurun esa birga tekshiramiz ✅\n\n"
        "Hoziroq boshlaylik — bugungi vazifalaringizni yozing 👇\n\n"
        "_Har bir vazifani yangi qatorga:_\n"
        "`Uchrashuv tayinlash\nHisobotni yuborish\nSport`",
        parse_mode="Markdown"
    )
    ctx.user_data[S_WAITING] = True

async def cmd_tasks(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    user  = update.effective_user
    tasks = db.get_tasks(user.id, today_str())
    if not tasks:
        await update.message.reply_text("📭 Bugun hali vazifalar kiritilmagan.\n/settasks — kiritish uchun")
        return
    done  = sum(1 for t in tasks if t["done"])
    lines = [("✅ " if t["done"] else "⬜ ") + t["text"] + (" _(o'tkazilgan)_" if t["carried_over"] else "") for t in tasks]
    await update.message.reply_text(f"📋 *Bugungi vazifalar* ({done}/{len(tasks)} ✅):\n\n" + "\n".join(lines), parse_mode="Markdown")

async def cmd_settasks(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    db.upsert_user(update.effective_user.id, update.effective_user.username or "", update.effective_user.full_name or "")
    ctx.user_data[S_WAITING] = True
    await update.message.reply_text("📝 Vazifalarni yozing — barini bir xabarda, har biri yangi qatorga:")

async def cmd_help(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "ℹ️ *Qanday ishlaydi?*\n\n"
        "1️⃣ Har kuni ertalab xabar keladi\n"
        "2️⃣ Barcha vazifalarni bir xabarda yozasiz\n"
        "3️⃣ Tasdiqlaysiz\n"
        "4️⃣ Kechqurun Ha/Yo'q bilan tekshiramiz\n"
        "5️⃣ Bajarilmaganlar ertangi kunga o'tadi",
        parse_mode="Markdown"
    )

async def handle_message(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    text = update.message.text.strip()
    db.upsert_user(user.id, user.username or "", user.full_name or "")

    if is_admin_user(user.id) and await handle_setting_input(update, ctx):
        return

    if user.id in ctx.bot_data.get("waiting_tasks", set()):
        ctx.user_data[S_WAITING] = True
        ctx.bot_data["waiting_tasks"].discard(user.id)

    if not ctx.user_data.get(S_WAITING):
        await update.message.reply_text("ℹ️ Buyruqlar:\n/tasks /settasks /help")
        return

    tasks = parse_tasks(text)
    if not tasks:
        await update.message.reply_text("⚠️ Hech narsa tushunilmadi. Qayta yozing.")
        return

    ctx.user_data[S_RAW]     = tasks
    ctx.user_data[S_WAITING] = False
    preview  = "\n".join(f"  {i+1}. {t}" for i,t in enumerate(tasks))
    existing = db.has_submitted_today(user.id, today_str())
    prefix   = "⚠️ Bugun allaqachon kiritgansiz. Almashtirilaydimi?\n\n" if existing else ""
    kb = [[
        InlineKeyboardButton("✅ Ha, to'g'ri",     callback_data="confirm_yes"),
        InlineKeyboardButton("✏️ Qayta kiritaman", callback_data="confirm_no"),
    ]]
    await update.message.reply_text(f"{prefix}📋 {len(tasks)} ta vazifa saqlanaydimi?\n\n{preview}\n\nHamma vazifalaringizni kiritdingizmi?", reply_markup=InlineKeyboardMarkup(kb))

async def handle_callback(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q    = update.callback_query
    user = q.from_user
    data = q.data
    await q.answer()

    if data.startswith("adm_"):
        await admin_callback(update, ctx)
        return

    if data == "confirm_yes":
        tasks = ctx.user_data.pop(S_RAW, [])
        if not tasks:
            await q.edit_message_text("⚠️ Xatolik. /settasks dan boshlang.")
            return
        db.save_tasks(user.id, today_str(), tasks)
        db.mark_submission(user.id, today_str())
        preview = "\n".join(f"  {i+1}. {t}" for i,t in enumerate(tasks))
        await q.edit_message_text(f"✅ {len(tasks)} ta vazifa saqlandi!\n\n{preview}\n\nKechqurun birga tekshiramiz 💪")

    elif data == "confirm_no":
        ctx.user_data.pop(S_RAW, None)
        ctx.user_data[S_WAITING] = True
        await q.edit_message_text("✏️ Qaytadan yozing — barini bir xabarda:")

    elif data.startswith("ev_done_") or data.startswith("ev_skip_"):
        done    = data.startswith("ev_done_")
        task_id = int(data.split("_")[-1])
        db.mark_task(task_id, done)
        await q.edit_message_text(q.message.text + ("\n\n✅ Bajarildi!" if done else "\n\n❌ Bajarilmadi"))
        await evening_next(ctx.application, user.id)

def main():
    db.init_db()
    db.init_settings()
    for aid in config.ADMIN_IDS:
        db.upsert_user(aid, "", "Admin")
        db.set_admin(aid, True)

    app = Application.builder().token(config.BOT_TOKEN).build()
    app.add_handler(CommandHandler("start",    cmd_start))
    app.add_handler(CommandHandler("help",     cmd_help))
    app.add_handler(CommandHandler("tasks",    cmd_tasks))
    app.add_handler(CommandHandler("settasks", cmd_settasks))
    app.add_handler(CommandHandler("admin",    cmd_admin))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    app.add_handler(CallbackQueryHandler(handle_callback))

    scheduler = create_scheduler(app)
    app.bot_data["scheduler"] = scheduler
    scheduler.start()

    logger.info(f"Bot ishga tushdi | {db.get_setting('morning_time')} / {db.get_setting('evening_time')} / {db.get_setting('report_time')} | {db.get_setting('timezone')}")
    app.run_polling(drop_pending_updates=True)

if __name__ == "__main__":
    main()
```

---

## UCHINCHI QADAM — Ishga tushirish

```bash
pip install -r requirements.txt
python bot.py
```

Muvaffaqiyatli bo'lsa terminalda:
```
Bot ishga tushdi | 08:00 / 20:00 / 22:00 | Asia/Tashkent
```

---

## MUAMMOLAR VA YECHIMLARI

### `ModuleNotFoundError: No module named 'telegram'`
```bash
pip install -r requirements.txt
```

### `BOT_TOKEN .env faylida yo'q!`
`.env` faylini tekshiring — `BOT_TOKEN=...` to'g'ri yozilganmi?

### Bot javob bermayapti
- Token to'g'rimi? @BotFather dan yangi token oling
- Bot bloklanmagan bo'lsin

### `pip` ishlamayapti (Windows)
```bash
python -m pip install -r requirements.txt
```

---

## Serverga joylashtirish

```ini
# /etc/systemd/system/todo_bot.service
[Unit]
Description=Todo Bot
After=network.target

[Service]
Type=simple
User=ubuntu
WorkingDirectory=/home/ubuntu/kasb-bot
ExecStart=/home/ubuntu/kasb-bot/venv/bin/python bot.py
Restart=always
RestartSec=10
Environment=PYTHONUNBUFFERED=1

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now todo_bot
sudo journalctl -u todo_bot -f
```
