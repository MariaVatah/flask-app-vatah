
from flask_wtf import FlaskForm
from wtforms import (
    StringField,
    SelectField,
    TextAreaField,
    SubmitField,
    PasswordField
)
from wtforms.validators import (
    DataRequired,
    Email,
    Length,
    Optional,
    Regexp,
    EqualTo
)


class ContactForm(FlaskForm):
    name = StringField(
        "Ваше ім’я",
        validators=[
            DataRequired(message="Вкажіть ваше ім’я."),
            Length(
                min=4,
                max=10,
                message="Ім’я повинно містити від 4 до 10 символів."
            )
        ]
    )

    email = StringField(
        "Електронна пошта",
        validators=[
            DataRequired(message="Вкажіть електронну пошту."),
            Email(message="Введіть коректну адресу електронної пошти.")
        ]
    )

    phone = StringField(
        "Номер телефону",
        validators=[
            Optional(),
            Regexp(
                r"^\+380\d{9}$",
                message="Введіть номер у форматі +380XXXXXXXXX."
            )
        ]
    )

    subject = SelectField(
        "Тема повідомлення",
        choices=[
            ("question", "Запитання"),
            ("cooperation", "Співпраця"),
            ("suggestion", "Пропозиція"),
            ("other", "Інше")
        ],
        validators=[
            DataRequired(message="Оберіть тему повідомлення.")
        ]
    )

    message = TextAreaField(
        "Повідомлення",
        validators=[
            DataRequired(message="Введіть текст повідомлення."),
            Length(
                max=500,
                message="Повідомлення не повинно перевищувати 500 символів."
            )
        ]
    )

    submit = SubmitField("Надіслати повідомлення")


class RegistrationForm(FlaskForm):
    username = StringField(
        "Ім'я користувача",
        validators=[
            DataRequired(message="Введіть ім'я користувача."),
            Length(min=3, max=80)
        ]
    )

    email = StringField(
        "Електронна пошта",
        validators=[
            DataRequired(message="Введіть email."),
            Email(message="Введіть коректну електронну адресу.")
        ]
    )

    password = PasswordField(
        "Пароль",
        validators=[
            DataRequired(message="Введіть пароль."),
            Length(
                min=5,
                message="Пароль має містити щонайменше 5 символів."
            )
        ]
    )

    confirm_password = PasswordField(
        "Підтвердження пароля",
        validators=[
            DataRequired(message="Підтвердіть пароль."),
            EqualTo("password", message="Паролі повинні збігатися.")
        ]
    )

    submit = SubmitField("Зареєструватися")


class LoginForm(FlaskForm):
    username = StringField(
        "Ім'я користувача",
        validators=[
            DataRequired(message="Введіть ім'я користувача.")
        ]
    )

    password = PasswordField(
        "Пароль",
        validators=[
            DataRequired(message="Введіть пароль.")
        ]
    )

    submit = SubmitField("Увійти")