# Public hosting on a Raspberry Pi

ID: 20261223-public-hosting · Status: przyjęte

Settles the hosting left open in [the project vision](20261218-project-vision.md). The app has been public since 2026-12-27.

## Needs

- A demo for a portfolio: little traffic, usually a few games at once. Rare outages are acceptable.
- Everything the app does today: games with bots, real tables and photo reading. No online games between devices.
- As cheap as possible.

## Decided

| Area | Decision |
|---|---|
| Server | Raspberry Pi 5 with 8 GB of memory, shared with other small services |
| Architecture | Unchanged; computation goes through [one queue](20261223-computation-queue.md) |
| Running | One container per service, each with its own folder in `/srv`; see [the guide](../raspberry-pi.md) |
| Budgets | The defaults of `splendor.example.toml`, but 64,000 iterations for hints; the device is fast enough for them |
| Name | Splendor AI |
| Repository | Public. The rulebook of the publisher is removed from the files and from the git history |

## Access

- **Way in:** Cloudflare Tunnel. The device connects to Cloudflare by itself, so no port of the home network is opened.
- **Address:** <https://splendor.solidcodews.net>, a subdomain of one own domain, which serves other projects too. One level only, because the free certificate does not cover deeper ones.
- **Who may enter:** everybody, without signing in. One visitor may create a limited number of games; see [the architecture](../architecture.md#limit-of-new-games).

## Measured on the device

Raspberry Pi 5 with a fan in the case and a microSD card, default budgets, 2026-12-23. `deploy/check.py` ran on a laptop in the same network.

| What | Usually | At most |
|---|---|---|
| `mcts` | 0.7 s | 0.8 s |
| `alphazero_quick` | 0.3 s | 0.3 s |
| `alphazero` | 1.0 s | 1.1 s |
| `alphazero_deep` | 4.4 s | 4.5 s |
| Hints, one measurement | 0.9 s | |
| 4 games at once with `alphazero` | 1.0 s | 1.9 s |
| 4 games at once with `alphazero_deep` | 4.4 s | 8.0 s |

A minute of full load kept the processor at 78 °C without slowing it down, with the fan near its full speed. The app used about 0.5 GB of memory. A 12-megapixel image without any game components took 3.4 s, together with loading the networks.

On 2026-12-27 bots were as fast through the public address as in the home network. Hints with 64,000 iterations took 3.5 s.

## Left to do

Measure photos of a real table on the device.

## Accepted limits

Games are kept in memory and disappear when the server restarts.

## If the device is too slow

Lower the budgets first, then turn to a cloud server. Moving hints to the browser is possible without revealing hidden cards, because they use only what the person sees.
