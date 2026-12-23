import random
from threading import Timer

import pytest
from splendor_engine import CARDS, MOVES, NOBLES, Bot, Game, Stop, effects, plan


def test_constants() -> None:
    assert (len(CARDS), len(NOBLES), len(MOVES)) == (90, 10, 72)
    assert CARDS[0].cost == [0, 3, 0, 0, 0]


@pytest.mark.parametrize("players", [2, 3, 4])
def test_random_game_finishes(players: int) -> None:
    rng = random.Random(1)
    game = Game(players, seed=1)
    while not game.is_over:
        game.play(rng.choice(game.legal_moves()))
    rewards = game.rewards()
    assert rewards is not None
    assert abs(sum(rewards) - 1) < 1e-6


def test_same_seed_repeats_the_game() -> None:
    first, second = Game(2, seed=5), Game(2, seed=5)
    for game in (first, second):
        game.play("reserve 1/deck")
    assert first.table == second.table
    assert first.players[0].reserved[0].card == second.players[0].reserved[0].card


def test_invalid_input_raises_value_error() -> None:
    with pytest.raises(ValueError, match="invalid number of players"):
        Game(5, seed=0)
    game = Game(2, seed=0)
    with pytest.raises(ValueError, match="not legal"):
        game.play("take D")
    with pytest.raises(ValueError, match="does not describe"):
        game.play("steal everything")


def physical_game(table: list[list[int | None]]) -> Game:
    covered = list[tuple[int, int, int]]()
    reserved = list[tuple[int, int | None, bool]]()
    newcomer = ([0] * 6, list[int](), covered, reserved, list[int]())
    return Game.from_position([newcomer, newcomer], table, [0, 1, 2], 0, 0, seed=0)


def test_impossible_position_names_the_problem() -> None:
    with pytest.raises(ValueError, match="repeated_card"):
        physical_game([[0, 0, 2, 3], [40, 41, 42, 43], [70, 71, 72, 73]])


def test_effects_describe_a_move() -> None:
    game = physical_game([[0, 1, 2, 3], [40, 41, 42, 43], [70, 71, 72, 73]])
    game.record("take SS")
    game.record("take DER")
    (effect,) = effects(game, "take DSR")
    assert (effect.kind, effect.card) == ("unlocks", 0)
    with pytest.raises(ValueError, match="not legal"):
        effects(game, "pass")


def test_physical_game_is_recorded_with_revealed_cards() -> None:
    game = physical_game([[0, 1, 2, 3], [40, 41, 42, 43], [70, 71, 72, 73]])

    game.record("reserve 1/0")
    assert game.phase == "reveal"
    assert 4 in game.possible_reveals()
    game.reveal(4)
    assert game.table[0] == [4, 1, 2, 3]

    game.record("reserve 2/deck")
    game.reveal(None)
    assert game.players[1].reserved[0].card is None
    game.identify_reserved(1, 0, 44)
    assert game.players[1].reserved[0].card == 44


def test_view_hides_blind_reservation() -> None:
    game = Game(2, seed=0)
    game.play("reserve 3/deck")
    view = game.view(1)
    assert game.players[0].reserved[0].card is not None
    assert view.players[0].reserved[0].card is None
    view.determinize()
    assert view.players[0].reserved[0].card is not None


def test_copy_is_independent() -> None:
    game = Game(2, seed=0)
    copy = game.copy()
    copy.play("take DSE")
    assert game.bank == [4, 4, 4, 4, 4, 5]


@pytest.mark.parametrize(
    "bot", [Bot.random(0), Bot.greedy(0), Bot.evolved(0), Bot.mcts(50, 0)]
)
def test_bot_ranks_every_legal_move(bot: Bot) -> None:
    game = Game(3, seed=0)
    ranked = bot.rank(game)
    assert sorted(entry.move for entry in ranked) == sorted(game.legal_moves())


def test_only_mcts_estimates_win_chance() -> None:
    game = Game(2, seed=0)
    assert Bot.greedy(0).rank(game)[0].win_chance is None
    chance = Bot.mcts(50, 0).rank(game)[0].win_chance
    assert chance is not None and 0 <= chance <= 1


def test_search_can_be_stopped_from_another_thread() -> None:
    stop = Stop()
    game = Game(2, seed=0)
    Timer(0.05, stop.request).start()
    ranked = Bot.mcts(2**32 - 1, 0, stop).rank(game)
    assert stop.is_requested
    assert len(ranked) == len(game.legal_moves())


def test_plan_judges_cards_for_any_player() -> None:
    game = Game(2, 1)
    mine = plan(game, 0)
    assert mine.step == "collect" and mine.move in game.legal_moves()
    assert len(mine.cards) == 12 and len(mine.wanted) == 2
    assert plan(game, 1).step is None
    with pytest.raises(ValueError):
        plan(game, 2)
