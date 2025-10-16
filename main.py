# main.py
import json
import logging
import os
import requests
import time
from threading import Thread
from dotenv import load_dotenv
from prayer_times_parser import get_prayer_times, get_daily_quote
import pytz
from datetime import datetime

# Загружаем переменные из .env файла
load_dotenv()

TELEGRAM_BOT_TOKEN = os.getenv('TELEGRAM_BOT_TOKEN')
if not TELEGRAM_BOT_TOKEN:
    print("Ошибка: Не найден TELEGRAM_BOT_TOKEN в файле .env")
    exit(1)

# Настройка логирования
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Исправленный URL (убран лишний пробел)
TELEGRAM_API_URL = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}"

# Хранение chat_id подписчиков (временно в памяти)
subscribed_chats = set()

# Глобальная переменная для отслеживания последнего обновления
last_update_id = None

# --- НОВАЯ ГЛОБАЛЬНАЯ ПЕРЕМЕННАЯ ---
# Множество для хранения уникальных chat_id за время работы скрипта
unique_users = set()
# --- /НОВАЯ ГЛОБАЛЬНАЯ ПЕРЕМЕННАЯ ---

def log_user_interaction(chat_id):
    """Добавляет chat_id в множество уникальных пользователей и логирует их количество."""
    if chat_id not in unique_users:
        unique_users.add(chat_id)
        logger.info(f"Новый уникальный пользователь (chat_id: {chat_id}). Всего уникальных пользователей с запуска: {len(unique_users)}")
    else:
        logger.info(f"Взаимодействие от известного пользователя (chat_id: {chat_id}). Всего уникальных пользователей с запуска: {len(unique_users)}")

def get_updates(offset=None):
    """Получает обновления от Telegram."""
    url = f"{TELEGRAM_API_URL}/getUpdates"
    params = {"timeout": 100} # Увеличим таймаут для long polling
    if offset:
        params["offset"] = offset

    try:
        response = requests.get(url, params=params)
        response.raise_for_status()
        result = response.json()
        if result.get("ok"):
            return result["result"]
        else:
            logger.error(f"Ошибка API: {result.get('description')}")
            return []
    except requests.exceptions.RequestException as e:
        logger.error(f"Ошибка при получении обновлений: {e}")
        return []

def send_message(chat_id, text, reply_markup=None):
    """Отправляет сообщение пользователю."""
    url = f"{TELEGRAM_API_URL}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": text
    }
    if reply_markup:
        payload["reply_markup"] = reply_markup

    try:
        response = requests.post(url, json=payload)
        response.raise_for_status()
        result = response.json()
        if not result.get("ok"):
            logger.error(f"Ошибка отправки сообщения: {result.get('description')}")
    except requests.exceptions.RequestException as e:
        logger.error(f"Ошибка при отправке сообщения: {e}")

def handle_message(update):
    """Обрабатывает входящие сообщения."""
    global last_update_id
    last_update_id = update["update_id"]

    message = update.get("message")
    if not message:
        return

    chat_id = message["chat"]["id"]
    text = message.get("text", "")
    user_id = message["from"]["id"]

    logger.info(f"Получено сообщение от {user_id}: {text}")
    # --- ВЫЗОВ НОВОЙ ФУНКЦИИ ---
    log_user_interaction(chat_id)
    # --- /ВЫЗОВ НОВОЙ ФУНКЦИИ ---

    if text == "/start":
        # КНОПКИ В ОДНОЙ СТРОКЕ
        keyboard = [
            [{"text": "Время молитв"}, {"text": "Аят дня"}]
        ]
        reply_markup = {"keyboard": keyboard,
                        "resize_keyboard": True,
                        "one_time_keyboard": False
                        }
        send_message(chat_id, "Добро пожаловать! Нажмите кнопку ниже или используйте команду /prayer_times или /ayat, чтобы получить время молитв или аят дня.", reply_markup)

    elif text == "/prayer_times": # Обработка команды /prayer_times
        send_prayer_times(chat_id)

    elif text == "/ayat": # Обработка новой команды /ayat
        send_daily_quote(chat_id)

def handle_callback_query(update):
    """Обрабатывает нажатия на callback_query (если будут)."""
    global last_update_id
    callback_query = update.get("callback_query")
    if not callback_query:
        return

    last_update_id = update["update_id"]
    chat_id = callback_query["message"]["chat"]["id"]
    data = callback_query["data"]
    callback_id = callback_query["id"]

    # Отвечаем на callback_query, чтобы убрать "часики" у кнопки
    answer_callback_query(callback_id, "Обработка...")

    # --- ВЫЗОВ НОВОЙ ФУНКЦИИ ---
    log_user_interaction(chat_id)
    # --- /ВЫЗОВ НОВОЙ ФУНКЦИИ ---

def handle_inline_keyboard_press(update):
    """Обрабатывает нажатия на обычную клавиатуру (кнопка с текстом)."""
    global last_update_id
    message = update.get("message")
    if not message:
        return

    # Проверяем, есть ли текст в сообщении (что пользователь нажал кнопку)
    if not message.get("text"):
        return

    last_update_id = update["update_id"]
    chat_id = message["chat"]["id"]
    text = message["text"]

    # --- ВЫЗОВ НОВОЙ ФУНКЦИИ ---
    log_user_interaction(chat_id)
    # --- /ВЫЗОВ НОВОЙ ФУНКЦИИ ---

    if text == "Время молитв":
        send_prayer_times(chat_id)
    elif text == "Аят дня": # Обработка нажатия новой кнопки
        send_daily_quote(chat_id)

def send_prayer_times(chat_id):
    """Отправляет пользователю время молитв."""
    logger.info(f"Запрос времени молитв от chat_id {chat_id}")
    prayer_times = get_prayer_times()
    if prayer_times:
        message_text = "Время молитв:\n"
        for name, time in prayer_times.items():
            message_text += f"{name}: {time}\n"
        send_message(chat_id, message_text)
    else:
        send_message(chat_id, "Не удалось получить время молитв. Пожалуйста, попробуйте позже.")

def send_daily_quote(chat_id):
    """Отправляет пользователю 'Аят дня'."""
    logger.info(f"Запрос 'Аята дня' от chat_id {chat_id}")
    quote = get_daily_quote()
    if quote:
        # message_text = f"Аят дня:\n{quote}" # Можно добавить заголовок
        message_text = quote # Или отправить только текст
        send_message(chat_id, message_text)
    else:
        send_message(chat_id, "Не удалось получить 'Аят дня'. Пожалуйста, попробуйте позже.")

def answer_callback_query(callback_query_id, text=""):
    """Отвечает на callback_query."""
    url = f"{TELEGRAM_API_URL}/answerCallbackQuery"
    payload = {
        "callback_query_id": callback_query_id,
        "text": text,
        "show_alert": False # Показывать как всплывающее окно или просто убрать "часики"
    }
    try:
        response = requests.post(url, json=payload)
        response.raise_for_status()
        result = response.json()
        if not result.get("ok"):
            logger.error(f"Ошибка ответа на callback_query: {result.get('description')}")
    except requests.exceptions.RequestException as e:
        logger.error(f"Ошибка при ответе на callback_query: {e}")

def polling_loop():
    """Основной цикл получения обновлений."""
    global last_update_id
    logger.info("Запуск polling loop...")
    while True:
        updates = get_updates(offset=last_update_id + 1 if last_update_id is not None else None)
        for update in updates:
            # Проверяем тип обновления
            if "message" in update:
                # Это может быть /start, /prayer_times, /ayat или нажатие на обычную клавиатуру
                handle_message(update)
                handle_inline_keyboard_press(update) # Проверяем нажатие кнопки
            elif "callback_query" in update:
                # Это нажатие на inline-кнопку (не используется в этой версии)
                handle_callback_query(update)
        time.sleep(1) # Небольшая задержка, чтобы не перегружать CPU

def prayer_notification_loop():
    """Цикл для проверки времени молитв и отправки уведомлений."""
    logger.info("Запуск notification loop...")
    while True:
        current_time = datetime.now(pytz.timezone('Europe/Moscow')).strftime('%H:%M')
        logger.info(f"Проверка уведомлений в {current_time} (Москва)")

        # Получаем актуальное время молитв
        prayer_times = get_prayer_times()
        if not prayer_times:
            logger.error("Не удалось получить время молитв для проверки уведомлений.")
            time.sleep(60) # Ждем минуту перед следующей попыткой
            continue

        # Проверяем, совпадает ли текущее время с каким-либо временем молитвы
        for name, time in prayer_times.items():
            if current_time == time:
                logger.info(f"Время молитвы {name} ({time})! Отправляем уведомления.")
                message_text = f"Время молитвы {name} ({time})!"
                # Отправляем сообщение всем подписанным chat_id
                for chat_id in subscribed_chats.copy(): # Используем copy(), чтобы избежать изменения множества во время итерации
                    try:
                        send_message(chat_id, message_text)
                        logger.info(f"Уведомление отправлено chat_id {chat_id}")
                    except Exception as e:
                        logger.error(f"Ошибка при отправке уведомления chat_id {chat_id}: {e}")
                        # Если бот заблокирован, удаляем chat_id из списка
                        if "Forbidden" in str(e):
                            subscribed_chats.discard(chat_id)

        time.sleep(60) # Проверяем каждую минуту

def main():
    """Запуск бота и циклов."""
    logger.info("Бот запускается...")

    # Запускаем цикл получения сообщений в отдельном потоке
    polling_thread = Thread(target=polling_loop, daemon=True)
    polling_thread.start()

    # (Опционально) Запускаем цикл уведомлений в отдельном потоке
    # notification_thread = Thread(target=prayer_notification_loop, daemon=True)
    # notification_thread.start()

    # Ждем завершения polling_thread (что не произойдет, так как он бесконечный)
    polling_thread.join()

if __name__ == '__main__':
    main()