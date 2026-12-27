"""Отправка писем: SMTP при настроенном хосте, иначе — вывод в лог.

Блокирующий smtplib выполняем в отдельном потоке, чтобы не тормозить
event loop: FastAPI вызывает эти функции из синхронных обработчиков.
"""
from __future__ import annotations

import asyncio
import logging
import smtplib
from email.message import EmailMessage as MIMEMessage
from email.utils import formataddr, parseaddr

from app.core.config import settings
from app.services.email_templates import EmailMessage

logger = logging.getLogger(__name__)


def _build_mime(recipient: str, message: EmailMessage) -> MIMEMessage:
    mime = MIMEMessage()
    sender_name, sender_addr = parseaddr(settings.smtp_from)
    mime["From"] = formataddr((sender_name or "Fitness AI", sender_addr))
    mime["To"] = recipient
    mime["Subject"] = message.subject
    mime.set_content(message.text_body)
    mime.add_alternative(message.html_body, subtype="html")
    return mime


def _deliver_smtp(recipient: str, mime: MIMEMessage) -> None:
    if settings.smtp_port == 465:
        client: smtplib.SMTP = smtplib.SMTP_SSL(
            settings.smtp_host, settings.smtp_port, timeout=settings.smtp_timeout_seconds
        )
    else:
        client = smtplib.SMTP(
            settings.smtp_host, settings.smtp_port, timeout=settings.smtp_timeout_seconds
        )
    try:
        client.ehlo()
        if settings.smtp_starttls and settings.smtp_port != 465:
            client.starttls()
            client.ehlo()
        if settings.smtp_user:
            client.login(settings.smtp_user, settings.smtp_password)
        client.send_message(mime)
    finally:
        try:
            client.quit()
        except smtplib.SMTPException:
            client.close()


def send_email_sync(recipient: str, message: EmailMessage) -> bool:
    """Синхронная отправка. Возвращает False, если письмо не ушло.

    В dev-режиме (smtp_host пуст) письмо печатается в лог целиком — этого
    достаточно, чтобы пройти подтверждение и сброс пароля локально.
    """
    if not settings.email_enabled:
        logger.warning(
            "SMTP не настроен — письмо для %s выведено в лог. Тема: %s\n%s",
            recipient,
            message.subject,
            message.text_body,
        )
        return False

    mime = _build_mime(recipient, message)
    try:
        _deliver_smtp(recipient, mime)
    except (smtplib.SMTPException, OSError) as exc:
        # Адрес получателя в лог не пишем целиком: только домен.
        logger.error("Не удалось отправить письмо (%s): %s", message.subject, exc)
        return False
    return True


async def send_email(recipient: str, message: EmailMessage) -> bool:
    """Асинхронная обёртка: smtplib блокирующий, уводим в поток."""
    return await asyncio.to_thread(send_email_sync, recipient, message)
