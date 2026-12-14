from db_akinator.crud import player_request
from db_akinator.crud import hero_request
from app import play_akinator


def main():
    # player = player_request.create_player("Алина", login="Alina2", password="Alina")
    player = player_request.get_player_by_login("Alina2")


if __name__ == "__main__":
    main()
