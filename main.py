from db_akinator.crud import player_request
from db_akinator.crud import universe_request
from db_akinator.crud import question_request
from db_akinator.crud import hero_request
from db_akinator.crud import game_request
from mediatype import MediaType


def main():
    res = player_request.create_player(name=["Алина", "aline"], login="Alina2", password="Alina")
    print(player_request.get_all_players())

    #

    universe_request.create_universe("GTA")
    hero_request.create_hero(name="df", media_type=5, universe_id=1)
    print(hero_request.get_all_heroes())


if __name__ == "__main__":
    main()
