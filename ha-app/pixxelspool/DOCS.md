# PixxelSpool

Filament companion for Bambu Lab printers: storage, NFC tags, AMS sync, print checks and statistics.
This app runs PixxelSpool inside Home Assistant. It opens in the sidebar, connects to Home Assistant by itself and
keeps its data in Home Assistant's backups.

> **Fork build.** This is coyote1's fork of PixxelSpool (CYD scale, spool entities for Home Assistant), built from
> [github.com/coyote1/PixxelSpool](https://github.com/coyote1/PixxelSpool). The original app lives at
> [pixxelhoff/pixxelspool-ha](https://github.com/pixxelhoff/pixxelspool-ha). Don't run both at the same time: both
> use port 8000.

## Installation

1. Add this repository to the app store: **Settings › Apps › App store › ⋮ › Repositories**, then
   `https://github.com/coyote1/PixxelSpool`.
2. Install **PixxelSpool** and start it.
3. Open it from the sidebar (PixxelSpool adds the entry at its first start; you can switch it off on the app's Info
   page) or with **Open web UI**. The setup assistant guides you through storage, printer and reader.

## Opening PixxelSpool

- **Sidebar:** Home Assistant has signed you in already; PixxelSpool asks for no password there (changing or turning
  off the password still asks for the current one). Only administrators see the sidebar entry, but treat PixxelSpool
  as open to everyone who can sign in to Home Assistant.
- **Directly in the home network:** `http://<your-home-assistant>:8000`. The phone, the QR codes on labels and the
  wireless reader use this address. **Set an app password** in PixxelSpool (Options › System › Password): everyone in
  your network can reach port 8000. If you do not need the direct address, switch off *Direct access in the home
  network* in the app's configuration; PixxelSpool then only opens in the sidebar.
- **On the go:** through Home Assistant (the companion app or your remote access). PixxelSpool's own remote access
  (Tailscale) is not available in the app.

Port 8000 is fixed. It must be free on your Home Assistant machine. If another service already uses
it, PixxelSpool does not start and tells you so in Home Assistant's notifications and in the app's log: stop that service
or give it another port.

## Sidebar icon

Under **Settings › Apps › PixxelSpool › Configuration** you can enter another icon in *Sidebar icon*, e.g.
`mdi:printer-3d`, and restart the app. Empty brings the standard back.

Home Assistant only takes icons from its own collection there, not a picture from an app. The PixxelSpool mark in one
color therefore needs a small file:

1. Save [pixxelspool-icon.js](https://raw.githubusercontent.com/pixxelhoff/pixxelspool-ha/main/sidebar-icon/pixxelspool-icon.js)
   in Home Assistant as `/config/www/pixxelspool-icon.js`.
2. Add it to `configuration.yaml` (if `frontend:` is already there, only add the missing lines):

   ```yaml
   frontend:
     extra_module_url:
       - /local/pixxelspool-icon.js
   ```

3. Restart Home Assistant, then enter `pixxelspool:logo` as the sidebar icon and restart PixxelSpool.

## Printer

The app uses the host network, so PixxelSpool finds your printers in the home network like on any other computer.
Connect them under Options › Devices and connections › Printer.

## NFC reader

In Home Assistant, the **wireless reader** is the way to go: it sits where your spools are. Pair it under Options ›
Devices and connections › NFC reader. It talks to the direct address on port 8000, so *Direct access* must stay on.

If your Home Assistant server stands right by your spools, a reader on a USB cable works too, plugged into the server.
Card readers such as the ACR122U are found by themselves. For a PN532 board with USB, choose its port under Options ›
Devices and connections › NFC reader › *USB reader on the server*. Zigbee and Thread sticks are not listed there, and
PixxelSpool never searches the ports by itself. Is Home Assistant a virtual machine? Pass the reader through to it
first, like a Zigbee stick.

Without a reader, the AMS of your printer can read Bambu Lab spools too.

## Home Assistant sensors

PixxelSpool reads temperature and humidity sensors for your storage straight from Home Assistant: no address and no
token to enter. Assign them under Options › Devices and connections › Home Assistant.

The app asks for `homeassistant_api`. That access is wide (like an administrator token). PixxelSpool uses it to
read sensor states and the country settings, to set the sidebar icon if you choose one, to send
messages to the phones you choose, and to show a notification when it can't start.

## Messages on your phone

PixxelSpool can send its notifications (print finished, printer errors, spool almost empty …) to the Home Assistant app on
your phone: Options › Push notifications › *Through the Home Assistant app*, switch on your phone. Nothing is sent until you
do. Which messages are sent is set on the same page. A tap opens PixxelSpool in Home Assistant.

## Moving from a Raspberry Pi, Mac, Windows or Docker

1. Check that it fits: in the app the wireless reader is the way to go. A reader on a USB cable only works when it is
   plugged into the Home Assistant server.
2. In your current PixxelSpool: Options › System › Backup, switch on *Include credentials* (printer connection) and
   choose a password, then **Download backup**.
3. Install the app and open it. On the first page of the setup assistant tap **Restore from a backup** and pick the file
   (later: Options › System › Backup › Restore). It replaces what is in the app at that moment.
4. Switch off the old PixxelSpool, so that two don't run side by side.
5. The address is a new one: pair the wireless reader again, print labels with QR codes again and set the app password
   again.

## Backups

Home Assistant backups include PixxelSpool's data. PixxelSpool stops for a few seconds while its part of the backup is
made, so the database is saved whole, and starts again by itself. PixxelSpool's own nightly backups stay as they are.
The print archive (the kept print files) stays out of them unless you switch on *In Home Assistant backups* under
Options › Printer › Print archive: it can make every backup a few GB bigger.

## Updates

New versions come through Home Assistant (Settings › Apps). PixxelSpool's own update function is switched off in
the app.

## Forgotten password

In Home Assistant open **Settings › Apps › PixxelSpool › Configuration**, switch on *Reset password* and restart the
app. The password is removed, your data stays as it is, and the option switches itself off again.
