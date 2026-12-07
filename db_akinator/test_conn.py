from sqlalchemy import text

from db_akinator.database import SessionLocal


def test():
    session = SessionLocal()
    try:
        result = session.execute(text("SELECT VERSION();"))
        version = result.fetchone()
        print("не сломалось ничего:", version)

    except Exception as e:
        print("ошибка сессии:", e)
        session.rollback()
    finally:
        session.close()
        print("сессия закрыта.")


test()
