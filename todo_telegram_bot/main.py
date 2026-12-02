import asyncio
import aiosqlite
import logging
from aiogram import Bot, Dispatcher, types
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, message
from aiogram.filters import Command, callback_data
import requests
from datetime import datetime

API_KEY = ""
Chat_id = ""

class DataBase:
    def __init__(self, db_file="tasks.db"):
        self.db_file = db_file

    async def init_db(self):
        async with aiosqlite.connect(self.db_file) as db:
            await db.execute('''
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY,
                user_id INTEGER,
                text TEXT,
                is_done INTEGER DEFAULT 0
            )''')
            await db.commit()

    async def add_task(self, user_id, text):
        async with aiosqlite.connect(self.db_file) as db:
            await db.execute("INSERT INTO tasks (user_id, text) VALUES (?, ?)", (user_id, text))
            await db.commit()

    async def get_task(self, user_id):
        async with aiosqlite.connect(self.db_file) as db:
            cursor = await db.execute("SELECT id, text, is_done FROM tasks WHERE user_id = ?", (user_id,))
            return await cursor.fetchall()

    async def delete_task(self, task_id, user_id):
        async with aiosqlite.connect(self.db_file) as db:
            await db.execute("DELETE FROM tasks WHERE id = ? AND user_id = ?", (task_id, user_id))
            await db.commit()

    async def done(self, task_id, user_id):
        async with aiosqlite.connect(self.db_file) as db:
            await db.execute("UPDATE tasks SET is_done = ? WHERE id = ? AND user_id = ?", (1, task_id, user_id))
            await db.commit()

def get_weather(city):
    url = f"https://api.openweathermap.org/data/2.5/weather?q={city}&appid={API_KEY}&units=metric&lang=ru"

    response = requests.get(url)

    if response.status_code == 200:

        data = response.json()

        temp = data["main"]["temp"]
        feels = data["main"]["feels_like"]
        desc = data["weather"][0]["description"]

        return f"🌍 {city}\n🌡 Температура: {temp}°C\n🤔 Ощущается: {feels}°C\n☁️ {desc.capitalize()}"
    else:
        return f"Не получилось получить данные. Проверьте название города."

TOKEN = ""

logging.basicConfig(level=logging.INFO)
bot = Bot(token=TOKEN)
dp = Dispatcher()
db = DataBase()

async def morning_digest():
    print("фоновая задача на 8 утра запущена")
    while True:
        now = datetime.now()

        if now.hour == 8 and now.minute == 0:
            weather_text = get_weather("Moscow")

            await bot.send_message(chat_id=Chat_id, text=f"☀️ Доброе утро!\n\n{weather_text}")
            await asyncio.sleep(60)
        else:
            await asyncio.sleep(30)


async def main():
    await db.init_db()
    print("бот запущен")

    asyncio.create_task(morning_digest())
    await dp.start_polling(bot)

@dp.message(Command('start'))
async def cmd_start(message: types.Message):
    await message.answer("Введите /menu, чтобы посмотреть действия")
    print(message.from_user.id)

@dp.message(Command('menu'))
async def cmd_menu(message: types.Message):
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="добавить", callback_data="add_task")],
        [InlineKeyboardButton(text="удалить", callback_data="delete_task")],
        [InlineKeyboardButton(text="показать", callback_data="get_task")],
        [InlineKeyboardButton(text="выполнить", callback_data="done")],
        [InlineKeyboardButton(text="Посмотреть погоду", callback_data="get_weather")]
    ])
    await message.answer("Меню:", reply_markup=keyboard)

@dp.message(Command('add'))
async def cmd_add(message: types.Message):
    parts = message.text.split(" ", maxsplit=1)
    if len(parts) < 2:
        await message.answer("применение: /add выполнить работу.")
        return
    txt = parts[1]
    await db.add_task(message.from_user.id, txt)
    await message.answer(f"заметка добавлена: {txt}")

@dp.message(Command("delete"))
async def cmd_delete(message: types.Message):
    parts = message.text.split(" ", maxsplit=1)
    if len(parts) < 2:
        await message.answer("использование /delete 1")
        return
    try:
        id_item = int(parts[1])
        await db.delete_task(id_item, message.from_user.id)
        await message.answer("задача удалена (если она была)")
    except ValueError:
        await message.answer("это не число попробуйте снова")

@dp.message(Command('get'))
async def cmd_get(message: types.Message):
    tasks = await db.get_task(message.from_user.id)
    if not tasks:
        await message.answer("задач нет")
        return

    await message.answer("ваши задачи:")

    for task_id, text, done in tasks:
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [
                InlineKeyboardButton(text="✅выполнить", callback_data=f"done_{task_id}"),
                InlineKeyboardButton(text="❌удалить", callback_data=f"del_{task_id}")
            ]
        ])
        status = "✅" if done == 1 else "❌"
        await message.answer(f"{status} {text}", reply_markup=keyboard)

@dp.message(Command('done'))
async def cmd_done(message: types.Message):
    parts = message.text.split(" ", maxsplit=1)
    if len(parts) < 2:
        await message.answer("использование: /done 1")
        return
    try:
        id_item = int(parts[1])
        await db.done(id_item, message.from_user.id)
        await message.answer("задача выполнена!")
    except ValueError:
        await message.answer("это не число, поробуйте снова")

@dp.message(Command('weather'))
async def cmd_weather(message: types.Message):
    parts = message.text.split(" ", maxsplit=1)
    if len(parts) < 2:
        await message.answer("Использование: /weather Moscow")
        return
    weather_text = get_weather(parts[1])
    await message.answer(weather_text)

@dp.callback_query()
async def callback_query(callback: types.CallbackQuery):
    if callback.data == "add_task":
        await callback.message.answer("Введите /add <ваша задача>)")
    elif callback.data == "delete_task":
        await callback.message.answer("Введите /delete <id>")
    elif callback.data == "get_task":
        await callback.message.answer("Введите /get")
    elif callback.data == "done":
        await callback.message.answer("введите /done <id>")
    elif callback.data.startswith("done_"):
        task_id = int(callback.data.split("_")[1])
        await db.done(task_id, callback.from_user.id)
        await callback.message.answer("задача выполнена✅")
    elif callback.data.startswith("del_"):
        task_id = int(callback.data.split("_")[1])
        await db.delete_task(task_id, callback.from_user.id)
        await callback.message.answer("задача удалена")
    elif callback.data == "get_weather":
        await callback.message.answer("введите /weather <город>")

    await callback.answer()

@dp.message()
async def helper(message: types.Message):
    await message.answer("Неизвестная команда, введите /menu чтобы посмотреть команды")

if __name__ == '__main__':
    asyncio.run(main())