from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from dotenv import load_dotenv
import os

from .models import Base, Player, Game, GameStepAnswer, Question, Universe, Hero, HeroQuestion  # noqa


def get_database_url():
    load_dotenv()

    DB_HOST = os.getenv("DB_HOST")
    DB_PORT = os.getenv("DB_PORT")
    DB_USER = os.getenv("DB_USER")
    DB_PASSWORD = os.getenv("DB_PASSWORD")
    DB_NAME = os.getenv("DB_NAME")

    return f"mariadb+pymysql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"


# старые функции
# def create_tables():
#     # Создание таблиц (если их нет)
#     print("Создание таблиц")
#     Base.metadata.create_all(engine)
#     print("Таблицы созданы\n")
#
#
# def delete_tables():
#     # Создание таблиц (если их нет)
#     print("Удаление таблиц")
#     Base.metadata.drop_all(bind=engine)
#     print("Таблицы удалены\n")


engine = create_engine(
    url=get_database_url(),
    isolation_level="READ COMMITTED",
    pool_size=10,
    max_overflow=15
)

SessionLocal = sessionmaker(bind=engine)
