<p align="center">
  <img src="docs/img/hero-14.webp" width="880" alt="PixxelSpool: every spool has its place">
</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-AGPL--3.0-1f6feb" alt="AGPL-3.0 license"></a>
  <a href="../../releases"><img src="https://img.shields.io/badge/version-1.5-d81b78" alt="Version 1.5"></a>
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
  <a href="#design">Design</a> ·
  <a href="#features">Features</a> ·
  <a href="#which-version-is-right-for-you">Choose your version</a> ·
  <a href="#installation">Installation</a> ·
  <a href="#first-steps">First steps</a> ·
  <a href="#nfc-readers">NFC readers</a> ·
  <a href="#updates-and-backups">Updates</a> ·
  <a href="CHANGELOG.md">Changelog</a>
</p>

> [!NOTE]
> **PixxelSpool 1.5 is here.** Everything that changed is in the [changelog](CHANGELOG.md). If something is wrong, please
> [report it](../../issues/new/choose).

**New in 1.5:** printers, AMS and readers are always in the same place. The running print grows live in 3D, prints start
at the time you want, and a spool on the scale shows its weight right in its card.

<p align="center">
  <img src="docs/img/new-14.webp" width="880" alt="New in 1.5: live in 3D, queue with set times, weighing in the spool's card, choosing an AMS slot on the phone">
</p>

## Design

**A spool is a simple thing. Looking after it should be simple, too.**

Software for 3D printing often starts with a table, and the rest is up to you. PixxelSpool starts with your shelf. We
care about design as much as about features, because it decides whether you like using a tool every day or give up on it
after a week. That is why every part of the interface has one job:

<p align="center">
  <img src="docs/img/design-layers-15.webp" width="880" alt="The four layers of the interface: the shelf holds your colors, the bar keeps your printers close, the card comes when you need it, the light is only where it matters">
</p>

- **The shelf** looks like yours. Every spool has its color and its slot, so you recognize it instead of searching a list.
- **The bar** keeps your printers close, on every page and always in the same place.
- **The card** comes when you need it, with what matters now and one large button for the next step.
- **The light** is only where it matters. The interface stays quiet, so color can mean something: your filament and what
  is running right now.

### Little to read, a lot to see

<p align="center">
  <img src="docs/img/design-bar-15.webp" width="880" alt="The bar up close: the ring shows the print progress, the dots are the colors in the AMS, a tap opens the card where every dot is a spool">
</p>

You see how far a print is and which colors are loaded without opening anything. One tap, and the dots become spools.

### What we go by

- **Easy first.** Put a spool on the reader, and its card opens. No form, no searching. Short films in the setup assistant
  show the first steps.
- **More when you want it.** Queue, costs, orders and printer control are there, but they do not get in your way.
- **You always know where you are.** Things move from where they were to where they belong. If you prefer it still, switch
  on **Reduce motion**.
- **Plain words.** Short sentences instead of codes, and when something goes wrong, what you can do about it.
- **The same everywhere.** Phone, tablet or computer, light or dark, in an accent color of your choice.

<p align="center">
  <img src="docs/img/design-themes-15.webp" width="880" alt="The same storage in dark and light design on a computer, with the printer card on a phone">
</p>

Something takes more taps than it should? For us that is a flaw like any other: [tell us](../../issues/new/choose).

## Features

<p align="center">
  <img src="docs/img/gal-14.webp" width="880" alt="Four screens on a phone: storage, print history, printer card with AMS, statistics">
</p>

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
- **As an integration:** ready-made cards for your dashboard, plus printers, camera, picture of the print,
  spools, storage and queue as entities for automations, with every version. Add
  [pixxelspool-hacs](https://github.com/pixxelhoff/pixxelspool-hacs) in the Marketplace for it.

### And also

A [wireless reader](#wireless-reader) and a [scale](#pixxelscale-neo) to build yourself or an inexpensive [USB
reader](#nfc-readers) · a pixel clock (TC001, TC002) with AWTRIX NG as a display · English, German, Spanish, French and
Dutch · prices in €, $, £, CHF or with a symbol of your own · grams or ounces, °C or °F · password with passkeys ·
nightly backups · light and dark design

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

| Version | In short | Guide |
| --- | --- | --- |
| <a name="home-assistant"></a>**Home Assistant** | Add the repository with the button below, install **PixxelSpool** and open it in the sidebar | [Steps](docs/installation.md#home-assistant) |
| <a name="windows-app"></a>**Windows app** | Download `PixxelSpool-Setup-<version>.exe` from the [releases](../../releases) and run it | [Steps](docs/installation.md#windows-app) |
| <a name="mac-app"></a>**Mac app** | Download `PixxelSpool-<version>-macos.dmg` from the [releases](../../releases) and drag it into Applications | [Steps](docs/installation.md#mac-app) |
| <a name="docker"></a>**Docker** (experimental) | Put [docker-compose.yml](docker-compose.yml) into a folder and run `docker compose up -d` | [Steps](docs/installation.md#docker) |
| <a name="raspberry-pi"></a>**Raspberry Pi** | Raspberry Pi OS Lite (64-bit), then one script with an assistant | [Steps](docs/installation.md#raspberry-pi) |

[![Add repository to Home Assistant](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fpixxelhoff%2Fpixxelspool-ha)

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

A reader is optional, but it is what makes PixxelSpool so easy: put the spool on it, done. To start, an inexpensive USB
reader such as the ACR122U is enough. **[Tested readers, wiring and switches](docs/readers.md)**

### Wireless reader

An ESP32 with a PN532 that you build yourself, with little soldering, compact or with a battery. It works with every
version over Wi-Fi. **[Build page](https://pixxelhoff.github.io/PixxelSpool/reader/)** · [Pairing and
updates](docs/readers.md#wireless-reader)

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

PixxelSpool shows new versions in the bell. Before every update and every night it backs up your data by itself.
**[Updating, going back, backups and data folders](docs/updates.md)** · **[Troubleshooting](docs/updates.md#troubleshooting)**

### Privacy

On its own, PixxelSpool only goes online to look on GitHub for new versions of PixxelSpool and of the printer firmware (can
be turned off) and to load printer error texts from Bambu Lab. Push messages and remote access use the internet when you turn
them on. So that it is known how many
people use PixxelSpool, it asks whether it may count you. Then it downloads a tiny file from GitHub once per version, and
GitHub counts the downloads. Nothing from your storage is sent, and as with every
download GitHub sees the IP address. You can switch it off at any time under **Options › About › Privacy**.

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
