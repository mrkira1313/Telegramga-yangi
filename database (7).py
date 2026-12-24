import aiosqlite
from datetime import datetime, timedelta
import config

DB_NAME = "fortis_pro.db"

async def init_db():
    async with aiosqlite.connect(DB_NAME) as db:
        # Kontentlar (kino, serial)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS contents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nom TEXT NOT NULL,
                rasm TEXT NOT NULL,
                qismi TEXT NOT NULL,
                davlat TEXT NOT NULL,
                tili TEXT NOT NULL,
                yili TEXT NOT NULL,
                janri TEXT NOT NULL,
                qidiruv INTEGER NOT NULL DEFAULT 0,
                sana TEXT NOT NULL,
                ctype TEXT DEFAULT 'movie',
                likes INTEGER DEFAULT 0,
                dislikes INTEGER DEFAULT 0
            )
        """)
        # Qismlar / Videolar
        await db.execute("""
            CREATE TABLE IF NOT EXISTS episodes (
                data_id INTEGER PRIMARY KEY AUTOINCREMENT,
                content_id INTEGER NOT NULL,
                file_id TEXT NOT NULL,
                qism TEXT NOT NULL,
                sana TEXT
            )
        """)
        # Foydalanuvchilar
        await db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                status TEXT NOT NULL DEFAULT 'user',
                refid INTEGER DEFAULT NULL,
                balance INTEGER NOT NULL DEFAULT 0,
                referrals INTEGER NOT NULL DEFAULT 0,
                banned INTEGER NOT NULL DEFAULT 0,
                ban_until TEXT DEFAULT NULL,
                ban_reason TEXT DEFAULT NULL,
                sana TEXT NOT NULL
            )
        """)
        # Eski bazalar uchun yangi ustunlarni xavfsiz qo'shish
        for col_sql in [
            "ALTER TABLE users ADD COLUMN ban_until TEXT DEFAULT NULL",
            "ALTER TABLE users ADD COLUMN ban_reason TEXT DEFAULT NULL"
        ]:
            try:
                await db.execute(col_sql)
            except Exception:
                pass
        # VIP obuna
        await db.execute("""
            CREATE TABLE IF NOT EXISTS vip_status (
                user_id INTEGER PRIMARY KEY,
                days INTEGER NOT NULL,
                until_date TEXT NOT NULL
            )
        """)
        # Saqlanganlar (Favorites)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS favorites (
                user_id INTEGER NOT NULL,
                content_id INTEGER NOT NULL,
                PRIMARY KEY (user_id, content_id)
            )
        """)
        # Kanallar (type: required_public, required_request, sponsor)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS channels (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                channel_id TEXT NOT NULL,
                channel_type TEXT NOT NULL,
                channel_link TEXT NOT NULL,
                title TEXT DEFAULT 'Kanal'
            )
        """)
        # Zayavkalar
        await db.execute("""
            CREATE TABLE IF NOT EXISTS join_requests (
                channel_id TEXT NOT NULL,
                user_id INTEGER NOT NULL,
                PRIMARY KEY (channel_id, user_id)
            )
        """)
        # Birlamchi sozlamalar va matnlar (bot ichidan o'zgartirish uchun)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
        """)
        # Hamyonlar / Kartalar
        await db.execute("""
            CREATE TABLE IF NOT EXISTS wallets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                number TEXT NOT NULL,
                owner TEXT NOT NULL
            )
        """)

        # Standart sozlamalarni kiritish
        defaults = {
            "bot_active": "1",
            "currency": config.DEFAULT_CURRENCY,
            "vip_price_30": str(config.DEFAULT_VIP_PRICE),
            "vip_price_60": str(config.DEFAULT_VIP_PRICE * 2),
            "vip_price_90": str(config.DEFAULT_VIP_PRICE * 3),
            "studio_name": config.DEFAULT_STUDIO_NAME,
            "start_text": "👋 Xush kelibsiz, <b>{name}</b>!\n🎬 <b>{studio}</b> kino va seriallar botiga marhamat.\n\nPastdagi tugmalardan foydalaning yoki kino kodi / nomini yuboring:",
            "guide_text": "📚 <b>Qo'llanma:</b>\n\n• Kino yoki serial topish uchun uning <b>kodi</b> yoki <b>nomini</b> yuboring.\n• <b>VIP obuna</b> orqali majburiy obunasiz va reklamasiz foydalanishingiz mumkin.\n• Savol va takliflar uchun admin bilan bog'laning.",
            "ads_text": "🤝 <b>Reklama va Homiylik:</b>\n\nBotda reklama berish yoki homiy bo'lish uchun admin bilan bog'laning."
        }
        for k, v in defaults.items():
            await db.execute("INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)", (k, v))

        # Standart hamyon
        cur = await db.execute("SELECT COUNT(*) FROM wallets")
        if (await cur.fetchone())[0] == 0:
            await db.execute(
                "INSERT INTO wallets (name, number, owner) VALUES (?, ?, ?)",
                ("Uzcard / Humo", config.DEFAULT_PAYMENT_CARD, config.DEFAULT_PAYMENT_OWNER)
            )

        await db.commit()

# ================= SOZLAMALAR =================
async def get_setting(key: str, default: str = "") -> str:
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute("SELECT value FROM settings WHERE key = ?", (key,))
        row = await cur.fetchone()
        return row[0] if row else default

async def set_setting(key: str, value: str):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (key, str(value)))
        await db.commit()

# ================= HAMYONLAR =================
async def get_wallets():
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute("SELECT id, name, number, owner FROM wallets")
        return await cur.fetchall()

async def add_wallet(name: str, number: str, owner: str):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("INSERT INTO wallets (name, number, owner) VALUES (?, ?, ?)", (name, number, owner))
        await db.commit()

async def delete_wallet(wid: int):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("DELETE FROM wallets WHERE id = ?", (wid,))
        await db.commit()

# ================= FOYDALANUVCHILAR =================
async def add_user(uid: int, ref_id: int = None):
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute("SELECT 1 FROM users WHERE user_id = ?", (uid,))
        if not await cur.fetchone():
            await db.execute(
                "INSERT INTO users (user_id, status, refid, balance, referrals, banned, sana) VALUES (?, 'user', ?, 0, 0, 0, ?)",
                (uid, ref_id, now)
            )
            if ref_id and ref_id != uid:
                await db.execute("UPDATE users SET referrals = referrals + 1 WHERE user_id = ?", (ref_id,))
            await db.commit()
            return True
        return False

async def get_user(uid: int):
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute(
            "SELECT user_id, status, balance, referrals, banned, sana FROM users WHERE user_id = ?",
            (uid,)
        )
        return await cur.fetchone()

async def change_balance(uid: int, amount: int):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("UPDATE users SET balance = MAX(0, balance + ?) WHERE user_id = ?", (amount, uid))
        await db.commit()

async def set_ban(uid: int, banned: bool, days: int = None, reason: str = None):
    async with aiosqlite.connect(DB_NAME) as db:
        if not banned:
            await db.execute(
                "UPDATE users SET banned = 0, ban_until = NULL, ban_reason = NULL WHERE user_id = ?",
                (uid,)
            )
        else:
            until = (datetime.now() + timedelta(days=days)).isoformat() if days else None
            await db.execute(
                "UPDATE users SET banned = 1, ban_until = ?, ban_reason = ? WHERE user_id = ?",
                (until, reason, uid)
            )
        await db.commit()

async def is_banned(uid: int) -> bool:
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute("SELECT banned, ban_until FROM users WHERE user_id = ?", (uid,))
        row = await cur.fetchone()
        if not row or row[0] != 1:
            return False
        ban_until = row[1]
        if ban_until:
            try:
                if datetime.fromisoformat(ban_until) <= datetime.now():
                    await db.execute("UPDATE users SET banned = 0, ban_until = NULL, ban_reason = NULL WHERE user_id = ?", (uid,))
                    await db.commit()
                    return False
            except ValueError:
                pass
        return True

async def get_ban_info(uid: int):
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute("SELECT banned, ban_until, ban_reason FROM users WHERE user_id = ?", (uid,))
        return await cur.fetchone()

async def get_banned_users():
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute("SELECT user_id, ban_until, ban_reason FROM users WHERE banned = 1")
        return await cur.fetchall()

async def revoke_vip(uid: int):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("DELETE FROM vip_status WHERE user_id = ?", (uid,))
        await db.commit()

async def delete_user_full(uid: int):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("DELETE FROM favorites WHERE user_id = ?", (uid,))
        await db.execute("DELETE FROM vip_status WHERE user_id = ?", (uid,))
        await db.execute("DELETE FROM join_requests WHERE user_id = ?", (uid,))
        await db.execute("DELETE FROM users WHERE user_id = ?", (uid,))
        await db.commit()

async def is_admin(uid: int, owner_id: int) -> bool:
    if uid == owner_id:
        return True
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute("SELECT status FROM users WHERE user_id = ?", (uid,))
        row = await cur.fetchone()
        return row is not None and row[0] == "admin"

async def set_admin(uid: int, is_adm: bool):
    status = "admin" if is_adm else "user"
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("INSERT OR IGNORE INTO users (user_id, status, sana) VALUES (?, ?, ?)", (uid, status, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
        await db.execute("UPDATE users SET status = ? WHERE user_id = ?", (status, uid))
        await db.commit()

async def get_admins():
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute("SELECT user_id FROM users WHERE status = 'admin'")
        return [r[0] for r in await cur.fetchall()]

async def get_all_users():
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute("SELECT user_id FROM users")
        return [r[0] for r in await cur.fetchall()]

# ================= VIP =================
async def is_vip(uid: int) -> bool:
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute("SELECT until_date FROM vip_status WHERE user_id = ?", (uid,))
        row = await cur.fetchone()
        if row and row[0]:
            try:
                return datetime.fromisoformat(row[0]) > datetime.now()
            except ValueError:
                return False
        return False

async def get_vip_until(uid: int):
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute("SELECT until_date FROM vip_status WHERE user_id = ?", (uid,))
        row = await cur.fetchone()
        return row[0][:10] if row and row[0] else None

async def grant_vip(uid: int, days: int):
    now = datetime.now()
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute("SELECT until_date FROM vip_status WHERE user_id = ?", (uid,))
        row = await cur.fetchone()
        base = now
        if row and row[0]:
            try:
                old = datetime.fromisoformat(row[0])
                if old > now:
                    base = old
            except ValueError:
                pass
        until = (base + timedelta(days=days)).isoformat()
        await db.execute("INSERT OR REPLACE INTO vip_status (user_id, days, until_date) VALUES (?, ?, ?)", (uid, days, until))
        await db.commit()
    return until[:10]

# ================= KANALLAR =================
async def get_channels(ctype: str = None):
    async with aiosqlite.connect(DB_NAME) as db:
        if ctype == "required":
            cur = await db.execute("SELECT id, channel_id, channel_type, channel_link, title FROM channels WHERE channel_type IN ('public', 'request')")
        elif ctype:
            cur = await db.execute("SELECT id, channel_id, channel_type, channel_link, title FROM channels WHERE channel_type = ?", (ctype,))
        else:
            cur = await db.execute("SELECT id, channel_id, channel_type, channel_link, title FROM channels")
        return await cur.fetchall()

async def add_channel(channel_id: str, channel_type: str, channel_link: str, title: str = "Kanal"):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute(
            "INSERT INTO channels (channel_id, channel_type, channel_link, title) VALUES (?, ?, ?, ?)",
            (str(channel_id), channel_type, channel_link, title)
        )
        await db.commit()

async def delete_channel(ch_pk: int):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("DELETE FROM channels WHERE id = ?", (ch_pk,))
        await db.commit()

async def save_join_request(channel_id: str, user_id: int):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("INSERT OR IGNORE INTO join_requests (channel_id, user_id) VALUES (?, ?)", (str(channel_id), user_id))
        await db.commit()

async def has_join_request(channel_id: str, user_id: int) -> bool:
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute("SELECT 1 FROM join_requests WHERE channel_id = ? AND user_id = ?", (str(channel_id), user_id))
        return (await cur.fetchone()) is not None

# ================= KONTENTLAR =================
async def add_content(nom: str, rasm: str, qismi: str, davlat: str, tili: str, yili: str, janri: str, ctype: str = "movie"):
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute(
            """INSERT INTO contents (nom, rasm, qismi, davlat, tili, yili, janri, qidiruv, sana, ctype, likes, dislikes)
               VALUES (?, ?, ?, ?, ?, ?, ?, 0, ?, ?, 0, 0)""",
            (nom, rasm, qismi, davlat, tili, yili, janri, now, ctype)
        )
        await db.commit()
        return cur.lastrowid

async def update_content_field(cid: int, field: str, value: str):
    if field not in ("nom", "rasm", "qismi", "davlat", "tili", "yili", "janri", "ctype"):
        return False
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute(f"UPDATE contents SET {field} = ? WHERE id = ?", (value, cid))
        await db.commit()
        return True

async def get_content(cid: int):
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute(
            "SELECT id, nom, rasm, qismi, davlat, tili, yili, janri, qidiruv, ctype, likes, dislikes FROM contents WHERE id = ?",
            (cid,)
        )
        return await cur.fetchone()

async def delete_content(cid: int) -> bool:
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute("SELECT 1 FROM contents WHERE id = ?", (cid,))
        if not await cur.fetchone():
            return False
        await db.execute("DELETE FROM contents WHERE id = ?", (cid,))
        await db.execute("DELETE FROM episodes WHERE content_id = ?", (cid,))
        await db.execute("DELETE FROM favorites WHERE content_id = ?", (cid,))
        await db.commit()
        return True

async def search_content(query: str):
    async with aiosqlite.connect(DB_NAME) as db:
        like_q = f"%{query.lower()}%"
        cur = await db.execute(
            "SELECT id, nom, yili, qidiruv, ctype FROM contents WHERE LOWER(nom) LIKE ? OR LOWER(janri) LIKE ? OR LOWER(davlat) LIKE ? ORDER BY qidiruv DESC LIMIT 20",
            (like_q, like_q, like_q)
        )
        return await cur.fetchall()

async def search_by_genre(genre: str):
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute(
            "SELECT id, nom, yili, qidiruv, ctype FROM contents WHERE LOWER(janri) LIKE ? ORDER BY qidiruv DESC LIMIT 20",
            (f"%{genre.lower()}%",)
        )
        return await cur.fetchall()

async def get_latest_contents(limit: int = 12):
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute("SELECT id, nom, yili, qidiruv, ctype FROM contents ORDER BY id DESC LIMIT ?", (limit,))
        return await cur.fetchall()

async def get_top_contents(limit: int = 12):
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute("SELECT id, nom, yili, qidiruv, ctype FROM contents ORDER BY qidiruv DESC LIMIT ?", (limit,))
        return await cur.fetchall()

async def get_all_contents():
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute("SELECT id, nom, yili, qismi, janri, ctype FROM contents ORDER BY id ASC")
        return await cur.fetchall()

async def inc_search(cid: int):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("UPDATE contents SET qidiruv = qidiruv + 1 WHERE id = ?", (cid,))
        await db.commit()

async def vote_content(cid: int, is_like: bool):
    field = "likes" if is_like else "dislikes"
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute(f"UPDATE contents SET {field} = {field} + 1 WHERE id = ?", (cid,))
        await db.commit()

async def toggle_favorite(uid: int, cid: int) -> bool:
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute("SELECT 1 FROM favorites WHERE user_id = ? AND content_id = ?", (uid, cid))
        if await cur.fetchone():
            await db.execute("DELETE FROM favorites WHERE user_id = ? AND content_id = ?", (uid, cid))
            await db.commit()
            return False
        await db.execute("INSERT INTO favorites (user_id, content_id) VALUES (?, ?)", (uid, cid))
        await db.commit()
        return True

async def get_favorites(uid: int):
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute("""
            SELECT c.id, c.nom, c.yili, c.ctype FROM favorites f
            JOIN contents c ON f.content_id = c.id
            WHERE f.user_id = ?
        """, (uid,))
        return await cur.fetchall()

# ================= QISMLAR =================
async def add_episode(cid: int, file_id: str, qism: str):
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("INSERT INTO episodes (content_id, file_id, qism, sana) VALUES (?, ?, ?, ?)", (cid, file_id, str(qism), now))
        await db.commit()

async def get_episodes(cid: int):
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute(
            "SELECT data_id, file_id, qism FROM episodes WHERE content_id = ? ORDER BY CAST(qism AS INTEGER) ASC",
            (cid,)
        )
        return await cur.fetchall()

async def get_episode_by_num(cid: int, qism: str):
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute("SELECT data_id, file_id, qism FROM episodes WHERE content_id = ? AND qism = ?", (cid, str(qism)))
        return await cur.fetchone()

async def delete_episode(data_id: int):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("DELETE FROM episodes WHERE data_id = ?", (data_id,))
        await db.commit()

# ================= STATISTIKA =================
async def get_stats():
    async with aiosqlite.connect(DB_NAME) as db:
        u = (await (await db.execute("SELECT COUNT(*) FROM users")).fetchone())[0]
        vips = (await (await db.execute("SELECT COUNT(*) FROM vip_status")).fetchone())[0]
        m = (await (await db.execute("SELECT COUNT(*) FROM contents WHERE ctype = 'movie'")).fetchone())[0]
        s = (await (await db.execute("SELECT COUNT(*) FROM contents WHERE ctype = 'series'")).fetchone())[0]
        e = (await (await db.execute("SELECT COUNT(*) FROM episodes")).fetchone())[0]
        v = (await (await db.execute("SELECT SUM(qidiruv) FROM contents")).fetchone())[0] or 0
        return u, vips, m, s, e, v
