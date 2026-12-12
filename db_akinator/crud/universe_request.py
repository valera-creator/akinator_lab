from db_akinator.database import SessionLocal
from db_akinator.models import Universe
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


def create_universe(universe_name):
    """
    создание вселенной по имени
    в случае успешного создания возвращает id вселенной
    """
    session = SessionLocal()
    try:
        if not _check_unique_universe_name(session, universe_name):
            print(f"Ошибка: вселенная '{universe_name}' уже существует")
            return None

        new_universe = Universe(name=universe_name)
        session.add(new_universe)
        session.commit()
        return new_universe.id
    except IntegrityError:  # если вселенная существует
        session.rollback()
        print(f"Ошибка: Вселенная '{universe_name}' уже существует")
        return None
    except StatementError as e:
        print(f"некорректные данные создания вселенной: {e.args[0]}")
        return None
    except Exception as e:
        session.rollback()
        print(f"Ошибка при создании вселенной: {e}")
        return None
    finally:
        session.close()
