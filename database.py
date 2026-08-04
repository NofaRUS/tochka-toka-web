import sqlite3
from contextlib import contextmanager
from datetime import datetime

from config import DB_PATH


@contextmanager
def get_db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db():
    with get_db() as conn:
        # price_list и service_centers создаются здесь с IF NOT EXISTS —
        # это ТЕ ЖЕ таблицы, что использует бот. Если бот уже создал базу,
        # эти запросы ничего не изменят и просто подключатся к существующим
        # данным. Если сайт запускается первым — создаст их сам.
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS price_list (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                price TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS service_centers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                address TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                category TEXT NOT NULL DEFAULT '',
                price TEXT NOT NULL DEFAULT '',
                description TEXT NOT NULL DEFAULT '',
                specs TEXT NOT NULL DEFAULT '',
                image TEXT NOT NULL DEFAULT '',
                is_active INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS portfolio (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                tag TEXT NOT NULL DEFAULT '',
                image TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                product_id INTEGER,
                product_name TEXT NOT NULL DEFAULT '',
                customer_name TEXT NOT NULL,
                phone TEXT NOT NULL,
                message TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'new',
                created_at TEXT NOT NULL
            );
        """)

        for column_sql in (
            "ALTER TABLE products ADD COLUMN image TEXT NOT NULL DEFAULT ''",
            "ALTER TABLE portfolio ADD COLUMN image TEXT NOT NULL DEFAULT ''",
        ):
            try:
                conn.execute(column_sql)
            except sqlite3.OperationalError:
                pass  # колонка уже существует (более старая база данных)

        # Заполняем витрину и портфолио демо-примерами при первом запуске,
        # чтобы сайт не выглядел пустым до того, как вы добавите свои позиции.
        if conn.execute("SELECT COUNT(*) FROM portfolio").fetchone()[0] == 0:
            for title, desc, tag in _DEMO_PORTFOLIO:
                conn.execute(
                    """INSERT INTO portfolio (title, description, tag, created_at)
                       VALUES (?, ?, ?, ?)""",
                    (title, desc, tag, datetime.now().isoformat()),
                )

        if conn.execute("SELECT COUNT(*) FROM products").fetchone()[0] == 0:
            for name, category, price, desc, specs in _DEMO_PRODUCTS:
                conn.execute(
                    """INSERT INTO products
                       (name, category, price, description, specs, is_active, created_at)
                       VALUES (?, ?, ?, ?, ?, 1, ?)""",
                    (name, category, price, desc, specs, datetime.now().isoformat()),
                )


_DEMO_PORTFOLIO = [
    (
        "Кастом-сборка «Шершень»",
        "Пример карточки работы — замените на свой проект: апгрейд "
        "контроллера, кастомная окраска рамы, увеличенный запас хода. "
        "Добавьте реальные фото через админ-панель.",
        "Тюнинг",
    ),
    (
        "Восстановление после ДТП",
        "Ещё один пример — полная переборка узла привода и диагностика "
        "электроники. Замените этот текст описанием своей реальной работы.",
        "Ремонт",
    ),
]

_DEMO_PRODUCTS = [
    (
        "Электросамокат — кастом-сборка",
        "Электросамокаты",
        "от 89 000 ₽",
        "Пример позиции витрины. Замените на реальную модель, укажите "
        "актуальную цену и фото через админ-панель.",
        "Мотор: 2×800 Вт | Запас хода: 60 км | Макс. скорость: 55 км/ч",
    ),
    (
        "Электровелосипед — city",
        "Электровелосипеды",
        "от 129 000 ₽",
        "Пример позиции витрины. Замените на реальную модель из наличия.",
        "Мотор: 500 Вт | Запас хода: 80 км | Батарея: съёмная, 720 Вт·ч",
    ),
]


# ---------- Прайс-лист (общий с ботом) ----------

def get_price_list() -> list[dict]:
    with get_db() as conn:
        rows = conn.execute("SELECT * FROM price_list ORDER BY id").fetchall()
    return [dict(r) for r in rows]


def add_price_item(name: str, price: str) -> int:
    with get_db() as conn:
        cursor = conn.execute(
            "INSERT INTO price_list (name, price, created_at) VALUES (?, ?, ?)",
            (name, price, datetime.now().isoformat()),
        )
        return cursor.lastrowid


def delete_price_item(item_id: int):
    with get_db() as conn:
        conn.execute("DELETE FROM price_list WHERE id = ?", (item_id,))


# ---------- Сервисные центры (общие с ботом) ----------

def get_service_centers() -> list[dict]:
    with get_db() as conn:
        rows = conn.execute("SELECT * FROM service_centers ORDER BY id").fetchall()
    return [dict(r) for r in rows]


def add_service_center(name: str, address: str) -> int:
    with get_db() as conn:
        cursor = conn.execute(
            """INSERT INTO service_centers (name, address, created_at)
               VALUES (?, ?, ?)""",
            (name, address, datetime.now().isoformat()),
        )
        return cursor.lastrowid


def delete_service_center(center_id: int):
    with get_db() as conn:
        conn.execute("DELETE FROM service_centers WHERE id = ?", (center_id,))


# ---------- Витрина техники ----------

def get_products(active_only: bool = True) -> list[dict]:
    with get_db() as conn:
        if active_only:
            rows = conn.execute(
                "SELECT * FROM products WHERE is_active = 1 ORDER BY id DESC"
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM products ORDER BY id DESC"
            ).fetchall()
    return [dict(r) for r in rows]


def get_product(product_id: int) -> dict | None:
    with get_db() as conn:
        row = conn.execute(
            "SELECT * FROM products WHERE id = ?", (product_id,)
        ).fetchone()
    return dict(row) if row else None


def add_product(name, category, price, description, specs, image="") -> int:
    with get_db() as conn:
        cursor = conn.execute(
            """INSERT INTO products
               (name, category, price, description, specs, image, is_active, created_at)
               VALUES (?, ?, ?, ?, ?, ?, 1, ?)""",
            (name, category, price, description, specs, image, datetime.now().isoformat()),
        )
        return cursor.lastrowid


def toggle_product_active(product_id: int):
    with get_db() as conn:
        conn.execute(
            """UPDATE products SET is_active = 1 - is_active WHERE id = ?""",
            (product_id,),
        )


def delete_product(product_id: int):
    with get_db() as conn:
        conn.execute("DELETE FROM products WHERE id = ?", (product_id,))


# ---------- Портфолио работ ----------

def get_portfolio() -> list[dict]:
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM portfolio ORDER BY id DESC"
        ).fetchall()
    return [dict(r) for r in rows]


def get_portfolio_item(item_id: int) -> dict | None:
    with get_db() as conn:
        row = conn.execute(
            "SELECT * FROM portfolio WHERE id = ?", (item_id,)
        ).fetchone()
    return dict(row) if row else None


def add_portfolio_item(title, description, tag, image="") -> int:
    with get_db() as conn:
        cursor = conn.execute(
            """INSERT INTO portfolio (title, description, tag, image, created_at)
               VALUES (?, ?, ?, ?, ?)""",
            (title, description, tag, image, datetime.now().isoformat()),
        )
        return cursor.lastrowid


def delete_portfolio_item(item_id: int):
    with get_db() as conn:
        conn.execute("DELETE FROM portfolio WHERE id = ?", (item_id,))


# ---------- Заявки (без онлайн-оплаты) ----------

def create_order(product_id, product_name, customer_name, phone, message) -> int:
    with get_db() as conn:
        cursor = conn.execute(
            """INSERT INTO orders
               (product_id, product_name, customer_name, phone, message,
                status, created_at)
               VALUES (?, ?, ?, ?, ?, 'new', ?)""",
            (
                product_id, product_name, customer_name, phone, message,
                datetime.now().isoformat(),
            ),
        )
        return cursor.lastrowid


def get_orders(status: str | None = None) -> list[dict]:
    with get_db() as conn:
        if status:
            rows = conn.execute(
                "SELECT * FROM orders WHERE status = ? ORDER BY created_at DESC",
                (status,),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM orders ORDER BY created_at DESC"
            ).fetchall()
    return [dict(r) for r in rows]


def mark_order_handled(order_id: int):
    with get_db() as conn:
        conn.execute(
            "UPDATE orders SET status = 'handled' WHERE id = ?", (order_id,)
        )
