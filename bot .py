import asyncio
import logging
import os
import sqlite3
from aiogram import Bot, Dispatcher, F
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)

# ================= SOZLAMALAR (SERVERDAN OLINADI) =================
BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN kiritilmagan! Server Variables bo'limiga qo'shing.")

ADMIN_IDS = [
    int(x.strip())
    for x in os.getenv("ADMIN_IDS", "6505655178").split(",")
    if x.strip().isdigit()
]

# Majburiy obuna kanallari (bo'sh qoldirsangiz, obuna so'ramaydi)
CHANNELS = [
    # {"id": "@kanal_username", "url": "https://t.me/kanal_username", "name": "1-kanal"},
]

DB_NAME = os.getenv("DB_PATH", "kino_bot.db")
# ==================================================================

logging.basicConfig(level=logging.INFO)
bot = Bot(
    token=BOT_TOKEN,
    default=DefaultBotProperties(parse_mode=ParseMode.HTML),
)
dp = Dispatcher(storage=MemoryStorage())


def init_db():
    with sqlite3.connect(DB_NAME) as conn:
        cur = conn.cursor()
        cur.execute("CREATE TABLE IF NOT EXISTS users (user_id INTEGER PRIMARY KEY)")
        cur.execute("""
            CREATE TABLE IF NOT EXISTS movies (
                code TEXT PRIMARY KEY,
                file_id TEXT NOT NULL,
                caption TEXT DEFAULT ''
            )
        """)
        conn.commit()


def add_user(user_id: int):
    with sqlite3.connect(DB_NAME) as conn:
        conn.execute("INSERT OR IGNORE INTO users (user_id) VALUES (?)", (user_id,))
        conn.commit()


def get_all_users() -> list[int]:
    with sqlite3.connect(DB_NAME) as conn:
        return [r[0] for r in conn.execute("SELECT user_id FROM users").fetchall()]


def save_movie(code: str, file_id: str, caption: str):
    with sqlite3.connect(DB_NAME) as conn:
        conn.execute(
            "INSERT OR REPLACE INTO movies (code, file_id, caption) VALUES (?, ?, ?)",
            (code, file_id, caption),
        )
        conn.commit()


def get_movie(code: str):
    with sqlite3.connect(DB_NAME) as conn:
        return conn.execute(
            "SELECT file_id, caption FROM movies WHERE code = ?", (code,)
        ).fetchone()


def delete_movie(code: str) -> bool:
    with sqlite3.connect(DB_NAME) as conn:
        cur = conn.execute("DELETE FROM movies WHERE code = ?", (code,))
        conn.commit()
        return cur.rowcount > 0


def get_stats() -> tuple[int, int]:
    with sqlite3.connect(DB_NAME) as conn:
        users = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        movies = conn.execute("SELECT COUNT(*) FROM movies").fetchone()[0]
    return users, movies


class AdminStates(StatesGroup):
    waiting_for_video = State()
    waiting_for_code = State()
    waiting_for_caption = State()
    waiting_for_delete_code = State()
    waiting_for_broadcast = State()


async def check_subscription(user_id: int) -> bool:
    if not CHANNELS or user_id in ADMIN_IDS:
        return True
    for ch in CHANNELS:
        try:
            member = await bot.get_chat_member(chat_id=ch["id"], user_id=user_id)
            if member.status in ("left", "kicked"):
                return False
        except Exception as e:
            logging.warning(f"Kanal tekshirishda xatolik ({ch['id']}): {e}")
    return True


def subscription_keyboard() -> InlineKeyboardMarkup:
    buttons = [[InlineKeyboardButton(text=c["name"], url=c["url"])] for c in CHANNELS]
    buttons.append([InlineKeyboardButton(text="✅ Tekshirish", callback_data="check_sub")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def admin_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🎬 Kino qo'shish", callback_data="add_movie")],
            [InlineKeyboardButton(text="🗑 Kino o'chirish", callback_data="del_movie")],
            [InlineKeyboardButton(text="📊 Statistika", callback_data="stats")],
            [InlineKeyboardButton(text="📢 Xabar yuborish", callback_data="broadcast")],
        ]
    )


@dp.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    add_user(message.from_user.id)
    if not await check_subscription(message.from_user.id):
        await message.answer(
            "Botdan foydalanish uchun quyidagi kanallarga obuna bo'ling:",
            reply_markup=subscription_keyboard(),
        )
        return
    await message.answer(
        "Assalomu alaykum! 🎬\n\n"
        "Kino olish uchun uning <b>kodini</b> yuboring (masalan: <code>101</code>)."
    )


@dp.callback_query(F.data == "check_sub")
async def cb_check_sub(callback: CallbackQuery):
    if await check_subscription(callback.from_user.id):
        await callback.message.delete()
        await callback.message.answer(
            "✅ Obuna tasdiqlandi! Endi kino kodini yuborishingiz mumkin."
        )
    else:
        await callback.answer("Hali barcha kanallarga obuna bo'lmadingiz!", show_alert=True)
    await callback.answer()


@dp.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("Amal bekor qilindi.")


@dp.message(Command("admin"))
async def cmd_admin(message: Message, state: FSMContext):
    if message.from_user.id not in ADMIN_IDS:
        return
    await state.clear()
    await message.answer("🛠 <b>Admin panel</b>", reply_markup=admin_keyboard())


@dp.callback_query(F.data == "stats")
async def cb_stats(callback: CallbackQuery):
    if callback.from_user.id not in ADMIN_IDS:
        return
    users, movies = get_stats()
    await callback.message.answer(
        f"📊 <b>Statistika:</b>\n\n👥 Foydalanuvchilar: <b>{users}</b> ta\n🎬 Kinolar: <b>{movies}</b> ta"
    )
    await callback.answer()


@dp.callback_query(F.data == "add_movie")
async def cb_add_movie(callback: CallbackQuery, state: FSMContext):
    if callback.from_user.id not in ADMIN_IDS:
        return
    await state.set_state(AdminStates.waiting_for_video)
    await callback.message.answer("Kino videosini yuboring (bekor qilish /cancel):")
    await callback.answer()


@dp.message(AdminStates.waiting_for_video, F.video)
async def process_video(message: Message, state: FSMContext):
    await state.update_data(file_id=message.video.file_id)
    await state.set_state(AdminStates.waiting_for_code)
    await message.answer("Kino uchun kod yuboring (masalan: <code>101</code>):")


@dp.message(AdminStates.waiting_for_video)
async def process_video_invalid(message: Message):
    await message.answer("Iltimos, oddiy video fayl yuboring (yoki /cancel).")


@dp.message(AdminStates.waiting_for_code, F.text)
async def process_code(message: Message, state: FSMContext):
    code = message.text.strip()
    if not code.isdigit():
        await message.answer("Kod faqat raqamlardan iborat bo'lsin!")
        return
    await state.update_data(code=code)
    await state.set_state(AdminStates.waiting_for_caption)
    await message.answer("Kino nomi va tavsifini yuboring (bo'sh qoldirish /skip):")


@dp.message(AdminStates.waiting_for_caption, F.text)
async def process_caption(message: Message, state: FSMContext):
    data = await state.get_data()
    caption = "" if message.text.strip() == "/skip" else message.text.strip()
    save_movie(data["code"], data["file_id"], caption)
    await state.clear()
    await message.answer(
        f"✅ Kino saqlandi!\nKod: <code>{data['code']}</code>",
        reply_markup=admin_keyboard(),
    )


@dp.callback_query(F.data == "del_movie")
async def cb_del_movie(callback: CallbackQuery, state: FSMContext):
    if callback.from_user.id not in ADMIN_IDS:
        return
    await state.set_state(AdminStates.waiting_for_delete_code)
    await callback.message.answer("O'chirmoqchi bo'lgan kino kodini yuboring:")
    await callback.answer()


@dp.message(AdminStates.waiting_for_delete_code, F.text)
async def process_del_code(message: Message, state: FSMContext):
    code = message.text.strip()
    if delete_movie(code):
        await message.answer(f"🗑 <code>{code}</code> kodli kino o'chirildi.")
    else:
        await message.answer(f"❌ <code>{code}</code> kodli kino topilmadi.")
    await state.clear()


@dp.callback_query(F.data == "broadcast")
async def cb_broadcast(callback: CallbackQuery, state: FSMContext):
    if callback.from_user.id not in ADMIN_IDS:
        return
    await state.set_state(AdminStates.waiting_for_broadcast)
    await callback.message.answer("Barcha foydalanuvchilarga yuboriladigan xabarni yozing (/cancel):")
    await callback.answer()


@dp.message(AdminStates.waiting_for_broadcast)
async def process_broadcast(message: Message, state: FSMContext):
    await state.clear()
    users = get_all_users()
    sent, failed = 0, 0
    for uid in users:
        try:
            await message.copy_to(chat_id=uid)
            sent += 1
        except Exception:
            failed += 1
        await asyncio.sleep(0.05)
    await message.answer(f"📢 Yuborildi: {sent} ta\n❌ Yetib bormadi: {failed} ta")


@dp.message(F.text)
async def send_movie_by_code(message: Message):
    add_user(message.from_user.id)
    if not await check_subscription(message.from_user.id):
        await message.answer(
            "Botdan foydalanish uchun quyidagi kanallarga obuna bo'ling:",
            reply_markup=subscription_keyboard(),
        )
        return
    code = message.text.strip()
    if not code.isdigit():
        await message.answer("Kino kodini raqam ko'rinishida yuboring (masalan: <code>101</code>).")
        return
    movie = get_movie(code)
    if not movie:
        await message.answer(f"❌ <code>{code}</code> kodli kino topilmadi.")
        return
    file_id, caption = movie
    text = f"{caption}\n\n🔑 Kod: <code>{code}</code>" if caption else f"🔑 Kod: <code>{code}</code>"
    await message.answer_video(video=file_id, caption=text)


async def main():
    init_db()
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
