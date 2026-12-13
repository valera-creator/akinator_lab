from db_akinator.crud import game_request, game_step_request, hero_request, question_request, hero_question_request, \
    player_request
from db_akinator.models import MediaType


def play_akinator(player_id):
    """
    Главная функция игры.
    Возвращает True, если компьютер угадал, иначе False.
    """
    print(player_id)
    player = player_request.get_player_by_id(player_id)
    if not player:
        print(f"Ошибка: игрока с id={player_id} не существует")
        return False

    print("=== Игра началась! ===")

    # 1. Загружаем всех героев и их ответы
    all_heroes = hero_request.get_all_heroes()
    all_questions = question_request.get_all_questions()

    if not all_heroes or not all_questions:
        print("Ошибка: база знаний пуста!")
        return False

    # Создаем словарь: hero_id -> {question_id: answer}
    hero_features = {}
    for hero in all_heroes:
        # Получаем все ответы героя на вопросы
        # это функция get_hero_questions или подобная,
        # или можно напрямую через сессию)
        hqs = hero_question_request.get_hero_questions_by_hero(hero.id)
        hero_features[hero.id] = {hq.question_id: hq.answer for hq in hqs}

    # 2. Начинаем игру в БД
    game_id = game_request.start_game(player_id)
    if not game_id:
        return False

    # 3. Список кандидатов (изначально все герои)
    candidates = all_heroes.copy()
    asked_questions = set()  # Запоминаем, что уже спросили

    # 4. Цикл угадывания
    while len(candidates) > 1:
        # Ищем лучший вопрос
        best_question = _find_best_question(candidates, all_questions, asked_questions, hero_features)

        if not best_question:
            # Если не нашли вопрос (все спросили) — выходим
            break

        # Задаем вопрос (в реальности это делает интерфейс)
        # Здесь мы имитируем ответ пользователя (для теста)
        # В реальном коде это будет input() или API
        user_answer = _ask_user(best_question.question)

        # Сохраняем шаг в БД
        game_step_request.create_game_step(game_id, best_question.id, user_answer)
        asked_questions.add(best_question.id)

        # Фильтруем кандидатов
        new_candidates = []
        for hero in candidates:
            hero_ans = hero_features.get(hero.id, {}).get(best_question.id)
            if hero_ans is not None and hero_ans == user_answer:
                new_candidates.append(hero)

        candidates = new_candidates
        print(f"Осталось кандидатов: {len(candidates)}")

        # Если остался 1 кандидат — проверяем
        if len(candidates) == 1:
            break

    # 5. Финал
    if len(candidates) == 1:
        guessed_hero = candidates[0]
        print(f"Я думаю, это {guessed_hero.name}!")
        # Спрашиваем, угадали ли (в реальности через интерфейс)
        is_correct = _ask_user(f"Это {guessed_hero.name}?")

        if is_correct:
            game_request.finish_game(game_id, is_win=True, result_hero_id=guessed_hero.id)
            return True
        else:
            # Не угадали — просим имя и вселенную
            new_hero_name = input("Кто это был? ")
            new_universe_name = input("Из какой вселенной? ")
            # Определяем media_type (упрощенно — спрашиваем или ставим GAME)
            game_request.finish_game(
                game_id, is_win=False,
                new_hero_name=new_hero_name,
                new_universe_name=new_universe_name,
                media_type=MediaType.GAME
            )
            return False
    else:
        # Кандидатов несколько (не смогли разделить) — сдаемся
        print("Я не смог угадать. Кто это был?")
        new_hero_name = input("Имя: ")
        new_universe_name = input("Вселенная: ")
        game_request.finish_game(
            game_id, is_win=False,
            new_hero_name=new_hero_name,
            new_universe_name=new_universe_name,
            media_type=MediaType.GAME
        )
        return False


def _find_best_question(candidates, all_questions, asked_questions, hero_features):
    """
    Ищет вопрос, который делит кандидатов максимально близко к 50/50.
    """
    best_question = None
    min_diff = float('inf')

    for q in all_questions:
        if q.id in asked_questions:
            continue

        # Считаем, сколько ответят "Да" и "Нет"
        yes_count = 0
        no_count = 0

        for hero in candidates:
            ans = hero_features.get(hero.id, {}).get(q.id)
            if ans is True:
                yes_count += 1
            elif ans is False:
                no_count += 1
            # Если ответа нет (None), герой не участвует в разделении

        # Если вопрос вообще не разделяет (все Да или все Нет) — пропускаем
        if yes_count == 0 or no_count == 0:
            continue

        # Разница между Да и Нет (чем меньше, тем лучше)
        diff = abs(yes_count - no_count)

        if diff < min_diff:
            min_diff = diff
            best_question = q

    return best_question


def _ask_user(question_text):
    """Имитация вопроса пользователю (для теста). В реальности — интерфейс."""
    while True:
        ans = input(f"{question_text} (д/н): ").lower()
        if ans in ['д', 'да', 'y', 'yes']:
            return True
        elif ans in ['н', 'нет', 'n', 'no']:
            return False
        else:
            print("Пожалуйста, ответьте 'д' или 'н'.")
