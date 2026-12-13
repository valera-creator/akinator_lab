from question_filling import make_question_fill
from universe_filling import make_universe_fill
from hero_filling import make_hero_fill
from hero_question_filling import make_hero_question_fill


def make_tables_fill():
    """функция заполняет таблицы вопросов, вселенных,
    игровых персонажей и таблицу с ответами и вопросами игровых персонажей"""
    make_question_fill()
    make_universe_fill()
    make_hero_fill()
    make_hero_question_fill()
