from db_akinator.crud import player_request
from db_akinator.crud import universe_request
from db_akinator.crud import question_request
from db_akinator.crud import hero_request
from db_akinator.crud import game_request
from db_akinator.crud import game_step_request
from db_akinator.crud import hero_question_request
from mediatype import MediaType
from app import play_akinator


def main():
    # player_id = player_request.create_player("Алина", login="Alina2", password="Alina")
    player = player_request.get_player_by_login("Alina2")
    print("\nЗагадайте персонажа (из Ведьмака, GTA или Скуби-Ду) и отвечайте на вопросы.")
    play_akinator(player.id)
    # print(game_request.get_all_games())


if __name__ == "__main__":
    main()
