
import pytest

from app import create_app, db
from app.users.models import User


@pytest.fixture
def app():
    app = create_app("testing")

    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


def add_test_user():
    user = User(
        username="testuser",
        email="test@example.com"
    )
    user.set_password("Test12345")

    db.session.add(user)
    db.session.commit()

    return user


def login(client):
    return client.post(
        "/users/login",
        data={
            "username": "testuser",
            "password": "Test12345"
        }
    )


# 1. Перевірка сторінок реєстрації та входу

def test_register_page(client):
    response = client.get("/users/register")

    assert response.status_code == 200
    assert "Реєстрація".encode() in response.data


def test_login_page(client):
    response = client.get("/users/login")

    assert response.status_code == 200
    assert "Вхід до акаунту".encode() in response.data


# 2. Перевірка реєстрації та збереження користувача

def test_user_registration(client, app):
    response = client.post(
        "/users/register",
        data={
            "username": "newuser",
            "email": "new@example.com",
            "password": "Test12345",
            "confirm_password": "Test12345"
        },
        follow_redirects=True
    )

    assert response.status_code == 200
    assert "newuser".encode() in response.data

    with app.app_context():
        user = User.query.filter_by(username="newuser").first()

        assert user is not None
        assert user.email == "new@example.com"
        assert user.password != "Test12345"
        assert user.check_password("Test12345")


def test_registration_duplicate_username(client, app):
    add_test_user()

    response = client.post(
        "/users/register",
        data={
            "username": "testuser",
            "email": "another@example.com",
            "password": "Test12345",
            "confirm_password": "Test12345"
        }
    )

    assert response.status_code == 200

    with app.app_context():
        assert User.query.count() == 1


def test_registration_duplicate_email(client, app):
    add_test_user()

    response = client.post(
        "/users/register",
        data={
            "username": "anotheruser",
            "email": "test@example.com",
            "password": "Test12345",
            "confirm_password": "Test12345"
        }
    )

    assert response.status_code == 200

    with app.app_context():
        assert User.query.count() == 1


def test_registration_invalid_email(client, app):
    response = client.post(
        "/users/register",
        data={
            "username": "newuser",
            "email": "invalid-email",
            "password": "Test12345",
            "confirm_password": "Test12345"
        }
    )

    assert response.status_code == 200

    with app.app_context():
        assert User.query.count() == 0


# 3. Перевірка входу та виходу

def test_login_success(client, app):
    add_test_user()

    response = login(client)

    assert response.status_code == 302
    assert response.location.endswith("/users/profile")


def test_login_wrong_password(client, app):
    add_test_user()

    response = client.post(
        "/users/login",
        data={
            "username": "testuser",
            "password": "WrongPassword"
        }
    )

    assert response.status_code == 200
    assert "Неправильний логін або пароль!".encode() in response.data


def test_profile_requires_login(client):
    response = client.get("/users/profile")

    assert response.status_code == 302
    assert "/users/login" in response.location


def test_profile_after_login(client, app):
    add_test_user()
    login(client)

    response = client.get("/users/profile")

    assert response.status_code == 200
    assert "testuser".encode() in response.data


def test_logout(client, app):
    add_test_user()
    login(client)

    response = client.post("/users/logout")

    assert response.status_code == 302
    assert response.location.endswith("/users/login")

    profile_response = client.get("/users/profile")

    assert profile_response.status_code == 302
    assert "/users/login" in profile_response.location


# 4. Перевірка списку користувачів

def test_users_list_requires_login(client):
    response = client.get("/users/users")

    assert response.status_code == 302
    assert "/users/login" in response.location


def test_users_list(client, app):
    add_test_user()
    login(client)

    response = client.get("/users/users")

    assert response.status_code == 200
    assert "testuser".encode() in response.data
    assert "Загальна кількість користувачів:".encode() in response.data


def test_users_list_empty(client, app):
    user = User(
        username="testuser",
        email="test@example.com"
    )
    user.set_password("Test12345")

    db.session.add(user)
    db.session.commit()

    # Видаляємо користувача, щоб перевірити порожній список.
    db.session.delete(user)
    db.session.commit()

    # Для доступу до списку створюємо авторизованого користувача.
    user = add_test_user()
    login(client)

    db.session.delete(user)
    db.session.commit()

    response = client.get("/users/users")

    assert response.status_code == 200
    assert "Поки що немає зареєстрованих користувачів.".encode() in response.data