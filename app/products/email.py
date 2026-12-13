
import logging
import smtplib

from email.message import EmailMessage
from flask import current_app


logger = logging.getLogger(__name__)


def send_email(recipient, subject, body):
    """
    Відправляє електронний лист через SMTP.
    Повертає True у разі успіху та False у разі помилки.
    """

    config = current_app.config

    mail_server = config.get("MAIL_SERVER")
    mail_port = config.get("MAIL_PORT", 587)
    mail_username = config.get("MAIL_USERNAME")
    mail_password = config.get("MAIL_PASSWORD")
    sender = config.get("MAIL_DEFAULT_SENDER") or mail_username

    if not all([mail_server, mail_username, mail_password, sender, recipient]):
        logger.warning(
            "Email не відправлено: SMTP налаштування відсутні або неповні."
        )
        return False

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = sender
    message["To"] = recipient
    message.set_content(body)

    try:
        with smtplib.SMTP(mail_server, mail_port, timeout=15) as server:
            if config.get("MAIL_USE_TLS", True):
                server.starttls()

            server.login(mail_username, mail_password)
            server.send_message(message)

        logger.info("Email успішно відправлено отримувачу %s", recipient)
        return True

    except (smtplib.SMTPException, OSError) as error:
        logger.exception("Помилка відправлення email: %s", error)
        return False


def send_order_confirmation(order):
    """Надсилає покупцю підтвердження оформлення замовлення."""

    items_text = []

    for item in order.items:
        subtotal = item.unit_price * item.quantity

        items_text.append(
            f"- {item.product_name}: "
            f"{item.quantity} шт. × {item.unit_price:.2f} грн "
            f"= {subtotal:.2f} грн"
        )

    body = (
        f"Вітаємо, {order.customer_name}!\n\n"
        f"Ваше замовлення №{order.id} успішно оформлено.\n\n"
        f"Товари:\n"
        + "\n".join(items_text)
        + f"\n\nЗагальна сума: {order.total_price:.2f} грн\n"
        + f"Статус замовлення: {order.status}\n\n"
        + "Дякуємо за покупку!"
    )

    return send_email(
        recipient=order.email,
        subject=f"Підтвердження замовлення №{order.id}",
        body=body
    )

def send_order_status_update(order):
    """Надсилає покупцю повідомлення про зміну статусу замовлення."""

    status_labels = {
        "new": "Нове",
        "processing": "В обробці",
        "shipped": "Відправлено",
        "completed": "Завершено",
        "cancelled": "Скасовано",
    }

    status = status_labels.get(order.status, order.status)

    body = (
        f"Вітаємо, {order.customer_name}!\n\n"
        f"Статус вашого замовлення №{order.id} змінено.\n"
        f"Новий статус: {status}\n\n"
        "Дякуємо, що обрали наш магазин!"
    )

    return send_email(
        recipient=order.email,
        subject=f"Оновлення статусу замовлення №{order.id}",
        body=body
    )