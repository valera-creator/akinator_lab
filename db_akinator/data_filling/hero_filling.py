from db_akinator.crud.hero_request import create_hero
from db_akinator.crud.universe_request import get_all_universes
from mediatype import MediaType


def make_hero_fill():
    universes = get_all_universes()
    witcher = next((u for u in universes if u.name == "Ведьмак"), None)
    gta = next((u for u in universes if u.name == "GTA San Andreas"), None)
    scooby = next((u for u in universes if u.name == "Скуби-Ду"), None)

    if not witcher or not gta or not scooby:
        print("Ошибка создания героев: сначала создайте вселенные")
        return
    else:
        # список героев: (имя, media_type, id_вселенной)
        heroes_data = [
            # вселенная «Ведьмак»
            ("Геральт", MediaType.GAME, witcher.id),
            ("Йеннифэр", MediaType.GAME, witcher.id),
            ("Цири", MediaType.GAME, witcher.id),
            ("Трисс Меригольд", MediaType.GAME, witcher.id),
            ("Лютик", MediaType.GAME, witcher.id),
            ("Весемир", MediaType.GAME, witcher.id),
            ("Эмгыр вар Эмрейс", MediaType.GAME, witcher.id),
            ("Дикая Охота", MediaType.GAME, witcher.id),

            # вселенная GTA San Andreas
            ("Си-Джей", MediaType.GAME, gta.id),
            ("Биг Смоук", MediaType.GAME, gta.id),
            ("Свит", MediaType.GAME, gta.id),
            ("Райдер", MediaType.GAME, gta.id),
            ("Тенпенни", MediaType.GAME, gta.id),
            ("Вузи", MediaType.GAME, gta.id),
            ("Правда", MediaType.GAME, gta.id),

            # вселенная Скуби-Ду
            ("Скуби-Ду", MediaType.CARTOON, scooby.id),
            ("Шэгги", MediaType.CARTOON, scooby.id),
            ("Велма", MediaType.CARTOON, scooby.id),
            ("Дафна", MediaType.CARTOON, scooby.id),
            ("Фред", MediaType.CARTOON, scooby.id),
        ]

    # создаем героев
    for name, media_type, universe_id in heroes_data:
        hero_id = create_hero(name, media_type, universe_id)
        if hero_id:
            print(f"Добавлен герой: {name}")
        else:
            print(f"Герой {name} не был добавлен")
