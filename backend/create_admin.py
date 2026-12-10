from app.database import SessionLocal
from app.models import User
from app.auth import get_password_hash

db = SessionLocal()

email = "admin@fit.com"
password = "admin123"

# Проверяем, есть ли уже такой пользователь
admin = db.query(User).filter(User.email == email).first()

if admin:
    print(f"⚠️ Пользователь {email} уже существует. Обновляем пароль на правильный...")
    admin.password_hash = get_password_hash(password)
    admin.role = "admin" # На всякий случай принудительно ставим роль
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