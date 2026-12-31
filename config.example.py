# Telegram API credentials
API_ID = 12345678
API_HASH = ""

# ID Telegram-каналов
SOURCE_CHANNEL = -1001111111111
TARGET_CHANNEL = -1002222222222

# Путь к файлу сессии Telethon
from pathlib import Path
BASE_DIR = Path(__file__).resolve().parent
SESSION_NAME = str(BASE_DIR / "data" / "telegram_publisher")
#SESSION_NAME = "data/telegram_publisher"

# Часы публикаций
SCHEDULE_HOURS = [9, 12, 15, 18, 20]

# Диапазон случайной минуты
RANDOM_MINUTE_MIN = 0
RANDOM_MINUTE_MAX = 59

# Часовой пояс расписания
TIMEZONE = "Europe/Kyiv"

# Файл журнала
LOG_FILE = "logs/publisher.log"

# Уровень логирования
LOG_LEVEL = "INFO"
#LOG_LEVEL = "DEBUG"
