from click import UUID
from db_akinator.database import SessionLocal
from db_akinator.models import Game, GameStepAnswer, Question
from sqlalchemy.exc import StatementError, IntegrityError


def get_all_game_steps():
    """возвращаем все шаги игр"""
    session = SessionLocal()
    try:
        steps = session.query(GameStepAnswer).all()
        return steps
    except Exception as e:
        print(f"ошибка при получении шагов игр: {e}")
        return None
    finally:
        session.close()


def get_game_step_by_id(game_step_id):
    """возвращаем шаг игры по id шага"""
    session = SessionLocal()
    try:
        step = session.query(GameStepAnswer).filter(GameStepAnswer.id == game_step_id).first()
        return step
    except StatementError:
        print(f"некорректный id шага игры: {game_step_id}")
        return None
    except Exception as e:
        print(f"ошибка при получении шага игры: {e}")
        return None
    finally:
        session.close()


def _game_is_exist(session, game_id):
    existing_game = session.query(Game).filter(Game.id == game_id).first()
    return existing_game is not None


def _question_is_exist(session, question_id):
    existing_question = session.query(Question).filter(Question.id == question_id).first()
    return existing_question is not None


def _game_step_is_unique(session, game_id, question_id):
    """функция проверяет, был ли уже в игре вопрос или еще не был: вернет True если не был, False если был"""
    existing_game_step = session.query(GameStepAnswer).filter(
        GameStepAnswer.game_id == game_id, GameStepAnswer.question_id == question_id).first()
    return existing_game_step is None


def create_game_step(game_id, question_id, answer):
    if isinstance(game_id, str):
        game_id = UUID(game_id)
    session = SessionLocal()
    try:
        if not _game_is_exist(session, game_id):
            print(f"Ошибка: игры с id={game_id} не существует")
            return None
        if not _question_is_exist(session, question_id):
            print(f"Ошибка: вопроса с id={question_id} не существует")
            return None
        if not _game_step_is_unique(session, game_id, question_id):
            print(f"Ошибка: вопрос с id={question_id} уже был в игре с id={game_id}")
            return None
        new_game_step = GameStepAnswer(game_id=game_id, question_id=question_id, answer=answer)
        session.add(new_game_step)
        session.commit()
        return new_game_step.id

    except IntegrityError:  # если такой вопрос уже был в текущей игре
        session.rollback()
        print(f"Ошибка: такой вопрос с id={question_id} уже был задан в игре с id={game_id}")
        return None
    except StatementError as e:
        session.rollback()
        print(f"некорректные данные создания шага игры: {e.args[0]}")
        return None
    except Exception as e:
        session.rollback()
        print(f"Ошибка при создании шага игры: {e}")
        return None
    finally:
        session.close()


def delete_game_step(game_step_id):
    """удаление шага игры по id"""
    session = SessionLocal()
    try:
        game_step = session.query(GameStepAnswer).filter(GameStepAnswer.id == game_step_id).first()
        if not game_step:
            print(f"шаг игры с id {game_step_id} не найден")
            return False
        session.delete(game_step)
        session.commit()
        print(f"шаг игры с id {game_step.id} удален")
        return True

    except StatementError:
        session.rollback()
        print(f"некорректный id шага игры: {game_step_id}")
        return False
    except Exception as e:
        session.rollback()
        print(f"Ошибка при удалении: {e}")
        return False
    finally:
        session.close()


def delete_all_steps_by_game_id(game_id):
    """функция удаляет все шаги игры, id которой передали в параметр"""
    session = SessionLocal()
    try:
        steps = session.query(GameStepAnswer).filter(GameStepAnswer.game_id == game_id).all()
        if not steps:
            print(f"Шаги для игры с id={game_id} не найдены")
            return True

        for step in steps:
            session.delete(step)
        session.commit()
        return True

    except StatementError:
        session.rollback()
        print(f"Некорректный id игры: {game_id}")
        return False
    except Exception as e:
        session.rollback()
        print(f"Ошибка при удалении шагов игры: {e}")
        return False
    finally:
        session.close()
