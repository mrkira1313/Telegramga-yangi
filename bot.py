import asyncio
import logging
import os
import sqlite3
from datetime import datetime
from dotenv import load_dotenv

from aiogram import Bot, Dispatcher, F, types
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    ReplyKeyboardMarkup, KeyboardButton,
    InlineKeyboardMarkup, InlineKeyboardButton,
    ChatJoinRequest
)
from aiogram.exceptions import TelegramForbiddenError, TelegramBadRequest

# --- SOZLAMALAR ---
load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN", "SIZNING_BOT_TOKENINGIZ")
ADMIN_IDS = [int(x) for x in os.getenv("ADMIN_IDS", "123456789").split(",") if x.strip()]
DB_NAME = "anime_bot.db"

logging.basicConfig(level=logging.INFO)
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()


# --- MA'LUMOTLAR BAZASI (SQLite3) ---
class Database:
    def __init__(self, db_name: str = DB_NAME):
        self.conn = sqlite3.connect(db_name)
        self.conn.row_factory = sqlite3.Row
        self.cursor = self.conn.cursor()
        self.create_tables()

    def create_tables(self):
        self.cursor.execute("""
            CREATE TABLE IF NOT EXISTS anime_datas (
                data_id INTEGER PRIMARY KEY AUTOINCREMENT,
                anime_id TEXT NOT NULL,
                file_id TEXT NOT NULL,
                qism TEXT NOT NULL,
                sana TEXT
            )
        """)
        self.cursor.execute("""
            CREATE TABLE IF NOT EXISTS animelar (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nom TEXT NOT NULL,
                rams TEXT NOT NULL,
                qismi TEXT NOT NULL,
                davlat TEXT NOT NULL,
                tili TEXT NOT NULL,
                yili TEXT NOT NULL,
                janri TEXT NOT NULL,
                qidiruv INTEGER NOT NULL DEFAULT 0,
                sana TEXT NOT NULL,
                aniType TEXT,
                like_count INTEGER DEFAULT 0,
                dislike_count INTEGER DEFAULT 0
            )
        """)
        self.cursor.execute("""
            CREATE TABLE IF NOT EXISTS channels (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                channelId VARCHAR(32) NOT NULL UNIQUE,
                channelType VARCHAR(255) NOT NULL,
                channelLink VARCHAR(255) NOT NULL
            )
        """)
        self.cursor.execute("""
            CREATE TABLE IF NOT EXISTS joinRequests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                channelId VARCHAR(32) NOT NULL,
                userId VARCHAR(255) NOT NULL,
                UNIQUE(channelId, userId)
            )
        """)
        self.cursor.execute("""
            CREATE TABLE IF NOT EXISTS kabinet (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id VARCHAR(250) NOT NULL UNIQUE,
                pul VARCHAR(250) NOT NULL DEFAULT '0',
                pul2 VARCHAR(250) NOT NULL DEFAULT '0',
                odam VARCHAR(250) NOT NULL DEFAULT '0',
                ban TEXT NOT NULL DEFAULT 'unban'
            )
        """)
        self.cursor.execute("""
            CREATE TABLE IF NOT EXISTS send (
                send_id INTEGER PRIMARY KEY AUTOINCREMENT,
                time1 TEXT NOT NULL,
                time2 TEXT NOT NULL,
                start_id TEXT NOT NULL,
                stop_id TEXT NOT NULL,
                admin_id TEXT NOT NULL,
                message_id TEXT NOT NULL,
                reply_markup TEXT NOT NULL,
                step TEXT NOT NULL,
                time3 TEXT NOT NULL,
                time4 TEXT NOT NULL,
                time5 TEXT NOT NULL
            )
        """)
        self.cursor.execute("""
            CREATE TABLE IF NOT EXISTS status (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id VARCHAR(250) NOT NULL,
                kun VARCHAR(250) NOT NULL,
                date TEXT NOT NULL
            )
        """)
        self.cursor.execute("""
            CREATE TABLE IF NOT EXISTS user_id (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id VARCHAR(250) NOT NULL UNIQUE,
                status TEXT NOT NULL DEFAULT 'user',
                refid VARCHAR(11) DEFAULT NULL,
                sana VARCHAR(250) NOT NULL
            )
        """)
        self.conn.commit()

    # Foydalanuvchi va kabinet
    def add_user(self, user_id: int, refid: str = None) -> bool:
        sana = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        uid = str(user_id)
        exists = self.cursor.execute("SELECT 1 FROM user_id WHERE user_id = ?", (uid,)).fetchone()
        if not exists:
            self.cursor.execute(
                "INSERT INTO user_id (user_id, status, refid, sana) VALUES (?, 'user', ?, ?)",
                (uid, refid, sana)
            )
            self.cursor.execute(
                "INSERT INTO kabinet (user_id, pul, pul2, odam, ban) VALUES (?, '0', '0', '0', 'unban')",
                (uid,)
            )
            if refid and refid != uid:
                self.cursor.execute(
                    "UPDATE kabinet SET odam = CAST(odam AS INTEGER) + 1 WHERE user_id = ?",
                    (str(refid),)
                )
            self.conn.commit()
            return True
        return False

    def get_cabinet(self, user_id: int):
        return self.cursor.execute("SELECT * FROM kabinet WHERE user_id = ?", (str(user_id),)).fetchone()

    def set_ban(self, user_id: str, ban_status: str = "ban"):
        self.cursor.execute("UPDATE kabinet SET ban = ? WHERE user_id = ?", (ban_status, str(user_id)))
        self.conn.commit()

    def is_banned(self, user_id: int) -> bool:
        row = self.get_cabinet(user_id)
        return bool(row and row["ban"] == "ban")

    def get_all_users(self):
        return [r["user_id"] for r in self.cursor.execute("SELECT user_id FROM user_id").fetchall()]

    def get_stats(self):
        total = self.cursor.execute("SELECT COUNT(*) FROM user_id").fetchone()[0]
        today = datetime.now().strftime("%Y-%m-%d")
        today_users = self.cursor.execute(
            "SELECT COUNT(*) FROM user_id WHERE sana LIKE ?", (f"{today}%",)
        ).fetchone()[0]
        animes = self.cursor.execute("SELECT COUNT(*) FROM animelar").fetchone()[0]
        episodes = self.cursor.execute("SELECT COUNT(*) FROM anime_datas").fetchone()[0]
        channels = self.cursor.execute("SELECT COUNT(*) FROM channels").fetchone()[0]
        return {
            "total": total,
            "today": today_users,
            "animes": animes,
            "episodes": episodes,
            "channels": channels
        }

    # Anime va qidiruv
    def add_anime(self, nom, rams, qismi, davlat, tili, yili, janri, ani_type="Anime") -> int:
        sana = datetime.now().strftime("%Y-%m-%d")
        self.cursor.execute("""
            INSERT INTO animelar (nom, rams, qismi, davlat, tili, yili, janri, qidiruv, sana, aniType)
            VALUES (?, ?, ?, ?, ?, ?, ?, 0, ?, ?)
        """, (nom, rams, qismi, davlat, tili, yili, janri, sana, ani_type))
        self.conn.commit()
        return self.cursor.lastrowid

    def add_episode(self, anime_id: int, file_id: str, qism: str):
        sana = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.cursor.execute(
            "INSERT INTO anime_datas (anime_id, file_id, qism, sana) VALUES (?, ?, ?, ?)",
            (str(anime_id), file_id, str(qism), sana)
        )
        self.conn.commit()

    def get_anime_by_id(self, anime_id: int):
        self.cursor.execute("UPDATE animelar SET qidiruv = qidiruv + 1 WHERE id = ?", (anime_id,))
        self.conn.commit()
        return self.cursor.execute("SELECT * FROM animelar WHERE id = ?", (anime_id,)).fetchone()

    def search_anime_by_name(self, query: str):
        return self.cursor.execute(
            "SELECT * FROM animelar WHERE nom LIKE ? ORDER BY qidiruv DESC LIMIT 10",
            (f"%{query}%",)
        ).fetchall()

    def get_episodes(self, anime_id: int):
        return self.cursor.execute(
            "SELECT * FROM anime_datas WHERE anime_id = ? ORDER BY CAST(qism AS INTEGER) ASC",
            (str(anime_id),)
        ).fetchall()

    def get_episode_by_data_id(self, data_id: int):
        return self.cursor.execute("SELECT * FROM anime_datas WHERE data_id = ?", (data_id,)).fetchone()

    def add_reaction(self, anime_id: int, reaction: str):
        col = "like_count" if reaction == "like" else "dislike_count"
        self.cursor.execute(f"UPDATE animelar SET {col} = {col} + 1 WHERE id = ?", (anime_id,))
        self.conn.commit()

    # Kanallar va zayavka
    def add_channel(self, channel_id: str, channel_type: str, channel_link: str):
        self.cursor.execute(
            "INSERT OR REPLACE INTO channels (channelId, channelType, channelLink) VALUES (?, ?, ?)",
            (str(channel_id), channel_type, channel_link)
        )
        self.conn.commit()

    def get_channels(self):
        return self.cursor.execute("SELECT * FROM channels").fetchall()

    def delete_channel(self, ch_id: int):
        self.cursor.execute("DELETE FROM channels WHERE id = ?", (ch_id,))
        self.conn.commit()

    def add_join_request(self, channel_id: str, user_id: str):
        self.cursor.execute(
            "INSERT OR IGNORE INTO joinRequests (channelId, userId) VALUES (?, ?)",
            (str(channel_id), str(user_id))
        )
        self.conn.commit()

    def has_join_request(self, channel_id: str, user_id: str) -> bool:
        row = self.cursor.execute(
            "SELECT 1 FROM joinRequests WHERE channelId = ? AND userId = ?",
            (str(channel_id), str(user_id))
        ).fetchone()
        return bool(row)


db = Database()


# --- HOLATLAR (FSM) ---
class BotStates(StatesGroup):
    search_name = State()
    add_anime_nom = State()
    add_anime_rasm = State()
    add_anime_qismi = State()
    add_anime_davlat = State()
    add_anime_tili = State()
    add_anime_yili = State()
    add_anime_janri = State()
    add_ep_id = State()
    add_ep_qism = State()
    add_ep_video = State()
    add_channel_id = State()
    add_channel_type = State()
    add_channel_link = State()
    broadcast = State()
    ban_user = State()


# --- KLAVIATURALAR ---
def main_menu(user_id: int):
    buttons = [
        [KeyboardButton(text="🔎 Nomi bo'yicha qidirish"), KeyboardButton(text="🔢 Kod bo'yicha qidirish")],
        [KeyboardButton(text="👤 Shaxsiy kabinet"), KeyboardButton(text="ℹ️ Yordam / Aloqa")]
    ]
    if user_id in ADMIN_IDS:
        buttons.append([KeyboardButton(text="🛡️ Admin panel")])
    return ReplyKeyboardMarkup(keyboard=buttons, resize_keyboard=True)


def admin_menu():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📊 Statistika"), KeyboardButton(text="📨 Rassilka")],
            [KeyboardButton(text="➕ Anime qo'shish"), KeyboardButton(text="🎬 Qism qo'shish")],
            [KeyboardButton(text="📢 Kanal qo'shish"), KeyboardButton(text="🗑 Kanallar ro'yxati")],
            [KeyboardButton(text="🚫 Ban / Unban"), KeyboardButton(text="🔙 Asosiy menyu")]
        ],
        resize_keyboard=True
    )


def cancel_kb():
    return ReplyKeyboardMarkup(keyboard=[[KeyboardButton(text="❌ Bekor qilish")]], resize_keyboard=True)


# --- MAJBURIY OBUNA TEKSHIRUVI ---
async def check_subs(user_id: int):
    if user_id in ADMIN_IDS:
        return True, None
    channels = db.get_channels()
    not_subbed = []
    for ch in channels:
        ch_id, ch_type, ch_link = ch["channelId"], ch["channelType"], ch["channelLink"]
        if ch_type == "request":
            if not db.has_join_request(ch_id, str(user_id)):
                not_subbed.append((ch_link, "➕ Zayavka yuborish"))
        else:
            try:
                member = await bot.get_chat_member(chat_id=ch_id, user_id=user_id)
                if member.status not in ("member", "administrator", "creator"):
                    not_subbed.append((ch_link, "📢 Obuna bo'lish"))
            except Exception:
                continue

    if not_subbed:
        kb = [[InlineKeyboardButton(text=text, url=link)] for link, text in not_subbed]
        kb.append([InlineKeyboardButton(text="✅ Tekshirish", callback_data="check_sub")])
        return False, InlineKeyboardMarkup(inline_keyboard=kb)
    return True, None


@dp.chat_join_request()
async def handle_join_request(event: ChatJoinRequest):
    db.add_join_request(str(event.chat.id), str(event.from_user.id))


# --- START VA BEKOR QILISH ---
@dp.message(CommandStart())
async def cmd_start(message: types.Message, state: FSMContext):
    await state.clear()
    args = message.text.split()
    refid = args[1] if len(args) > 1 and args[1].isdigit() else None
    db.add_user(message.from_user.id, refid)

    if db.is_banned(message.from_user.id):
        return await message.answer("🚫 Siz botdan bloklangansiz!")

    is_sub, markup = await check_subs(message.from_user.id)
    if not is_sub:
        return await message.answer(
            "❗️ Botdan foydalanish uchun quyidagi kanallarga obuna bo'ling:",
            reply_markup=markup
        )

    await message.answer(
        f"👋 Assalomu alaykum, <b>{message.from_user.first_name}</b>!\n\n"
        "🎬 Anime va kinolarni topish uchun menga uning <b>kodini (artikul)</b> yuboring "
        "yoki quyidagi tugmalardan foydalaning:",
        parse_mode="HTML",
        reply_markup=main_menu(message.from_user.id)
    )


@dp.callback_query(F.data == "check_sub")
async def cb_check_sub(call: types.CallbackQuery):
    is_sub, markup = await check_subs(call.from_user.id)
    if not is_sub:
        await call.answer("❗️ Hali barcha kanallarga obuna bo'lmagansiz!", show_alert=True)
    else:
        await call.message.delete()
        await call.message.answer(
            "✅ Rahmat! Endi botdan to'liq foydalanishingiz mumkin.",
            reply_markup=main_menu(call.from_user.id)
        )


@dp.message(F.text == "❌ Bekor qilish")
async def cmd_cancel(message: types.Message, state: FSMContext):
    await state.clear()
    kb = admin_menu() if message.from_user.id in ADMIN_IDS else main_menu(message.from_user.id)
    await message.answer("❌ Jarayon bekor qilindi.", reply_markup=kb)


@dp.message(F.text == "🔙 Asosiy menyu")
async def back_to_main(message: types.Message, state: FSMContext):
    await state.clear()
    await message.answer("🏠 Asosiy menyu:", reply_markup=main_menu(message.from_user.id))


# --- FOYDALANUVCHI BO'LIMLARI ---
@dp.message(F.text == "👤 Shaxsiy kabinet")
async def user_cabinet(message: types.Message):
    cab = db.get_cabinet(message.from_user.id)
    me = await bot.get_me()
    ref_link = f"https://t.me/{me.username}?start={message.from_user.id}"
    await message.answer(
        f"👤 <b>Shaxsiy kabinet</b>\n\n"
        f"🆔 ID: <code>{message.from_user.id}</code>\n"
        f"💰 Balans: <b>{cab['pul']} so'm</b>\n"
        f"👥 Taklif qilganlar: <b>{cab['odam']} ta</b>\n\n"
        f"🔗 Sizning referal havolangiz:\n<code>{ref_link}</code>",
        parse_mode="HTML"
    )


@dp.message(F.text == "ℹ️ Yordam / Aloqa")
async def help_info(message: types.Message):
    await message.answer(
        "ℹ️ <b>Botdan foydalanish:</b>\n"
        "• Anime kodini (masalan: <code>1</code>) to'g'ridan-to'g'ri yuboring.\n"
        "• Yoki <b>Nomi bo'yicha qidirish</b> tugmasini bosing.",
        parse_mode="HTML"
    )


@dp.message(F.text == "🔢 Kod bo'yicha qidirish")
async def ask_code(message: types.Message):
    await message.answer("🔢 Kerakli anime yoki kino kodini (raqamda) yuboring:")


@dp.message(F.text == "🔎 Nomi bo'yicha qidirish")
async def ask_name(message: types.Message, state: FSMContext):
    await state.set_state(BotStates.search_name)
    await message.answer("🔎 Anime yoki kino nomini yozing:", reply_markup=cancel_kb())


@dp.message(BotStates.search_name)
async def process_name_search(message: types.Message, state: FSMContext):
    results = db.search_anime_by_name(message.text.strip())
    await state.clear()
    if not results:
        return await message.answer(
            "😔 Bu nom bo'yicha hech narsa topilmadi.",
            reply_markup=main_menu(message.from_user.id)
        )
    kb = [[InlineKeyboardButton(text=f"🎬 {r['nom']} (Kod: {r['id']})", callback_data=f"open_anime:{r['id']}")] for r in results]
    await message.answer(
        "🔎 Topilgan natijalar:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=kb)
    )
    await message.answer("Keraklisini tanlang 👇", reply_markup=main_menu(message.from_user.id))


async def send_anime_card(target, anime_id: int):
    anime = db.get_anime_by_id(anime_id)
    if not anime:
        return await target.answer("😔 Bunday kodli anime topilmadi.")
    episodes = db.get_episodes(anime_id)
    caption = (
        f"🎬 <b>{anime['nom']}</b>\n"
        f"🆔 Kodi: <code>{anime['id']}</code>\n"
        f"🌍 Davlat: {anime['davlat']}\n"
        f"🗣 Tili: {anime['tili']}\n"
        f"📅 Yili: {anime['yili']}\n"
        f"🎭 Janri: {anime['janri']}\n"
        f"📺 Qismlar: {len(episodes)} / {anime['qismi']}\n"
        f"🔎 Qidiruvlar: {anime['qidiruv']}\n\n"
        f"👍 {anime['like_count']}  |  👎 {anime['dislike_count']}"
    )
    kb = []
    row = []
    for ep in episodes:
        row.append(InlineKeyboardButton(text=f"{ep['qism']}-qism", callback_data=f"ep:{ep['data_id']}"))
        if len(row) == 4:
            kb.append(row)
            row = []
    if row:
        kb.append(row)

    kb.append([
        InlineKeyboardButton(text="👍 Layk", callback_data=f"react:like:{anime_id}"),
        InlineKeyboardButton(text="👎 Dizlayk", callback_data=f"react:dislike:{anime_id}")
    ])
    markup = InlineKeyboardMarkup(inline_keyboard=kb)
    try:
        await target.answer_photo(photo=anime["rams"], caption=caption, parse_mode="HTML", reply_markup=markup)
    except Exception:
        await target.answer(text=caption, parse_mode="HTML", reply_markup=markup)


@dp.callback_query(F.data.startswith("open_anime:"))
async def cb_open_anime(call: types.CallbackQuery):
    anime_id = int(call.data.split(":")[1])
    await send_anime_card(call.message, anime_id)
    await call.answer()


@dp.callback_query(F.data.startswith("ep:"))
async def cb_send_episode(call: types.CallbackQuery):
    data_id = int(call.data.split(":")[1])
    ep = db.get_episode_by_data_id(data_id)
    if not ep:
        return await call.answer("Video topilmadi!", show_alert=True)
    await call.message.answer_video(video=ep["file_id"], caption=f"🎬 {ep['qism']}-qism")
    await call.answer()


@dp.callback_query(F.data.startswith("react:"))
async def cb_reaction(call: types.CallbackQuery):
    _, r_type, anime_id = call.data.split(":")
    db.add_reaction(int(anime_id), r_type)
    await call.answer("Reaksiyangiz qabul qilindi! ✅")


# --- ADMIN PANEL ---
@dp.message(F.text == "🛡️ Admin panel")
async def open_admin(message: types.Message):
    if message.from_user.id not in ADMIN_IDS:
        return
    await message.answer("🛡️ <b>Admin panelga xush kelibsiz!</b>", parse_mode="HTML", reply_markup=admin_menu())


@dp.message(F.text == "📊 Statistika")
async def admin_stats(message: types.Message):
    if message.from_user.id not in ADMIN_IDS:
        return
    s = db.get_stats()
    await message.answer(
        f"📊 <b>Bot statistikasi</b>\n\n"
        f"👥 Jami obunachilar: <b>{s['total']}</b>\n"
        f"🆕 Bugun qo'shilganlar: <b>{s['today']}</b>\n"
        f"🎬 Animelar soni: <b>{s['animes']}</b>\n"
        f"🎞 Yuklangan qismlar: <b>{s['episodes']}</b>\n"
        f"📢 Ulangan kanallar: <b>{s['channels']}</b>",
        parse_mode="HTML"
    )


# 1) Anime qo'shish
@dp.message(F.text == "➕ Anime qo'shish")
async def start_add_anime(message: types.Message, state: FSMContext):
    if message.from_user.id not in ADMIN_IDS:
        return
    await state.set_state(BotStates.add_anime_nom)
    await message.answer("1/7.
    Anime nomini kiriting:", reply_markup=cancel_kb())

@dp.message(BotStates.add_anime_nom)
async def aa_nom(message: types.Message, state: FSMContext):
    await state.update_data(nom=message.text)
    await state.set_state(BotStates.add_anime_rasm)
    await message.answer("2/7. Anime poster (rasm) yuboring:")

@dp.message(BotStates.add_anime_rasm, F.photo)
async def aa_rasm(message: types.Message, state: FSMContext):
    await state.update_data(rams=message.photo[-1].file_id)
    await state.set_state(BotStates.add_anime_qismi)
    await message.answer("3/7. Umumiy qismlar sonini kiriting (masalan: 12):")

@dp.message(BotStates.add_anime_qismi)
async def aa_qismi(message: types.Message, state: FSMContext):
    await state.update_data(qismi=message.text)
    await state.set_state(BotStates.add_anime_davlat)
    await message.answer("4/7. Davlatini kiriting (masalan: Yaponiya):")

@dp.message(BotStates.add_anime_davlat)
async def aa_davlat(message: types.Message, state: FSMContext):
    await state.update_data(davlat=message.text)
    await state.set_state(BotStates.add_anime_tili)
    await message.answer("5/7. Tilini kiriting (masalan: O'zbekcha):")

@dp.message(BotStates.add_anime_tili)
async def aa_tili(message: types.Message, state: FSMContext):
    await state.update_data(tili=message.text)
    await state.set_state(BotStates.add_anime_yili)
    await message.answer("6/7. Chiqqan yilini kiriting (masalan: 2026):")

@dp.message(BotStates.add_anime_yili)
async def aa_yili(message: types.Message, state: FSMContext):
    await state.update_data(yili=message.text)
    await state.set_state(BotStates.add_anime_janri)
    await message.answer("7/7. Janrini kiriting (masalan: Jangari, Fantastika):")

@dp.message(BotStates.add_anime_janri)
async def aa_janri(message: types.Message, state: FSMContext):
    data = await state.get_data()
    anime_id = db.add_anime(
        data["nom"], data["rams"], data["qismi"],
        data["davlat"], data["tili"], data["yili"], message.text
    )
    await state.clear()
    await message.answer(
        f"✅ <b>Anime muvaffaqiyatli qo'shildi!</b>\n🆔 Kodi (artikul): <code>{anime_id}</code>",
        parse_mode="HTML",
        reply_markup=admin_menu()
    )


# 2) Qism (video) qo'shish
@dp.message(F.text == "🎬 Qism qo'shish")
async def start_add_ep(message: types.Message, state: FSMContext):
    if message.from_user.id not in ADMIN_IDS:
        return
    await state.set_state(BotStates.add_ep_id)
    await message.answer("Qism qo'shiladigan anime <b>kodini (ID)</b> yuboring:", parse_mode="HTML", reply_markup=cancel_kb())

@dp.message(BotStates.add_ep_id)
async def ae_id(message: types.Message, state: FSMContext):
    if not message.text.isdigit():
        return await message.answer("❗️ Iltimos, faqat raqam kiriting.")
    await state.update_data(anime_id=int(message.text))
    await state.set_state(BotStates.add_ep_qism)
    await message.answer("Qism raqamini kiriting (masalan: 1):")

@dp.message(BotStates.add_ep_qism)
async def ae_qism(message: types.Message, state: FSMContext):
    await state.update_data(qism=message.text)
    await state.set_state(BotStates.add_ep_video)
    await message.answer("Endi shu qismning <b>videosini</b> yuboring:", parse_mode="HTML")

@dp.message(BotStates.add_ep_video, F.video)
async def ae_video(message: types.Message, state: FSMContext):
    data = await state.get_data()
    db.add_episode(data["anime_id"], message.video.file_id, data["qism"])
    await state.clear()
    await message.answer(
        f"✅ Anime ID: <code>{data['anime_id']}</code> ga {data['qism']}-qism qo'shildi!",
        parse_mode="HTML",
        reply_markup=admin_menu()
    )
    # 3) Kanal qo'shish va o'chirish
@dp.message(F.text == "📢 Kanal qo'shish")
async def start_add_ch(message: types.Message, state: FSMContext):
    if message.from_user.id not in ADMIN_IDS:
        return
    await state.set_state(BotStates.add_channel_id)
    await message.answer("Kanal ID sini kiriting (masalan: <code>-1001234567890</code>):", parse_mode="HTML", reply_markup=cancel_kb())

@dp.message(BotStates.add_channel_id)
async def ac_id(message: types.Message, state: FSMContext):
    await state.update_data(ch_id=message.text.strip())
    await state.set_state(BotStates.add_channel_type)
    await message.answer("Kanal turini yozing: <code>public</code> (oddiy) yoki <code>request</code> (zayavkali):", parse_mode="HTML")

@dp.message(BotStates.add_channel_type)
async def ac_type(message: types.Message, state: FSMContext):
    await state.update_data(ch_type=message.text.strip().lower())
    await state.set_state(BotStates.add_channel_link)
    await message.answer("Kanal havolasini yuboring (https://t.me/...):")

@dp.message(BotStates.add_channel_link)
async def ac_link(message: types.Message, state: FSMContext):
    data = await state.get_data()
    db.add_channel(data["ch_id"], data["ch_type"], message.text.strip())
    await state.clear()
    await message.answer("✅ Kanal muvaffaqiyatli qo'shildi!", reply_markup=admin_menu())


@dp.message(F.text == "🗑 Kanallar ro'yxati")
async def list_channels(message: types.Message):
    if message.from_user.id not in ADMIN_IDS:
        return
    channels = db.get_channels()
    if not channels:
        return await message.answer("📭 Hozircha kanallar yo'q.")
    kb = [[InlineKeyboardButton(text=f"🗑 {ch['channelId']} ({ch['channelType']})", callback_data=f"del_ch:{ch['id']}")] for ch in channels]
    await message.answer("O'chirish uchun kanalni bosing:", reply_markup=InlineKeyboardMarkup(inline_keyboard=kb))


@dp.callback_query(F.data.startswith("del_ch:"))
async def cb_del_ch(call: types.CallbackQuery):
    if call.from_user.id not in ADMIN_IDS:
        return
    db.delete_channel(int(call.data.split(":")[1]))
    await call.answer("Kanal o'chirildi! 🗑", show_alert=True)
    await call.message.delete()


# 4) Rassilka (Ommaviy xabar)
@dp.message(F.text == "📨 Rassilka")
async def start_broadcast(message: types.Message, state: FSMContext):
    if message.from_user.id not in ADMIN_IDS:
        return
    await state.set_state(BotStates.broadcast)
    await message.answer("Barcha foydalanuvchilarga yuboriladigan xabarni (matn/rasm/video) yuboring:", reply_markup=cancel_kb())

@dp.message(BotStates.broadcast)
async def process_broadcast(message: types.Message, state: FSMContext):
    await state.clear()
    users = db.get_all_users()
    sent, failed = 0, 0
    status_msg = await message.answer(f"⏳ Yuborilmoqda... (0 / {len(users)})")
    for uid in users:
        try:
            await message.copy_to(chat_id=int(uid))
            sent += 1
        except (TelegramForbiddenError, TelegramBadRequest, Exception):
            failed += 1
        await asyncio.sleep(0.05)
    await status_msg.edit_text(f"✅ <b>Rassilka yakunlandi!</b>\n\n📬 Yuborildi: {sent}\n❌ Yetib bormadi: {failed}", parse_mode="HTML")
    await message.answer("Admin panel:", reply_markup=admin_menu())


# 5) Ban / Unban
@dp.message(F.text == "🚫 Ban / Unban")
async def start_ban(message: types.Message, state: FSMContext):
    if message.from_user.id not in ADMIN_IDS:
        return
    await state.set_state(BotStates.ban_user)
    await message.answer("Foydalanuvchi ID si va holatini yuboring.\nNamuna: <code>123456789 ban</code> yoki <code>123456789 unban</code>", parse_mode="HTML", reply_markup=cancel_kb())

@dp.message(BotStates.ban_user)
async def process_ban(message: types.Message, state: FSMContext):
    parts = message.text.split()
    await state.clear()
    if len(parts) != 2 or parts[1] not in ("ban", "unban"):
        return await message.answer("❗️ Noto'g'ri format! Namuna: <code>123456789 ban</code>", parse_mode="HTML", reply_markup=admin_menu())
    db.set_ban(parts[0], parts[1])
    await message.answer(f"✅ Foydalanuvchi <code>{parts[0]}</code> holati: <b>{parts[1]}</b>", parse_mode="HTML", reply_markup=admin_menu())


# --- KOD (ARTIKUL) BO'YICHA TO'G'RIDAN-TO'G'RI QIDIRUV ---
@dp.message(F.text.regexp(r"^\d+$"))
async def search_by_code(message: types.Message):
    if db.is_banned(message.from_user.id):
        return
    is_sub, markup = await check_subs(message.from_user.id)
    if not is_sub:
        return await message.answer("❗️ Avval kanallarga obuna bo'ling:", reply_markup=markup)
    await send_anime_card(message, int(message.text.strip()))


async def main():
    print("🚀 Anime bot ishga tushdi...")
    await dp.start_polling(bot)


if name == "main":
    asyncio.run(main())
