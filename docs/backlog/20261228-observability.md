# Watch the device and the services in Grafana

ID: 20261228-observability · Status: szkic

Shows how the load, memory, temperature and waiting time of tasks change over time. **To decide:** where Grafana runs.

| | On the Raspberry Pi | [Grafana Cloud](https://grafana.com/products/cloud/free-tier), free plan |
|---|---|---|
| Runs on the device | Grafana, Prometheus and collectors | One collector |
| Memory | Grafana alone needs [at least 512 MB](https://grafana.com/docs/grafana/latest/setup-grafana/installation/); about 0.5–1 GB together is an estimate | Less; to be measured |
| microSD card | Constant writing wears it out; better with an SSD | Little writing |
| History | As long as the disk allows | 14 days |
| Data | Stays at home | Leaves the home network |
| When the device fails | Not available | Available until the failure |

Before deciding:

- Measure the memory, processor time and writes of the local version for a day.
- Check the current limits of the free plan in the cloud.
- Choose what to watch. The app only writes times of tasks to its log; numbers for Grafana need a change in the app.
- Keep Grafana in the home network, not behind the tunnel.
