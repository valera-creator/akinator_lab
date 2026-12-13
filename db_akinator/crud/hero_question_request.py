from db_akinator.database import SessionLocal
from db_akinator.models import HeroQuestion, Hero, Question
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


def create_hero_question(hero_id, question_id, answer):
    """
        создать вопрос-героя
        в случае успешного создания вернется True, иначе False
        """
    session = SessionLocal()
    try:
        if not _check_exists_hero(session, hero_id):
            print(f"Ошибка: героя с id={hero_id} не существует")
            return False
        if not _check_exists_question(session, question_id):
            print(f"Ошибка: вопроса с id={question_id} не существует")
            return False
        new_hero_question = HeroQuestion(hero_id=hero_id, question_id=question_id, answer=answer)
        session.add(new_hero_question)
        session.commit()
        return True

    except IntegrityError:  # если такой вопрос-герой из вселенной существует
        session.rollback()
        print(f"Ошибка: для героя с id={hero_id} уже существует вопрос с id={question_id}")
        return False
    except StatementError as e:
        print(f"некорректные данные создания вопрос-героя: {e.args[0]}")
        return None
    except Exception as e:
        session.rollback()
        print(f"Ошибка при создании связи вопрос-героя: {e}")
        return False
    finally:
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
