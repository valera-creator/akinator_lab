import pytest
import threading
from uuid import uuid4
from db.crud import game_request, game_step_request, question_request, player_request
from db.models import Game, GameStepAnswer, Question, Player
from db.database import SessionLocal


# ============================================================
#  Вспомогательные функции для очистки
# ============================================================

def _cleanup_game_step(game_id, question_id):
    """Удаляет шаг игры по game_id и question_id."""
    session = SessionLocal()
    try:
        session.query(GameStepAnswer).filter(
            GameStepAnswer.game_id == game_id,
            GameStepAnswer.question_id == question_id
        ).delete(synchronize_session=False)
        session.commit()
    finally:
        session.close()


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


def _cleanup_question(question_id):
    """Удаляет вопрос по id."""
    session = SessionLocal()
    try:
        session.query(Question).filter(Question.id == question_id).delete(
            synchronize_session=False
        )
        session.commit()
    finally:
        session.close()


# ============================================================
#  Тесты на создание шага игры
# ============================================================

def test_create_game_step_success():
    """
    Тест: успешное создание шага игры.

    Сценарий:
    1. Создаём игрока, игру и вопрос
    2. Создаём шаг с ответом True
    3. Проверяем, что шаг создался и ответ правильный
    """
    player_id = player_request.create_player(
        name=f"player_{uuid4().hex[:8]}",
        gender=None,
        login=f"login_{uuid4().hex[:8]}",
        password="password",
    )
    assert player_id is not None

    game_id = game_request.start_game(player_id)
    assert game_id is not None

    question_text = f"test_q_step_{uuid4().hex[:8]}"
    question_id = question_request.create_question(question_text)
    assert question_id is not None

    try:
        result = game_step_request.create_game_step(game_id, question_id, True)
        assert result is not None, "Шаг должен создаться"

        # Проверяем, что шаг есть в БД
        session = SessionLocal()
        try:
            step = session.query(GameStepAnswer).filter(
                GameStepAnswer.game_id == game_id,
                GameStepAnswer.question_id == question_id
            ).first()
            assert step is not None, "Шаг должен быть в БД"
            assert step.answer is True, "Ответ должен быть True"
        finally:
            session.close()
    finally:
        _cleanup_game_step(game_id, question_id)
        _cleanup_game(game_id)
        _cleanup_question(question_id)


def test_create_game_step_duplicate():
    """
    Тест: попытка создать дубликат шага (тот же вопрос в той же игре).

    Ожидаемый результат: второй вызов вернёт None (дубликат отклонён).
    """
    player_id = player_request.create_player(
        name=f"player_{uuid4().hex[:8]}",
        gender=None,
        login=f"login_{uuid4().hex[:8]}",
        password="password",
    )
    game_id = game_request.start_game(player_id)
    question_id = question_request.create_question(f"q_{uuid4().hex[:8]}")

    try:
        first = game_step_request.create_game_step(game_id, question_id, True)
        assert first is not None, "Первый шаг должен создаться"

        second = game_step_request.create_game_step(game_id, question_id, False)
        assert second is None, "Дубликат шага должен вернуть None"

        # Проверяем, что в БД одна запись
        session = SessionLocal()
        try:
            count = session.query(GameStepAnswer).filter(
                GameStepAnswer.game_id == game_id,
                GameStepAnswer.question_id == question_id
            ).count()
            assert count == 1, f"Должна быть 1 запись, а найдено {count}"
        finally:
            session.close()
    finally:
        _cleanup_game_step(game_id, question_id)
        _cleanup_game(game_id)
        _cleanup_question(question_id)


def test_create_game_step_unknown_game():
    """
    Тест: попытка создать шаг для несуществующей игры.

    Ожидаемый результат: None (игра не найдена).
    """
    fake_game_id = uuid4()  # UUID, который не существует
    question_id = question_request.create_question(f"q_{uuid4().hex[:8]}")

    try:
        result = game_step_request.create_game_step(fake_game_id, question_id, True)
        assert result is None, "Шаг для несуществующей игры не должен создаться"
    finally:
        _cleanup_question(question_id)


def test_create_game_step_unknown_question():
    """
    Тест: попытка создать шаг с несуществующим вопросом.

    Ожидаемый результат: None (вопрос не найден).
    """
    player_id = player_request.create_player(
        name=f"player_{uuid4().hex[:8]}",
        gender=None,
        login=f"login_{uuid4().hex[:8]}",
        password="password",
    )
    game_id = game_request.start_game(player_id)
    fake_question_id = 10 ** 7  # Заведомо несуществующий ID

    try:
        result = game_step_request.create_game_step(game_id, fake_question_id, True)
        assert result is None, "Шаг с несуществующим вопросом не должен создаться"
    finally:
        _cleanup_game(game_id)


# ============================================================
#  Тесты на получение шагов
# ============================================================

def test_get_steps_by_game_id():
    """
    Тест: получение всех шагов игры.
    """
    player_id = player_request.create_player(
        name=f"player_{uuid4().hex[:8]}",
        gender=None,
        login=f"login_{uuid4().hex[:8]}",
        password="password",
    )
    game_id = game_request.start_game(player_id)

    q1_id = question_request.create_question(f"q1_{uuid4().hex[:8]}")
    q2_id = question_request.create_question(f"q2_{uuid4().hex[:8]}")

    try:
        game_step_request.create_game_step(game_id, q1_id, True)
        game_step_request.create_game_step(game_id, q2_id, False)

        steps = game_request.get_steps_by_game_id(game_id)
        assert steps is not None, "Шаги должны вернуться"
        assert len(steps) == 2, f"Должно быть 2 шага, а найдено {len(steps)}"

        answers = {step.question_id: step.answer for step in steps}
        assert answers[q1_id] is True, "Ответ на q1 должен быть True"
        assert answers[q2_id] is False, "Ответ на q2 должен быть False"
    finally:
        _cleanup_game_step(game_id, q1_id)
        _cleanup_game_step(game_id, q2_id)
        _cleanup_question(q1_id)
        _cleanup_question(q2_id)
        _cleanup_game(game_id)


def test_get_steps_by_game_id_empty():
    """
    Тест: получение шагов для игры без шагов.

    Ожидаемый результат: пустой список.
    """
    player_id = player_request.create_player(
        name=f"player_{uuid4().hex[:8]}",
        gender=None,
        login=f"login_{uuid4().hex[:8]}",
        password="password",
    )
    game_id = game_request.start_game(player_id)

    try:
        steps = game_request.get_steps_by_game_id(game_id)
        assert steps == [], "Для игры без шагов должен вернуться пустой список"
    finally:
        _cleanup_game(game_id)


# ============================================================
#  Тесты на подсчёт шагов
# ============================================================

def test_count_steps_by_game_id():
    """
    Тест: подсчёт количества шагов для одной игры.
    """
    player_id = player_request.create_player(
        name=f"player_{uuid4().hex[:8]}",
        gender=None,
        login=f"login_{uuid4().hex[:8]}",
        password="password",
    )
    game_id = game_request.start_game(player_id)

    question_ids = []
    for i in range(3):
        q_id = question_request.create_question(f"q_{i}_{uuid4().hex[:8]}")
        question_ids.append(q_id)

    try:
        for q_id in question_ids:
            game_step_request.create_game_step(game_id, q_id, True)

        count = game_request.count_steps_by_game_id(game_id)
        assert count == 3, f"Должно быть 3 шага, а найдено {count}"
    finally:
        for q_id in question_ids:
            _cleanup_game_step(game_id, q_id)
            _cleanup_question(q_id)
        _cleanup_game(game_id)


def test_count_steps_for_two_games():
    """
    Тест: подсчёт шагов для двух игр по отдельности.

    Сценарий:
    1. Создаём игрока и 2 игры
    2. Создаём 5 вопросов
    3. Для game_id1 создаём 2 шага
    4. Для game_id2 создаём 3 шага
    5. Проверяем количество шагов для каждой игры отдельно
    """
    player_id = player_request.create_player(
        name=f"player_{uuid4().hex[:8]}",
        gender=None,
        login=f"login_{uuid4().hex[:8]}",
        password="password",
    )

    game_id1 = game_request.start_game(player_id)
    game_id2 = game_request.start_game(player_id)

    question_ids = []
    for i in range(5):
        q_id = question_request.create_question(f"q_{i}_{uuid4().hex[:8]}")
        question_ids.append(q_id)

    try:
        # Для game_id1 — 2 шага
        game_step_request.create_game_step(game_id1, question_ids[0], True)
        game_step_request.create_game_step(game_id1, question_ids[1], False)

        # Для game_id2 — 3 шага
        game_step_request.create_game_step(game_id2, question_ids[2], True)
        game_step_request.create_game_step(game_id2, question_ids[3], False)
        game_step_request.create_game_step(game_id2, question_ids[4], True)

        # Проверяем количество шагов для каждой игры отдельно
        count1 = game_request.count_steps_by_game_id(game_id1)
        count2 = game_request.count_steps_by_game_id(game_id2)

        assert count1 == 2, f"Для game1 должно быть 2 шага, а найдено {count1}"
        assert count2 == 3, f"Для game2 должно быть 3 шага, а найдено {count2}"
    finally:
        # Очистка: удаляем все шаги и вопросы
        for q_id in question_ids:
            _cleanup_game_step(game_id1, q_id)
            _cleanup_game_step(game_id2, q_id)
            _cleanup_question(q_id)
        _cleanup_game(game_id1)
        _cleanup_game(game_id2)


# ============================================================
#  Тесты на удаление
# ============================================================

def test_delete_game_step():
    """
    Тест: удаление шага игры по id.
    """
    player_id = player_request.create_player(
        name=f"player_{uuid4().hex[:8]}",
        gender=None,
        login=f"login_{uuid4().hex[:8]}",
        password="password",
    )
    game_id = game_request.start_game(player_id)
    question_id = question_request.create_question(f"q_{uuid4().hex[:8]}")

    try:
        step_id = game_step_request.create_game_step(game_id, question_id, True)
        assert step_id is not None

        result = game_step_request.delete_game_step(step_id)
        assert result is True, "Шаг должен удалиться"

        # Проверяем, что шага нет
        session = SessionLocal()
        try:
            step = session.query(GameStepAnswer).filter(GameStepAnswer.id == step_id).first()
            assert step is None, "Шаг должен быть удалён из БД"
        finally:
            session.close()
    finally:
        _cleanup_game(game_id)
        _cleanup_question(question_id)


def test_delete_all_steps_by_game_id():
    """
    Тест: удаление всех шагов игры.
    """
    player_id = player_request.create_player(
        name=f"player_{uuid4().hex[:8]}",
        gender=None,
        login=f"login_{uuid4().hex[:8]}",
        password="password",
    )
    game_id = game_request.start_game(player_id)

    question_ids = []
    for i in range(3):
        q_id = question_request.create_question(f"q_{i}_{uuid4().hex[:8]}")
        question_ids.append(q_id)

    try:
        for q_id in question_ids:
            game_step_request.create_game_step(game_id, q_id, True)

        result = game_step_request.delete_all_steps_by_game_id(game_id)
        assert result is True, "Все шаги должны удалиться"

        # Проверяем, что шагов нет
        count = game_request.count_steps_by_game_id(game_id)
        assert count == 0, f"Должно быть 0 шагов, а найдено {count}"
    finally:
        for q_id in question_ids:
            _cleanup_question(q_id)
        _cleanup_game(game_id)


# ============================================================
#  Тест на многопоточность
# ============================================================

def test_concurrent_create_game_steps():
    """
    Тест: 10 потоков одновременно создают шаги для одной игры.

    Проверяем:
    - Все шаги создаются успешно
    - Нет дедлоков и потерянных записей
    - Пул соединений выдерживает нагрузку
    """
    player_id = player_request.create_player(
        name=f"player_{uuid4().hex[:8]}",
        gender=None,
        login=f"login_{uuid4().hex[:8]}",
        password="password",
    )
    game_id = game_request.start_game(player_id)

    question_ids = []
    for i in range(10):
        q_id = question_request.create_question(f"concurrent_q_{i}_{uuid4().hex[:8]}")
        question_ids.append(q_id)

    NUM_THREADS = 10
    results = []
    errors = []
    lock = threading.Lock()

    def worker(question_id):
        try:
            result = game_step_request.create_game_step(game_id, question_id, True)
            with lock:
                results.append((question_id, result))
        except Exception as e:
            with lock:
                errors.append((question_id, e))

    threads = [
        threading.Thread(target=worker, args=(q_id,))
        for q_id in question_ids
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    try:
        assert len(errors) == 0, f"Были ошибки в потоках: {errors}"
        assert len(results) == NUM_THREADS

        success_count = sum(1 for _, r in results if r is not None)
        assert success_count == NUM_THREADS, f"Все {NUM_THREADS} шагов должны создаться"

        count = game_request.count_steps_by_game_id(game_id)
        assert count == NUM_THREADS, f"В БД должно быть {NUM_THREADS} шагов"
    finally:
        session = SessionLocal()
        try:
            session.query(GameStepAnswer).filter(GameStepAnswer.game_id == game_id).delete(
                synchronize_session=False
            )
            session.commit()
        finally:
            session.close()

        for q_id in question_ids:
            _cleanup_question(q_id)
        _cleanup_game(game_id)
