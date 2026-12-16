from db.database import SessionLocal
from db.models import Universe
from sqlalchemy.exc import IntegrityError, StatementError


def get_all_universes():
    """возврат всех вселенные"""
    session = SessionLocal()
    try:
        universes = session.query(Universe).all()
        return universes
    except Exception as e:
        print(f"ошибка при получении вселенных: {e}")
        return None
    finally:
        session.close()


def get_universe(universe_id):
    """возврат вселенной по id"""
    session = SessionLocal()
    try:
        universe = session.query(Universe).filter(Universe.id == universe_id).first()
        return universe
    except StatementError:
        print(f"некорректный id вселенной: {universe_id}")
        return None
    except Exception as e:
        print(f"ошибка при получении вселенной с id {universe_id}: {e}")
        return None
    finally:
        session.close()


def _check_unique_universe_name(session, name):
    existing_universe = session.query(Universe).filter(Universe.name == name).first()
    return existing_universe is None


def create_universe(universe_name, session=None):
    """
    создание вселенной по имени
    в случае успешного создания возвращает id вселенной

    режимы работы:
    - session=None: создаёт свою сессию, делает commit, закрывает.
      Если вселенная уже существует — вернёт None (ошибка).
    - session не None: работает в чужой транзакции, только flush.
      Если вселенная уже существует — вернёт её id (для learn_new_hero).
      При ошибке — пробрасывает исключение дальше.
    """
    is_own_session = session is None

    if is_own_session:
        session = SessionLocal()
    try:
        existing = session.query(Universe).filter(Universe.name == universe_name).first()  # проверка существования
        if existing:
            if is_own_session:  # ошибка, если локальная сессия - дубликат
                print(f"Ошибка: вселенная '{universe_name}' уже существует")
                return None
            else:  # передаваемая сессия, возвращаем id существующей вселенной
                return existing.id

        new_universe = Universe(name=universe_name)
        session.add(new_universe)
        if is_own_session:  # сессия локальная
            session.commit()
        else:  # если сессия передана
            session.flush()
        return new_universe.id

    except IntegrityError:  # между проверкой и вставкой кто-то создал вселенную
        print(f"Ошибка: Вселенная '{universe_name}' уже существует")
        if is_own_session:  # откат только если работа в локальной сессии
            session.rollback()
            return None
        else:
            raise
    except StatementError as e:
        print(f"Некорректные данные создания вселенной: {e.args[0]}")
        if is_own_session:
            session.rollback()
            return None
        else:
            raise
    except Exception as e:
        print(f"Ошибка при создании вселенной: {e}")
        if is_own_session:
            session.rollback()
            return None
        else:
            raise
    finally:
        if is_own_session:  # закрываем только свою сессию (если передаваемая, то не трогаем)
            session.close()
