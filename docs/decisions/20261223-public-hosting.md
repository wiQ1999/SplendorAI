# Public hosting on a Raspberry Pi

ID: 20261223-public-hosting · Status: szkic

Settles the hosting left open in [the project vision](20261218-project-vision.md). It stays a draft until the domain is chosen.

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
| First step | Only the home network |
| Budgets | The defaults of `splendor.example.toml`; the device is fast enough for them |
| Name | Splendor AI |
| Repository | Public. The rulebook of the publisher is removed from the files and from the git history |

## Proposed

- **Access:** Cloudflare Tunnel. The device connects to Cloudflare by itself, so no port of the home network is opened.
- **Address:** a subdomain of one own domain, which serves other projects too. One level only, because the free certificate does not cover deeper ones.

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

## Before publishing

1. Measure photos of a real table.
2. Let the settings name the address of the tunnel. The app believes the header with the visitor's address only from its own computer, and in a container the tunnel has another address. Without this all visitors would share one limit of new games.
3. Add the tunnel as a separate service that starts with the system.

## After publishing

Make `sudo` on the device ask for the password again. The question is turned off for the time of the setup:

```bash
sudo raspi-config nonint do_sudo_pass 0
```

## Accepted limits

Games are kept in memory and disappear when the server restarts.

## If the device is too slow

Lower the budgets first, then turn to a cloud server. Moving hints to the browser is possible without revealing hidden cards, because they use only what the person sees.
