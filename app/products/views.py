from datetime import datetime
from decimal import Decimal
from math import ceil

from flask import (
    render_template,
    abort,
    flash,
    redirect,
    url_for,
    request
)

from flask_login import current_user, login_required
from sqlalchemy.exc import SQLAlchemyError

from app import db
from app.products.models import CartItem, Order, OrderItem
from app.products import products_bp
from app.products.database import (
    products_table,
    metadata_table,
    categories_table,
    ProductQuery
)
from app.products.forms import ProductForm, CheckoutForm, CategoryForm
from app.products.utils import save_product_image
from app.users.decorators import admin_required, customer_required
from app.products.email import send_order_confirmation, send_order_status_update

@products_bp.route("/product")
@products_bp.route("/products/")
def list_products():
    products = products_table.all()

    search_query = request.args.get("q", "").strip().lower()

    if search_query:
        products = [
            product for product in products
            if search_query in product["name"].lower()
        ]

    selected_category = request.args.get("category", "")

    if selected_category:
        products = [
            product for product in products
            if product["category"] == selected_category
        ]

    sort_by = request.args.get("sort", "")

    if sort_by == "price_asc":
        products.sort(key=lambda product: Decimal(product["price"]))
    elif sort_by == "price_desc":
        products.sort(
            key=lambda product: Decimal(product["price"]),
            reverse=True
        )
    elif sort_by == "name":
        products.sort(key=lambda product: product["name"].lower())

    per_page = 6
    page = request.args.get("page", 1, type=int)
    page = max(page, 1)

    total_products = len(products)
    total_pages = ceil(total_products / per_page)

    products = products[
        (page - 1) * per_page : page * per_page
    ]

    categories = sorted(
        categories_table.all(),
        key=lambda category: category["name"].lower()
    )

    category_names = {
        category["value"]: category["name"]
        for category in categories
    }

    return render_template(
        "products/products.html",
        products=products,
        categories=categories,
        search_query=search_query,
        selected_category=selected_category,
        sort_by=sort_by,
        page=page,
        total_pages=total_pages,
        category_names=category_names,
        total_products=total_products
    )

@products_bp.route("/product/add", methods=["GET", "POST"])
@admin_required
def add_product():
    form = ProductForm()

    if form.validate_on_submit():
        try:
            image_path = save_product_image(form.image.data)

            counter = metadata_table.get(ProductQuery.key == "last_product_id")

            if counter is None:
                existing_products = products_table.all()
                next_id = max(
                    (product["id"] for product in existing_products),
                    default=0
                ) + 1
                metadata_table.insert({
                    "key": "last_product_id",
                    "value": next_id
                })
            else:
                next_id = counter["value"] + 1
                metadata_table.update(
                    {"value": next_id},
                    ProductQuery.key == "last_product_id"
                )

            product = {
                "id": next_id,
                "name": form.name.data,
                "content": form.content.data,
                "price": str(form.price.data),
                "category": form.category.data,
                "quantity": form.quantity.data,
                "image": image_path or "",
                "created_at": datetime.now().strftime(
                    "%Y-%m-%d %H:%M:%S"
                )
            }

            products_table.insert(product)

            flash(
                "Товар успішно додано!",
                "success"
            )

            return redirect(url_for("products.list_products"))

        except ValueError as error:
            flash(str(error), "error")

    elif form.is_submitted():
        flash(
            "Перевірте правильність заповнення форми.",
            "error"
        )

    return render_template(
        "products/add_product.html",
        form=form
    )

@products_bp.route("/product/<int:product_id>/edit", methods=["GET", "POST"])
@admin_required
def edit_product(product_id):
    product = products_table.get(
        lambda item: item["id"] == product_id
    )

    if product is None:
        abort(404)

    form = ProductForm()

    if form.validate_on_submit():
        try:
            new_image = save_product_image(form.image.data)

            updated_product = {
                "name": form.name.data,
                "content": form.content.data,
                "price": str(form.price.data),
                "category": form.category.data,
                "quantity": form.quantity.data,
                "image": new_image or product["image"]
            }

            products_table.update(
                updated_product,
                lambda item: item["id"] == product_id
            )

            flash("Товар успішно оновлено!", "success")
            return redirect(
                url_for("products.detail_product", product_id=product_id)
            )

        except ValueError as error:
            flash(str(error), "error")

    elif form.is_submitted():
        flash("Перевірте правильність заповнення форми.", "error")

    else:
        form.name.data = product["name"]
        form.content.data = product["content"]
        form.price.data = Decimal(product["price"])
        form.category.data = product["category"]
        form.quantity.data = product["quantity"]

    return render_template(
        "products/edit_product.html",
        form=form,
        product=product
    )

@products_bp.route("/product/<int:product_id>/delete", methods=["POST"])
@admin_required
def delete_product(product_id):
    product = products_table.get(
        lambda item: item["id"] == product_id
    )

    if product is None:
        abort(404)

    products_table.remove(
        lambda item: item["id"] == product_id
    )

    flash("Товар успішно видалено!", "success")

    return redirect(url_for("products.list_products"))

@products_bp.route("/product/<int:product_id>")
@products_bp.route("/products/<int:product_id>")
def detail_product(product_id):
    product = products_table.get(
        lambda item: item["id"] == product_id
    )

    if product is None:
        abort(404)

    return render_template(
        "products/detail_product.html",
        product=product
    )

@products_bp.route(
    "/product/<int:product_id>/add-to-cart",
    methods=["POST"]
)
@customer_required
def add_to_cart(product_id):
    from_catalog = request.form.get("source") == "catalog"

    def return_to_source():
        if from_catalog:
            return redirect(url_for("products.list_products"))

        return redirect(
            url_for("products.detail_product", product_id=product_id)
        )
       
    product = products_table.get(
        lambda item: item["id"] == product_id
    )

    if product is None:
        abort(404)

    quantity = request.form.get("quantity", type=int)

    if quantity is None or quantity < 1:
        flash("Вкажіть коректну кількість товару.", "error")
        return return_to_source()

    cart_item = CartItem.query.filter_by(
        user_id=current_user.id,
        product_id=product_id
    ).first()

    current_quantity = cart_item.quantity if cart_item else 0

    if current_quantity + quantity > product["quantity"]:
        flash(
            f"Недостатньо товару на складі. Доступно: "
            f"{product['quantity'] - current_quantity} шт.",
            "error"
        )
        return return_to_source()

    try:
        if cart_item:
            cart_item.quantity += quantity
        else:
            cart_item = CartItem(
                user_id=current_user.id,
                product_id=product_id,
                quantity=quantity
            )
            db.session.add(cart_item)

        db.session.commit()
        flash("Товар додано до кошика!", "success")

    except SQLAlchemyError:
        db.session.rollback()
        flash("Не вдалося додати товар до кошика.", "error")

    return return_to_source()

@products_bp.route("/cart")
@customer_required
def view_cart():
    cart_items = CartItem.query.filter_by(
        user_id=current_user.id
    ).all()

    cart_products = []
    total_price = Decimal("0.00")

    for cart_item in cart_items:
        product = products_table.get(
            lambda item: item["id"] == cart_item.product_id
        )

        if product is None:
            db.session.delete(cart_item)
            continue

        subtotal = Decimal(product["price"]) * cart_item.quantity
        total_price += subtotal

        cart_products.append({
            "cart_item": cart_item,
            "product": product,
            "subtotal": subtotal
        })

    db.session.commit()

    return render_template(
        "products/cart.html",
        cart_products=cart_products,
        total_price=total_price
    )

@products_bp.route(
    "/cart/update/<int:cart_item_id>",
    methods=["POST"]
)
@customer_required
def update_cart_item(cart_item_id):
    cart_item = CartItem.query.filter_by(
        id=cart_item_id,
        user_id=current_user.id
    ).first_or_404()

    product = products_table.get(
        lambda item: item["id"] == cart_item.product_id
    )

    if product is None:
        db.session.delete(cart_item)
        db.session.commit()
        flash("Товар більше не доступний у каталозі.", "error")
        return redirect(url_for("products.view_cart"))

    quantity = request.form.get("quantity", type=int)

    if quantity is None or quantity < 1:
        flash("Кількість повинна бути не меншою за 1.", "error")
    elif quantity > product["quantity"]:
        flash(
            f"На складі доступно лише {product['quantity']} шт.",
            "error"
        )
    else:
        cart_item.quantity = quantity
        db.session.commit()
        flash("Кількість товару оновлено.", "success")

    return redirect(url_for("products.view_cart"))

@products_bp.route(
    "/cart/remove/<int:cart_item_id>",
    methods=["POST"]
)
@customer_required
def remove_cart_item(cart_item_id):
    cart_item = CartItem.query.filter_by(
        id=cart_item_id,
        user_id=current_user.id
    ).first_or_404()

    db.session.delete(cart_item)
    db.session.commit()

    flash("Товар видалено з кошика.", "success")

    return redirect(url_for("products.view_cart"))

@products_bp.route("/checkout", methods=["GET", "POST"])
@customer_required
def checkout():
    form = CheckoutForm()

    form.customer_name.data = (
        form.customer_name.data or current_user.username
    )
    form.email.data = form.email.data or current_user.email

    cart_items = CartItem.query.filter_by(
        user_id=current_user.id
    ).all()

    if not cart_items:
        flash("Ваш кошик порожній.", "error")
        return redirect(url_for("products.view_cart"))

    cart_products = []
    total_price = Decimal("0.00")

    for cart_item in cart_items:
        product = products_table.get(
            lambda item: item["id"] == cart_item.product_id
        )

        if product is None:
            flash("Один із товарів більше недоступний.", "error")
            return redirect(url_for("products.view_cart"))

        if cart_item.quantity > product["quantity"]:
            flash(
                f"Недостатньо товару «{product['name']}» на складі.",
                "error"
            )
            return redirect(url_for("products.view_cart"))

        price = Decimal(product["price"])
        subtotal = price * cart_item.quantity
        total_price += subtotal

        cart_products.append({
            "cart_item": cart_item,
            "product": product,
            "price": price,
            "subtotal": subtotal
        })

    if form.validate_on_submit():
        updated_quantities = []

        try:
            order = Order(
                user_id=current_user.id,
                customer_name=form.customer_name.data,
                email=form.email.data,
                phone=form.phone.data,
                shipping_address=form.shipping_address.data,
                comment=form.comment.data,
                total_price=total_price,
                status="new"
            )

            for item in cart_products:
                product = item["product"]

                order.items.append(
                    OrderItem(
                        product_id=product["id"],
                        product_name=product["name"],
                        unit_price=item["price"],
                        quantity=item["cart_item"].quantity,
                        image=product.get("image", "")
                    )
                )

            db.session.add(order)

            for item in cart_products:
                product = item["product"]
                old_quantity = product["quantity"]
                new_quantity = old_quantity - item["cart_item"].quantity

                products_table.update(
                    {"quantity": new_quantity},
                    lambda p, pid=product["id"]: p["id"] == pid
                )

                updated_quantities.append((product["id"], old_quantity))

            db.session.flush()

            for item in cart_items:
                db.session.delete(item)

            db.session.commit()
            send_order_confirmation(order)

            flash(
                f"Замовлення №{order.id} успішно оформлено!",
                "success"
            )

            return redirect(
                url_for("products.order_detail", order_id=order.id)
            )

        except Exception:
            db.session.rollback()

            for product_id, old_quantity in updated_quantities:
                products_table.update(
                    {"quantity": old_quantity},
                    lambda p, pid=product_id: p["id"] == pid
                )

            flash(
                "Не вдалося оформити замовлення. Спробуйте ще раз.",
                "error"
            )

    return render_template(
        "products/checkout.html",
        form=form,
        cart_products=cart_products,
        total_price=total_price
    )


@products_bp.route("/orders")
@customer_required
def order_history():
    orders = Order.query.filter_by(
        user_id=current_user.id
    ).order_by(Order.created_at.desc()).all()

    return render_template(
        "products/orders.html",
        orders=orders
    )


@products_bp.route("/orders/<int:order_id>")
@login_required
def order_detail(order_id):
    order = Order.query.get_or_404(order_id)

    if order.user_id != current_user.id and not current_user.is_admin:
        abort(403)

    source = request.args.get("source", "user")

    if source == "admin" and current_user.is_admin:
        back_url = url_for("products.admin_orders")
    else:
        back_url = url_for("products.order_history")

    return render_template(
        "products/order_detail.html",
        order=order,
        back_url=back_url
    )

@products_bp.route("/admin/orders")
@admin_required
def admin_orders():
    orders = Order.query.order_by(
        Order.created_at.desc()
    ).all()

    return render_template(
        "products/admin_orders.html",
        orders=orders
    )


@products_bp.route(
    "/admin/orders/<int:order_id>/status",
    methods=["POST"]
)
@admin_required
def update_order_status(order_id):
    order = Order.query.get_or_404(order_id)

    allowed_statuses = {
        "new",
        "processing",
        "shipped",
        "completed",
        "cancelled"
    }

    new_status = request.form.get("status")

    if new_status not in allowed_statuses:
        flash("Некоректний статус замовлення.", "error")
        return redirect(url_for("products.admin_orders"))

    old_status = order.status
    order.status = new_status
    db.session.commit()

    if old_status != new_status:
        send_order_status_update(order)

    flash(
        f"Статус замовлення №{order.id} оновлено.",
        "success"
    )

    return redirect(url_for("products.admin_orders"))

@products_bp.route("/admin/categories")
@admin_required
def admin_categories():
    categories = sorted(
        categories_table.all(),
        key=lambda category: category["name"].lower()
    )

    return render_template(
        "products/admin_categories.html",
        categories=categories
    )


@products_bp.route("/admin/categories/add", methods=["GET", "POST"])
@admin_required
def add_category():
    form = CategoryForm()

    if form.validate_on_submit():
        value = form.value.data.strip().lower()
        name = form.name.data.strip()

        existing_value = categories_table.get(
            lambda category: category["value"] == value
        )

        existing_name = categories_table.get(
            lambda category: category["name"].lower() == name.lower()
        )

        if existing_value:
            flash("Категорія з таким ідентифікатором уже існує.", "error")
        elif existing_name:
            flash("Категорія з такою назвою вже існує.", "error")
        else:
            categories_table.insert({
                "value": value,
                "name": name
            })

            flash("Категорію успішно додано!", "success")
            return redirect(url_for("products.admin_categories"))

    return render_template(
        "products/category_form.html",
        form=form,
        title="Додати категорію"
    )


@products_bp.route(
    "/admin/categories/<string:category_value>/edit",
    methods=["GET", "POST"]
)
@admin_required
def edit_category(category_value):
    category = categories_table.get(
        lambda item: item["value"] == category_value
    )

    if category is None:
        abort(404)

    form = CategoryForm()

    if form.validate_on_submit():
        value = form.value.data.strip().lower()
        name = form.name.data.strip()

        existing_value = categories_table.get(
            lambda item: (
                item["value"] == value
                and item["value"] != category_value
            )
        )

        existing_name = categories_table.get(
            lambda item: (
                item["name"].lower() == name.lower()
                and item["value"] != category_value
            )
        )

        if existing_value:
            flash("Категорія з таким ідентифікатором уже існує.", "error")
        elif existing_name:
            flash("Категорія з такою назвою вже існує.", "error")
        else:
            categories_table.update(
                {"value": value, "name": name},
                lambda item: item["value"] == category_value
            )

            # Оновлюємо категорію в усіх товарах, якщо змінився ідентифікатор.
            if value != category_value:
                products_table.update(
                    {"category": value},
                    lambda product: product["category"] == category_value
                )

            flash("Категорію успішно оновлено!", "success")
            return redirect(url_for("products.admin_categories"))

    elif not form.is_submitted():
        form.name.data = category["name"]
        form.value.data = category["value"]

    return render_template(
        "products/category_form.html",
        form=form,
        title="Редагувати категорію"
    )


@products_bp.route(
    "/admin/categories/<string:category_value>/delete",
    methods=["POST"]
)
@admin_required
def delete_category(category_value):
    category = categories_table.get(
        lambda item: item["value"] == category_value
    )

    if category is None:
        abort(404)

    linked_products = products_table.search(
        lambda product: product["category"] == category_value
    )

    if linked_products:
        flash(
            "Неможливо видалити категорію: спочатку змініть категорію "
            "товарів, які до неї належать.",
            "error"
        )
    else:
        categories_table.remove(
            lambda item: item["value"] == category_value
        )
        flash("Категорію успішно видалено!", "success")

    return redirect(url_for("products.admin_categories"))