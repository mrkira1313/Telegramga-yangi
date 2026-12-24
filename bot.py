import asyncio
import json
import os
import logging
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import CommandStart, Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

# Loglarni yoqish (Railway'da xatoliklarni ko'rish uchun)
logging.basicConfig(level=logging.INFO)

# Railway'dagi Variables bo'limidan olinadi
BOT_TOKEN = os.getenv("BOT_TOKEN")
# O'zingizning Telegram ID raqamingizni shu yerga yozing (admin bo'lish uchun)
ADMIN_ID = int(os.getenv("ADMIN_ID", "123456789")) 

DB_FILE = "movies.json"

# Ma'lumotlar bazasini yuklash/saqlash funksiyalari
def load_movies():
    if not os.path.exists(DB_FILE):
        return {}
    with open(DB_FILE, "r", encoding="utf-8") as f:
        try:
            return json.load(f)
        except json.JSONDecodeError:
            return {}

def save_movies(movies):
    with open(DB_FILE, "w", encoding="utf-8") as f:
        json.dump(movies, f, ensure_ascii=False, indent=4)

# Bot va Dispatcher
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

# Kino/Anime qo'shish uchun holatlar (FSM)
class AddMovie(StatesGroup):
    code = State()
    title = State()
    genre = State()
    file_id = State()

# Start buyrug'i
@dp.message(CommandStart())
async def cmd_start(message: types.Message):
    movies = load_movies()
    text = (
        f"👋 Assalomu alaykum, <b>{message.from_user.first_name}</b>!\n\n"
        f"🎬 Anime va kinolar botiga xush kelibsiz.\n"
        f"Bazada hozirda <b>{len(movies)}</b> ta kino/anime bor.\n\n"
        f"🔎 Ko'rish uchun kino/anime <b>kodini</b> yuboring.\n"
        f"📋 Barcha ro'yxat: /list"
    )
    if message.from_user.id == ADMIN_ID:
        text += "\n\n👑 <b>Admin buyruqlari:</b>\n➕ Kino qo'shish: /add\n❌ O'chirish: /del <kod>"
    await message.answer(text, parse_mode="HTML")

# Barcha kinolar ro'yxati
@dp.message(Command("list"))
async def cmd_list(message: types.Message):
    movies = load_movies()
    if not movies:
        await message.answer("Hozircha bazada kinolar yo'q.")
        return
    
    text = "🎬 <b>Mavjud kinolar va animelar:</b>\n\n"
    for code, info in movies.items():
        text += f"🔹 Kod: <code>{code}</code> — {info['title']} ({info['genre']})\n"
    await message.answer(text, parse_mode="HTML")

# Admin: Kino qo'shishni boshlash
@dp.message(Command("add"))
async def cmd_add(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID:
        return
    await message.answer("1️⃣ Kino/Anime uchun <b>kod</b> kiriting (masalan: <code>101</code>):", parse_mode="HTML")
    await state.set_state(AddMovie.code)

@dp.message(AddMovie.code)
async def process_code(message: types.Message, state: FSMContext):
    await state.update_data(code=message.text.strip())
    await message.answer("2️⃣ Kino/Anime <b>nomini</b> kiriting:")
    await state.set_state(AddMovie.title)

@dp.message(AddMovie.title)
async def process_title(message: types.Message, state: FSMContext):
    await state.update_data(title=message.text.strip())
    await message.answer("3️⃣ <b>Janrini</b> kiriting (masalan: Jangari, Anime, Drama):")
    await state.set_state(AddMovie.genre)

@dp.message(AddMovie.genre)
async def process_genre(message: types.Message, state: FSMContext):
    await state.update_data(genre=message.text.strip())
    await message.answer("4️⃣ Endi <b>video faylni</b> shu yerga yuboring:")
    await state.set_state(AddMovie.file_id)

@dp.message(AddMovie.file_id, F.video)
async def process_video(message: types.Message, state: FSMContext):
    data = await state.get_data()
    movies = load_movies()
    
    movies[data['code']] = {
        "title": data['title'],
        "genre": data['genre'],
        "file_id": message.video.file_id
    }
    save_movies(movies)
    
    await message.answer(
        f"✅ Muvaffaqiyatli qo'shildi!\n\n"
        f"🔑 Kod: <code>{data['code']}</code>\n"
        f"🎬 Nomi: {data['title']}\n"
        f"🎭 Janr: {data['genre']}",
        parse_mode="HTML"
    )
    await state.clear()

# Admin: Kino o'chirish
@dp.message(Command("del"))
async def cmd_del(message: types.Message):
    if message.from_user.id != ADMIN_ID:
        return
    args = message.text.split()
    if len(args) < 2:
        await message.answer("Ishlatish: <code>/del 101</code>", parse_mode="HTML")
        return
    
    code = args[1]
    movies = load_movies()
    if code in movies:
        del movies[code]
        save_movies(movies)
        await message.answer(f"🗑 <code>{code}</code> kodi o'chirildi.", parse_mode="HTML")
    else:
        await message.answer("Bunday kod topilmadi.")

# Kod bo'yicha kino qidirish
@dp.message(F.text)
async def search_movie(message: types.Message):
    code = message.text.strip()
    movies = load_movies()
    
    if code in movies:
        movie = movies[code]
        caption = (
            f"🎬 <b>Nomi:</b> {movie['title']}\n"
            f"🎭 <b>Janr:</b> {movie['genre']}\n"
            f"🔑 <b>Kod:</b> <code>{code}</code>"
        )
        await message.answer_video(video=movie['file_id'], caption=caption, parse_mode="HTML")
    else:
        await message.answer("😔 Kechirasiz, bunday koddagi kino/anime topilmadi.\nRo'yxatni ko'rish: /list")

async def main():
    if not BOT_TOKEN:
        logging.error("BOT_TOKEN topilmadi! Railway Variables bo'limiga qo'shing.")
        return
    logging.info("Bot ishga tushdi...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
