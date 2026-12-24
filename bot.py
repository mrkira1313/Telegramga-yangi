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

# ================= STATES =================
class AddContent(StatesGroup):
    ctype = State()
    nom = State()
    rasm = State()
    qismi = State()
    davlat = State()
    tili = State()
    yili = State()
    janri = State()

class AddEpisode(StatesGroup):
    content_id = State()
    qism = State()
    video = State()

class DelContent(StatesGroup):
    content_id = State()

class AddChannel(StatesGroup):
    channel_id = State()
    channel_type = State()
    channel_link = State()

class AddAdmin(StatesGroup):
    user_id = State()

class AdBuilder(StatesGroup):
    post = State()
    menu = State()
    btn_text = State()
    btn_url = State()

class VipReceipt(StatesGroup):
    photo = State()

# ================= YORDAMCHI =================
async def check_sub(uid: int):
    if await db.is_admin(uid, config.OWNER_ID) or await db.is_vip(uid):
        return True, []
    channels = await db.get_channels()
    not_sub = []
    for ch in channels:
        pk, ch_id, ch_type, ch_link = ch
        if ch_type == "request":
            if not await db.has_join_request(ch_id, uid):
                not_sub.append(ch)
        else:
            try:
                m = await bot.get_chat_member(chat_id=ch_id, user_id=uid)
                if m.status in ("left", "kicked"):
                    not_sub.append(ch)
            except Exception:
                pass
    return len(not_sub) == 0, not_sub

def sub_kb(not_sub):
    rows = [[InlineKeyboardButton(text=f"➕ Obuna bo‘lish ({c[2]})", url=c[3])] for c in not_sub]
    rows.append([InlineKeyboardButton(text="✅ Tekshirish", callback_data="check_sub")])
    return InlineKeyboardMarkup(inline_keyboard=rows)

def main_kb(is_adm=False):
    rows = [
        [InlineKeyboardButton(text="🔥 Trend kinolar", callback_data="top_contents"),
         InlineKeyboardButton(text="📺 Seriallar", callback_data="list_series")],
        [InlineKeyboardButton(text="❤️ Saqlanganlar", callback_data="my_favs"),
         InlineKeyboardButton(text="👤 Kabinet", callback_data="kabinet")],
        [InlineKeyboardButton(text="💎 VIP olish", callback_data="vip_info")]
    ]
    if is_adm:
        rows.append([InlineKeyboardButton(text="🛠 FORTIS Admin panel", callback_data="admin_panel")])
    return InlineKeyboardMarkup(inline_keyboard=rows)

def admin_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🎬 Kino qo‘shish", callback_data="adm_add_movie"),
         InlineKeyboardButton(text="📺 Serial qo‘shish", callback_data="adm_add_series")],
        [InlineKeyboardButton(text="➕ Qism/Video qo‘shish", callback_data="adm_add_ep"),
         InlineKeyboardButton(text="🗑 O‘chirish", callback_data="adm_del_content")],
        [InlineKeyboardButton(text="📢 Kanal qo‘shish", callback_data="adm_add_ch"),
         InlineKeyboardButton(text="📋 Kanallar", callback_data="adm_channels")],
        [InlineKeyboardButton(text="📣 Tugmali reklama", callback_data="adm_ad"),
         InlineKeyboardButton(text="📊 Statistika", callback_data="adm_stats")],
        [InlineKeyboardButton(text="👑 Adminlar", callback_data="adm_admins"),
         InlineKeyboardButton(text="💾 Backup", callback_data="adm_backup")],
        [InlineKeyboardButton(text="🏠 Bosh menyu", callback_data="home")],
    ])

def cancel_kb():
    return ReplyKeyboardMarkup(keyboard=[[KeyboardButton(text="❌ Bekor qilish")]], resize_keyboard=True)

@dp.chat_join_request()
async def on_req(update: ChatJoinRequest):
    await db.save_join_request(str(update.chat.id), update.from_user.id)

@dp.message(F.text == "❌ Bekor qilish")
async def cancel_all(msg: Message, state: FSMContext):
    await state.clear()
    is_adm = await db.is_admin(msg.from_user.id, config.OWNER_ID)
    await msg.answer("❌ Bekor qilindi.", reply_markup=ReplyKeyboardRemove())
    await msg.answer("Bosh menyu:" if not is_adm else "🛠 <b>FORTIS Admin panel</b>", reply_markup=admin_kb() if is_adm else main_kb(False))

# ================= START =================
@dp.message(CommandStart())
async def cmd_start(msg: Message, state: FSMContext):
    await state.clear()
    args = msg.text.split()
    ref_id = None
    open_id = None
    if len(args) > 1:
        p = args[1]
        if p.startswith("ref_"):
            ref_id = p[4:]
        elif p.isdigit():
            open_id = int(p)

    await db.add_user(msg.from_user.id, ref_id)
    ok, not_sub = await check_sub(msg.from_user.id)
    if not ok:
        await msg.answer("❗ Botdan foydalanish uchun kanallarga obuna bo‘ling:", reply_markup=sub_kb(not_sub))
        return

    if open_id:
        await send_content_card(msg.from_user.id, open_id)
        return

    is_adm = await db.is_admin(msg.from_user.id, config.OWNER_ID)
    text = (
        f"👋 Xush kelibsiz, <b>{msg.from_user.full_name}</b>!\n"
        f"🎬 <b>FORTIS</b> kino va seriallar botiga marhamat.\n\n"
        f"Kino yoki serial <b>kodi</b> yoxud <b>nomini</b> yuboring:"
    )
    await msg.answer(text, reply_markup=main_kb(is_adm))

@dp.callback_query(F.data == "check_sub")
async def cb_check(call: CallbackQuery):
    ok, _ = await check_sub(call.from_user.id)
    if not ok:
        await call.answer("❌ Hali barcha kanallarga obuna bo‘lmadingiz!", show_alert=True)
        return
    is_adm = await db.is_admin(call.from_user.id, config.OWNER_ID)
    await call.message.delete()
    await call.message.answer("✅ Obuna tasdiqlandi! Kino yoki serial kodi yoxud nomini yuboring:", reply_markup=main_kb(is_adm))

@dp.callback_query(F.data == "home")
async def cb_home(call: CallbackQuery):
    is_adm = await db.is_admin(call.from_user.id, config.OWNER_ID)
    await call.message.edit_text("Kino yoki serial <b>kodi</b> yoxud <b>nomini</b> yuboring:", reply_markup=main_kb(is_adm))

# ================= KINO / SERIAL KO'RSATISH =================
async def send_content_card(chat_id: int, content_id: int):
    item = await db.get_content(content_id)
    if not item:
        await bot.send_message(chat_id, f"😕 <b>{content_id}</b> kodli kino yoki serial topilmadi.")
        return
    cid, nom, rasm, qismi, davlat, tili, yili, janri, qidiruv, ctype, likes, dislikes = item
    await db.inc_search(cid)
    t_label = "📺 Serial" if ctype == "series" else "🎬 Kino"
    me = await bot.get_me()
    share_link = f"https://t.me/{me.username}?start={cid}"
    caption = (
        f"{t_label}: <b>{nom}</b>\n"
        f"🆔 Kod: <code>{cid}</code>\n"
        f"🎞 Qismlar: {qismi}\n"
        f"🌍 Davlat: {davlat} | 🗣 Til: {tili}\n"
        f"📅 Yil: {yili} | 🎭 Janr: {janri}\n"
        f"👁 Ko‘rishlar: {qidiruv + 1}"
    )
    eps = await db.get_episodes(cid)
    if ctype == "movie" and len(eps) == 1:
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text=f"👍 {likes}", callback_data=f"like:{cid}"),
             InlineKeyboardButton(text=f"👎 {dislikes}", callback_data=f"dislike:{cid}"),
             InlineKeyboardButton(text="❤️ Saqlash", callback_data=f"fav:{cid}")],
            [InlineKeyboardButton(text="📤 Ulashish", url=f"https://t.me/share/url?url={share_link}&text={nom}")]
        ])
        await bot.send_video(chat_id, eps[0][1], caption=caption, reply_markup=kb)
        return

    rows = []
    row = []
    for _, _, q in eps:
        row.append(InlineKeyboardButton(text=f"{q}-qism", callback_data=f"ep:{cid}:{q}"))
        if len(row) == 4:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    rows.append([
        InlineKeyboardButton(text=f"👍 {likes}", callback_data=f"like:{cid}"),
        InlineKeyboardButton(text=f"👎 {dislikes}", callback_data=f"dislike:{cid}"),
        InlineKeyboardButton(text="❤️ Saqlash", callback_data=f"fav:{cid}")
    ])
    rows.append([InlineKeyboardButton(text="📤 Ulashish", url=f"https://t.me/share/url?url={share_link}&text={nom}")])
    kb = InlineKeyboardMarkup(inline_keyboard=rows)
    if rasm and rasm != "none":
        await bot.send_photo(chat_id, rasm, caption=caption, reply_markup=kb)
    else:
        await bot.send_message(chat_id, caption, reply_markup=kb)

@dp.callback_query(F.data.startswith("ep:"))
async def cb_ep(call: CallbackQuery):
    _, cid, q = call.data.split(":")
    ep = await db.get_episode_by_num(int(cid), q)
    if not ep:
        await call.answer("Video topilmadi.", show_alert=True)
        return
    await call.message.answer_video(ep[1], caption=f"🎬 <b>{q}-qism</b> (Kod: <code>{cid}</code>)")
    await call.answer()

@dp.callback_query(F.data.startswith("like:"))
async def cb_like(call: CallbackQuery):
    await db.vote_content(int(call.data.split(":")[1]), True)
    await call.answer("👍 Yoqdi!")

@dp.callback_query(F.data.startswith("dislike:"))
async def cb_dislike(call: CallbackQuery):
    await db.vote_content(int(call.data.split(":")[1]), False)
    await call.answer("👎 Baholandi.")

@dp.callback_query(F.data.startswith("fav:"))
async def cb_fav(call: CallbackQuery):
    added = await db.toggle_favorite(call.from_user.id, int(call.data.split(":")[1]))
    await call.answer("❤️ Saqlanganlarga qo‘shildi!" if added else "💔 Saqlanganlardan o‘chirildi.")

# ================= FOYDALANUVCHI BO'LIMLARI =================
@dp.callback_query(F.data == "top_contents")
async def cb_top(call: CallbackQuery):
    tops = await db.get_top_contents()
    if not tops:
        await call.answer("Hozircha kino/seriallar yo‘q.", show_alert=True)
        return
    rows = [[InlineKeyboardButton(text=f"{'📺' if ct=='series' else '🎬'} {n} ({y}) — 👁 {v}", callback_data=f"open:{i}")] for i, n, y, v, ct in tops]
    rows.append([InlineKeyboardButton(text="⬅️ Orqaga", callback_data="home")])
    await call.message.edit_text("🔥 <b>Trend kinolar va seriallar:</b>", reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))

@dp.callback_query(F.data == "list_series")
async def cb_series(call: CallbackQuery):
    items = await db.get_by_type("series")
    if not items:
        await call.answer("Hozircha seriallar yo‘q.", show_alert=True)
        return
    rows = [[InlineKeyboardButton(text=f"📺 {n} ({y}) — Kod: {i}", callback_data=f"open:{i}")] for i, n, y, _ in items]
    rows.append([InlineKeyboardButton(text="⬅️ Orqaga", callback_data="home")])
    await call.message.edit_text("📺 <b>Seriallar:</b>", reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))

@dp.callback_query(F.data == "my_favs")
async def cb_favs(call: CallbackQuery):
    favs = await db.get_favorites(call.from_user.id)
    if not favs:
        await call.answer("Saqlanganlar bo‘sh.", show_alert=True)
        return
    rows = [[InlineKeyboardButton(text=f"{'📺' if ct=='series' else '🎬'} {n} ({y}) — {i}", callback_data=f"open:{i}")] for i, n, y, ct in favs]
    rows.append([InlineKeyboardButton(text="⬅️ Orqaga", callback_data="home")])
    await call.message.edit_text("❤️ <b>Saqlanganlar:</b>", reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))

@dp.callback_query(F.data.startswith("open:"))
async def cb_open(call: CallbackQuery):
    await send_content_card(call.from_user.id, int(call.data.split(":")[1]))
    await call.answer()

@dp.callback_query(F.data == "kabinet")
async def cb_kabinet(call: CallbackQuery):
    pul, pul2, odam, ban = await db.get_kabinet(call.from_user.id)
    vip = "Faol ✅" if await db.is_vip(call.from_user.id) else "Yo‘q ❌"
    me = await bot.get_me()
    ref = f"https://t.me/{me.username}?start=ref_{call.from_user.id}"
    text = (
        f"👤 <b>Shaxsiy kabinet</b>\n"
        f"🆔 ID: <code>{call.from_user.id}</code>\n"
        f"💰 Balans: <b>{pul} so‘m</b>\n"
        f"👥 Taklif qilinganlar: <b>{odam} ta</b>\n"
        f"💎 VIP: <b>{vip}</b>\n\n"
        f"🔗 Referal havola:\n<code>{ref}</code>"
    )
    await call.message.edit_text(
        text,
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="⬅️ Orqaga", callback_data="home")]])
    )

@dp.callback_query(F.data == "vip_info")
async def cb_vip(call: CallbackQuery):
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🧾 Chek yuborish", callback_data="send_receipt")],
        [InlineKeyboardButton(text="⬅️ Orqaga", callback_data="home")]
    ])
    text = (
        f"💎 <b>VIP obuna</b>\n"
        f"Narxi: <b>{config.VIP_PRICE_TEXT}</b>\n"
        f"Karta: <code>{config.PAYMENT_CARD}</code>\n"
        f"Egasi: <b>{config.PAYMENT_OWNER}</b>"
    )
    await call.message.edit_text(text, reply_markup=kb)

@dp.callback_query(F.data == "send_receipt")
async def cb_receipt_start(call: CallbackQuery, state: FSMContext):
    await state.set_state(VipReceipt.photo)
    await call.message.answer("📸 To‘lov chekini (rasm) yuboring:", reply_markup=cancel_kb())
    await call.answer()

@dp.message(VipReceipt.photo, F.photo)
async def handle_receipt(msg: Message, state: FSMContext):
    await state.clear()
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Tasdiqlash", callback_data=f"vip_ok:{msg.from_user.id}"),
         InlineKeyboardButton(text="❌ Rad etish", callback_data=f"vip_no:{msg.from_user.id}")]
    ])
    await bot.send_photo(config.OWNER_ID, msg.photo[-1].file_id, caption=f"💳 VIP chek: <code>{msg.from_user.id}</code>", reply_markup=kb)
    await msg.answer("✅ Chek yuborildi!", reply_markup=ReplyKeyboardRemove())

@dp.callback_query(F.data.startswith("vip_ok:"))
async def cb_vip_ok(call: CallbackQuery):
    uid = int(call.data.split(":")[1])
    await db.grant_vip(uid, config.VIP_DAYS)
    await call.message.edit_caption(caption=call.message.caption + "\n\n✅ TASDIQLANDI")
    try:
        await bot.send_message(uid, f"🎉 Sizga {config.VIP_DAYS} kunlik VIP berildi!")
    except Exception:
        pass
    await call.answer("OK")

@dp.callback_query(F.data.startswith("vip_no:"))
async def cb_vip_no(call: CallbackQuery):
    await call.message.edit_caption(caption=call.message.caption + "\n\n❌ RAD ETILDI")
    await call.answer("OK")

# ================= ADMIN PANEL =================
@dp.message(Command("admin"))
@dp.callback_query(F.data == "admin_panel")
async def open_admin(event: Message | CallbackQuery):
    if not await db.is_admin(event.from_user.id, config.OWNER_ID):
        return
    if isinstance(event, Message):
        await event.answer("🛠 <b>FORTIS Admin panel</b>", reply_markup=admin_kb())
    else:
        await event.message.edit_text("🛠 <b>FORTIS Admin panel</b>", reply_markup=admin_kb())

# Kino yoki Serial qo'shish
@dp.callback_query(F.data.in_(["adm_add_movie", "adm_add_series"]))
async def adm_add_c(call: CallbackQuery, state: FSMContext):
    ctype = "series" if call.data == "adm_add_series" else "movie"
    await state.update_data(ctype=ctype)
    await state.set_state(AddContent.nom)
    label = "Serial" if ctype == "series" else "Kino"
    await call.message.answer(f"📝 {label} nomini yozing:", reply_markup=cancel_kb())
    await call.answer()

@dp.message(AddContent.nom, F.text)
async def c_nom(msg: Message, state: FSMContext):
    await state.update_data(nom=msg.text)
    await state.set_state(AddContent.rasm)
    await msg.answer("🖼 Muqova (poster) rasmini yuboring:")

@dp.message(AddContent.rasm, F.photo)
async def c_rasm(msg: Message, state: FSMContext):
    await state.update_data(rasm=msg.photo[-1].file_id)
    await state.set_state(AddContent.qismi)
    await msg.answer("🎞 Qismlar sonini yozing (kino bo‘lsa 1):")

@dp.message(AddContent.qismi, F.text)
async def c_qismi(msg: Message, state: FSMContext):
    await state.update_data(qismi=msg.text)
    await state.set_state(AddContent.davlat)
    await msg.answer("🌍 Davlatini yozing (masalan: AQSH, Turkiya):")

@dp.message(AddContent.davlat, F.text)
async def c_davlat(msg: Message, state: FSMContext):
    await state.update_data(davlat=msg.text)
    await state.set_state(AddContent.tili)
    await msg.answer("🗣 Tilini yozing (masalan: O‘zbekcha):")

@dp.message(AddContent.tili, F.text)
async def c_tili(msg: Message, state: FSMContext):
    await state.update_data(tili=msg.text)
    await state.set_state(AddContent.yili)
    await msg.answer("📅 Yilini yozing (masalan: 2024):")

@dp.message(AddContent.yili, F.text)
async def c_yili(msg: Message, state: FSMContext):
    await state.update_data(yili=msg.text)
    await state.set_state(AddContent.janri)
    await msg.answer("🎭 Janrini yozing (masalan: Jangari, Drama):")

@dp.message(AddContent.janri, F.text)
async def c_janri(msg: Message, state: FSMContext):
    d = await state.get_data()
    cid = await db.add_content(d["nom"], d["rasm"], d["qismi"], d["davlat"], d["tili"], d["yili"], msg.text, d["ctype"])
    await state.clear()
    await msg.answer(
        f"✅ <b>{d['nom']}</b> qo‘shildi!\n"
        f"🆔 Kodi: <code>{cid}</code>\n"
        f"Endi «➕ Qism/Video qo‘shish» tugmasi orqali videosini yuklang.",
        reply_markup=ReplyKeyboardRemove()
    )
    await msg.answer("🛠 <b>FORTIS Admin panel</b>", reply_markup=admin_kb())

# Qism / Video qo'shish
@dp.callback_query(F.data == "adm_add_ep")
async def adm_ep_start(call: CallbackQuery, state: FSMContext):
    await state.set_state(AddEpisode.content_id)
    await call.message.answer("🆔 Kino yoki serial kodini yozing:", reply_markup=cancel_kb())
    await call.answer()

@dp.message(AddEpisode.content_id, F.text)
async def ep_cid(msg: Message, state: FSMContext):
    if not msg.text.isdigit():
        return
    await state.update_data(cid=int(msg.text))
    await state.set_state(AddEpisode.qism)
    await msg.answer("🔢 Qism raqamini yozing (kino bo‘lsa 1):")

@dp.message(AddEpisode.qism, F.text)
async def ep_num(msg: Message, state: FSMContext):
    await state.update_data(qism=msg.text.strip())
    await state.set_state(AddEpisode.video)
    await msg.answer("🎬 Videoni yuboring:")

@dp.message(AddEpisode.video, F.video)
async def ep_vid(msg: Message, state: FSMContext):
    d = await state.get_data()
    await db.add_episode(d["cid"], msg.video.file_id, d["qism"])
    await state.clear()
    await msg.answer(f"✅ {d['cid']} kodli kontentga <b>{d['qism']}-qism</b> qo‘shildi!", reply_markup=ReplyKeyboardRemove())
    await msg.answer("🛠 <b>FORTIS Admin panel</b>", reply_markup=admin_kb())

# O'chirish
@dp.callback_query(F.data == "adm_del_content")
async def adm_del_start(call: CallbackQuery, state: FSMContext):
    await state.set_state(DelContent.content_id)
    await call.message.answer("🗑 O‘chirmoqchi bo‘lgan kino yoki serial kodini yozing:", reply_markup=cancel_kb())
    await call.answer()

@dp.message(DelContent.content_id, F.text)
async def adm_del_confirm(msg: Message, state: FSMContext):
    if not msg.text.isdigit():
        return
    ok = await db.delete_content(int(msg.text))
    await state.clear()
    await msg.answer("✅ O‘chirildi!" if ok else "❌ Bunday kod topilmadi.", reply_markup=ReplyKeyboardRemove())
    await msg.answer("🛠 <b>FORTIS Admin panel</b>", reply_markup=admin_kb())

# Kanallar
@dp.callback_query(F.data == "adm_add_ch")
async def adm_ch_start(call: CallbackQuery, state: FSMContext):
    await state.set_state(AddChannel.channel_id)
    await call.message.answer("📢 Kanal ID sini yuboring (masalan: -100...):", reply_markup=cancel_kb())
    await call.answer()

@dp.message(AddChannel.channel_id, F.text)
async def ch_id(msg: Message, state: FSMContext):
    await state.update_data(cid=msg.text.strip())
    await state.set_state(AddChannel.channel_type)
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔒 Zayavkali (request)", callback_data="cht:request"),
         InlineKeyboardButton(text="🔗 Oddiy (public)", callback_data="cht:public")]
    ])
    await msg.answer("Kanal turini tanlang:", reply_markup=kb)

@dp.callback_query(AddChannel.channel_type, F.data.startswith("cht:"))
async def ch_type(call: CallbackQuery, state: FSMContext):
    await state.update_data(ctype=call.data.split(":")[1])
    await state.set_state(AddChannel.channel_link)
    await call.message.answer("🔗 Kanal havolasini (https://t.me/...) yuboring:")
    await call.answer()

@dp.message(AddChannel.channel_link, F.text)
async def ch_link(msg: Message, state: FSMContext):
    d = await state.get_data()
    await db.add_channel(d["cid"], d["ctype"], msg.text.strip())
    await state.clear()
    await msg.answer("✅ Kanal qo‘shildi!", reply_markup=ReplyKeyboardRemove())
    await msg.answer("🛠 <b>FORTIS Admin panel</b>", reply_markup=admin_kb())

@dp.callback_query(F.data == "adm_channels")
async def adm_chs(call: CallbackQuery):
    chs = await db.get_channels()
    if not chs:
        await call.answer("Kanallar yo‘q.", show_alert=True)
        return
    rows = [[InlineKeyboardButton(text=f"❌ {c[1]} ({c[2]})", callback_data=f"dch:{c[0]}")] for c in chs]
    rows.append([InlineKeyboardButton(text="⬅️ Orqaga", callback_data="admin_panel")])
    await call.message.edit_text("📋 Kanallar (o‘chirish uchun bosing):", reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))

@dp.callback_query(F.data.startswith("dch:"))
async def adm_dch(call: CallbackQuery):
    await db.delete_channel(int(call.data.split(":")[1]))
    await call.answer("O‘chirildi!", show_alert=True)
    await adm_chs(call)

# Tugmali reklama konstruktori
def build_ad_kb(buttons_rows: list) -> InlineKeyboardMarkup:
    kb = []
    for row in buttons_rows:
        kb.append([InlineKeyboardButton(text=b["text"], url=b["url"]) for b in row])
    kb.append([InlineKeyboardButton(text="➕ Yangi qator", callback_data="ad_new_row"),
               InlineKeyboardButton(text="➕ Shu qatorga", callback_data="ad_same_row")])
    kb.append([InlineKeyboardButton(text="🧹 Tozalash", callback_data="ad_clear")])
    kb.append([InlineKeyboardButton(text="🚀 Yuborish", callback_data="ad_send"),
               InlineKeyboardButton(text="❌ Bekor qilish", callback_data="admin_panel")])
    return InlineKeyboardMarkup(inline_keyboard=kb)

@dp.callback_query(F.data == "adm_ad")
async def adm_ad_start(call: CallbackQuery, state: FSMContext):
    await state.set_state(AdBuilder.post)
    await state.update_data(buttons=[])
    await call.message.answer("📣 Reklama postini yuboring (matn, rasm, video):", reply_markup=cancel_kb())
    await call.answer()

@dp.message(AdBuilder.post)
async def adm_ad_post(msg: Message, state: FSMContext):
    await state.update_data(from_chat_id=msg.chat.id, msg_id=msg.message_id, buttons=[])
    await state.set_state(AdBuilder.menu)
    await msg.answer("👇 Tugma qo‘shing yoki yuboring:", reply_markup=build_ad_kb([]))

@dp.callback_query(AdBuilder.menu, F.data.in_(["ad_new_row", "ad_same_row"]))
async def adm_ad_mode(call: CallbackQuery, state: FSMContext):
    await state.update_data(same_row=(call.data == "ad_same_row"))
    await state.set_state(AdBuilder.btn_text)
    await call.message.answer("🔘 Tugma matnini yuboring:")
    await call.answer()

@dp.message(AdBuilder.btn_text, F.text)
async def adm_ad_text(msg: Message, state: FSMContext):
    await state.update_data(temp_text=msg.text)
    await state.set_state(AdBuilder.btn_url)
    await msg.answer("🔗 Havolani yuboring (https://...):")

@dp.message(AdBuilder.btn_url, F.text)
async def adm_ad_url(msg: Message, state: FSMContext):
    d = await state.get_data()
    btns = d.get("buttons", [])
    nb = {"text": d["temp_text"], "url": msg.text.strip()}
    if d.get("same_row") and btns:
        btns[-1].append(nb)
    else:
        btns.append([nb])
    await state.update_data(buttons=btns)
    await state.set_state(AdBuilder.menu)
    await msg.answer("✅ Tugma qo‘shildi!", reply_markup=build_ad_kb(btns))

@dp.callback_query(AdBuilder.menu, F.data == "ad_clear")
async def adm_ad_clear(call: CallbackQuery, state: FSMContext):
    await state.update_data(buttons=[])
    await call.message.edit_reply_markup(reply_markup=build_ad_kb([]))
    await call.answer("Tozalandi.")

@dp.callback_query(AdBuilder.menu, F.data == "ad_send")
async def adm_ad_send(call: CallbackQuery, state: FSMContext):
    d = await state.get_data()
    btns = d.get("buttons", [])
    markup = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=b["text"], url=b["url"]) for b in r] for r in btns]) if btns else None
    users = await db.get_all_users()
    sent = 0
    for u in users:
        try:
            await bot.copy_message(u, d["from_chat_id"], d["msg_id"], reply_markup=markup)
            sent += 1
        except Exception:
            pass
    await state.clear()
    await call.message.answer(f"🚀 {sent} / {len(users)} foydalanuvchiga yuborildi!", reply_markup=ReplyKeyboardRemove())
    await call.message.answer("🛠 <b>FORTIS Admin panel</b>", reply_markup=admin_kb())
    await call.answer()

# Statistika, Adminlar, Backup
@dp.callback_query(F.data == "adm_stats")
async def adm_stats(call: CallbackQuery):
    u, m, s, e, v = await db.get_stats()
    text = (
        f"📊 <b>FORTIS Statistika</b>\n"
        f"👥 Foydalanuvchilar: <b>{u}</b>\n"
        f"🎬 Kinolar: <b>{m}</b>\n"
        f"📺 Seriallar: <b>{s}</b>\n"
        f"🎞 Videolar/Qismlar: <b>{e}</b>\n"
        f"👁 Ko‘rishlar: <b>{v}</b>"
    )
    await call.message.edit_text(
        text,
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="⬅️ Orqaga", callback_data="admin_panel")]])
    )

@dp.callback_query(F.data == "adm_admins")
async def adm_adms(call: CallbackQuery):
    adms = await db.get_admins()
    txt = f"👑 <b>Adminlar:</b>\n• Egasi: <code>{config.OWNER_ID}</code>\n"
    rows = []
    for uid in adms:
        txt += f"• <code>{uid}</code>\n"
        rows.append([InlineKeyboardButton(text=f"❌ {uid}", callback_data=f"dadm:{uid}")])
    rows.append([InlineKeyboardButton(text="➕ Admin qo‘shish", callback_data="add_adm")])
    rows.append([InlineKeyboardButton(text="⬅️ Orqaga", callback_data="admin_panel")])
    await call.message.edit_text(txt, reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))

@dp.callback_query(F.data == "add_adm")
async def add_adm_s(call: CallbackQuery, state: FSMContext):
    await state.set_state(AddAdmin.user_id)
    await call.message.answer("👤 Yangi admin ID sini yuboring:", reply_markup=cancel_kb())
    await call.answer()

@dp.message(AddAdmin.user_id, F.text)
async def add_adm_go(msg: Message, state: FSMContext):
    if msg.text.isdigit():
        await db.set_admin(int(msg.text), True)
    await state.clear()
    await msg.answer("✅ Admin qo‘shildi!", reply_markup=ReplyKeyboardRemove())
    await msg.answer("🛠 <b>FORTIS Admin panel</b>", reply_markup=admin_kb())

@dp.callback_query(F.data.startswith("dadm:"))
async def del_adm_go(call: CallbackQuery):
    await db.set_admin(int(call.data.split(":")[1]), False)
    await call.answer("O‘chirildi!")
    await adm_adms(call)

@dp.callback_query(F.data == "adm_backup")
async def adm_bkp(call: CallbackQuery):
    if os.path.exists(db.DB_NAME):
        target = config.BACKUP_CHANNEL_ID or call.from_user.id
        await bot.send_document(target, FSInputFile(db.DB_NAME), caption="💾 FORTIS baza zaxirasi")
        await call.answer("✅ Backup yuborildi!", show_alert=True)
    else:
        await call.answer("Baza topilmadi.", show_alert=True)

# ================= QIDIRUV =================
@dp.message(F.text)
async def search_msg(msg: Message):
    ok, not_sub = await check_sub(msg.from_user.id)
    if not ok:
        await msg.answer("❗ Kanallarga obuna bo‘ling:", reply_markup=sub_kb(not_sub))
        return
    t = msg.text.strip()
    if t.isdigit():
        await send_content_card(msg.from_user.id, int(t))
        return
    res = await db.search_content(t)
    if not res:
        await msg.answer("😕 Hech narsa topilmadi.")
        return
    rows = [[InlineKeyboardButton(text=f"{'📺' if ct=='series' else '🎬'} {n} ({y}) — {i}", callback_data=f"open:{i}")] for i, n, y, _, ct in res]
    await msg.answer("🔎 Natijalar:", reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))

async def main():
    await db.init_db()
    print("FORTIS ideal kino bot ishga tushdi...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
