# Update the system and Docker on a schedule

ID: 20261228-system-updates · Status: szkic

Security updates of Debian install themselves. Docker and the kernel wait for somebody to run the commands from [the guide](../raspberry-pi.md#everyday-use).

- Run a full update on the device once a month at night, with a systemd timer and without AI.
- Restart only when an update needs it. Updating Docker or restarting ends all games.
- Afterwards check that every service is `healthy`, and send a message when one is not. See [monitoring](20261228-uptime-monitoring.md).

**To verify:** whether `unattended-upgrades` with the repositories of Docker and Raspberry Pi is enough, instead of an own script.
