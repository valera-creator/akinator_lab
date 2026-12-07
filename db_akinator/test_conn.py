from database import engine
from sqlalchemy import text

try:
    with engine.connect() as conn:
        result = conn.execute(text("SELECT VERSION();"))
        print("Успех! Версия БД:", result.fetchone())
except Exception as e:
    print("Ошибка:", e)
