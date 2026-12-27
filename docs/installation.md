# Installation

[Back to the README](../README.md) · [Deutsch](installation.de.md)

## Home Assistant

PixxelSpool runs as an app in Home Assistant OS, opens in the sidebar and is part of Home Assistant's backups.

[![Add repository to Home Assistant](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fpixxelhoff%2Fpixxelspool-ha)

1. Add the repository with the button, or under **Settings › Apps › App store › ⋮ › Repositories**:
   `https://github.com/pixxelhoff/pixxelspool-ha`
2. Install **PixxelSpool**, start it and open it in the sidebar.

The wireless reader talks to `http://<your-home-assistant>:8000`, so leave *Direct access* on and set an app password.
A USB reader works when it is plugged into the Home Assistant server: card readers are found by themselves, for a
PN532 board choose its port under **Options › Devices and connections › NFC reader › USB reader on the server**. Moving
from another version: **Options › System › Backup › Move to Home Assistant** shows each step. Details:
[pixxelspool-ha](https://github.com/pixxelhoff/pixxelspool-ha).

## Windows app

Download `PixxelSpool-Setup-<version>.exe` from the [releases](https://github.com/pixxelhoff/PixxelSpool/releases) and run it (no admin rights needed).
The app is not signed yet: on "Windows protected your PC" click **More info › Run anyway**. PixxelSpool runs with an
icon next to the clock and opens in its own window; allow private networks in the firewall so phones can connect.
USB readers with PC/SC (e.g. ACR122U) and the PN532 USB-C board work without extra software.

## Mac app

Download `PixxelSpool-<version>-macos.dmg` from the [releases](https://github.com/pixxelhoff/PixxelSpool/releases) and drag PixxelSpool into
Applications. The app is not signed by a registered Apple developer yet, so allow the first start once:

- **macOS 14 or older:** right-click PixxelSpool › **Open**, then **Open** again.
- **macOS 15 or newer:** start it once, then **System Settings › Privacy & Security › Open Anyway**.
- "Is damaged and can't be opened": run `xattr -dr com.apple.quarantine /Applications/PixxelSpool.app` in Terminal.

This is needed again after each update. PixxelSpool runs with an icon in the menu bar; allow local network access
(printer) and incoming connections (phones).

## Docker

Experimental and meant for use without a USB reader (the wireless reader works). Download
[docker-compose.yml](../docker-compose.yml) into a folder, run `docker compose up -d` and open `http://<address>:8000`.

<details>
<summary>Docker details</summary>

- Data lives in `data` next to `docker-compose.yml` (`/data` in the container).
- Set your time zone in the compose file (`TZ`): times, quiet hours and planned prints go by it.
- The compose file uses the host network; on Docker Desktop (Mac/Windows) use the `ports` lines instead of
  `network_mode: host`.
- Image tags: the version, `latest` for the newest final version, `beta` to also get beta versions, or `alpha` for alpha versions too.
- A reader on Linux (for tinkerers): see the `devices:` lines in `docker-compose.yml`. Stop a host `pcscd`
  and block `pn533_usb` for the ACR122U.
- Not available in Docker: shutting down the computer, Tailscale setup, installing updates from the interface.

</details>

## Raspberry Pi

1. Write **Raspberry Pi OS Lite (64-bit)** to the card with the [Raspberry Pi Imager](https://www.raspberrypi.com/software/)
   and set hostname (e.g. `pixxelspool`), user, Wi-Fi and SSH there.
2. Connect the reader, boot the Pi, log in via SSH and run:

   ```bash
   sudo apt-get install -y git
   git clone https://github.com/pixxelhoff/pixxelspool.git ~/pixxelspool
   cd ~/pixxelspool && ./install.sh
   ```

An assistant asks for language, reader, remote access and port, installs PixxelSpool as a service with a daily backup
and shows the address and a QR code at the end. It speaks English, German and Spanish; PixxelSpool itself also French and
Dutch. With a PN532 on I2C, `sudo reboot` once.

<details>
<summary><code>install.sh</code> options</summary>

`--lang en|de|es|fr|nl`, `--port 8080` (default 80, or 8000 if taken), `--no-i2c`, `--no-wifi-fix`, `--remote` /
`--no-remote` (Tailscale), `--no-os-updates`, `--plain` (no assistant), `--yes` (defaults, no questions). The log is
written to `install.log`. Running it again keeps service name, port and data. Shut the Pi down under **Options ›
System › Raspberry Pi › Shut down** before unplugging it.

</details>
