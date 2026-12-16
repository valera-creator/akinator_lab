from db.database import SessionLocal
from db.models import Hero, Universe
from sqlalchemy.exc import StatementError, IntegrityError


def get_all_heroes():
    """возвращаем всех героев"""
    session = SessionLocal()
    try:
        heroes = session.query(Hero).all()
        return heroes
    except Exception as e:
        print(f"ошибка при получении героев: {e}")
        return None
    finally:
        session.close()


def get_hero_by_id(hero_id):
    """вернуть конкретного героя по id"""
    session = SessionLocal()
    try:
        hero = session.query(Hero).filter(Hero.id == hero_id).first()
        return hero
    except StatementError:
        print(f"некорректный id героя: {hero_id}")
        return None
    except Exception as e:
        print(f"ошибка при получении героя с id {hero_id}: {e}")
        return None
    finally:
        session.close()


def get_hero_by_name(name):
    """вернуть конкретного героя по имени, не рекомендуется использовать её, нужна как отладочная была"""
    session = SessionLocal()
    try:
        hero = session.query(Hero).filter(Hero.name == name).first()
        return hero
    except Exception as e:
        print(f"ошибка при получении героя с именем {name}: {e}")
        return None
    finally:
        session.close()


def _check_unique_hero(session, name, universe_id):
    """функция проверяет, существует ли уже герой из этой вселенной"""
    existing_hero = session.query(Hero).filter(Hero.name == name, Hero.universe_id == universe_id).first()
    return existing_hero is None


def _check_exists_universe(session, universe_id):
    existing_universe = session.query(Universe).filter(Universe.id == universe_id).first()
    return existing_universe is not None


def create_hero(name, media_type, universe_id):
    """
    создать героя
    в случае успешного создания вернется id героя
    """
    session = SessionLocal()
    try:
        if not _check_exists_universe(session, universe_id):
            print("Ошибка: такой вселенной не существует")
            return None
        if not _check_unique_hero(session, name, universe_id):
            print(f"Ошибка: {name} уже существует в этой вселенной")
            return None
        new_hero = Hero(name=name, media_type=media_type, universe_id=universe_id)
        session.add(new_hero)
        session.commit()
        return new_hero.id

    except IntegrityError:  # если такой герой из вселенной существует
        session.rollback()
        print(f"Ошибка: {name} уже существует в этой вселенной")
        return None
    except StatementError as e:
        print(f"некорректные данные создания героя: {e.args[0]}")
        return None
    except Exception as e:
        session.rollback()
        print(f"Ошибка при создании героя: {e}")
        return None
    finally:
        session.close()
