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
