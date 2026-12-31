
# Импортируем библиотеку Telethon.
from telethon import TelegramClient

# Импортируем настройки из нашего config.py.
from config import (
    API_ID,
    API_HASH,
    SESSION_NAME,
    SOURCE_CHANNEL,
    TARGET_CHANNEL
)


# Создаём Telegram-клиент.
# SESSION_NAME — путь к файлу авторизации.
# API_ID и API_HASH — данные Telegram API.
client = TelegramClient(
    SESSION_NAME,
    API_ID,
    API_HASH
)


async def test_connection():
    """
    Проверяет подключение к Telegram
    и доступность обоих каналов.
    """

    try:
        # Подключаемся к Telegram.
        await client.connect()

        # Проверяем, авторизована ли сохранённая сессия.
        if not await client.is_user_authorized():
            print("Ошибка: сессия не авторизована!")
            return

        print("Подключение к Telegram успешно.")
        
        # Получаем информацию об исходном канале.
        source = await client.get_entity(SOURCE_CHANNEL)

        # Получаем информацию о целевом канале.
        target = await client.get_entity(TARGET_CHANNEL)

        print(f"\nИсходный канал: {source.title}")
        print(f"Целевой канал: {target.title}")

    finally:
        # Отключаемся от Telegram.
        await client.disconnect()

