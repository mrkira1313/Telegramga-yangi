import asyncio
import logging
import os
from aiogram import Bot, Dispatcher, F
from aiogram.types import (
    Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton,
    ChatJoinRequest, FSInputFile, ReplyKeyboardMarkup, KeyboardButton,
    ReplyKeyboardRemove, BufferedInputFile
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
from threading import Thread
from flask import Flask

app = Flask(__name__)


@app.route('/')
def home():
  return 'Bot ishlayapti!', 200


def run():
  port = int(os.environ.get('PORT', 8080))
  app.run(host='0.0.0.0', port=port)


def keep_alive():
  t = Thread(target=run)
  t.daemon = True
  t.start()
    
# ================= STATES =================
class SearchState(StatesGroup):
    by_name = State()
    by_code = State()
    by_genre = State()

class DepositState(StatesGroup):
    receipt = State()

class AddContent(StatesGroup):
    ctype = State()
    nom = State()
    rasm = State()
    qismi = State()
    davlat = State()
    tili = State()
    yili = State()
    janri = State()

class EditContent(StatesGroup):
    cid = State()
    field = State()
    value = State()

class AddEpisode(StatesGroup):
    cid = State()
    qism = State()
    video = State()

class DelContent(StatesGroup):
    cid = State()

class UserManage(StatesGroup):
    user_id = State()
    balance_amount = State()
    ban_reason = State()
    dm_text = State()

class ChannelAdd(StatesGroup):
    ctype = State()
    title = State()
    channel_id = State()
    link = State()

class AdminAdd(StatesGroup):
    user_id = State()

class SettingEdit(StatesGroup):
    key = State()
    value = State()

class WalletAdd(StatesGroup):
    name = State()
    number = State()
    owner = State()

class AdBuilder(StatesGroup):
    post = State()
    menu = State()
    btn_text = State()
    btn_url = State()

# ================= KLAVIATURALAR =================
def main_reply_kb(is_adm: bool = False):
    rows = [
        [KeyboardButton(text="🔎 Kino / Serial izlash")],
        [KeyboardButton(text="💎 VIP"), KeyboardButton(text="💰 Hisobim")],
        [KeyboardButton(text="➕ Pul kiritish"), KeyboardButton(text="📚 Qo'llanma")],
        [KeyboardButton(text="📢 Reklama va Homiylik")]
    ]
    if is_adm:
        rows.append([KeyboardButton(text="⚙️ Boshqarish")])
    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True)

def admin_reply_kb():
    return ReplyKeyboardMarkup(keyboard=[
        [KeyboardButton(text="✳️ Birlamchi sozlamalar")],
        [KeyboardButton(text="📊 Statistika"), KeyboardButton(text="✉️ Xabar yuborish")],
        [KeyboardButton(text="🎬 Kontent sozlash"), KeyboardButton(text="💳 Hamyonlar")],
        [KeyboardButton(text="👤 Foydalanuvchini boshqarish")],
        [KeyboardButton(text="📢 Kanallar"), KeyboardButton(text="📝 Matnlar")],
        [KeyboardButton(text="👑 Adminlar"), KeyboardButton(text="🤖 Bot holati")],
        [KeyboardButton(text="💾 Backup"), KeyboardButton(text="⬅️ Asosiy menyu")]
    ], resize_keyboard=True)

def cancel_kb():
    return ReplyKeyboardMarkup(keyboard=[[KeyboardButton(text="❌ Bekor qilish")]], resize_keyboard=True)

def search_menu_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📝 Nomi orqali", callback_data="srch:name"),
         InlineKeyboardButton(text="🆕 So'nggi yuklanganlar", callback_data="srch:latest")],
        [InlineKeyboardButton(text="🎭 Janr orqali", callback_data="srch:genre"),
         InlineKeyboardButton(text="🆔 Kod orqali", callback_data="srch:code")],
        [InlineKeyboardButton(text="🔥 Eng ko'p ko'rilgan", callback_data="srch:top"),
         InlineKeyboardButton(text="❤️ Saqlanganlar", callback_data="srch:favs")],
        [InlineKeyboardButton(text="📄 Barcha ro'yxat (.txt)", callback_data="srch:all_txt")]
    ])

def sub_kb(not_sub):
    rows = [[InlineKeyboardButton(text="➕ Obuna bo'lish", url=c[3])] for c in not_sub]
    rows.append([InlineKeyboardButton(text="✅ Tekshirish", callback_data="check_sub")])
    return InlineKeyboardMarkup(inline_keyboard=rows)

def type_label(ctype: str) -> str:
    if ctype == "series":
        return "📺 Serial"
    return "🎬 Kino"

# ================= TEKSHIRUVLAR =================
async def check_access(uid: int):
    is_adm = await db.is_admin(uid, config.OWNER_ID)
    if not is_adm:
        active = await db.get_setting("bot_active", "1")
        if active != "1":
            return False, "off", []
        if await db.is_banned(uid):
            return False, "ban", []
        if not await db.is_vip(uid):
            channels = await db.get_channels("required")
            not_sub = []
            for ch in channels:
                pk, ch_id, ch_type, ch_link, title = ch
                chat_target = int(ch_id) if ch_id.lstrip("-").isdigit() else ch_id
                try:
                    m = await bot.get_chat_member(chat_id=chat_target, user_id=uid)
                    if m.status in ("left", "kicked"):
                        not_sub.append(ch)
                except Exception:
                    not_sub.append(ch)
            if not_sub:
                return False, "sub", not_sub
    return True, "ok", []

@dp.chat_join_request()
async def on_req(update: ChatJoinRequest):
    await db.save_join_request(str(update.chat.id), update.from_user.id)

@dp.message(F.text == "❌ Bekor qilish")
async def cancel_all(msg: Message, state: FSMContext):
    await state.clear()
    is_adm = await db.is_admin(msg.from_user.id, config.OWNER_ID)
    await msg.answer("❌ Bekor qilindi.", reply_markup=admin_reply_kb() if is_adm else main_reply_kb(False))

# ================= START VA ASOSIY MENYU =================
@dp.message(CommandStart())
async def cmd_start(msg: Message, state: FSMContext):
    await state.clear()
    args = msg.text.split()
    ref_id = None
    open_id = None
    if len(args) > 1:
        p = args[1]
        if p.startswith("ref_") and p[4:].isdigit():
            ref_id = int(p[4:])
        elif p.isdigit():
            open_id = int(p)

    await db.add_user(msg.from_user.id, ref_id)
    ok, reason, not_sub = await check_access(msg.from_user.id)
    if not ok:
        if reason == "off":
            await msg.answer("🛠 Botda texnik ishlar olib borilmoqda. Birozdan so'ng urinib ko'ring.")
        elif reason == "ban":
            await msg.answer("🚫 Siz botdan bloklangansiz.")
        else:
            await msg.answer("❗ Botdan foydalanish uchun quyidagi kanallarga obuna bo'ling:", reply_markup=sub_kb(not_sub))
        return

    if open_id:
        await send_content_card(msg.from_user.id, open_id)
        return

    is_adm = await db.is_admin(msg.from_user.id, config.OWNER_ID)
    studio = await db.get_setting("studio_name", config.DEFAULT_STUDIO_NAME)
    raw = await db.get_setting("start_text")
    text = raw.format(name=msg.from_user.full_name, studio=studio)
    await msg.answer(text, reply_markup=main_reply_kb(is_adm))

@dp.callback_query(F.data == "check_sub")
async def cb_check(call: CallbackQuery):
    ok, reason, _ = await check_access(call.from_user.id)
    if not ok:
        await call.answer("❌ Hali barcha kanallarga obuna bo'lmadingiz!", show_alert=True)
        return
    is_adm = await db.is_admin(call.from_user.id, config.OWNER_ID)
    await call.message.delete()
    await call.message.answer("✅ Obuna tasdiqlandi! Endi botdan foydalanishingiz mumkin.", reply_markup=main_reply_kb(is_adm))

@dp.message(F.text == "⬅️ Asosiy menyu")
async def back_to_main(msg: Message, state: FSMContext):
    await state.clear()
    is_adm = await db.is_admin(msg.from_user.id, config.OWNER_ID)
    await msg.answer("🏠 Asosiy menyu:", reply_markup=main_reply_kb(is_adm))

# ================= KONTENT KARTASI =================
async def send_content_card(chat_id: int, cid: int):
    item = await db.get_content(cid)
    if not item:
        await bot.send_message(chat_id, f"😕 <b>{cid}</b> kodli kino / serial topilmadi.")
        return
    cid, nom, rasm, qismi, davlat, tili, yili, janri, qidiruv, ctype, likes, dislikes = item
    await db.inc_search(cid)
    me = await bot.get_me()
    share_link = f"https://t.me/{me.username}?start={cid}"
    caption = (
        f"{type_label(ctype)}: <b>{nom}</b>\n"
        f"🆔 Kod: <code>{cid}</code>\n"
        f"🎞 Qismlar: {qismi}\n"
        f"🌍 Davlat: {davlat} | 🗣 Til: {tili}\n"
        f"📅 Yil: {yili} | 🎭 Janr: {janri}\n"
        f"👁 Ko'rishlar: {qidiruv + 1}"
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

@dp.callback_query(F.data.startswith("open:"))
async def cb_open(call: CallbackQuery):
    await send_content_card(call.from_user.id, int(call.data.split(":")[1]))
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
    await call.answer("❤️ Saqlanganlarga qo'shildi!" if added else "💔 Saqlanganlardan o'chirildi.")

# ================= QIDIRUV BO'LIMI =================
@dp.message(F.text == "🔎 Kino / Serial izlash")
async def btn_search_menu(msg: Message):
    ok, reason, not_sub = await check_access(msg.from_user.id)
    if not ok:
        if reason == "sub":
            await msg.answer("❗ Kanallarga obuna bo'ling:", reply_markup=sub_kb(not_sub))
        return
    await msg.answer("🔎 Qidiruv turini tanlang:", reply_markup=search_menu_kb())

@dp.callback_query(F.data.startswith("srch:"))
async def cb_search_menu(call: CallbackQuery, state: FSMContext):
    mode = call.data.split(":")[1]
    if mode == "name":
        await state.set_state(SearchState.by_name)
        await call.message.answer("📝 Kino yoki serial nomini yozing:", reply_markup=cancel_kb())
    elif mode == "code":
        await state.set_state(SearchState.by_code)
        await call.message.answer("🆔 Kino yoki serial kodini yozing:", reply_markup=cancel_kb())
    elif mode == "genre":
        await state.set_state(SearchState.by_genre)
        await call.message.answer("🎭 Janr nomini yozing (masalan: Jangari, Drama, Komediya):", reply_markup=cancel_kb())
    elif mode == "latest":
        items = await db.get_latest_contents()
        if not items:
            await call.answer("Hozircha kontent yo'q.", show_alert=True)
            return
        rows = [[InlineKeyboardButton(text=f"{type_label(ct)} {n} ({y})", callback_data=f"open:{i}")] for i, n, y, _, ct in items]
        await call.message.answer("🆕 <b>So'nggi yuklanganlar:</b>", reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))
    elif mode == "top":
        items = await db.get_top_contents()
        if not items:
            await call.answer("Hozircha kontent yo'q.", show_alert=True)
            return
        rows = [[InlineKeyboardButton(text=f"{type_label(ct)} {n} ({y}) — 👁 {v}", callback_data=f"open:{i}")] for i, n, y, v, ct in items]
        await call.message.answer("🔥 <b>Eng ko'p ko'rilganlar:</b>", reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))
    elif mode == "favs":
        favs = await db.get_favorites(call.from_user.id)
        if not favs:
            await call.answer("Saqlanganlar bo'sh.", show_alert=True)
            return
        rows = [[InlineKeyboardButton(text=f"{type_label(ct)} {n} ({y})", callback_data=f"open:{i}")] for i, n, y, ct in favs]
        await call.message.answer("❤️ <b>Saqlanganlar:</b>", reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))
    elif mode == "all_txt":
        items = await db.get_all_contents()
        studio = await db.get_setting("studio_name", config.DEFAULT_STUDIO_NAME)
        lines = [f"{studio} — Barcha kinolar va seriallar ro'yxati ({len(items)} ta)\n"]
        for i, n, y, q, g, ct in items:
            lines.append(f"Kod: {i} | {n} ({y}) | Qism: {q} | Janr: {g}")
        data = "\n".join(lines).encode("utf-8")
        doc = BufferedInputFile(data, filename=f"{studio}_royxat_{call.from_user.id}.txt")
        await call.message.answer_document(doc, caption=f"🎬 Bazada mavjud <b>{len(items)} ta</b> kontent ro'yxati.")
    await call.answer()

@dp.message(SearchState.by_name, F.text)
async def do_search_name(msg: Message, state: FSMContext):
    await state.clear()
    is_adm = await db.is_admin(msg.from_user.id, config.OWNER_ID)
    res = await db.search_content(msg.text.strip())
    if not res:
        await msg.answer("😕 Hech narsa topilmadi.", reply_markup=main_reply_kb(is_adm))
        return
    rows = [[InlineKeyboardButton(text=f"{type_label(ct)} {n} ({y}) — {i}", callback_data=f"open:{i}")] for i, n, y, _, ct in res]
    await msg.answer("🔎 Qidiruv natijalari:", reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))
    await msg.answer("Yana izlash uchun menyudan foydalaning:", reply_markup=main_reply_kb(is_adm))

@dp.message(SearchState.by_code, F.text)
async def do_search_code(msg: Message, state: FSMContext):
    await state.clear()
    is_adm = await db.is_admin(msg.from_user.id, config.OWNER_ID)
    if msg.text.strip().isdigit():
        await send_content_card(msg.from_user.id, int(msg.text.strip()))
    else:
        await msg.answer("❗ Faqat raqam (kod) yuboring.")
    await msg.answer("🏠 Asosiy menyu:", reply_markup=main_reply_kb(is_adm))

@dp.message(SearchState.by_genre, F.text)
async def do_search_genre(msg: Message, state: FSMContext):
    await state.clear()
    is_adm = await db.is_admin(msg.from_user.id, config.OWNER_ID)
    res = await db.search_by_genre(msg.text.strip())
    if not res:
        await msg.answer("😕 Bu janr bo'yicha hech narsa topilmadi.", reply_markup=main_reply_kb(is_adm))
        return
    rows = [[InlineKeyboardButton(text=f"{type_label(ct)} {n} ({y}) — {i}", callback_data=f"open:{i}")] for i, n, y, _, ct in res]
    await msg.answer(f"🎭 <b>{msg.text}</b> janridagi kontentlar:", reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))
    await msg.answer("🏠 Asosiy menyu:", reply_markup=main_reply_kb(is_adm))

# ================= VIP, HISOBIM, PUL KIRITISH, QO'LLANMA =================
@dp.message(F.text == "💎 VIP")
async def btn_vip(msg: Message):
    cur = await db.get_setting("currency", "so'm")
    p30 = await db.get_setting("vip_price_30", "25000")
    p60 = await db.get_setting("vip_price_60", "50000")
    p90 = await db.get_setting("vip_price_90", "75000")
    text = (
        "💎 <b>VIP'ga ulanish</b>\n\n"
        "💎 <b>VIPda qanday imkoniyatlar bor?</b>\n"
        "• Hech qanday reklamalarsiz botdan foydalanasiz\n"
        "• Majburiy obunalik so'ralmaydi\n"
        "• Barcha kontentlarga tezkor kirish\n\n"
        "Kerakli tarifni tanlang (balansdan yechiladi):"
    )
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"30 kun — {p30} {cur}", callback_data=f"buy_vip:30:{p30}")],
        [InlineKeyboardButton(text=f"60 kun — {p60} {cur}", callback_data=f"buy_vip:60:{p60}")],
        [InlineKeyboardButton(text=f"90 kun — {p90} {cur}", callback_data=f"buy_vip:90:{p90}")]
    ])
    await msg.answer(text, reply_markup=kb)

@dp.callback_query(F.data.startswith("buy_vip:"))
async def cb_buy_vip(call: CallbackQuery):
    _, days_s, price_s = call.data.split(":")
    days, price = int(days_s), int(price_s)
    u = await db.get_user(call.from_user.id)
    bal = u[2] if u else 0
    cur = await db.get_setting("currency", "so'm")
    if bal < price:
        await call.answer(f"❌ Balansingizda mablag' yetarli emas! ({bal} / {price} {cur}). 'Pul kiritish' bo'limidan to'ldiring.", show_alert=True)
        return
    await db.change_balance(call.from_user.id, -price)
    until = await db.grant_vip(call.from_user.id, days)
    await call.message.edit_text(f"🎉 Tabriklaymiz! Sizga <b>{days} kunlik VIP</b> faollashtirildi.\n⏳ Amal qilish muddati: <b>{until}</b> gacha.")
    await call.answer("VIP faollashtirildi!", show_alert=True)

@dp.message(F.text == "💰 Hisobim")
async def btn_account(msg: Message):
    u = await db.get_user(msg.from_user.id)
    bal = u[2] if u else 0
    refs = u[3] if u else 0
    cur = await db.get_setting("currency", "so'm")
    vip_until = await db.get_vip_until(msg.from_user.id)
    vip_txt = f"Faol ({vip_until} gacha) ✅" if vip_until and await db.is_vip(msg.from_user.id) else "Yo'q ❌"
    me = await bot.get_me()
    ref_link = f"https://t.me/{me.username}?start=ref_{msg.from_user.id}"
    text = (
        f"👤 <b>Shaxsiy hisob</b>\n\n"
        f"#ID: <code>{msg.from_user.id}</code>\n"
        f"💰 Balans: <b>{bal} {cur}</b>\n"
        f"💎 VIP: <b>{vip_txt}</b>\n"
        f"👥 Taklif qilinganlar: <b>{refs} ta</b>\n\n"
        f"🔗 Referal havola:\n<code>{ref_link}</code>"
    )
    await msg.answer(text)

@dp.message(F.text == "➕ Pul kiritish")
async def btn_deposit(msg: Message, state: FSMContext):
    wallets = await db.get_wallets()
    if not wallets:
        await msg.answer("💳 Hozircha to'lov hamyonlari kiritilmagan.")
        return
    txt = "💳 <b>Hisobni to'ldirish uchun hamyonlar:</b>\n\n"
    for wid, name, num, owner in wallets:
        txt += f"• <b>{name}:</b> <code>{num}</code>\n  Egasi: {owner}\n\n"
    txt += "To'lov qilgach, <b>chek rasmini</b> shu yerga yuboring:"
    await state.set_state(DepositState.receipt)
    await msg.answer(txt, reply_markup=cancel_kb())

@dp.message(DepositState.receipt, F.photo)
async def handle_deposit_receipt(msg: Message, state: FSMContext):
    await state.clear()
    is_adm = await db.is_admin(msg.from_user.id, config.OWNER_ID)
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="➕ Balans qo'shish (25 000)", callback_data=f"dep_add:{msg.from_user.id}:25000"),
         InlineKeyboardButton(text="➕ 50 000", callback_data=f"dep_add:{msg.from_user.id}:50000")],
        [InlineKeyboardButton(text="❌ Rad etish", callback_data=f"dep_no:{msg.from_user.id}")]
    ])
    await bot.send_photo(
        config.OWNER_ID, msg.photo[-1].file_id,
        caption=f"💳 <b>Yangi to'lov cheki</b>\n👤 ID: <code>{msg.from_user.id}</code>\nIsm: {msg.from_user.full_name}",
        reply_markup=kb
    )
    await msg.answer("✅ Chek adminga yuborildi! Tasdiqlangach hisobingizga tushadi.", reply_markup=main_reply_kb(is_adm))

@dp.callback_query(F.data.startswith("dep_add:"))
async def cb_dep_add(call: CallbackQuery):
    _, uid_s, amt_s = call.data.split(":")
    uid, amt = int(uid_s), int(amt_s)
    await db.change_balance(uid, amt)
    cur = await db.get_setting("currency", "so'm")
    await call.message.edit_caption(caption=call.message.caption + f"\n\n✅ +{amt} {cur} QO'SHILDI")
    try:
        await bot.send_message(uid, f"🎉 Hisobingizga <b>{amt} {cur}</b> qo'shildi!")
    except Exception:
        pass
    await call.answer("Balans qo'shildi!")

@dp.callback_query(F.data.startswith("dep_no:"))
async def cb_dep_no(call: CallbackQuery):
    await call.message.edit_caption(caption=call.message.caption + "\n\n❌ RAD ETILDI")
    await call.answer("Rad etildi.")

@dp.message(F.text == "📚 Qo'llanma")
async def btn_guide(msg: Message):
    await msg.answer(await db.get_setting("guide_text"))

@dp.message(F.text == "📢 Reklama va Homiylik")
async def btn_ads(msg: Message):
    sponsors = await db.get_channels("sponsor")
    txt = await db.get_setting("ads_text")
    if sponsors:
        kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=f"📢 {s[4]}", url=s[3])] for s in sponsors])
        await msg.answer(txt, reply_markup=kb)
    else:
        await msg.answer(txt)

# ================= ADMIN PANEL =================
@dp.message(Command("admin"))
@dp.message(F.text == "⚙️ Boshqarish")
async def open_admin_panel(msg: Message):
    if not await db.is_admin(msg.from_user.id, config.OWNER_ID):
        return
    await msg.answer("🛠 <b>FORTIS Admin paneliga xush kelibsiz!</b>", reply_markup=admin_reply_kb())

# --- 1. Birlamchi sozlamalar ---
@dp.message(F.text == "✳️ Birlamchi sozlamalar")
async def adm_settings(msg: Message):
    if not await db.is_admin(msg.from_user.id, config.OWNER_ID):
        return
    cur = await db.get_setting("currency")
    p30 = await db.get_setting("vip_price_30")
    p60 = await db.get_setting("vip_price_60")
    p90 = await db.get_setting("vip_price_90")
    st = await db.get_setting("studio_name")
    txt = (
        f"✳️ <b>Hozirgi birlamchi sozlamalar:</b>\n\n"
        f"1. Valyuta: <b>{cur}</b>\n"
        f"2. VIP (30 kun): <b>{p30}</b>\n"
        f"3. VIP (60 kun): <b>{p60}</b>\n"
        f"4. VIP (90 kun): <b>{p90}</b>\n"
        f"5. Studia nomi: <b>{st}</b>"
    )
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="1. Valyuta", callback_data="set:currency"),
         InlineKeyboardButton(text="5. Studia nomi", callback_data="set:studio_name")],
        [InlineKeyboardButton(text="2. VIP 30", callback_data="set:vip_price_30"),
         InlineKeyboardButton(text="3. VIP 60", callback_data="set:vip_price_60"),
         InlineKeyboardButton(text="4. VIP 90", callback_data="set:vip_price_90")]
    ])
    await msg.answer(txt, reply_markup=kb)

# --- 2. Matnlar ---
@dp.message(F.text == "📝 Matnlar")
async def adm_texts(msg: Message):
    if not await db.is_admin(msg.from_user.id, config.OWNER_ID):
        return
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="👋 /start matni", callback_data="set:start_text")],
        [InlineKeyboardButton(text="📚 Qo'llanma matni", callback_data="set:guide_text")],
        [InlineKeyboardButton(text="📢 Reklama / Homiylik matni", callback_data="set:ads_text")]
    ])
    await msg.answer("📝 Qaysi matnni tahrirlamoqchisiz?", reply_markup=kb)

@dp.callback_query(F.data.startswith("set:"))
async def cb_set_key(call: CallbackQuery, state: FSMContext):
    key = call.data.split(":")[1]
    await state.update_data(key=key)
    await state.set_state(SettingEdit.value)
    await call.message.answer(f"✏️ <b>{key}</b> uchun yangi qiymatni yuboring:", reply_markup=cancel_kb())
    await call.answer()

@dp.message(SettingEdit.value, F.text)
async def save_setting_val(msg: Message, state: FSMContext):
    d = await state.get_data()
    await db.set_setting(d["key"], msg.text)
    await state.clear()
    await msg.answer("✅ Sozlama saqlandi!", reply_markup=admin_reply_kb())

# --- 3. Bot holati ---
@dp.message(F.text == "🤖 Bot holati")
async def adm_bot_status(msg: Message):
    if not await db.is_admin(msg.from_user.id, config.OWNER_ID):
        return
    active = await db.get_setting("bot_active", "1") == "1"
    txt = f"🤖 Hozirgi holat: <b>{'Yoqilgan ✅' if active else 'O‘chirilgan 🔴'}</b>"
    kb = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="🔴 O'chirish" if active else "🟢 Yoqish", callback_data="toggle_bot")
    ]])
    await msg.answer(txt, reply_markup=kb)

@dp.callback_query(F.data == "toggle_bot")
async def cb_toggle_bot(call: CallbackQuery):
    active = await db.get_setting("bot_active", "1") == "1"
    new_val = "0" if active else "1"
    await db.set_setting("bot_active", new_val)
    await call.message.edit_text(
        f"🤖 Hozirgi holat: <b>{'Yoqilgan ✅' if new_val == '1' else 'O‘chirilgan 🔴'}</b>",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text="🔴 O'chirish" if new_val == "1" else "🟢 Yoqish", callback_data="toggle_bot")
        ]])
    )
    await call.answer("O'zgartirildi!")

# --- 4. Adminlar ---
@dp.message(F.text == "👑 Adminlar")
async def adm_admins_menu(msg: Message):
    if not await db.is_admin(msg.from_user.id, config.OWNER_ID):
        return
    adms = await db.get_admins()
    txt = f"👑 <b>Adminlar:</b>\n• Egasi: <code>{config.OWNER_ID}</code>\n"
    rows = []
    for uid in adms:
        txt += f"• <code>{uid}</code>\n"
        rows.append([InlineKeyboardButton(text=f"❌ {uid} ni o'chirish", callback_data=f"dadm:{uid}")])
    rows.append([InlineKeyboardButton(text="➕ Yangi admin qo'shish", callback_data="add_adm")])
    await msg.answer(txt, reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))

@dp.callback_query(F.data == "add_adm")
async def cb_add_adm(call: CallbackQuery, state: FSMContext):
    await state.set_state(AdminAdd.user_id)
    await call.message.answer("👤 Yangi admin Telegram ID sini yuboring:", reply_markup=cancel_kb())
    await call.answer()

@dp.message(AdminAdd.user_id, F.text)
async def do_add_adm(msg: Message, state: FSMContext):
    if msg.text.isdigit():
        await db.set_admin(int(msg.text), True)
    await state.clear()
    await msg.answer("✅ Admin qo'shildi!", reply_markup=admin_reply_kb())

@dp.callback_query(F.data.startswith("dadm:"))
async def cb_del_adm(call: CallbackQuery):
    await db.set_admin(int(call.data.split(":")[1]), False)
    await call.answer("O'chirildi!", show_alert=True)
    await call.message.delete()

# --- 5. Kontent sozlash (Kino / Serial) ---
@dp.message(F.text == "🎬 Kontent sozlash")
async def adm_content_menu(msg: Message):
    if not await db.is_admin(msg.from_user.id, config.OWNER_ID):
        return
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🎬 Kino qo'shish", callback_data="addc:movie"),
         InlineKeyboardButton(text="📺 Serial qo'shish", callback_data="addc:series")],
        [InlineKeyboardButton(text="➕ Qism/Video qo'shish", callback_data="adm_add_ep")],
        [InlineKeyboardButton(text="✏️ Tahrirlash", callback_data="adm_edit_c"),
         InlineKeyboardButton(text="🗑 O'chirish", callback_data="adm_del_c")]
    ])
    await msg.answer("🎬 Quyidagilardan birini tanlang:", reply_markup=kb)

@dp.callback_query(F.data.startswith("addc:"))
async def cb_addc(call: CallbackQuery, state: FSMContext):
    ctype = call.data.split(":")[1]
    await state.update_data(ctype=ctype)
    await state.set_state(AddContent.nom)
    await call.message.answer(f"📝 {type_label(ctype)} nomini yozing:", reply_markup=cancel_kb())
    await call.answer()

@dp.message(AddContent.nom, F.text)
async def ac_nom(msg: Message, state: FSMContext):
    await state.update_data(nom=msg.text)
    await state.set_state(AddContent.rasm)
    await msg.answer("🖼 Poster (muqova) rasmini yuboring:")

@dp.message(AddContent.rasm, F.photo)
async def ac_rasm(msg: Message, state: FSMContext):
    await state.update_data(rasm=msg.photo[-1].file_id)
    await state.set_state(AddContent.qismi)
    await msg.answer("🎞 Qismlar sonini yozing (kino bo'lsa 1):")

@dp.message(AddContent.qismi, F.text)
async def ac_qismi(msg: Message, state: FSMContext):
    await state.update_data(qismi=msg.text)
    await state.set_state(AddContent.davlat)
    await msg.answer("🌍 Davlatini yozing:")

@dp.message(AddContent.davlat, F.text)
async def ac_davlat(msg: Message, state: FSMContext):
    await state.update_data(davlat=msg.text)
    await state.set_state(AddContent.tili)
    await msg.answer("🗣 Tilini yozing:")

@dp.message(AddContent.tili, F.text)
async def ac_tili(msg: Message, state: FSMContext):
    await state.update_data(tili=msg.text)
    await state.set_state(AddContent.yili)
    await msg.answer("📅 Yilini yozing:")

@dp.message(AddContent.yili, F.text)
async def ac_yili(msg: Message, state: FSMContext):
    await state.update_data(yili=msg.text)
    await state.set_state(AddContent.janri)
    await msg.answer("🎭 Janrini yozing:")

@dp.message(AddContent.janri, F.text)
async def ac_janri(msg: Message, state: FSMContext):
    d = await state.get_data()
    cid = await db.add_content(d["nom"], d["rasm"], d["qismi"], d["davlat"], d["tili"], d["yili"], msg.text, d["ctype"])
    await state.clear()
    await msg.answer(f"✅ <b>{d['nom']}</b> qo'shildi!\n🆔 Kodi: <code>{cid}</code>\nEndi qism/video qo'shishingiz mumkin.", reply_markup=admin_reply_kb())

# Qism qo'shish
@dp.callback_query(F.data == "adm_add_ep")
async def cb_ep_start(call: CallbackQuery, state: FSMContext):
    await state.set_state(AddEpisode.cid)
    await call.message.answer("🆔 Kontent kodini yozing:", reply_markup=cancel_kb())
    await call.answer()

@dp.message(AddEpisode.cid, F.text)
async def ep_cid_s(msg: Message, state: FSMContext):
    if not msg.text.isdigit():
        return
    await state.update_data(cid=int(msg.text))
    await state.set_state(AddEpisode.qism)
    await msg.answer("🔢 Qism raqamini yozing (kino bo'lsa 1):")

@dp.message(AddEpisode.qism, F.text)
async def ep_q_s(msg: Message, state: FSMContext):
    await state.update_data(qism=msg.text.strip())
    await state.set_state(AddEpisode.video)
    await msg.answer("🎬 Videoni yuboring:")

@dp.message(AddEpisode.video, F.video)
async def ep_v_s(msg: Message, state: FSMContext):
    d = await state.get_data()
    await db.add_episode(d["cid"], msg.video.file_id, d["qism"])
    await state.clear()
    await msg.answer(f"✅ {d['cid']} kodiga <b>{d['qism']}-qism</b> qo'shildi!", reply_markup=admin_reply_kb())

# Tahrirlash
@dp.callback_query(F.data == "adm_edit_c")
async def cb_edit_start(call: CallbackQuery, state: FSMContext):
    await state.set_state(EditContent.cid)
    await call.message.answer("✏️ Tahrirlamoqchi bo'lgan kontent kodini yozing:", reply_markup=cancel_kb())
    await call.answer()

@dp.message(EditContent.cid, F.text)
async def edit_cid_s(msg: Message, state: FSMContext):
    if not msg.text.isdigit():
        return
    cid = int(msg.text)
    if not await db.get_content(cid):
        await msg.answer("❌ Bunday kod topilmadi.")
        return
    await state.update_data(cid=cid)
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Nomi", callback_data="ef:nom"), InlineKeyboardButton(text="Qismi", callback_data="ef:qismi")],
        [InlineKeyboardButton(text="Davlat", callback_data="ef:davlat"), InlineKeyboardButton(text="Til", callback_data="ef:tili")],
        [InlineKeyboardButton(text="Yil", callback_data="ef:yili"), InlineKeyboardButton(text="Janr", callback_data="ef:janri")]
    ])
    await state.set_state(EditContent.field)
    await msg.answer("Qaysi ma'lumotni o'zgartirasiz?", reply_markup=kb)

@dp.callback_query(EditContent.field, F.data.startswith("ef:"))
async def cb_edit_field(call: CallbackQuery, state: FSMContext):
    field = call.data.split(":")[1]
    await state.update_data(field=field)
    await state.set_state(EditContent.value)
    await call.message.answer(f"✏️ Yangi <b>{field}</b> qiymatini yuboring:")
    await call.answer()

@dp.message(EditContent.value, F.text)
async def edit_val_s(msg: Message, state: FSMContext):
    d = await state.get_data()
    await db.update_content_field(d["cid"], d["field"], msg.text)
    await state.clear()
    await msg.answer("✅ Yangilandi!", reply_markup=admin_reply_kb())

# O'chirish
@dp.callback_query(F.data == "adm_del_c")
async def cb_del_start(call: CallbackQuery, state: FSMContext):
    await state.set_state(DelContent.cid)
    await call.message.answer("🗑 O'chirmoqchi bo'lgan kontent kodini yozing:", reply_markup=cancel_kb())
    await call.answer()

@dp.message(DelContent.cid, F.text)
async def del_c_do(msg: Message, state: FSMContext):
    if msg.text.isdigit():
        ok = await db.delete_content(int(msg.text))
        await msg.answer("✅ O'chirildi!" if ok else "❌ Topilmadi.", reply_markup=admin_reply_kb())
    await state.clear()

# --- 6. Foydalanuvchini boshqarish (Kengaytirilgan) ---
@dp.message(F.text == "👤 Foydalanuvchini boshqarish")
async def adm_user_mgr(msg: Message, state: FSMContext):
    if not await db.is_admin(msg.from_user.id, config.OWNER_ID):
        return
    await state.clear()
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔎 ID orqali topish", callback_data="um_find")],
        [InlineKeyboardButton(text="🚫 Qora ro'yxat (Bloklanganlar)", callback_data="um_blacklist")]
    ])
    await msg.answer("👤 <b>Foydalanuvchini boshqarish:</b>", reply_markup=kb)

@dp.callback_query(F.data == "um_find")
async def cb_um_find(call: CallbackQuery, state: FSMContext):
    await state.set_state(UserManage.user_id)
    await call.message.answer("👤 Foydalanuvchi Telegram ID sini yuboring:", reply_markup=cancel_kb())
    await call.answer()

@dp.callback_query(F.data == "um_blacklist")
async def cb_um_blacklist(call: CallbackQuery):
    busers = await db.get_banned_users()
    if not busers:
        await call.answer("✅ Hozircha bloklangan foydalanuvchilar yo'q!", show_alert=True)
        return
    rows = []
    for uid, until, reason in busers[:30]:
        muddat = until[:10] if until else "Umrbod"
        rows.append([InlineKeyboardButton(text=f"🔓 {uid} ({muddat})", callback_data=f"uunban:{uid}")])
    await call.message.answer("🚫 <b>Bloklanganlar ro'yxati</b> (ochish uchun ustiga bosing):", reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))
    await call.answer()

async def send_user_card(target_msg: Message, uid: int):
    u = await db.get_user(uid)
    if not u:
        await target_msg.answer("❌ Bunday foydalanuvchi bazada yo'q.", reply_markup=admin_reply_kb())
        return
    _, status, bal, refs, banned, sana = u
    cur = await db.get_setting("currency", "so'm")
    vip_until = await db.get_vip_until(uid)
    vip_txt = f"Faol ({vip_until} gacha) ✅" if vip_until and await db.is_vip(uid) else "Yo'q ❌"
    ban_info = await db.get_ban_info(uid)
    if ban_info and ban_info[0] == 1:
        b_until = ban_info[1][:10] if ban_info[1] else "Umrbod"
        b_reason = ban_info[2] or "Ko'rsatilmagan"
        ban_txt = f"Ha 🚫 ({b_until})\nSabab: <i>{b_reason}</i>"
    else:
        ban_txt = "Yo‘q ✅"
    txt = (
        f"👤 <b>Foydalanuvchi kartasi</b>\n\n"
        f"🆔 ID: <code>{uid}</code>\n"
        f"📌 Status: <b>{status}</b>\n"
        f"💰 Balans: <b>{bal} {cur}</b>\n"
        f"💎 VIP: <b>{vip_txt}</b>\n"
        f"👥 Referallar: <b>{refs}</b>\n"
        f"🚫 Bloklangan: {ban_txt}"
    )
    rows = [
        [InlineKeyboardButton(text="➕ Balans +/-", callback_data=f"ubal:{uid}"),
         InlineKeyboardButton(text="✉️ Xabar yozish", callback_data=f"udm:{uid}")],
        [InlineKeyboardButton(text="💎 VIP 30k", callback_data=f"uvip:{uid}:30"),
         InlineKeyboardButton(text="💎 VIP 90k", callback_data=f"uvip:{uid}:90"),
         InlineKeyboardButton(text="❌ VIP olish", callback_data=f"uvip:{uid}:0")],
    ]
    if ban_info and ban_info[0] == 1:
        rows.append([InlineKeyboardButton(text="🔓 Blokdan ochish", callback_data=f"uunban:{uid}")])
    else:
        rows.append([InlineKeyboardButton(text="🚫 Bloklash / Botdan chiqarish", callback_data=f"ubanmenu:{uid}")])
    rows.append([InlineKeyboardButton(text="🗑 To'liq o'chirish (Reset)", callback_data=f"udel:{uid}")])
    await target_msg.answer(txt, reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))

@dp.message(UserManage.user_id, F.text)
async def um_show(msg: Message, state: FSMContext):
    if not msg.text.isdigit():
        return
    uid = int(msg.text)
    await state.clear()
    await send_user_card(msg, uid)
    await msg.answer("Admin panel:", reply_markup=admin_reply_kb())

@dp.callback_query(F.data.startswith("ubanmenu:"))
async def cb_ubanmenu(call: CallbackQuery):
    uid = int(call.data.split(":")[1])
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="1 kun", callback_data=f"uban:{uid}:1"),
         InlineKeyboardButton(text="7 kun", callback_data=f"uban:{uid}:7")],
        [InlineKeyboardButton(text="30 kun", callback_data=f"uban:{uid}:30"),
         InlineKeyboardButton(text="Umrbod", callback_data=f"uban:{uid}:0")]
    ])
    await call.message.answer(f"⏳ <code>{uid}</code> uchun bloklash muddatini tanlang:", reply_markup=kb)
    await call.answer()

@dp.callback_query(F.data.startswith("uban:"))
async def cb_uban(call: CallbackQuery, state: FSMContext):
    _, uid_s, days_s = call.data.split(":")
    uid = int(uid_s)
    days = int(days_s) if int(days_s) > 0 else None
    await state.update_data(ban_uid=uid, ban_days=days)
    await state.set_state(UserManage.ban_reason)
    await call.message.answer(
        "📝 Bloklash sababini yozing (sababsiz bloklash uchun <code>-</code> yuboring):",
        reply_markup=cancel_kb()
    )
    await call.answer()

@dp.message(UserManage.ban_reason, F.text)
async def um_ban_finish(msg: Message, state: FSMContext):
    d = await state.get_data()
    uid = d["ban_uid"]
    days = d["ban_days"]
    reason = None if msg.text.strip() == "-" else msg.text.strip()
    await db.set_ban(uid, True, days=days, reason=reason)
    muddat = f"{days} kun" if days else "Umrbod"
    try:
        r_txt = f"\nSabab: <i>{reason}</i>" if reason else ""
        await bot.send_message(
            uid,
            f"🚫 <b>Siz botdan bloklandingiz va chiqarib yuborildingiz!</b>\n⏳ Muddat: <b>{muddat}</b>{r_txt}",
            reply_markup=ReplyKeyboardRemove()
        )
    except Exception:
        pass
    await state.clear()
    await msg.answer(f"✅ <code>{uid}</code> bloklandi ({muddat}) va xabar yuborildi!", reply_markup=admin_reply_kb())

@dp.callback_query(F.data.startswith("uunban:"))
async def cb_uunban(call: CallbackQuery):
    uid = int(call.data.split(":")[1])
    await db.set_ban(uid, False)
    try:
        await bot.send_message(
            uid,
            "✅ <b>Siz blokdan chiqarildingiz!</b>\nEndi botdan qayta foydalanishingiz mumkin.",
            reply_markup=main_reply_kb(False)
        )
    except Exception:
        pass
    await call.answer("Blokdan ochildi!", show_alert=True)
    await call.message.delete()

@dp.callback_query(F.data.startswith("uvip:"))
async def cb_uvip(call: CallbackQuery):
    _, uid_s, days_s = call.data.split(":")
    uid, days = int(uid_s), int(days_s)
    if days == 0:
        await db.revoke_vip(uid)
        await call.answer("VIP bekor qilindi!", show_alert=True)
    else:
        until = await db.grant_vip(uid, days)
        try:
            await bot.send_message(uid, f"🎉 Sizga admin tomonidan <b>{days} kunlik VIP</b> berildi! ({until} gacha)")
        except Exception:
            pass
        await call.answer(f"{days} kunlik VIP berildi!", show_alert=True)

@dp.callback_query(F.data.startswith("udm:"))
async def cb_udm(call: CallbackQuery, state: FSMContext):
    uid = int(call.data.split(":")[1])
    await state.update_data(dm_uid=uid)
    await state.set_state(UserManage.dm_text)
    await call.message.answer(f"✉️ <code>{uid}</code> ga yuboriladigan xabar matnini yozing:", reply_markup=cancel_kb())
    await call.answer()

@dp.message(UserManage.dm_text, F.text)
async def um_dm_send(msg: Message, state: FSMContext):
    d = await state.get_data()
    uid = d["dm_uid"]
    try:
        await bot.send_message(uid, f"📩 <b>Admin xabari:</b>\n\n{msg.text}")
        await msg.answer("✅ Xabar yuborildi!", reply_markup=admin_reply_kb())
    except Exception:
        await msg.answer("❌ Xabar yuborib bo'lmadi (foydalanuvchi botni bloklagan bo'lishi mumkin).", reply_markup=admin_reply_kb())
    await state.clear()

@dp.callback_query(F.data.startswith("udel:"))
async def cb_udel(call: CallbackQuery):
    uid = int(call.data.split(":")[1])
    await db.delete_user_full(uid)
    try:
        await bot.send_message(uid, "🗑 Sizning akkauntingiz bot bazasidan tozalandi.", reply_markup=ReplyKeyboardRemove())
    except Exception:
        pass
    await call.answer("Bazadan to'liq o'chirildi!", show_alert=True)
    await call.message.delete()

@dp.callback_query(F.data.startswith("ubal:"))
async def cb_ubal(call: CallbackQuery, state: FSMContext):
    await state.update_data(uid=int(call.data.split(":")[1]))
    await state.set_state(UserManage.balance_amount)
    await call.message.answer("💰 Summani yozing (ayirish uchun minus bilan, masalan: -5000):", reply_markup=cancel_kb())
    await call.answer()

@dp.message(UserManage.balance_amount, F.text)
async def um_bal_do(msg: Message, state: FSMContext):
    d = await state.get_data()
    try:
        amt = int(msg.text.strip())
        await db.change_balance(d["uid"], amt)
        await msg.answer("✅ Balans yangilandi!", reply_markup=admin_reply_kb())
    except ValueError:
        await msg.answer("❌ Faqat son kiriting.", reply_markup=admin_reply_kb())
    await state.clear()

# --- 7. Kanallar ---
@dp.message(F.text == "📢 Kanallar")
async def adm_channels_menu(msg: Message):
    if not await db.is_admin(msg.from_user.id, config.OWNER_ID):
        return
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔒 Majburiy obunalar", callback_data="chlist:required")],
        [InlineKeyboardButton(text="📌 Qo'shimcha (homiy) kanallar", callback_data="chlist:sponsor")],
        [InlineKeyboardButton(text="➕ Kanal qo'shish", callback_data="ch_add")]
    ])
    await msg.answer("📢 Quyidagilardan birini tanlang:", reply_markup=kb)

@dp.callback_query(F.data.startswith("chlist:"))
async def cb_chlist(call: CallbackQuery):
    ct = call.data.split(":")[1]
    chs = await db.get_channels(ct)
    if not chs:
        await call.answer("Kanallar yo'q.", show_alert=True)
        return
    rows = [[InlineKeyboardButton(text=f"❌ {c[4]} ({c[2]})", callback_data=f"dch:{c[0]}")] for c in chs]
    await call.message.answer("O'chirish uchun kanal ustiga bosing:", reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))
    await call.answer()

@dp.callback_query(F.data.startswith("dch:"))
async def cb_dch(call: CallbackQuery):
    await db.delete_channel(int(call.data.split(":")[1]))
    await call.answer("O'chirildi!", show_alert=True)
    await call.message.delete()

@dp.callback_query(F.data == "ch_add")
async def cb_ch_add(call: CallbackQuery, state: FSMContext):
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔒 Majburiy obuna kanali", callback_data="chtype:public")],
        [InlineKeyboardButton(text="📌 Homiy (sponsor) kanal", callback_data="chtype:sponsor")]
    ])
    await call.message.answer("Kanal turini tanlang:", reply_markup=kb)
    await call.answer()

@dp.callback_query(F.data.startswith("chtype:"))
async def cb_chtype(call: CallbackQuery, state: FSMContext):
    ctype = call.data.split(":")[1]
    await state.update_data(ctype=ctype)
    if ctype == "public":
        await state.set_state(ChannelAdd.channel_id)
        await call.message.answer(
            "📢 Avval botni kanalga <b>admin</b> qiling.\n"
            "So'ngra kanal <b>@username</b> sini yoki <b>ID</b> sini yuboring (masalan: <code>@kanalim</code>):",
            reply_markup=cancel_kb()
        )
    else:
        await state.set_state(ChannelAdd.title)
        await call.message.answer("📝 Homiy kanal nomini yozing:", reply_markup=cancel_kb())
    await call.answer()

@dp.message(ChannelAdd.title, F.text)
async def cha_title(msg: Message, state: FSMContext):
    await state.update_data(title=msg.text)
    await state.set_state(ChannelAdd.channel_id)
    await msg.answer("🆔 Kanal ID yoki @username sini yozing:")

@dp.message(ChannelAdd.channel_id, F.text)
async def cha_id(msg: Message, state: FSMContext):
    cid_raw = msg.text.strip()
    d = await state.get_data()
    ctype = d.get("ctype", "public")

    if ctype == "public":
        chat_target = int(cid_raw) if cid_raw.lstrip("-").isdigit() else cid_raw
        try:
            me = await bot.get_me()
            member = await bot.get_chat_member(chat_id=chat_target, user_id=me.id)
            if member.status not in ("administrator", "creator"):
                await msg.answer(
                    "❌ Bot bu kanalda <b>admin emas</b>!\n"
                    "Botni kanalga admin qilib, qayta yuboring:"
                )
                return
            chat_info = await bot.get_chat(chat_target)
            real_id = str(chat_info.id)
            title = chat_info.title or "Kanal"
            if chat_info.username:
                auto_link = f"https://t.me/{chat_info.username}"
                await db.add_channel(real_id, "public", auto_link, title)
                await state.clear()
                await msg.answer(
                    f"✅ <b>{title}</b> majburiy obunaga qo'shildi!\n"
                    f"🔗 Havola: {auto_link}",
                    reply_markup=admin_reply_kb()
                )
                return
            await state.update_data(cid=real_id, title=title)
            await state.set_state(ChannelAdd.link)
            await msg.answer("🔗 Yopiq kanal ekan. Qo'shilish havolasini yuboring (https://t.me/+...):")
            return
        except Exception:
            await msg.answer(
                "❌ Kanal topilmadi yoki bot admin emas!\n"
                "To'g'ri <code>@username</code> yoki <code>-100...</code> ID yuboring:"
            )
            return
    else:
        await state.update_data(cid=cid_raw)
        await state.set_state(ChannelAdd.link)
        await msg.answer("🔗 Kanal havolasini yuboring (https://t.me/...):")

@dp.message(ChannelAdd.link, F.text)
async def cha_link(msg: Message, state: FSMContext):
    d = await state.get_data()
    await db.add_channel(d["cid"], d["ctype"], msg.text.strip(), d["title"])
    await state.clear()
    await msg.answer("✅ Kanal qo'shildi!", reply_markup=admin_reply_kb())

# --- 8. Hamyonlar ---
@dp.message(F.text == "💳 Hamyonlar")
async def adm_wallets(msg: Message):
    if not await db.is_admin(msg.from_user.id, config.OWNER_ID):
        return
    ws = await db.get_wallets()
    rows = [[InlineKeyboardButton(text=f"❌ {w[1]}: {w[2]}", callback_data=f"dw:{w[0]}")] for w in ws]
    rows.append([InlineKeyboardButton(text="➕ Hamyon qo'shish", callback_data="add_w")])
    await msg.answer("💳 <b>Hamyonlar</b> (o'chirish uchun bosing):", reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))

@dp.callback_query(F.data.startswith("dw:"))
async def cb_dw(call: CallbackQuery):
    await db.delete_wallet(int(call.data.split(":")[1]))
    await call.answer("O'chirildi!", show_alert=True)
    await call.message.delete()

@dp.callback_query(F.data == "add_w")
async def cb_add_w(call: CallbackQuery, state: FSMContext):
    await state.set_state(WalletAdd.name)
    await call.message.answer("💳 Karta/hamyon nomi (masalan: Uzcard, Humo, Click):", reply_markup=cancel_kb())
    await call.answer()

@dp.message(WalletAdd.name, F.text)
async def wa_name(msg: Message, state: FSMContext):
    await state.update_data(name=msg.text)
    await state.set_state(WalletAdd.number)
    await msg.answer("🔢 Karta raqamini yuboring:")

@dp.message(WalletAdd.number, F.text)
async def wa_num(msg: Message, state: FSMContext):
    await state.update_data(number=msg.text.strip())
    await state.set_state(WalletAdd.owner)
    await msg.answer("👤 Karta egasi (Ism Familiya):")

@dp.message(WalletAdd.owner, F.text)
async def wa_own(msg: Message, state: FSMContext):
    d = await state.get_data()
    await db.add_wallet(d["name"], d["number"], msg.text)
    await state.clear()
    await msg.answer("✅ Hamyon qo'shildi!", reply_markup=admin_reply_kb())

# --- 9. Tugmali reklama / Xabar yuborish ---
def build_ad_kb(buttons_rows: list) -> InlineKeyboardMarkup:
    kb = []
    for row in buttons_rows:
        kb.append([InlineKeyboardButton(text=b["text"], url=b["url"]) for b in row])
    kb.append([InlineKeyboardButton(text="➕ Yangi qator", callback_data="ad_new_row"),
               InlineKeyboardButton(text="➕ Shu qatorga", callback_data="ad_same_row")])
    kb.append([InlineKeyboardButton(text="🧹 Tozalash", callback_data="ad_clear")])
    kb.append([InlineKeyboardButton(text="🚀 Yuborish", callback_data="ad_send")])
    return InlineKeyboardMarkup(inline_keyboard=kb)

@dp.message(F.text == "✉️ Xabar yuborish")
async def adm_ad_start(msg: Message, state: FSMContext):
    if not await db.is_admin(msg.from_user.id, config.OWNER_ID):
        return
    await state.set_state(AdBuilder.post)
    await state.update_data(buttons=[])
    await msg.answer("📣 Reklama postini yuboring (matn, rasm, video):", reply_markup=cancel_kb())

@dp.message(AdBuilder.post)
async def adm_ad_post(msg: Message, state: FSMContext):
    await state.update_data(from_chat_id=msg.chat.id, msg_id=msg.message_id, buttons=[])
    await state.set_state(AdBuilder.menu)
    await msg.answer("👇 Tugma qo'shing yoki yuboring:", reply_markup=build_ad_kb([]))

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
    await msg.answer("✅ Tugma qo'shildi!", reply_markup=build_ad_kb(btns))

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
    await call.message.answer(f"🚀 {sent} / {len(users)} foydalanuvchiga yuborildi!", reply_markup=admin_reply_kb())
    await call.answer()

# --- 10. Statistika va Backup ---
@dp.message(F.text == "📊 Statistika")
async def adm_stats(msg: Message):
    if not await db.is_admin(msg.from_user.id, config.OWNER_ID):
        return
    u, vips, m, s, e, v = await db.get_stats()
    txt = (
        f"📊 <b>FORTIS Statistika</b>\n\n"
        f"👥 Foydalanuvchilar: <b>{u}</b>\n"
        f"💎 VIP obunachilar: <b>{vips}</b>\n"
        f"🎬 Kinolar: <b>{m}</b>\n"
        f"📺 Seriallar: <b>{s}</b>\n"
        f"🎞 Videolar/Qismlar: <b>{e}</b>\n"
        f"👁 Jami ko'rishlar: <b>{v}</b>"
    )
    await msg.answer(txt)

@dp.message(F.text == "💾 Backup")
async def adm_backup(msg: Message):
    if not await db.is_admin(msg.from_user.id, config.OWNER_ID):
        return
    if os.path.exists(db.DB_NAME):
        target = config.BACKUP_CHANNEL_ID or msg.from_user.id
        await bot.send_document(target, FSInputFile(db.DB_NAME), caption="💾 FORTIS PRO baza zaxirasi")
        if target != msg.from_user.id:
            await msg.answer("✅ Backup kanalga yuborildi!")
    else:
        await msg.answer("❌ Baza fayli topilmadi.")

# ================= TEZKOR QIDIRUV (KOD / NOM) =================
@dp.message(F.text)
async def quick_search(msg: Message):
    ok, reason, not_sub = await check_access(msg.from_user.id)
    if not ok:
        if reason == "sub":
            await msg.answer("❗ Kanallarga obuna bo'ling:", reply_markup=sub_kb(not_sub))
        return
    t = msg.text.strip()
    if t.isdigit():
        await send_content_card(msg.from_user.id, int(t))
        return
    res = await db.search_content(t)
    if not res:
        await msg.answer("😕 Hech narsa topilmadi.")
        return
    rows = [[InlineKeyboardButton(text=f"{type_label(ct)} {n} ({y}) — {i}", callback_data=f"open:{i}")] for i, n, y, _, ct in res]
    await msg.answer("🔎 Natijalar:", reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))

async def main():
    await db.init_db()
    print("FORTIS PRO bot ishga tushdi...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    keep_alive()
    asyncio.run(main())
