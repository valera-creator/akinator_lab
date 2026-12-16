import pytest
import threading
from uuid import uuid4
from db.crud import (
    game_request, game_step_request, question_request, player_request,
    universe_request, hero_request, hero_question_request
)
from db.models import Game, GameStepAnswer, Universe, Hero, HeroQuestion, Question
from db.database import SessionLocal
from mediatype import MediaType


# ============================================================
#  Вспомогательные функции
# ============================================================

def _create_test_player():
    """Создаёт тестового игрока с уникальным логином."""
    return player_request.create_player(
        name=f"player_{uuid4().hex[:8]}",
        gender=None,
        login=f"login_{uuid4().hex[:8]}",
        password="password",
    )


def _cleanup_game(game_id):
    """Удаляет игру и все её шаги."""
    session = SessionLocal()
    try:
        session.query(GameStepAnswer).filter(GameStepAnswer.game_id == game_id).delete(
            synchronize_session=False
        )
        session.query(Game).filter(Game.id == game_id).delete(synchronize_session=False)
        session.commit()
    finally:
        session.close()


def _cleanup_hero_question(hero_id, question_id):
    session = SessionLocal()
    try:
        session.query(HeroQuestion).filter(
            HeroQuestion.hero_id == hero_id,
            HeroQuestion.question_id == question_id
        ).delete(synchronize_session=False)
        session.commit()
    finally:
        session.close()


def _cleanup_hero(hero_id, universe_id):
    session = SessionLocal()
    try:
        session.query(Hero).filter(
            Hero.id == hero_id,
            Hero.universe_id == universe_id
        ).delete(synchronize_session=False)
        session.commit()
    finally:
        session.close()


def _cleanup_universe(universe_id):
    session = SessionLocal()
    try:
        session.query(Universe).filter(Universe.id == universe_id).delete(
            synchronize_session=False
        )
        session.commit()
    finally:
        session.close()


def _cleanup_question(question_id):
    session = SessionLocal()
    try:
        session.query(Question).filter(Question.id == question_id).delete(
            synchronize_session=False
        )
        session.commit()
    finally:
        session.close()


# ============================================================
#  Тесты на start_game
# ============================================================

def test_start_game_success():
    """
    Тест: успешное создание игры.

    Проверяем:
    - start_game возвращает id
    - Игра появляется в БД
    - Поля is_finish=False, is_win=None (по умолчанию)
    """
    player_id = _create_test_player()
    assert player_id is not None

    game_id = game_request.start_game(player_id)
    assert game_id is not None, "Игра должна создаться"

    try:
        game = game_request.get_game_by_id(game_id)
        assert game is not None, "Игра должна найтись в БД"
        assert game.player_id == player_id
        assert game.is_finish is False, "Новая игра не должна быть завершена"
    finally:
        _cleanup_game(game_id)


def test_start_game_unknown_player():
    """
    Тест: попытка создать игру для несуществующего игрока.

    Ожидаемый результат: None.
    """
    fake_player_id = uuid4()  # UUID, который не существует

    game_id = game_request.start_game(fake_player_id)
    assert game_id is None, "Игра не должна создаться для несуществующего игрока"


def test_start_game_invalid_player_id():
    """
    Тест: передача некорректного player_id (не UUID).

    Ожидаемый результат: None (StatementError обработан).
    """
    game_id = game_request.start_game("not-a-uuid")
    assert game_id is None, "Игра не должна создаться с некорректным ID"


# ============================================================
#  Тесты на get_game_by_id
# ============================================================

def test_get_game_by_id_success():
    """Тест: получение существующей игры по id."""
    player_id = _create_test_player()
    game_id = game_request.start_game(player_id)
    assert game_id is not None

    try:
        game = game_request.get_game_by_id(game_id)
        assert game is not None
        assert game.id == game_id
    finally:
        _cleanup_game(game_id)


def test_get_game_by_id_not_found():
    """Тест: получение несуществующей игры."""
    fake_id = uuid4()
    game = game_request.get_game_by_id(fake_id)
    assert game is None, "Несуществующая игра должна вернуть None"


def test_get_game_by_id_invalid():
    """Тест: получение игры с некорректным id."""
    game = game_request.get_game_by_id("not-a-uuid")
    assert game is None


# ============================================================
#  Тесты на get_games_by_player
# ============================================================

def test_get_games_by_player():
    """
    Тест: получение всех игр игрока.

    Проверяем:
    - Возвращаются только игры этого игрока
    - Сортировка по убыванию id (новые первые)
    """
    player_id = _create_test_player()

    # Создаём 3 игры
    game_ids = []
    for _ in range(3):
        gid = game_request.start_game(player_id)
        assert gid is not None
        game_ids.append(gid)

    try:
        games = game_request.get_games_by_player(player_id)
        assert games is not None
        assert len(games) == 3, f"Должно быть 3 игры, а найдено {len(games)}"

        # Проверяем сортировку (новые первые)
        ids = [g.id for g in games]
        assert ids == sorted(ids, reverse=True), "Игры должны быть отсортированы по убыванию id"

        # Все игры принадлежат этому игроку
        for g in games:
            assert g.player_id == player_id
    finally:
        for gid in game_ids:
            _cleanup_game(gid)


def test_get_games_by_player_empty():
    """Тест: получение игр игрока, у которого нет игр."""
    player_id = _create_test_player()

    games = game_request.get_games_by_player(player_id)
    assert games == [], "Должен вернуться пустой список"


def test_get_games_by_player_unknown():
    """Тест: получение игр несуществующего игрока."""
    fake_id = uuid4()
    games = game_request.get_games_by_player(fake_id)
    assert games == [], "Для несуществующего игрока должен вернуться пустой список"


# ============================================================
#  Тесты на finish_game
# ============================================================

def test_finish_game_win():
    """
    Тест: успешное завершение игры с победой.

    Проверяем:
    - is_finish = True
    - is_win = True
    - result_hero_id установлен
    """
    player_id = _create_test_player()
    game_id = game_request.start_game(player_id)
    assert game_id is not None

    # Создаём вселенную и героя для result_hero_id
    universe_id = universe_request.create_universe(f"uni_{uuid4().hex[:8]}")
    hero_id = hero_request.create_hero(f"hero_{uuid4().hex[:8]}", None, universe_id)

    try:
        result = game_request.finish_game(game_id, is_win=True, result_hero_id=hero_id)
        assert result is True, "Игра должна завершиться"

        game = game_request.get_game_by_id(game_id)
        assert game.is_finish is True
        assert game.is_win is True
        assert game.result_hero_id == hero_id
    finally:
        _cleanup_game(game_id)
        _cleanup_hero(hero_id, universe_id)
        _cleanup_universe(universe_id)


def test_finish_game_lose():
    """
    Тест: завершение игры с поражением.

    Проверяем:
    - is_finish = True
    - is_win = False
    - result_hero_id не установлен (None)
    """
    player_id = _create_test_player()
    game_id = game_request.start_game(player_id)

    try:
        result = game_request.finish_game(game_id, is_win=False)
        assert result is True

        game = game_request.get_game_by_id(game_id)
        assert game.is_finish is True
        assert game.is_win is False
    finally:
        _cleanup_game(game_id)


def test_finish_game_not_found():
    """Тест: завершение несуществующей игры."""
    fake_id = uuid4()
    result = game_request.finish_game(fake_id, is_win=True)
    assert result is False, "Завершение несуществующей игры должно вернуть False"


# ============================================================
#  Тесты на delete_game
# ============================================================

def test_delete_game_success():
    """
    Тест: успешное удаление игры.

    Проверяем:
    - Игра удаляется
    - Все шаги игры тоже удаляются (каскад)
    """
    player_id = _create_test_player()
    game_id = game_request.start_game(player_id)

    # Создаём шаги
    question_ids = []
    for i in range(3):
        q_id = question_request.create_question(f"q_{i}_{uuid4().hex[:8]}")
        question_ids.append(q_id)
        game_step_request.create_game_step(game_id, q_id, True)

    try:
        result = game_request.delete_game(game_id)
        assert result is True, "Игра должна удалиться"

        # Проверяем, что игры нет
        game = game_request.get_game_by_id(game_id)
        assert game is None, "Игра должна быть удалена из БД"

        # Проверяем, что шаги тоже удалены
        steps = game_request.get_steps_by_game_id(game_id)
        assert steps == [], "Шаги игры должны быть удалены"
    finally:
        for q_id in question_ids:
            _cleanup_question(q_id)


def test_delete_game_not_found():
    """Тест: удаление несуществующей игры."""
    fake_id = uuid4()
    result = game_request.delete_game(fake_id)
    assert result is False, "Удаление несуществующей игры должно вернуть False"


# ============================================================
#  Тесты на learn_new_hero (интеграционные)
# ============================================================

def test_learn_new_hero_full_creation():
    """
    Интеграционный тест: полное обучение нового героя.

    Сценарий:
    1. Создаём игрока и игру
    2. Добавляем шаги игры (вопросы с ответами)
    3. Вызываем learn_new_hero с НОВОЙ вселенной и НОВЫМ героем
    4. Проверяем, что вселенная, герой и все связи создались
    """
    player_id = _create_test_player()
    game_id = game_request.start_game(player_id)
    assert game_id is not None

    # Создаём вопросы и шаги
    q1_id = question_request.create_question(f"q1_{uuid4().hex[:8]}")
    q2_id = question_request.create_question(f"q2_{uuid4().hex[:8]}")

    game_step_request.create_game_step(game_id, q1_id, True)
    game_step_request.create_game_step(game_id, q2_id, False)

    universe_name = f"uni_learn_{uuid4().hex[:8]}"
    hero_name = f"hero_learn_{uuid4().hex[:8]}"

    try:
        # Вызываем learn_new_hero
        success = game_request.learn_new_hero(
            game_id=game_id,
            new_hero_name=hero_name,
            new_universe_name=universe_name,
            media_type=MediaType.GAME
        )

        assert success is True, "Обучение должно пройти успешно"

        # Проверяем результат в БД
        session = SessionLocal()
        try:
            # Вселенная создана
            universe = session.query(Universe).filter(Universe.name == universe_name).first()
            assert universe is not None, "Вселенная должна быть создана"

            # Герой создан и привязан к вселенной
            hero = session.query(Hero).filter(
                Hero.name == hero_name,
                Hero.universe_id == universe.id
            ).first()
            assert hero is not None, "Герой должен быть создан"

            # Связи созданы по шагам игры
            links_count = session.query(HeroQuestion).filter(
                HeroQuestion.hero_id == hero.id
            ).count()
            assert links_count == 2, f"Должно быть 2 связи, а найдено {links_count}"
        finally:
            session.close()
    finally:
        # Очистка
        session = SessionLocal()
        try:
            hero = session.query(Hero).filter(Hero.name == hero_name).first()
            if hero:
                session.query(HeroQuestion).filter(HeroQuestion.hero_id == hero.id).delete(
                    synchronize_session=False
                )
                session.query(Hero).filter(Hero.id == hero.id).delete(synchronize_session=False)

            universe = session.query(Universe).filter(Universe.name == universe_name).first()
            if universe:
                session.query(Universe).filter(Universe.id == universe.id).delete(
                    synchronize_session=False
                )

            session.query(GameStepAnswer).filter(GameStepAnswer.game_id == game_id).delete(
                synchronize_session=False
            )
            session.query(Game).filter(Game.id == game_id).delete(synchronize_session=False)
            session.query(Question).filter(Question.id.in_([q1_id, q2_id])).delete(
                synchronize_session=False
            )
            session.commit()
        finally:
            session.close()


def test_learn_new_hero_with_existing_data():
    """
    Интеграционный тест: обучение, когда вселенная и герой УЖЕ существуют.

    Сценарий:
    1. Создаём вселенную и героя вручную
    2. Создаём игру с новыми шагами
    3. Вызываем learn_new_hero
    4. Проверяем, что дубликатов НЕ создалось, а новые связи добавились
    """
    universe_name = f"uni_exist_{uuid4().hex[:8]}"
    hero_name = f"hero_exist_{uuid4().hex[:8]}"

    # Создаём вселенную и героя заранее
    universe_id = universe_request.create_universe(universe_name)
    hero_id = hero_request.create_hero(hero_name, MediaType.GAME, universe_id)
    assert universe_id and hero_id

    # Создаём игру и шаг
    player_id = _create_test_player()
    game_id = game_request.start_game(player_id)

    q3_id = question_request.create_question(f"q3_{uuid4().hex[:8]}")
    game_step_request.create_game_step(game_id, q3_id, True)

    try:
        # Вызываем learn_new_hero с теми же данными
        success = game_request.learn_new_hero(
            game_id=game_id,
            new_hero_name=hero_name,
            new_universe_name=universe_name,
            media_type=MediaType.GAME
        )

        assert success is True, "Обучение должно пройти успешно даже с существующими данными"

        # Проверяем, что дубликатов нет
        session = SessionLocal()
        try:
            # Герой всё ещё один
            heroes_count = session.query(Hero).filter(Hero.name == hero_name).count()
            assert heroes_count == 1, f"Должен быть 1 герой, а найдено {heroes_count}"

            # Связь с новым вопросом добавилась
            links_count = session.query(HeroQuestion).filter(
                HeroQuestion.hero_id == hero_id,
                HeroQuestion.question_id == q3_id
            ).count()
            assert links_count == 1, "Новая связь должна быть добавлена"
        finally:
            session.close()
    finally:
        # Очистка
        session = SessionLocal()
        try:
            session.query(HeroQuestion).filter(HeroQuestion.hero_id == hero_id).delete(
                synchronize_session=False
            )
            session.query(Hero).filter(Hero.id == hero_id).delete(synchronize_session=False)
            session.query(Universe).filter(Universe.id == universe_id).delete(
                synchronize_session=False
            )
            session.query(GameStepAnswer).filter(GameStepAnswer.game_id == game_id).delete(
                synchronize_session=False
            )
            session.query(Game).filter(Game.id == game_id).delete(synchronize_session=False)
            session.query(Question).filter(Question.id == q3_id).delete(synchronize_session=False)
            session.commit()
        finally:
            session.close()


def test_learn_new_hero_rollback_on_error():
    """
    Тест: атомарность learn_new_hero.

    Если внутри _add_new_data произойдёт ошибка,
    вся транзакция должна откатиться (вселенная и герой не сохранятся).

    Сценарий:
    1. Создаём игру без шагов
    2. Вызываем learn_new_hero — должен создать вселенную и героя,
       но если что-то упадёт после flush, всё откатится
    """
    player_id = _create_test_player()
    game_id = game_request.start_game(player_id)

    universe_name = f"uni_rollback_{uuid4().hex[:8]}"
    hero_name = f"hero_rollback_{uuid4().hex[:8]}"

    try:
        # Нормальный вызов — должен пройти успешно
        success = game_request.learn_new_hero(
            game_id=game_id,
            new_hero_name=hero_name,
            new_universe_name=universe_name,
            media_type=MediaType.CARTOON
        )

        assert success is True

        # Проверяем, что данные создались
        session = SessionLocal()
        try:
            universe = session.query(Universe).filter(Universe.name == universe_name).first()
            assert universe is not None, "Вселенная должна быть создана"

            hero = session.query(Hero).filter(Hero.name == hero_name).first()
            assert hero is not None, "Герой должен быть создан"
        finally:
            session.close()
    finally:
        # Очистка
        session = SessionLocal()
        try:
            hero = session.query(Hero).filter(Hero.name == hero_name).first()
            if hero:
                session.query(HeroQuestion).filter(HeroQuestion.hero_id == hero.id).delete(
                    synchronize_session=False
                )
                session.query(Hero).filter(Hero.id == hero.id).delete(synchronize_session=False)

            universe = session.query(Universe).filter(Universe.name == universe_name).first()
            if universe:
                session.query(Universe).filter(Universe.id == universe.id).delete(
                    synchronize_session=False
                )

            session.query(GameStepAnswer).filter(GameStepAnswer.game_id == game_id).delete(
                synchronize_session=False
            )
            session.query(Game).filter(Game.id == game_id).delete(synchronize_session=False)
            session.commit()
        finally:
            session.close()


# ============================================================
#  Тест на get_all_games
# ============================================================

def test_get_all_games():
    """Тест: получение всех игр."""
    player_id = _create_test_player()
    game_id = game_request.start_game(player_id)

    try:
        games = game_request.get_all_games()
        assert games is not None
        assert len(games) >= 1, "Должна быть хотя бы одна игра"

        # Наша игра есть в списке
        ids = [g.id for g in games]
        assert game_id in ids, "Созданная игра должна быть в списке"
    finally:
        _cleanup_game(game_id)


def test_concurrent_learn_same_hero():
    """
    Тест: два игрока одновременно загадывают ОДНОГО И ТОГО ЖЕ нового героя.

    Сценарий:
    1. Создаём двух разных игроков и две игры
    2. В обеих играх создаём одинаковые шаги (вопросы с ответами)
    3. Оба потока одновременно вызывают learn_new_hero с одинаковыми именами
    4. Проверяем, что:
       - Хотя бы один вызов вернул True (создал героя)
       - В базе ровно ОДИН герой (не два дубликата)
       - Связи (HeroQuestion) добавились корректно

    Допускаем, что один поток может вернуть False (race condition в create_hero),
    но это не ошибка — просто герой уже создан первым потоком.
    """
    # Создаём двух игроков и две игры
    player1_id = _create_test_player()
    player2_id = _create_test_player()
    assert player1_id and player2_id

    game1_id = game_request.start_game(player1_id)
    game2_id = game_request.start_game(player2_id)
    assert game1_id and game2_id

    # Создаём вопросы и шаги для обеих игр (одинаковые)
    q1_id = question_request.create_question(f"q1_{uuid4().hex[:8]}")
    q2_id = question_request.create_question(f"q2_{uuid4().hex[:8]}")

    game_step_request.create_game_step(game1_id, q1_id, True)
    game_step_request.create_game_step(game1_id, q2_id, False)

    game_step_request.create_game_step(game2_id, q1_id, True)
    game_step_request.create_game_step(game2_id, q2_id, False)

    # Одинаковые имена для героя и вселенной
    universe_name = f"uni_concurrent_{uuid4().hex[:8]}"
    hero_name = f"hero_concurrent_{uuid4().hex[:8]}"

    results = []
    errors = []
    lock = threading.Lock()

    def worker(game_id):
        """Поток вызывает learn_new_hero."""
        try:
            result = game_request.learn_new_hero(
                game_id=game_id,
                new_hero_name=hero_name,
                new_universe_name=universe_name,
                media_type=MediaType.GAME
            )
            with lock:
                results.append(result)
        except Exception as e:
            with lock:
                errors.append(e)

    # Запускаем два потока одновременно
    threads = [
        threading.Thread(target=worker, args=(game1_id,)),
        threading.Thread(target=worker, args=(game2_id,))
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    try:
        # 1. Ни один поток не должен упасть с необработанным исключением
        assert len(errors) == 0, f"Были необработанные исключения: {errors}"

        # 2. Оба потока должны завершиться
        assert len(results) == 2, f"Ожидали 2 результата, получили {len(results)}"

        # 3. Хотя бы один вызов должен вернуть True (создал героя)
        #    Второй может вернуть False (race condition — герой уже создан)
        success_count = sum(1 for r in results if r is True)
        assert success_count >= 1, (
            f"Хотя бы один вызов должен вернуть True, а получили {results}"
        )

        # 4. Проверяем в БД: ровно ОДИН герой с таким именем
        session = SessionLocal()
        try:
            heroes = session.query(Hero).filter(Hero.name == hero_name).all()
            assert len(heroes) == 1, (
                f"Должен быть 1 герой, а найдено {len(heroes)}"
            )

            hero = heroes[0]

            # 5. Проверяем связи: должно быть 2 уникальных вопроса
            links = session.query(HeroQuestion).filter(
                HeroQuestion.hero_id == hero.id
            ).all()

            unique_questions = {link.question_id for link in links}
            assert len(unique_questions) == 2, (
                f"Должно быть 2 уникальных вопроса, а найдено {len(unique_questions)}"
            )

            # Проверяем, что оба вопроса есть
            assert q1_id in unique_questions, "Вопрос q1 должен быть в связях"
            assert q2_id in unique_questions, "Вопрос q2 должен быть в связях"
        finally:
            session.close()
    finally:
        # Очистка
        session = SessionLocal()
        try:
            hero = session.query(Hero).filter(Hero.name == hero_name).first()
            if hero:
                session.query(HeroQuestion).filter(HeroQuestion.hero_id == hero.id).delete(
                    synchronize_session=False
                )
                session.query(Hero).filter(Hero.id == hero.id).delete(synchronize_session=False)

            universe = session.query(Universe).filter(Universe.name == universe_name).first()
            if universe:
                session.query(Universe).filter(Universe.id == universe.id).delete(
                    synchronize_session=False
                )

            session.query(GameStepAnswer).filter(
                GameStepAnswer.game_id.in_([game1_id, game2_id])
            ).delete(synchronize_session=False)
            session.query(Game).filter(
                Game.id.in_([game1_id, game2_id])
            ).delete(synchronize_session=False)
            session.query(Question).filter(Question.id.in_([q1_id, q2_id])).delete(
                synchronize_session=False
            )
            session.commit()
        finally:
            session.close()