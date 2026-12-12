from db_akinator.database import SessionLocal
from db_akinator.models import Question
from sqlalchemy.exc import IntegrityError, StatementError


def get_all_questions():
    """возврат всех вопросов"""
    session = SessionLocal()
    try:
        questions = session.query(Question).all()
        return questions
    except Exception as e:
        print(f"ошибка при получении вопросов: {e}")
        return None
    finally:
        session.close()


def get_question(question_id):
    """возврат вопроса по id"""
    session = SessionLocal()
    try:
        question = session.query(Question).filter(Question.id == question_id).first()
        return question
    except StatementError:
        print(f"некорректный id вопроса: {question_id}")
        return None
    except Exception as e:
        print(f"ошибка при получении вопроса с id {question_id}: {e}")
        return None
    finally:
        session.close()


def _check_unique_question(session, question):
    existing_question = session.query(Question).filter(Question.question == question).first()
    return existing_question is None


def create_question(question):
    """
    создание вопроса
    в случае успешного создания возвращает id вопроса
    """
    session = SessionLocal()
    try:
        if not _check_unique_question(session, question):
            print(f"Ошибка: Вопрос '{question}' уже существует")
            return None
        new_question = Question(question=question)
        session.add(new_question)
        session.commit()
        return new_question.id
    except IntegrityError:  # если вопрос существует
        session.rollback()
        print(f"Ошибка: Вопрос '{question}' уже существует")
        return None
    except StatementError as e:
        print(f"некорректные данные создания вопроса: {e.args[0]}")
        return None
    except Exception as e:
        session.rollback()
        print(f"Ошибка при создании вопроса: {e}")
        return None
    finally:
        session.close()
