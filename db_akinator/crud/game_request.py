from db_akinator.database import SessionLocal
from db_akinator.models import Game, GameStepAnswer, Player, Universe, Question, Hero, HeroQuestion
from sqlalchemy.exc import StatementError, IntegrityError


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
    2) проверить, если игрок не выиграл, то:
    2.1) проверить есть ли вселенная и её создать если нет
    2.2) проверить есть ли игрок и его создать если нет
    2.3) если персонаж новый, то вставить media_type
    2.4) сделать таблицу связей вопрос-ответ для нового героя, восстановив по шагам игры известные связи вопрос-ответ
    """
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
                return True
            else:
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

                for step in steps:
                    # проверяем, есть ли уже такая связь
                    existing = session.query(HeroQuestion).filter(
                        HeroQuestion.hero_id == hero.id,
                        HeroQuestion.question_id == step.question_id
                    ).first()

                    if existing:
                        existing.answer = step.answer  # обновляем
                    else:
                        session.add(HeroQuestion(  # добавляем новый вопрос-ответ
                            hero_id=hero.id,
                            question_id=step.question_id,
                            answer=step.answer
                        ))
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
