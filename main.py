import asyncio, aiosqlite, os
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.types import Message, CallbackQuery
from flask import Flask
from threading import Thread

# --- НАСТРОЙКИ ---
TOKEN = "8874295002:AAG1LjCninGU731q-zhuIAKae2bC22PqRZY"
ADMIN_ID = 866169035 

bot = Bot(token=TOKEN)
dp = Dispatcher(storage=MemoryStorage())

# --- FLASK ДЛЯ АКТИВНОСТИ (Render) ---
app = Flask(__name__)
@app.route('/')
def home(): return "Бот активен!"

def run_flask(): 
    port = int(os.environ.get("PORT", 10000))
    app.run(host='0.0.0.0', port=port)

# --- БАЗА ДАННЫХ ---
async def init_db():
    async with aiosqlite.connect("bio_game.db") as db:
        await db.execute("CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, name TEXT, infection INTEGER, immunity INTEGER, resource REAL, is_banned INTEGER DEFAULT 0)")
        await db.execute("CREATE TABLE IF NOT EXISTS chats (id INTEGER PRIMARY KEY)")
        await db.commit()

# --- MIDDLEWARE (БАН) ---
@dp.update.middleware()
async def check_ban(handler, event, data):
    user_id = event.from_user.id if hasattr(event, "from_user") else None
    if user_id:
        async with aiosqlite.connect("bio_game.db") as db:
            row = await (await db.execute("SELECT is_banned FROM users WHERE id=?", (user_id,))).fetchone()
            if row and row[0] == 1: return
    return await handler(event, data)

# --- ИНТЕРФЕЙС ---
def get_kb(is_admin):
    kb = InlineKeyboardBuilder()
    kb.button(text="🦠 Заразность", callback_data="menu_up")
    kb.button(text="🏆 Топы", callback_data="tops")
    if is_admin: kb.button(text="👑 Админ", callback_data="admin_menu")
    kb.adjust(2)
    return kb.as_markup()

@dp.message(Command("start"))
async def start(msg: Message):
    async with aiosqlite.connect("bio_game.db") as db:
        await db.execute("INSERT OR IGNORE INTO users VALUES (?,?,?,?,?,?)", (msg.from_user.id, msg.from_user.full_name, 1, 1, 1000.0, 0))
        await db.execute("INSERT OR IGNORE INTO chats VALUES (?)", (msg.chat.id,))
        await db.commit()
    is_admin = msg.from_user.id == ADMIN_ID
    dev_sign = " 👨‍💻 [DEV]" if is_admin else ""
    await msg.answer(f"Добро пожаловать в Био-войны! {dev_sign}", reply_markup=get_kb(is_admin))

@dp.callback_query(F.data == "menu_up")
async def menu_up(call: CallbackQuery):
    kb = InlineKeyboardBuilder()
    for s in ["inf", "imm"]:
        for c in [1, 5, 10]:
            kb.button(text=f"+{c} {s.upper()}", callback_data=f"up_{s}_{c}")
    kb.button(text="🔙 Назад", callback_data="back")
    kb.adjust(3)
    await call.message.edit_text("Выбери прокачку:", reply_markup=kb.as_markup())

@dp.callback_query(F.data.startswith("up_"))
async def upgrade(call: CallbackQuery):
    _, skill, count = call.data.split("_")
    col = "infection" if skill == "inf" else "immunity"
    async with aiosqlite.connect("bio_game.db") as db:
        await db.execute(f"UPDATE users SET {col} = {col} + ? WHERE id = ?", (count, call.from_user.id))
        await db.commit()
    await call.answer(f"Прокачано {count} уровня(ей)!")

@dp.callback_query(F.data == "admin_menu")
async def admin_menu(call: CallbackQuery):
    kb = InlineKeyboardBuilder()
    kb.button(text="🚫 Бан", callback_data="a_ban")
    kb.button(text="💰 Ресурсы +10к", callback_data="a_res")
    kb.button(text="🔙 Назад", callback_data="back")
    await call.message.edit_text("👑 Админка:", reply_markup=kb.as_markup())

@dp.message(Command("ban"))
async def ban(msg: Message):
    if msg.from_user.id != ADMIN_ID: return
    uid = msg.text.split()[1]
    async with aiosqlite.connect("bio_game.db") as db:
        await db.execute("UPDATE users SET is_banned = 1 WHERE id = ?", (uid,))
        await db.commit()
    await msg.answer(f"ID {uid} забанен.")

@dp.callback_query(F.data == "tops")
async def tops(call: CallbackQuery):
    async with aiosqlite.connect("bio_game.db") as db:
        data = await (await db.execute("SELECT name, infection FROM users ORDER BY infection DESC LIMIT 5")).fetchall()
        text = "🏆 Топ игроков:\n" + "\n".join([f"{u[0]}: {u[1]} ур" for u in data])
        await call.message.answer(text)

@dp.callback_query(F.data == "back")
async def back(call: CallbackQuery):
    is_admin = call.from_user.id == ADMIN_ID
    await call.message.edit_text("Главное меню:", reply_markup=get_kb(is_admin))

async def main():
    Thread(target=run_flask, daemon=True).start()
    await init_db()
    print("--- Бот запущен ---")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())