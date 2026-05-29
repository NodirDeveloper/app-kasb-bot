import logging
import re

from telegram import (
    Update, Message,
    InlineKeyboardButton, InlineKeyboardMarkup,
    ReplyKeyboardMarkup, KeyboardButton,
)
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler,
    MessageHandler, filters, ContextTypes,
)

import database
import scheduler as sched
from config import BOT_TOKEN, ADMIN_IDS

logging.basicConfig(
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)


# ── keyboards ─────────────────────────────────────────────────────────────────

def main_kb(is_admin: bool) -> ReplyKeyboardMarkup:
    if is_admin:
        rows = [
            [KeyboardButton("📋 Bugungi hisobot")],
            [KeyboardButton("⚙️ Sozlamalar"),   KeyboardButton("📢 Hammaga xabar")],
            [KeyboardButton("👤 Xodimga vazifa qo'shish"), KeyboardButton("📊 Xodim hisoboti")],
        ]
    else:
        rows = [
            [KeyboardButton("📝 Yangi vazifa"), KeyboardButton("📋 Vazifalar ro'yxati")],
        ]
    return ReplyKeyboardMarkup(rows, resize_keyboard=True, is_persistent=True)


BACK_KB = ReplyKeyboardMarkup([[KeyboardButton("⬅️ Orqaga")]], resize_keyboard=True)

_MAIN_BUTTONS = {
    "📝 Yangi vazifa", "📋 Vazifalar ro'yxati", "📋 Bugungi hisobot",
    "⚙️ Sozlamalar", "📢 Hammaga xabar",
    "👤 Xodimga vazifa qo'shish", "📊 Xodim hisoboti",
}


# ── helpers ───────────────────────────────────────────────────────────────────

def _is_admin(uid: int) -> bool:
    return uid in ADMIN_IDS


def _state(ctx: ContextTypes.DEFAULT_TYPE) -> str:
    return ctx.user_data.get("state", "main_menu")


def _set_state(ctx: ContextTypes.DEFAULT_TYPE, state: str):
    ctx.user_data["state"] = state


def parse_tasks(text: str) -> list:
    lines = text.strip().splitlines()
    result = []
    for line in lines:
        line = line.strip()
        line = re.sub(r'^\d+[.)]\s*', '', line)
        if line:
            result.append(line)
    return result


def _pending_text(pending: list) -> str:
    return "\n".join(f"{i + 1}. {t}" for i, t in enumerate(pending))


def _task_list_text(tasks: list) -> str:
    done_count = sum(1 for t in tasks if t["done"])
    lines = [f"📋 Bugungi vazifalar ({done_count}/{len(tasks)} ✅):\n"]
    for i, t in enumerate(tasks, 1):
        mark = "✅" if t["done"] else "⬜"
        suffix = " _(o'tkazilgan)_" if t["carried_over"] else ""
        lines.append(f"{mark} {i}. {t['text']}{suffix}")
    return "\n".join(lines)


def _task_list_kb(tasks: list) -> InlineKeyboardMarkup:
    kb = []
    for t in tasks:
        mark = "✅" if t["done"] else "⬜"
        label = f"{mark} {t['text']}"
        if len(label) > 40:
            label = label[:38] + "…"
        kb.append([InlineKeyboardButton(label, callback_data=f"toggle_task_{t['id']}")])
    kb.append([InlineKeyboardButton("❌ Yopish", callback_data="task_list_close")])
    return InlineKeyboardMarkup(kb)


def _clear_temp(ctx: ContextTypes.DEFAULT_TYPE):
    for key in ("pending_tasks", "pending_broadcast", "assign_target_uid",
                "assign_target_name", "assign_pending", "random_text"):
        ctx.user_data.pop(key, None)


# ── chat cleaner ──────────────────────────────────────────────────────────────

async def _delete_prev(chat_id: int, ctx: ContextTypes.DEFAULT_TYPE, bot):
    """Oldingi bot xabarlarini o'chiradi."""
    for mid in ctx.user_data.pop("bot_msgs", []):
        try:
            await bot.delete_message(chat_id=chat_id, message_id=mid)
        except Exception:
            pass


async def _send(update: Update, ctx: ContextTypes.DEFAULT_TYPE,
                text: str, **kwargs) -> Message:
    """Oldingi bot xabarini o'chirib, yangi xabar yuboradi."""
    chat_id = update.effective_chat.id
    await _delete_prev(chat_id, ctx, ctx.bot)
    msg = await ctx.bot.send_message(chat_id=chat_id, text=text, **kwargs)
    ctx.user_data.setdefault("bot_msgs", []).append(msg.message_id)
    return msg


async def _send_cb(query, ctx: ContextTypes.DEFAULT_TYPE,
                   text: str, **kwargs) -> Message:
    """Callback dan keyin: inline xabarni o'chirib, yangi xabar yuboradi."""
    chat_id = query.message.chat_id
    await _delete_prev(chat_id, ctx, ctx.bot)
    try:
        await query.delete_message()
    except Exception:
        pass
    msg = await ctx.bot.send_message(chat_id=chat_id, text=text, **kwargs)
    ctx.user_data.setdefault("bot_msgs", []).append(msg.message_id)
    return msg


async def _track(ctx: ContextTypes.DEFAULT_TYPE, msg: Message):
    """Alohida yuborilgan xabar ID sini kuzatib boradi."""
    ctx.user_data.setdefault("bot_msgs", []).append(msg.message_id)


# ── /start ────────────────────────────────────────────────────────────────────

async def cmd_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    is_adm = _is_admin(user.id)
    database.upsert_user(user.id, user.username or '', user.full_name or '', is_admin=is_adm)
    _clear_temp(ctx)
    _set_state(ctx, "main_menu")
    greeting = (
        f"Salom, {user.first_name}! 👑 Admin panel faol."
        if is_adm else
        f"Salom, {user.first_name}! 👋\nBugungi vazifalaringizni boshqaring."
    )
    await _send(update, ctx, greeting, reply_markup=main_kb(is_adm))


# ── message handler ───────────────────────────────────────────────────────────

async def handle_message(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    text = update.message.text or ""
    state = _state(ctx)

    # Foydalanuvchi xabarini o'chirishga urinish (ixtiyoriy, private chatda ishlaydi)
    try:
        await update.message.delete()
    except Exception:
        pass

    # ─── ⬅️ Orqaga ──────────────────────────────────────────────────────────
    if text == "⬅️ Orqaga":
        _clear_temp(ctx)
        _set_state(ctx, "main_menu")
        await _send(update, ctx, "Asosiy menyu", reply_markup=main_kb(_is_admin(uid)))
        return

    # ─── Ertalabki xabardan keyin foydalanuvchi vazifa yozadi ──────────────
    if uid in sched.waiting_tasks and state == "main_menu" and text not in _MAIN_BUTTONS:
        sched.waiting_tasks.discard(uid)
        ctx.user_data["pending_tasks"] = []
        _set_state(ctx, "waiting_tasks")
        state = "waiting_tasks"

    # ─── main_menu ──────────────────────────────────────────────────────────
    if state == "main_menu":
        if text == "📋 Bugungi hisobot" and _is_admin(uid):
            today = database.today_str()
            workers = [u for u in database.get_all_users() if not u["is_admin"] and u["is_active"]]
            if not workers:
                await _send(update, ctx, "Hali xodimlar yo'q.", reply_markup=main_kb(True))
                return
            lines = [f"📊 Bugungi hisobot — {today}\n"]
            no_tasks = []
            for u in workers:
                tasks = database.get_tasks(u["user_id"], today)
                name = u["full_name"] or u["username"] or str(u["user_id"])
                if not tasks:
                    no_tasks.append(name)
                    continue
                done_count = sum(1 for t in tasks if t["done"])
                lines.append(f"👤 {name}  ({done_count}/{len(tasks)} ✅)")
                for i, t in enumerate(tasks, 1):
                    mark = "✅" if t["done"] else "⬜"
                    lines.append(f"  {mark} {i}. {t['text']}")
                lines.append("")
            if no_tasks:
                lines.append("📭 Hech narsa kiritmagan:")
                for n in no_tasks:
                    lines.append(f"  — {n}")
            await _send(update, ctx, "\n".join(lines), reply_markup=main_kb(True))

        elif text == "📝 Yangi vazifa":
            ctx.user_data["pending_tasks"] = []
            _set_state(ctx, "waiting_tasks")
            await _send(
                update, ctx,
                "📝 Bugungi vazifalaringizni yozing.\n\n"
                "Iloji boricha barini BIR XABARDA yuboring:\n\n"
                "1. Uchrashuv tayinlash\n"
                "2. Hisobot yuborish\n"
                "3. Sport\n\n"
                "Yoki bitta-bitta ham yozavering.",
                reply_markup=BACK_KB
            )

        elif text == "📋 Vazifalar ro'yxati":
            tasks = database.get_tasks(uid, database.today_str())
            if not tasks:
                await _send(update, ctx, "📭 Bugun hali vazifalar kiritilmagan.",
                            reply_markup=main_kb(_is_admin(uid)))
            else:
                done_count = sum(1 for t in tasks if t["done"])
                header = f"📋 Bugungi vazifalar ({done_count}/{len(tasks)} ✅)\nBosib belgilang:"
                await _send(update, ctx, header, reply_markup=_task_list_kb(tasks))

        elif text == "⚙️ Sozlamalar" and _is_admin(uid):
            _set_state(ctx, "settings_menu")
            rows = database.get_all_settings()
            lines = ["⚙️ Sozlamalar\n"]
            kb = []
            for row in rows:
                label = row["label"] or row["key"]
                lines.append(f"• {label}:  {row['value']}")
                kb.append([InlineKeyboardButton(
                    f"✏️ {label}: {row['value']}",
                    callback_data=f"setting_edit_{row['key']}"
                )])
            msg = await _send(update, ctx, "\n".join(lines),
                              reply_markup=BACK_KB)
            # Inline keyboard alohida xabar
            m2 = await ctx.bot.send_message(
                msg.chat_id, "Tahrirlash uchun tanlang:",
                reply_markup=InlineKeyboardMarkup(kb)
            )
            await _track(ctx, m2)

        elif text == "📢 Hammaga xabar" and _is_admin(uid):
            _set_state(ctx, "broadcast_waiting")
            await _send(
                update, ctx,
                "📢 Barcha foydalanuvchilarga yubormoqchi bo'lgan\n"
                "xabarni yozing (*qalin*, _kursiv_ bo'ladi):",
                reply_markup=BACK_KB
            )

        elif text == "👤 Xodimga vazifa qo'shish" and _is_admin(uid):
            users = [u for u in database.get_all_users() if not u["is_admin"] and u["is_active"]]
            if not users:
                await _send(update, ctx, "Hali xodimlar yo'q. Avval xodimlar /start bossin.",
                            reply_markup=main_kb(True))
                return
            _set_state(ctx, "assign_select_user")
            kb = [
                [InlineKeyboardButton(
                    f"👤 {u['full_name'] or u['username'] or str(u['user_id'])}",
                    callback_data=f"assign_user_{u['user_id']}"
                )]
                for u in users
            ]
            kb.append([InlineKeyboardButton("❌ Bekor qilish", callback_data="assign_cancel")])
            msg = await _send(update, ctx, "👤 Kimga vazifa qo'shmoqchisiz?",
                              reply_markup=BACK_KB)
            m2 = await ctx.bot.send_message(
                msg.chat_id, "Xodimni tanlang:",
                reply_markup=InlineKeyboardMarkup(kb)
            )
            await _track(ctx, m2)

        elif text == "📊 Xodim hisoboti" and _is_admin(uid):
            users = [u for u in database.get_all_users() if not u["is_admin"] and u["is_active"]]
            if not users:
                await _send(update, ctx, "Hali xodimlar yo'q.", reply_markup=main_kb(True))
                return
            kb = [
                [InlineKeyboardButton(
                    f"👤 {u['full_name'] or u['username'] or str(u['user_id'])}",
                    callback_data=f"view_user_{u['user_id']}"
                )]
                for u in users
            ]
            msg = await _send(update, ctx,
                              "📊 Qaysi xodimning bugungi vazifalarini ko'rmoqchisiz?",
                              reply_markup=main_kb(True))
            m2 = await ctx.bot.send_message(
                msg.chat_id, "Xodimni tanlang:",
                reply_markup=InlineKeyboardMarkup(kb)
            )
            await _track(ctx, m2)

        else:
            await _send(update, ctx,
                        "Iltimos, quyidagi tugmalardan foydalaning 👇",
                        reply_markup=main_kb(_is_admin(uid)))
        return

    # ─── waiting_tasks ──────────────────────────────────────────────────────
    if state == "waiting_tasks":
        tasks = parse_tasks(text)
        if not tasks:
            await _send(update, ctx,
                        "⚠️ Hech narsa tushunilmadi.\n"
                        "Vazifalarni raqamlab yozing:\n\n"
                        "1. Birinchi vazifa\n"
                        "2. Ikkinchi vazifa",
                        reply_markup=BACK_KB)
            return
        pending = ctx.user_data.get("pending_tasks", [])
        pending.extend(tasks)
        ctx.user_data["pending_tasks"] = pending
        _set_state(ctx, "waiting_more")
        kb = InlineKeyboardMarkup([[
            InlineKeyboardButton("➕ Yana qo'shaman", callback_data="task_add_more"),
            InlineKeyboardButton("💾 Saqlash va tugatish", callback_data="task_save"),
        ]])
        await _send(update, ctx,
                    f"✅ Qo'shildi (jami {len(pending)} ta):\n{_pending_text(pending)}\n\n"
                    "Yana qo'shmoqchimisiz?",
                    reply_markup=kb)
        return

    # ─── waiting_more ───────────────────────────────────────────────────────
    if state == "waiting_more":
        tasks = parse_tasks(text)
        pending = ctx.user_data.get("pending_tasks", [])
        if tasks:
            pending.extend(tasks)
            ctx.user_data["pending_tasks"] = pending
            kb = InlineKeyboardMarkup([[
                InlineKeyboardButton("➕ Yana qo'shaman", callback_data="task_add_more"),
                InlineKeyboardButton("💾 Saqlash va tugatish", callback_data="task_save"),
            ]])
            await _send(update, ctx,
                        f"✅ Qo'shildi (jami {len(pending)} ta):\n{_pending_text(pending)}\n\n"
                        "Yana qo'shmoqchimisiz?",
                        reply_markup=kb)
        else:
            ctx.user_data["random_text"] = text
            kb = InlineKeyboardMarkup([[
                InlineKeyboardButton("✅ Ha, qo'shaman",        callback_data="task_confirm_random_yes"),
                InlineKeyboardButton("❌ Yo'q, o'tkazib yubor", callback_data="task_confirm_random_no"),
            ]])
            await _send(update, ctx,
                        f"❓ '{text}' — buni ham vazifaga qo'shmoqchimisiz?",
                        reply_markup=kb)
        return

    # ─── settings_menu ──────────────────────────────────────────────────────
    if state == "settings_menu":
        await _send(update, ctx,
                    "Sozlama tanlash uchun yuqoridagi tugmalardan foydalaning.",
                    reply_markup=BACK_KB)
        return

    # ─── editing_setting:{key} ──────────────────────────────────────────────
    if state.startswith("editing_setting:"):
        key = state.split(":", 1)[1]
        value = text.strip()
        if key in ("morning_time", "evening_time", "report_time"):
            if not re.match(r'^\d{1,2}:\d{2}$', value):
                await _send(update, ctx, "⚠️ Format xato! Misol: 09:30",
                            reply_markup=BACK_KB)
                return
            h, m = map(int, value.split(":"))
            if not (0 <= h <= 23 and 0 <= m <= 59):
                await _send(update, ctx,
                            "⚠️ Vaqt noto'g'ri! 00:00 – 23:59 orasida bo'lishi kerak.",
                            reply_markup=BACK_KB)
                return
            value = f"{h:02d}:{m:02d}"
        database.set_setting(key, value)
        sched.reload_scheduler()
        _set_state(ctx, "main_menu")
        await _send(update, ctx,
                    f"✅ {key} → {value}\n🔄 Jadval qayta yuklandi!",
                    reply_markup=main_kb(_is_admin(uid)))
        return

    # ─── broadcast_waiting ──────────────────────────────────────────────────
    if state == "broadcast_waiting":
        ctx.user_data["pending_broadcast"] = text
        _set_state(ctx, "broadcast_confirm")
        users = database.get_all_users()
        kb = InlineKeyboardMarkup([[
            InlineKeyboardButton("✅ Yuborish",      callback_data="broadcast_send"),
            InlineKeyboardButton("✏️ Qayta yozish",  callback_data="broadcast_rewrite"),
            InlineKeyboardButton("❌ Bekor",          callback_data="broadcast_cancel"),
        ]])
        await _send(update, ctx,
                    f"📢 Quyidagi xabar {len(users)} ta foydalanuvchiga yuboriladi:\n\n"
                    f"──────────────────────\n{text}\n──────────────────────",
                    reply_markup=kb)
        return

    # ─── broadcast_confirm ──────────────────────────────────────────────────
    if state == "broadcast_confirm":
        await _send(update, ctx,
                    "Iltimos, yuqoridagi tugmalardan birini bosing.",
                    reply_markup=BACK_KB)
        return

    # ─── assign_select_user ─────────────────────────────────────────────────
    if state == "assign_select_user":
        await _send(update, ctx,
                    "Iltimos, yuqoridagi ro'yxatdan xodimni tanlang.",
                    reply_markup=BACK_KB)
        return

    # ─── assign_waiting_tasks ───────────────────────────────────────────────
    if state == "assign_waiting_tasks":
        tasks = parse_tasks(text)
        if not tasks:
            await _send(update, ctx, "⚠️ Hech narsa tushunilmadi. Qayta yozing.",
                        reply_markup=BACK_KB)
            return
        ctx.user_data["assign_pending"] = tasks
        _set_state(ctx, "assign_confirm")
        name = ctx.user_data.get("assign_target_name", "Xodim")
        kb = InlineKeyboardMarkup([[
            InlineKeyboardButton("✅ Ha, qo'shish",  callback_data="assign_confirm_yes"),
            InlineKeyboardButton("✏️ Qayta yozish",  callback_data="assign_rewrite"),
            InlineKeyboardButton("❌ Bekor",          callback_data="assign_cancel"),
        ]])
        await _send(update, ctx,
                    f"👤 {name} ga quyidagi vazifalar qo'shilsinmi?\n\n{_pending_text(tasks)}",
                    reply_markup=kb)
        return

    # ─── assign_confirm ─────────────────────────────────────────────────────
    if state == "assign_confirm":
        await _send(update, ctx,
                    "Iltimos, yuqoridagi tugmalardan birini bosing.",
                    reply_markup=BACK_KB)
        return

    # ─── noma'lum holat ─────────────────────────────────────────────────────
    _set_state(ctx, "main_menu")
    await _send(update, ctx,
                "Iltimos, quyidagi tugmalardan foydalaning 👇",
                reply_markup=main_kb(_is_admin(uid)))


# ── callback handler ──────────────────────────────────────────────────────────

async def callback_handler(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    uid = q.from_user.id
    data = q.data
    today = database.today_str()

    # ── Vazifa qo'shish ──────────────────────────────────────────────────────

    if data == "task_add_more":
        n = len(ctx.user_data.get("pending_tasks", []))
        _set_state(ctx, "waiting_tasks")
        await q.edit_message_text(
            f"Yozing — qolganlarini ham yuboring:\n\n{n + 1}. ...\n{n + 2}. ..."
        )
        return

    if data == "task_save":
        pending = ctx.user_data.pop("pending_tasks", [])
        if pending:
            database.save_tasks(uid, today, pending)
            database.mark_submission(uid, today)
        import settings as sett
        evening_time = sett.evening_time()
        _set_state(ctx, "main_menu")
        await _send_cb(
            q, ctx,
            f"✅ {len(pending)} ta vazifa saqlandi!\n\n{_pending_text(pending)}\n\n"
            f"Kechqurun {evening_time} da birga tekshiramiz 💪",
            reply_markup=main_kb(_is_admin(uid))
        )
        return

    if data == "task_confirm_random_yes":
        text = ctx.user_data.pop("random_text", "")
        if text:
            pending = ctx.user_data.get("pending_tasks", [])
            pending.append(text)
            ctx.user_data["pending_tasks"] = pending
        pending = ctx.user_data.get("pending_tasks", [])
        _set_state(ctx, "waiting_more")
        kb = InlineKeyboardMarkup([[
            InlineKeyboardButton("➕ Yana qo'shaman", callback_data="task_add_more"),
            InlineKeyboardButton("💾 Saqlash va tugatish", callback_data="task_save"),
        ]])
        await q.edit_message_text(
            f"✅ Qo'shildi (jami {len(pending)} ta):\n{_pending_text(pending)}\n\n"
            "Yana qo'shmoqchimisiz?",
            reply_markup=kb
        )
        return

    if data == "task_confirm_random_no":
        ctx.user_data.pop("random_text", None)
        _set_state(ctx, "waiting_more")
        kb = InlineKeyboardMarkup([[
            InlineKeyboardButton("➕ Yana qo'shaman", callback_data="task_add_more"),
            InlineKeyboardButton("💾 Saqlash va tugatish", callback_data="task_save"),
        ]])
        await q.edit_message_text("Okay! Yana qo'shasizmi?", reply_markup=kb)
        return

    # ── Sozlamalar ───────────────────────────────────────────────────────────

    if data.startswith("setting_edit_"):
        key = data[len("setting_edit_"):]
        current = database.get_setting(key)
        rows = database.get_all_settings()
        label = next((r["label"] or key for r in rows if r["key"] == key), key)
        _set_state(ctx, f"editing_setting:{key}")
        hint = " (HH:MM)" if key in ("morning_time", "evening_time", "report_time") else ""
        kb = InlineKeyboardMarkup([[
            InlineKeyboardButton("❌ Bekor qilish", callback_data="setting_cancel")
        ]])
        await q.edit_message_text(
            f"✏️ {label}\nHozirgi qiymat: {current}\n\nYangi qiymatni yozing{hint}:",
            reply_markup=kb
        )
        return

    if data == "setting_cancel":
        _set_state(ctx, "settings_menu")
        rows = database.get_all_settings()
        lines = ["⚙️ Sozlamalar\n"]
        kb = []
        for row in rows:
            label = row["label"] or row["key"]
            lines.append(f"• {label}:  {row['value']}")
            kb.append([InlineKeyboardButton(
                f"✏️ {label}: {row['value']}",
                callback_data=f"setting_edit_{row['key']}"
            )])
        await q.edit_message_text("\n".join(lines), reply_markup=InlineKeyboardMarkup(kb))
        return

    # ── Broadcast ────────────────────────────────────────────────────────────

    if data == "broadcast_send":
        text = ctx.user_data.pop("pending_broadcast", "")
        _set_state(ctx, "main_menu")
        users = database.get_all_users()
        ok = 0
        for u in users:
            try:
                await ctx.bot.send_message(u["user_id"], text, parse_mode="Markdown")
                ok += 1
            except Exception:
                pass
        await _send_cb(q, ctx, f"✅ Xabar {ok} ta foydalanuvchiga yuborildi!",
                       reply_markup=main_kb(True))
        return

    if data == "broadcast_rewrite":
        ctx.user_data.pop("pending_broadcast", None)
        _set_state(ctx, "broadcast_waiting")
        await q.edit_message_text("Qaytadan yozing:")
        return

    if data == "broadcast_cancel":
        ctx.user_data.pop("pending_broadcast", None)
        _set_state(ctx, "main_menu")
        await _send_cb(q, ctx, "Bekor qilindi.", reply_markup=main_kb(True))
        return

    # ── Xodimga vazifa ───────────────────────────────────────────────────────

    if data.startswith("assign_user_"):
        target_uid = int(data[len("assign_user_"):])
        users = database.get_all_users()
        target = next((u for u in users if u["user_id"] == target_uid), None)
        if not target:
            await q.edit_message_text("Foydalanuvchi topilmadi.")
            return
        name = target["full_name"] or target["username"] or str(target_uid)
        ctx.user_data["assign_target_uid"] = target_uid
        ctx.user_data["assign_target_name"] = name
        ctx.user_data["assign_pending"] = []
        _set_state(ctx, "assign_waiting_tasks")
        existing = database.get_tasks(target_uid, today)
        if existing:
            existing_lines = "\n".join(f"{i+1}. {t['text']}" for i, t in enumerate(existing))
            body = (
                f"👤 {name} uchun vazifa qo'shish\n\n"
                f"Bugun allaqachon {len(existing)} ta vazifa bor:\n{existing_lines}\n\n"
                "Qo'shimcha vazifalarni yozing:"
            )
        else:
            body = (
                f"👤 {name} uchun vazifa qo'shish\n\n"
                "Bugun hali vazifa kiritilmagan.\nVazifalarni yozing:"
            )
        kb = InlineKeyboardMarkup([[
            InlineKeyboardButton("❌ Bekor qilish", callback_data="assign_cancel")
        ]])
        await q.edit_message_text(body, reply_markup=kb)
        return

    if data == "assign_cancel":
        _clear_temp(ctx)
        _set_state(ctx, "main_menu")
        await _send_cb(q, ctx, "Bekor qilindi.", reply_markup=main_kb(True))
        return

    if data == "assign_confirm_yes":
        target_uid = ctx.user_data.get("assign_target_uid")
        name = ctx.user_data.get("assign_target_name", "Xodim")
        tasks = ctx.user_data.get("assign_pending", [])
        if target_uid and tasks:
            database.add_tasks(target_uid, today, tasks, added_by_admin=True)
            try:
                await ctx.bot.send_message(
                    target_uid,
                    f"📋 Sizga yangi vazifalar qo'shildi:\n{_pending_text(tasks)}"
                )
            except Exception:
                pass
        n = len(tasks)
        _clear_temp(ctx)
        _set_state(ctx, "main_menu")
        await _send_cb(q, ctx, f"✅ {name} ga {n} ta vazifa qo'shildi!",
                       reply_markup=main_kb(True))
        return

    if data == "assign_rewrite":
        ctx.user_data["assign_pending"] = []
        _set_state(ctx, "assign_waiting_tasks")
        await q.edit_message_text("Qaytadan yozing:")
        return

    # ── Xodim hisoboti ───────────────────────────────────────────────────────

    if data.startswith("view_user_"):
        target_uid = int(data[len("view_user_"):])
        users = database.get_all_users()
        target = next((u for u in users if u["user_id"] == target_uid), None)
        if not target:
            await q.edit_message_text("Foydalanuvchi topilmadi.")
            return
        name = target["full_name"] or target["username"] or str(target_uid)
        tasks = database.get_tasks(target_uid, today)
        if not tasks:
            await q.edit_message_text(f"📭 {name} bugun hali hech qanday vazifa kiritmagan.")
            return
        done_count = sum(1 for t in tasks if t["done"])
        lines = [f"📊 {name} — bugungi vazifalar ({done_count}/{len(tasks)} ✅)\n"]
        for i, t in enumerate(tasks, 1):
            mark = "✅" if t["done"] else "⬜"
            suffix = " _(o'tkazilgan)_" if t["carried_over"] else ""
            admin_tag = " _(admin)_" if t["added_by_admin"] else ""
            lines.append(f"{mark} {i}. {t['text']}{suffix}{admin_tag}")
        await q.edit_message_text("\n".join(lines), parse_mode="Markdown")
        return

    # ── Kun davomida vazifa belgilash ────────────────────────────────────────

    if data.startswith("toggle_task_"):
        task_id = int(data[len("toggle_task_"):])
        task = database.get_task(task_id)
        if not task or task["user_id"] != uid:
            await q.answer("Bu sizning vazifangiz emas.")
            return
        new_done = database.toggle_task(task_id)
        status = "✅ Bajarildi!" if new_done else "↩️ Bajarilmagan deb belgilandi"
        await q.answer(status)
        tasks = database.get_tasks(uid, today)
        done_count = sum(1 for t in tasks if t["done"])
        header = f"📋 Bugungi vazifalar ({done_count}/{len(tasks)} ✅)\nBosib belgilang:"
        try:
            await q.edit_message_text(header, reply_markup=_task_list_kb(tasks))
        except Exception:
            pass
        return

    if data == "task_list_close":
        try:
            await q.delete_message()
        except Exception:
            pass
        ctx.user_data["bot_msgs"] = []
        _set_state(ctx, "main_menu")
        msg = await ctx.bot.send_message(
            q.message.chat_id,
            "Asosiy menyu",
            reply_markup=main_kb(_is_admin(uid))
        )
        ctx.user_data["bot_msgs"] = [msg.message_id]
        return

    # ── Kechki interaktiv tekshiruv ──────────────────────────────────────────

    if data.startswith("ev_done_"):
        task_id = int(data[len("ev_done_"):])
        database.mark_task(task_id, done=True)
        try:
            await q.edit_message_text(q.message.text + "\n✅ Bajarildi!")
        except Exception:
            pass
        await sched.evening_next(uid)
        return

    if data.startswith("ev_skip_"):
        task_id = int(data[len("ev_skip_"):])
        database.mark_task(task_id, done=False)
        try:
            await q.edit_message_text(q.message.text + "\n❌ Bajarilmadi")
        except Exception:
            pass
        await sched.evening_next(uid)
        return


# ── test buyruqlari (faqat admin) ─────────────────────────────────────────────

async def cmd_test_morning(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not _is_admin(update.effective_user.id):
        return
    await sched.job_morning()
    await _send(update, ctx, "✅ Ertalabki xabar yuborildi.", reply_markup=main_kb(True))


async def cmd_test_evening(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not _is_admin(update.effective_user.id):
        return
    await sched.job_evening()
    await _send(update, ctx, "✅ Kechki tekshiruv boshlandi.", reply_markup=main_kb(True))


async def cmd_test_report(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not _is_admin(update.effective_user.id):
        return
    await sched.job_report()
    await _send(update, ctx, "✅ Hisobot yuborildi.", reply_markup=main_kb(True))


# ── main ──────────────────────────────────────────────────────────────────────

def main():
    database.init_db()

    app = Application.builder().token(BOT_TOKEN).build()
    sched.set_app(app)
    sched.reload_scheduler()
    sched.scheduler.start()

    app.add_handler(CommandHandler("start",        cmd_start))
    app.add_handler(CommandHandler("test_morning", cmd_test_morning))
    app.add_handler(CommandHandler("test_evening", cmd_test_evening))
    app.add_handler(CommandHandler("test_report",  cmd_test_report))
    app.add_handler(CallbackQueryHandler(callback_handler))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    logger.info("Bot ishga tushdi.")
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
