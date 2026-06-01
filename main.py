from dotenv import load_dotenv
import telebot
from telebot.types import ReplyKeyboardRemove, InlineKeyboardMarkup, InlineKeyboardButton
from states import load_text, gen_stores_buttons
from api import sync_stores, sync_deals
from models import Store, User, Deal
from orm import init_db
import os
from datetime import datetime, timedelta, timezone

load_dotenv()
API_KEY = os.getenv("API_KEY")
BOT_TOKEN = os.getenv("BOT_TOKEN")
bot = telebot.TeleBot(BOT_TOKEN)
base_url = "https://www.cheapshark.com/api/1.0/"

# --- Кэш и пагинация ---
user_deals_cache = {}
user_pages = {}
DEALS_PER_PAGE = 10
TTL_HOURS = 10


# ------------------ Утилиты ------------------
def get_cached_deals(store_id: str):
    """Возвращаем сделки из БД, если они свежие. Иначе обновляем через API."""
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(hours=TTL_HOURS)

    # Получаем магазин и сделки из БД
    store = Store.get(Store.external_id == store_id)
    store_deals = list(Deal.select().where(Deal.store == store))

    # Если нет записей в БД — синхронизируем через API
    if not store_deals:
        try:
            deals_from_api = sync_deals(store_id)
            return [deal_to_dict_from_api(d) for d in deals_from_api]
        except Exception as e:
            print("Sync error (no records):", e)
            return []

    # Преобразуем даты last_updated
    fresh_deals = []
    for deal in store_deals:
        if isinstance(deal.last_updated, str):
            try:
                deal.last_updated = datetime.fromisoformat(deal.last_updated)
            except ValueError:
                deal.last_updated = datetime.now(timezone.utc)

        if deal.last_updated.tzinfo is None:
            deal.last_updated = deal.last_updated.replace(tzinfo=timezone.utc)

        fresh_deals.append(deal)

    #Если нет валидных сделок — синхронизируем
    if not fresh_deals:
        try:
            deals_from_api = sync_deals(store_id)
            return [deal_to_dict_from_api(d) for d in deals_from_api]
        except Exception as e:
            print("Sync error (no valid deals):", e)
            return []

    # Проверяем TTL
    oldest = min(deal.last_updated for deal in fresh_deals)
    if oldest >= cutoff:
        # Берем данные из БД и преобразуем в нужный формат
        return [deal_to_dict(deal) for deal in fresh_deals]
    else:
        #Синхронизируем через API
        try:
            deals_from_api = sync_deals(store_id)
            return [deal_to_dict_from_api(d) for d in deals_from_api]
        except Exception as e:
            print("Sync error (TTL expired):", e)
            return []


def deal_to_dict_from_api(deal):
    """Преобразуем сырую сделку из API в словарь для бота."""
    return {
        "title": deal['title'],
        "dealID": deal['dealID'],
        "salePrice": float(deal['salePrice']),
        "normalPrice": float(deal['normalPrice']),
        "dealRating": float(deal['dealRating']),
        "url": f"https://www.cheapshark.com/redirect?dealID={deal['dealID']}"
    }

def deal_to_dict(deal):
    return {
        "title": deal.internalName,
        "dealID": deal.dealID,
        "salePrice": float(deal.salePrice),
        "normalPrice": float(deal.normalPrice),
        "dealRating": float(deal.dealRating),
        "url": f"https://www.cheapshark.com/redirect?dealID={deal.dealID}"
    }
def cache_deals_for_user(user_id, deals):
    """Сохраняем сделки и обнуляем страницу."""
    user_deals_cache[user_id] = deals
    user_pages[user_id] = 0

def send_deals_page(user_id):
    """Отправляем текущую страницу кэшированных сделок и кнопки навигации."""
    deals = user_deals_cache.get(user_id, [])
    page = user_pages.get(user_id, 0)

    start = page * DEALS_PER_PAGE
    end = start + DEALS_PER_PAGE
    current_deals = deals[start:end]

    if not current_deals:
        bot.send_message(user_id, "Больше сделок нет 😢")
        return

    for deal in current_deals:
        text = (
            f"🎮 <b>{deal['title']}</b>\n"
            f"💰 Цена со скидкой: ${deal['salePrice']} (обычно ${deal['normalPrice']})\n"
            f"⭐ Рейтинг: {deal['dealRating']}\n"
            f"🔗 <a href='{deal['url']}'>Ссылка на сделку</a>"
        )
        bot.send_message(user_id, text, parse_mode='HTML')

    #Кнопки пагинации
    markup = InlineKeyboardMarkup()
    markup.add(
        InlineKeyboardButton("➡️ Показать ещё", callback_data="next_page"),
        InlineKeyboardButton("❌ Закончить", callback_data="stop")
    )
    bot.send_message(user_id, "Продолжить?", reply_markup=markup)


# ------------------ Обработчики команд ------------------

@bot.message_handler(commands=["help"])
def help_message(message):
    bot.send_message(message.from_user.id, load_text('help'))

@bot.message_handler(commands=["start"])
def start_message(message):
    user_id = message.from_user.id
    bot.send_message(user_id, load_text("start"), reply_markup=gen_stores_buttons())
    bot.register_next_step_handler_by_chat_id(user_id, handle_store_selection)

def handle_store_selection(message):
    user_id = message.from_user.id
    store_name = message.text

    try:
        store = Store.get(Store.name == store_name)
    except Store.DoesNotExist:
        bot.send_message(user_id, "Такого магазина нет.")
        bot.send_message(user_id, load_text("start"), reply_markup=gen_stores_buttons())
        bot.register_next_step_handler_by_chat_id(user_id, handle_store_selection)
        return

    user, _ = User.get_or_create(telegram_id=user_id)
    user.selected_store_id = store.external_id
    user.save()
    bot.send_message(user_id, f"Выбран магазин: {store.name}\n{load_text('info')}", reply_markup=ReplyKeyboardRemove())


def get_store_id(user_id):
    """Вспомогательная функция для получения выбранного магазина пользователя"""
    try:
        user = User.get(User.telegram_id == user_id)
        if not user.selected_store_id:
            bot.send_message(user_id, "Сначала выберите магазин командой /start")
            return None
        return user.selected_store_id
    except User.DoesNotExist:
        bot.send_message(user_id, "Сначала выберите магазин командой /start")
        return None


@bot.message_handler(commands=["alldeals"])
def all_deals(message):
    user_id = message.from_user.id
    store_id = get_store_id(user_id)
    if not store_id:
        return

    deals = get_cached_deals(store_id)
    if not deals:
        bot.send_message(user_id, "Скидок пока нет 😢")
        return

    cache_deals_for_user(user_id, deals)
    send_deals_page(user_id)


@bot.message_handler(commands=["underfivedeals"])
def under_five_deals(message):
    user_id = message.from_user.id
    store_id = get_store_id(user_id)
    if not store_id:
        return

    deals = get_cached_deals(store_id)
    under_five_list = [d for d in deals if d['salePrice'] < 5]

    if not under_five_list:
        bot.send_message(user_id, "Таких скидок пока нет 😢")
        return

    cache_deals_for_user(user_id, under_five_list)
    send_deals_page(user_id)

@bot.message_handler(commands=["takebestdeals"])
def best_deals(message):
    user_id = message.from_user.id
    store_id = get_store_id(user_id)
    if not store_id:
        return

    deals = get_cached_deals(store_id)
    best_deals_list = [
        d for d in deals
        if d['normalPrice'] > 0 and
           100 - (d['salePrice'] / d['normalPrice'] * 100) >= 90
    ]

    if not best_deals_list:
        bot.send_message(user_id, "Сделок со скидкой 90%+ не найдено 😢")
        return

    cache_deals_for_user(user_id, best_deals_list)
    send_deals_page(user_id)


@bot.message_handler(commands=["freedeals"])
def free_deals(message):
    user_id = message.from_user.id
    store_id = get_store_id(user_id)
    if not store_id:
        return

    deals = get_cached_deals(store_id)
    free_list = [d for d in deals if float(d['salePrice']) <= 0]

    if not free_list:
        bot.send_message(user_id, "Бесплатных игр пока нет 😢")
        return

    cache_deals_for_user(user_id, free_list)
    send_deals_page(user_id)

@bot.message_handler(func=lambda call: True, content_types=['text'])
def handle_all_text(call):
    user_id = call.from_user.id
    bot.send_message(user_id, f"К сожалению я вас не понимаю. \n{load_text('info')}")
# ------------------ Callback для кнопок пагинации ------------------

@bot.callback_query_handler(func=lambda call: True)
def callback_handler(call):
    user_id = call.from_user.id

    if call.data == "next_page":
        if user_id in user_deals_cache:
            user_pages[user_id] += 1
            send_deals_page(user_id)
        else:
            bot.answer_callback_query(call.id, "Нет данных. Сначала выберите /alldeals")

    elif call.data == "stop":
        user_pages.pop(user_id, None)
        user_deals_cache.pop(user_id, None)
        bot.send_message(user_id, f"Окей, остановились 👍\n{load_text('info')}")


# ------------------ Main ------------------

if __name__ == "__main__":
    init_db()
    sync_stores()
    bot.infinity_polling()