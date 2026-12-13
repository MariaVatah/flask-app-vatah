
from flask import (
    render_template,
    request,
    redirect,
    url_for,
    flash,
    make_response,
    current_app
)

from flask_login import (
    login_user,
    logout_user,
    login_required,
    current_user
)

from app import db
from app.users import users_bp
from app.users.models import User
from app.forms import RegistrationForm, LoginForm
from app.users.decorators import admin_required

@users_bp.route("/hi/<string:name>")
def greetings(name):
    name = name.upper()
    age = request.args.get("age", None, type=int)

    return render_template(
        "users/hi.html",
        name=name,
        age=age
    )


@users_bp.route("/admin")
def admin():
    return redirect(
        url_for(
            "users.greetings",
            name="administrator",
            age=45
        )
    )


@users_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("users.profile"))

    form = RegistrationForm()

    if form.validate_on_submit():
        existing_username = User.query.filter_by(
            username=form.username.data.strip()
        ).first()

        existing_email = User.query.filter_by(
            email=form.email.data.strip()
        ).first()

        if existing_username:
            flash("Це ім'я користувача вже зайняте.", "danger")
            return render_template("users/register.html", form=form)

        if existing_email:
            flash("Ця електронна пошта вже зареєстрована.", "danger")
            return render_template("users/register.html", form=form)

        user = User(
            username=form.username.data.strip(),
            email=form.email.data.strip()
        )

        user.set_password(form.password.data)

        db.session.add(user)
        db.session.commit()

        login_user(user)

        flash("Реєстрація успішна! Вітаємо!", "success")
        return redirect(url_for("users.profile"))

    return render_template("users/register.html", form=form)


@users_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("users.profile"))

    form = LoginForm()

    if form.validate_on_submit():
        user = User.query.filter_by(
            username=form.username.data.strip()
        ).first()

        if user and user.check_password(form.password.data):
            login_user(user)
            flash("Ви успішно увійшли в систему!", "success")
            return redirect(url_for("users.profile"))

        flash("Неправильний логін або пароль!", "danger")

    return render_template("users/login.html", form=form)


@users_bp.route("/profile")
@login_required
def profile():
    return render_template(
        "users/profile.html",
        username=current_user.username,
        cookies=request.cookies,
        theme=request.cookies.get("theme", "dark")
    )


@users_bp.route("/theme", methods=["POST"])
@login_required
def change_theme():
    theme = request.form.get("theme", "dark")

    if theme not in ("dark", "light"):
        flash("Невідома кольорова схема.", "danger")
        return redirect(url_for("users.profile"))

    response = make_response(
        redirect(url_for("users.profile"))
    )

    response.set_cookie(
        "theme",
        theme,
        max_age=365 * 24 * 60 * 60,
        httponly=True,
        samesite="Lax"
    )

    flash("Кольорову схему успішно змінено!", "success")

    return response


@users_bp.route("/cookies/add", methods=["POST"])
@login_required
def add_cookie():
    key = request.form.get("key", "").strip()
    value = request.form.get("value", "")
    days = request.form.get("days", type=int)

    if not key or days is None or days <= 0:
        flash("Вкажіть ключ і коректний термін дії cookie.", "danger")
        return redirect(url_for("users.profile"))

    session_cookie_name = current_app.config.get(
        "SESSION_COOKIE_NAME",
        "session"
    )

    if key == session_cookie_name:
        flash("Це зарезервований ключ сесії. Виберіть інший.", "danger")
        return redirect(url_for("users.profile"))

    response = make_response(redirect(url_for("users.profile")))

    response.set_cookie(
        key,
        value,
        max_age=days * 24 * 60 * 60,
        httponly=True,
        samesite="Lax"
    )

    flash(f"Cookie «{key}» успішно додано!", "success")
    return response


@users_bp.route("/cookies/delete", methods=["POST"])
@login_required
def delete_cookie():
    key = request.form.get("key", "").strip()

    if not key:
        flash("Вкажіть ключ cookie для видалення.", "danger")
        return redirect(url_for("users.profile"))

    session_cookie_name = current_app.config.get(
        "SESSION_COOKIE_NAME",
        "session"
    )

    if key == session_cookie_name:
        flash("Не можна видалити Cookie авторизації.", "danger")
        return redirect(url_for("users.profile"))

    if key not in request.cookies:
        flash(f"Cookie «{key}» не знайдено.", "warning")
        return redirect(url_for("users.profile"))

    response = make_response(redirect(url_for("users.profile")))
    response.delete_cookie(key)

    flash(f"Cookie «{key}» успішно видалено!", "success")
    return response


@users_bp.route("/cookies/delete-all", methods=["POST"])
@login_required
def delete_all_cookies():
    response = make_response(redirect(url_for("users.profile")))

    session_cookie_name = current_app.config.get(
        "SESSION_COOKIE_NAME",
        "session"
    )

    deleted_count = 0

    for key in request.cookies:
        if key != session_cookie_name:
            response.delete_cookie(key)
            deleted_count += 1

    flash(
        f"Видалено cookies: {deleted_count}. Сесію авторизації збережено.",
        "success"
    )

    return response


@users_bp.route("/logout", methods=["POST"])
@login_required
def logout():
    logout_user()

    flash("Ви вийшли із системи.", "info")

    return redirect(url_for("users.login"))

@users_bp.route("/users")
@admin_required
def users_list():
    users = User.query.order_by(User.id.asc()).all()
    users_count = len(users)

    return render_template(
        "users/users_list.html",
        users=users,
        users_count=users_count
    )