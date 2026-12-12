"""
Сервис для асинхронной обработки профиля клиента.
"""
from sqlalchemy.orm import Session
from app.models import User
from app.services.agent.parse_notes import extract_limitations_from_text


def extract_limitations_task(user_id: int, notes: str, db_session_factory) -> None:
    """
    Фоновая задача: извлекает ограничения из свободного текста клиента.
    Вызывается асинхронно после сохранения профиля.
    """
    db = db_session_factory()
    try:
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            print(f"❌ Пользователь {user_id} не найден")
            return

        # Извлекаем ограничения через LLM
        limitations = extract_limitations_from_text(notes)

        # Обновляем поле в БД
        user.extracted_limitations = limitations
        db.commit()

        print(f"✅ Ограничения для пользователя {user_id} обновлены: {limitations}")

    except Exception as e:
        print(f"❌ Ошибка извлечения ограничений: {e}")
        import traceback
        traceback.print_exc()
        db.rollback()
    finally:
        db.close()