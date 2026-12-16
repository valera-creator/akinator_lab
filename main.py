from db.crud import player_request
from db.crud import hero_request
from db.crud import game_request
from algoritm import play_akinator
from db.crud import question_request
from gender import Gender
from app import app


def main():
    app.run(debug=True, port=5000)


if __name__ == "__main__":
    main()
