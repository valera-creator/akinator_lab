from db_akinator.crud.hero_question_request import create_hero_question
from db_akinator.crud.question_request import get_all_questions
from db_akinator.crud.hero_request import get_hero_by_name
import json


def make_hero_question_fill():
    # получаем все вопросы из базы (чтобы знать их ID)
    all_questions = get_all_questions()
    # создаем словарь: текст вопроса -> ID
    q_dict = {q.question: q.id for q in all_questions}

    try:
        with open('hero_question.json', 'r', encoding='utf-8') as f:
            heroes_answers = json.load(f)
    except FileNotFoundError:
        print("Ошибка: файл hero_question.json не найден!")
        return
    except json.JSONDecodeError:
        print("Ошибка: файл hero_question.json содержит некорректный JSON!")
        return

    # проходим по всем героям и их ответам
    success_count = 0
    error_count = 0
    for hero_name, answers_dict in heroes_answers.items():
        # Находим героя в базе по имени
        hero = get_hero_by_name(hero_name)
        if not hero:
            print(f"Герой '{hero_name}' не найден в базе.")
            error_count += 1
            continue

        # Проходим по всем вопросам для этого героя
        for question_text, answer in answers_dict.items():
            # Находим ID вопроса по его тексту
            question_id = q_dict.get(question_text)

            if not question_id:
                print(f"Вопрос '{question_text}' не найден в базе.")
                error_count += 1
                continue

            # Создаем связь (или обновляем, если она уже есть)
            is_created = create_hero_question(hero.id, question_id, answer)
            if is_created:
                success_count += 1
                print(f"связь вопрос-ответ{hero} {question_text} создана")
            else:
                print(f"связь вопрос-ответ{hero} {question_text} не создана")

    print(f"Заполнение таблицы HeroQuestion завершено.\n Успешно: {success_count}, Ошибок: {error_count} ---")
