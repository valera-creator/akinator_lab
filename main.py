from db_akinator.crud import player_request


def main():
    res = player_request.get_player_by_login("Alina")
    print(res)


if __name__ == "__main__":
    main()
