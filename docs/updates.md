# Updates and backups

[Back to the README](../README.md) · [Deutsch](updates.de.md)

- **Updates:** PixxelSpool shows new versions in the bell. **Home Assistant:** **Settings › Apps**. **Windows/Mac:**
  install the new download over the old one. **Docker:** `docker compose pull && docker compose up -d`. **Pi:** under
  **Options › About** (with backup and rollback) or
  `cd ~/pixxelspool && git fetch && git checkout -B main origin/main && ./install.sh`.
- **Back to an earlier version:** **Pi:** under **Options › About**. **Windows/Mac:** install the earlier download over the new
  one. **Docker:** put its number as the tag into `docker-compose.yml`, e.g. `:1.4.1-beta.3` instead of `:latest`. From 1.5
  back to 1.4 your data stays. **Home Assistant:** restore its backup from before the update, what came later is missing then.
- **Backups:** PixxelSpool backs up before every update and every night at 3:30 (kept 30 days, adjustable). **Options › System › Backup**
  downloads everything as a ZIP (optionally encrypted) or restores one, also to move to a new device; **Network
  backup** uploads to an SMB share or FTP/FTPS server. With FTPS PixxelSpool remembers the server: if another one answers,
  it gets neither the password nor the backup, and you are asked. Print archive, print pictures and paired readers are
  not part of these backups: after moving, pair your readers again.

| Platform | Data folder |
| --- | --- |
| Home Assistant | in the app, included in Home Assistant's backups |
| Windows app | `%APPDATA%\PixxelSpool` |
| Mac app | `~/Library/Application Support/PixxelSpool` |
| Docker | `data` next to `docker-compose.yml` |
| Raspberry Pi | `~/pixxelspool/data` |

## Troubleshooting

| Problem | Solution |
| --- | --- |
| Page not reachable | Same Wi-Fi? Try the IP address (shown by `install.sh` and the tray/menu bar icon). Windows/Mac: firewall, computer on. |
| `pixxelspool.local` not found | Some Wi-Fi systems rename the Pi to `pixxelspool-2.local`; `sudo systemctl restart avahi-daemon` usually helps. |
| After a power cut or with a full card during an update PixxelSpool no longer starts on the Pi | Your data is safe. If the card is full, make room first. Bring the earlier version back: `cd ~/pixxelspool && for f in .update/old/*; do rm -rf "$(basename "$f")"; done; cp -a .update/old/. . && systemctl --user restart pixxelspool`. Installed with git: finish the update with `cd ~/pixxelspool && rm -f .git/index.lock && git checkout -f v1.5.0` (the version it was updating to), then restart. For updates from 1.5 on PixxelSpool does this itself. |
| PixxelSpool no longer starts, and `journalctl --user-unit pixxelspool` (Docker: `docker logs pixxelspool`) says `malformed` or `not a database` | The database is damaged, often by a failing memory card. Put the newest nightly backup in its place, on the Pi with `cd ~/pixxelspool && mv data/inventory.db data/inventory.damaged.db && rm -f data/inventory.db-journal && cp "$(ls data/backups/inventory-????-??-??.db | tail -n 1)" data/inventory.db && systemctl --user restart pixxelspool`. With Docker, do the same with the files in `data` and restart the container. Then replace the card. |
| PN532 on the Pi not found | Switches on I2C, rebooted after installing? `i2cdetect -y 1` must show `24`. |
| USB reader not found | Replug it. Windows: ACS driver if needed. Pi: `pcsc_scan`. PN532 USB-C: switches on HSU/UART. Home Assistant: port chosen in the options? |
| Tag not readable | Hold the Bambu Lab logo steadily on the reader. If nothing happens, turn the spool a quarter. Other brands need an NFC sticker. |
| Printer "Not reachable" | Switched on, same network, current IP, current access code? Then **Connect again**. Mac: allow local network access. |

Logs: **Options › System › Log** (secrets redacted), on the Pi also `journalctl --user-unit pixxelspool -f`.
