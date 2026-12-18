from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from splendor_engine import CARDS, NOBLES

from splendor_server.schemas import (
    BotTurn,
    CardInfo,
    Catalog,
    GameState,
    HumanMove,
    NewGame,
    NobleInfo,
)
from splendor_server.session import GameSession, StaleVersionError, WrongTurnError

MAX_GAMES = 100
WEB_DIR = Path(__file__).parents[4] / "web" / "dist"


def create_app(web_dir: Path = WEB_DIR) -> FastAPI:
    app = FastAPI(title="Splendor AI")
    sessions: OrderedDict[str, GameSession] = OrderedDict()

    def find(game_id: str) -> GameSession:
        if game_id not in sessions:
            raise HTTPException(404, "game not found")
        sessions.move_to_end(game_id)
        return sessions[game_id]

    def respond(status: int, detail: str) -> JSONResponse:
        return JSONResponse({"detail": detail}, status)

    def on_stale_version(_: Request, __: Exception) -> JSONResponse:
        return respond(409, "the position has changed")

    def on_wrong_turn(_: Request, __: Exception) -> JSONResponse:
        return respond(409, "it is not this player's turn")

    def on_invalid_move(_: Request, error: Exception) -> JSONResponse:
        return respond(422, str(error))

    app.add_exception_handler(StaleVersionError, on_stale_version)
    app.add_exception_handler(WrongTurnError, on_wrong_turn)
    app.add_exception_handler(ValueError, on_invalid_move)

    def get_catalog() -> Catalog:
        cards = [
            CardInfo(tier=c.tier, bonus=c.bonus, points=c.points, cost=c.cost)
            for c in CARDS
        ]
        nobles = [NobleInfo(points=n.points, requirement=n.requirement) for n in NOBLES]
        return Catalog(cards=cards, nobles=nobles)

    def create_game(new_game: NewGame) -> GameState:
        session = GameSession(new_game.seats)
        sessions[session.id] = session
        if len(sessions) > MAX_GAMES:
            sessions.popitem(last=False)
        return session.state()

    def get_game(game_id: str) -> GameState:
        return find(game_id).state()

    def play_human(game_id: str, request: HumanMove) -> GameState:
        return find(game_id).play_human(request.move, request.version)

    def play_bot(game_id: str, request: BotTurn) -> GameState:
        return find(game_id).play_bot(request.version)

    app.get("/api/catalog")(get_catalog)
    app.post("/api/games", status_code=201)(create_game)
    app.get("/api/games/{game_id}")(get_game)
    app.post("/api/games/{game_id}/moves")(play_human)
    app.post("/api/games/{game_id}/bot-moves")(play_bot)

    if web_dir.is_dir():
        app.mount("/", StaticFiles(directory=web_dir, html=True))
    return app
