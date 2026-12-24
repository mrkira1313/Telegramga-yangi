import aiosqlite
from datetime import datetime, timedelta

DB_NAME = "fortis_kino.db"

async def init_db():
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS episodes (
                data_id INTEGER PRIMARY KEY AUTOINCREMENT,
                content_id TEXT NOT NULL,
                file_id TEXT NOT NULL,
                qism TEXT NOT NULL,
                sana TEXT
            )
        """)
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
                "like" INTEGER DEFAULT 0,
                deslike INTEGER DEFAULT 0
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS channels (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                channelId TEXT NOT NULL UNIQUE,
                channelType TEXT NOT NULL,
                channelLink TEXT NOT NULL
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS joinRequests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                channelId TEXT NOT NULL,
                userId TEXT NOT NULL,
                UNIQUE(channelId, userId)
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS kabinet (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL UNIQUE,
                pul TEXT NOT NULL DEFAULT '0',
                pul2 TEXT NOT NULL DEFAULT '0',
                odam TEXT NOT NULL DEFAULT '0',
                ban TEXT NOT NULL DEFAULT '0'
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS favorites (
                user_id TEXT NOT NULL,
                content_id INTEGER NOT NULL,
                PRIMARY KEY (user_id, content_id)
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS status (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL UNIQUE,
                kun TEXT NOT NULL,
                date TEXT NOT NULL
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS user_id (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL UNIQUE,
                status TEXT NOT NULL DEFAULT 'user',
                refid TEXT DEFAULT NULL,
                sana TEXT NOT NULL
            )
        """)
        await db.commit()

# --- FOYDALANUVCHILAR VA KABINET ---
async def add_user(uid: int, ref_id: str = None):
    u = str(uid)
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute("SELECT 1 FROM user_id WHERE user_id = ?", (u,))
        if not await cur.fetchone():
            await db.execute(
                "INSERT INTO user_id (user_id, status, refid, sana) VALUES (?, ?, ?, ?)",
                (u, "user", ref_id, now)
            )
            await db.execute(
                "INSERT OR IGNORE INTO kabinet (user_id, pul, pul2, odam, ban) VALUES (?, '0', '0', '0', '0')",
                (u,)
            )
            if ref_id and ref_id != u:
                cur2 = await db.execute("SELECT odam FROM kabinet WHERE user_id = ?", (ref_id,))
                row = await cur2.fetchone()
                if row:
                    await db.execute("UPDATE kabinet SET odam = ? WHERE user_id = ?", (str(int(row[0]) + 1), ref_id))
            await db.commit()
            return True
        return False

async def get_kabinet(uid: int):
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute("SELECT pul, pul2, odam, ban FROM kabinet WHERE user_id = ?", (str(uid),))
        return await cur.fetchone() or ("0", "0", "0", "0")

async def is_admin(uid: int, owner_id: int) -> bool:
    if uid == owner_id:
        return True
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute("SELECT status FROM user_id WHERE user_id = ?", (str(uid),))
        row = await cur.fetchone()
        return row is not None and row[0] == "admin"

async def set_admin(uid: int, is_adm: bool):
    status = "admin" if is_adm else "user"
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("UPDATE user_id SET status = ? WHERE user_id = ?", (status, str(uid)))
        await db.commit()

async def get_admins():
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute("SELECT user_id FROM user_id WHERE status = 'admin'")
        return [r[0] for r in await cur.fetchall()]

async def get_all_users():
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute("SELECT user_id FROM user_id")
        return [int(r[0]) for r in await cur.fetchall()]

# --- VIP (STATUS) ---
async def is_vip(uid: int) -> bool:
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute("SELECT date FROM status WHERE user_id = ?", (str(uid),))
        row = await cur.fetchone()
        if row and row[0]:
            try:
                return datetime.fromisoformat(row[0]) > datetime.now()
            except ValueError:
                return False
        return False

async def grant_vip(uid: int, days: int = 30):
    u = str(uid)
    now = datetime.now()
    until = (now + timedelta(days=days)).isoformat()
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute(
            "INSERT OR REPLACE INTO status (user_id, kun, date) VALUES (?, ?, ?)",
            (u, str(days), until)
        )
        await db.commit()
    return until

# --- KANALLAR VA ZAYAVKA ---
async def get_channels():
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute("SELECT id, channelId, channelType, channelLink FROM channels")
        return await cur.fetchall()

async def add_channel(channel_id: str, channel_type: str, channel_link: str):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute(
            "INSERT OR REPLACE INTO channels (channelId, channelType, channelLink) VALUES (?, ?, ?)",
            (str(channel_id), channel_type, channel_link)
        )
        await db.commit()

async def delete_channel(ch_pk: int):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("DELETE FROM channels WHERE id = ?", (ch_pk,))
        await db.commit()

async def save_join_request(channel_id: str, user_id: int):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute(
            "INSERT OR IGNORE INTO joinRequests (channelId, userId) VALUES (?, ?)",
            (str(channel_id), str(user_id))
        )
        await db.commit()

async def has_join_request(channel_id: str, user_id: int) -> bool:
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute(
            "SELECT 1 FROM joinRequests WHERE channelId = ? AND userId = ?",
            (str(channel_id), str(user_id))
        )
        return (await cur.fetchone()) is not None

# --- KINOLAR VA SERIALLAR ---
async def add_content(nom: str, rasm: str, qismi: str, davlat: str, tili: str, yili: str, janri: str, ctype: str = "movie"):
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute(
            """INSERT INTO contents (nom, rasm, qismi, davlat, tili, yili, janri, qidiruv, sana, ctype, "like", deslike)
               VALUES (?, ?, ?, ?, ?, ?, ?, 0, ?, ?, 0, 0)""",
            (nom, rasm, qismi, davlat, tili, yili, janri, now, ctype)
        )
        await db.commit()
        return cur.lastrowid

async def get_content(content_id: int):
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute(
            """SELECT id, nom, rasm, qismi, davlat, tili, yili, janri, qidiruv, ctype, "like", deslike
               FROM contents WHERE id = ?""",
            (content_id,)
        )
        return await cur.fetchone()

async def delete_content(content_id: int) -> bool:
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute("SELECT 1 FROM contents WHERE id = ?", (content_id,))
        if not await cur.fetchone():
            return False
        await db.execute("DELETE FROM contents WHERE id = ?", (content_id,))
        await db.execute("DELETE FROM episodes WHERE content_id = ?", (str(content_id),))
        await db.execute("DELETE FROM favorites WHERE content_id = ?", (content_id,))
        await db.commit()
        return True

async def search_content(query: str):
    async with aiosqlite.connect(DB_NAME) as db:
        like_q = f"%{query.lower()}%"
        cur = await db.execute(
            "SELECT id, nom, yili, qidiruv, ctype FROM contents WHERE LOWER(nom) LIKE ? OR LOWER(janri) LIKE ? ORDER BY qidiruv DESC LIMIT 15",
            (like_q, like_q)
        )
        return await cur.fetchall()

async def get_top_contents(limit: int = 10):
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute(
            "SELECT id, nom, yili, qidiruv, ctype FROM contents ORDER BY qidiruv DESC LIMIT ?",
            (limit,)
        )
        return await cur.fetchall()

async def get_by_type(ctype: str, limit: int = 15):
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute(
            "SELECT id, nom, yili, qidiruv FROM contents WHERE ctype = ? ORDER BY id DESC LIMIT ?",
            (ctype, limit)
        )
        return await cur.fetchall()

async def inc_search(content_id: int):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("UPDATE contents SET qidiruv = qidiruv + 1 WHERE id = ?", (content_id,))
        await db.commit()

async def vote_content(content_id: int, is_like: bool):
    field = '"like"' if is_like else 'deslike'
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute(f"UPDATE contents SET {field} = {field} + 1 WHERE id = ?", (content_id,))
        await db.commit()

async def toggle_favorite(uid: int, content_id: int) -> bool:
    u = str(uid)
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute("SELECT 1 FROM favorites WHERE user_id = ? AND content_id = ?", (u, content_id))
        if await cur.fetchone():
            await db.execute("DELETE FROM favorites WHERE user_id = ? AND content_id = ?", (u, content_id))
            await db.commit()
            return False
        await db.execute("INSERT INTO favorites (user_id, content_id) VALUES (?, ?)", (u, content_id))
        await db.commit()
        return True

async def get_favorites(uid: int):
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute("""
            SELECT c.id, c.nom, c.yili, c.ctype FROM favorites f
            JOIN contents c ON f.content_id = c.id
            WHERE f.user_id = ?
        """, (str(uid),))
        return await cur.fetchall()

async def add_episode(content_id: int, file_id: str, qism: str):
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute(
            "INSERT INTO episodes (content_id, file_id, qism, sana) VALUES (?, ?, ?, ?)",
            (str(content_id), file_id, str(qism), now)
        )
        await db.commit()

async def get_episodes(content_id: int):
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute(
            "SELECT data_id, file_id, qism FROM episodes WHERE content_id = ? ORDER BY CAST(qism AS INTEGER) ASC",
            (str(content_id),)
        )
        return await cur.fetchall()

async def get_episode_by_num(content_id: int, qism: str):
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute(
            "SELECT data_id, file_id, qism FROM episodes WHERE content_id = ? AND qism = ?",
            (str(content_id), str(qism))
        )
        return await cur.fetchone()

async def get_stats():
    async with aiosqlite.connect(DB_NAME) as db:
        u = (await (await db.execute("SELECT COUNT(*) FROM user_id")).fetchone())[0]
        m = (await (await db.execute("SELECT COUNT(*) FROM contents WHERE ctype = 'movie'")).fetchone())[0]
        s = (await (await db.execute("SELECT COUNT(*) FROM contents WHERE ctype = 'series'")).fetchone())[0]
        e = (await (await db.execute("SELECT COUNT(*) FROM episodes")).fetchone())[0]
        v = (await (await db.execute("SELECT SUM(qidiruv) FROM contents")).fetchone())[0] or 0
        return u, m, s, e, v
