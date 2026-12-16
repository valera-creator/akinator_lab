import uuid

import pytest
import threading
from uuid import uuid4
from db.crud import universe_request
from db.models import Universe
from db.database import SessionLocal


def _cleanup_universe(name):
    """Удаляет вселенную по имени (для очистки после теста)."""
    session = SessionLocal()
    try:
        universe = session.query(Universe).filter(Universe.name == name).first()
        if universe:
            session.delete(universe)
            session.commit()
    finally:
        session.close()


def test_create_universe_success():
    name = f"ТестоваяВселенная_{uuid4().hex[:8]}"
    try:
        universe_id = universe_request.create_universe(name)
        assert universe_id is not None, "Вселенная должна создаться"

        universe = universe_request.get_universe(universe_id)
        assert universe is not None
        assert universe.name == name
    finally:
        _cleanup_universe(name)


def test_create_universe_duplicate():
    name = f"ДубликатВселенной_{uuid4().hex[:8]}"
    try:
        first_id = universe_request.create_universe(name)
        assert first_id is not None

        second_id = universe_request.create_universe(name)
        assert second_id is None, "Дубликат вселенной должен вернуть None"

        # В базе должна быть только одна вселенная с этим именем
        session = SessionLocal()
        try:
            count = session.query(Universe).filter(Universe.name == name).count()
            assert count == 1
        finally:
            session.close()
    finally:
        _cleanup_universe(name)


def test_get_all_universes():
    name = f"ВселеннаяДляСписка_{uuid4().hex[:8]}"
    try:
        universe_id = universe_request.create_universe(name)
        assert universe_id is not None

        universes = universe_request.get_all_universes()
        assert universes is not None
        # Проверяем, что наша вселенная есть в списке
        names = [u.name for u in universes]
        assert name in names
    finally:
        _cleanup_universe(name)


def test_get_universe_not_found():
    # Ищем несуществующую вселенную по ID (UUID)
    id_universe = universe_request.create_universe(f"temp_{uuid4().hex[:8]}")
    assert id_universe is not None, "Не удалось создать тестовую вселенную"

    session = SessionLocal()
    try:
        if id_universe:
            universe = universe_request.get_universe(id_universe)
            session.delete(universe)
            session.commit()
    finally:
        session.close()

    universe = universe_request.get_universe(id_universe)
    assert universe is None


def test_concurrent_create_universe():
    """5 потоков одновременно пытаются создать одну и ту же вселенную.
    Должна быть создана ровно одна, остальные — корректно обработаны."""

    name = f"concurrent_{uuid.uuid4().hex[:8]}"
    results = []
    errors = []
    lock = threading.Lock()  # ← потокобезопасный доступ к спискам

    def worker():
        try:
            res = universe_request.create_universe(name)
            with lock:
                results.append(res)
        except Exception as e:
            with lock:
                errors.append(e)

    threads = [threading.Thread(target=worker) for _ in range(5)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    try:
        # 1. Не должно быть необработанных исключений
        assert len(errors) == 0, f"Были ошибки: {errors}"

        # 2. В базе должна быть ровно ОДНА вселенная с таким именем
        session = SessionLocal()
        try:
            count = session.query(Universe).filter(Universe.name == name).count()
            assert count == 1, f"Должна быть 1 вселенная, а найдено {count}"
        finally:
            session.close()

        # 3. Только один поток получил ID (остальные — None)
        success_count = sum(1 for r in results if r is not None)
        assert success_count == 1, (
            f"Только один поток должен создать вселенную, а создали {success_count}"
        )
    finally:
        # Очистка всегда выполняется, даже если assert упал
        session = SessionLocal()
        try:
            session.query(Universe).filter(Universe.name == name).delete()
            session.commit()
        finally:
            session.close()


# ============================================================
#  Тесты для режима переданной сессии (session=...)
# ============================================================

def test_create_universe_in_foreign_session():
    """
    Тест: создание вселенной в чужой транзакции (session=...).

    Проверяем:
    - create_universe работает в переданной сессии
    - Не делает commit (только flush) — коммит делает внешняя транзакция
    - После выхода из with session.begin() вселенная сохраняется в БД
    """
    name = f"foreign_session_{uuid4().hex[:8]}"

    session = SessionLocal()
    try:
        # Начинаем внешнюю транзакцию
        with session.begin():
            universe_id = universe_request.create_universe(name, session=session)
            assert universe_id is not None, "Вселенная должна создаться (flush)"

            # Проверяем, что вселенная видна ВНУТРИ этой же сессии
            universe = session.query(Universe).filter(Universe.id == universe_id).first()
            assert universe is not None, "Вселенная должна быть видна в текущей сессии"
            assert universe.name == name

        # Транзакция закоммичена — проверяем, что вселенная в БД
        check_session = SessionLocal()
        try:
            universe = check_session.query(Universe).filter(Universe.id == universe_id).first()
            assert universe is not None, "После commit вселенная должна быть в БД"
            assert universe.name == name
        finally:
            check_session.close()
    finally:
        session.close()
        _cleanup_universe(name)


def test_create_universe_in_foreign_session_rollback():
    """
    Тест: откат транзакции откатывает и вселенную, созданную через session=session.

    Проверяем атомарность: если внешняя транзакция откатилась,
    все изменения внутри неё (включая create_universe) тоже откатываются.
    """
    name = f"rollback_test_{uuid4().hex[:8]}"

    session = SessionLocal()
    try:
        try:
            with session.begin():
                universe_id = universe_request.create_universe(name, session=session)
                assert universe_id is not None

                # Имитируем ошибку — транзакция должна откатиться
                raise RuntimeError("Искусственная ошибка для теста отката")
        except RuntimeError:
            pass  # Ожидаемое исключение

        # Проверяем, что вселенная НЕ сохранилась (транзакция откатилась)
        check_session = SessionLocal()
        try:
            universe = check_session.query(Universe).filter(Universe.name == name).first()
            assert universe is None, (
                "После rollback вселенная НЕ должна быть в БД"
            )
        finally:
            check_session.close()
    finally:
        session.close()


def test_create_universe_duplicate_in_foreign_session():
    """
    Тест: при дубликате в чужой сессии create_universe возвращает ID существующей,
    а не None (как в своей сессии).

    Это критично для learn_new_hero — если вселенная уже есть,
    функция должна продолжить работу, а не упасть.
    """
    name = f"duplicate_foreign_{uuid4().hex[:8]}"

    # Сначала создаём вселенную обычной функцией (своя сессия)
    existing_id = universe_request.create_universe(name)
    assert existing_id is not None

    try:
        # Теперь пытаемся создать такую же в чужой сессии
        session = SessionLocal()
        try:
            with session.begin():
                result_id = universe_request.create_universe(name, session=session)

                # В чужой сессии должен вернуться ID существующей, а не None!
                assert result_id is not None, (
                    "В чужой сессии при дубликате должен вернуться ID существующей"
                )
                assert result_id == existing_id, (
                    "Должен вернуться ID той же вселенной"
                )
        finally:
            session.close()
    finally:
        _cleanup_universe(name)


def test_create_universe_duplicate_in_own_session():
    """
    Тест: при дубликате в своей сессии (session=None) create_universe возвращает None.
    Это противоположное поведение по сравнению с чужой сессией.
    """
    name = f"duplicate_own_{uuid4().hex[:8]}"

    # Первый вызов — успех
    first_id = universe_request.create_universe(name)
    assert first_id is not None

    try:
        # Второй вызов — дубликат, должен вернуть None
        second_id = universe_request.create_universe(name)
        assert second_id is None, (
            "В своей сессии при дубликате должен вернуться None"
        )
    finally:
        _cleanup_universe(name)


def test_atomicity_multiple_creates_in_foreign_session():
    """
    Тест: атомарность нескольких create_universe в одной транзакции.

    Создаём 3 вселенные в одной транзакции.
    Если одна из операций упадёт — все три должны откатиться.
    """
    name1 = f"atomic_1_{uuid4().hex[:8]}"
    name2 = f"atomic_2_{uuid4().hex[:8]}"
    name3 = f"atomic_3_{uuid4().hex[:8]}"

    session = SessionLocal()
    try:
        try:
            with session.begin():
                id1 = universe_request.create_universe(name1, session=session)
                id2 = universe_request.create_universe(name2, session=session)

                assert id1 is not None and id2 is not None

                # Имитируем ошибку перед третьей
                raise RuntimeError("Ошибка перед третьей вселенной")

                # id3 = universe_request.create_universe(name3, session=session)
        except RuntimeError:
            pass

        # Проверяем, что НИ ОДНА вселенная не сохранилась
        check_session = SessionLocal()
        try:
            for name in [name1, name2, name3]:
                universe = check_session.query(Universe).filter(Universe.name == name).first()
                assert universe is None, (
                    f"Вселенная '{name}' не должна быть в БД после rollback"
                )
        finally:
            check_session.close()
    finally:
        session.close()


def test_foreign_session_does_not_close_session():
    """
    Тест: при передаче сессии функция НЕ закрывает её.

    Проверяем, что после вызова create_universe(session=session)
    сессия остаётся открытой и пригодной для дальнейшей работы.
    """
    name = f"no_close_{uuid4().hex[:8]}"

    session = SessionLocal()
    try:
        with session.begin():
            # Вызываем create_universe в чужой сессии
            universe_id = universe_request.create_universe(name, session=session)
            assert universe_id is not None

            # Проверяем, что сессия всё ещё жива — делаем ещё один запрос
            universe = session.query(Universe).filter(Universe.id == universe_id).first()
            assert universe is not None, (
                "Сессия должна оставаться открытой после create_universe"
            )

            # Создаём ещё одну вселенную в той же сессии
            name2 = f"no_close_2_{uuid4().hex[:8]}"
            id2 = universe_request.create_universe(name2, session=session)
            assert id2 is not None, (
                "Сессия должна позволять делать новые операции"
            )
    finally:
        session.close()
        _cleanup_universe(name)


def test_foreign_session_error_propagates():
    """
    Тест: при реальной ошибке (не дубликат) в чужой сессии
    исключение пробрасывается дальше, а не проглатывается.

    Например, если передать некорректные данные (StatementError),
    функция должна raise, а не return None.
    """
    # Передаём слишком длинное имя, которое нарушит ограничение БД
    # (если в модели есть длина, например String(100))
    long_name = "x" * 10000

    session = SessionLocal()
    try:
        error_caught = False
        try:
            with session.begin():
                universe_request.create_universe(long_name, session=session)
        except Exception as e:
            error_caught = True
            # Исключение должно проброситься (не проглочено)
            assert isinstance(e, Exception), "Должно быть исключение"

        assert error_caught, (
            "В чужой сессии ошибка должна проброситься дальше, а не return None"
        )
    finally:
        session.close()
