from db_akinator.crud import player_request
from db_akinator.crud import universe_request
from db_akinator.crud import question_request
from db_akinator.crud import hero_request
from mediatype import MediaType


def main():
    # res = player_request.create_player(name="Алина", login="Alina4", password="Alina")
    # res = universe_request.get_all_universes()
    # print(quation_request.get_all_questions())
    # res = quation_request.create_question("ты лох?")
    #

    # universe_request.create_universe("GTA")
    # hero_request.create_hero(name="df", media_type=MediaType.GAME, universe_id=1)
    print(hero_request.get_all_heroes())


if __name__ == "__main__":
    main()
