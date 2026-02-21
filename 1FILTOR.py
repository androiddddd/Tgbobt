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
FILTER_CONFIG = {}  # Сюда будут загружаться настройки
BANNED_LANGS = {
    "ja", "ko", "hi", "id", "it", "ms", "pt", "hu", "pt-br", "es", "de", "fr",
    "zh-hant", "zh-hans", "fa", "ar", "tr", "en"
}

# --- ВСТРОЕННЫЕ НАСТРОЙКИ (вместо файла filter_config.txt) ---
HARDCODED_CONFIG = {
    "FolliAuto": 77,
    "RentiAuto": 30,
    "KaidzuAuto": 25,
    "Жаб Стор": 45,
    "Akki Stor": 55,
    "кадзу заявы": 55,
    "7к г7": 70,
    "Akki Auto 3.3": 55,
    "Retoricaly Auto": 33,
    "микрочел авто": 33,
    "Фогель долг гарант": 33,
    "Fogell stor 06-07.02": 80,
    "микро стор 02.02": 75,
    "Андрей Фаптайм авто": 35,
    "Андрей Авто": 35,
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
    FILTER_CONFIG = HARDCODED_CONFIG.copy()
    logging.info(f"Запуск с конфигом: {FILTER_CONFIG}")

    app = ApplicationBuilder() \
        .token("8436852843:AAFGn5JDxBzb86UafEEdKXiWWeeVHrrsHo0") \
        .build()

    app.add_handler(ChatJoinRequestHandler(handle_join_request))
    
    # Задача: Отправка статистики раз в минуту
    app.job_queue.run_repeating(send_statistics, interval=60)

    logging.info("Бот запущен.")
    app.run_polling()

if __name__ == "__main__":
    main()
