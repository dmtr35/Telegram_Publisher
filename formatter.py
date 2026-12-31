import html
import emoji


def remove_emoji(text):
    """
    Удаляет эмодзи из текста.
    """

    return emoji.replace_emoji(
        text,
        replace=""
    )


def capitalize_first_letter(text):
    """
    Делает первую букву заглавной,
    не изменяя регистр остальных букв.
    """

    for index, char in enumerate(text):

        if char.isalpha():

            return (
                text[:index]
                + char.upper()
                + text[index + 1:]
            )

    return text


def format_post(post):
    """
    Формирует HTML-текст публикации.
    """

    blocks = []

    # --------------------------------
    # Заголовок
    # --------------------------------

    title = remove_emoji(post.title).strip()

    if title:

        title = capitalize_first_letter(title)

        title_html = (
            f"<b>🔹{html.escape(title)}</b>"
        )

        blocks.append(title_html)

    # --------------------------------
    # Описание
    # --------------------------------

    description = remove_emoji(
        post.description
    ).strip()

    # Считаем тире и дефис вместо описания
    # пустым содержимым.
    if description in {"—", "–", "-"}:
        description = ""

    if description:

        description_html = (
            f"<blockquote>"
            f"{html.escape(description)}"
            f"</blockquote>"
        )

        blocks.append(description_html)

    # --------------------------------
    # Ссылки
    # --------------------------------

    for url in post.links:

        link_html = (
            f'<a href="{html.escape(url, quote=True)}">'
            f'🔗<b>Посилання</b>'
            f'</a>'
        )

        blocks.append(link_html)

    # --------------------------------
    # Итоговый текст
    # --------------------------------

    return "\n\n".join(blocks)
