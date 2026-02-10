from apscheduler.schedulers.background import BackgroundScheduler
from dotenv import load_dotenv
import telebot
from telebot.types import ReplyKeyboardRemove
from states import gen_help_buttons, load_text, gen_stores_buttons
from api import sync_stores, sync_deals
from models import Store, User
from orm import get_stores_list, init_db, get_deals_by_store, put_deals
import os

load_dotenv()
API_KEY = os.getenv("API_KEY")
BOT_TOKEN = os.getenv("BOT_TOKEN")
bot = telebot.TeleBot(BOT_TOKEN)
base_url = "https://www.cheapshark.com/api/1.0/"

scheduler = BackgroundScheduler()
scheduler.add_job(sync_stores, 'interval', minutes=60)
scheduler.start()

@bot.message_handler(commands=["help"])
def help_message(message):
    bot.send_message(
        message.from_user.id,
        load_text("help"),
        reply_markup=gen_help_buttons(),

    )

@bot.message_handler(commands=["start"])
def start_message(message):
    user_id = message.from_user.id
    bot.send_message(
        user_id,
        load_text("start"),
        reply_markup=gen_stores_buttons(),

    )
    bot.register_next_step_handler_by_chat_id(user_id, handle_store_selection)

def handle_store_selection(message):
    user_id = message.from_user.id

    store_name = message.text
    try:
        store = Store.get(Store.name == store_name)
    except Store.DoesNotExist:
        bot.send_message(user_id, "Такого магазина нет.")
        return

    user, created = User.get_or_create(telegram_id=user_id)
    user.selected_store_id = store.external_id
    user.save()
    sync_deals(store.external_id) #ВОПРОС
    bot.send_message(user_id, f"Выбран магазин: {store.external_id}", reply_markup=ReplyKeyboardRemove())

@bot.message_handler(commands=["alldeals"])
def get_all_deals(message):

    user_id = message.from_user.id

    # Получаем выбранный магазин пользователя
    try:
        user = User.get(User.telegram_id == user_id)
        store_id = user.selected_store_id
    except User.DoesNotExist:
        bot.send_message(user_id, "Сначала выберите магазин командой /start")
        return

    # Получаем сделки
    deals = get_deals_by_store(store_id)

    if not deals:
        bot.send_message(user_id, "Скидок пока нет 😢")
        return

    # Формируем сообщение
    for deal in deals[:10]:
        text = (
            f"🎮 <b>{deal['title']}</b>\n"
            f"💰 Цена со скидкой: ${deal['salePrice']} (обычно ${deal['normalPrice']})\n"
            f"⭐ Рейтинг: {deal['dealRating']}\n"
            f"🔗 <a href='{deal['url']}'>Ссылка на сделку</a>"
        )
        bot.send_message(user_id, text, parse_mode='HTML')


@bot.message_handler(commands=["underfivedeals"])
def get_underfive_deals(message):
    user_id = message.from_user.id
    pass

@bot.message_handler(commands=["takebestdeals"])
def get_best_deals(message):
    user_id = message.from_user.id
    pass

@bot.message_handler(commands=["freedeals"])
def get_free_deals(message):
    user_id = message.from_user.id
    pass

@bot.message_handler(commands=["zeroplusdeals"])
def get_zero_plus_deals(message):
    user_id = message.from_user.id
    pass



if __name__ == "__main__":
    init_db()
    sync_stores()
    bot.infinity_polling()