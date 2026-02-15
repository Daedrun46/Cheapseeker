from telebot.types import ReplyKeyboardMarkup, KeyboardButton
from orm import get_stores_list


def gen_stores_buttons():
    stores_list = get_stores_list()

    keyboard = ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)

    buttons = [KeyboardButton(store["storeName"]) for store in stores_list]
    keyboard.add(*buttons)
    return keyboard


def load_text(name: str) -> str:
    try:
        with open(f"text/{name}.md", encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        return f"[Файл text/{name}.md не найден]"