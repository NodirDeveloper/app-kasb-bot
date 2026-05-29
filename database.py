import sqlite3
from datetime import date, timedelta
from contextlib import contextmanager

DB_PATH = "todo_bot.db"


@contextmanager
def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def today_str() -> str:
    return date.today().isoformat()


def yesterday_str() -> str:
    return (date.today() - timedelta(days=1)).isoformat()


def _migrate(conn):
    """Eski DB ga yangi ustunlar qo'shish (idempotent)."""
    existing = {row[1] for row in conn.execute("PRAGMA table_info(settings)").fetchall()}
    if "label" not in existing:
        conn.execute("ALTER TABLE settings ADD COLUMN label TEXT DEFAULT ''")
    if "updated_at" not in existing:
        conn.execute("ALTER TABLE settings ADD COLUMN updated_at TEXT DEFAULT (datetime('now'))")

    # Eski tasks jadvalini yangi ustunlar bilan kengaytirish
    task_cols = {row[1] for row in conn.execute("PRAGMA table_info(tasks)").fetchall()}
    if "task_date" not in task_cols and "date" in task_cols:
        # Eski 'date' ustunini 'task_date' ga o'zgartirish (yangi jadval orqali)
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS tasks_new (
                id             INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id        INTEGER NOT NULL,
                task_date      TEXT NOT NULL,
                text           TEXT NOT NULL,
                done           INTEGER DEFAULT 0,
                carried_over   INTEGER DEFAULT 0,
                added_by_admin INTEGER DEFAULT 0
            );
            INSERT OR IGNORE INTO tasks_new (id, user_id, task_date, text, done)
                SELECT id, user_id, date, text, done FROM tasks;
            DROP TABLE tasks;
            ALTER TABLE tasks_new RENAME TO tasks;
        """)
    elif "task_date" in task_cols:
        if "carried_over" not in task_cols:
            conn.execute("ALTER TABLE tasks ADD COLUMN carried_over INTEGER DEFAULT 0")
        if "added_by_admin" not in task_cols:
            conn.execute("ALTER TABLE tasks ADD COLUMN added_by_admin INTEGER DEFAULT 0")


def init_db():
    with get_conn() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                user_id   INTEGER PRIMARY KEY,
                username  TEXT DEFAULT '',
                full_name TEXT DEFAULT '',
                is_admin  INTEGER DEFAULT 0,
                is_active INTEGER DEFAULT 1
            );

            CREATE TABLE IF NOT EXISTS tasks (
                id             INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id        INTEGER NOT NULL,
                task_date      TEXT NOT NULL,
                text           TEXT NOT NULL,
                done           INTEGER DEFAULT 0,
                carried_over   INTEGER DEFAULT 0,
                added_by_admin INTEGER DEFAULT 0,
                FOREIGN KEY (user_id) REFERENCES users(user_id)
            );

            CREATE TABLE IF NOT EXISTS daily_submissions (
                user_id  INTEGER NOT NULL,
                sub_date TEXT NOT NULL,
                UNIQUE(user_id, sub_date)
            );

            CREATE TABLE IF NOT EXISTS settings (
                key        TEXT PRIMARY KEY,
                value      TEXT NOT NULL,
                label      TEXT DEFAULT '',
                updated_at TEXT DEFAULT (datetime('now'))
            );
        """)
        _migrate(conn)
        defaults = [
            ("morning_time",     "08:00",        "Ertalab so'rov vaqti"),
            ("evening_time",     "20:00",        "Kechki tekshiruv vaqti"),
            ("report_time",      "22:00",        "Admin hisobot vaqti"),
            ("timezone",         "Asia/Tashkent","Vaqt mintaqasi"),
            ("morning_msg",
             "🌅 Xayrli tong, {name}!\nBugun nima qilmoqchisiz?\n\nVazifalaringizni yuboring.",
             "Ertalabki xabar"),
            ("evening_intro",
             "🌙 Kechki tekshiruv vaqti! Birma-bir ko'rib chiqamiz.",
             "Kechki kirish xabari"),
            ("carried_over_msg",
             "📌 Kecha bajarilmagan vazifalar bugunga o'tkazildi:\n{tasks}",
             "O'tkazilgan vazifalar xabari"),
        ]
        for key, value, label in defaults:
            conn.execute(
                "INSERT OR IGNORE INTO settings (key, value, label) VALUES (?, ?, ?)",
                (key, value, label)
            )


# ── users ─────────────────────────────────────────────────────────────────────

def upsert_user(user_id: int, username: str, full_name: str, is_admin: bool = False):
    with get_conn() as conn:
        conn.execute("""
            INSERT INTO users (user_id, username, full_name, is_admin)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                username  = excluded.username,
                full_name = excluded.full_name
        """, (user_id, username or '', full_name or '', 1 if is_admin else 0))


def get_all_users() -> list:
    with get_conn() as conn:
        return conn.execute(
            "SELECT * FROM users WHERE is_active=1"
        ).fetchall()


def get_admins() -> list:
    with get_conn() as conn:
        return conn.execute(
            "SELECT * FROM users WHERE is_admin=1 AND is_active=1"
        ).fetchall()


# ── tasks ─────────────────────────────────────────────────────────────────────

def save_tasks(user_id: int, task_date: str, texts: list):
    """Foydalanuvchi o'zi kiritganda — avvalgini O'CHIRIB qayta yozadi."""
    with get_conn() as conn:
        conn.execute(
            "DELETE FROM tasks WHERE user_id=? AND task_date=? AND added_by_admin=0",
            (user_id, task_date)
        )
        for text in texts:
            conn.execute(
                "INSERT INTO tasks (user_id, task_date, text) VALUES (?, ?, ?)",
                (user_id, task_date, text)
            )


def add_tasks(user_id: int, task_date: str, texts: list, added_by_admin: bool = False):
    """Admin xodimga qo'shganda — mavjudlarga QO'SHADI."""
    with get_conn() as conn:
        for text in texts:
            conn.execute(
                "INSERT INTO tasks (user_id, task_date, text, added_by_admin) VALUES (?, ?, ?, ?)",
                (user_id, task_date, text, 1 if added_by_admin else 0)
            )


def get_tasks(user_id: int, task_date: str | None = None) -> list:
    task_date = task_date or today_str()
    with get_conn() as conn:
        return conn.execute(
            "SELECT * FROM tasks WHERE user_id=? AND task_date=? ORDER BY id",
            (user_id, task_date)
        ).fetchall()


def get_pending_tasks(user_id: int, task_date: str) -> list:
    with get_conn() as conn:
        return conn.execute(
            "SELECT * FROM tasks WHERE user_id=? AND task_date=? AND done=0 ORDER BY id",
            (user_id, task_date)
        ).fetchall()


def get_task(task_id: int):
    with get_conn() as conn:
        return conn.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()


def toggle_task(task_id: int) -> bool:
    """done holatini almashtiradi. Yangi holatni qaytaradi."""
    with get_conn() as conn:
        row = conn.execute("SELECT done FROM tasks WHERE id=?", (task_id,)).fetchone()
        if not row:
            return False
        new_done = 0 if row["done"] else 1
        conn.execute("UPDATE tasks SET done=? WHERE id=?", (new_done, task_id))
        return bool(new_done)


def mark_task(task_id: int, done: bool):
    with get_conn() as conn:
        conn.execute(
            "UPDATE tasks SET done=? WHERE id=?",
            (1 if done else 0, task_id)
        )


def carry_over_tasks(user_id: int, from_date: str, to_date: str) -> int:
    """Bajarilmagan vazifalarni keyingi kunga ko'chiradi. Ko'chirilgan sonini qaytaradi."""
    pending = get_pending_tasks(user_id, from_date)
    if not pending:
        return 0
    with get_conn() as conn:
        for t in pending:
            conn.execute(
                "INSERT INTO tasks (user_id, task_date, text, carried_over) VALUES (?, ?, ?, 1)",
                (user_id, to_date, t["text"])
            )
    return len(pending)


# ── daily_submissions ─────────────────────────────────────────────────────────

def mark_submission(user_id: int, sub_date: str):
    with get_conn() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO daily_submissions (user_id, sub_date) VALUES (?, ?)",
            (user_id, sub_date)
        )


# ── settings ─────────────────────────────────────────────────────────────────

def get_setting(key: str) -> str:
    with get_conn() as conn:
        row = conn.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return row["value"] if row else ""


def set_setting(key: str, value: str):
    with get_conn() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO settings (key, value, label, updated_at) "
            "VALUES (?, ?, COALESCE((SELECT label FROM settings WHERE key=?), ''), datetime('now'))",
            (key, value, key)
        )


def get_all_settings() -> list:
    with get_conn() as conn:
        return conn.execute("SELECT * FROM settings ORDER BY key").fetchall()


# ── report ────────────────────────────────────────────────────────────────────

def build_report(report_date: str) -> str:
    users = get_all_users()
    lines = [f"📊 {report_date} hisoboti\n"]
    no_tasks = []

    for u in users:
        tasks = get_tasks(u["user_id"], report_date)
        if not tasks:
            no_tasks.append(u["full_name"] or u["username"] or str(u["user_id"]))
            continue
        done_count = sum(1 for t in tasks if t["done"])
        name = u["full_name"] or u["username"] or str(u["user_id"])
        lines.append(f"👤 {name}  ({done_count}/{len(tasks)} ✅)")
        for t in tasks:
            mark = "✅" if t["done"] else "❌"
            suffix = " _(o'tkazilgan)_" if t["carried_over"] else ""
            lines.append(f"  {mark} {t['text']}{suffix}")
        lines.append("")

    if no_tasks:
        lines.append("📭 Hech narsa kiritmagan:")
        for n in no_tasks:
            lines.append(f"  — {n}")

    return "\n".join(lines)
