<p align="center">
  <img src="docs/img/hero-14.webp" width="880" alt="PixxelSpool: every spool has its place">
</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-AGPL--3.0-1f6feb" alt="AGPL-3.0 license"></a>
  <a href="../../releases"><img src="https://img.shields.io/badge/status-1.5_beta-d81b78" alt="Status: 1.5 beta"></a>
  <img src="https://img.shields.io/badge/runs_on-Home_Assistant_·_Windows_·_Mac_·_Docker_·_Raspberry_Pi-1d1d1b" alt="Home Assistant, Windows, Mac, Docker, Raspberry Pi">
  <img src="https://img.shields.io/badge/languages-EN_·_DE_·_ES_·_FR_·_NL-6b6a65" alt="English, German, Spanish, French, Dutch">
</p>

<p align="center">
  <b>English</b> · <a href="README.de.md">Deutsch</a>
</p>

PixxelSpool keeps track of the filament spools for your Bambu Lab printers. Put a spool on the NFC reader or into the
AMS, and PixxelSpool shows what it is, where it belongs and how much is left. It runs on your own hardware, opens in
any browser and needs no account and no cloud.

<p align="center">
  <a href="#features">Features</a> ·
  <a href="#which-version-is-right-for-you">Choose your version</a> ·
  <a href="#installation">Installation</a> ·
  <a href="#first-steps">First steps</a> ·
  <a href="#nfc-readers">NFC readers</a> ·
  <a href="#updates-and-backups">Updates</a> ·
  <a href="CHANGELOG.md">Changelog</a>
</p>

<p align="center">
  <img src="docs/img/gal-14.webp" width="880" alt="Four screens on a phone: storage, print history, printer card with AMS, statistics">
</p>

> [!NOTE]
> **PixxelSpool 1.5 is a beta version** (1.5.0-beta.1). It is in daily use, but keep a backup and please
> [report what you find](../../issues/new/choose). Everything that changed is in the [changelog](CHANGELOG.md).

**New in 1.5:** printers, AMS and readers are always in the same place. The running print grows live in 3D, prints start
at the time you want, and a spool on the scale shows its weight right in its card.

<p align="center">
  <img src="docs/img/new-14.webp" width="880" alt="New in 1.5: live in 3D, queue with set times, weighing in the spool's card, choosing an AMS slot on the phone">
</p>

## Features

| | |
| --- | --- |
| **[Storage](#storage)** | Every spool has its place: scan, store, tidy up, take stock |
| **[Printers and AMS](#printers-and-ams)** | Status, camera, the running print in 3D and control for one or several Bambu Lab printers |
| **[Printing](#printing)** | Print archive with 3D view, print again, queue with set times, check 3MF files |
| **[Shopping](#shopping)** | Shopping list, orders, invoices, suppliers, spare parts, budget |
| **[Statistics and costs](#statistics-and-costs)** | Usage, filament and electricity costs, projects, how long your stock lasts |
| **[Home Assistant](#with-home-assistant)** | App in the sidebar and integration for dashboards and automations |

### Storage

- **Recognizing spools:** material, color and serial number come from the Bambu Lab tag. For other brands you create
  your own lines, multi-color ones too, and put an inexpensive NFC sticker on the spool.
- **A tap with your phone:** when you link a sticker, the reader writes a link onto it. Hold your phone against it at home
  and the spool opens large, with what is left, its place and **Assign to the AMS**. The QR code on a label does the same.
- **Your storage in pictures:** cabinets, shelves, rods and boxes with fixed and locked slots, materials per storage
  and a reserve for spare and rarely used colors.
- **Tidying up:** choose the order, see how the storage will look, then move the spools step by step.
- **Store many spools and stock check:** add many spools at once, or check slot by slot that everything is where it
  should be.
- **What is left:** from the AMS, or more exactly by weight. After weighing, PixxelSpool subtracts every print.
- **Using up leftovers:** a spool that is running low shows which prints from your archive it is still enough for, plus
  small parts to print as STL files.
- **Drying and labels:** reminders for cans, dry boxes and vacuum bags, and labels with a QR code.

### Printers and AMS

- **Always in view:** on a computer or tablet, a narrow strip on the left shows progress and colors of every printer. A
  click opens a small card, the button at the top unfolds the whole column. On a phone the strip is at the bottom, above
  the menu.
- **Everything on one card:** progress, remaining time, camera, light, temperatures and the AMS with remaining filament
  and humidity, plus Track Switch, hotend rack and nozzle where the printer has them. Directly over your local network,
  without a cloud.
- **Live in 3D:** the running print grows layer by layer in its colors, as soon as its file is in the print archive.
- **Camera:** as a large picture with zoom, or, on a computer or tablet, as picture-in-picture that stays in front on
  every page.
- **Enough filament?** PixxelSpool tells you before the start and names the slot of a spare spool.
- **[PixxelScale neo](#pixxelscale-neo):** the spool holder to build yourself that reads and weighs the external spool.
- **Back to its place:** a spool you take out of the AMS finds its way home.
- **Messages** in the app and as push messages, also when the bed has cooled down if you like. Switch off the single ones
  you do not need.
- **New printer firmware:** PixxelSpool tells you when there is one. You install it on the printer or in Bambu Studio.

#### Advanced control

Watching, camera, AMS and light always work. With advanced control you also operate the printer, without a cloud and
without an account:

- pause, resume, stop and skip single objects
- speed, temperatures, fans, axes and bed, calibration
- load and unload filament, dry in the AMS
- print again from the archive and start prints from the queue

For that the printer needs LAN-only mode with developer mode, at your own risk, and PixxelSpool a
[password](#first-steps). The Bambu Handy app and the cloud then no longer work with this printer, until you switch both
modes off again. In Bambu Studio you connect it once more, with its IP address and access code. Under
**Options › Devices and connections › Advanced control** PixxelSpool guides you through each step.

### Printing

- **Print archive:** every print with picture, usage and cost, and its file. Look at it as a 3D model, turn it and step
  through it layer by layer, in the color it was really printed in. Stars and tags help you find prints again. The files
  may take up 5 GB together, which you can change.
- **Print again:** choose printer, plate and an AMS slot for each filament, and start (with
  [advanced control](#advanced-control)). Otherwise download the file and open it in Bambu Studio.
- **Queue:** collect prints and start them one after the other (with advanced control). From Bambu Studio you send them
  straight there through the virtual printer (alpha).
- **At the time you want:** a print from the queue starts by itself at a set time. If you like, the AMS dries its filament
  before. When you plan it, you confirm that the build plate is empty. PixxelSpool
  checks ahead whether the filament fits and is enough, and tells you while you can still fix it.
- **Timelapses:** watch the videos from your printers' SD cards and USB sticks right in PixxelSpool, sorted to their prints,
  with zoom, speed and download.
- **Check 3MF:** see before printing whether all colors are there, what the print costs and how long it takes.

### Shopping

- **Shopping list** with minimum stock, **orders** with prices, shipping, credits and parcel tracking.
- **Invoice import:** drop in the PDF of your Bambu Lab invoice, and every spool gets its real price. If it is in another
  currency than yours, PixxelSpool asks what was charged and converts the prices. Purchases from other shops and their
  receipts have their place here, too.
- **Scan delivery:** every scanned spool goes to its slot, without a tap if you like.
- **Suppliers, complaints, spare parts** with their lifetime, and a **monthly budget**.
- **Receipts of a year** as a ZIP with a table.

### Statistics and costs

- **Usage and costs** per month, printer and project, stock value, price history and how long your stock lasts.
- **Electricity** of prints and of drying in the AMS, per month with kWh and cost, with a measuring plug in Home Assistant.

### With Home Assistant

- **As an app:** PixxelSpool in the Home Assistant sidebar and in its backups, with climate sensors for your storage and
  messages through the Home Assistant app on your phone. You confirm right in the message that a spool from the AMS is back
  in its place.
- **As an integration** (test): ready-made cards for your dashboard, plus printers, camera, picture of the print,
  spools, storage and queue as entities for automations, with every version. Add
  [pixxelspool-hacs](https://github.com/pixxelhoff/pixxelspool-hacs) in the Marketplace for it.

### And also

A [wireless reader](#wireless-reader) and a [scale](#pixxelscale-neo) to build yourself or an inexpensive [USB
reader](#nfc-readers) · a pixel clock (TC001, TC002) with AWTRIX NG as a display · English, German, Spanish, French and
Dutch · prices in €, $, £, CHF or with a symbol of your own · grams or ounces, °C or °F · password with passkeys ·
nightly backups · light and dark design

<p align="center">
  <img src="docs/img/desk-14.webp" width="760" alt="PixxelSpool in a browser on a computer: the unfolded printers on the left, the storage on the right">
</p>

## Which version is right for you?

All versions have the same interface and the same features. They differ in where they run, which readers they
support and whether they are always on.

| Version | Best for | Hardware |
| --- | --- | --- |
| **[Home Assistant](#home-assistant)** | Always on, in the sidebar and backups of your Home Assistant | Home Assistant OS (amd64 or arm64), wireless reader or USB reader on the server |
| **[Windows app](#windows-app)** | Trying it out on the PC you already have | Windows 10/11 (64-bit), USB or wireless reader |
| **[Mac app](#mac-app)** | Trying it out on the Mac you already have | Apple silicon (M1 or later), macOS 12 or newer, USB or wireless reader |
| **[Docker](#docker)** | Always on, on your own server or NAS | Linux server or NAS (amd64 or arm64), wireless reader |
| **[Raspberry Pi](#raspberry-pi)** | Always on without Home Assistant, as a small device next to the printer | Raspberry Pi 4 or 5 (1 GB is enough), 32 GB microSD card, USB or wireless reader |

**Our recommendation:** if you have Home Assistant, take the app there. It is always on, and if you can reach Home
Assistant on the go, you can reach PixxelSpool, too. To try it out, the Windows or Mac app and an inexpensive USB reader
are enough; your data comes along later with a [backup](#updates-and-backups). Push messages, planned prints, recording
every print and the nightly backup need a version that is always on.

| | Home Assistant | Windows | Mac | Docker | Raspberry Pi |
| --- | :---: | :---: | :---: | :---: | :---: |
| Always on | yes | while the PC is on | while the Mac is awake | yes | yes |
| Wireless reader | yes | yes | yes | yes | yes |
| USB reader | on the server | yes | yes | for tinkerers | yes |
| PN532 on the pins (I2C) | – | – | – | – | yes |
| Updates | in Home Assistant | download | download | `docker compose` | in PixxelSpool |
| Remote access | through Home Assistant | Tailscale | Tailscale | Tailscale on the host | Tailscale |

A reader is optional: the AMS recognizes Bambu Lab spools, and spools can also be added by hand. On a phone or tablet
any current browser works; on an iPhone, **Share › Add to Home Screen** in Safari makes PixxelSpool start like an app.

## Installation

### Home Assistant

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

### Windows app

Download `PixxelSpool-Setup-<version>.exe` from the [releases](../../releases) and run it (no admin rights needed).
The app is not signed yet: on "Windows protected your PC" click **More info › Run anyway**. PixxelSpool runs with an
icon next to the clock and opens in its own window; allow private networks in the firewall so phones can connect.
USB readers with PC/SC (e.g. ACR122U) and the PN532 USB-C board work without extra software.

### Mac app

Download `PixxelSpool-<version>-macos.dmg` from the [releases](../../releases) and drag PixxelSpool into
Applications. The app is not signed by a registered Apple developer yet, so allow the first start once:

- **macOS 14 or older:** right-click PixxelSpool › **Open**, then **Open** again.
- **macOS 15 or newer:** start it once, then **System Settings › Privacy & Security › Open Anyway**.
- "Is damaged and can't be opened": run `xattr -dr com.apple.quarantine /Applications/PixxelSpool.app` in Terminal.

This is needed again after each update. PixxelSpool runs with an icon in the menu bar; allow local network access
(printer) and incoming connections (phones).

### Docker

Experimental and meant for use without a USB reader (the wireless reader works). Download
[docker-compose.yml](docker-compose.yml) into a folder, run `docker compose up -d` and open `http://<address>:8000`.

<details>
<summary>Docker details</summary>

- Data lives in `data` next to `docker-compose.yml` (`/data` in the container).
- Set your time zone in the compose file (`TZ`): times, quiet hours and planned prints go by it.
- The compose file uses the host network; on Docker Desktop (Mac/Windows) use the `ports` lines instead of
  `network_mode: host`.
- Image tags: the version, `beta` for the newest beta, or `alpha` to also get alpha versions.
- A reader on Linux (for tinkerers): see the `devices:` lines in `docker-compose.yml`. Stop a host `pcscd`
  and block `pn533_usb` for the ACR122U.
- Not available in Docker: shutting down the computer, Tailscale setup, installing updates from the interface.

</details>

### Raspberry Pi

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

## First steps

1. **Open PixxelSpool.** In Home Assistant use the sidebar. The Windows and Mac apps open by themselves and show the
   address for your phone. With Docker `http://<address>:8000`, on the Pi `http://pixxelspool.local` (your hostname; add
   `:8000` if port 80 was taken).
2. **Follow the setup assistant:** language and country, your storage, the printer (IP address, serial number and access
   code from the printer's display), the reader and, if you like, password, advanced control and your phone.
3. **Bring in your spools:** in the storage under **Arrange › Store many spools** scan them all at once, or put new
   ones on the reader one by one. Already keeping a list in another program? Use
   **Options › Storage › Import from another program**.
4. **Later:** a **Stock check** now and then shows whether everything is where PixxelSpool thinks it is.

**Spools from other brands:** create the line under **Options › Storage › Other brands** and add spools under **Options
› Storage › Add spool manually**. With an inexpensive NFC sticker (NTAG213, 215 or 216) the reader recognizes them like
a Bambu spool: stick it on and tap **NFC sticker** in the spool. For the link for your phone, the wireless reader needs
firmware 0.5.7 and the PixxelScale neo 0.9.4 or newer.

**Password, remote access and push messages**

- **Password** (**Options › System › Password**, needed for advanced control): each device stays signed in for 30 days,
  a recovery code is shown once, and passkeys can be added on the HTTPS address. Forgot it? Home Assistant: in the app's
  configuration, Windows/Mac: tray or menu bar icon › **Reset password**, Pi: `cd ~/pixxelspool && .venv/bin/python -m
  filament_tool.auth reset`, Docker: `docker exec pixxelspool python -m filament_tool.auth reset`.
- **Remote access:** in Home Assistant through Home Assistant. Otherwise via [Tailscale](https://tailscale.com): install
  it where PixxelSpool runs (Pi: `./install.sh --remote`), turn it on under **Options › System › Remote access** and
  open the shown `https://….ts.net` address on your phone. Never forward a port to PixxelSpool, and set a password.
- **Push messages** (**Options › Alerts and notifications › Push notifications**): with Home Assistant connected, through the
  Home Assistant app on your phone. Or open PixxelSpool on the phone via the HTTPS address and turn them on there
  (end-to-end encrypted).

## NFC readers

Bambu Lab spools carry a MIFARE Classic tag (13.56 MHz) on the side, usually under the logo. Hold that spot against
the reader. To start, an inexpensive USB reader is enough.

| Reader | Connection | Status | Example |
| --- | --- | --- | --- |
| ACS ACR1252U (NFC Reader III) | USB | tested | [Amazon](https://www.amazon.de/dp/B01KIKBYAG) |
| ACS ACR122U | USB | tested | [Amazon](https://www.amazon.de/dp/B00GYPIZG6) |
| PN532 board with USB-C ("PN532 V2.0 USB-C") | USB (serial) | tested | [Amazon](https://www.amazon.de/dp/B0H3GKGDRG) |
| ACS ACR1552U | USB | should work | – |
| PN532 module V3 (Elechouse, Hailege …) | GPIO (I2C), Pi only | tested | – |

The links are examples (Amazon Germany) of what we tested, without affiliate codes. Not suitable: readers that "type"
a number like a keyboard, and 125 kHz readers. Tested another reader? Please tell us in an issue.

<details>
<summary><b>PN532 switches and wiring</b></summary>

**PN532 board with USB-C:** switches to HSU/UART (usually both OFF). PixxelSpool finds the port by itself (setting
`pn532_port` to force one). In the Home Assistant app, choose the port in the options instead.

**PN532 module V3 on the Pi:** switches to I2C (**1 = ON, 2 = OFF**), four female-to-female jumper wires, then
reboot once after installing.

| PN532 | Raspberry Pi |
| --- | --- |
| VCC | 3.3 V (pin 1) |
| GND | GND (pin 6) |
| SDA | GPIO 2 / SDA (pin 3) |
| SCL | GPIO 3 / SCL (pin 5) |

</details>

### Wireless reader

An ESP32 with a PN532 that reads the tag and sends it to PixxelSpool over Wi-Fi, with every version. The
[build page](https://pixxelhoff.github.io/PixxelSpool/reader/) offers three ways to build it: **little soldering**,
**compact** (Seeed XIAO ESP32-C3, our recommendation) or **with battery** as a handheld reader, each with parts list,
wiring and a print sheet. A little soldering is always needed: the PN532 comes without soldered pins.

Install the firmware from the browser under **Options › Devices and connections › NFC reader › Install firmware** (Chrome or Edge on a
computer), then pair it with the 6-digit code from **Pair a device**. Later updates come over Wi-Fi. If the
reader keeps dropping out, PixxelSpool shows "Loose contact", and **Wiring test** on the reader's page beeps at every
dropout while you move the wires. Details: [`firmware/esphome-reader`](firmware/esphome-reader/README.md).

### PixxelScale neo

<p align="center">
  <img src="docs/img/scale-14.webp" width="760" alt="PixxelScale neo on its table stand, with and without a spool">
</p>

A spool holder to print yourself, with a load cell and an NFC reader. Hang the external spool of your printer on it:
PixxelSpool recognizes it by its tag, opens its card and shows live its weight, what is left and the difference to before. If
the spool stays on, what is left is right after every print. If you only want to weigh it, take it off again right away.

It comes as a table stand and for the wall, the print files are on [MakerWorld](https://makerworld.com/en/models/3860877). The holder for the H2 series is
still to come, more Bambu Lab printers follow bit by bit.

The [build page](https://pixxelhoff.github.io/PixxelSpool/reader/#device=scale) has the parts list, wiring, assembly and
firmware. After pairing, PixxelSpool guides you through zeroing and calibrating; an unopened 1 kg pack of sugar or flour
is enough as a weight.

## Updates and backups

- **Updates:** PixxelSpool shows new versions in the bell. **Home Assistant:** **Settings › Apps**. **Windows/Mac:**
  install the new download over the old one. **Docker:** `docker compose pull && docker compose up -d`. **Pi:** under
  **Options › About** (with backup and rollback) or
  `cd ~/pixxelspool && git fetch && git checkout -B main origin/main && ./install.sh`.
- **Back to an earlier version:** **Pi:** under **Options › About**. **Windows/Mac:** install the earlier download over the new
  one. **Docker:** put its number as the tag into `docker-compose.yml`, e.g. `:1.4.1-beta.3` instead of `:beta`. From 1.5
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

On its own, PixxelSpool only goes online to look on GitHub for new versions of PixxelSpool and of the printer firmware (can
be turned off) and to load printer error texts from Bambu Lab. Push messages and remote access use the internet when you turn
them on. So that it is known how many
people use PixxelSpool, it asks whether it may count you. Then it downloads a tiny file from GitHub once per version, and
GitHub counts the downloads. Nothing from your storage is sent, and as with every
download GitHub sees the IP address. You can switch it off at any time under **Options › About › Privacy**.

<details>
<summary><b>Troubleshooting</b></summary>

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

</details>

## For developers

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
FILAMENT_MOCK=1 .venv/bin/python run.py      # without reader and printer, http://localhost:8000
```

Starlette backend in `filament_tool/`, plain HTML/JS/CSS in `filament_tool/static/` (no build step), translations in
`filament_tool/locales/`. See [CONTRIBUTING.md](CONTRIBUTING.md).

**Want to change or add something?** PixxelSpool is still changing fast. It's best to
[ask](https://github.com/pixxelhoff/pixxelspool/discussions) before you start: it may already be in the works. Versions of your
own that you publish need their own name and logo, see [NOTICE](NOTICE).

## Support and contact

PixxelSpool is free. If it helps you, you can support it on [GitHub Sponsors](https://github.com/sponsors/pixxelhoff)
or [Ko-fi](https://ko-fi.com/pixxelhoff). Supporters are thanked in the
[Supporters thread](https://github.com/pixxelhoff/PixxelSpool/discussions/5).

Bugs: [report a bug](https://github.com/pixxelhoff/pixxelspool/issues/new?template=bug_report.yml) or **Options › About ›
Report a bug**. Translation mistakes, too. Wishes: look at the
[wish list](https://github.com/pixxelhoff/pixxelspool/issues?q=is%3Aissue%20is%3Aopen%20label%3A%22feature%20request%22%20sort%3Areactions-%2B1-desc)
and give a thumbs up to what you want as well, or [request a feature](https://github.com/pixxelhoff/pixxelspool/issues/new?template=feature_request.yml).
Everything else: [contact@pixxelhoff.com](mailto:contact@pixxelhoff.com). Security issues privately, see [SECURITY.md](SECURITY.md).

## License and disclaimer

Copyright (C) 2026 pixxelhoff. Released under the [GNU Affero General Public License v3.0](LICENSE). The names
"PixxelSpool" and "pixxelhoff" and their logos are not covered by the license, see [NOTICE](NOTICE).

PixxelSpool is an independent hobby project, not affiliated with or endorsed by Bambu Lab. "Bambu Lab" and the names
of its devices and filaments are trademarks or designations of their owners and only describe compatibility.
PixxelSpool never changes Bambu tags, it only reads them. It writes nothing but a link onto NFC stickers you link.
Use at your own risk. Key derivation and tag layout based on the
[RFID Tag Guide by the Bambu Research Group](https://github.com/Bambu-Research-Group/RFID-Tag-Guide).
