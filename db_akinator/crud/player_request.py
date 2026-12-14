from click import UUID
from db_akinator.database import SessionLocal
from db_akinator.models import Player, Game, GameStepAnswer
from sqlalchemy.exc import StatementError, IntegrityError
from make_hash_player_password import get_password_hash


def get_all_players():
    """возвращаем всех игроков"""
    session = SessionLocal()
    try:
        players = session.query(Player).all()
        return players
    except Exception as e:
        print(f"ошибка при получении игроков: {e}")
        return None
    finally:
        session.close()


def get_player_by_id(player_id):
    """вернуть конкретного игрока по id"""
    if isinstance(player_id, str):
        player_id = UUID(player_id)

    session = SessionLocal()
    try:
        player = session.query(Player).filter(Player.id == player_id).first()
        return player
    except StatementError:
        print(f"некорректный id игрока: {player_id}")
        return None
    except Exception as e:
        print(f"ошибка при получении игрока с id {player_id}: {e}")
        return None
    finally:
        session.close()


def get_player_by_login(player_login):
    """вернуть конкретного игрока по логину"""
    session = SessionLocal()
    try:
        player = session.query(Player).filter(Player.login == player_login).first()
        return player
    except StatementError:
        print(f"некорректный логин игрока: {player_login}")
        return None
    except Exception as e:
        print(f"ошибка при получении игрока с логином {player_login}: {e}")
        return None
    finally:
        session.close()


def _check_unique_login(session, login):
    existing_player = session.query(Player).filter(Player.login == login).first()
    return existing_player is None


def create_player(name, login, gender, password):
    """
    создать игрока, хэширование пароля происходит в этой же функции
    в случае успешного создания вернется id игрока
    """
    session = SessionLocal()
    try:
        if not _check_unique_login(session, login):
            print(f"Ошибка: Логин '{login}' уже занят")
            return None

        password_hash = get_password_hash(password)
        new_player = Player(name=name, gender=gender, login=login, password_hash=password_hash)

        session.add(new_player)
        session.commit()
        return new_player.id

    except IntegrityError:  # если логин занят
        session.rollback()
        print(f"Ошибка: Логин '{login}' уже занят")
        return None
    except StatementError as e:
        print(f"некорректные данные создания игрока: {e.args[0]}")
        return None
    except Exception as e:
        session.rollback()
        print(f"Ошибка при создании игрока: {e}")
        return None
    finally:
        session.close()


def delete_player(player_id):
    """удаление игрока по id"""
    session = SessionLocal()
    try:
        player = session.query(Player).filter(Player.id == player_id).first()
        if not player:
            print(f"Игрок с id {player_id} не найден")
            return False

        # получение игр игрока
        games = session.query(Game).filter(Game.player_id == player_id).all()

        # удаление шагов игры
        for game in games:
            session.query(GameStepAnswer).filter(GameStepAnswer.game_id == game.id).delete()
            session.delete(game)

        session.delete(player)
        session.commit()
        print(f"Игрок {player.name} удален")
        return True

    except StatementError:
        session.rollback()
        print(f"некорректный id игрока: {player_id}")
        return False
    except Exception as e:
        session.rollback()
        print(f"Ошибка при удалении: {e}")
        return False
    finally:
        session.close()
