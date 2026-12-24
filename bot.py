import asyncio
import logging
import os
from aiogram import Bot, Dispatcher, F
from aiogram.types import (
    Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton,
    ChatJoinRequest, FSInputFile, ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove
)
from aiogram.filters import CommandStart, Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.enums import ParseMode
from aiogram.client.default import DefaultBotProperties

import config
import database as db

logging.basicConfig(level=logging.INFO)
bot = Bot(token=config.BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
dp = Dispatcher(storage=MemoryStorage())


# ================= STATES (FSM) =================
class AddMovie(StatesGroup):
    video = State()
    title = State()
    code = State()
    genre = State()
    year = State()
    rating = State()
    description = State()
    cover = State()

class AddSeries(StatesGroup):
    title = State()
    code = State()
    genre = State()
    year = State()
    rating = State()
    description = State()
    cover = State()

class AddEpisode(StatesGroup):
    code = State()
    ep_num = State()
    title = State()
    video = State()

class AddChannel(StatesGroup):
    chat_id = State()
    title = State()
    invite_link = State()
    is_request = State()

class AddAdminState(StatesGroup):
    user_id = State()
    name = State()

class AdBuilder(StatesGroup):
    post = State()
    menu = State()
    btn_text = State()
    btn_url = State()

class DeleteContent(StatesGroup):
    code = State()

class UserStates(StatesGroup):
    waiting_receipt = State()
    waiting_request = State()


# ================= YORDAMCHI FUNKSIYALAR =================
async def check_sub(user_id: int) -> tuple[bool, list]:
    if await db.is_admin(user_id, config.OWNER_ID) or await db.is_vip(user_id):
        return True, []
    channels = await db.get_channels()
    not_subbed = []
    for ch in channels:
        ch_id, chat_id, title, invite_link, is_request = ch
        if is_request:
            if not await db.has_join_request(user_id, chat_id):
                not_subbed.append(ch)
        else:
            try:
                member = await bot.get_chat_member(chat_id=chat_id, user_id=user_id)
                if member.status in ("left", "kicked"):
                    not_subbed.append(ch)
            except Exception:
                pass
    return len(not_subbed) == 0, not_subbed


def sub_keyboard(not_subbed: list) -> InlineKeyboardMarkup:
    rows = []
    for ch in not_subbed:
        _, _, title, invite_link, is_request = ch
        label = f"➕ {title}" + (" (Zayavka)" if is_request else "")
        rows.append([InlineKeyboardButton(text=label, url=invite_link)])
    rows.append([InlineKeyboardButton(text="✅ Obunani tekshirish", callback_data="check_sub")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def main_menu_kb(is_adm: bool = False) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text="🔥 Trend kinolar", callback_data="top_movies"),
         InlineKeyboardButton(text="📺 Seriallar", callback_data="list_series")],
        [InlineKeyboardButton(text="❤️ Saqlanganlar", callback_data="my_favs"),
         InlineKeyboardButton(text="💎 VIP / Reklamasiz", callback_data="vip_info")],
        [InlineKeyboardButton(text="➕ Kino buyurtma", callback_data="order_movie"),
         InlineKeyboardButton(text="👤 Profil / Referal", callback_data="my_profile")],
    ]
    if is_adm:
        rows.append([InlineKeyboardButton(text="🛠 Admin panel", callback_data="admin_panel")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def admin_panel_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🎬 Yangi kino", callback_data="adm_add_movie"),
         InlineKeyboardButton(text="📺 Yangi serial", callback_data="adm_add_series")],
        [InlineKeyboardButton(text="➕ Qism qo'shish", callback_data="adm_add_ep"),
         InlineKeyboardButton(text="🗑 Kino/Serial o'chirish", callback_data="adm_del_content")],
        [InlineKeyboardButton(text="📢 Yangi kanal", callback_data="adm_add_channel"),
         InlineKeyboardButton(text="📋 Kanallar", callback_data="adm_channels")],
        [InlineKeyboardButton(text="📣 Reklama", callback_data="adm_ad"),
         InlineKeyboardButton(text="📊 Statistika", callback_data="adm_stats")],
        [InlineKeyboardButton(text="👑 Adminlar", callback_data="adm_admins"),
         InlineKeyboardButton(text="💾 Backup olish", callback_data="adm_backup")],
        [InlineKeyboardButton(text="🏠 Bosh menyu", callback_data="back_home")],
    ])


def cancel_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(keyboard=[[KeyboardButton(text="❌ Bekor qilish")]], resize_keyboard=True)


# ================= ZAYAVKANI SAQLASH =================
@dp.chat_join_request()
async def on_join_request(update: ChatJoinRequest):
    await db.save_join_request(update.from_user.id, str(update.chat.id))


# ================= BEKOR QILISH =================
@dp.message(F.text == "❌ Bekor qilish")
async def cancel_action(msg: Message, state: FSMContext):
    await state.clear()
    is_adm = await db.is_admin(msg.from_user.id, config.OWNER_ID)
    await msg.answer("❌ Bekor qilindi.", reply_markup=ReplyKeyboardRemove())
    if is_adm:
        await msg.answer("🛠 <b>Admin panel</b>", reply_markup=admin_panel_kb())
    else:
        await msg.answer("Kino kodi yoki nomini yuboring:", reply_markup=main_menu_kb(False))


# ================= /START VA ASOSIY MENYU =================
@dp.message(CommandStart())
async def cmd_start(msg: Message, state: FSMContext):
    await state.clear()
    args = msg.text.split()
    ref_id = None
    start_code = None

    if len(args) > 1:
        param = args[1]
        if param.startswith("ref_") and param[4:].isdigit():
            ref_id = int(param[4:])
        elif param.isdigit():
            start_code = int(param)

    await db.add_user(msg.from_user.id, msg.from_user.full_name, msg.from_user.username or "", ref_id)

    ok, not_subbed = await check_sub(msg.from_user.id)
    if not ok:
        await msg.answer(
            "❗ <b>Botdan foydalanish uchun quyidagi kanallarga obuna bo‘ling:</b>",
            reply_markup=sub_keyboard(not_subbed)
        )
        return

    if start_code:
        await send_content_card(msg.from_user.id, start_code)
        return

    is_adm = await db.is_admin(msg.from_user.id, config.OWNER_ID)
    await msg.answer(
        f"👋 Assalomu alaykum, <b>{msg.from_user.full_name}</b>!\n\n"
        "🎬 Kino yoki serial <b>kodi</b> yoxud <b>nomini</b> yuboring:",
        reply_markup=main_menu_kb(is_adm)
    )


@dp.callback_query(F.data == "check_sub")
async def cb_check_sub(call: CallbackQuery):
    ok, not_subbed = await check_sub(call.from_user.id)
    if not ok:
        await call.answer("❌ Hali barcha kanallarga obuna bo‘lmadingiz!", show_alert=True)
        return
    await call.message.delete()
    is_adm = await db.is_admin(call.from_user.id, config.OWNER_ID)
    await call.message.answer(
        "✅ Rahmat! Endi kino kodi yoki nomini yuborishingiz mumkin:",
        reply_markup=main_menu_kb(is_adm)
    )


@dp.callback_query(F.data == "back_home")
async def cb_back_home(call: CallbackQuery):
    is_adm = await db.is_admin(call.from_user.id, config.OWNER_ID)
    await call.message.edit_text(
        "🎬 Kino yoki serial <b>kodi</b> yoxud <b>nomini</b> yuboring:",
        reply_markup=main_menu_kb(is_adm)
    )


# ================= KONTENT KO'RSATISH (KINO VA SERIAL) =================
async def send_content_card(chat_id: int, code: int):
    item = await db.get_content(code)
    if not item:
        await bot.send_message(chat_id, f"😕 <b>{code}</b> kodli kino yoki serial topilmadi.")
        return

    c_code, c_type, title, desc, genre, year, rating, cover_id, file_id, views, likes, dislikes = item
    await db.increment_view(c_code)

    me = await bot.get_me()
    share_link = f"https://t.me/{me.username}?start={c_code}"
    caption = (
        f"🎬 <b>{title}</b>\n"
        f"🆔 Kod: <code>{c_code}</code>\n"
        f"🎭 Janr: {genre}\n"
        f"📅 Yil: {year} | ⭐ Reyting: {rating}\n"
        f"👁 Ko‘rishlar: {views + 1}\n\n"
        f"📝 {desc}"
    )

    if c_type == "movie":
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text=f"👍 {likes}", callback_data=f"like:{c_code}"),
             InlineKeyboardButton(text=f"👎 {dislikes}", callback_data=f"dislike:{c_code}"),
             InlineKeyboardButton(text="❤️ Saqlash", callback_data=f"fav:{c_code}")],
            [InlineKeyboardButton(text="📤 Ulashish", url=f"https://t.me/share/url?url={share_link}&text={title}")]
        ])
        if file_id:
            await bot.send_video(chat_id, file_id, caption=caption, reply_markup=kb)
        elif cover_id:
            await bot.send_photo(chat_id, cover_id, caption=caption, reply_markup=kb)
        else:
            await bot.send_message(chat_id, caption, reply_markup=kb)
    else:
        eps = await db.get_episodes(c_code)
        rows = []
        row = []
        for ep_num, _, _ in eps:
            row.append(InlineKeyboardButton(text=str(ep_num), callback_data=f"ep:{c_code}:{ep_num}"))
            if len(row) == 5:
                rows.append(row)
                row = []
        if row:
            rows.append(row)
        rows.append([
            InlineKeyboardButton(text="🔔 Yangi qism xabari", callback_data=f"sub_ep:{c_code}"),
            InlineKeyboardButton(text="❤️ Saqlash", callback_data=f"fav:{c_code}")
        ])
        rows.append([InlineKeyboardButton(text="📤 Ulashish", url=f"https://t.me/share/url?url={share_link}&text={title}")])
        kb = InlineKeyboardMarkup(inline_keyboard=rows)
        if cover_id:
            await bot.send_photo(chat_id, cover_id, caption=caption + "\n\n📺 <b>Qismni tanlang:</b>", reply_markup=kb)
        else:
            await bot.send_message(chat_id, caption + "\n\n📺 <b>Qismni tanlang:</b>", reply_markup=kb)


@dp.callback_query(F.data.startswith("ep:"))
async def cb_send_episode(call: CallbackQuery):
    _, code_s, ep_s = call.data.split(":")
    code, ep_num = int(code_s), int(ep_s)
    ep = await db.get_episode(code, ep_num)
    if not ep:
        await call.answer("Bu qism topilmadi.", show_alert=True)
        return
    num, ep_title, file_id = ep
    eps = await db.get_episodes(code)
    ep_nums = [e[0] for e in eps]

    nav = []
    if ep_num in ep_nums:
        idx = ep_nums.index(ep_num)
        if idx > 0:
            nav.append(InlineKeyboardButton(text="⬅️ Oldingi qism", callback_data=f"ep:{code}:{ep_nums[idx - 1]}"))
        if idx < len(ep_nums) - 1:
            nav.append(InlineKeyboardButton(text="Keyingi qism ➡️", callback_data=f"ep:{code}:{ep_nums[idx + 1]}"))
    kb = InlineKeyboardMarkup(inline_keyboard=[nav] if nav else [])
    await call.message.answer_video(file_id, caption=f"📺 <b>{num}-qism</b> — {ep_title}\n🆔 Kod: <code>{code}</code>", reply_markup=kb)
    await call.answer()


@dp.callback_query(F.data.startswith("like:"))
async def cb_like(call: CallbackQuery):
    code = int(call.data.split(":")[1])
    await db.vote_content(code, True)
    await call.answer("👍 Yoqdi deb belgilandi!")


@dp.callback_query(F.data.startswith("dislike:"))
async def cb_dislike(call: CallbackQuery):
    code = int(call.data.split(":")[1])
    await db.vote_content(code, False)
    await call.answer("👎 Bahoyingiz qabul qilindi.")


@dp.callback_query(F.data.startswith("fav:"))
async def cb_fav(call: CallbackQuery):
    code = int(call.data.split(":")[1])
    added = await db.toggle_favorite(call.from_user.id, code)
    await call.answer("❤️ Saqlanganlarga qo‘shildi!" if added else "💔 Saqlanganlardan o‘chirildi.")


@dp.callback_query(F.data.startswith("sub_ep:"))
async def cb_sub_ep(call: CallbackQuery):
    code = int(call.data.split(":")[1])
    await db.add_series_sub(call.from_user.id, code)
    await call.answer("🔔 Yangi qism chiqsa, sizga xabar beramiz!", show_alert=True)


# ================= FOYDALANUVCHI BO'LIMLARI =================
@dp.callback_query(F.data == "my_favs")
async def cb_my_favs(call: CallbackQuery):
    favs = await db.get_favorites(call.from_user.id)
    if not favs:
        await call.answer("Saqlanganlar bo‘sh.", show_alert=True)
        return
    rows = [[InlineKeyboardButton(text=f"{'🎬' if t=='movie' else '📺'} {title} ({c})", callback_data=f"open:{c}")] for c, t, title in favs]
    rows.append([InlineKeyboardButton(text="⬅️ Orqaga", callback_data="back_home")])
    await call.message.edit_text("❤️ <b>Saqlanganlaringiz:</b>", reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))


@dp.callback_query(F.data.startswith("open:"))
async def cb_open_code(call: CallbackQuery):
    code = int(call.data.split(":")[1])
    await send_content_card(call.from_user.id, code)
    await call.answer()


@dp.callback_query(F.data == "vip_info")
async def cb_vip_info(call: CallbackQuery, state: FSMContext):
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🧾 Chek yuborish", callback_data="send_receipt")],
        [InlineKeyboardButton(text="⬅️ Orqaga", callback_data="back_home")]
    ])
    await call.message.edit_text(
        f"💎 <b>VIP Obuna imkoniyatlari:</b>\n"
        f"• Majburiy obunasiz foydalanish\n"
        f"• Reklamasiz bot\n\n"
        f"💰 Narxi: <b>{config.VIP_PRICE_TEXT}</b>\n"
        f"💳 Karta: <code>{config.PAYMENT_CARD}</code>\n"
        f"👤 Egasi: <b>{config.PAYMENT_OWNER}</b>\n\n"
        f"To‘lov qilgach, pastdagi tugma orqali chek (skrinshot) yuboring.",
        reply_markup=kb
    )


@dp.callback_query(F.data == "send_receipt")
async def cb_send_receipt(call: CallbackQuery, state: FSMContext):
    await state.set_state(UserStates.waiting_receipt)
    await call.message.answer("📸 To‘lov chekini (rasm yoki skrinshot) yuboring:", reply_markup=cancel_kb())
    await call.answer()


@dp.message(UserStates.waiting_receipt, F.photo)
async def handle_receipt(msg: Message, state: FSMContext):
    await state.clear()
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Tasdiqlash (VIP)", callback_data=f"vip_ok:{msg.from_user.id}"),
         InlineKeyboardButton(text="❌ Rad etish", callback_data=f"vip_no:{msg.from_user.id}")]
    ])
    await bot.send_photo(
        config.OWNER_ID,
        msg.photo[-1].file_id,
        caption=f"💳 <b>Yangi VIP to‘lov cheki!</b>\n👤 {msg.from_user.full_name} (<code>{msg.from_user.id}</code>)",
        reply_markup=kb
    )
    await msg.answer("✅ Chekingiz adminga yuborildi. Tasdiqlangach VIP faollashadi!", reply_markup=ReplyKeyboardRemove())


@dp.callback_query(F.data.startswith("vip_ok:"))
async def cb_vip_ok(call: CallbackQuery):
    uid = int(call.data.split(":")[1])
    until = await db.grant_vip(uid, config.VIP_DAYS)
    await call.message.edit_caption(caption=call.message.caption + f"\n\n✅ <b>TASDIQLANDI</b> ({until[:10]} gacha)")
    try:
        await bot.send_message(uid, f"🎉 Tabriklaymiz! Sizga <b>{config.VIP_DAYS} kunlik VIP</b> obuna berildi!")
    except Exception:
        pass
    await call.answer("VIP berildi!")


@dp.callback_query(F.data.startswith("vip_no:"))
async def cb_vip_no(call: CallbackQuery):
    uid = int(call.data.split(":")[1])
    await call.message.edit_caption(caption=call.message.caption + "\n\n❌ <b>RAD ETILDI</b>")
    try:
        await bot.send_message(uid, "❌ To‘lov chekingiz rad etildi. Iltimos, adminga murojaat qiling.")
    except Exception:
        pass
    await call.answer("Rad etildi.")


@dp.callback_query(F.data == "order_movie")
async def cb_order_movie(call: CallbackQuery, state: FSMContext):
    await state.set_state(UserStates.waiting_request)
    await call.message.answer("📝 Qaysi kino yoki serialni qo‘shishimizni xohlaysiz? Nomini yozing:", reply_markup=cancel_kb())
    await call.answer()


@dp.message(UserStates.waiting_request, F.text)
async def handle_order(msg: Message, state: FSMContext):
    await db.add_request(msg.from_user.id, msg.text)
    await state.clear()
    await bot.send_message(config.OWNER_ID, f"📩 <b>Yangi kino buyurtma!</b>\n👤 {msg.from_user.full_name}\n🎬 {msg.text}")
    await msg.answer("✅ Buyurtmangiz adminga yuborildi!", reply_markup=ReplyKeyboardRemove())


@dp.callback_query(F.data == "my_profile")
async def cb_profile(call: CallbackQuery):
    me = await bot.get_me()
    ref_link = f"https://t.me/{me.username}?start=ref_{call.from_user.id}"
    vip = "Faol ✅" if await db.is_vip(call.from_user.id) else "Yo‘q ❌"
    await call.message.edit_text(
        f"👤 <b>Profilingiz</b>\n"
        f"🆔 ID: <code>{call.from_user.id}</code>\n"
        f"💎 VIP holati: <b>{vip}</b>\n\n"
        f"🔗 <b>Referal havolangiz:</b>\n<code>{ref_link}</code>",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="⬅️ Orqaga", callback_data="back_home")]])
    )


# ================= ADMIN PANEL =================
@dp.message(Command("admin"))
@dp.callback_query(F.data == "admin_panel")
async def open_admin_panel(event: Message | CallbackQuery):
    uid = event.from_user.id
    if not await db.is_admin(uid, config.OWNER_ID):
        return
    if isinstance(event, Message):
        await event.answer("🛠 <b>Admin panel</b>\nBo‘limni tanlang:", reply_markup=admin_panel_kb())
    else:
        await event.message.edit_text("🛠 <b>Admin panel</b>\nBo‘limni tanlang:", reply_markup=admin_panel_kb())


# --- 1. YANGI KINO QO'SHISH ---
@dp.callback_query(F.data == "adm_add_movie")
async def adm_add_movie_start(call: CallbackQuery, state: FSMContext):
    await state.set_state(AddMovie.video)
    await call.message.answer("🎬 Kino videosini yuboring:", reply_markup=cancel_kb())
    await call.answer()


@dp.message(AddMovie.video, F.video)
async def adm_movie_video(msg: Message, state: FSMContext):
    caption_title = (msg.caption or "").split("\n")[0][:100]
    await state.update_data(file_id=msg.video.file_id, cap_title=caption_title)
    kb = []
    if caption_title:
        kb.append([InlineKeyboardButton(text="📝 Izohni olish", callback_data="use_cap_title")])
    kb.append([InlineKeyboardButton(text="⏭ Nomsiz davom etish", callback_data="no_title")])
    await state.set_state(AddMovie.title)
    await msg.answer("✅ Video qabul qilindi!\n🎬 Kino nomini yozing:", reply_markup=InlineKeyboardMarkup(inline_keyboard=kb))


@dp.callback_query(AddMovie.title, F.data.in_(["use_cap_title", "no_title"]))
async def adm_movie_title_cb(call: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    title = data.get("cap_title", "Nomsiz") if call.data == "use_cap_title" else "Nomsiz"
    await state.update_data(title=title)
    next_code = await db.get_next_code()
    await state.set_state(AddMovie.code)
    await call.message.answer(
        "🔢 Kino uchun kod yozing (musbat son):",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=f"✨ Avtomatik: {next_code}", callback_data=f"auto_code:{next_code}")]])
    )
    await call.answer()


@dp.message(AddMovie.title, F.text)
async def adm_movie_title_txt(msg: Message, state: FSMContext):
    await state.update_data(title=msg.text)
    next_code = await db.get_next_code()
    await state.set_state(AddMovie.code)
    await msg.answer(
        "🔢 Kino uchun kod yozing (musbat son):",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=f"✨ Avtomatik: {next_code}", callback_data=f"auto_code:{next_code}")]])
    )


@dp.callback_query(AddMovie.code, F.data.startswith("auto_code:"))
async def adm_movie_code_cb(call: CallbackQuery, state: FSMContext):
    code = int(call.data.split(":")[1])
    await state.update_data(code=code)
    await state.set_state(AddMovie.genre)
    await call.message.answer("🎭 Janrini yozing (masalan: Jangari, Komediya):")
    await call.answer()


@dp.message(AddMovie.code, F.text)
async def adm_movie_code_txt(msg: Message, state: FSMContext):
    if not msg.text.isdigit():
        await msg.answer("Faqat son kiriting!")
        return
    await state.update_data(code=int(msg.text))
    await state.set_state(AddMovie.genre)
    await msg.answer("🎭 Janrini yozing (masalan: Jangari, Komediya):")


@dp.message(AddMovie.genre, F.text)
async def adm_movie_genre(msg: Message, state: FSMContext):
    await state.update_data(genre=msg.text)
    await state.set_state(AddMovie.year)
    await msg.answer("📅 Chiqqan yilini yozing (masalan: 2024):")


@dp.message(AddMovie.year, F.text)
async def adm_movie_year(msg: Message, state: FSMContext):
    await state.update_data(year=msg.text)
    await state.set_state(AddMovie.rating)
    await msg.answer("⭐ Reytingini yozing (masalan: 8.5/10):")


@dp.message(AddMovie.rating, F.text)
async def adm_movie_rating(msg: Message, state: FSMContext):
    await state.update_data(rating=msg.text)
    await state.set_state(AddMovie.description)
    await msg.answer("📝 Qisqa tavsif yozing:")


@dp.message(AddMovie.description, F.text)
async def adm_movie_desc(msg: Message, state: FSMContext):
    await state.update_data(description=msg.text)
    await state.set_state(AddMovie.cover)
    await msg.answer(
        "🖼 Kino uchun cover (muqova) rasm yuboring:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="⏭ Coversiz", callback_data="no_cover")]])
    )


@dp.callback_query(AddMovie.cover, F.data == "no_cover")
async def adm_movie_no_cover(call: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    await db.add_content(data["code"], "movie", data["title"], data["description"], data["genre"], data["year"], data["rating"], None, data["file_id"])
    await state.clear()
    await call.message.answer(f"✅ <b>{data['title']}</b> (Kod: <code>{data['code']}</code>) saqlandi!", reply_markup=ReplyKeyboardRemove())
    await call.message.answer("🛠 <b>Admin panel</b>", reply_markup=admin_panel_kb())
    await call.answer()


@dp.message(AddMovie.cover, F.photo)
async def adm_movie_cover(msg: Message, state: FSMContext):
    data = await state.get_data()
    await db.add_content(data["code"], "movie", data["title"], data["description"], data["genre"], data["year"], data["rating"], msg.photo[-1].file_id, data["file_id"])
    await state.clear()
    await msg.answer(f"✅ <b>{data['title']}</b> (Kod: <code>{data['code']}</code>) muqovasi bilan saqlandi!", reply_markup=ReplyKeyboardRemove())
    await msg.answer("🛠 <b>Admin panel</b>", reply_markup=admin_panel_kb())


# --- 2. YANGI SERIAL VA QISM QO'SHISH ---
@dp.callback_query(F.data == "adm_add_series")
async def adm_series_start(call: CallbackQuery, state: FSMContext):
    await state.set_state(AddSeries.title)
    await call.message.answer("📺 Serial nomini yozing:", reply_markup=cancel_kb())
    await call.answer()


@dp.message(AddSeries.title, F.text)
async def adm_series_title(msg: Message, state: FSMContext):
    await state.update_data(title=msg.text)
    next_code = await db.get_next_code()
    await state.set_state(AddSeries.code)
    await msg.answer(f"🔢 Serial kodini yozing (tavsiya: <code>{next_code}</code>):")


@dp.message(AddSeries.code, F.text)
async def adm_series_code(msg: Message, state: FSMContext):
    if not msg.text.isdigit():
        return
    await state.update_data(code=int(msg.text))
    await state.set_state(AddSeries.genre)
    await msg.answer("🎭 Janrini yozing:")


@dp.message(AddSeries.genre, F.text)
async def adm_series_genre(msg: Message, state: FSMContext):
    await state.update_data(genre=msg.text)
    await state.set_state(AddSeries.year)
    await msg.answer("📅 Yilini yozing:")


@dp.message(AddSeries.year, F.text)
async def adm_series_year(msg: Message, state: FSMContext):
    await state.update_data(year=msg.text)
    await state.set_state(AddSeries.rating)
    await msg.answer("⭐ Reytingini yozing:")


@dp.message(AddSeries.rating, F.text)
async def adm_series_rating(msg: Message, state: FSMContext):
    await state.update_data(rating=msg.text)
    await state.set_state(AddSeries.description)
    await msg.answer("📝 Qisqa tavsif yozing:")


@dp.message(AddSeries.description, F.text)
async def adm_series_desc(msg: Message, state: FSMContext):
    await state.update_data(description=msg.text)
    await state.set_state(AddSeries.cover)
    await msg.answer("🖼 Serial muqova (poster) rasmini yuboring:")


@dp.message(AddSeries.cover, F.photo)
async def adm_series_cover(msg: Message, state: FSMContext):
    data = await state.get_data()
    await db.add_content(data["code"], "series", data["title"], data["description"], data["genre"], data["year"], data["rating"], msg.photo[-1].file_id, None)
    await state.clear()
    await msg.answer(f"✅ Serial <b>{data['title']}</b> (Kod: <code>{data['code']}</code>) qo‘shildi!\nEndi «➕ Qism qo‘shish» orqali qismlarni yuklang.", reply_markup=ReplyKeyboardRemove())
    await msg.answer("🛠 <b>Admin panel</b>", reply_markup=admin_panel_kb())


@dp.callback_query(F.data == "adm_add_ep")
async def adm_ep_start(call: CallbackQuery, state: FSMContext):
    await state.set_state(AddEpisode.code)
    await call.message.answer("📺 Qaysi serialga qism qo‘shmoqchisiz? Serial kodini yozing:", reply_markup=cancel_kb())
    await call.answer()


@dp.message(AddEpisode.code, F.text)
async def adm_ep_code(msg: Message, state: FSMContext):
    if not msg.text.isdigit():
        return
    await state.update_data(code=int(msg.text))
    await state.set_state(AddEpisode.ep_num)
    await msg.answer("🔢 Qism raqamini yozing (masalan: 1):")


@dp.message(AddEpisode.ep_num, F.text)
async def adm_ep_num(msg: Message, state: FSMContext):
    if not msg.text.isdigit():
        return
    await state.update_data(ep_num=int(msg.text))
    await state.set_state(AddEpisode.title)
    await msg.answer("📝 Qism nomini yozing (masalan: Pilot):")


@dp.message(AddEpisode.title, F.text)
async def adm_ep_title(msg: Message, state: FSMContext):
    await state.update_data(title=msg.text)
    await state.set_state(AddEpisode.video)
    await msg.answer("🎬 Qism videosini yuboring:")


@dp.message(AddEpisode.video, F.video)
async def adm_ep_video(msg: Message, state: FSMContext):
    data = await state.get_data()
    await db.add_episode(data["code"], data["ep_num"], data["title"], msg.video.file_id)
    subs = await db.get_series_subs(data["code"])
    for uid in subs:
        try:
            await bot.send_message(uid, f"🔔 Yangi qism chiqdi!\n🆔 Serial kodi: <code>{data['code']}</code>\n📺 <b>{data['ep_num']}-qism</b> qo‘shildi!")
        except Exception:
            pass
    await state.clear()
    await msg.answer(f"✅ {data['ep_num']}-qism qo‘shildi va {len(subs)} ta obunachiga xabar yuborildi!", reply_markup=ReplyKeyboardRemove())
    await msg.answer("🛠 <b>Admin panel</b>", reply_markup=admin_panel_kb())


# --- 3. KANALLAR VA ZAYAVKA ---
@dp.callback_query(F.data == "adm_add_channel")
async def adm_ch_start(call: CallbackQuery, state: FSMContext):
    await state.set_state(AddChannel.chat_id)
    await call.message.answer("📢 Kanal ID sini yuboring (masalan: <code>-1001234567890</code>):", reply_markup=cancel_kb())
    await call.answer()


@dp.message(AddChannel.chat_id, F.text)
async def adm_ch_id(msg: Message, state: FSMContext):
    await state.update_data(chat_id=msg.text.strip())
    await state.set_state(AddChannel.title)
    await msg.answer("📝 Kanal nomini yozing:")


@dp.message(AddChannel.title, F.text)
async def adm_ch_title(msg: Message, state: FSMContext):
    await state.update_data(title=msg.text.strip())
    await state.set_state(AddChannel.invite_link)
    await msg.answer("🔗 Kanal havolasini (https://t.me/...) yuboring:")


@dp.message(AddChannel.invite_link, F.text)
async def adm_ch_link(msg: Message, state: FSMContext):
    await state.update_data(invite_link=msg.text.strip())
    await state.set_state(AddChannel.is_request)
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔒 Zayavkali link", callback_data="ch_type:1"),
         InlineKeyboardButton(text="🔗 Oddiy link", callback_data="ch_type:0")]
    ])
    await msg.answer("Havola turini tanlang:", reply_markup=kb)


@dp.callback_query(AddChannel.is_request, F.data.startswith("ch_type:"))
async def adm_ch_type(call: CallbackQuery, state: FSMContext):
    is_req = int(call.data.split(":")[1])
    data = await state.get_data()
    await db.add_channel(data["chat_id"], data["title"], data["invite_link"], is_req)
    await state.clear()
    await call.message.answer("✅ Kanal qo‘shildi!", reply_markup=ReplyKeyboardRemove())
    await call.message.answer("🛠 <b>Admin panel</b>", reply_markup=admin_panel_kb())
    await call.answer()


@dp.callback_query(F.data == "adm_channels")
async def adm_channels_list(call: CallbackQuery):
    chs = await db.get_channels()
    if not chs:
        await call.answer("Kanallar yo‘q.", show_alert=True)
        return
    rows = [[InlineKeyboardButton(text=f"❌ {t} ({'Zayavka' if r else 'Oddiy'})", callback_data=f"del_ch:{cid}")] for cid, _, t, _, r in chs]
    rows.append([InlineKeyboardButton(text="⬅️ Orqaga", callback_data="admin_panel")])
    await call.message.edit_text("📋 <b>Majburiy obuna kanallari</b> (o‘chirish uchun bosing):", reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))


@dp.callback_query(F.data.startswith("del_ch:"))
async def adm_del_ch(call: CallbackQuery):
    await db.delete_channel(int(call.data.split(":")[1]))
    await call.answer("Kanal o‘chirildi!", show_alert=True)
    await adm_channels_list(call)


# --- 4. TUGMALI REKLAMA KONSTRUKTORI ---
def build_ad_kb(buttons_rows: list) -> InlineKeyboardMarkup:
    kb = []
    for row in buttons_rows:
        kb.append([InlineKeyboardButton(text=b["text"], url=b["url"]) for b in row])
    kb.append([InlineKeyboardButton(text="➕ Yangi qator", callback_data="ad_new_row"),
               InlineKeyboardButton(text="➕ Shu qatorga", callback_data="ad_same_row")])
    kb.append([InlineKeyboardButton(text="🧹 Hammasini tozalash", callback_data="ad_clear_btns")])
    kb.append([InlineKeyboardButton(text="🚀 Yuborish", callback_data="ad_send"),
               InlineKeyboardButton(text="❌ Bekor qilish", callback_data="admin_panel")])
    return InlineKeyboardMarkup(inline_keyboard=kb)


@dp.callback_query(F.data == "adm_ad")
async def adm_ad_start(call: CallbackQuery, state: FSMContext):
    await state.set_state(AdBuilder.post)
    await state.update_data(buttons=[])
    await call.message.answer(
        "📣 <b>Reklama</b>\nPostni yuboring (matn, rasm, video yoki GIF). Tugmalarni keyingi bosqichda qo‘shasiz:",
        reply_markup=cancel_kb()
    )
    await call.answer()


@dp.message(AdBuilder.post)
async def adm_ad_post(msg: Message, state: FSMContext):
    await state.update_data(from_chat_id=msg.chat.id, msg_id=msg.message_id, buttons=[])
    await state.set_state(AdBuilder.menu)
    await msg.answer("👇 Post ko‘rinishi. Tugma qo‘shish yoki yuborishni tanlang:", reply_markup=build_ad_kb([]))


@dp.callback_query(AdBuilder.menu, F.data.in_(["ad_new_row", "ad_same_row"]))
async def adm_ad_btn_mode(call: CallbackQuery, state: FSMContext):
    await state.update_data(same_row=(call.data == "ad_same_row"))
    await state.set_state(AdBuilder.btn_text)
    await call.message.answer("🔘 Tugma matnini yuboring:")
    await call.answer()


@dp.message(AdBuilder.btn_text, F.text)
async def adm_ad_btn_text(msg: Message, state: FSMContext):
    await state.update_data(temp_btn_text=msg.text)
    await state.set_state(AdBuilder.btn_url)
    await msg.answer("🔗 Tugma havolasini yuboring (https://... yoki https://t.me/...):")


@dp.message(AdBuilder.btn_url, F.text)
async def adm_ad_btn_url(msg: Message, state: FSMContext):
    data = await state.get_data()
    buttons = data.get("buttons", [])
    new_btn = {"text": data["temp_btn_text"], "url": msg.text.strip()}
    if data.get("same_row") and buttons:
        buttons[-1].append(new_btn)
    else:
        buttons.append([new_btn])
    await state.update_data(buttons=buttons)
    await state.set_state(AdBuilder.menu)
    await msg.answer("✅ Tugma qo‘shildi!", reply_markup=build_ad_kb(buttons))


@dp.callback_query(AdBuilder.menu, F.data == "ad_clear_btns")
async def adm_ad_clear(call: CallbackQuery, state: FSMContext):
    await state.update_data(buttons=[])
    await call.message.edit_reply_markup(reply_markup=build_ad_kb([]))
    await call.answer("Tozalandi.")


@dp.callback_query(AdBuilder.menu, F.data == "ad_send")
async def adm_ad_send(call: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    buttons = data.get("buttons", [])
    markup = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=b["text"], url=b["url"]) for b in r] for r in buttons]) if buttons else None
    users = await db.get_all_user_ids()
    sent = 0
    for uid in users:
        try:
            await bot.copy_message(chat_id=uid, from_chat_id=data["from_chat_id"], message_id=data["msg_id"], reply_markup=markup)
            sent += 1
        except Exception:
            pass
    await state.clear()
    await call.message.answer(f"🚀 Reklama <b>{sent} / {len(users)}</b> ta foydalanuvchiga yuborildi!", reply_markup=ReplyKeyboardRemove())
    await call.message.answer("🛠 <b>Admin panel</b>", reply_markup=admin_panel_kb())
    await call.answer()


# --- 5. STATISTIKA, ADMINLAR, BACKUP ---
@dp.callback_query(F.data == "adm_stats")
async def adm_stats(call: CallbackQuery):
    u, m, s, e, v = await db.get_stats()
    await call.message.edit_text(
        f"📊 <b>Bot statistikasi:</b>\n\n"
        f"👥 Foydalanuvchilar: <b>{u}</b>\n"
        f"🎬 Kinolar: <b>{m}</b>\n"
        f"📺 Seriallar: <b>{s}</b> (Qismlar: <b>{e}</b>)\n"
        f"👁 Jami ko‘rishlar: <b>{v}</b>",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="⬅️ Orqaga", callback_data="admin_panel")]])
    )


@dp.callback_query(F.data == "adm_admins")
async def adm_admins(call: CallbackQuery):
    admins = await db.get_admins()
    txt = f"👑 <b>Adminlar:</b>\n• Egasi: <code>{config.OWNER_ID}</code>\n"
    rows = []
    for uid, name in admins:
        txt += f"• {name} (<code>{uid}</code>)\n"
        rows.append([InlineKeyboardButton(text=f"❌ {name}", callback_data=f"del_adm:{uid}")])
    rows.append([InlineKeyboardButton(text="➕ Admin qo‘shish", callback_data="add_adm")])
    rows.append([InlineKeyboardButton(text="⬅️ Orqaga", callback_data="admin_panel")])
    await call.message.edit_text(txt, reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))


@dp.callback_query(F.data == "add_adm")
async def adm_add_adm_start(call: CallbackQuery, state: FSMContext):
    await state.set_state(AddAdminState.user_id)
    await call.message.answer("👤 Yangi adminning Telegram ID sini yuboring:", reply_markup=cancel_kb())
    await call.answer()


@dp.message(AddAdminState.user_id, F.text)
async def adm_add_adm_id(msg: Message, state: FSMContext):
    if not msg.text.isdigit():
        return
    await state.update_data(uid=int(msg.text))
    await state.set_state(AddAdminState.name)
    await msg.answer("📝 Ismini yozing:")


@dp.message(AddAdminState.name, F.text)
async def adm_add_adm_name(msg: Message, state: FSMContext):
    data = await state.get_data()
    await db.add_admin(data["uid"], msg.text)
    await state.clear()
    await msg.answer("✅ Admin qo‘shildi!", reply_markup=ReplyKeyboardRemove())
    await msg.answer("🛠 <b>Admin panel</b>", reply_markup=admin_panel_kb())


@dp.callback_query(F.data.startswith("del_adm:"))
async def adm_del_adm(call: CallbackQuery):
    await db.remove_admin(int(call.data.split(":")[1]))
    await call.answer("Admin o‘chirildi!")
    await adm_admins(call)


@dp.callback_query(F.data == "adm_del_content")
async def adm_del_content_start(call: CallbackQuery, state: FSMContext):
    await state.set_state(DeleteContent.code)
    await call.message.answer(
        "🗑 O‘chirmoqchi bo‘lgan kino yoki serialning <b>kodini</b> yozing (masalan: <code>2</code>):",
        reply_markup=cancel_kb()
    )
    await call.answer()


@dp.message(DeleteContent.code, F.text)
async def adm_del_content_confirm(msg: Message, state: FSMContext):
    if not msg.text.isdigit():
        await msg.answer("Faqat raqam (kod) kiriting!")
        return
    code = int(msg.text)
    ok = await db.delete_content(code)
    await state.clear()
    if ok:
        await msg.answer(f"✅ <b>{code}</b> kodli kino/serial (va barcha qismlari) o‘chirildi!", reply_markup=ReplyKeyboardRemove())
    else:
        await msg.answer(f"❌ <b>{code}</b> kodli kino yoki serial topilmadi.", reply_markup=ReplyKeyboardRemove())
    await msg.answer("🛠 <b>Admin panel</b>", reply_markup=admin_panel_kb())


@dp.callback_query(F.data == "adm_backup")
async def adm_backup(call: CallbackQuery):
    if os.path.exists(db.DB_NAME):
        target = config.BACKUP_CHANNEL_ID or call.from_user.id
        await bot.send_document(target, FSInputFile(db.DB_NAME), caption="💾 Ma’lumotlar bazasi zaxira nusxasi (Backup)")
        await call.answer("✅ Backup yuborildi!", show_alert=True)
    else:
        await call.answer("Baza fayli topilmadi.", show_alert=True)


# ================= KOD YOKI NOM BILAN QIDIRISH =================
@dp.message(F.text)
async def search_handler(msg: Message):
    ok, not_subbed = await check_sub(msg.from_user.id)
    if not ok:
        await msg.answer("❗ <b>Botdan foydalanish uchun quyidagi kanallarga obuna bo‘ling:</b>", reply_markup=sub_keyboard(not_subbed))
        return

    text = msg.text.strip()
    if text.isdigit():
        await send_content_card(msg.from_user.id, int(text))
        return

    results = await db.search_contents(text)
    if not results:
        await msg.answer("😕 Bunday kino yoki serial topilmadi.\n«➕ Kino buyurtma» orqali so‘rashingiz mumkin.")
        return
    rows = [[InlineKeyboardButton(text=f"{'🎬' if t=='movie' else '📺'} {title} ({c})", callback_data=f"open:{c}")] for c, t, title, _, _ in results]
    await msg.answer("🔎 <b>Qidiruv natijalari:</b>", reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))


# ================= ISHGA TUSHIRISH =================
async def main():
    await db.init_db()
    print("Bot ishga tushdi...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
