import random
import logging

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from telethon import functions

from config import (
    SCHEDULE_HOURS,
    RANDOM_MINUTE_MIN,
    RANDOM_MINUTE_MAX,
    TIMEZONE
)


logger = logging.getLogger(__name__)


async def find_free_slot(client, target, reserved_slots):
    """
    Получает актуальное расписание Telegram
    и ищет ближайший свободный час.
    """

    tz = ZoneInfo(TIMEZONE)

    # Преобразуем канал в InputPeer.
    peer = await client.get_input_entity(target)

    # Запрашиваем историю отложенных сообщений.
    result = await client(
        functions.messages.GetScheduledHistoryRequest(
            peer=peer,
            hash=0
        )
    )

    scheduled_messages = result.messages

    # Копируем уже занятые слоты текущего запуска.
    occupied_slots = set(reserved_slots)

    # Добавляем слоты, занятые в Telegram.
    for message in scheduled_messages:

        message_date = message.date

        if message_date is None:
            continue

        if message_date.tzinfo is None:
            message_date = message_date.replace(
                tzinfo=timezone.utc
            )

        local_date = message_date.astimezone(tz)

        occupied_slots.add(
            (
                local_date.date(),
                local_date.hour
            )
        )

    logger.info(
        "Расписание проверено: "
        "отложенных сообщений Telegram — %s, "
        "занятых часов — %s",
        len(scheduled_messages),
        len(occupied_slots)
    )

    now = datetime.now(tz)

    # Ищем свободный слот в течение ближайшего года.
    for day_offset in range(1, 366):

        current_date = now.date() + timedelta(
            days=day_offset
        )

        for hour in sorted(SCHEDULE_HOURS):

            slot_key = (current_date, hour)

            if slot_key in occupied_slots:
                continue

            # Выбираем случайную минуту.
            minute = random.randint(
                RANDOM_MINUTE_MIN,
                RANDOM_MINUTE_MAX
            )

            slot = datetime(
                current_date.year,
                current_date.month,
                current_date.day,
                hour,
                minute,
                tzinfo=tz
            )

            return slot

    raise RuntimeError(
        "Не удалось найти свободный слот на ближайший год."
    )
