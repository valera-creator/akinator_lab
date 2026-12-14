from sqlalchemy import Column, Integer, String, ForeignKey, Boolean, UniqueConstraint, Enum
from sqlalchemy.orm import declarative_base, relationship
from sqlalchemy.dialects.postgresql import UUID
from uuid_extensions import uuid7
from mediatype import MediaType
from gender import Gender

# базовый класс
Base = declarative_base()


class Player(Base):
    __tablename__ = 'players'
    id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid7,
        nullable=False
    )
    name = Column(String(150), nullable=False)
    gender = Column(Enum(Gender), nullable=True)
    login = Column(String(150), nullable=False, unique=True)
    password_hash = Column(String(150), nullable=False)

    # связь с удалением всех игр без игрока
    games_relat = relationship("Game", back_populates="players_relat", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Player(id={self.id}, name='{self.name}', gender={self.gender}, login='{self.login}')>"


class Game(Base):
    __tablename__ = "games"
    id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid7,
        nullable=False
    )
    player_id = Column(
        UUID(as_uuid=True),
        ForeignKey('players.id',
                   ondelete="CASCADE"),  # удаление на уровне бд
        nullable=False
    )
    is_finish = Column(Boolean, nullable=False, default=False)
    is_win = Column(Boolean, nullable=False, default=False)
    result_hero_id = Column(Integer, ForeignKey('heroes.id'), nullable=True)

    # связь с игроком
    players_relat = relationship("Player", back_populates="games_relat")
    game_step_answer_relat = relationship("GameStepAnswer", back_populates="game_relat", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Game(id={self.id}, player_id={self.player_id}, is_finish={self.is_finish}, " \
               f"is_win={self.is_win}, result_hero_id={self.result_hero_id})>"


class GameStepAnswer(Base):
    __tablename__ = "game_steps_answer"
    id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid7,
        nullable=False
    )
    game_id = Column(
        UUID(as_uuid=True),
        ForeignKey('games.id', ondelete="CASCADE"),
        nullable=False
    )
    question_id = Column(Integer, ForeignKey('questions.id', ondelete="CASCADE"), nullable=False)
    answer = Column(Boolean, nullable=False)

    __table_args__ = (
        UniqueConstraint('game_id', 'question_id', name='uq_game_question'),
    )

    # связи ответа с игрой и с вопросами
    game_relat = relationship("Game", back_populates="game_step_answer_relat")
    question_relat = relationship("Question", back_populates="game_step_answer_relat")

    def __repr__(self):
        return f"<GameStepAnswer(id={self.id}, game_id={self.game_id}, " \
               f"question_id={self.question_id}, answer={self.answer})>"


class Question(Base):
    __tablename__ = "questions"
    id = Column(Integer, primary_key=True, nullable=False, autoincrement=True)
    question = Column(String(150), nullable=False, unique=True)

    # связь вопроса с ответами, не удаляем каскадно
    game_step_answer_relat = relationship("GameStepAnswer", back_populates="question_relat")

    # связь с таблицей HeroQuestion
    hero_question_relat = relationship("HeroQuestion", back_populates="question_relat")

    def __repr__(self):
        return f"<Question(id={self.id}, quation={self.question})>"


# вселенные
class Universe(Base):
    __tablename__ = 'universes'
    id = Column(Integer, primary_key=True, nullable=False, autoincrement=True)
    name = Column(String(100), unique=True, nullable=False)  # Ведьмак, GTA

    # связь с таблицей Hero
    heroes_relat = relationship("Hero", back_populates="universe_relat")

    def __repr__(self):
        return f"<Universe(id={self.id}, name='{self.name}')>"


class Hero(Base):
    __tablename__ = "heroes"
    id = Column(Integer, primary_key=True, nullable=False, autoincrement=True)
    name = Column(String(150), nullable=False)
    media_type = Column(Enum(MediaType), nullable=False)
    universe_id = Column(Integer, ForeignKey('universes.id'))

    # уникальные пары
    __table_args__ = (
        UniqueConstraint('name', 'universe_id', name='uq_hero_name_universe'),
    )

    # связь с таблицей HeroQuestion
    hero_question_relat = relationship("HeroQuestion", back_populates="hero_relat", cascade="all, delete-orphan")
    # связь с таблицей Universe
    universe_relat = relationship("Universe", back_populates="heroes_relat")

    def __repr__(self):
        return f"<Hero(id={self.id}, name={self.name}, media_type={self.media_type}, universe_id={self.universe_id})>"


# связь многие ко многим
class HeroQuestion(Base):
    __tablename__ = "hero_questions"
    hero_id = Column(Integer, ForeignKey('heroes.id', ondelete="CASCADE"), primary_key=True, nullable=False)
    question_id = Column(Integer, ForeignKey('questions.id', ondelete="CASCADE"), primary_key=True, nullable=False)
    answer = Column(Boolean, nullable=False)

    # связи
    hero_relat = relationship("Hero", back_populates="hero_question_relat")
    question_relat = relationship("Question", back_populates="hero_question_relat")

    def __repr__(self):
        return f"<HeroQuestion(hero_id={self.hero_id}, question_id={self.question_id}, answer={self.answer})>"
