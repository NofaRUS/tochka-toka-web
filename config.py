import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).parent

SITE_NAME = "Точка тока"
SITE_TAGLINE = "Тюнинг-ателье и мастерская электротранспорта"
SITE_DESCRIPTION = (
    "Кастомная сборка, тюнинг и ремонт электросамокатов и электровелосипедов."
)

# Путь к базе данных. По умолчанию считаем, что папка сайта лежит рядом
# с папкой бота (ttbot), и использует ТУ ЖЕ базу data/bot.db.
# Если это не так — укажите правильный путь в .env (переменная DB_PATH).
DB_PATH = Path(
    os.getenv("DB_PATH", str(BASE_DIR.parent / "ttbot" / "data" / "bot.db"))
)

# Пароль совпадает с паролем админки бота по умолчанию — это одна и та же
# команда и одна и та же база. При желании переопределите в .env.
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "AdminTok2026")

# Непубличный адрес админки. Никаких ссылок на него на сайте нет —
# он не появляется в меню, футере или карте сайта.
# Смените на свой в .env, если хотите.
ADMIN_URL_PREFIX = os.getenv("ADMIN_URL_PREFIX", "panel-7f3k2x")

SECRET_KEY = os.getenv("SECRET_KEY", "change-me-in-dot-env-please")

# Для отправки заявок с сайта в Telegram (в тот же админ-чат, что и бот).
# Можно оставить пустым — тогда заявки будут доступны только в админке сайта.
BOT_TOKEN = os.getenv("BOT_TOKEN", "")
ADMIN_CHAT_ID = os.getenv("ADMIN_CHAT_ID", "")

CONTACT_PHONE = os.getenv("CONTACT_PHONE", "+7 (999) 000-00-00")
CONTACT_TELEGRAM = os.getenv("CONTACT_TELEGRAM", "https://t.me/your_bot")

# Папка для загруженных фото (товары и работы портфолио).
UPLOAD_FOLDER = BASE_DIR / "static" / "uploads"
ALLOWED_IMAGE_EXTENSIONS = {"jpg", "jpeg", "png", "webp", "gif"}
MAX_CONTENT_LENGTH = 8 * 1024 * 1024  # 8 МБ на файл
