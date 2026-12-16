from uuid import UUID
from db.database import SessionLocal
from db.models import Game, GameStepAnswer, Player, HeroQuestion
from sqlalchemy.exc import StatementError
from db.crud import universe_request, hero_request, hero_question_request


def get_all_games():
    """возвращаем все игры"""
    session = SessionLocal()
    try:
        games = session.query(Game).all()
        return games
    except Exception as e:
        print(f"ошибка при получении игр: {e}")
        return None
    finally:
        session.close()


def get_game_by_id(game_id):
    """возвращаем игру по id"""
    session = SessionLocal()
    try:
        game = session.query(Game).filter(Game.id == game_id).first()
        return game
    except StatementError:
        print(f"некорректный id игры: {game_id}")
        return None
    except Exception as e:
        print(f"ошибка при получении игры по id: {e}")
        return None
    finally:
        session.close()


def _player_is_exist(session, player_id):
    player = session.query(Player).filter(Player.id == player_id).first()
    return player is not None


def start_game(player_id):
    """Создание игры. В случае успешного создания возвращается id игры"""
    session = SessionLocal()
    try:
        if isinstance(player_id, str):
            player_id = UUID(player_id)

        if not _player_is_exist(session, player_id):
            print(f"Ошибка: игрока с id={player_id} не существует")
            return None
        new_game = Game(player_id=player_id)
        session.add(new_game)
        session.commit()
        return new_game.id

    except StatementError:
        session.rollback()
        print(f"некорректные данные: {player_id}")
        return None
    except Exception as e:
        session.rollback()
        print(f"ошибка при создании игры: {e}")
        return None
    finally:
        session.close()


def _add_new_data(session, new_universe_name, new_hero_name, media_type, game_id):
    """
    Функция создаёт новые записи если их еще нет в бд:
    """
    # работа со вселенной
    universe_id = universe_request.create_universe(new_universe_name, session=session)

    # работа с героем
    hero_id = hero_request.create_hero(new_hero_name, media_type, universe_id, session=session)

    # работа с вопрос-ответами
    steps = session.query(GameStepAnswer).filter(GameStepAnswer.game_id == game_id).all()
    # записываем с ответов игрока вопросы, для которых не было ответа до этой игры
    existing_question_ids = {
        hq.question_id for hq in session.query(HeroQuestion).filter(HeroQuestion.hero_id == hero_id).all()
    }
    for step in steps:
        if step.question_id not in existing_question_ids:
            hero_question_request.create_hero_question(hero_id, step.question_id, step.answer, session)


def learn_new_hero(game_id, new_hero_name, new_universe_name, media_type):
    """
    Создаёт вселенную, героя и связи HeroQuestion по шагам игры.
    Используется, когда компьютер не угадал.
    """
    session = SessionLocal()
    try:
        if isinstance(game_id, str):
            game_id = UUID(game_id)
        with session.begin():
            _add_new_data(session, new_universe_name, new_hero_name, media_type, game_id)
        return True
    except Exception as e:
        print(f"Ошибка при обучении нового героя: {e}")
        return False
    finally:
        session.close()


def finish_game(game_id, is_win, result_hero_id=None):
    """
    Завершает игру: ставит is_finish=True, is_win, result_hero_id.
    """
    if isinstance(game_id, str):
        game_id = UUID(game_id)

    session = SessionLocal()
    try:
        with session.begin():
            game = session.query(Game).filter(Game.id == game_id).first()
            if not game:
                raise ValueError(f"Игра с id={game_id} не найдена")
            game.is_finish = True
            game.is_win = is_win
            if is_win:
                game.result_hero_id = result_hero_id
        return True
    except ValueError as e:
        print(f"Ошибка: {e}")
        return False
    except Exception as e:
        print(f"Ошибка при завершении игры: {e}")
        return False
    finally:
        session.close()


def delete_game(game_id):
    """Удаление игры по id"""
    session = SessionLocal()
    try:
        game = session.query(Game).filter(Game.id == game_id).first()
        if not game:
            print(f"Игра с id {game_id} не найдена")
            return False

        # удаление шагов игры
        session.query(GameStepAnswer).filter(GameStepAnswer.game_id == game_id).delete()
        # удаление самой игры
        session.delete(game)
        session.commit()
        print(f"Игра с id {game_id} удалена")
        return True

    except StatementError:
        session.rollback()
        print(f"Некорректный id игры: {game_id}")
        return False
    except Exception as e:
        session.rollback()
        print(f"Ошибка при удалении игры: {e}")
        return False
    finally:
        session.close()


def get_games_by_player(player_id):
    """Возвращает все игры игрока (от новых к старым)."""
    session = SessionLocal()
    try:
        if isinstance(player_id, str):
            player_id = UUID(player_id)
        games = (
            session.query(Game)
            .filter(Game.player_id == player_id)
            .order_by(Game.id.desc())
            .all()
        )
        return games
    except StatementError:
        print(f"Некорректный id игрока: {player_id}")
        return []
    except Exception as e:
        print(f"Ошибка при получении игр игрока {player_id}: {e}")
        return []
    finally:
        session.close()


def count_steps_by_game_id(game_id):
    """Возвращает количество шагов игры"""
    session = SessionLocal()
    try:
        if isinstance(game_id, str):
            game_id = UUID(game_id)
        return session.query(GameStepAnswer).filter(
            GameStepAnswer.game_id == game_id
        ).count()
    except StatementError:
        return 0
    except Exception as e:
        print(f"Ошибка при подсчёте шагов игры {game_id}: {e}")
        return 0
    finally:
        session.close()


def get_steps_by_game_id(game_id):
    """Возвращает список всех шагов (GameStepAnswer) для конкретной игры."""
    session = SessionLocal()
    try:
        if isinstance(game_id, str):
            game_id = UUID(game_id)
        steps = session.query(GameStepAnswer).filter(
            GameStepAnswer.game_id == game_id
        ).all()
        return steps
    except StatementError:
        print(f"Некорректный id игры: {game_id}")
        return []
    except Exception as e:
        print(f"Ошибка при получении шагов игры {game_id}: {e}")
        return []
    finally:
        session.close()
