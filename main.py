#!/usr/bin/env python3

import asyncio
import logging
import os

from config import (
    SOURCE_CHANNEL,
    TARGET_CHANNEL,
    LOG_FILE,
    LOG_LEVEL
)

from telegram_client import client

from parser import parse_messages
from formatter import format_post

from scheduler import find_free_slot


# Часы, занятые публикациями в течение текущего запуска.
# При завершении программы это множество исчезнет.
reserved_slots = set()

logger = logging.getLogger(__name__)


def setup_logging():
    """
    Настраивает журналирование.
    """

    # Создаём каталог для журнала, если его ещё нет.
    log_directory = os.path.dirname(LOG_FILE)

    if log_directory:
        os.makedirs(
            log_directory,
            exist_ok=True
        )

    # Получаем уровень логирования из config.py.
    log_level = getattr(
        logging,
        LOG_LEVEL.upper(),
        logging.INFO
    )

    logging.basicConfig(
        level=log_level,
        format=(
            "%(asctime)s | "
            "%(levelname)s | "
            "%(message)s"
        ),
        handlers=[
            logging.FileHandler(
                LOG_FILE,
                encoding="utf-8"
            ),
            logging.StreamHandler()
        ]
    )


async def get_source_groups(source):
    """
    Получает все сообщения исходного канала.

    Сообщения одного альбома объединяются
    в одну группу по grouped_id.
    """

    messages = []

    # Получаем сообщения от старых к новым.
    async for message in client.iter_messages(
        source,
        limit=None,
        reverse=True
    ):
        messages.append(message)

    groups = []

    # Здесь будем хранить уже найденные альбомы.
    albums = {}

    for message in messages:

        # Обычное сообщение, не являющееся альбомом.
        if message.grouped_id is None:
            groups.append([message])
            continue

        # Проверяем, встречался ли уже этот альбом.
        group_id = message.grouped_id

        if group_id not in albums:

            # Создаём новую группу альбома.
            albums[group_id] = []

            # Добавляем её в общий список групп.
            groups.append(albums[group_id])

        # Добавляем сообщение в соответствующий альбом.
        albums[group_id].append(message)

    # Сортируем сообщения внутри каждого альбома
    # по ID, чтобы сохранить исходный порядок.
    for group in groups:
        group.sort(key=lambda message: message.id)

    return groups


async def publish_post(target, messages, text, slot):
    """
    Отправляет публикацию в целевой канал
    с отложенной датой.
    """

    # Собираем только фото и документы.
    # Это исключает, например, превью веб-страниц.
    media = [
        message
        for message in messages
        if message.photo or message.document
    ]

    if media:

        # Если есть медиа, отправляем его вместе с подписью.
        await client.send_file(
            target,
            media,
            caption=text or None,
            parse_mode="html",
            schedule=slot
        )

    else:

        # Если медиа нет, отправляем обычное сообщение.
        await client.send_message(
            target,
            text,
            parse_mode="html",
            schedule=slot
        )


async def process_pending(source, target):
    """
    Последовательно обрабатывает все сообщения
    исходного канала.
    """

    # Получаем все сообщения и объединяем альбомы.
    groups = await get_source_groups(source)

    logger.info(
        "Найдено групп сообщений: %s",
        len(groups)
    )

    # Счётчики результатов.
    successful = 0
    failed = 0
    skipped = 0

    # Обрабатываем группы по очереди.
    for index, messages in enumerate(groups, start=1):

        message_ids = [
            message.id
            for message in messages
        ]

        logger.info(
            "Обработка группы %s/%s: %s",
            index,
            len(groups),
            message_ids
        )

        # ------------------------------------------------
        # 1. Разбираем исходную публикацию.
        # ------------------------------------------------

        try:

            post = parse_messages(messages)

            text = format_post(post)

            # Проверяем, есть ли медиа.
            has_media = any(
                message.photo or message.document
                for message in messages
            )

            # Если нет ни текста, ни медиа,
            # такую группу публиковать нечего.
            if not text.strip() and not has_media:

                logger.warning(
                    "Группа %s пропущена: "
                    "нет текста и медиа.",
                    message_ids
                )

                skipped += 1
                continue

        except Exception:

            logger.exception(
                "Ошибка разбора группы %s.",
                message_ids
            )

            failed += 1
            continue

        # ------------------------------------------------
        # 2. Получаем свободный слот.
        # ------------------------------------------------

        try:

            slot = await find_free_slot(
                client,
                target,
                reserved_slots
            )

            logger.info(
                "Выбран слот: %s",
                slot.isoformat()
            )

        except Exception:

            # Если не удалось получить расписание,
            # останавливаем обработку.
            #
            # Продолжать без проверки расписания опасно:
            # можно назначить несколько постов на один час.

            logger.exception(
                "Не удалось определить свободный слот. "
                "Обработка остановлена."
            )

            break

        # ------------------------------------------------
        # 3. Планируем публикацию.
        # ------------------------------------------------

        try:

            await publish_post(
                target,
                messages,
                text,
                slot
            )

            logger.info(
                "Публикация успешно запланирована: %s",
                message_ids
            )

        except Exception:

            logger.exception(
                "Не удалось запланировать публикацию %s.",
                message_ids
            )

            failed += 1
            continue

        # ------------------------------------------------
        # 4. Резервируем выбранный час.
        # ------------------------------------------------

        reserved_slots.add(
            (
                slot.date(),
                slot.hour
            )
        )

        # ------------------------------------------------
        # 5. Удаляем исходные сообщения.
        # ------------------------------------------------

        try:

            await client.delete_messages(
                source,
                message_ids,
                revoke=True
            )

            logger.info(
                "Исходные сообщения удалены: %s",
                message_ids
            )

            successful += 1

        except Exception:

            logger.exception(
                "Публикация %s запланирована, "
                "но исходные сообщения удалить не удалось.",
                message_ids
            )

            failed += 1

    # ------------------------------------------------
    # Итоговая статистика.
    # ------------------------------------------------

    logger.info("--------------------------------")
    logger.info("Обработка завершена.")
    logger.info("Успешно: %s", successful)
    logger.info("Ошибок: %s", failed)
    logger.info("Пропущено: %s", skipped)
    logger.info("--------------------------------")


async def main():

    try:

        logger.info("Подключение к Telegram...")

        await client.connect()

        if not await client.is_user_authorized():
            raise RuntimeError(
                "Сессия Telethon не авторизована."
            )

        logger.info("Подключение успешно.")

        # Получаем информацию об исходном канале.
        source = await client.get_entity(
            SOURCE_CHANNEL
        )

        # Получаем информацию о целевом канале.
        target = await client.get_entity(
            TARGET_CHANNEL
        )

        logger.info(
            "Исходный канал: %s",
            source.title
        )

        logger.info(
            "Целевой канал: %s",
            target.title
        )

        await process_pending(
            source,
            target
        )

    finally:

        if client.is_connected():

            await client.disconnect()

            logger.info(
                "Соединение с Telegram закрыто."
            )


if __name__ == "__main__":

    setup_logging()

    try:

        asyncio.run(main())

    except KeyboardInterrupt:

        logger.warning(
            "Работа программы прервана пользователем."
        )

    except Exception:

        logger.exception(
            "Критическая ошибка программы."
        )
