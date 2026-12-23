# Public hosting on a Raspberry Pi

ID: 20261223-public-hosting · Status: szkic

Settles the hosting left open in [the project vision](20261218-project-vision.md). It stays a draft until the domain is chosen and the speed is measured on the device.

## Needs

- A demo for a portfolio: little traffic, usually a few games at once. Rare outages are acceptable.
- Everything the app does today: games with bots, real tables and photo reading. No online games between devices.
- As cheap as possible.

## Decided

| Area | Decision |
|---|---|
| Server | Raspberry Pi 5 with 8 GB of memory, shared with other small services |
| Architecture | Unchanged; computation goes through [one queue](20261223-computation-queue.md) |
| Name | Splendor AI |
| Repository | Public. The rulebook of the publisher is removed from the files and from the git history |

## Proposed

- **Access:** Cloudflare Tunnel. The device connects to Cloudflare by itself, so no port of the home network is opened.
- **Address:** a subdomain of one own domain, which serves other projects too. One level only, because the free certificate does not cover deeper ones.

## Before publishing

1. Build the app on the device, measure bots and photos, and set the budgets.
2. Start the server and the tunnel automatically with the system.
3. Ask GitHub Support to delete the old commits with the rulebook, which stay available to anyone who knows their address.

## Accepted limits

Games are kept in memory and disappear when the server restarts.

## If the device is too slow

Lower the budgets first, then turn to a cloud server. Moving hints to the browser is possible without revealing hidden cards, because they use only what the person sees.
