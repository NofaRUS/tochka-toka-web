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

            CREATE TABLE IF NOT EXISTS stock_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sku TEXT NOT NULL UNIQUE,
                name TEXT NOT NULL,
                unit TEXT NOT NULL DEFAULT 'шт',
                quantity REAL NOT NULL DEFAULT 0,
                price REAL NOT NULL DEFAULT 0,
                min_quantity REAL NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS stock_movements (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                item_id INTEGER NOT NULL,
                change_qty REAL NOT NULL,
                reason TEXT NOT NULL,
                reference TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS work_acts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                act_number TEXT NOT NULL,
                client_name TEXT NOT NULL DEFAULT '',
                description TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS work_act_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                act_id INTEGER NOT NULL,
                item_id INTEGER,
                sku TEXT NOT NULL DEFAULT '',
                item_name TEXT NOT NULL,
                unit TEXT NOT NULL DEFAULT 'шт',
                quantity REAL NOT NULL,
                price REAL NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS inventory_checks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'draft',
                created_at TEXT NOT NULL,
                completed_at TEXT
            );

            CREATE TABLE IF NOT EXISTS inventory_check_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                check_id INTEGER NOT NULL,
                item_id INTEGER NOT NULL,
                sku TEXT NOT NULL DEFAULT '',
                item_name TEXT NOT NULL,
                unit TEXT NOT NULL DEFAULT 'шт',
                expected_qty REAL NOT NULL DEFAULT 0,
                actual_qty REAL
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


# ---------- Склад: позиции (артикул, цена, остаток) ----------

def get_stock_items(low_stock_only: bool = False) -> list[dict]:
    with get_db() as conn:
        rows = conn.execute("SELECT * FROM stock_items ORDER BY name").fetchall()
    items = [dict(r) for r in rows]
    if low_stock_only:
        items = [i for i in items if i["quantity"] <= i["min_quantity"]]
    return items


def get_stock_item(item_id: int) -> dict | None:
    with get_db() as conn:
        row = conn.execute(
            "SELECT * FROM stock_items WHERE id = ?", (item_id,)
        ).fetchone()
    return dict(row) if row else None


def get_stock_item_by_sku(sku: str) -> dict | None:
    with get_db() as conn:
        row = conn.execute(
            "SELECT * FROM stock_items WHERE sku = ?", (sku.strip(),)
        ).fetchone()
    return dict(row) if row else None


def add_stock_item(sku, name, unit, quantity, price, min_quantity) -> int | None:
    with get_db() as conn:
        try:
            cursor = conn.execute(
                """INSERT INTO stock_items
                   (sku, name, unit, quantity, price, min_quantity, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (
                    sku.strip(), name.strip(), unit.strip() or "шт",
                    quantity, price, min_quantity, datetime.now().isoformat(),
                ),
            )
        except sqlite3.IntegrityError:
            return None  # такой артикул уже существует
        return cursor.lastrowid


def update_stock_item(item_id, name, unit, price, min_quantity):
    with get_db() as conn:
        conn.execute(
            """UPDATE stock_items
               SET name = ?, unit = ?, price = ?, min_quantity = ?
               WHERE id = ?""",
            (name.strip(), unit.strip() or "шт", price, min_quantity, item_id),
        )


def delete_stock_item(item_id: int):
    with get_db() as conn:
        conn.execute("DELETE FROM stock_items WHERE id = ?", (item_id,))
        conn.execute("DELETE FROM stock_movements WHERE item_id = ?", (item_id,))


def adjust_stock(item_id: int, delta: float, reason: str, reference: str = "") -> float | None:
    """Изменяет остаток на складе на delta (может быть отрицательным) и
    логирует движение. Не даёт остатку уйти в минус — обрезает по факт. остатку."""
    with get_db() as conn:
        row = conn.execute(
            "SELECT quantity FROM stock_items WHERE id = ?", (item_id,)
        ).fetchone()
        if not row:
            return None
        new_qty = row["quantity"] + delta
        if new_qty < 0:
            delta = -row["quantity"]
            new_qty = 0
        conn.execute(
            "UPDATE stock_items SET quantity = ? WHERE id = ?", (new_qty, item_id)
        )
        conn.execute(
            """INSERT INTO stock_movements (item_id, change_qty, reason, reference, created_at)
               VALUES (?, ?, ?, ?, ?)""",
            (item_id, delta, reason, reference, datetime.now().isoformat()),
        )
        return new_qty


def get_stock_movements(item_id: int | None = None, limit: int = 200) -> list[dict]:
    with get_db() as conn:
        if item_id:
            rows = conn.execute(
                """SELECT m.*, s.name AS item_name, s.sku AS sku
                   FROM stock_movements m JOIN stock_items s ON s.id = m.item_id
                   WHERE m.item_id = ? ORDER BY m.created_at DESC LIMIT ?""",
                (item_id, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                """SELECT m.*, s.name AS item_name, s.sku AS sku
                   FROM stock_movements m JOIN stock_items s ON s.id = m.item_id
                   ORDER BY m.created_at DESC LIMIT ?""",
                (limit,),
            ).fetchall()
    return [dict(r) for r in rows]


# ---------- Акты о проделанной работе (списывают материалы со склада) ----------

def create_work_act(client_name: str, description: str, items: list[dict]) -> int:
    """items: [{'item_id': int, 'quantity': float}, ...] — списывает их со склада."""
    with get_db() as conn:
        cursor = conn.execute(
            """INSERT INTO work_acts (act_number, client_name, description, created_at)
               VALUES ('', ?, ?, ?)""",
            (client_name, description, datetime.now().isoformat()),
        )
        act_id = cursor.lastrowid
        act_number = f"АКТ-{act_id:04d}"
        conn.execute(
            "UPDATE work_acts SET act_number = ? WHERE id = ?", (act_number, act_id)
        )

        for line in items:
            stock_item = conn.execute(
                "SELECT * FROM stock_items WHERE id = ?", (line["item_id"],)
            ).fetchone()
            if not stock_item:
                continue
            qty = line["quantity"]
            conn.execute(
                """INSERT INTO work_act_items
                   (act_id, item_id, sku, item_name, unit, quantity, price)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (
                    act_id, stock_item["id"], stock_item["sku"], stock_item["name"],
                    stock_item["unit"], qty, stock_item["price"],
                ),
            )
    for line in items:
        adjust_stock(line["item_id"], -line["quantity"], "act", act_number)
    return act_id


def get_work_acts() -> list[dict]:
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM work_acts ORDER BY created_at DESC"
        ).fetchall()
    return [dict(r) for r in rows]


def get_work_act(act_id: int) -> dict | None:
    with get_db() as conn:
        act = conn.execute(
            "SELECT * FROM work_acts WHERE id = ?", (act_id,)
        ).fetchone()
        if not act:
            return None
        items = conn.execute(
            "SELECT * FROM work_act_items WHERE act_id = ?", (act_id,)
        ).fetchall()
    act = dict(act)
    act["lines"] = [dict(r) for r in items]
    act["total"] = sum(i["quantity"] * i["price"] for i in act["lines"])
    return act


def delete_work_act(act_id: int):
    """Удаляет акт и возвращает списанные материалы обратно на склад."""
    act = get_work_act(act_id)
    if not act:
        return
    for line in act["lines"]:
        if line["item_id"]:
            adjust_stock(
                line["item_id"], line["quantity"], "act_cancelled", act["act_number"]
            )
    with get_db() as conn:
        conn.execute("DELETE FROM work_act_items WHERE act_id = ?", (act_id,))
        conn.execute("DELETE FROM work_acts WHERE id = ?", (act_id,))


# ---------- Инвентаризация (сверка фактических остатков) ----------

def create_inventory_check(title: str) -> int:
    with get_db() as conn:
        cursor = conn.execute(
            """INSERT INTO inventory_checks (title, status, created_at)
               VALUES (?, 'draft', ?)""",
            (title, datetime.now().isoformat()),
        )
        check_id = cursor.lastrowid
        items = conn.execute("SELECT * FROM stock_items ORDER BY name").fetchall()
        for item in items:
            conn.execute(
                """INSERT INTO inventory_check_items
                   (check_id, item_id, sku, item_name, unit, expected_qty, actual_qty)
                   VALUES (?, ?, ?, ?, ?, ?, NULL)""",
                (check_id, item["id"], item["sku"], item["name"], item["unit"], item["quantity"]),
            )
        return check_id


def get_inventory_checks() -> list[dict]:
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM inventory_checks ORDER BY created_at DESC"
        ).fetchall()
    return [dict(r) for r in rows]


def get_inventory_check(check_id: int) -> dict | None:
    with get_db() as conn:
        check = conn.execute(
            "SELECT * FROM inventory_checks WHERE id = ?", (check_id,)
        ).fetchone()
        if not check:
            return None
        items = conn.execute(
            "SELECT * FROM inventory_check_items WHERE check_id = ? ORDER BY item_name",
            (check_id,),
        ).fetchall()
    check = dict(check)
    check["lines"] = [dict(r) for r in items]
    for i in check["lines"]:
        i["diff"] = (
            None if i["actual_qty"] is None else round(i["actual_qty"] - i["expected_qty"], 3)
        )
    return check


def submit_inventory_check(check_id: int, actuals: dict[int, float]):
    """actuals: {inventory_check_item_id: фактическое количество}.
    Обновляет фактические остатки и подгоняет склад под них (сверка)."""
    diffs_to_apply = []
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM inventory_check_items WHERE check_id = ?", (check_id,)
        ).fetchall()
        for row in rows:
            if row["id"] not in actuals:
                continue
            actual = actuals[row["id"]]
            conn.execute(
                "UPDATE inventory_check_items SET actual_qty = ? WHERE id = ?",
                (actual, row["id"]),
            )
            diff = actual - row["expected_qty"]
            if diff:
                diffs_to_apply.append((row["item_id"], diff))
        conn.execute(
            """UPDATE inventory_checks
               SET status = 'completed', completed_at = ? WHERE id = ?""",
            (datetime.now().isoformat(), check_id),
        )

    # adjust_stock открывает собственное соединение — вызываем его уже
    # ПОСЛЕ того, как транзакция инвентаризации закрыта, чтобы не словить
    # "database is locked" от двух одновременно открытых соединений.
    for item_id, diff in diffs_to_apply:
        adjust_stock(item_id, diff, "inventory", f"Инвентаризация #{check_id}")


def delete_inventory_check(check_id: int):
    with get_db() as conn:
        conn.execute("DELETE FROM inventory_check_items WHERE check_id = ?", (check_id,))
        conn.execute("DELETE FROM inventory_checks WHERE id = ?", (check_id,))
