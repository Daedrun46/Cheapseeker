from telebot.types import ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove, InlineKeyboardButton
from orm import get_stores_list

def gen_help_buttons():
    ...


def gen_stores_buttons():
    stores_list = get_stores_list()

    keyboard = ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)

    buttons = [
        InlineKeyboardButton(store["storeName"])
        for store in stores_list
    ]

    keyboard.add(*buttons)
    return keyboard


def load_text(name: str) -> str:
    with open(f"text/{name}.md", encoding="utf-8") as f:
        return f.read()