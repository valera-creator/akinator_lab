import pytest
from uuid import uuid4
from db.crud import question_request
from db.models import Question
from db.database import SessionLocal


def _cleanup_question(text):
    """Удаляет вопрос по тексту (для очистки после теста)."""
    session = SessionLocal()
    try:
        session.query(Question).filter(Question.question == text).delete(
            synchronize_session=False
        )
        session.commit()
    finally:
        session.close()


def test_create_question_success():
    """
    Тест: успешное создание вопроса.
    Проверяем, что create_question возвращает id,
    а сам вопрос корректно сохраняется в БД.
    """
    question_text = f"Тестовый вопрос {uuid4().hex[:8]}?"

    try:
        # Шаг 1: создаём вопрос
        q_id = question_request.create_question(question_text)
        assert q_id is not None, "ID вопроса должен быть возвращён"

        # Шаг 2: читаем его из БД и сверяем текст
        question = question_request.get_question(q_id)
        assert question is not None, "Вопрос должен найтись по id"
        assert question.question == question_text
    finally:
        _cleanup_question(question_text)


def test_create_question_duplicate():
    """
    Тест: попытка создать два одинаковых вопроса.
    Если в модели Question на поле question стоит unique=True,
    второй вызов должен вернуть None (IntegrityError обработан в CRUD).
    """
    question_text = f"Дубликат вопроса {uuid4().hex[:8]}?"

    try:
        # Первый вопрос — создаётся успешно
        first_id = question_request.create_question(question_text)
        assert first_id is not None

        # Второй с тем же текстом — должен вернуть None
        second_id = question_request.create_question(question_text)
        assert second_id is None, "Дубликат вопроса должен вернуть None"

        # Проверяем на уровне БД: запись ровно одна
        session = SessionLocal()
        try:
            count = session.query(Question).filter(
                Question.question == question_text
            ).count()
            assert count == 1, f"Должна быть 1 запись, а найдено {count}"
        finally:
            session.close()
    finally:
        _cleanup_question(question_text)


def test_get_all_questions():
    """
    Тест: получение списка всех вопросов.
    Критично для алгоритма Акинатора — он должен видеть все вопросы в базе.
    """
    created_ids = []
    texts = []

    try:
        # Создаём 3 уникальных вопроса
        for i in range(3):
            text = f"Вопрос для списка {i} {uuid4().hex[:6]}?"
            q_id = question_request.create_question(text)
            assert q_id is not None
            created_ids.append(q_id)
            texts.append(text)

        # Получаем все вопросы
        all_questions = question_request.get_all_questions()

        # Проверяем, что наши вопросы есть в общем списке
        all_texts = [q.question for q in all_questions]
        for text in texts:
            assert text in all_texts, f"Вопрос '{text}' не найден в общем списке"
    finally:
        # Чистим
        for text in texts:
            _cleanup_question(text)


def test_get_question_not_found():
    """
    Тест: запрос несуществующего вопроса.
    Ожидаем None, а не падение с ошибкой.
    """
    # Заведомо несуществующий ID
    fake_id = 999999999
    question = question_request.get_question(fake_id)
    assert question is None, f"Ожидали None, но получили {question}"

    # Заведомо несуществующий текст
    fake_text = f"Такого вопроса точно нет {uuid4().hex[:8]}"
    question = question_request.get_question(fake_text)
    assert question is None
