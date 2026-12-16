import pytest
from uuid import uuid4
from db.crud import player_request
from db.models import Player
from db.database import SessionLocal
from gender import Gender


def _cleanup_player(login):
    """Удаляет игрока по логину (для очистки после теста)."""
    session = SessionLocal()
    try:
        player = session.query(Player).filter(Player.login == login).first()
        if player:
            session.delete(player)
            session.commit()
    finally:
        session.close()


def test_create_player_success():
    login = f"test_player_{uuid4().hex[:8]}"
    try:
        player_id = player_request.create_player(name="Тест", gender=None, login=login, password="123456")
        assert player_id is not None, "Игрок должен создаться"

        player = player_request.get_player_by_login(login)
        assert player is not None
        assert player.name == "Тест"
        assert player.password_hash != "123456"  # пароль захэширован
    finally:
        _cleanup_player(login)


def test_create_player_duplicate_login():
    login = f"test_dup_{uuid4().hex[:8]}"
    try:
        first_id = player_request.create_player(name="Первый", gender=None, login=login, password="123")
        assert first_id is not None

        second_id = player_request.create_player(name="Второй", gender=None, login=login, password="456")
        assert second_id is None, "Дубликат логина должен вернуть None"

        # В базе должен остаться только один игрок с этим логином
        session = SessionLocal()
        try:
            count = session.query(Player).filter(Player.login == login).count()
            assert count == 1
            p = session.query(Player).filter(Player.login == login).first()
            assert p.name == "Первый"
        finally:
            session.close()
    finally:
        _cleanup_player(login)


def test_get_player_by_login_not_found():
    login = f"no_such_{uuid4().hex[:8]}"
    player = player_request.get_player_by_login(login)
    assert player is None


def test_delete_player():
    login = f"test_del_{uuid4().hex[:8]}"
    player_id = player_request.create_player(name="Удаляемый", gender=None, login=login, password="123")
    assert player_id is not None

    result = player_request.delete_player(player_id)
    assert result is True

    player = player_request.get_player_by_login(login)
    assert player is None, "Игрок должен быть удалён"


def test_create_player_with_gender():
    login = f"test_gender_{uuid4().hex[:8]}"
    try:
        player_id = player_request.create_player(name="СПолом", login=login, password="123", gender=Gender.FEMALE)
        assert player_id is not None

        player = player_request.get_player_by_login(login)
        assert player.gender == Gender.FEMALE
    finally:
        _cleanup_player(login)
