from db_akinator.crud import player_request
from db_akinator.crud import hero_request
from db_akinator.crud import game_request
from app import play_akinator
from gender import Gender


def main():
    player_request.create_player(name="Алина", gender=Gender.FEMALE, login="Alina2", password="Alina")
    player = player_request.get_player_by_login("Alina2")
    print(player)
    play_akinator(player.id)
    print(game_request.get_all_games())
    player_request.delete_player(player.id)
    print(game_request.get_all_games())


if __name__ == "__main__":
    main()
