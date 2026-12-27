"""Тексты писем. Чистые функции — без БД и сети, легко тестируются."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class EmailMessage:
    subject: str
    text_body: str
    html_body: str


def _layout(title: str, lead: str, button_text: str, url: str, footer: str) -> str:
    """Простая адаптивная вёрстка письма: одна колонка, инлайн-стили."""
    return f"""\
<!doctype html>
<html lang="ru">
  <body style="margin:0;padding:24px;background:#f1f5f9;font-family:-apple-system,Segoe UI,Roboto,Arial,sans-serif;">
    <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:560px;margin:0 auto;background:#ffffff;border-radius:14px;border:1px solid #e2e8f0;">
      <tr>
        <td style="padding:28px 28px 8px;">
          <div style="font-size:13px;font-weight:700;letter-spacing:.08em;text-transform:uppercase;color:#059669;">Fitness AI</div>
          <h1 style="margin:12px 0 0;font-size:22px;line-height:1.3;color:#0f172a;">{title}</h1>
          <p style="margin:12px 0 0;font-size:15px;line-height:1.6;color:#475569;">{lead}</p>
        </td>
      </tr>
      <tr>
        <td style="padding:20px 28px 8px;">
          <a href="{url}" style="display:inline-block;padding:12px 22px;border-radius:10px;background:#059669;color:#ffffff;font-size:15px;font-weight:600;text-decoration:none;">{button_text}</a>
        </td>
      </tr>
      <tr>
        <td style="padding:8px 28px 28px;">
          <p style="margin:0;font-size:13px;line-height:1.6;color:#64748b;">
            Если кнопка не открывается, скопируйте ссылку в браузер:<br>
            <span style="color:#0f172a;word-break:break-all;">{url}</span>
          </p>
          <p style="margin:16px 0 0;font-size:13px;line-height:1.6;color:#64748b;">{footer}</p>
        </td>
      </tr>
    </table>
  </body>
</html>
"""


def verification_email(full_name: str, url: str, ttl_hours: int) -> EmailMessage:
    subject = "Подтвердите адрес почты — Fitness AI"
    text = (
        f"Здравствуйте, {full_name}!\n\n"
        f"Подтвердите адрес почты, чтобы активировать аккаунт Fitness AI:\n{url}\n\n"
        f"Ссылка действует {ttl_hours} ч и открывается один раз.\n"
        "Если вы не регистрировались, просто проигнорируйте письмо.\n"
    )
    html = _layout(
        title="Подтвердите адрес почты",
        lead=f"Здравствуйте, {full_name}! Остался один шаг — подтвердите почту, чтобы войти в аккаунт.",
        button_text="Подтвердить почту",
        url=url,
        footer=f"Ссылка действует {ttl_hours} ч и открывается один раз. Если вы не регистрировались, "
        "проигнорируйте это письмо.",
    )
    return EmailMessage(subject=subject, text_body=text, html_body=html)


def password_reset_email(full_name: str, url: str, ttl_minutes: int) -> EmailMessage:
    subject = "Сброс пароля — Fitness AI"
    text = (
        f"Здравствуйте, {full_name}!\n\n"
        f"Вы запросили сброс пароля. Задайте новый пароль по ссылке:\n{url}\n\n"
        f"Ссылка действует {ttl_minutes} мин и открывается один раз.\n"
        "Если это были не вы, ничего делать не нужно: пароль останется прежним, "
        "но рекомендуем сменить его, если ссылка могла попасть к другому.\n"
    )
    html = _layout(
        title="Сброс пароля",
        lead=f"Здравствуйте, {full_name}! Вы запросили сброс пароля. "
        "Задайте новый пароль по кнопке ниже.",
        button_text="Задать новый пароль",
        url=url,
        footer=f"Ссылка действует {ttl_minutes} мин и открывается один раз. "
        "Если запрос был не от вас, просто проигнорируйте письмо.",
    )
    return EmailMessage(subject=subject, text_body=text, html_body=html)


def trainer_invite_email(full_name: str, url: str, ttl_days: int) -> EmailMessage:
    subject = "Приглашение тренера — Fitness AI"
    text = (
        f"Здравствуйте, {full_name}!\n\n"
        f"Администратор платформы Fitness AI пригласил вас как тренера.\n"
        f"Задайте пароль и активируйте доступ:\n{url}\n\n"
        f"Ссылка действует {ttl_days} дн.\n"
    )
    html = _layout(
        title="Вас пригласили как тренера",
        lead=f"Здравствуйте, {full_name}! Администратор платформы создал для вас аккаунт тренера. "
        "Задайте пароль и активируйте доступ.",
        button_text="Задать пароль",
        url=url,
        footer=f"Ссылка действует {ttl_days} дн. Если приглашение неожиданное, проигнорируйте письмо.",
    )
    return EmailMessage(subject=subject, text_body=text, html_body=html)
