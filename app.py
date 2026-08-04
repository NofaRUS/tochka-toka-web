import os
import uuid
from functools import wraps

from flask import Flask, abort, flash, redirect, render_template, request, session, url_for
from werkzeug.utils import secure_filename

import config
import database as db

app = Flask(__name__)
app.secret_key = config.SECRET_KEY
app.config["MAX_CONTENT_LENGTH"] = config.MAX_CONTENT_LENGTH

config.UPLOAD_FOLDER.mkdir(parents=True, exist_ok=True)

db.init_db()

ADMIN_PREFIX = "/" + config.ADMIN_URL_PREFIX.strip("/")


def _allowed_image(filename: str) -> bool:
    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower() in config.ALLOWED_IMAGE_EXTENSIONS
    )


def _save_uploaded_image(file_storage) -> str:
    """Сохраняет загруженный файл и возвращает его имя, либо '' если файла нет."""
    if not file_storage or not file_storage.filename:
        return ""
    if not _allowed_image(file_storage.filename):
        flash(
            "Неподдерживаемый формат фото. Разрешены: "
            + ", ".join(sorted(config.ALLOWED_IMAGE_EXTENSIONS)),
            "error",
        )
        return ""
    ext = file_storage.filename.rsplit(".", 1)[1].lower()
    filename = f"{uuid.uuid4().hex}.{ext}"
    file_storage.save(config.UPLOAD_FOLDER / secure_filename(filename))
    return filename


def _delete_image_file(filename: str):
    if not filename:
        return
    path = config.UPLOAD_FOLDER / filename
    if path.exists():
        try:
            path.unlink()
        except OSError:
            pass


@app.context_processor
def inject_globals():
    return {
        "site_name": config.SITE_NAME,
        "site_tagline": config.SITE_TAGLINE,
        "contact_phone": config.CONTACT_PHONE,
        "contact_telegram": config.CONTACT_TELEGRAM,
    }


# ============================================================
#  Публичные страницы
# ============================================================

@app.route("/")
def index():
    return render_template(
        "index.html",
        products=db.get_products(active_only=True)[:3],
        portfolio=db.get_portfolio()[:2],
    )


@app.route("/catalog")
def catalog():
    category = request.args.get("category", "").strip()
    products = db.get_products(active_only=True)
    categories = sorted({p["category"] for p in products if p["category"]})
    if category:
        products = [p for p in products if p["category"] == category]
    return render_template(
        "catalog.html", products=products, categories=categories,
        active_category=category,
    )


@app.route("/catalog/<int:product_id>")
def product_detail(product_id):
    product = db.get_product(product_id)
    if not product or not product["is_active"]:
        abort(404)
    return render_template("product_detail.html", product=product)


@app.route("/portfolio")
def portfolio():
    return render_template("portfolio.html", items=db.get_portfolio())


@app.route("/portfolio/<int:item_id>")
def portfolio_detail(item_id):
    item = db.get_portfolio_item(item_id)
    if not item:
        abort(404)
    return render_template("portfolio_detail.html", item=item)


@app.route("/price")
def price():
    return render_template("price.html", items=db.get_price_list())


@app.route("/centers")
def centers():
    return render_template("centers.html", items=db.get_service_centers())


@app.route("/order", methods=["POST"])
def create_order():
    product_id = request.form.get("product_id") or None
    product_name = request.form.get("product_name", "").strip()
    name = request.form.get("name", "").strip()
    phone = request.form.get("phone", "").strip()
    message = request.form.get("message", "").strip()

    if not name or not phone:
        flash("Пожалуйста, укажите имя и телефон.", "error")
        return redirect(request.referrer or url_for("index"))

    order_id = db.create_order(product_id, product_name, name, phone, message)
    _notify_telegram(order_id, product_name, name, phone, message)
    return render_template("order_success.html", order_id=order_id)


def _notify_telegram(order_id, product_name, name, phone, message):
    """Дублирует заявку в тот же админ-чат Telegram, куда пишет бот."""
    if not config.BOT_TOKEN or not config.ADMIN_CHAT_ID:
        return
    import requests

    text = f"🌐 <b>Новая заявка с сайта #{order_id}</b>\n\n👤 {name}\n📱 {phone}\n"
    if product_name:
        text += f"🛠 Интересует: {product_name}\n"
    if message:
        text += f"💬 {message}\n"
    try:
        requests.post(
            f"https://api.telegram.org/bot{config.BOT_TOKEN}/sendMessage",
            json={
                "chat_id": config.ADMIN_CHAT_ID,
                "text": text,
                "parse_mode": "HTML",
            },
            timeout=5,
        )
    except Exception:
        pass  # заявка уже сохранена в базе — сайт не должен падать из-за Telegram


@app.errorhandler(404)
def not_found(_e):
    return render_template("404.html"), 404


@app.errorhandler(413)
def too_large(_e):
    flash("Файл слишком большой. Максимальный размер фото — 8 МБ.", "error")
    return redirect(request.referrer or url_for("index"))


# ============================================================
#  Скрытая админ-панель — без ссылок из публичной части,
#  закрыта паролем и не индексируется поисковиками.
# ============================================================

def admin_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not session.get("admin_ok"):
            return redirect(url_for("admin_login"))
        return f(*args, **kwargs)
    return wrapper


@app.route(f"{ADMIN_PREFIX}/login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        if request.form.get("password") == config.ADMIN_PASSWORD:
            session["admin_ok"] = True
            return redirect(url_for("admin_dashboard"))
        flash("Неверный пароль.", "error")
    return render_template("admin/login.html")


@app.route(f"{ADMIN_PREFIX}/logout")
def admin_logout():
    session.pop("admin_ok", None)
    return redirect(url_for("admin_login"))


@app.route(ADMIN_PREFIX)
@admin_required
def admin_dashboard():
    stats = {
        "products": len(db.get_products(active_only=False)),
        "portfolio": len(db.get_portfolio()),
        "orders_new": len(db.get_orders(status="new")),
        "price_items": len(db.get_price_list()),
        "centers": len(db.get_service_centers()),
    }
    return render_template("admin/dashboard.html", stats=stats)


@app.route(f"{ADMIN_PREFIX}/orders")
@admin_required
def admin_orders():
    return render_template("admin/orders.html", orders=db.get_orders())


@app.route(f"{ADMIN_PREFIX}/orders/<int:order_id>/handled")
@admin_required
def admin_order_handled(order_id):
    db.mark_order_handled(order_id)
    return redirect(url_for("admin_orders"))


@app.route(f"{ADMIN_PREFIX}/products", methods=["GET", "POST"])
@admin_required
def admin_products():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        if not name:
            flash("Укажите название товара.", "error")
        else:
            image = _save_uploaded_image(request.files.get("image"))
            db.add_product(
                name=name,
                category=request.form.get("category", "").strip(),
                price=request.form.get("price", "").strip(),
                description=request.form.get("description", "").strip(),
                specs=request.form.get("specs", "").strip(),
                image=image,
            )
            flash("Товар добавлен.", "success")
        return redirect(url_for("admin_products"))
    return render_template("admin/products.html", products=db.get_products(active_only=False))


@app.route(f"{ADMIN_PREFIX}/products/<int:product_id>/toggle")
@admin_required
def admin_product_toggle(product_id):
    db.toggle_product_active(product_id)
    return redirect(url_for("admin_products"))


@app.route(f"{ADMIN_PREFIX}/products/<int:product_id>/delete")
@admin_required
def admin_product_delete(product_id):
    product = db.get_product(product_id)
    if product:
        _delete_image_file(product["image"])
    db.delete_product(product_id)
    return redirect(url_for("admin_products"))


@app.route(f"{ADMIN_PREFIX}/portfolio", methods=["GET", "POST"])
@admin_required
def admin_portfolio():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        if not title:
            flash("Укажите название работы.", "error")
        else:
            image = _save_uploaded_image(request.files.get("image"))
            db.add_portfolio_item(
                title=title,
                description=request.form.get("description", "").strip(),
                tag=request.form.get("tag", "").strip(),
                image=image,
            )
            flash("Работа добавлена в портфолио.", "success")
        return redirect(url_for("admin_portfolio"))
    return render_template("admin/portfolio.html", items=db.get_portfolio())


@app.route(f"{ADMIN_PREFIX}/portfolio/<int:item_id>/delete")
@admin_required
def admin_portfolio_delete(item_id):
    item = db.get_portfolio_item(item_id)
    if item:
        _delete_image_file(item["image"])
    db.delete_portfolio_item(item_id)
    return redirect(url_for("admin_portfolio"))


@app.route(f"{ADMIN_PREFIX}/price", methods=["GET", "POST"])
@admin_required
def admin_price():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        price = request.form.get("price", "").strip()
        if not name or not price:
            flash("Укажите название и цену.", "error")
        else:
            db.add_price_item(name, price)
            flash("Позиция добавлена в прайс-лист.", "success")
        return redirect(url_for("admin_price"))
    return render_template("admin/price.html", items=db.get_price_list())


@app.route(f"{ADMIN_PREFIX}/price/<int:item_id>/delete")
@admin_required
def admin_price_delete(item_id):
    db.delete_price_item(item_id)
    return redirect(url_for("admin_price"))


@app.route(f"{ADMIN_PREFIX}/centers", methods=["GET", "POST"])
@admin_required
def admin_centers():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        address = request.form.get("address", "").strip()
        if not name or not address:
            flash("Укажите название и адрес.", "error")
        else:
            db.add_service_center(name, address)
            flash("Сервисный центр добавлен.", "success")
        return redirect(url_for("admin_centers"))
    return render_template("admin/centers.html", items=db.get_service_centers())


@app.route(f"{ADMIN_PREFIX}/centers/<int:center_id>/delete")
@admin_required
def admin_center_delete(center_id):
    db.delete_service_center(center_id)
    return redirect(url_for("admin_centers"))


@app.route("/robots.txt")
def robots():
    return (
        f"User-agent: *\nDisallow: {ADMIN_PREFIX}/\n",
        200,
        {"Content-Type": "text/plain"},
    )


if __name__ == "__main__":
    app.run(debug=True, port=5000)
