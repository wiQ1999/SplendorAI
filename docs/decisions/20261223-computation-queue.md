# One queue for all computation, with fixed search budgets

ID: 20261223-computation-queue · Status: przyjęte

Prepares the app for [public hosting](20261223-public-hosting.md). The rest of the architecture stays: the server computes everything and sends only what the person at the screen may see.

## Decision

1. Bots and hints search a fixed number of iterations instead of a fixed time.
2. One search builds one tree on one thread. More processors serve more games at once.
3. Bot moves, hints and photo readings wait in one queue. A full queue never rejects anyone.
4. A task leaves the queue as soon as nobody needs its result.
5. Budgets and the number of workers are set in a configuration file.

## Why

With a time limit, the strength of a bot depends on the processor and on how many people play at the same moment. With a fixed budget only the waiting time changes, and results can be repeated.

Until now every thread built its own tree, and the results were added up. Games for two show that depth matters more than the number of trees:

| Compared | Wins of the first | Games |
|---|---|---|
| 4 trees × 400 iterations with 1 tree × 1600 (same work) | 37.1% ± 5.0 | 278 |
| 12 trees × 200 with 4 trees × 600 (same work) | 45.7% ± 6.6 | 184 |
| 4 trees × 800 with 1 tree × 800 (four times the work) | 54.3% ± 6.9 | 176 |

These budgets are smaller than those in the app, so the differences there may not be the same. Measured with a temporary program at commit `c5b2468`.

## Configuration

`splendor.toml` in the main folder, ignored by git, so each device keeps its own. `splendor.example.toml` in the repository lists every setting with its default value. Missing settings, or a missing file, mean the defaults. A wrong value stops the start with a message that names it. Changes take effect after a restart.

```toml
[queue]
workers = "auto"          # processors minus one, at least one; or a number
abandoned_after = 15      # seconds without a sign of life from the browser

[iterations]
mcts = 20000
alphazero_quick = 4000
alphazero = 16000
alphazero_deep = 64000
hints = 16000
```

The server logs how long each task waited and how long it was computed, so the budgets can be fitted to the device.

| Iterations | Ryzen 5 4600H, measured | Raspberry Pi 5, estimated |
|---|---|---|
| 4,000 | 0.1 s | 0.2–0.4 s |
| 16,000 | 0.3–0.45 s | 0.7–1.5 s |
| 64,000 | 1.5–2.0 s | 3–6 s |

MCTS needs 0.25–0.35 s for 20,000 iterations on the Ryzen, about as long as AlphaZero for 16,000.

## Queue

- Tasks start in the order in which they came. Each takes one worker, so the networks for photos also use one thread. One pass of the detector then takes 0.8 s instead of 0.3 s on the Ryzen; a photo with a game in it needs two.
- A game has at most one task at a time, and a browser reads one photo at a time. This keeps the queue short without rejecting anyone.
- The browser gets a ticket and asks about it. The server answers at once when the result is ready, and after a second otherwise. The app shows the place in the queue. Short questions also avoid the time limits of proxies for long requests.
- Waiting blocks nothing else. While a hint is waiting or being computed, the person can still move, undo or correct the position. The search works on a copy of the game; before, it held the lock of the game, so a move had to wait for the hint.

## No ghost tasks

| Situation | What happens to the task |
|---|---|
| The person moves, undoes, corrects or reveals a card before the hint is ready | Cancelled, because it concerns an old position |
| The person closes the hint, leaves the game or starts another one | Cancelled by the browser |
| The tab is closed, the phone sleeps or the connection is lost | Cancelled after `abandoned_after` seconds without a question about the ticket |
| The person returns to a game in which a bot was to move | The browser asks again and the task joins the end of the queue |
| The same task is requested twice, by a double click or a second device | Both share one task; it is cancelled when neither needs it |
| The game is removed from memory | Its task is cancelled |
| The person leaves the photo screen | The waiting reading is cancelled and the photo is deleted |

- A cancelled task that waits is removed at once and those behind it move up.
- A cancelled search that is running checks a stop signal every few iterations and frees its worker. A running photo reading may finish, but its result is dropped.
- Before a result is used, the version of the position is checked once more, so a late result never changes a game.

In a trial, 20 simulated people played for 25 seconds with 11 workers and left one move in ten unfinished. The longest move took 5.2 s, and no task was left behind.

## Repeatability

- Each game keeps its seed. The seed of a search comes from the seed of the game, the version of the position and the kind of task. A search that was cancelled and requested again therefore gives the same answer.
- The same seed gave identical results in builds with and without AVX2. Windows and Linux on ARM still have to be compared, because their mathematical functions may round differently.

## Consequences

- An overloaded server makes people wait longer, but does not weaken the bots.
- On a fast computer with the default budgets, the bots are weaker than with the former time limits. Higher budgets in the configuration bring the strength back.
- Tournaments are not affected; they already count iterations.

## Rejected

- **Rejecting requests when the server is busy.** People should wait for their turn instead.
- **Several threads for one move.** They add little strength and take processors from other games.
- **A time limit on top of the budget.** Results would again depend on the load.
- **Searching in the browser.** It would take the load off the server, but a bot would have to reveal its hidden cards to the browser.
