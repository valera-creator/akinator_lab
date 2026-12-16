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


def _check_exists_universe(session, universe_id):
    existing_universe = session.query(Universe).filter(Universe.id == universe_id).first()
    return existing_universe is not None


def create_hero(name, media_type, universe_id, session=None):
    """
    создать героя
    в случае успешного создания вернется id героя

    режимы работы:
    - session=None: создаёт свою сессию, делает commit, закрывает.
      Если герой уже существует — вернёт None (ошибка).
    - session не None: работает в чужой транзакции, только flush.
      Если герой уже существует — вернёт его id (для learn_new_hero).
      При ошибке — пробрасывает исключение дальше.
    """
    is_own_session = session is None
    if is_own_session:
        session = SessionLocal()

    try:
        if not _check_exists_universe(session, universe_id):  # проверка существования вселенной
            print("Ошибка: такой вселенной не существует")
            if is_own_session:  # в локальной сессии ничего не создаем
                return None
            else:  # передаём ошибку далее
                raise ValueError(f"Вселенная с id={universe_id} не существует")

        # Проверка существования героя (по имени + вселенной)
        existing = session.query(Hero).filter(Hero.name == name, Hero.universe_id == universe_id).first()
        if existing:
            if is_own_session:
                print(f"Ошибка: {name} уже существует в этой вселенной")
                return None
            else:  # переданная сессия: возвращаем id существующего героя
                return existing.id

        new_hero = Hero(name=name, media_type=media_type, universe_id=universe_id)
        session.add(new_hero)
        if is_own_session:  # сессия локальная
            session.commit()
        else:  # если сессия передана
            session.flush()
        return new_hero.id

    except IntegrityError:
        # между проверкой и вставкой кто-то создал героя
        print(f"Ошибка: {name} уже существует в этой вселенной")
        if is_own_session:
            session.rollback()  # откат только если работа в локальной сессии
            return None
        else:
            raise
    except StatementError as e:
        print(f"Некорректные данные создания героя: {e.args[0]}")
        if is_own_session:
            session.rollback()
            return None
        else:
            raise
    except Exception as e:
        print(f"Ошибка при создании героя: {e}")
        if is_own_session:
            session.rollback()
            return None
        else:
            raise
    finally:
        if is_own_session:  # закрываем только свою локальную сессию (если передаваемая, то не трогаем)
            session.close()


def get_heroes_by_ids(hero_ids):
    """
    Получить нескольких героев по списку ID.
    Возвращает словарь: {id: hero, ...}
    """
    session = SessionLocal()
    try:
        if not hero_ids:
            return {}
        heroes = session.query(Hero).filter(Hero.id.in_(hero_ids)).all()
        return {hero.id: hero for hero in heroes}
    except Exception as e:
        print(f"Ошибка при получении героев: {e}")
        return {}
    finally:
        session.close()
