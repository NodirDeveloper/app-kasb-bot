import logging
from datetime import date, timedelta
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
import pytz

import settings
import database

logger = logging.getLogger(__name__)

scheduler = AsyncIOScheduler()
_app = None

# Kechki interaktiv tekshiruv holati (uid → ma'lumotlar)
evening_tasks: dict = {}
evening_idx: dict = {}

# Ertalabki xabardan keyin vazifa kutilayotgan foydalanuvchilar
waiting_tasks: set = set()


def set_app(app):
    global _app
    _app = app


def _parse_time(t: str):
    h, m = map(int, t.split(":"))
    return h, m


def _tz():
    return pytz.timezone(settings.timezone())


async def job_morning():
    if not _app:
        return
    today = database.today_str()
    yesterday = (date.today() - timedelta(days=1)).isoformat()
    msg_template = settings.morning_msg()
    carried_template = settings.carried_over_msg()

    for user in database.get_all_users():
        uid = user["user_id"]
        name = user["full_name"] or user["username"] or str(uid)
        try:
            # 1. Kechagi bajarilmaganlarni bugunga o'tkazish
            pending = database.get_pending_tasks(uid, yesterday)
            if pending:
                n = database.carry_over_tasks(uid, yesterday, today)
                if n:
                    task_lines = "\n".join(f"⚠️ {t['text']}" for t in pending)
                    msg = carried_template.format(tasks=task_lines)
                    await _app.bot.send_message(uid, msg)

            # 2. Ertalabki so'rov
            msg = msg_template.format(name=name)
            await _app.bot.send_message(uid, msg)
            waiting_tasks.add(uid)
        except Exception as e:
            logger.warning("morning -> %s: %s", uid, e)


async def _send_evening_task(uid: int, tasks: list, idx: int):
    from telegram import InlineKeyboardButton, InlineKeyboardMarkup
    t = tasks[idx]
    n = len(tasks)
    kb = InlineKeyboardMarkup([[
        InlineKeyboardButton("✅ Ha", callback_data=f"ev_done_{t['id']}"),
        InlineKeyboardButton("❌ Yo'q", callback_data=f"ev_skip_{t['id']}"),
    ]])
    await _app.bot.send_message(
        uid,
        f"🌙 Kechki tekshiruv ({idx + 1}/{n})\n📌 {t['text']}\nBajardingizmi?",
        reply_markup=kb
    )


async def job_evening():
    if not _app:
        return
    today = database.today_str()
    intro = settings.evening_intro()

    for user in database.get_all_users():
        uid = user["user_id"]
        try:
            tasks = database.get_tasks(uid, today)
            if not tasks:
                continue
            tasks = [dict(t) for t in tasks]
            await _app.bot.send_message(uid, intro)
            evening_tasks[uid] = tasks
            evening_idx[uid] = 0
            await _send_evening_task(uid, tasks, 0)
        except Exception as e:
            logger.warning("evening -> %s: %s", uid, e)


async def evening_next(uid: int):
    tasks = evening_tasks.get(uid)
    if not tasks:
        return
    idx = evening_idx.get(uid, 0) + 1
    evening_idx[uid] = idx
    if idx < len(tasks):
        await _send_evening_task(uid, tasks, idx)
    else:
        fresh = database.get_tasks(uid, database.today_str())
        done_count = sum(1 for t in fresh if t["done"])
        total = len(fresh)
        await _app.bot.send_message(
            uid,
            f"🎉 Kechki tekshiruv tugadi! Natija: {done_count}/{total} bajarildi."
        )
        evening_tasks.pop(uid, None)
        evening_idx.pop(uid, None)


async def job_report():
    if not _app:
        return
    today = database.today_str()
    report = database.build_report(today)
    for admin in database.get_admins():
        try:
            await _app.bot.send_message(admin["user_id"], report)
        except Exception as e:
            logger.warning("report -> %s: %s", admin["user_id"], e)


def reload_scheduler():
    tz = _tz()
    mh, mm = _parse_time(settings.morning_time())
    eh, em = _parse_time(settings.evening_time())
    rh, rm = _parse_time(settings.report_time())

    for job_id in ("morning", "evening", "report"):
        if scheduler.get_job(job_id):
            scheduler.remove_job(job_id)

    scheduler.add_job(job_morning, CronTrigger(hour=mh, minute=mm, timezone=tz), id="morning")
    scheduler.add_job(job_evening, CronTrigger(hour=eh, minute=em, timezone=tz), id="evening")
    scheduler.add_job(job_report,  CronTrigger(hour=rh, minute=rm, timezone=tz),  id="report")


reschedule = reload_scheduler
