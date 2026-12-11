from db_akinator.database import SessionLocal
from db_akinator.models import Player
from sqlalchemy.exc import StatementError, IntegrityError
from make_hash_player_password import get_password_hash


def get_all():
    """возвращаем всех игроков"""
    session = SessionLocal()
    try:
        players = session.query(Player).all()
        return players

    except Exception as e:
        print(f"ошибка при получении игроков: {e}")
        session.rollback()
    finally:
        session.close()


def get_player_by_id(player_id):
    """вернуть конкретного игрока по id"""
    session = SessionLocal()
    try:
        player = session.query(Player).filter(Player.id == player_id).first()
        return player
    except StatementError:
        print(f"некорректный UUID игрока: {player_id}")
        session.rollback()
    except Exception as e:
        print(f"ошибка при получении игрока с id {player_id}: {e}")
        session.rollback()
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
        session.rollback()
    except Exception as e:
        print(f"ошибка при получении игрока с логином {player_login}: {e}")
        session.rollback()
    finally:
        session.close()


def create_player(name, login, password):
    """создать игрока, хэширование пароля происходит в этой же функции"""
    session = SessionLocal()
    try:
        password_hash = get_password_hash(password)
        new_player = Player(
            name=name,
            login=login,
            password_hash=password_hash
        )

        session.add(new_player)
        session.commit()
        return new_player

    except IntegrityError:  # если логин занят
        session.rollback()
        print(f"Ошибка: Логин '{login}' уже занят")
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
            print(f"Игрок с ID {player_id} не найден")
            return False

        session.delete(player)
        session.commit()
        print(f"Игрок {player.name} удален")
        return True

    except Exception as e:
        session.rollback()
        print(f"Ошибка при удалении: {e}")
        return False
    finally:
        session.close()
