from db_akinator.database import SessionLocal
from db_akinator.models import Game, GameStepAnswer
from sqlalchemy.exc import StatementError, IntegrityError


def get_all_games():
    """возвращаем все игры"""
    session = SessionLocal()
    try:
        games = session.query(Game).all()
        return games
    except Exception as e:
        print(f"ошибка при получении игр: {e}")
        return None
    finally:
        session.close()


def get_game_by_id(game_id):
    """возвращаем игру по id"""
    session = SessionLocal()
    try:
        game = session.query(Game).filter(Game.id == game_id).first()
        return game
    except StatementError:
        print(f"некорректный id игры: {game_id}")
        return None
    except Exception as e:
        print(f"ошибка при получении игры по id: {e}")
        return None
    finally:
        session.close()
