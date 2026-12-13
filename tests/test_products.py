import pytest
import uuid
from tinydb import TinyDB

from run import app as flask_app
from app import db
from app.users.models import User
import app.products.views as product_views


VALID_PRODUCT = {
    "name": "Test Product",
    "content": "Test product description",
    "price": "123.45",
    "category": "electronics",
    "quantity": "3",
}


@pytest.fixture
def client(tmp_path, monkeypatch):
    tiny_db = TinyDB(str(tmp_path / "test_products.json"))
    table = tiny_db.table("products")
    metadata = tiny_db.table("metadata")
    categories = tiny_db.table("categories")

    monkeypatch.setattr(product_views, "products_table", table)
    monkeypatch.setattr(product_views, "metadata_table", metadata)
    monkeypatch.setattr(product_views, "categories_table", categories)

    monkeypatch.setitem(flask_app.config, "TESTING", True)
    monkeypatch.setitem(flask_app.config, "WTF_CSRF_ENABLED", False)
    monkeypatch.setitem(flask_app.config, "SECRET_KEY", "test-secret")

    with flask_app.app_context():
        db.create_all()

        from app.products.models import Order, OrderItem

        OrderItem.query.filter(
            ~OrderItem.order_id.in_(
                db.session.query(Order.id)
            )
        ).delete(synchronize_session=False)

        db.session.commit()

        username = f"pytest_admin_{uuid.uuid4().hex[:8]}"

        admin = User(
            username=username,
            email=f"{username}@example.com",
            role="admin"
        )
        admin.set_password("Test12345")

        db.session.add(admin)
        db.session.commit()

        admin_id = admin.id

        customer_username = f"pytest_customer_{uuid.uuid4().hex[:8]}"

        customer = User(
            username=customer_username,
            email=f"{customer_username}@example.com",
            role="customer"
        )
        customer.set_password("Test12345")

        db.session.add(customer)
        db.session.commit()

        customer_id = customer.id

    test_client = flask_app.test_client()

    test_client.post(
        "/users/login",
        data={
            "username": username,
            "password": "Test12345"
        }
    )

    customer_client = flask_app.test_client()

    customer_client.post(
        "/users/login",
        data={
            "username": customer_username,
            "password": "Test12345"
        }
    )

    yield test_client, table, metadata, categories, customer_client

    with flask_app.app_context():
        from app.products.models import CartItem, Order

        customer_orders = Order.query.filter_by(
            user_id=customer_id
        ).all()

        for order in customer_orders:
            db.session.delete(order)

        CartItem.query.filter_by(
            user_id=customer_id
        ).delete(synchronize_session=False)

        admin = db.session.get(User, admin_id)

        if admin:
            admin_orders = Order.query.filter_by(
                user_id=admin_id
            ).all()

            for order in admin_orders:
                db.session.delete(order)

            CartItem.query.filter_by(
                user_id=admin_id
            ).delete(synchronize_session=False)

            db.session.delete(admin)

        customer = db.session.get(User, customer_id)

        if customer:
            db.session.delete(customer)

        db.session.commit()
        db.session.remove()

    tiny_db.close()


def test_products_list_page(client):
    test_client, table, metadata, categories, customer_client = client

    response = test_client.get("/product")

    assert response.status_code == 200


def test_add_product_page(client):
    test_client, table, metadata, categories, customer_client = client

    response = test_client.get("/product/add")

    assert response.status_code == 200


def test_add_product(client):
    test_client, table, metadata, categories, customer_client = client

    response = test_client.post("/product/add", data=VALID_PRODUCT)

    assert response.status_code == 302

    products = table.all()
    assert len(products) == 1
    assert products[0]["name"] == "Test Product"
    assert products[0]["id"] == 1
    assert products[0]["created_at"]
    assert products[0]["image"] == ""


def test_add_product_invalid_data(client):
    test_client, table, metadata, categories, customer_client = client

    invalid_data = VALID_PRODUCT.copy()
    invalid_data["name"] = "AB"
    invalid_data["price"] = "-10"

    response = test_client.post("/product/add", data=invalid_data)

    assert response.status_code == 200
    assert len(table.all()) == 0


def test_product_detail(client):
    test_client, table, metadata, categories, customer_client = client

    test_client.post("/product/add", data=VALID_PRODUCT)

    response = test_client.get("/product/1")

    assert response.status_code == 200
    assert b"Test Product" in response.data


def test_product_detail_not_found(client):
    test_client, table, metadata, categories, customer_client = client

    response = test_client.get("/product/999")

    assert response.status_code == 404


def test_edit_product(client):
    test_client, table, metadata, categories, customer_client = client

    test_client.post("/product/add", data=VALID_PRODUCT)

    original_product = table.get(lambda item: item["id"] == 1)
    original_created_at = original_product["created_at"]

    updated_data = VALID_PRODUCT.copy()
    updated_data["name"] = "Updated Product"
    updated_data["price"] = "200.00"

    response = test_client.post(
        "/product/1/edit",
        data=updated_data
    )

    assert response.status_code == 302

    updated_product = table.get(lambda item: item["id"] == 1)

    assert updated_product["name"] == "Updated Product"
    assert updated_product["price"] == "200.00"
    assert updated_product["id"] == 1
    assert updated_product["created_at"] == original_created_at


def test_edit_product_page(client):
    test_client, table, metadata, categories, customer_client = client

    test_client.post("/product/add", data=VALID_PRODUCT)

    response = test_client.get("/product/1/edit")

    assert response.status_code == 200
    assert b"Test Product" in response.data


def test_delete_product(client):
    test_client, table, metadata, categories, customer_client = client

    test_client.post("/product/add", data=VALID_PRODUCT)

    response = test_client.post("/product/1/delete")

    assert response.status_code == 302
    assert len(table.all()) == 0


def test_delete_product_not_found(client):
    test_client, table, metadata, categories, customer_client = client

    response = test_client.post("/product/999/delete")

    assert response.status_code == 404

def test_admin_categories_page(client):
    test_client, table, metadata, categories, customer_client = client

    response = test_client.get("/admin/categories")

    assert response.status_code == 200


def test_add_category(client):
    test_client, table, metadata, categories, customer_client = client

    response = test_client.post(
        "/admin/categories/add",
        data={
            "name": "Електроніка",
            "value": "electronics"
        }
    )

    assert response.status_code == 302

    category = categories.get(
        lambda item: item["value"] == "electronics"
    )

    assert category is not None
    assert category["name"] == "Електроніка"

def test_edit_category(client):
    test_client, table, metadata, categories, customer_client = client

    test_client.post(
        "/admin/categories/add",
        data={
            "name": "Електроніка",
            "value": "electronics"
        }
    )

    response = test_client.post(
        "/admin/categories/electronics/edit",
        data={
            "name": "Техніка",
            "value": "technology"
        }
    )

    assert response.status_code == 302

    category = categories.get(
        lambda item: item["value"] == "technology"
    )

    assert category is not None
    assert category["name"] == "Техніка"


def test_delete_category(client):
    test_client, table, metadata, categories, customer_client = client

    test_client.post(
        "/admin/categories/add",
        data={
            "name": "Тестова категорія",
            "value": "test_category"
        }
    )

    response = test_client.post(
        "/admin/categories/test_category/delete"
    )

    assert response.status_code == 302

    category = categories.get(
        lambda item: item["value"] == "test_category"
    )

    assert category is None


def test_delete_category_with_products(client):
    test_client, table, metadata, categories, customer_client = client

    test_client.post(
        "/admin/categories/add",
        data={
            "name": "Електроніка",
            "value": "electronics"
        }
    )

    test_client.post("/product/add", data=VALID_PRODUCT)

    response = test_client.post(
        "/admin/categories/electronics/delete"
    )

    assert response.status_code == 302

    category = categories.get(
        lambda item: item["value"] == "electronics"
    )

    assert category is not None

def test_add_to_cart(client):
    test_client, table, metadata, categories, customer_client = client

    test_client.post("/product/add", data=VALID_PRODUCT)

    response = customer_client.post(
        "/product/1/add-to-cart",
        data={"quantity": "2"}
    )

    assert response.status_code == 302

    cart_response = customer_client.get("/cart")

    assert cart_response.status_code == 200
    assert b"Test Product" in cart_response.data

def test_update_cart_item(client):
    test_client, table, metadata, categories, customer_client = client

    test_client.post("/product/add", data=VALID_PRODUCT)

    customer_client.post(
        "/product/1/add-to-cart",
        data={"quantity": "1"}
    )

    from app.products.models import CartItem

    with flask_app.app_context():
        cart_item = CartItem.query.first()
        cart_item_id = cart_item.id

    response = customer_client.post(
        f"/cart/update/{cart_item_id}",
        data={"quantity": "2"}
    )

    assert response.status_code == 302

    with flask_app.app_context():
        cart_item = db.session.get(CartItem, cart_item_id)
        assert cart_item.quantity == 2

def test_remove_cart_item(client):
    test_client, table, metadata, categories, customer_client = client

    test_client.post("/product/add", data=VALID_PRODUCT)

    customer_client.post(
        "/product/1/add-to-cart",
        data={"quantity": "1"}
    )

    from app.products.models import CartItem

    with flask_app.app_context():
        cart_item = CartItem.query.first()
        cart_item_id = cart_item.id

    response = customer_client.post(
        f"/cart/remove/{cart_item_id}"
    )

    assert response.status_code == 302

    with flask_app.app_context():
        cart_item = db.session.get(CartItem, cart_item_id)
        assert cart_item is None

def test_cart_requires_login(client):
    test_client, table, metadata, categories, customer_client = client

    anonymous_client = flask_app.test_client()

    response = anonymous_client.get("/cart")

    assert response.status_code == 302
    assert "/users/login" in response.location

def test_add_to_cart_invalid_quantity(client):
    test_client, table, metadata, categories, customer_client = client

    test_client.post("/product/add", data=VALID_PRODUCT)

    response = customer_client.post(
        "/product/1/add-to-cart",
        data={"quantity": "0"}
    )

    assert response.status_code == 302

    from app.products.models import CartItem

    with flask_app.app_context():
        assert CartItem.query.count() == 0


def test_add_to_cart_exceeds_stock(client):
    test_client, table, metadata, categories, customer_client = client

    test_client.post("/product/add", data=VALID_PRODUCT)

    response = customer_client.post(
        "/product/1/add-to-cart",
        data={"quantity": "10"}
    )

    assert response.status_code == 302

    from app.products.models import CartItem

    with flask_app.app_context():
        assert CartItem.query.count() == 0

def _place_test_order(test_client, customer_client):
    """Створює замовлення та повертає відповідь і ID саме цього замовлення."""
    from app.products.models import Order

    test_client.post("/product/add", data=VALID_PRODUCT)

    customer_client.post(
        "/product/1/add-to-cart",
        data={"quantity": "2"}
    )

    response = customer_client.post(
        "/checkout",
        data={
            "customer_name": "Test Customer",
            "email": "customer@example.com",
            "phone": "+380991234567",
            "shipping_address": "Test Street 10",
            "comment": "Test order"
        }
    )

    with customer_client.session_transaction() as session:
        customer_id = int(session["_user_id"])

    with flask_app.app_context():
        order = (
            Order.query
            .filter_by(user_id=customer_id)
            .order_by(Order.id.desc())
            .first()
        )
        order_id = order.id if order else None

    return response, order_id


def test_checkout_success(client, monkeypatch):
    test_client, table, metadata, categories, customer_client = client

    email_calls = []
    monkeypatch.setattr(
        product_views,
        "send_order_confirmation",
        lambda order: email_calls.append(order.id)
    )

    response, order_id = _place_test_order(test_client, customer_client)

    assert response.status_code == 302
    assert order_id is not None
    assert response.location.endswith(f"/orders/{order_id}")

    from app.products.models import Order, OrderItem

    with flask_app.app_context():
        order = db.session.get(Order, order_id)

        assert order is not None
        assert order.customer_name == "Test Customer"
        assert order.email == "customer@example.com"
        assert float(order.total_price) == 246.90
        assert order.status == "new"

        items = OrderItem.query.filter_by(order_id=order_id).all()
        assert len(items) == 1
        assert items[0].quantity == 2
        assert email_calls == [order_id]


def test_checkout_empty_cart(client):
    test_client, table, metadata, categories, customer_client = client

    response = customer_client.post(
        "/checkout",
        data={
            "customer_name": "Test Customer",
            "email": "customer@example.com",
            "phone": "+380991234567",
            "shipping_address": "Test Street 10"
        }
    )

    assert response.status_code == 302
    assert "/cart" in response.location


def test_checkout_updates_stock_and_clears_cart(client):
    test_client, table, metadata, categories, customer_client = client

    response, order_id = _place_test_order(test_client, customer_client)
    assert response.status_code == 302
    assert order_id is not None

    product = table.get(lambda item: item["id"] == 1)
    assert product["quantity"] == 1

    from app.products.models import CartItem

    with customer_client.session_transaction() as session:
        customer_id = int(session["_user_id"])

    with flask_app.app_context():
        assert CartItem.query.filter_by(user_id=customer_id).count() == 0


def test_order_history(client):
    test_client, table, metadata, categories, customer_client = client

    response, order_id = _place_test_order(test_client, customer_client)
    assert response.status_code == 302
    assert order_id is not None

    history_response = customer_client.get("/orders")
    assert history_response.status_code == 200

    from app.products.models import Order

    with flask_app.app_context():
        order = db.session.get(Order, order_id)
        assert order is not None
        assert order.user_id is not None


def test_customer_can_view_own_order(client):
    test_client, table, metadata, categories, customer_client = client

    response, order_id = _place_test_order(test_client, customer_client)
    assert response.status_code == 302
    assert order_id is not None

    detail_response = customer_client.get(f"/orders/{order_id}")
    assert detail_response.status_code == 200


def test_customer_cannot_view_another_users_order(client):
    test_client, table, metadata, categories, customer_client = client

    from app.products.models import Order

    with flask_app.app_context():
        admin = User.query.filter_by(role="admin").order_by(User.id.desc()).first()

        order = Order(
            user_id=admin.id,
            customer_name="Admin Customer",
            email=admin.email,
            phone="+380991234567",
            shipping_address="Admin Street 10",
            total_price=100,
            status="new"
        )
        db.session.add(order)
        db.session.commit()
        order_id = order.id

    response = customer_client.get(f"/orders/{order_id}")
    assert response.status_code == 403

    with flask_app.app_context():
        order = db.session.get(Order, order_id)
        if order:
            db.session.delete(order)
            db.session.commit()


def test_admin_orders_page(client):
    test_client, table, metadata, categories, customer_client = client

    response, order_id = _place_test_order(test_client, customer_client)
    assert response.status_code == 302
    assert order_id is not None

    admin_response = test_client.get("/admin/orders")
    assert admin_response.status_code == 200


def test_admin_can_update_order_status(client, monkeypatch):
    test_client, table, metadata, categories, customer_client = client

    response, order_id = _place_test_order(test_client, customer_client)
    assert response.status_code == 302
    assert order_id is not None

    email_calls = []
    monkeypatch.setattr(
        product_views,
        "send_order_status_update",
        lambda order: email_calls.append(order.status)
    )

    from app.products.models import Order

    response = test_client.post(
        f"/admin/orders/{order_id}/status",
        data={"status": "shipped"}
    )
    assert response.status_code == 302

    with flask_app.app_context():
        order = db.session.get(Order, order_id)
        assert order.status == "shipped"
        assert email_calls == ["shipped"]


def test_admin_cannot_set_invalid_order_status(client):
    test_client, table, metadata, categories, customer_client = client

    response, order_id = _place_test_order(test_client, customer_client)
    assert response.status_code == 302
    assert order_id is not None

    from app.products.models import Order

    response = test_client.post(
        f"/admin/orders/{order_id}/status",
        data={"status": "invalid_status"}
    )
    assert response.status_code == 302

    with flask_app.app_context():
        order = db.session.get(Order, order_id)
        assert order.status == "new"


def test_customer_cannot_update_order_status(client):
    test_client, table, metadata, categories, customer_client = client

    response, order_id = _place_test_order(test_client, customer_client)
    assert response.status_code == 302
    assert order_id is not None

    from app.products.models import Order

    response = customer_client.post(
        f"/admin/orders/{order_id}/status",
        data={"status": "shipped"}
    )
    assert response.status_code in (302, 403)

    with flask_app.app_context():
        order = db.session.get(Order, order_id)
        assert order.status == "new"