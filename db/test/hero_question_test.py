import pytest
import threading
from uuid import uuid4
from db.crud import hero_request, question_request, hero_question_request, universe_request
from db.models import Hero, Question, HeroQuestion, Universe, MediaType
from db.database import SessionLocal


# ============================================================
#  Вспомогательные функции для очистки тестовых данных
# ============================================================

def _cleanup_hero_question(hero_id, question_id):
    """
    Удаляет связь между героем и вопросом по составному ключу.
    Используется в finally-блоках тестов для удаления тестовых данных.
    """
    session = SessionLocal()
    try:
        # Один запрос вместо двух: сразу удаляем по фильтру
        session.query(HeroQuestion).filter(
            HeroQuestion.hero_id == hero_id,
            HeroQuestion.question_id == question_id
        ).delete(synchronize_session=False)
        session.commit()
    finally:
        session.close()


def _cleanup_hero(hero_id, universe_id):
    """
    Удаляет героя по его id и universe_id.
    universe_id нужен для точной идентификации,
    если вдруг id героя неизвестен.
    """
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
    """Удаляет вселенную по её id."""
    session = SessionLocal()
    try:
        session.query(Universe).filter(Universe.id == universe_id).delete(
            synchronize_session=False
        )
        session.commit()
    finally:
        session.close()


def _cleanup_question(question_id):
    """Удаляет вопрос по его id."""
    session = SessionLocal()
    try:
        session.query(Question).filter(Question.id == question_id).delete(
            synchronize_session=False
        )
        session.commit()
    finally:
        session.close()


# ============================================================
#  Тесты на создание связи HeroQuestion
# ============================================================

def test_create_hero_question_success():
    """
    Тест: успешное создание связи герой-вопрос.

    Сценарий:
    1. Создаём вселенную, героя и вопрос
    2. Создаём связь между ними с ответом True
    3. Проверяем, что связь вернулась (True)
    4. Читаем связь из БД и проверяем поле answer

    Ожидаемый результат: связь создана, answer == True.
    """
    # Генерируем уникальные имена для изоляции тестов
    universe_name = f"test_uni_hq_{uuid4().hex[:8]}"
    hero_name = f"test_hero_hq_{uuid4().hex[:8]}"
    question_text = f"test_q_hq_{uuid4().hex[:8]}"

    # Шаг 1: создаём зависимые сущности
    universe_id = universe_request.create_universe(universe_name)
    question_id = question_request.create_question(question_text)
    assert universe_id is not None and question_id is not None, \
        "Вселенная и вопрос должны создаться"

    hero_id = hero_request.create_hero(hero_name, MediaType.GAME, universe_id)
    assert hero_id is not None, "Герой должен создаться"

    try:
        # Шаг 2: создаём связь
        result = hero_question_request.create_hero_question(
            hero_id, question_id, True
        )
        assert result is True, "Связь должна создаться (вернуть True)"

        # Шаг 3: читаем связь из БД и проверяем
        hq = hero_question_request.get_hero_question_by_id(hero_id, question_id)
        assert hq is not None, "Связь должна найтись по составному ключу"
        assert hq.answer is True, "Ответ должен быть True"
    finally:
        # Очистка в обратном порядке создания (сначала связи, потом сущности)
        _cleanup_hero_question(hero_id, question_id)
        _cleanup_hero(hero_id, universe_id)
        _cleanup_question(question_id)
        _cleanup_universe(universe_id)


def test_create_hero_question_duplicate():
    """
    Тест: попытка создать дубликат связи (тот же герой + тот же вопрос).

    Сценарий:
    1. Создаём первую связь с ответом True
    2. Пытаемся создать вторую связь с теми же hero_id и question_id,
       но с ответом False
    3. Проверяем, что вторая попытка вернула False (дубликат отклонён)
    4. Проверяем на уровне БД: запись ровно одна

    Ожидаемый результат: UniqueConstraint(hero_id, question_id) сработал,
    в базе одна запись с ответом True.
    """

    universe_name = f"test_uni_hq_dup_{uuid4().hex[:8]}"
    hero_name = f"test_hero_hq_dup_{uuid4().hex[:8]}"
    question_text = f"test_q_hq_dup_{uuid4().hex[:8]}"

    universe_id = universe_request.create_universe(universe_name)
    question_id = question_request.create_question(question_text)
    hero_id = hero_request.create_hero(hero_name, MediaType.GAME, universe_id)
    assert all([universe_id, question_id, hero_id]), \
        "Все зависимые сущности должны создаться"

    try:
        # Первая связь — создаётся успешно
        first = hero_question_request.create_hero_question(
            hero_id, question_id, True
        )
        assert first is True, "Первая связь должна создаться"

        # Вторая связь с теми же ключами — должна вернуть False
        second = hero_question_request.create_hero_question(
            hero_id, question_id, False
        )
        assert second is False, \
            "Дубликат связи должен вернуть False (IntegrityError обработан)"

        # Проверяем на уровне БД: запись ровно одна
        session = SessionLocal()
        try:
            count = session.query(HeroQuestion).filter(
                HeroQuestion.hero_id == hero_id,
                HeroQuestion.question_id == question_id
            ).count()
            assert count == 1, f"Должна быть 1 запись, а найдено {count}"

            # Дополнительно: проверяем, что ответ остался True (первый)
            hq = session.query(HeroQuestion).filter(
                HeroQuestion.hero_id == hero_id,
                HeroQuestion.question_id == question_id
            ).first()
            assert hq.answer is True, "Ответ должен остаться от первой записи"
        finally:
            session.close()
    finally:
        _cleanup_hero_question(hero_id, question_id)
        _cleanup_hero(hero_id, universe_id)
        _cleanup_question(question_id)
        _cleanup_universe(universe_id)


def test_create_hero_question_unknown_hero():
    """
    Тест: попытка создать связь с несуществующим hero_id.

    Сценарий:
    1. Создаём вопрос (он существует)
    2. Пытаемся создать связь с fake_hero_id = 10^7 (не существует)
    3. Проверяем, что функция вернула False

    Ожидаемый результат: IntegrityError из-за нарушения внешнего ключа
    на hero_id, функция обработала его и вернула False.
    """

    question_text = f"test_q_unknown_hero_{uuid4().hex[:8]}"
    question_id = question_request.create_question(question_text)
    assert question_id is not None

    fake_hero_id = 10 ** 7  # Заведомо несуществующий ID

    try:
        result = hero_question_request.create_hero_question(
            fake_hero_id, question_id, True
        )
        assert result is False, \
            "Связь с несуществующим героем не должна создаться"
    finally:
        _cleanup_question(question_id)


def test_create_hero_question_unknown_question():
    """
    Тест: попытка создать связь с несуществующим question_id.

    Сценарий:
    1. Создаём вселенную и героя (они существуют)
    2. Пытаемся создать связь с fake_question_id = 10^7 (не существует)
    3. Проверяем, что функция вернула False

    Ожидаемый результат: IntegrityError из-за нарушения внешнего ключа
    на question_id, функция обработала его и вернула False.
    """
    universe_name = f"test_uni_unknown_q_{uuid4().hex[:8]}"
    hero_name = f"test_hero_unknown_q_{uuid4().hex[:8]}"

    universe_id = universe_request.create_universe(universe_name)
    hero_id = hero_request.create_hero(hero_name, MediaType.GAME, universe_id)
    assert universe_id is not None and hero_id is not None

    fake_question_id = 10 ** 6  # Заведомо несуществующий ID

    try:
        result = hero_question_request.create_hero_question(
            hero_id, fake_question_id, True
        )
        assert result is False, \
            "Связь с несуществующим вопросом не должна создаться"
    finally:
        _cleanup_hero(hero_id, universe_id)
        _cleanup_universe(universe_id)


def test_concurrent_create_hero_questions():
    """
    Тест: 10 потоков одновременно создают РАЗНЫЕ связи для одного героя.

    Сценарий:
    1. Создаём одного героя и 10 вопросов
    2. Запускаем 10 потоков, каждый создаёт связь героя с "своим" вопросом
    3. Проверяем, что все 10 связей создались успешно

    Что проверяем:
    - Пул соединений выдерживает нагрузку (нет "Too many connections")
    - Сессии потокобезопасны (каждый поток работает со своей сессией)
    - Нет потерянных записей (все 10 связей есть в БД)
    - Нет дедлоков (все потоки завершились без ошибок)
    """
    universe_name = f"test_uni_conc_{uuid4().hex[:8]}"
    hero_name = f"test_hero_conc_{uuid4().hex[:8]}"

    # Создаём вселенную и героя (однопоточно, чтобы не усложнять)
    universe_id = universe_request.create_universe(universe_name)
    assert universe_id is not None

    hero_id = hero_request.create_hero(hero_name, MediaType.GAME, universe_id)
    assert hero_id is not None

    # Создаём 10 вопросов
    question_ids = []
    question_texts = []
    for i in range(10):
        text = f"concurrent_q_{i}_{uuid4().hex[:6]}"
        q_id = question_request.create_question(text)
        assert q_id is not None, f"Вопрос {i} должен создаться"
        question_ids.append(q_id)
        question_texts.append(text)

    NUM_THREADS = 10
    results = []
    errors = []
    lock = threading.Lock()

    def worker(question_id):
        """Поток создаёт связь героя с конкретным вопросом."""
        try:
            result = hero_question_request.create_hero_question(
                hero_id, question_id, True
            )
            with lock:
                results.append((question_id, result))
        except Exception as e:
            with lock:
                errors.append((question_id, e))

    # Запускаем все 10 потоков одновременно
    threads = [
        threading.Thread(target=worker, args=(q_id,))
        for q_id in question_ids
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    try:
        # 1. Ни один поток не должен упасть с необработанным исключением
        assert len(errors) == 0, f"Были ошибки в потоках: {errors}"

        # 2. Все 10 потоков должны завершиться
        assert len(results) == NUM_THREADS, (
            f"Ожидали {NUM_THREADS} результатов, получили {len(results)}"
        )

        # 3. Все связи должны создаться (результат True)
        success_count = sum(1 for _, r in results if r is True)
        assert success_count == NUM_THREADS, (
            f"Должно быть {NUM_THREADS} успешных связей, а создано {success_count}"
        )

        # 4. Проверяем на уровне БД: у героя ровно 10 связей
        session = SessionLocal()
        try:
            count = session.query(HeroQuestion).filter(
                HeroQuestion.hero_id == hero_id
            ).count()
            assert count == NUM_THREADS, (
                f"В БД должно быть {NUM_THREADS} связей, а найдено {count}"
            )
        finally:
            session.close()
    finally:
        # Очистка: удаляем все связи героя, потом вопросы, героя, вселенную
        session = SessionLocal()
        try:
            session.query(HeroQuestion).filter(
                HeroQuestion.hero_id == hero_id
            ).delete(synchronize_session=False)
            session.commit()
        finally:
            session.close()

        for text in question_texts:
            _cleanup_question_by_text(text)
        _cleanup_hero(hero_id, universe_id)
        _cleanup_universe(universe_id)


def test_concurrent_create_duplicate_hero_question():
    """
    Тест: 5 потоков одновременно пытаются создать ОДНУ И ТУ ЖЕ связь
    (тот же hero_id + тот же question_id).

    Сценарий:
    1. Создаём одного героя и один вопрос
    2. Запускаем 5 потоков, каждый пытается создать связь между ними
    3. Проверяем, что в БД осталась ровно ОДНА связь

    Что проверяем:
    - UniqueConstraint(hero_id, question_id) работает в конкурентной среде
    - CRUD корректно обрабатывает IntegrityError (возвращает False, а не падает)
    - Только один поток "победил" в гонке, остальные получили False
    - Нет дедлоков и зависаний
    """
    universe_name = f"test_uni_dup_conc_{uuid4().hex[:8]}"
    hero_name = f"test_hero_dup_conc_{uuid4().hex[:8]}"
    question_text = f"test_q_dup_conc_{uuid4().hex[:8]}"

    universe_id = universe_request.create_universe(universe_name)
    question_id = question_request.create_question(question_text)
    hero_id = hero_request.create_hero(hero_name, MediaType.GAME, universe_id)
    assert all([universe_id, question_id, hero_id])

    NUM_THREADS = 5
    results = []
    errors = []
    lock = threading.Lock()

    def worker():
        """Поток пытается создать связь с теми же ключами."""
        try:
            result = hero_question_request.create_hero_question(
                hero_id, question_id, True
            )
            with lock:
                results.append(result)
        except Exception as e:
            with lock:
                errors.append(e)

    # Запускаем 5 потоков одновременно
    threads = [threading.Thread(target=worker) for _ in range(NUM_THREADS)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    try:
        # 1. Ни один поток не должен упасть с необработанным исключением
        #    (IntegrityError должен быть пойман внутри CRUD)
        assert len(errors) == 0, f"Были необработанные исключения: {errors}"

        # 2. Все 5 потоков должны завершиться
        assert len(results) == NUM_THREADS, (
            f"Ожидали {NUM_THREADS} результатов, получили {len(results)}"
        )

        # 3. В БД должна быть ровно ОДНА связь
        session = SessionLocal()
        try:
            count = session.query(HeroQuestion).filter(
                HeroQuestion.hero_id == hero_id,
                HeroQuestion.question_id == question_id
            ).count()
            assert count == 1, (
                f"Должна быть 1 связь, а найдено {count}"
            )
        finally:
            session.close()

        # 4. Только один поток получил True (остальные — False)
        success_count = sum(1 for r in results if r is True)
        assert success_count == 1, (
            f"Только один поток должен создать связь, а создали {success_count}"
        )

        fail_count = sum(1 for r in results if r is False)
        assert fail_count == NUM_THREADS - 1, (
            f"Остальные {NUM_THREADS - 1} потоков должны получить False"
        )
    finally:
        _cleanup_hero_question(hero_id, question_id)
        _cleanup_hero(hero_id, universe_id)
        _cleanup_question(question_id)
        _cleanup_universe(universe_id)


# Вспомогательная функция для очистки по тексту вопроса
def _cleanup_question_by_text(text):
    """Удаляет вопрос по тексту (для очистки после многопоточного теста)."""
    session = SessionLocal()
    try:
        session.query(Question).filter(Question.question == text).delete(
            synchronize_session=False
        )
        session.commit()
    finally:
        session.close()


# ============================================================
#  Тесты для режима переданной сессии (session=...)
# ============================================================

def test_create_hero_question_in_foreign_session():
    """
    Тест: создание связи в чужой транзакции (session=...).

    Проверяем:
    - create_hero_question работает в переданной сессии
    - Не делает commit (только flush)
    - После выхода из with session.begin() связь сохраняется в БД
    """
    universe_name = f"test_uni_hq_foreign_{uuid4().hex[:8]}"
    hero_name = f"test_hero_hq_foreign_{uuid4().hex[:8]}"
    question_text = f"test_q_hq_foreign_{uuid4().hex[:8]}"

    universe_id = universe_request.create_universe(universe_name)
    question_id = question_request.create_question(question_text)
    hero_id = hero_request.create_hero(hero_name, MediaType.GAME, universe_id)
    assert all([universe_id, question_id, hero_id])

    session = SessionLocal()
    try:
        with session.begin():
            result = hero_question_request.create_hero_question(
                hero_id, question_id, True, session=session
            )
            assert result is True, "Связь должна создаться (flush)"

            # Проверяем, что связь видна внутри сессии
            hq = session.query(HeroQuestion).filter(
                HeroQuestion.hero_id == hero_id,
                HeroQuestion.question_id == question_id
            ).first()
            assert hq is not None, "Связь должна быть видна в текущей сессии"
            assert hq.answer is True

        # Транзакция закоммичена — проверяем, что связь в БД
        check_session = SessionLocal()
        try:
            hq = check_session.query(HeroQuestion).filter(
                HeroQuestion.hero_id == hero_id,
                HeroQuestion.question_id == question_id
            ).first()
            assert hq is not None, "После commit связь должна быть в БД"
        finally:
            check_session.close()
    finally:
        session.close()
        _cleanup_hero_question(hero_id, question_id)
        _cleanup_hero(hero_id, universe_id)
        _cleanup_question(question_id)
        _cleanup_universe(universe_id)


def test_create_hero_question_in_foreign_session_rollback():
    """
    Тест: откат транзакции откатывает и связь, созданную через session=session.

    Проверяем атомарность: если внешняя транзакция откатилась,
    связь тоже откатывается.
    """
    universe_name = f"test_uni_hq_rollback_{uuid4().hex[:8]}"
    hero_name = f"test_hero_hq_rollback_{uuid4().hex[:8]}"
    question_text = f"test_q_hq_rollback_{uuid4().hex[:8]}"

    universe_id = universe_request.create_universe(universe_name)
    question_id = question_request.create_question(question_text)
    hero_id = hero_request.create_hero(hero_name, MediaType.GAME, universe_id)
    assert all([universe_id, question_id, hero_id])

    session = SessionLocal()
    try:
        try:
            with session.begin():
                result = hero_question_request.create_hero_question(
                    hero_id, question_id, True, session=session
                )
                assert result is True

                # Имитируем ошибку — транзакция должна откатиться
                raise RuntimeError("Искусственная ошибка для теста отката")
        except RuntimeError:
            pass

        # Проверяем, что связь НЕ сохранилась
        check_session = SessionLocal()
        try:
            hq = check_session.query(HeroQuestion).filter(
                HeroQuestion.hero_id == hero_id,
                HeroQuestion.question_id == question_id
            ).first()
            assert hq is None, "После rollback связь НЕ должна быть в БД"
        finally:
            check_session.close()
    finally:
        session.close()
        _cleanup_hero_question(hero_id, question_id)
        _cleanup_hero(hero_id, universe_id)
        _cleanup_question(question_id)
        _cleanup_universe(universe_id)


def test_create_hero_question_duplicate_in_foreign_session():
    """
    Тест: при дубликате в чужой сессии create_hero_question возвращает False
    (не падает с исключением).

    Это важно для _add_new_data — если связь уже есть, функция просто
    пропускает её, а не ломает транзакцию.
    """
    universe_name = f"test_uni_hq_dup_foreign_{uuid4().hex[:8]}"
    hero_name = f"test_hero_hq_dup_foreign_{uuid4().hex[:8]}"
    question_text = f"test_q_hq_dup_foreign_{uuid4().hex[:8]}"

    universe_id = universe_request.create_universe(universe_name)
    question_id = question_request.create_question(question_text)
    hero_id = hero_request.create_hero(hero_name, MediaType.GAME, universe_id)
    assert all([universe_id, question_id, hero_id])

    # Сначала создаём связь обычной функцией (своя сессия)
    first = hero_question_request.create_hero_question(hero_id, question_id, True)
    assert first is True

    try:
        # Теперь пытаемся создать такую же в чужой сессии
        session = SessionLocal()
        try:
            with session.begin():
                result = hero_question_request.create_hero_question(
                    hero_id, question_id, False, session=session
                )

                # В чужой сессии дубликат → False (не падает!)
                assert result is False, (
                    "В чужой сессии при дубликате должен вернуться False"
                )
        finally:
            session.close()

        # Проверяем, что в БД осталась одна связь с ответом True
        check_session = SessionLocal()
        try:
            hq = check_session.query(HeroQuestion).filter(
                HeroQuestion.hero_id == hero_id,
                HeroQuestion.question_id == question_id
            ).first()
            assert hq is not None
            assert hq.answer is True, "Ответ должен остаться от первой записи"
        finally:
            check_session.close()
    finally:
        _cleanup_hero_question(hero_id, question_id)
        _cleanup_hero(hero_id, universe_id)
        _cleanup_question(question_id)
        _cleanup_universe(universe_id)