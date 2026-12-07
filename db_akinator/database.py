from sqlalchemy import create_engine, URL, text
from dotenv import load_dotenv
import os
from sqlalchemy.orm import sessionmaker


def get_database_url():
    load_dotenv()

    DB_HOST = os.getenv("DB_HOST")
    DB_PORT = os.getenv("DB_PORT")
    DB_USER = os.getenv("DB_USER")
    DB_PASSWORD = os.getenv("DB_PASSWORD")
    DB_NAME = os.getenv("DB_NAME")

    return f"mariadb+pymysql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"


engine = create_engine(
    url=get_database_url(),
    # echo=True,
    isolation_level="READ COMMITTED",
    pool_size=10,
    max_overflow=15
)
