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

from app.products import products_bp
from app.products.database import products_table, metadata_table, ProductQuery
from app.products.forms import ProductForm
from app.products.utils import save_product_image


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

    categories = sorted({
        product["category"]
        for product in products_table.all()
    })

    return render_template(
        "products/products.html",
        products=products,
        categories=categories,
        search_query=search_query,
        selected_category=selected_category,
        sort_by=sort_by,
        page=page,
        total_pages=total_pages,
        total_products=total_products
    )

@products_bp.route("/product/add", methods=["GET", "POST"])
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