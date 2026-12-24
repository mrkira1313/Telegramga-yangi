import aiosqlite
from datetime import datetime, timedelta

DB_NAME = "kino_bot.db"

async def init_db():
    async with aiosqlite.connect(DB_NAME) as db:
        # Foydalanuvchilar
        await db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                full_name TEXT,
                username TEXT,
                vip_until TEXT,
                referred_by INTEGER,
                referrals_count INTEGER DEFAULT 0,
                joined_at TEXT
            )
        """)
        # Adminlar
        await db.execute("""
            CREATE TABLE IF NOT EXISTS admins (
                user_id INTEGER PRIMARY KEY,
                name TEXT
            )
        """)
        # Majburiy obuna kanallari (oddiy yoki zayavkali)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS channels (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id TEXT UNIQUE,
                title TEXT,
                invite_link TEXT,
                is_request INTEGER DEFAULT 0,
                sub_limit INTEGER DEFAULT 0,
                current_subs INTEGER DEFAULT 0
            )
        """)
        # Zayavka yuborgan foydalanuvchilar (request link uchun)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS join_requests (
                user_id INTEGER,
                chat_id TEXT,
                PRIMARY KEY (user_id, chat_id)
            )
        """)
        # Kinolar va Seriallar (type: 'movie' yoki 'series')
        await db.execute("""
            CREATE TABLE IF NOT EXISTS contents (
                code INTEGER PRIMARY KEY,
                type TEXT DEFAULT 'movie',
                title TEXT,
                description TEXT,
                genre TEXT,
                year TEXT,
                rating TEXT,
                cover_id TEXT,
                file_id TEXT,
                views INTEGER DEFAULT 0,
                likes INTEGER DEFAULT 0,
                dislikes INTEGER DEFAULT 0,
                created_at TEXT
            )
        """)
        # Serial qismlari
        await db.execute("""
            CREATE TABLE IF NOT EXISTS episodes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                content_code INTEGER,
                episode_num INTEGER,
                title TEXT,
                file_id TEXT,
                UNIQUE(content_code, episode_num)
            )
        """)
        # Saqlanganlar (Favorites)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS favorites (
                user_id INTEGER,
                content_code INTEGER,
                PRIMARY KEY (user_id, content_code)
            )
        """)
        # Serial bildirishnomalariga obuna
        await db.execute("""
            CREATE TABLE IF NOT EXISTS series_subs (
                user_id INTEGER,
                content_code INTEGER,
                PRIMARY KEY (user_id, content_code)
            )
        """)
        # Topilmagan qidiruvlar / Buyurtmalar
        await db.execute("""
            CREATE TABLE IF NOT EXISTS requests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                query TEXT,
                status TEXT DEFAULT 'open',
                created_at TEXT
            )
        """)
        await db.commit()

# --- FOYDALANUVCHILAR ---
async def add_user(user_id: int, full_name: str, username: str, referred_by: int = None):
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute("SELECT user_id FROM users WHERE user_id = ?", (user_id,))
        exists = await cur.fetchone()
        if not exists:
            now = datetime.now().isoformat()
            await db.execute(
                "INSERT INTO users (user_id, full_name, username, referred_by, joined_at) VALUES (?, ?, ?, ?, ?)",
                (user_id, full_name, username, referred_by, now)
            )
            if referred_by and referred_by != user_id:
                await db.execute("UPDATE users SET referrals_count = referrals_count + 1 WHERE user_id = ?", (referred_by,))
            await db.commit()
            return True
        return False

async def is_vip(user_id: int) -> bool:
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute("SELECT vip_until FROM users WHERE user_id = ?", (user_id,))
        row = await cur.fetchone()
        if row and row[0]:
            try:
                return datetime.fromisoformat(row[0]) > datetime.now()
            except ValueError:
                return False
        return False

async def grant_vip(user_id: int, days: int = 30):
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute("SELECT vip_until FROM users WHERE user_id = ?", (user_id,))
        row = await cur.fetchone()
        now = datetime.now()
        if row and row[0]:
            try:
                old = datetime.fromisoformat(row[0])
                base = old if old > now else now
            except ValueError:
                base = now
        else:
            base = now
        new_until = (base + timedelta(days=days)).isoformat()
        await db.execute("UPDATE users SET vip_until = ? WHERE user_id = ?", (new_until, user_id))
        await db.commit()
        return new_until

# --- ADMINLAR ---
async def is_admin(user_id: int, owner_id: int) -> bool:
    if user_id == owner_id:
        return True
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute("SELECT 1 FROM admins WHERE user_id = ?", (user_id,))
        return (await cur.fetchone()) is not None

async def get_admins():
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute("SELECT user_id, name FROM admins")
        return await cur.fetchall()

async def add_admin(user_id: int, name: str):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("INSERT OR REPLACE INTO admins (user_id, name) VALUES (?, ?)", (user_id, name))
        await db.commit()

async def remove_admin(user_id: int):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("DELETE FROM admins WHERE user_id = ?", (user_id,))
        await db.commit()

# --- KANALLAR VA ZAYAVKA ---
async def get_channels():
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute("SELECT id, chat_id, title, invite_link, is_request FROM channels")
        return await cur.fetchall()

async def add_channel(chat_id: str, title: str, invite_link: str, is_request: int = 0):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute(
            "INSERT OR REPLACE INTO channels (chat_id, title, invite_link, is_request) VALUES (?, ?, ?, ?)",
            (str(chat_id), title, invite_link, is_request)
        )
        await db.commit()

async def delete_channel(ch_id: int):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("DELETE FROM channels WHERE id = ?", (ch_id,))
        await db.commit()

async def save_join_request(user_id: int, chat_id: str):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute(
            "INSERT OR IGNORE INTO join_requests (user_id, chat_id) VALUES (?, ?)",
            (user_id, str(chat_id))
        )
        await db.commit()

async def has_join_request(user_id: int, chat_id: str) -> bool:
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute(
            "SELECT 1 FROM join_requests WHERE user_id = ? AND chat_id = ?",
            (user_id, str(chat_id))
        )
        return (await cur.fetchone()) is not None

# --- KINOLAR VA SERIALLAR ---
async def get_next_code() -> int:
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute("SELECT MAX(code) FROM contents")
        row = await cur.fetchone()
        return (row[0] or 0) + 1

async def add_content(code: int, c_type: str, title: str, description: str, genre: str, year: str, rating: str, cover_id: str, file_id: str):
    async with aiosqlite.connect(DB_NAME) as db:
        now = datetime.now().isoformat()
        await db.execute("""
            INSERT OR REPLACE INTO contents
            (code, type, title, description, genre, year, rating, cover_id, file_id, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (code, c_type, title, description, genre, year, rating, cover_id, file_id, now))
        await db.commit()

async def get_content(code: int):
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute("""
            SELECT code, type, title, description, genre, year, rating, cover_id, file_id, views, likes, dislikes
            FROM contents WHERE code = ?
        """, (code,))
        return await cur.fetchone()

async def delete_content(code: int) -> bool:
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute("SELECT 1 FROM contents WHERE code = ?", (code,))
        if not await cur.fetchone():
            return False
        await db.execute("DELETE FROM contents WHERE code = ?", (code,))
        await db.execute("DELETE FROM episodes WHERE content_code = ?", (code,))
        await db.execute("DELETE FROM favorites WHERE content_code = ?", (code,))
        await db.execute("DELETE FROM series_subs WHERE content_code = ?", (code,))
        await db.commit()
        return True

async def search_contents(query: str):
    async with aiosqlite.connect(DB_NAME) as db:
        like_q = f"%{query.lower()}%"
        cur = await db.execute("""
            SELECT code, type, title, rating, views FROM contents
            WHERE LOWER(title) LIKE ? OR LOWER(genre) LIKE ?
            ORDER BY views DESC LIMIT 15
        """, (like_q, like_q))
        return await cur.fetchall()

async def increment_view(code: int):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("UPDATE contents SET views = views + 1 WHERE code = ?", (code,))
        await db.commit()

async def vote_content(code: int, is_like: bool):
    field = "likes" if is_like else "dislikes"
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute(f"UPDATE contents SET {field} = {field} + 1 WHERE code = ?", (code,))
        await db.commit()

async def add_episode(content_code: int, episode_num: int, title: str, file_id: str):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("""
            INSERT OR REPLACE INTO episodes (content_code, episode_num, title, file_id)
            VALUES (?, ?, ?, ?)
        """, (content_code, episode_num, title, file_id))
        await db.commit()

async def get_episodes(content_code: int):
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute(
            "SELECT episode_num, title, file_id FROM episodes WHERE content_code = ? ORDER BY episode_num ASC",
            (content_code,)
        )
        return await cur.fetchall()

async def get_episode(content_code: int, episode_num: int):
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute(
            "SELECT episode_num, title, file_id FROM episodes WHERE content_code = ? AND episode_num = ?",
            (content_code, episode_num)
        )
        return await cur.fetchone()

# --- SAQLANGANLAR, OBUNA, STATISTIKA ---
async def toggle_favorite(user_id: int, code: int) -> bool:
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute("SELECT 1 FROM favorites WHERE user_id = ? AND content_code = ?", (user_id, code))
        if await cur.fetchone():
            await db.execute("DELETE FROM favorites WHERE user_id = ? AND content_code = ?", (user_id, code))
            await db.commit()
            return False
        else:
            await db.execute("INSERT INTO favorites (user_id, content_code) VALUES (?, ?)", (user_id, code))
            await db.commit()
            return True

async def get_favorites(user_id: int):
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute("""
            SELECT c.code, c.type, c.title FROM favorites f
            JOIN contents c ON f.content_code = c.code
            WHERE f.user_id = ?
        """, (user_id,))
        return await cur.fetchall()

async def add_series_sub(user_id: int, code: int):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("INSERT OR IGNORE INTO series_subs (user_id, content_code) VALUES (?, ?)", (user_id, code))
        await db.commit()

async def get_series_subs(code: int):
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute("SELECT user_id FROM series_subs WHERE content_code = ?", (code,))
        return [r[0] for r in await cur.fetchall()]

async def add_request(user_id: int, query: str):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute(
            "INSERT INTO requests (user_id, query, created_at) VALUES (?, ?, ?)",
            (user_id, query, datetime.now().isoformat())
        )
        await db.commit()

async def get_stats():
    async with aiosqlite.connect(DB_NAME) as db:
        u = (await (await db.execute("SELECT COUNT(*) FROM users")).fetchone())[0]
        m = (await (await db.execute("SELECT COUNT(*) FROM contents WHERE type = 'movie'")).fetchone())[0]
        s = (await (await db.execute("SELECT COUNT(*) FROM contents WHERE type = 'series'")).fetchone())[0]
        e = (await (await db.execute("SELECT COUNT(*) FROM episodes")).fetchone())[0]
        v = (await (await db.execute("SELECT SUM(views) FROM contents")).fetchone())[0] or 0
        return u, m, s, e, v

async def get_all_user_ids():
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute("SELECT user_id FROM users")
        return [r[0] for r in await cur.fetchall()]
