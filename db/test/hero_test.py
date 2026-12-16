import pytest
from uuid import uuid4
from db.crud import hero_request, universe_request
from db.models import Hero, Universe, MediaType
from db.database import SessionLocal
import threading


def _cleanup_hero(name, universe_id):
    """Удаляет героя по имени и вселенной (для очистки после теста)."""
    session = SessionLocal()
    try:
        hero = session.query(Hero).filter(
            Hero.name == name,
            Hero.universe_id == universe_id
        ).first()
        if hero:
            session.delete(hero)
            session.commit()
    finally:
        session.close()


def _cleanup_universe(name):
    session = SessionLocal()
    try:
        universe = session.query(Universe).filter(Universe.name == name).first()
        if universe:
            session.delete(universe)
            session.commit()
    finally:
        session.close()


def test_create_hero_success():
    """
        Тест: успешное создание героя.
        Проверяем, что create_hero возвращает id,
        а get_hero_by_id находит созданного героя с правильными полями.
    """
    universe_name = f"test_uni_{uuid4().hex[:8]}"
    hero_name = f"test_hero_{uuid4().hex[:8]}"
    universe_id = universe_request.create_universe(universe_name)
    assert universe_id is not None

    try:
        hero_id = hero_request.create_hero(hero_name, MediaType.GAME, universe_id)
        assert hero_id is not None, "Герой должен создаться"

        hero = hero_request.get_hero_by_id(hero_id)
        assert hero is not None
        assert hero.name == hero_name
        assert hero.universe_id == universe_id
    finally:
        _cleanup_hero(hero_name, universe_id)
        _cleanup_universe(universe_name)


def test_create_hero_duplicate():
    """
        Тест: попытка создать двух героев с одинаковым именем в одной вселенной.
        Ожидаем: второй вызов вернёт None (сработает UniqueConstraint на уровне БД),
        а в таблице останется ровно одна запись.
    """
    universe_name = f"test_uni_dup_{uuid4().hex[:8]}"
    hero_name = f"test_hero_dup_{uuid4().hex[:8]}"
    universe_id = universe_request.create_universe(universe_name)

    assert universe_id is not None
    try:
        first_id = hero_request.create_hero(hero_name, MediaType.GAME, universe_id)
        assert first_id is not None

        second_id = hero_request.create_hero(hero_name, MediaType.GAME, universe_id)
        assert second_id is None, "Дубликат героя в одной вселенной должен вернуть None"

        session = SessionLocal()
        try:
            count = session.query(Hero).filter(
                Hero.name == hero_name,
                Hero.universe_id == universe_id
            ).count()
            assert count == 1
        finally:
            session.close()
    finally:
        _cleanup_hero(hero_name, universe_id)
        _cleanup_universe(universe_name)


def test_create_hero_unknown_universe():
    """
        Тест: попытка создать героя в несуществующей вселенной.
        Ожидаем: IntegrityError из-за нарушения внешнего ключа,
        функция должна вернуть None (а не упасть с исключением).
    """
    fake_universe_id = 10 ** 7  # ID, который не существует
    hero_name = f"test_hero_no_uni_{uuid4().hex[:8]}"
    hero_id = hero_request.create_hero(hero_name, MediaType.GAME, fake_universe_id)
    assert hero_id is None, "Герой не должен создаться в несуществующей вселенной"


def test_concurrent_create_same_hero():
    """
    Тест: 5 потоков одновременно пытаются создать героя
    с ОДНИМ И ТЕМ ЖЕ именем в одной вселенной.

    Ожидаем:
    - Благодаря UniqueConstraint('name', 'universe_id') в БД останется ровно 1 герой
    - Только один поток получит id, остальные — None
    - Не должно быть необработанных исключений (IntegrityError ловится внутри CRUD)
    """
    universe_name = f"test_uni_conc_{uuid4().hex[:8]}"
    hero_name = f"test_hero_conc_{uuid4().hex[:8]}"

    # Создаём вселенную заранее (однопоточно, чтобы не усложнять)
    universe_id = universe_request.create_universe(universe_name)
    assert universe_id is not None

    results = []  # сюда потоки складывают id (или None)
    errors = []  # сюда — необработанные исключения
    lock = threading.Lock()

    def worker():
        try:
            hero_id = hero_request.create_hero(hero_name, MediaType.GAME, universe_id)
            with lock:
                results.append(hero_id)
        except Exception as e:
            # Если CRUD не поймал IntegrityError — это баг модуля
            with lock:
                errors.append(e)

    # Запускаем 5 потоков одновременно
    threads = [threading.Thread(target=worker) for _ in range(5)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    try:
        # 1. Ни один поток не должен упасть с исключением
        assert len(errors) == 0, f"Были необработанные исключения: {errors}"

        # 2. Все 5 потоков должны завершиться (вернуть результат)
        assert len(results) == 5, f"Ожидали 5 результатов, получили {len(results)}"

        # 3. В базе должен быть ровно ОДИН герой с таким именем
        session = SessionLocal()
        try:
            count = session.query(Hero).filter(
                Hero.name == hero_name,
                Hero.universe_id == universe_id
            ).count()
            assert count == 1, f"Должен быть 1 герой, а найдено {count}"
        finally:
            session.close()

        # 4. Только один поток получил id (остальные — None)
        success_count = sum(1 for r in results if r is not None)
        assert success_count == 1, (
            f"Только один поток должен создать героя, а создали {success_count}"
        )
    finally:
        _cleanup_hero(hero_name, universe_id)
        _cleanup_universe(universe_name)


def test_concurrent_create_different_heroes():
    """
    Тест: 10 потоков одновременно создают РАЗНЫХ героев в одной вселенной.

    Проверяем:
    - Все герои создаются успешно (нет гонок на уровне пула соединений)
    - В базе ровно столько героев, сколько потоков
    - Нет дубликатов и потерянных записей
    """
    universe_name = f"test_uni_multi_{uuid4().hex[:8]}"
    universe_id = universe_request.create_universe(universe_name)
    assert universe_id is not None

    NUM_THREADS = 10
    results = []
    errors = []
    lock = threading.Lock()

    def worker():
        try:
            # Каждый поток создаёт героя с УНИКАЛЬНЫМ именем
            hero_id = hero_request.create_hero(
                f"hero_{uuid4().hex[:8]}",
                MediaType.GAME,
                universe_id
            )
            with lock:
                results.append(hero_id)
        except Exception as e:
            with lock:
                errors.append(e)

    threads = [threading.Thread(target=worker) for _ in range(NUM_THREADS)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    try:
        # 1. Нет исключений
        assert len(errors) == 0, f"Были ошибки: {errors}"

        # 2. Все потоки вернули результат
        assert len(results) == NUM_THREADS

        # 3. Все герои реально создались (ни один id не None)
        assert all(r is not None for r in results), (
            f"Некоторые герои не создались: {results}"
        )

        # 4. В базе ровно NUM_THREADS героев в этой вселенной
        session = SessionLocal()
        try:
            count = session.query(Hero).filter(
                Hero.universe_id == universe_id
            ).count()
            assert count == NUM_THREADS, (
                f"Должно быть {NUM_THREADS} героев, а найдено {count}"
            )
        finally:
            session.close()
    finally:
        # Удаляем всех героев в тестовой вселенной разом
        session = SessionLocal()
        try:
            session.query(Hero).filter(Hero.universe_id == universe_id).delete(
                synchronize_session=False
            )
            session.commit()
        finally:
            session.close()
        _cleanup_universe(universe_name)
