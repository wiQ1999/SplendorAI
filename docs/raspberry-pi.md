# Splendor AI on a Raspberry Pi

Sets up a new Raspberry Pi 5 and runs the app on it, for the home network only. The folders and containers are arranged so that other services can be added later, also ones open to the Internet.

**Laptop** marks commands for PowerShell on the laptop, **Pi** those for the device. The guide calls the device `homeserver` and its user `admin`; use your own names.

## 1. Prepare the system

You need the Raspberry Pi 5 with a 27 W power supply and active cooling, because bots keep the processor busy. Use a USB or NVMe SSD if you can. A microSD card of at least 32 GB works too, but wears out sooner.

**Laptop:** create an SSH key, unless `~/.ssh/id_ed25519.pub` exists. It replaces the password when connecting.

```powershell
ssh-keygen -t ed25519
```

```powershell
Get-Content ~/.ssh/id_ed25519.pub
```

Install [Raspberry Pi Imager](https://www.raspberrypi.com/software/) and write the system. Imager erases the chosen storage.

| Step | Choice |
|---|---|
| Device | Raspberry Pi 5 |
| OS | Raspberry Pi OS (other) → Raspberry Pi OS Lite (64-bit) |
| Hostname | `homeserver` |
| Localisation | Your city |
| User | `admin` and a strong password; `sudo` will ask for it |
| Wi-Fi | Leave empty, the cable is enough |
| Remote access | Enable SSH, *Use public key authentication*, paste the key printed above |
| Raspberry Pi Connect | Off |

Put the storage in the device, connect it to the router with a cable, then connect the power. The first start takes a few minutes.

## 2. Connect from the laptop

**Laptop:**

```powershell
ssh admin@homeserver.local
```

Confirm the new device with `yes`. If the name is not found, take the address of the device from the list in your router and use it instead.

In the router, reserve the address for the device (often called *DHCP reservation*), so that it never changes. Do not forward any ports to it.

To connect with just `ssh homeserver`, add this to `~/.ssh/config` on the laptop:

```
Host homeserver
    HostName homeserver.local
    User admin
```

## 3. Secure and update the system

**Pi:** install updates and the tools used later. Security updates of Debian will install themselves.

```bash
sudo apt update && sudo apt full-upgrade -y
sudo apt install -y git git-lfs curl ca-certificates unattended-upgrades
printf 'APT::Periodic::Update-Package-Lists "1";\nAPT::Periodic::Unattended-Upgrade "1";\n' | sudo tee /etc/apt/apt.conf.d/20auto-upgrades
```

Allow only keys over SSH:

```bash
printf 'PasswordAuthentication no\nPermitRootLogin no\n' | sudo tee /etc/ssh/sshd_config.d/10-keys-only.conf
sudo sshd -t && sudo systemctl reload ssh
sudo sshd -T | grep -E '^(passwordauthentication|permitrootlogin)'
```

Both lines must end with `no`. Before closing this connection, check in a second window that `ssh homeserver` still works.

Raspberry Pi OS turns memory limits off, and services sharing a device need them:

```bash
grep -q cgroup_enable=memory /boot/firmware/cmdline.txt || sudo sed -i '1s/$/ cgroup_enable=memory/' /boot/firmware/cmdline.txt
sudo reboot
```

After connecting again, this must print `memory`:

```bash
grep -o memory /sys/fs/cgroup/cgroup.controllers
```

## 4. Install Docker

Each service runs in its own container, so services do not share libraries or files, and removing one leaves nothing behind.

**Pi:** the commands follow [Docker's instructions for Debian](https://docs.docker.com/engine/install/debian/).

```bash
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/debian/gpg -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc
sudo tee /etc/apt/sources.list.d/docker.sources <<EOF
Types: deb
URIs: https://download.docker.com/linux/debian
Suites: $(. /etc/os-release && echo "$VERSION_CODENAME")
Components: stable
Architectures: $(dpkg --print-architecture)
Signed-By: /etc/apt/keyrings/docker.asc
EOF
sudo apt update
sudo apt install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
```

Limit the size of logs, and use Docker without `sudo`. Members of the `docker` group have full control of the device.

```bash
echo '{ "log-driver": "local" }' | sudo tee /etc/docker/daemon.json
sudo systemctl restart docker
sudo usermod -aG docker "$USER"
exit
```

Connect again and check. The second command must print nothing.

```bash
docker run --rm hello-world
docker info 2>&1 | grep -i "no memory limit"
```

## 5. Create the folders

```
/srv/
├── README.md           what runs here, on which port and for whom
├── splendor/
│   ├── compose.yaml    how the service runs
│   ├── splendor.toml   its settings
│   └── source/         clone of this repository
└── <next service>/
    ├── compose.yaml
    ├── .env            passwords and keys
    └── data/           what the service stores
```

- A service has one folder and one `compose.yaml`. It then gets its own network and cannot see the others.
- Data stays in `data/`, never only inside a container.
- Secrets stay in `.env`, readable only by you (`chmod 600 .env`).
- Every service has `restart: unless-stopped` and a memory limit.

**Pi:**

```bash
sudo chown "$USER": /srv
cat > /srv/README.md <<'EOF'
| Service | Port | Reachable from |
|---|---|---|
| splendor | 8000 | home network |
EOF
```

## 6. Start Splendor AI

**Pi:** the models are in Git LFS, so `git lfs install` must come before cloning.

```bash
git lfs install
mkdir -p /srv/splendor && cd /srv/splendor
git clone https://github.com/wiQ1999/SplendorAI.git source
cp source/deploy/compose.yaml .
cp source/splendor.example.toml splendor.toml
docker compose up -d --build
```

The first build downloads about 2 GB and compiles the engine, which takes about 3 minutes. Later ones compile only what changed.

Open `http://homeserver.local:8000` on the laptop. The address in the log of the app belongs to the container and does not work from outside.

## 7. Test

1. **State.** After a minute the status must say `healthy`.

   ```bash
   docker compose ps
   ```

2. **All parts and speed.** Run this on the laptop, in the folder of the repository. It checks that every bot and photo reading are present, measures them, and plays four games at once. It creates six games, so a second run within 10 minutes is refused by the limit of new games.

   ```powershell
   uv run python deploy/check.py http://homeserver.local:8000 --photo path\to\photo.jpg
   ```

3. **Heat and memory.** Run this on the device during the previous test. `throttled=0x0` means that power and cooling are sufficient.

   ```bash
   vcgencmd measure_temp; vcgencmd get_throttled; docker stats --no-stream
   ```

4. **Phone.** In the home Wi-Fi, play a few turns, ask for a hint, cancel one, and scan a real table with the camera. Guest networks usually cannot reach the device.
5. **Limit of new games.** When the laptop is refused in step 2, the phone must still be able to start a game.
6. **Restart.** After `sudo reboot` the app must come back by itself.
7. **Outside.** With Wi-Fi off, open `http://<public address of your home>:8000` on the phone. It must not answer.

### Choose the budgets

The time of a move grows in proportion to the iterations. If bots are too slow, lower the numbers in `/srv/splendor/splendor.toml`, for example to half, and restart:

```bash
cd /srv/splendor && docker compose restart
```

Then repeat step 2. As a starting point, aim for at most 3 seconds for `alphazero` and `hints`, and 10 for `alphazero_deep`.

## Everyday use

| Task | Command in `/srv/splendor` |
|---|---|
| Follow the log | `docker compose logs -f` |
| Stop, start | `docker compose stop`, `docker compose start` |
| Update the app | `git -C source pull && docker compose up -d --build` |
| Return to an older version | `git -C source checkout <commit> && docker compose up -d --build` |
| Free the disk | `docker image prune` |

Updating ends all games, because they are kept in memory. After an update, compare `compose.yaml` and `splendor.toml` with the files in `source`.

Once a month run `sudo apt update && sudo apt full-upgrade -y && sudo reboot`. This also updates Docker and the kernel, which do not update themselves.

To back up the settings and data of all services, stop those that write to `data/`, then:

```bash
sudo tar czf ~/srv-backup.tar.gz --exclude='srv/*/source' -C / srv
```

**Laptop:** keep the file private, because it contains the `.env` files.

```powershell
scp homeserver:srv-backup.tar.gz .
```

## More services and the Internet

To add a service, create its folder in `/srv`, give it a free port and add it to `/srv/README.md`.

- A port published in `compose.yaml` is open in the home network, even if a firewall such as `ufw` blocks it, because [Docker bypasses it](https://docs.docker.com/engine/network/packet-filtering-firewalls/). Use `127.0.0.1:<port>:<port>` for services needed only on the device.
- Write addresses as `0.0.0.0:<port>:<port>`. Without `0.0.0.0` the port also opens on IPv6, where devices can have public addresses and only the router's firewall protects them.

### Cloudflare Tunnel

Services for the Internet go through Cloudflare Tunnel, a separate service in `/srv/tunnel`. It connects from inside, so no port of the router is opened. You need a domain in Cloudflare.

1. **Pi:** create the network shared by the tunnel and the public services. Do not add private services to it. Docker gives other containers addresses from the second half, so that `172.30.0.2` stays free for the tunnel.

   ```bash
   docker network create --subnet 172.30.0.0/24 --ip-range 172.30.0.128/25 tunnel
   mkdir -p /srv/tunnel && cd /srv/tunnel
   cp /srv/splendor/source/deploy/tunnel/compose.yaml .
   install -m 600 /dev/null .env
   ```

2. In the Cloudflare dashboard, create a tunnel in *Networking → Tunnels*. Copy only the token from the command it shows, the long text that starts with `eyJ`. **Pi:** open the file with `nano /srv/tunnel/.env` and write `TUNNEL_TOKEN=<token>`.
3. **Pi:** start the tunnel. After a minute `docker compose ps` must say `healthy`. Nothing is public yet.

   ```bash
   docker compose up -d
   ```

4. **Pi:** let the tunnel reach Splendor AI. In `/srv/splendor/compose.yaml` uncomment the lines about the tunnel. In `/srv/splendor/splendor.toml` set `tunnel = "172.30.0.2"` under `[limits]`, otherwise all visitors share one limit of new games. Then run `docker compose up -d --force-recreate` in `/srv/splendor`.
5. In the dashboard, add a published application to the tunnel: the subdomain, the domain, and `http://splendor:8000` as the service. **From now on anybody can open the app.**
6. With Wi-Fi off, open the address on the phone and start a game. Then finish [the plan](decisions/20261223-public-hosting.md).

To close the app to the Internet, delete its published application, or run `docker compose down` in `/srv/tunnel` to close everything.

## Problems

| Symptom | Cause |
|---|---|
| `homeserver.local` is not found | The network does not pass names on. Use the address from the router |
| `Permission denied (publickey)` | Wrong user, or another key was given to Imager |
| `bind source path does not exist` | `splendor.toml` is missing next to `compose.yaml` |
| The container keeps restarting | Usually a mistake in `splendor.toml`; `docker compose logs` names it |
| `models are missing` in the test | Cloned without Git LFS. Run `git -C source lfs install && git -C source lfs pull`, then build again |
