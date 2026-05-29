



# Todo Bot — To'liq spetsifikatsiya (Claude Code uchun)

## Stack
Python 3.11+, python-telegram-bot 20.7, APScheduler 3.x, SQLite, python-dotenv

## Ishga tushirish
```bash
pip install -r requirements.txt
cp .env.example .env
python bot.py
```

## .env
```
BOT_TOKEN=1234567890:ABCdef...
ADMIN_IDS=123456789
```
BOT_TOKEN → @BotFather → /newbot
ADMIN_IDS → @userinfobot → /start (bir nechta: `111,222,333`)

---

# ASOSIY QOIDA — BOT HECH QACHON QOLIB QOLMAYDI

**Har bir ekranda, har bir holatda quyidagilardan biri bo'lishi SHART:**
1. ReplyKeyboard da `⬅️ Orqaga` tugmasi — oldingi menyuga qaytaradi
2. InlineKeyboard da `❌ Bekor qilish` — holatni tozalab asosiy menyuga qaytaradi
3. Foydalanuvchi noto'g'ri narsa yozsa — bot tushuntiradi va KUTISHDA qoladi

**`⬅️ Orqaga` bosilganda doim:**
- Barcha vaqtinchalik ma'lumotlar (`pending_tasks`, `assign_*`, `broadcast_*`) TOZALANADI
- `S_STATE = "main_menu"` ga qaytadi
- Asosiy klaviatura ko'rsatiladi

**Noma'lum xabar kelganda (hech qanday holat yo'q):**
- Bot: "Iltimos, quyidagi tugmalardan foydalaning 👇"
- Asosiy klaviatura qayta ko'rsatiladi

---

# KLAVIATURA TURLARI

**ReplyKeyboardMarkup** — chatning pastki qismida doim turadi
**InlineKeyboardMarkup** — xabar ostida tugmalar, callback_data bilan ishlaydi

---

# FOYDALANUVCHI OQIMI

---

## EKRAN 1 — Asosiy menyu

**Qachon ko'rsatiladi:**
- /start bosilganda
- ⬅️ Orqaga bosilganda (istalgan joydan)
- Vazifa saqlanganda
- Bekor qilinishida

**ReplyKeyboard:**
```
┌─────────────────┬──────────────────────┐
│  📝 Yangi vazifa │  📋 Vazifalar ro'yxati │
└─────────────────┴──────────────────────┘
```

**Xabar (/start da):**
```
"Salom, {ism}! 👋
Bugungi vazifalaringizni boshqaring."
```

**Holat:** `S_STATE = "main_menu"`

---

## EKRAN 2 — Vazifalar ro'yxati

**Trigger:** "📋 Vazifalar ro'yxati" bosildi

**Bot qiladi:**
```
get_tasks(uid, today)

Natija bo'sh:
  Xabar: "📭 Bugun hali vazifalar kiritilmagan."
  ReplyKeyboard o'zgarmaydi (asosiy menyu saqlanadi)

Natija bor:
  Xabar:
    "📋 Bugungi vazifalar (2/3 ✅):

     ✅ 1. Uchrashuv tayinlash
     ⬜ 2. Hisobot yuborish _(o'tkazilgan)_
     ✅ 3. Sport"

  ReplyKeyboard o'zgarmaydi (asosiy menyu saqlanadi)
```

**Holat:** `S_STATE = "main_menu"` (o'zgarmaydi)

---

## EKRAN 3 — Yangi vazifa kiritish

**Trigger:** "📝 Yangi vazifa" bosildi

**Bot qiladi:**
```
S_STATE = "waiting_tasks"
pending_tasks = []   ← vaqtinchalik ro'yxat, hali saqlanmagan

ReplyKeyboard:
┌──────────┐
│ ⬅️ Orqaga │
└──────────┘

Xabar:
  "📝 Bugungi vazifalaringizni yozing.

   Iloji boricha barini BIR XABARDA yuboring:

   1. Uchrashuv tayinlash
   2. Hisobot yuborish
   3. Sport

   Yoki bitta-bitta ham yozavering."
```

---

## EKRAN 4 — Vazifalar qo'shilmoqda

**Trigger:** `S_STATE = "waiting_tasks"` da foydalanuvchi xabar yozdi

### 4a — Bir yoki ko'p vazifa yozildi

```
parse_tasks(text) → 1+ ta vazifa

pending_tasks ga qo'shiladi
S_STATE = "waiting_more"

Xabar + InlineKeyboard:
  "✅ Qo'shildi (jami {N} ta):
   1. Uchrashuv tayinlash
   2. Hisobot yuborish

   Yana qo'shmoqchimisiz?"

  [➕ Yana qo'shaman]   [💾 Saqlash va tugatish]

ReplyKeyboard:
┌──────────┐
│ ⬅️ Orqaga │
└──────────┘
```

### 4b — Noto'g'ri/bo'sh xabar yozildi

```
parse_tasks(text) → bo'sh

Bot:
  "⚠️ Hech narsa tushunilmadi.
   Vazifalarni raqamlab yozing:

   1. Birinchi vazifa
   2. Ikkinchi vazifa"

S_STATE = "waiting_tasks" (o'zgarmaydi, kutishda qoladi)

ReplyKeyboard:
┌──────────┐
│ ⬅️ Orqaga │
└──────────┘
```

---

## EKRAN 5 — Yana qo'shish yoki saqlash

**Trigger:** `S_STATE = "waiting_more"` da

### 5a — [➕ Yana qo'shaman] bosildi

```
callback_data = "task_add_more"

S_STATE = "waiting_tasks"
InlineKeyboard o'chiriladi

Xabar:
  "Yozing — qolganlarini ham yuboring:

   {N+1}. ...
   {N+2}. ..."

ReplyKeyboard:
┌──────────┐
│ ⬅️ Orqaga │
└──────────┘
```

### 5b — [💾 Saqlash va tugatish] bosildi

```
callback_data = "task_save"

save_tasks(uid, today, pending_tasks)
mark_submission(uid, today)
pending_tasks = []
S_STATE = "main_menu"

Xabar:
  "✅ {N} ta vazifa saqlandi!

   1. Uchrashuv tayinlash
   2. Hisobot yuborish
   3. Sport

   Kechqurun {evening_time} da birga tekshiramiz 💪"

ReplyKeyboard:
┌─────────────────┬──────────────────────┐
│  📝 Yangi vazifa │  📋 Vazifalar ro'yxati │
└─────────────────┴──────────────────────┘
```

### 5c — Yana biror narsa yozildi (S_STATE = "waiting_more")

```
parse_tasks(text) → 1+ ta vazifa:
  → pending_tasks ga qo'shiladi
  → 4a xabariga o'xshash yangilangan ro'yxat ko'rsatiladi
  → S_STATE = "waiting_more" (o'zgarmaydi)

parse_tasks(text) → bo'sh (tasodifiy matn):
  → S_STATE o'zgarmaydi

  Xabar + InlineKeyboard:
    "❓ '{matn}' — buni ham vazifaga qo'shmoqchimisiz?"

    [✅ Ha, qo'shaman]   [❌ Yo'q, o'tkazib yubor]

  ReplyKeyboard:
  ┌──────────┐
  │ ⬅️ Orqaga │
  └──────────┘
```

### 5d — [✅ Ha, qo'shaman] bosildi (tasodifiy matn uchun)

```
callback_data = "task_confirm_random_yes"

pending_tasks ga qo'shiladi
S_STATE = "waiting_more"

Xabar + InlineKeyboard:
  "✅ Qo'shildi (jami {N} ta):
   ...ro'yxat...

   [➕ Yana qo'shaman]   [💾 Saqlash va tugatish]"
```

### 5e — [❌ Yo'q, o'tkazib yubor] bosildi

```
callback_data = "task_confirm_random_no"

pending_tasks o'zgarmaydi
S_STATE = "waiting_more"

Xabar + InlineKeyboard:
  "Okay! Yana qo'shasizmi?

   [➕ Yana qo'shaman]   [💾 Saqlash va tugatish]"
```

---

## EKRAN 6 — ⬅️ Orqaga (istalgan holatdan)

**Trigger:** ReplyKeyboard da `⬅️ Orqaga` bosildi

```
pending_tasks = []     ← tozalanadi
S_STATE = "main_menu"

Xabar: "Asosiy menyu"

ReplyKeyboard:
┌─────────────────┬──────────────────────┐
│  📝 Yangi vazifa │  📋 Vazifalar ro'yxati │
└─────────────────┴──────────────────────┘
```

---

# ADMIN OQIMI

---

## EKRAN A1 — Admin asosiy menyu

**Trigger:** admin /start bosadi

```
ReplyKeyboard (3 qator):
┌─────────────────┬──────────────────────┐
│  📝 Yangi vazifa │  📋 Vazifalar ro'yxati │
├─────────────────┼──────────────────────┤
│  ⚙️ Sozlamalar  │  📢 Hammaga xabar    │
├─────────────────┴──────────────────────┤
│        👤 Xodimga vazifa qo'shish       │
└────────────────────────────────────────┘

Xabar: "Salom, {ism}! 👑 Admin panel faol."
S_STATE = "main_menu"
```

**"📝 Yangi vazifa" va "📋 Ro'yxat"** — oddiy foydalanuvchi bilan bir xil (Ekran 2, 3).

---

## EKRAN A2 — Sozlamalar

**Trigger:** "⚙️ Sozlamalar" bosildi

```
S_STATE = "settings_menu"

ReplyKeyboard:
┌──────────┐
│ ⬅️ Orqaga │
└──────────┘

Xabar + InlineKeyboard:
  "⚙️ Sozlamalar

   • Ertalab so'rov:  08:00
   • Kechki tekshiruv: 20:00
   • Admin hisoboti:  22:00
   • Vaqt mintaqasi:  Asia/Tashkent"

  [✏️ Ertalab vaqti: 08:00]
  [✏️ Kechki vaqti: 20:00]
  [✏️ Hisobot vaqti: 22:00]
  [✏️ Vaqt mintaqasi: Asia/Tashkent]
  [✏️ Ertalabki xabar matni]
  [✏️ Kechki xabar matni]
```

**Admin biror tugmani bosadi, masalan [✏️ Ertalab vaqti: 08:00]:**

```
callback_data = "setting_edit_morning_time"
S_STATE = "editing_setting:morning_time"

Xabar + InlineKeyboard:
  "✏️ Ertalab so'rov vaqti
   Hozirgi qiymat: 08:00

   Yangi vaqtni yozing (HH:MM):"

  [❌ Bekor qilish]   → S_STATE = "settings_menu", sozlamalar ekrani qaytadi

ReplyKeyboard:
┌──────────┐
│ ⬅️ Orqaga │   → S_STATE = "main_menu", asosiy menyuga qaytadi
└──────────┘
```

**Admin "09:30" yozadi:**

```
Validatsiya:
  Noto'g'ri format:
    "⚠️ Format xato! Misol: 09:30"
    S_STATE = "editing_setting:morning_time" (kutishda qoladi)

  To'g'ri:
    set_setting("morning_time", "09:30")
    reload_scheduler()   ← restart shart emas
    S_STATE = "main_menu"

    Xabar: "✅ Ertalab so'rov vaqti → 09:30
            🔄 Jadval qayta yuklandi!"

    ReplyKeyboard admin asosiy menyuga qaytadi
```

---

## EKRAN A3 — Hammaga xabar

**Trigger:** "📢 Hammaga xabar" bosildi

```
S_STATE = "broadcast_waiting"

ReplyKeyboard:
┌──────────┐
│ ⬅️ Orqaga │   → pending_broadcast = None, S_STATE = "main_menu"
└──────────┘

Xabar:
  "📢 Barcha foydalanuvchilarga yubormoqchi bo'lgan
   xabarni yozing (*qalin*, _kursiv_ bo'ladi):"
```

**Admin xabar yozadi:**

```
pending_broadcast = matn
S_STATE = "broadcast_confirm"

Xabar + InlineKeyboard:
  "📢 Quyidagi xabar {N} ta foydalanuvchiga yuboriladi:

   ──────────────────────
   {admin_yozgan_xabar}
   ──────────────────────

   [✅ Yuborish]   [✏️ Qayta yozish]   [❌ Bekor]"

ReplyKeyboard:
┌──────────┐
│ ⬅️ Orqaga │   → pending_broadcast = None, S_STATE = "main_menu"
└──────────┘
```

**[✅ Yuborish]:**
```
Barcha get_all_users() ga xabar yuboriladi (try/except har biri uchun)
pending_broadcast = None
S_STATE = "main_menu"
Xabar: "✅ Xabar {N} ta foydalanuvchiga yuborildi!"
Admin asosiy klaviaturaga qaytadi
```

**[✏️ Qayta yozish]:**
```
pending_broadcast = None
S_STATE = "broadcast_waiting"
Xabar: "Qaytadan yozing:"
ReplyKeyboard: ⬅️ Orqaga
```

**[❌ Bekor]:**
```
pending_broadcast = None
S_STATE = "main_menu"
Xabar: "Bekor qilindi."
Admin asosiy klaviaturaga qaytadi
```

---

## EKRAN A4 — Xodimga vazifa qo'shish

**Trigger:** "👤 Xodimga vazifa qo'shish" bosildi

```
users = get_all_users() filtri: is_active=1 va is_admin=0

Bo'sh bo'lsa:
  Xabar: "Hali xodimlar yo'q. Avval xodimlar /start bossin."
  S_STATE = "main_menu" (o'zgarmaydi)

Bor bo'lsa:
  S_STATE = "assign_select_user"

  ReplyKeyboard:
  ┌──────────┐
  │ ⬅️ Orqaga │   → assign_* tozalanadi, S_STATE = "main_menu"
  └──────────┘

  Xabar + InlineKeyboard:
    "👤 Kimga vazifa qo'shmoqchisiz?"

    [👤 Alibek Karimov]    callback: assign_user_111
    [👤 Malika Yusupova]   callback: assign_user_222
    [👤 Jasur Toshmatov]   callback: assign_user_333
    [❌ Bekor qilish]       callback: assign_cancel → S_STATE = "main_menu"
```

**Admin xodimni tanladi (assign_user_{uid}):**

```
assign_target_uid  = uid
assign_target_name = full_name
assign_pending     = []
S_STATE = "assign_waiting_tasks"

existing = get_tasks(uid, today)

ReplyKeyboard:
┌──────────┐
│ ⬅️ Orqaga │   → assign_* tozalanadi, S_STATE = "main_menu"
└──────────┘

Xabar (existing bor):
  "👤 {ism} uchun vazifa qo'shish

   Bugun allaqachon {N} ta vazifa bor:
   1. Uchrashuv
   2. Hisobot

   Qo'shimcha vazifalarni yozing:"

Xabar (existing yo'q):
  "👤 {ism} uchun vazifa qo'shish

   Bugun hali vazifa kiritilmagan.
   Vazifalarni yozing:"

InlineKeyboard:
  [❌ Bekor qilish]   → assign_* tozalanadi, S_STATE = "main_menu"
```

**Admin vazifalar yozadi (S_STATE = "assign_waiting_tasks"):**

```
parse_tasks(text) → bo'sh:
  "⚠️ Hech narsa tushunilmadi. Qayta yozing."
  S_STATE o'zgarmaydi

parse_tasks(text) → 1+ ta:
  assign_pending = tasks
  S_STATE = "assign_confirm"

  Xabar + InlineKeyboard:
    "👤 {ism} ga quyidagi vazifalar qo'shilsinmi?

     1. Mijoz bilan uchrashuv
     2. Shartnomani imzolash

     [✅ Ha, qo'shish]   [✏️ Qayta yozish]   [❌ Bekor]"

  ReplyKeyboard:
  ┌──────────┐
  │ ⬅️ Orqaga │   → assign_* tozalanadi, S_STATE = "main_menu"
  └──────────┘
```

**[✅ Ha, qo'shish]:**

```
add_tasks(assign_target_uid, today, assign_pending, added_by_admin=True)
  ← DIQQAT: save_tasks emas! add_tasks mavjudlarga QO'SHADI

Xodimga xabar (try/except):
  "📋 Sizga yangi vazifalar qo'shildi:
   1. Mijoz bilan uchrashuv
   2. Shartnomani imzolash"

Adminga:
  "✅ {ism} ga {N} ta vazifa qo'shildi!"

assign_target_uid  = None
assign_target_name = None
assign_pending     = []
S_STATE = "main_menu"
Admin asosiy klaviaturaga qaytadi
```

**[✏️ Qayta yozish]:**

```
assign_pending = []
S_STATE = "assign_waiting_tasks"
Xabar: "Qaytadan yozing:"
ReplyKeyboard: ⬅️ Orqaga
```

**[❌ Bekor] yoki ⬅️ Orqaga:**

```
assign_target_uid  = None
assign_target_name = None
assign_pending     = []
S_STATE = "main_menu"
Xabar: "Bekor qilindi."
Admin asosiy klaviaturaga qaytadi
```

---

# SCHEDULER — AVTOMATIK XABARLAR

## Ertalab (morning_time, default 08:00)

```
job_morning(app):

  for user in get_all_users():   ← har biri uchun try/except
    uid  = user.user_id
    name = user.full_name

    1. Kechagi bajarilmaganlar:
         pending = get_pending_tasks(uid, yesterday)
         if pending:
           n = carry_over_tasks(uid, yesterday, today)
           if n:
             Xabar:
               "📌 Kecha bajarilmagan vazifalar bugunga o'tkazildi:
                ⚠️ Hisobot yuborish
                ⚠️ Sport"

    2. Ertalabki so'rov (morning_msg settingdan):
         Xabar: "🌅 Xayrli tong, {name}! Bugun nima qilmoqchisiz?..."
         waiting_tasks.add(uid)

         ← Foydalanuvchi yozganda handle_message() waiting_tasks da bormi
           tekshiradi va S_STATE = "waiting_tasks" qilib 3-ekranga yuboradi
```

## Kechki tekshiruv (evening_time, default 20:00)

```
job_evening(app):

  for user in get_all_users():   ← har biri uchun try/except
    uid   = user.user_id
    tasks = get_tasks(uid, today)

    if not tasks: continue   ← vazifa yo'q → skip

    Xabar: "🌙 Kechki tekshiruv vaqti! Birma-bir ko'rib chiqamiz."

    evening_tasks[uid] = [dict(t) for t in tasks]
    evening_idx[uid]   = 0

    _send_evening_task(uid, tasks, idx=0):
      Xabar + InlineKeyboard:
        "🌙 Kechki tekshiruv (1/{N})
         📌 Uchrashuv tayinlash
         Bajardingizmi?"

        [✅ Ha]   callback: ev_done_{task_id}
        [❌ Yo'q]  callback: ev_skip_{task_id}

  FOYDALANUVCHI HA BOSADI (ev_done_{id}):
    mark_task(id, done=True)
    Xabar tahrirlanaqi: "...✅ Bajarildi!"
    evening_next(uid):
      idx += 1
      if idx < len(tasks):
        _send_evening_task(uid, tasks, idx)   ← keyingisi
      else:
        done_count = count done tasks
        Xabar: "🎉 Kechki tekshiruv tugadi! Natija: {done}/{N} bajarildi."
        evening_tasks[uid] = None
        evening_idx[uid]   = None

  FOYDALANUVCHI YO'Q BOSADI (ev_skip_{id}):
    mark_task(id, done=False)
    Xabar tahrirlanaqi: "...❌ Bajarilmadi"
    evening_next(uid)   ← yuqoridagi kabi davom etadi
```

## Admin hisoboti (report_time, default 22:00)

```
job_report(app):

  report = build_report(today):
    "📊 2026-01-15 hisoboti

     👤 Alibek  (2/3 ✅)
       ✅ Uchrashuv tayinlash
       ❌ Sport _(o'tkazilgan)_
       ✅ Hisobot

     📭 Hech narsa kiritmagan:
       — Jasur"

  for admin in get_admins():   ← try/except
    Xabar: report
```

---

# HOLAT JADVALI

| S_STATE | Qachon kiradi | Kutilayotgan narsa | ⬅️ Orqaga qiladi |
|---------|---------------|-------------------|-----------------|
| `main_menu` | /start, har qanday Orqaga | Tugma | — |
| `waiting_tasks` | "Yangi vazifa", "Yana qo'shaman" | Xabar (vazifalar) | main_menu |
| `waiting_more` | Vazifa qo'shilganda | Tugma yoki xabar | main_menu |
| `settings_menu` | "Sozlamalar" | InlineKeyboard | main_menu |
| `editing_setting:{key}` | Sozlama tugmasi | Xabar (yangi qiymat) | main_menu |
| `broadcast_waiting` | "Hammaga xabar" | Xabar (matn) | main_menu |
| `broadcast_confirm` | Matn yozilganda | InlineKeyboard | main_menu |
| `assign_select_user` | "Xodimga vazifa" | InlineKeyboard | main_menu |
| `assign_waiting_tasks` | Xodim tanlanganda | Xabar (vazifalar) | main_menu |
| `assign_confirm` | Vazifalar yozilganda | InlineKeyboard | main_menu |

**Qoida:** Noma'lum xabar kelsa (`S_STATE` holatga to'g'ri kelmasa):
```
Xabar: "Iltimos, quyidagi tugmalardan foydalaning 👇"
Asosiy klaviatura qayta ko'rsatiladi
S_STATE = "main_menu"
```

---

# DB JADVALLARI

```sql
users(
  user_id   INTEGER PRIMARY KEY,
  username  TEXT DEFAULT '',
  full_name TEXT DEFAULT '',
  is_admin  INTEGER DEFAULT 0,
  is_active INTEGER DEFAULT 1
)

tasks(
  id             INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id        INTEGER NOT NULL,
  task_date      TEXT NOT NULL,        -- 'YYYY-MM-DD'
  text           TEXT NOT NULL,
  done           INTEGER DEFAULT 0,
  carried_over   INTEGER DEFAULT 0,
  added_by_admin INTEGER DEFAULT 0,   -- admin qo'shgan bo'lsa 1
  FOREIGN KEY (user_id) REFERENCES users(user_id)
)

daily_submissions(
  user_id  INTEGER NOT NULL,
  sub_date TEXT NOT NULL,
  UNIQUE(user_id, sub_date)
)

settings(
  key        TEXT PRIMARY KEY,
  value      TEXT NOT NULL,
  label      TEXT DEFAULT '',
  updated_at TEXT DEFAULT (datetime('now'))
)
```

## Muhim: ikkita farqli funksiya

| Funksiya | Qachon | Nima qiladi |
|----------|--------|-------------|
| `save_tasks(uid, date, texts)` | Foydalanuvchi o'zi kiritganda | Avvalgini O'CHIRIB qayta yozadi |
| `add_tasks(uid, date, texts)` | Admin xodimga qo'shganda | Mavjudlarga QO'SHADI |

---

# SETTINGS

| key | default | tavsif |
|-----|---------|--------|
| `morning_time` | `08:00` | Ertalab so'rov (HH:MM) |
| `evening_time` | `20:00` | Kechki tekshiruv (HH:MM) |
| `report_time` | `22:00` | Admin hisoboti (HH:MM) |
| `timezone` | `Asia/Tashkent` | Vaqt mintaqasi |
| `morning_msg` | *matn* | `{name}` = foydalanuvchi ismi |
| `evening_intro` | *matn* | Kechki kirish xabari |
| `carried_over_msg` | *matn* | `{tasks}` = bajarilmagan ro'yxat |

Vaqt yoki timezone o'zgarganda `reload_scheduler()` avtomatik chaqiriladi.

---

# FAYLLAR

```
bot.py             — /start, handle_message, handle_callback, main()
database.py        — barcha SQLite: init_db, upsert_user, save_tasks,
                     add_tasks, get_tasks, mark_task, carry_over_tasks,
                     get_setting, set_setting, build_report ...
config.py          — .env: BOT_TOKEN, ADMIN_IDS
scheduler.py       — job_morning, job_evening, job_report,
                     evening_next, create_scheduler, reload_scheduler
admin_handlers.py  — sozlamalar, broadcast, assign task oqimlari
requirements.txt
.env
```

---

# SERVERGA DEPLOY

```bash
# /etc/systemd/system/todo_bot.service
[Unit]
After=network.target

[Service]
WorkingDirectory=/home/ubuntu/kasb-bot
ExecStart=/home/ubuntu/kasb-bot/venv/bin/python bot.py
Restart=always
Environment=PYTHONUNBUFFERED=1

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now todo_bot
sudo journalctl -u todo_bot -f
```

---

# MUAMMOLAR

| Muammo | Yechim |
|--------|--------|
| `ModuleNotFoundError` | `pip install -r requirements.txt` |
| `BOT_TOKEN yo'q` | `.env` faylini tekshiring |
| pip ishlamaydi (Windows) | `python -m pip install -r requirements.txt` |
| Vaqt noto'g'ri | `/admin → Sozlamalar → timezone` |
| Bot qotib qoldi | Har qanday xabar yozing — main_menu ga qaytadi |
