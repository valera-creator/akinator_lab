from db_akinator.crud.universe_request import create_universe


def make_universe_fill():
    universes_to_create = [
        "Ведьмак",
        "GTA San Andreas",
        "Скуби-Ду"
    ]

    for elem in universes_to_create:
        res = create_universe(elem)
        if res is not None:
            print(f"Добавлена вселенная: {elem}")
        else:
            print(f"Вселенная {elem} не была добавлена")
