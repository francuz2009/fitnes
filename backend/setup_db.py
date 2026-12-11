# setup_db.py
from app.database import engine, Base, SessionLocal
from app.models import User
from app.auth import get_password_hash

print("🔄 1. Подключаемся к базе данных и создаем таблицы...")
try:
    # Эта команда проверяет models.py и создает ВСЕ отсутствующие таблицы
    Base.metadata.create_all(bind=engine)
    print("✅ Таблицы успешно созданы или уже существуют!")
except Exception as e:
    print(f"❌ Ошибка при создании таблиц: {e}")
    print("Проверьте, что в файле .env правильные данные для подключения к БД.")
    exit(1)

print("\n🔄 2. Создаем или обновляем администратора...")
db = SessionLocal()
email = "admin@fit.com"
password = "admin123"

admin = db.query(User).filter(User.email == email).first()

if admin:
    print(f"⚠️ Пользователь {email} уже существует. Обновляем пароль и роль...")
    admin.password_hash = get_password_hash(password)
    admin.role = "admin"
    admin.full_name = "Главный Админ"
else:
    print("✨ Создаем нового администратора...")
    new_admin = User(
        email=email,
        password_hash=get_password_hash(password),
        full_name="Главный Админ",
        role="admin",
        trainer_id=None
    )
    db.add(new_admin)

db.commit()
print("✅ ГОТОВО! Админ успешно создан/обновлен.")
print(f"   Email: {email}")
print(f"   Пароль: {password}")
db.close()