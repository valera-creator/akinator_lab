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


# тесты с передаваемой чужой сессией

def test_create_hero_in_foreign_session():
    """
    Тест: создание героя в чужой транзакции (session=...).

    Проверяем:
    - create_hero работает в переданной сессии
    - Не делает commit (только flush) — коммит делает внешняя транзакция
    - После выхода из with session.begin() герой сохраняется в БД
    """
    universe_name = f"test_uni_foreign_{uuid4().hex[:8]}"
    hero_name = f"test_hero_foreign_{uuid4().hex[:8]}"

    universe_id = universe_request.create_universe(universe_name)
    assert universe_id is not None

    session = SessionLocal()
    try:
        # Начинаем внешнюю транзакцию
        with session.begin():
            hero_id = hero_request.create_hero(
                hero_name, MediaType.GAME, universe_id, session=session
            )
            assert hero_id is not None, "Герой должен создаться (flush)"

            # Проверяем, что герой виден ВНУТРИ этой же сессии
            hero = session.query(Hero).filter(Hero.id == hero_id).first()
            assert hero is not None, "Герой должен быть виден в текущей сессии"
            assert hero.name == hero_name
            assert hero.universe_id == universe_id

        # Транзакция закоммичена — проверяем, что герой в БД
        check_session = SessionLocal()
        try:
            hero = check_session.query(Hero).filter(Hero.id == hero_id).first()
            assert hero is not None, "После commit герой должен быть в БД"
            assert hero.name == hero_name
        finally:
            check_session.close()
    finally:
        session.close()
        _cleanup_hero(hero_name, universe_id)
        _cleanup_universe(universe_name)


def test_create_hero_in_foreign_session_rollback():
    """
    Тест: откат транзакции откатывает и героя, созданного через session=session.

    Проверяем атомарность: если внешняя транзакция откатилась,
    все изменения внутри неё (включая create_hero) тоже откатываются.
    """
    universe_name = f"test_uni_rollback_{uuid4().hex[:8]}"
    hero_name = f"test_hero_rollback_{uuid4().hex[:8]}"

    universe_id = universe_request.create_universe(universe_name)
    assert universe_id is not None

    session = SessionLocal()
    try:
        try:
            with session.begin():
                hero_id = hero_request.create_hero(
                    hero_name, MediaType.GAME, universe_id, session=session
                )
                assert hero_id is not None

                # Имитируем ошибку — транзакция должна откатиться
                raise RuntimeError("Искусственная ошибка для теста отката")
        except RuntimeError:
            pass  # Ожидаемое исключение

        # Проверяем, что герой НЕ сохранился (транзакция откатилась)
        check_session = SessionLocal()
        try:
            hero = check_session.query(Hero).filter(Hero.name == hero_name).first()
            assert hero is None, (
                "После rollback герой НЕ должен быть в БД"
            )
        finally:
            check_session.close()
    finally:
        session.close()
        _cleanup_hero(hero_name, universe_id)
        _cleanup_universe(universe_name)


def test_create_hero_duplicate_in_foreign_session():
    """
    Тест: при дубликате в чужой сессии create_hero возвращает ID существующего,
    а не None (как в своей сессии).

    Это критично для learn_new_hero — если герой уже есть,
    функция должна продолжить работу, а не упасть.
    """
    universe_name = f"test_uni_dup_foreign_{uuid4().hex[:8]}"
    hero_name = f"test_hero_dup_foreign_{uuid4().hex[:8]}"

    universe_id = universe_request.create_universe(universe_name)
    assert universe_id is not None

    # Сначала создаём героя обычной функцией (своя сессия)
    existing_id = hero_request.create_hero(hero_name, MediaType.GAME, universe_id)
    assert existing_id is not None

    try:
        # Теперь пытаемся создать такого же в чужой сессии
        session = SessionLocal()
        try:
            with session.begin():
                result_id = hero_request.create_hero(
                    hero_name, MediaType.GAME, universe_id, session=session
                )

                # В чужой сессии должен вернуться ID существующего, а не None!
                assert result_id is not None, (
                    "В чужой сессии при дубликате должен вернуться ID существующего"
                )
                assert result_id == existing_id, (
                    "Должен вернуться ID того же героя"
                )
        finally:
            session.close()
    finally:
        _cleanup_hero(hero_name, universe_id)
        _cleanup_universe(universe_name)


def test_create_hero_duplicate_in_own_session():
    """
    Тест: при дубликате в своей сессии (session=None) create_hero возвращает None.
    Это противоположное поведение по сравнению с чужой сессией.
    """
    universe_name = f"test_uni_dup_own_{uuid4().hex[:8]}"
    hero_name = f"test_hero_dup_own_{uuid4().hex[:8]}"

    universe_id = universe_request.create_universe(universe_name)
    assert universe_id is not None

    # Первый вызов — успех
    first_id = hero_request.create_hero(hero_name, MediaType.GAME, universe_id)
    assert first_id is not None

    try:
        # Второй вызов — дубликат, должен вернуть None
        second_id = hero_request.create_hero(hero_name, MediaType.GAME, universe_id)
        assert second_id is None, (
            "В своей сессии при дубликате должен вернуться None"
        )
    finally:
        _cleanup_hero(hero_name, universe_id)
        _cleanup_universe(universe_name)


def test_atomicity_multiple_creates_in_foreign_session():
    """
    Тест: атомарность нескольких create_hero в одной транзакции.

    Создаём 3 героев в одной транзакции.
    Если одна из операций упадёт — все три должны откатиться.
    """
    universe_name = f"test_uni_atomic_{uuid4().hex[:8]}"
    hero_name1 = f"test_hero_atomic_1_{uuid4().hex[:8]}"
    hero_name2 = f"test_hero_atomic_2_{uuid4().hex[:8]}"
    hero_name3 = f"test_hero_atomic_3_{uuid4().hex[:8]}"

    universe_id = universe_request.create_universe(universe_name)
    assert universe_id is not None

    session = SessionLocal()
    try:
        try:
            with session.begin():
                id1 = hero_request.create_hero(
                    hero_name1, MediaType.GAME, universe_id, session=session
                )
                id2 = hero_request.create_hero(
                    hero_name2, MediaType.GAME, universe_id, session=session
                )

                assert id1 is not None and id2 is not None

                # Имитируем ошибку перед третьим
                raise RuntimeError("Ошибка перед третьим героем")

                # id3 = hero_request.create_hero(hero_name3, ...)
        except RuntimeError:
            pass

        # Проверяем, что НИ ОДИН герой не сохранился
        check_session = SessionLocal()
        try:
            for name in [hero_name1, hero_name2, hero_name3]:
                hero = check_session.query(Hero).filter(Hero.name == name).first()
                assert hero is None, (
                    f"Герой '{name}' не должен быть в БД после rollback"
                )
        finally:
            check_session.close()
    finally:
        session.close()
        _cleanup_universe(universe_name)


def test_foreign_session_does_not_close_session():
    """
    Тест: при передаче сессии функция НЕ закрывает её.

    Проверяем, что после вызова create_hero(session=session)
    сессия остаётся открытой и пригодной для дальнейшей работы.
    """
    universe_name = f"test_uni_noclose_{uuid4().hex[:8]}"
    hero_name1 = f"test_hero_noclose_1_{uuid4().hex[:8]}"
    hero_name2 = f"test_hero_noclose_2_{uuid4().hex[:8]}"

    universe_id = universe_request.create_universe(universe_name)
    assert universe_id is not None

    session = SessionLocal()
    try:
        with session.begin():
            # Вызываем create_hero в чужой сессии
            hero_id = hero_request.create_hero(
                hero_name1, MediaType.GAME, universe_id, session=session
            )
            assert hero_id is not None

            # Проверяем, что сессия всё ещё жива — делаем ещё один запрос
            hero = session.query(Hero).filter(Hero.id == hero_id).first()
            assert hero is not None, (
                "Сессия должна оставаться открытой после create_hero"
            )

            # Создаём ещё одного героя в той же сессии
            id2 = hero_request.create_hero(
                hero_name2, MediaType.GAME, universe_id, session=session
            )
            assert id2 is not None, (
                "Сессия должна позволять делать новые операции"
            )
    finally:
        session.close()
        _cleanup_hero(hero_name1, universe_id)
        _cleanup_hero(hero_name2, universe_id)
        _cleanup_universe(universe_name)


def test_foreign_session_unknown_universe_raises():
    """
    Тест: в чужой сессии при несуществующей вселенной
    create_hero пробрасывает ValueError, а не возвращает None.

    Это важно для learn_new_hero — чтобы внешняя транзакция
    могла корректно обработать ошибку и сделать rollback.
    """
    universe_name = f"test_uni_unknown_{uuid4().hex[:8]}"
    hero_name = f"test_hero_unknown_{uuid4().hex[:8]}"

    fake_universe_id = 10 ** 7  # ID, который не существует

    session = SessionLocal()
    try:
        error_caught = False
        try:
            with session.begin():
                hero_request.create_hero(
                    hero_name, MediaType.GAME, fake_universe_id, session=session
                )
        except ValueError as e:
            error_caught = True
            assert "не существует" in str(e).lower() or "universe" in str(e).lower()

        assert error_caught, (
            "В чужой сессии при несуществующей вселенной должно быть исключение"
        )
    finally:
        session.close()
