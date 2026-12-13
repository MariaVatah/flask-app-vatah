from flask_wtf import FlaskForm
from flask_wtf.file import FileField, FileAllowed
from wtforms import (
    StringField,
    TextAreaField,
    DecimalField,
    SelectField,
    IntegerField,
    SubmitField
)

from wtforms.validators import (
    DataRequired,
    InputRequired,
    Length,
    NumberRange,
    ValidationError,
    Email,
    Regexp
)

from app.products.database import categories_table


def validate_price_precision(form, field):
    raw_value = (field.raw_data or [""])[0].strip()

    if "." in raw_value:
        decimal_part = raw_value.rsplit(".", 1)[1]

        if len(decimal_part) > 2:
            raise ValidationError(
                "Ціна може містити не більше двох знаків після коми."
            )


class ProductForm(FlaskForm):
    name = StringField(
        "Назва товару",
        validators=[
            DataRequired(message="Введіть назву товару."),
            Length(
                min=3,
                max=120,
                message="Назва повинна містити від 3 до 120 символів."
            )
        ]
    )

    content = TextAreaField(
        "Опис товару",
        validators=[
            DataRequired(message="Введіть опис товару."),
            Length(
                max=5000,
                message="Опис не повинен перевищувати 5000 символів."
            )
        ]
    )

    price = DecimalField(
        "Ціна",
        places=2,
        validators=[
            InputRequired(message="Введіть ціну товару."),
            NumberRange(
                min=0.01,
                message="Ціна повинна бути більшою за нуль."
            ),
            validate_price_precision
        ]
    )

    category = SelectField(
        "Категорія",
        choices=[],
        validators=[
            DataRequired(message="Оберіть категорію товару.")
        ]
    )

    quantity = IntegerField(
        "Кількість",
        validators=[
            InputRequired(message="Вкажіть кількість товару."),
            NumberRange(
                min=0,
                message="Кількість не може бути від'ємною."
            )
        ]
    )

    image = FileField(
        "Зображення товару",
        validators=[
            FileAllowed(
                ["jpg", "jpeg", "png"],
                "Дозволені лише зображення PNG, JPG та JPEG."
            )
        ]
    )

    submit = SubmitField("Зберегти товар")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.category.choices = [
            (category["value"], category["name"])
            for category in categories_table.all()
        ]


class CheckoutForm(FlaskForm):
    customer_name = StringField(
        "Ім'я та прізвище",
        validators=[
            DataRequired(message="Введіть ім'я та прізвище."),
            Length(
                min=2,
                max=120,
                message="Ім'я повинно містити від 2 до 120 символів."
            )
        ]
    )

    email = StringField(
        "Електронна пошта",
        validators=[
            DataRequired(message="Введіть електронну пошту."),
            Email(message="Введіть коректну електронну пошту."),
            Length(max=120)
        ]
    )

    phone = StringField(
        "Номер телефону",
        validators=[
            DataRequired(message="Введіть номер телефону."),
            Length(
                min=10,
                max=30,
                message="Перевірте номер телефону."
            ),
            Regexp(
                r"^[+0-9() -]+$",
                message="Номер телефону містить недопустимі символи."
            )
        ]
    )

    shipping_address = StringField(
        "Адреса доставки",
        validators=[
            DataRequired(message="Введіть адресу доставки."),
            Length(max=300)
        ]
    )

    comment = TextAreaField(
        "Коментар до замовлення",
        validators=[
            Length(
                max=1000,
                message="Коментар не повинен перевищувати 1000 символів."
            )
        ]
    )

    submit = SubmitField("Підтвердити замовлення")

class CategoryForm(FlaskForm):
    name = StringField(
        "Назва категорії",
        validators=[
            DataRequired(message="Введіть назву категорії."),
            Length(
                min=2,
                max=50,
                message="Назва повинна містити від 2 до 50 символів."
            )
        ]
    )

    value = StringField(
        "Ідентифікатор категорії",
        validators=[
            DataRequired(message="Введіть ідентифікатор категорії."),
            Length(min=2, max=30),
            Regexp(
                r"^[a-z0-9_-]+$",
                message="Використовуйте лише латинські літери, цифри, дефіс і нижнє підкреслення."
            )
        ]
    )

    submit = SubmitField("Зберегти категорію")