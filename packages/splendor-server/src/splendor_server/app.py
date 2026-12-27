from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi import Request as HttpRequest
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from splendor_engine import CARDS, NOBLES

from splendor_server.bots import available_kinds
from splendor_server.photos import LARGEST_PHOTO, join_photos, photo_reader, read_photo
from splendor_server.physical import PhysicalGame
from splendor_server.schemas import (
    CardInfo,
    Catalog,
    GameState,
    MapRequest,
    MoveRequest,
    NewGame,
    NewTable,
    NobleInfo,
    PositionRequest,
    Request,
    RevealRequest,
    TableMap,
    Ticket,
)
from splendor_server.session import (
    GameSession,
    Services,
    StaleVersionError,
    WrongTurnError,
)
from splendor_server.settings import Settings
from splendor_server.tasks import TaskGoneError, TaskQueue
from splendor_server.virtual import VirtualGame
from splendor_server.visitors import GameLimit, TooManyGamesError, visitor_of

MAX_GAMES = 100
WEB_DIR = Path(__file__).parents[4] / "web" / "dist"


def create_app(web_dir: Path = WEB_DIR, settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    app = FastAPI(title="Splendor AI")
    tasks = TaskQueue(settings.queue.worker_count, settings.queue.abandoned_after)
    services = Services(tasks, settings.iterations)
    limit = GameLimit(settings.limits.new_games, settings.limits.minutes * 60)
    sessions: OrderedDict[str, GameSession] = OrderedDict()

    def find(game_id: str) -> GameSession:
        if game_id not in sessions:
            raise HTTPException(404, "game not found")
        sessions.move_to_end(game_id)
        return sessions[game_id]

    def find_virtual(game_id: str) -> VirtualGame:
        session = find(game_id)
        if not isinstance(session, VirtualGame):
            raise WrongTurnError
        return session

    def find_physical(game_id: str) -> PhysicalGame:
        session = find(game_id)
        if not isinstance(session, PhysicalGame):
            raise WrongTurnError
        return session

    def add(session: GameSession) -> GameState:
        sessions[session.id] = session
        if len(sessions) > MAX_GAMES:
            _, forgotten = sessions.popitem(last=False)
            forgotten.cancel_tasks()
        return session.state()

    def respond(status: int, detail: str) -> JSONResponse:
        return JSONResponse({"detail": detail}, status)

    def on_stale_version(_: HttpRequest, __: Exception) -> JSONResponse:
        return respond(409, "the position has changed")

    def on_wrong_turn(_: HttpRequest, __: Exception) -> JSONResponse:
        return respond(409, "it is not this player's turn")

    def on_task_gone(_: HttpRequest, __: Exception) -> JSONResponse:
        return respond(410, "the task was cancelled")

    def on_too_many_games(_: HttpRequest, error: Exception) -> JSONResponse:
        assert isinstance(error, TooManyGamesError)
        response = respond(429, str(error))
        response.headers["Retry-After"] = str(error.seconds)
        return response

    def on_invalid_move(_: HttpRequest, error: Exception) -> JSONResponse:
        return respond(422, str(error))

    app.add_exception_handler(StaleVersionError, on_stale_version)
    app.add_exception_handler(WrongTurnError, on_wrong_turn)
    app.add_exception_handler(TaskGoneError, on_task_gone)
    app.add_exception_handler(TooManyGamesError, on_too_many_games)
    app.add_exception_handler(ValueError, on_invalid_move)

    def get_catalog() -> Catalog:
        cards = [
            CardInfo(tier=c.tier, bonus=c.bonus, points=c.points, cost=c.cost)
            for c in CARDS
        ]
        nobles = [NobleInfo(points=n.points, requirement=n.requirement) for n in NOBLES]
        return Catalog(
            cards=cards,
            nobles=nobles,
            bots=available_kinds(),
            reads_photos=photo_reader() is not None,
        )

    async def read(request: HttpRequest) -> Ticket:
        """Takes the file itself as the body of the request."""
        reader = photo_reader()
        if reader is None:
            raise HTTPException(404, "the networks that read photos are missing")
        data = bytearray()
        async for part in request.stream():
            data += part
            if len(data) > LARGEST_PHOTO:
                raise HTTPException(413, "photo_size")
        photo = bytes(data)
        ticket = tasks.submit(lambda _: read_photo(reader, photo), name="photo")
        return await tasks.follow(ticket)

    def map_table(request: MapRequest) -> TableMap:
        return join_photos(request.photos, request.players)

    def create_game(new_game: NewGame, request: HttpRequest) -> GameState:
        with limit.new_game(visitor_of(request, settings.limits.tunnel)):
            return add(VirtualGame(new_game.seats, services))

    def create_table(new_table: NewTable, request: HttpRequest) -> GameState:
        with limit.new_game(visitor_of(request, settings.limits.tunnel)):
            return add(PhysicalGame(new_table, services))

    def get_game(game_id: str) -> GameState:
        return find(game_id).state()

    def play(game_id: str, request: MoveRequest) -> GameState:
        session = find(game_id)
        if isinstance(session, PhysicalGame):
            return session.play(request.move, request.card, request.version)
        return find_virtual(game_id).play_human(request.move, request.version)

    async def play_bot(game_id: str, request: Request) -> Ticket:
        game = find_virtual(game_id)
        ticket = await run_in_threadpool(game.request_bot_move, request.version)
        return await tasks.follow(ticket)

    async def get_hints(game_id: str, request: Request) -> Ticket:
        ticket = await run_in_threadpool(find(game_id).request_hints, request.version)
        return await tasks.follow(ticket)

    async def follow(ticket: str) -> Ticket:
        return await tasks.follow(ticket)

    def release(ticket: str) -> None:
        tasks.release(ticket)

    def reveal(game_id: str, request: RevealRequest) -> GameState:
        return find_physical(game_id).reveal(request.card, request.version)

    def undo(game_id: str, request: Request) -> GameState:
        return find_physical(game_id).undo(request.version)

    def correct(game_id: str, request: PositionRequest) -> GameState:
        return find_physical(game_id).correct(request.position, request.version)

    app.get("/api/catalog")(get_catalog)
    app.post("/api/photos")(read)
    app.post("/api/photos/map")(map_table)
    app.post("/api/games", status_code=201)(create_game)
    app.get("/api/games/{game_id}")(get_game)
    app.post("/api/games/{game_id}/moves")(play)
    app.post("/api/games/{game_id}/bot-moves")(play_bot)
    app.post("/api/games/{game_id}/hints")(get_hints)
    app.get("/api/tasks/{ticket}")(follow)
    app.delete("/api/tasks/{ticket}", status_code=204)(release)
    app.post("/api/tables", status_code=201)(create_table)
    app.post("/api/games/{game_id}/reveal")(reveal)
    app.post("/api/games/{game_id}/undo")(undo)
    app.put("/api/games/{game_id}/position")(correct)

    if web_dir.is_dir():
        app.mount("/", StaticFiles(directory=web_dir, html=True))
    return app
