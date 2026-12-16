import os
from flask import Flask, render_template, request, redirect, url_for, session, jsonify
from db.crud import player_request, game_step_request
from make_hash_player_password import verify_password
from gender import Gender
from mediatype import MediaType

from db.crud import game_request, hero_request, question_request, hero_question_request
from algoritm import _find_best_question, _update_weights, _get_best_candidate

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

app = Flask(__name__, template_folder=os.path.join(BASE_DIR, 'templates'))
app.secret_key = "your_secret_key_change_me"


@app.route('/')
def index():
    return redirect(url_for('login'))


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        login_str = request.form['login']
        password = request.form['password']
        player = player_request.get_player_by_login(login_str)
        if player and verify_password(password, player.password_hash):
            session['player_id'] = str(player.id)
            return redirect(url_for('game'))
        return render_template('login.html', error="Неверный логин или пароль"), 401
    return render_template('login.html')


def _get_gender(gender_str):
    if gender_str:
        try:
            return Gender[gender_str]
        except KeyError:
            return None
    return None


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form['name']
        login = request.form['login']
        password = request.form['password']
        gender_str = request.form.get('gender')
        gender = _get_gender(gender_str)

        player_id = player_request.create_player(
            name=name,
            login=login,
            password=password,
            gender=gender
        )
        if player_id:
            return redirect(url_for('login'))
        return render_template('register.html', error="Логин уже занят"), 400

    return render_template('register.html')


@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))


@app.route('/game')
def game():
    if 'player_id' not in session:
        return redirect(url_for('login'))
    return render_template('game.html')


games_state = {}  # game_id -> состояние


@app.route('/api/start_game', methods=['POST'])
def api_start_game():
    if 'player_id' not in session:
        return jsonify({'error': 'Не авторизован'}), 401

    player_id = session['player_id']

    # Загружаем героев и вопросы
    all_heroes = hero_request.get_all_heroes()
    all_questions = question_request.get_all_questions()

    if not all_heroes or not all_questions:
        return jsonify({'error': 'База знаний пуста'}), 500

    # Загружаем ВСЕ связи герой-вопрос ОДНИМ запросом
    all_hqs = hero_question_request.get_all_hero_question()
    if all_hqs is None:
        return jsonify({'error': 'Ошибка загрузки связей'}), 500

    # Строим словарь hero_id -> {question_id: answer}
    hero_features = {}
    for hq in all_hqs:
        if hq.hero_id not in hero_features:
            hero_features[hq.hero_id] = {}
        hero_features[hq.hero_id][hq.question_id] = hq.answer

    # Создаём игру в БД
    game_id = game_request.start_game(player_id)
    if not game_id:
        return jsonify({'error': 'Не удалось создать игру'}), 500

    # Инициализируем состояние
    candidates = {hero.id: 1.0 for hero in all_heroes}
    hero_map = {hero.id: hero for hero in all_heroes}

    games_state[str(game_id)] = {
        'candidates': candidates,
        'hero_map': hero_map,
        'hero_features': hero_features,
        'all_questions': all_questions,
        'asked': set(),
        'answers': {},
        'question_count': 0,
        'attempt': 0
    }

    # Первый вопрос
    first_question = _find_best_question(candidates, all_questions, set(), hero_features)
    if not first_question:
        return jsonify({'error': 'Нет вопросов в базе'}), 500

    return jsonify({
        'game_id': str(game_id),
        'question': first_question.question,
        'question_id': first_question.id,
        'candidates_left': len(candidates),
    })


@app.route('/api/answer', methods=['POST'])
def api_answer():
    if 'player_id' not in session:
        return jsonify({'error': 'Не авторизован'}), 401

    data = request.get_json()
    game_id = data.get('game_id')
    question_id = data.get('question_id')
    answer = data.get('answer')

    if not all([game_id, question_id, answer is not None]):
        return jsonify({'error': 'Неполные данные'}), 400

    state = games_state.get(str(game_id))
    if not state:
        return jsonify({'error': 'Игра не найдена'}), 404

    # Сохраняем шаг в БД
    game_step_request.create_game_step(game_id, question_id, answer)

    # Обновляем веса
    state['candidates'] = _update_weights(
        state['candidates'], question_id, answer, state['hero_features']
    )
    state['asked'].add(question_id)
    state['question_count'] += 1

    # Проверяем уверенность
    best_id, confidence = _get_best_candidate(state['candidates'])
    if confidence >= 0.7 and state['question_count'] >= 5:
        hero = state['hero_map'][best_id]
        return jsonify({
            'type': 'guess',
            'hero_name': hero.name,
            'confidence': round(confidence * 100, 1),
            'game_id': game_id,
            'hero_id': hero.id,
        })

    # Следующий вопрос
    next_question = _find_best_question(
        state['candidates'], state['all_questions'],
        state['asked'], state['hero_features']
    )
    if not next_question:
        hero = state['hero_map'][best_id]
        return jsonify({
            'type': 'guess',
            'hero_name': hero.name,
            'confidence': round(confidence * 100, 1),
            'game_id': game_id,
            'hero_id': hero.id,
        })

    return jsonify({
        'type': 'question',
        'question': next_question.question,
        'question_id': next_question.id,
        'candidates_left': len([c for c, w in state['candidates'].items() if w > 0.01]),
        'question_number': state['question_count'] + 1,
    })


@app.route('/api/confirm_guess', methods=['POST'])
def api_confirm_guess():
    if 'player_id' not in session:
        return jsonify({'error': 'Не авторизован'}), 401

    data = request.get_json()
    game_id = data.get('game_id')
    is_correct = data.get('is_correct')
    hero_id = data.get('hero_id')

    state = games_state.get(str(game_id))
    if not state:
        return jsonify({'error': 'Игра не найдена'}), 404

    if is_correct:
        game_request.finish_game(
            game_id=game_id,
            is_win=True,
            result_hero_id=hero_id,
        )
        games_state.pop(str(game_id), None)
        return jsonify({'result': 'win', 'message': 'Я угадал! 🎉'})

    # Не угадал — увеличиваем счётчик попыток
    state['attempt'] += 1
    state['candidates'][hero_id] = 0.0

    total = sum(state['candidates'].values())
    if total > 0:
        state['candidates'] = {
            hid: w / total for hid, w in state['candidates'].items()
        }

    if state['attempt'] < 3:
        next_question = _find_best_question(
            state['candidates'], state['all_questions'],
            state['asked'], state['hero_features']
        )
        if next_question:
            return jsonify({
                'type': 'question',
                'question': next_question.question,
                'question_id': next_question.id,
                'attempt': state['attempt'] + 1,
                'message': f'Не угадал. Попытка {state["attempt"] + 1}/3. Продолжаю...',
            })

    return jsonify({
        'type': 'learn',
        'message': 'Я сдаюсь! Кто это был?',
        'game_id': game_id,
    })


@app.route('/api/learn_hero', methods=['POST'])
def api_learn_hero():
    if 'player_id' not in session:
        return jsonify({'error': 'Не авторизован'}), 401

    data = request.get_json()
    game_id = data.get('game_id')
    hero_name = data.get('hero_name')
    universe_name = data.get('universe_name')
    media_type_str = data.get('media_type')

    state = games_state.get(str(game_id))
    if not state:
        return jsonify({'error': 'Игра не найдена'}), 404

    media_map = {
        'cartoon': MediaType.CARTOON,
        'game': MediaType.GAME,
    }
    game_request.finish_game(game_id=game_id, is_win=False)

    media_type = media_map.get(media_type_str, MediaType.GAME)
    success = game_request.learn_new_hero(
        game_id=game_id,
        new_hero_name=hero_name,
        new_universe_name=universe_name,
        media_type=media_type,
    )

    if not success:
        return jsonify({'error': 'Не удалось сохранить'}), 500

    games_state.pop(str(game_id), None)
    return jsonify({
        'result': 'learned',
        'message': f'Спасибо! {hero_name} добавлен в базу. В следующий раз я его угадаю!',
    })


@app.route('/history')
def history():
    if 'player_id' not in session:
        return redirect(url_for('login'))

    player_id = session['player_id']
    player = player_request.get_player_by_id(player_id)
    if not player:
        return redirect(url_for('login'))

    # 1 запрос — все игры игрока (уже отсортированы по убыванию ID в get_games_by_player)
    games = game_request.get_games_by_player(player_id)

    # Собираем ID героев из выигранных игр (без запросов к БД)
    hero_ids = {
        game.result_hero_id
        for game in games
        if game.is_win and game.result_hero_id is not None
    }

    # все нужные герои сразу
    heroes_map = hero_request.get_heroes_by_ids(hero_ids) if hero_ids else {}

    # формируем данные для шаблона
    history_data = []
    for game in games:
        hero_name = None
        if game.is_win and game.result_hero_id:
            hero = heroes_map.get(game.result_hero_id)  # из словаря, без запроса
            if hero:
                hero_name = hero.name

        history_data.append({
            'id': game.id,
            'is_win': game.is_win,
            'is_finish': game.is_finish,
            'steps_count': game_request.count_steps_by_game_id(game.id),
            'hero_name': hero_name,
        })

    return render_template('history.html', games=history_data)
