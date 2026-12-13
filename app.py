from db_akinator.crud import game_request, game_step_request, hero_request, question_request, hero_question_request, \
    player_request
from db_akinator.models import MediaType
import math


def play_akinator(player_id, max_questions=25, min_questions=5, confidence_threshold=0.7):
    """
    Главная функция игры с плавным сужением.

    max_questions — максимум вопросов
    min_questions — минимум вопросов перед предложением ответа
    confidence_threshold — порог уверенности (0.0-1.0) для предложения ответа
    """
    print(f"Начинаем игру для игрока с ID: {player_id}")
    player = player_request.get_player_by_id(player_id)
    if not player:
        print(f"Ошибка: игрока с id={player_id} не существует")
        return False

    print("=== Игра началась! ===")

    # 1. Загружаем всех героев и их ответы
    all_heroes = hero_request.get_all_heroes()
    all_questions = question_request.get_all_questions()

    if not all_heroes or not all_questions:
        print("Ошибка: база знаний пуста! Запустите seed.")
        return False

    # Создаем словарь: hero_id -> {question_id: answer}
    hero_features = {}
    for hero in all_heroes:
        hqs = hero_question_request.get_hero_questions_by_hero(hero.id)
        hero_features[hero.id] = {hq.question_id: hq.answer for hq in hqs}

    # 2. Начинаем игру в БД
    game_id = game_request.start_game(player_id)
    if not game_id:
        return False

    # 3. Инициализация весов кандидатов (все равны)
    candidates = {hero.id: 1.0 for hero in all_heroes}
    hero_map = {hero.id: hero for hero in all_heroes}

    asked_questions = set()
    question_count = 0

    # 4. Цикл угадывания
    while question_count < max_questions:
        # Проверяем, есть ли кандидат с высокой уверенностью
        best_candidate_id, best_confidence = _get_best_candidate(candidates)

        # Если уверенности достаточно И задано минимум вопросов — предлагаем ответ
        if best_confidence >= confidence_threshold and question_count >= min_questions:
            break

        # Иначе ищем следующий вопрос
        best_question = _find_best_question(candidates, all_questions, asked_questions, hero_features)

        if not best_question:
            print("Не осталось подходящих вопросов.")
            break

        user_answer = _ask_user(best_question.question)
        game_step_request.create_game_step(game_id, best_question.id, user_answer)
        asked_questions.add(best_question.id)
        question_count += 1

        # ПЛАВНОЕ обновление весов (не отсечение!)
        candidates = _update_weights(candidates, best_question.id, user_answer, hero_features)

        # Показываем топ-3 для отладки
        top3 = sorted(candidates.items(), key=lambda x: x[1], reverse=True)[:3]
        top3_names = [f"{hero_map[hid].name} ({w:.2f})" for hid, w in top3]
        print(f"Вопрос {question_count}: Топ-3: {', '.join(top3_names)}")

    # 5. Финал
    best_candidate_id, best_confidence = _get_best_candidate(candidates)
    guessed_hero = hero_map[best_candidate_id]

    print(f"\nЯ думаю, это {guessed_hero.name}! (уверенность: {best_confidence:.1%})")
    is_correct = _ask_user(f"Это {guessed_hero.name}? (д/н)")

    if is_correct:
        game_request.finish_game(game_id, is_win=True, result_hero_id=guessed_hero.id)
        return True
    else:
        new_hero_name = input("Кто это был? ").strip()
        new_universe_name = input("Из какой вселенной? ").strip()
        game_request.finish_game(
            game_id, is_win=False,
            new_hero_name=new_hero_name,
            new_universe_name=new_universe_name,
            media_type=MediaType.GAME
        )
        return False


def _update_weights(candidates, question_id, user_answer, hero_features):
    """
    Плавное обновление весов кандидатов.
    Не исключает героев, а понижает/повышает их вес.
    """
    new_candidates = {}

    for hero_id, weight in candidates.items():
        hero_ans = hero_features.get(hero_id, {}).get(question_id)

        if hero_ans is None:
            # Нет ответа у героя — вес не меняем (нейтрально)
            new_candidates[hero_id] = weight
        elif hero_ans == user_answer:
            # Ответ совпал — увеличиваем вес
            new_candidates[hero_id] = weight * 2.0
        else:
            # Ответ не совпал — уменьшаем вес (но не до нуля!)
            new_candidates[hero_id] = weight * 0.1

    # Нормализуем веса (чтобы сумма = 1.0)
    total = sum(new_candidates.values())
    if total > 0:
        new_candidates = {hid: w / total for hid, w in new_candidates.items()}

    return new_candidates


def _get_best_candidate(candidates):
    """Возвращает (hero_id, confidence) лучшего кандидата."""
    if not candidates:
        return None, 0.0

    best_id = max(candidates, key=candidates.get)
    return best_id, candidates[best_id]


def _find_best_question(candidates, all_questions, asked_questions, hero_features):
    """
    Ищет вопрос, который лучше всего разделит кандидатов с учётом их весов.
    """
    best_question = None
    best_score = -1

    for q in all_questions:
        if q.id in asked_questions:
            continue

        # Считаем взвешенные "да" и "нет"
        yes_weight = 0.0
        no_weight = 0.0
        unknown_weight = 0.0

        for hero_id, weight in candidates.items():
            ans = hero_features.get(hero_id, {}).get(q.id)
            if ans is True:
                yes_weight += weight
            elif ans is False:
                no_weight += weight
            else:
                unknown_weight += weight

        # Пропускаем вопросы, которые не делят кандидатов
        if yes_weight == 0 or no_weight == 0:
            continue

        # Считаем энтропию с учётом весов
        total_known = yes_weight + no_weight
        if total_known == 0:
            continue

        p_yes = yes_weight / total_known
        p_no = no_weight / total_known

        # Энтропия Шеннона
        entropy = 0
        if p_yes > 0:
            entropy -= p_yes * math.log2(p_yes)
        if p_no > 0:
            entropy -= p_no * math.log2(p_no)

        # Штраф за большое количество "не знаю"
        total_weight = sum(candidates.values())
        unknown_ratio = unknown_weight / total_weight if total_weight > 0 else 0
        score = entropy * (1 - unknown_ratio * 0.5)

        if score > best_score:
            best_score = score
            best_question = q

    return best_question


def _ask_user(question_text):
    """Задаёт вопрос пользователю."""
    while True:
        ans = input(f"{question_text} (д/н): ").lower().strip()
        if ans in ['д', 'да', 'y', 'yes']:
            return True
        elif ans in ['н', 'нет', 'n', 'no']:
            return False
        else:
            print("Пожалуйста, ответьте 'д' или 'н'.")