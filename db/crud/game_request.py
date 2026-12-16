from click import UUID
from db.database import SessionLocal
from db.models import Game, GameStepAnswer, Player, Universe, Hero, HeroQuestion
from sqlalchemy.exc import StatementError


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
    if isinstance(player_id, str):
        player_id = UUID(player_id)
    try:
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
    функция создаёт новые записи вселенной, нового героя, вопрос-ответ для героя, если этих данных еще нет в бд:
    1.1) проверить есть ли вселенная и её создать если нет
    1.2) проверить есть ли игрок и его создать если нет
    1.3) если персонаж новый, то вставить media_type
    1.4) сделать таблицу связей вопрос-ответ для нового героя, восстановив по шагам игры известные связи вопрос-ответ
    """
    # работа со вселенной
    universe = session.query(Universe).filter(Universe.name == new_universe_name).first()
    if not universe:
        universe = Universe(name=new_universe_name)
        session.add(universe)
        session.flush()  # id вселенной

    # работа с героем
    hero = session.query(Hero).filter(Hero.name == new_hero_name, Hero.universe_id == universe.id).first()
    if not hero:
        hero = Hero(
            name=new_hero_name,
            universe_id=universe.id,
            media_type=media_type
        )
        session.add(hero)
        session.flush()  # id героя

    # работа с вопрос-ответами
    steps = session.query(GameStepAnswer).filter(
        GameStepAnswer.game_id == game_id
    ).all()

    # записываем с ответов игрока вопросы, для которых не было ответа до этой игры
    existing_question_ids = {
        hq.question_id for hq in session.query(HeroQuestion).filter(HeroQuestion.hero_id == hero.id).all()
    }

    for step in steps:
        if step.question_id not in existing_question_ids:
            session.add(HeroQuestion(
                hero_id=hero.id,
                question_id=step.question_id,
                answer=step.answer
            ))


def finish_game(game_id, is_win, result_hero_id=None, new_hero_name=None, new_universe_name=None, media_type=None):
    """
    :param game_id: id игры
    :param is_win: отгадал ли игрок персонажа (True/False)
    :param result_hero_id: id угаданного героя или None, если герой не угадан
    :param new_hero_name: имя героя, которого загадал игрок. Если он новый, то он добавится
    :param new_universe_name: название вселенной героя. Если игрок не угадал героя, он вводит вселенную и имя нового персонажа
    :param media_type: к какой сфере относится новый герой.
    :return: True если всё выполнилось иначе False

    1) обновить статус игры
    2) проверить, если игрок не выиграл, то вызывается функция add_new_data с логикой добавления информации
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

            if is_win:  # игра закончилась и игрок угадал
                game.result_hero_id = result_hero_id
            else:
                _add_new_data(session, new_universe_name, new_hero_name, media_type, game_id)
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
