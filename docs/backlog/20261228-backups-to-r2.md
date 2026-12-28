# Back up the services to Cloudflare R2

ID: 20261228-backups-to-r2 · Status: szkic

The microSD card can fail, and a disk next to the device does not help against theft, fire or a surge. One backup covers `/srv` with all services, so new ones are included by themselves.

## Backup

- Run [restic](https://restic.net/) every night with a systemd timer. It encrypts the data and sends only what changed.
- Leave out `source/`, which comes back from the repositories. Include the `.env` files; they are safe because of the encryption.
- Export databases before the backup, or stop their service. A copy of a working database can be damaged.
- Keep 7 daily, 4 weekly and 6 monthly copies, and remove older ones with `restic forget --prune`. Do not let R2 delete files by age, because that damages the backup.
- Give the device a key for this one bucket only. Keep the password of the backup outside the device as well; nobody can restore the data without it.

The system and Docker are not included. After a failure, set them up again with [the guide](../raspberry-pi.md) and restore `/srv`.

## Limit of 8 GB

[10 GB are free](https://developers.cloudflare.com/r2/pricing/). R2 does not stop there, it starts to charge.

- Before each backup, check the size of the stored data. From 8 GB on, send nothing and report an error.
- Remove old copies also when the limit is reached, so that the backup can continue by itself.
- Report a failed or missing backup in the same way as [an app that is down](20261228-uptime-monitoring.md).

## Alert in Cloudflare

A second protection, in case the limit on the device fails. [Budget alerts](https://developers.cloudflare.com/billing/manage/budget-alerts/) send a message, but do not stop anything.

1. Open *Manage Account → Billing → Billable Usage* and select *Create budget alert*.
2. Name it `R2 spend warning`, set the threshold to 1 USD and add an email address.
3. Select *Save*.

The alert counts the usage-based costs of the whole account, not only R2.

## Done when

- A service restored from R2 to an empty folder starts and has its data.
- The limit was tested with a lower value, and the message arrived.
