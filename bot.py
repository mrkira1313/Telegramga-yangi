import asyncio
import logging
import os
import time
import aiosqlite
from dotenv import load_dotenv

from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart, Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    Message,
    CallbackQuery,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
)

# ================= SOZLAMALAR =================
load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN", "BU_YERGA_BOT_TOKEN_YOZING")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))  # O'zingizning Telegram ID raqamingiz
DB_NAME = "nexora_pro.db"

logging.basicConfig(level=logging.INFO)
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

# Anti-flood (Spam himoyasi) uchun xotira
user_last_msg = {}


# ================= HOLATLAR (FSM) =================
class AddMovieState(StatesGroup):
    code = State()
    title = State()
    year = State()
    genre = State()
    country = State()
    rating = State()
    description = State()
    video = State()


class DeleteMovieState(StatesGroup):
    code = State()


class AddChannelState(StatesGroup):
    chat_id = State()
    title = State()
    link = State()


class BroadcastState(StatesGroup):
    waiting_msg = State()


class BanState(StatesGroup):
    waiting_id = State()


class OrderMovieState(StatesGroup):
    waiting_name = State()


# ================= MA'LUMOTLAR BAZASI =================
async def init_db():
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                full_name TEXT,
                joined_at TEXT DEFAULT CURRENT_DATE,
                is_banned INTEGER DEFAULT 0
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS movies (
                code TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                year INTEGER,
                genre TEXT,
                country TEXT,
                rating REAL DEFAULT 0.0,
                description TEXT,
                video_id TEXT,
                views INTEGER DEFAULT 0
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS channels (
                chat_id TEXT PRIMARY KEY,
                title TEXT,
                link TEXT
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS favorites (
                user_id INTEGER,
                movie_code TEXT,
                PRIMARY KEY (user_id, movie_code)
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                movie_name TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT
            )
        """)
        await db.execute(
            "INSERT OR IGNORE INTO settings (key, value) VALUES ('protect_content', '0')"
        )
        await db.commit()


async def get_setting(key: str, default: str = "0") -> str:
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute("SELECT value FROM settings WHERE key = ?", (key,))
        row = await cur.fetchone()
        return row[0] if row else default


async def set_setting(key: str, value: str):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute(
            "INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (key, value)
        )
        await db.commit()


async def register_user(user_id: int, full_name: str):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute(
            "INSERT OR IGNORE INTO users (user_id, full_name) VALUES (?, ?)",
            (user_id, full_name),
        )
        await db.commit()


async def is_banned(user_id: int) -> bool:
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute("SELECT is_banned FROM users WHERE user_id = ?", (user_id,))
        row = await cur.fetchone()
        return bool(row and row[0] == 1)


# ================= MAJBURIY OBUNA TEKSHIRUVI =================
async def get_unsubscribed_channels(user_id: int) -> list:
    if user_id == ADMIN_ID:
        return []
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute("SELECT chat_id, title, link FROM channels")
        channels = await cur.fetchall()

    not_sub = []
    for chat_id, title, link in channels:
        try:
            member = await bot.get_chat_member(chat_id=chat_id, user_id=user_id)
            if member.status in ("left", "kicked"):
                not_sub.append((chat_id, title, link))
        except Exception:
            # Agar bot kanalda admin bo'lmasa xato bermasligi uchun
            pass
    return not_sub


def sub_keyboard(channels: list, pending_query: str = "") -> InlineKeyboardMarkup:
    buttons = [[InlineKeyboardButton(text=f"➕ {title}", url=link)] for _, title, link in channels]
    cb_data = f"check_sub:{pending_query}" if pending_query else "check_sub:"
    buttons.append([InlineKeyboardButton(text="✅ Obunani tekshirish", callback_data=cb_data)])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


# ================= KLAVIATURALAR =================
def main_menu_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="🔥 Trend kinolar", callback_data="trending"),
            InlineKeyboardButton(text="🎲 Tasodifiy kino", callback_data="random_movie"),
        ],
        [
            InlineKeyboardButton(text="❤️ Saqlanganlar", callback_data="favorites"),
            InlineKeyboardButton(text="📩 Kino buyurtma", callback_data="order_movie"),
        ],
    ])


def admin_menu_kb(protect: str) -> InlineKeyboardMarkup:
    prot_text = "🔒 Forward: O‘CHIQ" if protect == "1" else "🔓 Forward: OCHIQ"
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="➕ Kino qo‘shish", callback_data="adm_add_movie"),
            InlineKeyboardButton(text="🗑 Kino o‘chirish", callback_data="adm_del_movie"),
        ],
        [
            InlineKeyboardButton(text="📢 Kanallar (Obuna)", callback_data="adm_channels"),
            InlineKeyboardButton(text="📩 Buyurtmalar", callback_data="adm_orders"),
        ],
        [
            InlineKeyboardButton(text="📊 Statistika", callback_data="adm_stats"),
            InlineKeyboardButton(text="📨 Xabar tarqatish", callback_data="adm_broadcast"),
        ],
        [
            InlineKeyboardButton(text="🚫 Ban / Unban", callback_data="adm_ban"),
            InlineKeyboardButton(text=prot_text, callback_data="adm_toggle_protect"),
        ],
        [
            InlineKeyboardButton(text="⬅️ Yopish", callback_data="adm_close"),
        ],
    ])


# ================= KINO YUBORISH =================
async def send_movie(target: Message | CallbackQuery, movie: tuple):
    code, title, year, genre, country, rating, desc, video_id, views = movie
    protect = (await get_setting("protect_content", "0")) == "1"
    text = (
        f"🎬 <b>{title}</b> ({year})\n"
        f"🔑 Kod: <code>{code}</code>\n\n"
        f"🎭 Janr: {genre}\n"
        f"🌍 Davlat: {country}\n"
        f"⭐ Reyting: {rating}/10\n"
        f"👁 Ko‘rishlar: {views}\n\n"
        f"📝 <b>Tavsif:</b>\n{desc}"
    )
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔖 Saqlash", callback_data=f"fav:{code}")]
    ])

    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("UPDATE movies SET views = views + 1 WHERE code = ?", (code,))
        await db.commit()

    msg = target.message if isinstance(target, CallbackQuery) else target
    if video_id and video_id.lower() != "yoq":
        try:
            await msg.answer_video(
                video=video_id,
                caption=text,
                parse_mode="HTML",
                reply_markup=kb,
                protect_content=protect,
            )
            return
        except Exception:
            pass
    await msg.answer(text, parse_mode="HTML", reply_markup=kb, protect_content=protect)


# ================= ASOSIY HANDLERLAR =================
@dp.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    await register_user(message.from_user.id, message.from_user.full_name)
    if await is_banned(message.from_user.id):
        return await message.answer("🚫 Siz botdan bloklangansiz.")

    unsub = await get_unsubscribed_channels(message.from_user.id)
    if unsub:
        return await message.answer(
            "❗ <b>Botdan foydalanish uchun quyidagi kanallarga obuna bo‘ling:</b>",
            parse_mode="HTML",
            reply_markup=sub_keyboard(unsub),
        )

    await message.answer(
        "🎬 <b>NEXORA Kino Botiga xush kelibsiz!</b>\n\n"
        "Kino topish uchun menga <b>kino kodi</b> (masalan: <code>101</code>) "
        "yoki <b>kino nomini</b> (masalan: <code>Titanik</code>) yuboring:",
        parse_mode="HTML",
        reply_markup=main_menu_kb(),
    )


@dp.callback_query(F.data.startswith("check_sub:"))
async def cb_check_sub(callback: CallbackQuery):
    pending = callback.data.split(":", 1)[1]
    unsub = await get_unsubscribed_channels(callback.from_user.id)
    if unsub:
        return await callback.answer("❌ Hali barcha kanallarga obuna bo‘lmadingiz!", show_alert=True)

    await callback.message.delete()
    if pending:
        await process_search_query(callback.message, pending)
    else:
        await callback.message.answer(
            "✅ Rahmat! Endi kino kodi yoki nomini yuborishingiz mumkin:",
            reply_markup=main_menu_kb(),
        )
    await callback.answer()


# ================= 2 XIL QIDIRUV (KOD + NOMI) =================
async def process_search_query(message: Message, query: str):
    async with aiosqlite.connect(DB_NAME) as db:
        # 1. Agar raqam bo'lsa -> avval KOD bo'yicha qidiradi
        if query.isdigit():
            cur = await db.execute("SELECT * FROM movies WHERE code = ?", (query,))
            movie = await cur.fetchone()
            if movie:
                await send_movie(message, movie)
                return

        # 2. NOMI bo'yicha qidiradi
        cur = await db.execute(
            "SELECT code, title, year, rating FROM movies WHERE title LIKE ? LIMIT 10",
            (f"%{query}%",),
        )
        rows = await cur.fetchall()

    if not rows:
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="📩 Adminga buyurtma berish", callback_data="order_movie")]
        ])
        await message.answer(
            f"😔 «{query}» bo‘yicha kino topilmadi.\nAdminga buyurtma qoldirishingiz mumkin:",
            reply_markup=kb,
        )
        return

    if len(rows) == 1:
        async with aiosqlite.connect(DB_NAME) as db:
            cur = await db.execute("SELECT * FROM movies WHERE code = ?", (rows[0][0],))
            movie = await cur.fetchone()
        await send_movie(message, movie)
    else:
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text=f"🎬 {r[1]} ({r[2]}) | Kod: {r[0]}", callback_data=f"movie:{r[0]}")]
            for r in rows
        ])
        await message.answer(f"🔎 «{query}» bo‘yicha topilgan kinolar:", reply_markup=kb)


@dp.callback_query(F.data.startswith("movie:"))
async def cb_open_movie(callback: CallbackQuery):
    code = callback.data.split(":")[1]
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute("SELECT * FROM movies WHERE code = ?", (code,))
        movie = await cur.fetchone()
    if movie:
        await send_movie(callback, movie)
    await callback.answer()


@dp.callback_query(F.data == "trending")
async def cb_trending(callback: CallbackQuery):
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute("SELECT code, title, year, views FROM movies ORDER BY views DESC LIMIT 10")
        rows = await cur.fetchall()
    if not rows:
        await callback.message.answer("📭 Hozircha kinolar yo‘q.")
    else:
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text=f"🔥 {r[1]} ({r[2]}) — {r[3]} 👁", callback_data=f"movie:{r[0]}")]
            for r in rows
        ])
        await callback.message.answer("🔥 <b>Trend kinolar:</b>", parse_mode="HTML", reply_markup=kb)
    await callback.answer()


@dp.callback_query(F.data == "random_movie")
async def cb_random(callback: CallbackQuery):
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute("SELECT * FROM movies ORDER BY RANDOM() LIMIT 1")
        movie = await cur.fetchone()
    if movie:
        await send_movie(callback, movie)
    else:
        await callback.message.answer("📭 Hozircha kinolar yo‘q.")
    await callback.answer()


@dp.callback_query(F.data.startswith("fav:"))
async def cb_fav_add(callback: CallbackQuery):
    code = callback.data.split(":")[1]
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute(
            "INSERT OR IGNORE INTO favorites (user_id, movie_code) VALUES (?, ?)",
            (callback.from_user.id, code),
        )
        await db.commit()
    await callback.answer("🔖 Saqlanganlarga qo‘shildi!", show_alert=True)


@dp.callback_query(F.data == "favorites")
async def cb_favorites(callback: CallbackQuery):
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute(
            """SELECT m.code, m.title, m.year FROM movies m
               JOIN favorites f ON m.code = f.movie_code
               WHERE f.user_id = ?""",
            (callback.from_user.id,),
        )
        rows = await cur.fetchall()
    if not rows:
        await callback.message.answer("🔖 Saqlangan kinolaringiz yo‘q.")
    else:
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text=f"🎬 {r[1]} ({r[2]})", callback_data=f"movie:{r[0]}")]
            for r in rows
        ])
        await callback.message.answer("🔖 <b>Saqlangan kinolar:</b>", parse_mode="HTML", reply_markup=kb)
    await callback.answer()


@dp.callback_query(F.data == "order_movie")
async def cb_order_movie(callback: CallbackQuery, state: FSMContext):
    await state.set_state(OrderMovieState.waiting_name)
    await callback.message.answer("📩 Qaysi kinoni qo‘shishimizni xohlaysiz? Nomini yozing:")
    await callback.answer()


@dp.message(OrderMovieState.waiting_name)
async def process_order(message: Message, state: FSMContext):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute(
            "INSERT INTO orders (user_id, movie_name) VALUES (?, ?)",
            (message.from_user.id, message.text.strip()),
        )
        await db.commit()
    await state.clear()
    await message.answer("✅ Buyurtmangiz adminga yuborildi! Tez orada qo‘shamiz.")
    if ADMIN_ID:
        try:
            await bot.send_message(
                ADMIN_ID,
                f"📩 <b>Yangi kino buyurtma:</b>\n\n"
                f"👤 User: {message.from_user.full_name} (<code>{message.from_user.id}</code>)\n"
                f"🎬 Kino: {message.text}",
                parse_mode="HTML",
            )
        except Exception:
            pass


# ================= ADMIN PANEL (NEXORA CONTROL CENTER) =================
@dp.message(Command("admin"))
async def cmd_admin(message: Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID:
        return
    await state.clear()
    protect = await get_setting("protect_content", "0")
    await message.answer(
        "⚙️ <b>NEXORA CONTROL CENTER</b>\nBoshqaruv bo‘limini tanlang:",
        parse_mode="HTML",
        reply_markup=admin_menu_kb(protect),
    )


@dp.callback_query(F.data == "adm_close")
async def cb_adm_close(callback: CallbackQuery):
    await callback.message.delete()
    await callback.answer()


@dp.callback_query(F.data == "adm_toggle_protect")
async def cb_adm_protect(callback: CallbackQuery):
    if callback.from_user.id != ADMIN_ID:
        return
    cur_val = await get_setting("protect_content", "0")
    new_val = "0" if cur_val == "1" else "1"
    await set_setting("protect_content", new_val)
    await callback.message.edit_reply_markup(reply_markup=admin_menu_kb(new_val))
    await callback.answer(
        "🔒 Kinolarni uzatish/saqlash bloklandi!" if new_val == "1" else "🔓 Kinolarni uzatishga ruxsat berildi!"
    )


# --- Statistika ---
@dp.callback_query(F.data == "adm_stats")
async def cb_adm_stats(callback: CallbackQuery):
    if callback.from_user.id != ADMIN_ID:
        return
    async with aiosqlite.connect(DB_NAME) as db:
        total_u = (await (await db.execute("SELECT COUNT(*) FROM users")).fetchone())[0]
        today_u = (await (await db.execute("SELECT COUNT(*) FROM users WHERE joined_at = CURRENT_DATE")).fetchone())[0]
        banned_u = (await (await db.execute("SELECT COUNT(*) FROM users WHERE is_banned = 1")).fetchone())[0]
        total_m = (await (await db.execute("SELECT COUNT(*) FROM movies")).fetchone())[0]
        orders_c = (await (await db.execute("SELECT COUNT(*) FROM orders")).fetchone())[0]
        top_m = await (await db.execute("SELECT title, views FROM movies ORDER BY views DESC LIMIT 5")).fetchall()

    top_text = "\n".join([f"  • {t} — {v} 👁" for t, v in top_m]) if top_m else "  Hozircha yo‘q"
    text = (
        f"📊 <b>Batafsil statistika</b>\n\n"
        f"👥 Jami foydalanuvchilar: <b>{total_u}</b>\n"
        f"🆕 Bugun qo‘shilgan: <b>{today_u}</b>\n"
        f"🚫 Bloklanganlar: <b>{banned_u}</b>\n"
        f"🎬 Jami kinolar: <b>{total_m}</b>\n"
        f"📩 Ochiq buyurtmalar: <b>{orders_c}</b>\n\n"
        f"🏆 <b>TOP-5 kinolar:</b>\n{top_text}"
    )
    await callback.message.answer(text, parse_mode="HTML")
    await callback.answer()


# --- Kino qo'shish ---
@dp.callback_query(F.data == "adm_add_movie")
async def cb_adm_add(callback: CallbackQuery, state: FSMContext):
    if callback.from_user.id != ADMIN_ID:
        return
    await state.set_state(AddMovieState.code)
    await callback.message.answer("🔑 Kino uchun <b>KOD</b> kiriting (masalan: <code>101</code>):", parse_mode="HTML")
    await callback.answer()


@dp.message(AddMovieState.code)
async def add_m_code(message: Message, state: FSMContext):
    await state.update_data(code=message.text.strip())
    await state.set_state(AddMovieState.title)
    await message.answer("🎬 Kino nomini kiriting:")


@dp.message(AddMovieState.title)
async def add_m_title(message: Message, state: FSMContext):
    await state.update_data(title=message.text.strip())
    await state.set_state(AddMovieState.year)
    await message.answer("📅 Chiqqan yilini kiriting (masalan: 2024):")


@dp.message(AddMovieState.year)
async def add_m_year(message: Message, state: FSMContext):
    await state.update_data(year=int(message.text) if message.text.isdigit() else 2026)
    await state.set_state(AddMovieState.genre)
    await message.answer("🎭 Janrini kiriting:")


@dp.message(AddMovieState.genre)
async def add_m_genre(message: Message, state: FSMContext):
    await state.update_data(genre=message.text.strip())
    await state.set_state(AddMovieState.country)
    await message.answer("🌍 Davlatini kiriting:")


@dp.message(AddMovieState.country)
async def add_m_country(message: Message, state: FSMContext):
    await state.update_data(country=message.text.strip())
    await state.set_state(AddMovieState.rating)
    await message.answer("⭐ Reytingini kiriting (masalan: 8.5):")


@dp.message(AddMovieState.rating)
async def add_m_rating(message: Message, state: FSMContext):
    try:
        r = float(message.text.replace(",", "."))
    except ValueError:
        r = 0.0
    await state.update_data(rating=r)
    await state.set_state(AddMovieState.description)
    await message.answer("📝 Qisqacha tavsifini kiriting:")


@dp.message(AddMovieState.description)
async def add_m_desc(message: Message, state: FSMContext):
    await state.update_data(description=message.text.strip())
    await state.set_state(AddMovieState.video)
    await message.answer("📹 Kinoni video qilib yuboring (yoki <b>yoq</b> deb yozing):", parse_mode="HTML")


@dp.message(AddMovieState.video)
async def add_m_video(message: Message, state: FSMContext):
    data = await state.get_data()
    video_id = message.video.file_id if message.video else "yoq"
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute(
            """INSERT OR REPLACE INTO movies
               (code, title, year, genre, country, rating, description, video_id)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (data["code"], data["title"], data["year"], data["genre"], data["country"], data["rating"], data["description"], video_id),
        )
        await db.commit()
    await state.clear()
    await message.answer(f"✅ «{data['title']}» (Kod: <code>{data['code']}</code>) saqlandi!", parse_mode="HTML")


# --- Kino o'chirish ---
@dp.callback_query(F.data == "adm_del_movie")
async def cb_adm_del(callback: CallbackQuery, state: FSMContext):
    if callback.from_user.id != ADMIN_ID:
        return
    await state.set_state(DeleteMovieState.code)
    await callback.message.answer("🗑 O‘chirmoqchi bo‘lgan kino <b>KODINI</b> yuboring:", parse_mode="HTML")
    await callback.answer()


@dp.message(DeleteMovieState.code)
async def process_del_movie(message: Message, state: FSMContext):
    code = message.text.strip()
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("DELETE FROM movies WHERE code = ?", (code,))
        await db.commit()
    await state.clear()
    await message.answer(f"🗑 <code>{code}</code> kodli kino o‘chirildi.", parse_mode="HTML")


# --- Kanallar (Majburiy obuna boshqaruvi) ---
@dp.callback_query(F.data == "adm_channels")
async def cb_adm_channels(callback: CallbackQuery):
    if callback.from_user.id != ADMIN_ID:
        return
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute("SELECT chat_id, title, link FROM channels")
        rows = await cur.fetchall()
    buttons = [
        [InlineKeyboardButton(text=f"🗑 {title}", callback_data=f"del_ch:{chat_id}")]
        for chat_id, title, _ in rows
    ]
    buttons.append([InlineKeyboardButton(text="➕ Yangi kanal qo‘shish", callback_data="add_ch")])
    await callback.message.answer(
        "📢 <b>Majburiy obuna kanallari:</b>\n(O‘chirish uchun kanal nomiga bosing)",
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons),
    )
    await callback.answer()


@dp.callback_query(F.data == "add_ch")
async def cb_add_ch(callback: CallbackQuery, state: FSMContext):
    if callback.from_user.id != ADMIN_ID:
        return
    await state.set_state(AddChannelState.chat_id)
    await callback.message.answer(
        "Kanal <b>ID</b> sini yoki <b>@username</b> ini yuboring:\n(Bot shu kanalda ADMIN bo‘lishi shart!)",
        parse_mode="HTML",
    )
    await callback.answer()


@dp.message(AddChannelState.chat_id)
async def add_ch_id(message: Message, state: FSMContext):
    await state.update_data(chat_id=message.text.strip())
    await state.set_state(AddChannelState.title)
    await message.answer("Kanal tugmasi uchun nom yozing (masalan: Asosiy kanal):")


@dp.message(AddChannelState.title)
async def add_ch_title(message: Message, state: FSMContext):
    await state.update_data(title=message.text.strip())
    await state.set_state(AddChannelState.link)
    await message.answer("Kanal ssilkasini (havolasini) yuboring (masalan: https://t.me/...):")


@dp.message(AddChannelState.link)
async def add_ch_link(message: Message, state: FSMContext):
    data = await state.get_data()
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute(
            "INSERT OR REPLACE INTO channels (chat_id, title, link) VALUES (?, ?, ?)",
            (data["chat_id"], data["title"], message.text.strip()),
        )
        await db.commit()
    await state.clear()
    await message.answer(f"✅ «{data['title']}» majburiy obunaga qo‘shildi!")


@dp.callback_query(F.data.startswith("del_ch:"))
async def cb_del_ch(callback: CallbackQuery):
    if callback.from_user.id != ADMIN_ID:
        return
    cid = callback.data.split(":", 1)[1]
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("DELETE FROM channels WHERE chat_id = ?", (cid,))
        await db.commit()
    await callback.answer("🗑 Kanal o‘chirildi!", show_alert=True)
    await callback.message.delete()


# --- Buyurtmalar ---
@dp.callback_query(F.data == "adm_orders")
async def cb_adm_orders(callback: CallbackQuery):
    if callback.from_user.id != ADMIN_ID:
        return
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute("SELECT user_id, movie_name FROM orders ORDER BY id DESC LIMIT 20")
        rows = await cur.fetchall()
    if not rows:
        await callback.message.answer("📭 Hozircha yangi kino buyurtmalar yo‘q.")
    else:
        txt = "📩 <b>Oxirgi buyurtmalar:</b>\n\n" + "\n".join(
            [f"• {name} (<code>{uid}</code>)" for uid, name in rows]
        )
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🧹 Hammasini tozalash", callback_data="clear_orders")]
        ])
        await callback.message.answer(txt, parse_mode="HTML", reply_markup=kb)
    await callback.answer()


@dp.callback_query(F.data == "clear_orders")
async def cb_clear_orders(callback: CallbackQuery):
    if callback.from_user.id != ADMIN_ID:
        return
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("DELETE FROM orders")
        await db.commit()
    await callback.message.edit_text("✅ Buyurtmalar ro‘yxati tozalandi.")
    await callback.answer()


# --- Ban / Unban ---
@dp.callback_query(F.data == "adm_ban")
async def cb_adm_ban(callback: CallbackQuery, state: FSMContext):
    if callback.from_user.id != ADMIN_ID:
        return
    await state.set_state(BanState.waiting_id)
    await callback.message.answer("🚫 Bloklash yoki blokdan chiqarish uchun foydalanuvchi <b>ID</b> sini yuboring:", parse_mode="HTML")
    await callback.answer()


@dp.message(BanState.waiting_id)
async def process_ban(message: Message, state: FSMContext):
    if not message.text.isdigit():
        return await message.answer("❌ Iltimos, faqat raqamli Telegram ID yuboring.")
    uid = int(message.text)
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute("SELECT is_banned FROM users WHERE user_id = ?", (uid,))
        row = await cur.fetchone()
        new_status = 0 if (row and row[0] == 1) else 1
        await db.execute("UPDATE users SET is_banned = ? WHERE user_id = ?", (new_status, uid))
        await db.commit()
    await state.clear()
    await message.answer(
        f"🚫 Foydalanuvchi <code>{uid}</code> bloklandi." if new_status else f"✅ Foydalanuvchi <code>{uid}</code> blokdan chiqarildi.",
        parse_mode="HTML",
    )


# --- Broadcast (Xabar tarqatish) ---
@dp.callback_query(F.data == "adm_broadcast")
async def cb_adm_broadcast(callback: CallbackQuery, state: FSMContext):
    if callback.from_user.id != ADMIN_ID:
        return
    await state.set_state(BroadcastState.waiting_msg)
    await callback.message.answer("📨 Barcha foydalanuvchilarga yuboriladigan xabarni (matn, rasm yoki video) yuboring:")
    await callback.answer()


@dp.message(BroadcastState.waiting_msg)
async def process_broadcast(message: Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID:
        return
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute("SELECT user_id FROM users")
        users = await cur.fetchall()
    sent = 0
    for (uid,) in users:
        try:
            await message.copy_to(uid)
            sent += 1
        except Exception:
            pass
    await state.clear()
    await message.answer(f"✅ Xabar <b>{sent}</b> ta foydalanuvchiga muvaffaqiyatli yuborildi!", parse_mode="HTML")


# ================= ODDIY MATN (KOD / NOMI QIDIRUV + ANTI-FLOOD) =================
@dp.message(F.text)
async def handle_text_search(message: Message):
    uid = message.from_user.id
    if await is_banned(uid):
        return

    # Anti-flood (1 soniyadan tez xabar yuborsa to'xtatadi)
    now = time.time()
    if uid != ADMIN_ID and (now - user_last_msg.get(uid, 0)) < 1.0:
        return
    user_last_msg[uid] = now

    query = message.text.strip()
    unsub = await get_unsubscribed_channels(uid)
    if unsub:
        return await message.answer(
            "❗ <b>Kinoni olish uchun quyidagi kanallarga obuna bo‘ling:</b>",
            parse_mode="HTML",
            reply_markup=sub_keyboard(unsub, pending_query=query),
        )

    await process_search_query(message, query)


# ================= ISHGA TUSHIRISH =================
async def main():
    await init_db()
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
