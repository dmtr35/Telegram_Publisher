import re
import logging

from dataclasses import dataclass

from telethon.tl.types import (
    MessageEntityTextUrl,
    MessageEntityUrl
)


logger = logging.getLogger(__name__)


@dataclass
class ParsedPost:
    """
    Структура разобранной публикации.
    """

    title: str
    description: str
    links: list
    messages: list


def utf16_to_index(text, offset):
    """
    Переводит смещение UTF-16 в индекс Python.

    Telegram использует UTF-16 для позиций entities,
    а Python использует индексы Unicode-символов.
    """

    encoded = text.encode("utf-16-le")

    fragment = encoded[:offset * 2].decode(
        "utf-16-le",
        errors="ignore"
    )

    return len(fragment)


def extract_links(message):
    """
    Извлекает ссылки из сообщения.

    Поддерживает:
    - обычные URL;
    - скрытые URL, встроенные в текст.

    Скрытые ссылки, привязанные только к эмодзи,
    пропускаются.

    После извлечения ссылки удаляет целиком
    строку, в которой она находилась.
    """

    text = message.raw_text or ""

    links = []
    ranges = []

    entities = message.entities or []

    # --------------------------------
    # 1. Извлекаем ссылки из entities.
    # --------------------------------

    for entity in entities:

        if isinstance(entity, MessageEntityTextUrl):

            # Скрытая ссылка: URL хранится отдельно от текста.
            url = entity.url

            start = utf16_to_index(
                text,
                entity.offset
            )

            end = utf16_to_index(
                text,
                entity.offset + entity.length
            )

            visible_text = text[start:end]

            # Пропускаем ссылки, привязанные только к эмодзи.
            if not any(char.isalnum() for char in visible_text):
                continue

            links.append((start, url))
            ranges.append((start, end))

        elif isinstance(entity, MessageEntityUrl):

            # Обычная ссылка, распознанная Telegram.
            start = utf16_to_index(
                text,
                entity.offset
            )

            end = utf16_to_index(
                text,
                entity.offset + entity.length
            )

            url = text[start:end]

            links.append((start, url))
            ranges.append((start, end))

    # --------------------------------
    # 2. Дополнительно ищем URL в тексте.
    # --------------------------------

    for match in re.finditer(r'https?://\S+', text):

        start, end = match.span()

        # Не добавляем ссылку повторно,
        # если Telegram уже передал её через entity.
        if any(
            start >= left and end <= right
            for left, right in ranges
        ):
            continue

        url = match.group().rstrip(".,;!?)")

        links.append((start, url))
        ranges.append((start, end))

    # --------------------------------
    # 3. Сортируем ссылки по порядку появления.
    # --------------------------------

    links.sort(key=lambda item: item[0])

    # --------------------------------
    # 4. Определяем строки, содержащие ссылки.
    # --------------------------------

    lines_to_remove = set()

    lines = text.splitlines(keepends=True)

    line_ranges = []

    position = 0

    for line in lines:

        line_start = position
        line_end = position + len(line)

        line_ranges.append(
            (line_start, line_end)
        )

        position = line_end

    # Для каждой ссылки определяем номер строки.
    for link_start, link_end in ranges:

        for line_number, (line_start, line_end) in enumerate(
            line_ranges
        ):

            if (
                link_start < line_end
                and link_end > line_start
            ):

                lines_to_remove.add(line_number)
                break

    # --------------------------------
    # 5. Удаляем целиком строки со ссылками.
    # --------------------------------

    cleaned_text = "".join(
        line
        for line_number, line in enumerate(lines)
        if line_number not in lines_to_remove
    )

    # --------------------------------
    # 6. Возвращаем очищенный текст и ссылки.
    # --------------------------------

    return (
        cleaned_text.strip(),
        [
            url for _, url in links
        ]
    )


def parse_messages(messages):
    """
    Обрабатывает одно сообщение
    или группу сообщений-альбом.
    """

    text_parts = []
    links = []

    # Сортируем сообщения по ID,
    # чтобы сохранить исходный порядок альбома.
    for message in sorted(messages, key=lambda m: m.id):

        cleaned_text, message_links = extract_links(
            message
        )

        if cleaned_text:
            text_parts.append(cleaned_text)

        links.extend(message_links)

    # Объединяем текст всех сообщений.
    full_text = "\n\n".join(text_parts).strip()

    # Разделяем текст на абзацы.
    paragraphs = [
        part.strip()
        for part in re.split(r"\n\s*\n", full_text)
        if part.strip()
    ]

    # --------------------------------
    # Определяем заголовок и описание.
    # --------------------------------

    if not paragraphs:

        title = ""
        description = ""

    else:

        # Первый оставшийся абзац — заголовок.
        title = paragraphs[0]

        # Все последующие абзацы — описание.
        description = "\n\n".join(
            paragraphs[1:]
        )

    return ParsedPost(
        title=title,
        description=description,
        links=links,
        messages=messages
    )
