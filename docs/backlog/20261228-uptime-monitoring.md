# Get a message when the app is down

ID: 20261228-uptime-monitoring · Status: szkic

Today nobody learns that the [public app](../decisions/20261223-public-hosting.md) is down until somebody opens it.

- Set up [UptimeRobot](https://uptimerobot.com/pricing.md), a service separate from Cloudflare. Its free plan checks up to 50 addresses every 5 minutes.
- Check `https://splendor.solidcodews.net/api/catalog`. It passes through Cloudflare, the tunnel and the app, so it notices a failure of any of them, of the device and of the home connection.
- Choose where messages go, and test them by stopping the tunnel for a few minutes.

[Grafana](20261228-observability.md) does not replace it: on the device, it stops together with the device.
