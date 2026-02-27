import asyncio
import logging
import random
import os
from logging.handlers import TimedRotatingFileHandler
from telegram import ChatJoinRequest
from telegram.ext import (
    ApplicationBuilder,
    ChatJoinRequestHandler,
    ContextTypes,
)

# --- ГЛОБАЛЬНЫЕ ПЕРЕМЕННЫЕ ---
CONFIG_FILE = "filter_config.txt"
FILTER_CONFIG = {}
BANNED_LANGS = {
    "ja", "ko", "hi", "id", "it", "ms", "pt", "hu", "pt-br", "es", "de", "fr",
    "zh-hant", "zh-hans", "fa", "ar", "tr", "en"
}

# --- НАСТРОЙКА ЛОГОВ ---
logger = logging.getLogger()
logger.setLevel(logging.INFO)
formatter = logging.Formatter('%(asctime)s - %(message)s')

# Лог в файл
file_handler = TimedRotatingFileHandler("bot.log", when="M", interval=360, backupCount=10, encoding='utf-8')
file_handler.setFormatter(formatter)
logger.addHandler(file_handler)

# Лог в консоль
console_handler = logging.StreamHandler()
console_handler.setFormatter(formatter)
logger.addHandler(console_handler)

# Глушим лишний шум библиотек
logging.getLogger("telegram").setLevel(logging.WARNING)
logging.getLogger("telegram.ext").setLevel(logging.WARNING)
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("apscheduler.executors.default").setLevel(logging.WARNING)

# Глобальные счётчики статистики
declined_count = 0
skipped_count = 0

# --- ФУНКЦИЯ ЗАГРУЗКИ КОНФИГА ---
def load_config_from_file():
    new_config = {}
    if not os.path.exists(CONFIG_FILE):
        logging.warning(f"Файл {CONFIG_FILE} не найден! Работаем без фильтров.")
        return new_config
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                try:
                    link_part, percent_part = line.rsplit(":", 1)
                    link_name = link_part.strip()
                    percent = int(percent_part.strip())
                    percent = max(0, min(100, percent))
                    new_config[link_name] = percent
                except ValueError:
                    logging.error(f"Ошибка парсинга строки в конфиге: {line}")
        return new_config
    except Exception as e:
        logging.error(f"Ошибка чтения конфига: {e}")
        return {}

async def reload_config_job(context: ContextTypes.DEFAULT_TYPE):
    global FILTER_CONFIG
    old_config = FILTER_CONFIG.copy()
    FILTER_CONFIG = load_config_from_file()
    if FILTER_CONFIG != old_config:
        logging.info(f"♻️ Конфигурация обновлена! Текущие правила: {FILTER_CONFIG}")

# --- ОБРАБОТЧИК ЗАЯВОК ---
async def handle_join_request(update: ChatJoinRequest, context: ContextTypes.DEFAULT_TYPE):
    global declined_count, skipped_count

    chat_join_request = update.chat_join_request
    user = chat_join_request.from_user
    language_code = (user.language_code or "unknown").lower()
    lang_short = language_code.split("-")[0]

    chat_title = chat_join_request.chat.title
    
    # Данные ссылки
    invite_link_obj = chat_join_request.invite_link
    link_name = invite_link_obj.name if invite_link_obj else None
    link_url = invite_link_obj.invite_link if invite_link_obj else None
    
    display_link = link_name if link_name else (link_url if link_url else "без имени")
    user_info = f"@{user.username or 'без_ника'} {user.full_name} ({language_code})"

    # 1. Проверяем настройки в текущем конфиге
    rejection_rate = FILTER_CONFIG.get(link_name)
    if rejection_rate is None:
        rejection_rate = FILTER_CONFIG.get(link_url)

    # Если ссылка есть в конфиге
    if rejection_rate is not None:
        # 2. Проверяем язык
        if lang_short in BANNED_LANGS or language_code in BANNED_LANGS:
            # 3. Кидаем кубик (шанс)
            dice_roll = random.randint(1, 100)
            
            if dice_roll <= rejection_rate:
                # ПОПАЛ ПОД ФИЛЬТР
                await asyncio.sleep(5) # Имитация человека
                try:
                    await chat_join_request.decline()
                    declined_count += 1
                    logging.info(f"⛔ ОТКЛОНЕНО (шанс {rejection_rate}%) — {display_link} — {user_info}")
                except Exception as e:
                    logging.error(f"Ошибка при отклонении: {e}")
            else:
                # ПРОСКОЧИЛ ПО ПРОЦЕНТУ
                skipped_count += 1
                logging.info(f"⚠️ ПРОПУЩЕНО (LUCKY {rejection_rate}%) — {display_link} — {user_info}")
        else:
            # ЯЗЫК НОРМАЛЬНЫЙ
            skipped_count += 1
            logging.info(f"✅ ПРОПУЩЕНО (RU/OK) — {display_link} — {user_info}")
    else:
        # ССЫЛКА НЕ В СПИСКЕ
        skipped_count += 1
        pass

async def send_statistics(context: ContextTypes.DEFAULT_TYPE):
    global declined_count, skipped_count
    logging.info(f"📊 Статистика: Пропущено: {skipped_count} | Отклонено: {declined_count}")

def main():
    global FILTER_CONFIG
    FILTER_CONFIG = load_config_from_file()
    logging.info(f"Запуск с конфигом: {FILTER_CONFIG}")

    app = ApplicationBuilder() \
        .token("8436852843:AAFGn5JDxBzb86UafEEdKXiWWeeVHrrsHo0") \
        .build()

    app.add_handler(ChatJoinRequestHandler(handle_join_request))

    # Задача 1: Отправка статистики раз в минуту
    app.job_queue.run_repeating(send_statistics, interval=3060)

    # Задача 2: Обновление конфига из файла раз в 10 минут (600 сек)
    app.job_queue.run_repeating(reload_config_job, interval=600)

    logging.info("Бот запущен.")
    app.run_polling()

if __name__ == "__main__":
    main()
