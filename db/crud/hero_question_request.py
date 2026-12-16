from db.database import SessionLocal
from db.models import HeroQuestion, Hero, Question
from sqlalchemy.exc import StatementError, IntegrityError


def get_all_hero_question():
    """возвращаем всех вопросов героям"""
    session = SessionLocal()
    try:
        heroes = session.query(HeroQuestion).all()
        return heroes
    except Exception as e:
        print(f"ошибка при получении вопросов героям: {e}")
        return None
    finally:
        session.close()


def get_hero_question_by_id(hero_id, question_id):
    """вернуть конкретного героя по id героя и вопроса"""
    session = SessionLocal()
    try:
        hero_question = session.query(HeroQuestion).filter(
            HeroQuestion.hero_id == hero_id, HeroQuestion.question_id == question_id
        ).first()
        return hero_question
    except StatementError:
        print(f"некорректный id героя: {hero_id} или вопроса {question_id}")
        return None
    except Exception as e:
        print(f"ошибка при получении вопроса героя с id{hero_id} и вопроса с id{question_id}: {e}")
        return None
    finally:
        session.close()


def _check_exists_hero(session, hero_id):
    existing_hero = session.query(Hero).filter(Hero.id == hero_id).first()
    return existing_hero is not None


def _check_exists_question(session, question_id):
    existing_question = session.query(Question).filter(Question.id == question_id).first()
    return existing_question is not None


def create_hero_question(hero_id, question_id, answer, session=None):
    """
    создать связь герой-вопрос
    в случае успешного создания вернется True, иначе False

    режимы работы:
    - session=None: создаёт свою сессию, делает commit, закрывает.
      Если связь уже существует — вернёт False (ошибка).
    - session не None: работает в чужой транзакции, только flush.
      Если связь уже существует — вернёт False (игнорируем дубликат).
      При ошибке — пробрасывает исключение дальше.
    """

    is_own_session = session is None
    if is_own_session:
        session = SessionLocal()

    try:
        # проверка существования героя
        if not _check_exists_hero(session, hero_id):
            print(f"Ошибка: героя с id={hero_id} не существует")
            if is_own_session:
                return False
            else:
                raise ValueError(f"Герой с id={hero_id} не существует")

        # проверка существования вопроса
        if not _check_exists_question(session, question_id):
            print(f"Ошибка: вопроса с id={question_id} не существует")
            if is_own_session:
                return False
            else:
                raise ValueError(f"Вопрос с id={question_id} не существует")

        # проверка существования связи
        existing = session.query(HeroQuestion).filter(
            HeroQuestion.hero_id == hero_id,
            HeroQuestion.question_id == question_id
        ).first()
        if existing:
            if is_own_session:
                print(f"Ошибка: для героя с id={hero_id} уже существует вопрос с id={question_id}")
                return False
            else:  # в чужой сессии дубликат — просто игнорируем
                return False

        new_hero_question = HeroQuestion(hero_id=hero_id, question_id=question_id, answer=answer)
        session.add(new_hero_question)

        if is_own_session:  # своя сессия — фиксируем изменения
            session.commit()
        else:  # чужая сессия — только flush
            session.flush()
        return True

    except IntegrityError:  # между проверкой и вставкой кто-то создал связь
        print(f"Ошибка: для героя с id={hero_id} уже существует вопрос с id={question_id}")
        if is_own_session:
            session.rollback()
            return False
        else:
            raise
    except StatementError as e:
        print(f"Некорректные данные создания связи: {e.args[0]}")
        if is_own_session:
            session.rollback()
            return False
        else:
            raise
    except Exception as e:
        print(f"Ошибка при создании связи вопрос-героя: {e}")
        if is_own_session:
            session.rollback()
            return False
        else:
            raise
    finally:
        if is_own_session:  # закрываем только свою сессию (чужую не трогаем)
            session.close()


def get_hero_questions_by_hero(hero_id):
    """Возвращает все связи HeroQuestion для конкретного героя."""
    session = SessionLocal()
    try:
        hqs = session.query(HeroQuestion).filter(HeroQuestion.hero_id == hero_id).all()
        return hqs
    except Exception as e:
        print(f"Ошибка при получении связей для героя {hero_id}: {e}")
        return []
    finally:
        session.close()
