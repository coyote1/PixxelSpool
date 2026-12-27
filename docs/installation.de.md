# Installation

[Zurück zur README](../README.de.md) · [English](installation.md)

## Home Assistant

PixxelSpool läuft als App in Home Assistant OS, öffnet sich in der Seitenleiste und ist Teil der Sicherungen von
Home Assistant.

[![Repository zu Home Assistant hinzufügen](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fpixxelhoff%2Fpixxelspool-ha)

1. Füg das Repository über den Knopf hinzu oder unter **Einstellungen › Apps › App Store › ⋮ › Repositories**:
   `https://github.com/pixxelhoff/pixxelspool-ha`
2. Installier **PixxelSpool**, starte es und öffne es in der Seitenleiste.

Der kabellose Leser spricht mit `http://<dein-home-assistant>:8000`, lass also *Direkter Zugriff im Heimnetz* an und
setz ein App-Kennwort. Ein USB-Leser funktioniert, wenn er am Home-Assistant-Server steckt: Kartenleser werden von selbst
gefunden, für ein PN532-Modul wählst du den Anschluss unter **Optionen › Geräte und Verbindungen › NFC-Leser ›
USB-Leser am Server**. Du ziehst von einer anderen Variante um? **Optionen › System › Sicherung › Zu Home Assistant umziehen**
zeigt dir jeden Schritt. Details: [pixxelspool-ha](https://github.com/pixxelhoff/pixxelspool-ha).

## Windows-App

Lade `PixxelSpool-Setup-<version>.exe` aus den [Releases](https://github.com/pixxelhoff/PixxelSpool/releases) und starte sie (keine Adminrechte nötig).
Die App ist noch nicht signiert: Bei „Der Computer wurde durch Windows geschützt“ klickst du auf **Weitere
Informationen › Trotzdem ausführen**. PixxelSpool läuft mit einem Symbol neben der Uhr und öffnet sich in einem
eigenen Fenster; erlaube private Netzwerke in der Firewall, damit sich Handys verbinden können. USB-Leser mit PC/SC
(z. B. ACR122U) und das PN532-Modul mit USB-C funktionieren ohne zusätzliche Software.

## Mac-App

Lade `PixxelSpool-<version>-macos.dmg` aus den [Releases](https://github.com/pixxelhoff/PixxelSpool/releases) und zieh PixxelSpool in den Ordner
Programme. Die App ist noch nicht von einem registrierten Apple-Entwickler signiert, deshalb erlaubst du den ersten
Start einmal:

- **macOS 14 oder älter:** Rechtsklick auf PixxelSpool › **Öffnen**, dann noch einmal **Öffnen**.
- **macOS 15 oder neuer:** einmal starten, dann **Systemeinstellungen › Datenschutz & Sicherheit › Dennoch öffnen**.
- „Ist beschädigt und kann nicht geöffnet werden“: im Terminal
  `xattr -dr com.apple.quarantine /Applications/PixxelSpool.app` ausführen.

Das ist nach jedem Update wieder nötig. PixxelSpool läuft mit einem Symbol in der Menüleiste; erlaube den Zugriff aufs
lokale Netzwerk (Drucker) und eingehende Verbindungen (Handys).

## Docker

Experimentell und für den Betrieb ohne USB-Leser gedacht (der kabellose Leser funktioniert). Lade
[docker-compose.yml](../docker-compose.yml) in einen Ordner, führ `docker compose up -d` aus und öffne
`http://<adresse>:8000`.

<details>
<summary>Details zu Docker</summary>

- Die Daten liegen in `data` neben `docker-compose.yml` (`/data` im Container).
- Trag in der Compose-Datei deine Zeitzone ein (`TZ`): Uhrzeiten, Ruhezeit und geplante Drucke richten sich danach.
- Die Compose-Datei nutzt das Host-Netzwerk; mit Docker Desktop (Mac/Windows) nimm stattdessen die `ports`-Zeilen
  statt `network_mode: host`.
- Image-Tags: die Version, `latest` für die neueste fertige Version, `beta`, um auch Betas zu bekommen, oder `alpha` für zusätzlich Alpha-Versionen.
- Ein Leser unter Linux (für Bastler): siehe die `devices:`-Zeilen in `docker-compose.yml`. Stopp ein `pcscd` auf dem
  Host und sperr `pn533_usb` für den ACR122U.
- In Docker nicht verfügbar: Computer herunterfahren, Tailscale einrichten, Updates aus der Oberfläche installieren.

</details>

## Raspberry Pi

1. Schreib **Raspberry Pi OS Lite (64-bit)** mit dem [Raspberry Pi Imager](https://www.raspberrypi.com/software/) auf
   die Karte und stell dort Hostname (z. B. `pixxelspool`), Benutzer, WLAN und SSH ein.
2. Schließ den Leser an, starte den Pi, melde dich per SSH an und führ aus:

   ```bash
   sudo apt-get install -y git
   git clone https://github.com/pixxelhoff/pixxelspool.git ~/pixxelspool
   cd ~/pixxelspool && ./install.sh
   ```

Ein Assistent fragt nach Sprache, Leser, Fernzugriff und Port, richtet PixxelSpool als Dienst mit täglicher Sicherung
ein und zeigt am Ende die Adresse und einen QR-Code. Er spricht Deutsch, Englisch und Spanisch, PixxelSpool selbst auch
Französisch und Niederländisch. Mit einem PN532 an I2C einmal `sudo reboot`.

<details>
<summary>Optionen von <code>install.sh</code></summary>

`--lang en|de|es|fr|nl`, `--port 8080` (Standard 80, oder 8000, wenn belegt), `--no-i2c`, `--no-wifi-fix`, `--remote` /
`--no-remote` (Tailscale), `--no-os-updates`, `--plain` (ohne Assistent), `--yes` (Standardwerte, keine Fragen). Das
Protokoll landet in `install.log`. Ein erneuter Aufruf behält Dienstname, Port und Daten. Fahr den Pi unter
**Optionen › System › Raspberry Pi › Ausschalten** herunter, bevor du den Stecker ziehst.

</details>
