<p align="center">
  <img src="docs/img/hero-14.webp" width="880" alt="PixxelSpool: Jede Rolle hat ihren Platz">
</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-AGPL--3.0-1f6feb" alt="Lizenz AGPL-3.0"></a>
  <a href="../../releases"><img src="https://img.shields.io/badge/version-1.5-d81b78" alt="Version 1.5"></a>
  <img src="https://img.shields.io/badge/runs_on-Home_Assistant_·_Windows_·_Mac_·_Docker_·_Raspberry_Pi-1d1d1b" alt="Home Assistant, Windows, Mac, Docker, Raspberry Pi">
  <img src="https://img.shields.io/badge/languages-EN_·_DE_·_ES_·_FR_·_NL-6b6a65" alt="Englisch, Deutsch, Spanisch, Französisch, Niederländisch">
</p>

<p align="center">
  <a href="README.md">English</a> · <b>Deutsch</b>
</p>

PixxelSpool behält die Filamentrollen für deine Bambu-Lab-Drucker im Blick. Leg eine Rolle auf den NFC-Leser oder ins
AMS, und PixxelSpool zeigt dir, was es ist, wo sie hingehört und wie viel noch drauf ist. Es läuft auf deiner eigenen
Hardware, öffnet sich in jedem Browser und braucht kein Konto und keine Cloud.

<p align="center">
  <a href="#design">Design</a> ·
  <a href="#funktionen">Funktionen</a> ·
  <a href="#welche-variante-passt-zu-dir">Variante wählen</a> ·
  <a href="#installation">Installation</a> ·
  <a href="#erste-schritte">Erste Schritte</a> ·
  <a href="#nfc-leser">NFC-Leser</a> ·
  <a href="#updates-und-sicherungen">Updates</a> ·
  <a href="CHANGELOG.de.md">Changelog</a>
</p>

> [!NOTE]
> **PixxelSpool 1.5 ist da.** Alle Änderungen stehen im [Changelog](CHANGELOG.de.md). Stimmt etwas nicht,
> [melde es bitte](../../issues/new/choose).

**Neu in 1.5:** Drucker, AMS und Leser stehen immer an derselben Stelle. Der laufende Druck wächst live in 3D, Drucke
starten zur Wunschzeit, und eine Rolle auf der Waage zeigt ihr Gewicht gleich in ihrer Karte.

<p align="center">
  <img src="docs/img/new-14.webp" width="880" alt="Neu in 1.5: Live in 3D, Warteschlange mit Wunschzeit, Wiegen in der Rollenkarte, AMS-Platz am Handy wählen">
</p>

## Design

**Eine Rolle ist eine einfache Sache. Sich um sie zu kümmern, sollte es auch sein.**

Software rund um den 3D-Druck beginnt oft mit einer Tabelle, und der Rest bleibt dir überlassen. PixxelSpool beginnt mit
deinem Regal. Design ist uns genauso wichtig wie die Funktionen, denn es entscheidet, ob du ein Werkzeug jeden Tag gern
benutzt oder nach einer Woche aufgibst. Deshalb hat jeder Teil der Oberfläche genau eine Aufgabe:

<p align="center">
  <img src="docs/img/design-layers-15.webp" width="880" alt="Die vier Ebenen der Oberfläche: Das Regal zeigt deine Farben, die Leiste hält deine Drucker in der Nähe, die Karte kommt, wenn du sie brauchst, Licht ist nur da, wo es zählt">
</p>

- **Das Regal** sieht aus wie deins. Jede Rolle hat ihre Farbe und ihren Platz, du erkennst sie, statt in einer Liste zu
  suchen.
- **Die Leiste** hält deine Drucker in der Nähe, auf jeder Seite und immer an derselben Stelle.
- **Die Karte** kommt, wenn du sie brauchst, mit dem, was gerade zählt, und einem großen Knopf für den nächsten Schritt.
- **Das Licht** ist nur da, wo es zählt. Die Oberfläche bleibt ruhig, damit Farbe etwas bedeutet: dein Filament und das,
  was gerade läuft.

### Wenig lesen, viel sehen

<p align="center">
  <img src="docs/img/design-bar-15.webp" width="880" alt="Die Leiste aus der Nähe: Der Ring zeigt den Fortschritt, die Punkte sind die Farben im AMS, ein Tipp öffnet die Karte, in der jeder Punkt eine Rolle ist">
</p>

Wie weit ein Druck ist und welche Farben geladen sind, siehst du, ohne etwas zu öffnen. Ein Tipp, und aus den Punkten
werden Rollen.

### Woran wir uns halten

- **Erst das Einfache.** Leg eine Rolle auf den Leser, und ihre Karte geht auf. Kein Formular, kein Suchen. Die ersten
  Schritte zeigen kurze Filme im Einrichtungsassistenten.
- **Mehr, wenn du willst.** Warteschlange, Kosten, Bestellungen und Druckersteuerung sind da, stehen dir aber nicht im Weg.
- **Du weißt immer, wo du bist.** Dinge bewegen sich von dort, wo sie waren, dorthin, wo sie hingehören. Magst du es
  lieber still, schaltest du **Bewegung reduzieren** ein.
- **Klare Worte.** Kurze Sätze statt Codes, und wenn etwas schiefgeht, was du tun kannst.
- **Überall gleich.** Handy, Tablet oder Computer, hell oder dunkel, in einer Akzentfarbe deiner Wahl.

<p align="center">
  <img src="docs/img/design-themes-15.webp" width="880" alt="Dasselbe Lager im dunklen und hellen Design am Computer, dazu die Druckerkarte am Handy">
</p>

Etwas braucht mehr Tipps, als es müsste? Für uns ist das ein Fehler wie jeder andere: [Sag uns Bescheid](../../issues/new/choose).

## Funktionen

<p align="center">
  <img src="docs/img/gal-14.webp" width="880" alt="Vier Ansichten am Handy: Lager, Druckverlauf, Druckerkarte mit AMS, Statistik">
</p>

| | |
| --- | --- |
| **[Lager](#lager)** | Jede Rolle hat ihren Platz: scannen, einlagern, aufräumen, Inventur |
| **[Drucker und AMS](#drucker-und-ams)** | Status, Kamera, Live-Druck in 3D und Steuerung für einen oder mehrere Bambu-Lab-Drucker |
| **[Drucken](#drucken)** | Druckarchiv mit 3D-Ansicht, erneut drucken, Warteschlange mit Wunschzeit, 3MF prüfen |
| **[Einkauf](#einkauf)** | Einkaufsliste, Bestellungen, Rechnungen, Lieferanten, Ersatzteile, Budget |
| **[Statistik und Kosten](#statistik-und-kosten)** | Verbrauch, Filament- und Stromkosten, Projekte, Reichweite |
| **[Home Assistant](#mit-home-assistant)** | App in der Seitenleiste und Integration für Dashboards und Automationen |

### Lager

- **Rollen erkennen:** Material, Farbe und Seriennummer kommen vom Bambu-Lab-Tag. Für andere Marken legst du eigene
  Linien an, auch mehrfarbig, und klebst einen günstigen NFC-Aufkleber auf die Rolle.
- **Mit dem Handy antippen:** Beim Verknüpfen schreibt der Leser einen Link auf den Aufkleber. Hältst du im Heimnetz dein
  Handy daran, öffnet sich die Rolle groß, mit Rest, Platz und **AMS zuweisen**. Der QR-Code auf dem Etikett kann das auch.
- **Dein Lager in Bildern:** Schränke, Regale, Stangen und Boxen mit festen und gesperrten Plätzen, Material pro Lager
  und einer Reserve für Ersatzrollen und selten genutzte Farben.
- **Aufräumen:** Ordnung wählen, vorher sehen, wie das Lager danach aussieht, dann Schritt für Schritt umräumen.
- **Viele Rollen aufnehmen und Inventur-Abgleich:** alle auf einmal scannen oder Platz für Platz prüfen, ob alles
  dort liegt, wo es soll.
- **Restmenge:** aus dem AMS oder genauer nach Gewicht. Nach dem Wiegen zieht PixxelSpool jeden Druck davon ab.
- **Reste verwerten:** Bei einer Rolle mit wenig Rest siehst du, für welche Drucke aus deinem Archiv sie noch reicht, dazu
  kleine Teile zum Drucken als STL-Dateien.
- **Trocknen und Etiketten:** Erinnerungen für Dosen, Trockenboxen und Vakuumbeutel, dazu Etiketten mit QR-Code.

### Drucker und AMS

- **Immer im Blick:** Am Computer und Tablet zeigt eine schmale Leiste links Fortschritt und Farben jedes Druckers. Ein
  Klick öffnet eine kleine Karte, der Knopf oben klappt die ganze Spalte auf. Am Handy liegt die Leiste unten, über dem
  Menü.
- **Alles auf einer Karte:** Fortschritt, Restzeit, Kamera, Licht, Temperaturen und das AMS mit Restmenge und
  Luftfeuchte, dazu Track Switch, Hotend-Halter und Düse, wo der Drucker sie hat. Direkt über dein Heimnetz, ohne Cloud.
- **Live in 3D:** Der laufende Druck wächst Schicht für Schicht in seinen Farben, sobald seine Datei im Druckarchiv liegt.
- **Kamera:** als großes Bild mit Zoom oder am Computer und Tablet als Bild-in-Bild, das auf jeder Seite vorn bleibt.
- **Reicht das Filament?** PixxelSpool sagt es vor dem Start und nennt den Platz einer Ersatzrolle.
- **[PixxelScale neo](#pixxelscale-neo):** der Rollenhalter zum Selberbauen, der die externe Spule liest und wiegt.
- **Zurück an den Platz:** Eine Rolle, die du aus dem AMS nimmst, findet wieder nach Hause.
- **Meldungen** in der App und als Push-Nachricht, auf Wunsch auch, wenn das Bett abgekühlt ist. Was dich nicht stört,
  schaltest du einzeln aus.
- **Neue Drucker-Firmware:** PixxelSpool sagt dir, wenn es eine gibt. Installiert wird sie am Drucker oder in Bambu Studio.

#### Erweiterte Steuerung

Zusehen, Kamera, AMS und Licht gehen immer. Mit der erweiterten Steuerung bedienst du den Drucker auch, ohne Cloud und
ohne Konto:

- anhalten, fortsetzen, abbrechen und einzelne Objekte überspringen
- Geschwindigkeit, Temperaturen, Lüfter, Achsen und Bett, Kalibrierung
- Filament laden und entladen, im AMS trocknen
- aus dem Archiv erneut drucken und Drucke aus der Warteschlange starten

Dafür braucht der Drucker den LAN-Modus mit Entwicklermodus, auf eigene Gefahr, und PixxelSpool ein
[Kennwort](#erste-schritte). Die Handy-App und die Cloud von Bambu Lab funktionieren mit diesem Drucker dann nicht mehr, bis
du beide Modi wieder ausschaltest. In Bambu Studio verbindest du ihn einmal neu, mit IP-Adresse und Zugangscode. Unter
**Optionen › Geräte und Verbindungen › Erweiterte Steuerung** führt dich PixxelSpool durch jeden Schritt.

### Drucken

- **Druckarchiv:** jeder Druck mit Bild, Verbrauch und Kosten, dazu seine Datei. Als 3D-Modell ansehen, drehen und
  Schicht für Schicht durchgehen, in der Farbe, in der wirklich gedruckt wurde. Mit Sternen und Schlagwörtern findest du
  Drucke wieder. Die Dateien dürfen zusammen 5 GB belegen, das lässt sich ändern.
- **Erneut drucken:** Drucker, Platte und AMS-Platz für jedes Filament wählen und starten (mit
  [erweiterter Steuerung](#erweiterte-steuerung)). Sonst lädst du die Datei herunter und öffnest sie in Bambu Studio.
- **Warteschlange:** Drucke sammeln und der Reihe nach starten (mit erweiterter Steuerung). Aus Bambu Studio schickst du
  sie über den virtuellen Drucker direkt dorthin (Alpha).
- **Zur Wunschzeit:** Ein Druck aus der Warteschlange startet von selbst, wann du willst. Auf Wunsch trocknet das AMS vorher
  sein Filament. Du bestätigst beim Planen, dass die Druckplatte leer ist. PixxelSpool prüft
  vorher, ob das Filament passt und reicht, und schreibt dir, solange du noch etwas richten kannst.
- **Zeitraffer:** die Videos von den SD-Karten und USB-Sticks deiner Drucker direkt in PixxelSpool ansehen, beim
  passenden Druck, mit Zoom, Tempo und Download.
- **3MF prüfen:** vor dem Drucken sehen, ob alle Farben da sind, was der Druck kostet und wie lange er dauert.

### Einkauf

- **Einkaufsliste** mit Mindestbestand, **Bestellungen** mit Preisen, Versand, Credits und Paketverfolgung.
- **Rechnungsimport:** Zieh die PDF deiner Bambu-Lab-Rechnung hinein, und jede Rolle bekommt ihren echten Preis. Ist sie in
  einer anderen Währung als deiner, fragt PixxelSpool, was abgebucht wurde, und rechnet die Preise um. Auch Käufe aus
  anderen Shops und ihre Belege haben hier ihren Platz.
- **Lieferung scannen:** Jede gescannte Rolle kommt auf ihren Platz, auf Wunsch ohne einen Tipp.
- **Lieferanten, Reklamationen, Ersatzteile** mit Lebensdauer und ein **Monatsbudget**.
- **Belege eines Jahres** als ZIP mit Tabelle.

### Statistik und Kosten

- **Verbrauch und Kosten** pro Monat, Drucker und Projekt, Lagerwert, Preisverlauf und wie lange dein Bestand reicht.
- **Strom** für Drucke und fürs Trocknen im AMS, je Monat mit kWh und Kosten, mit einer messenden Steckdose in Home
  Assistant.

### Mit Home Assistant

- **Als App:** PixxelSpool in der Seitenleiste und in den Sicherungen von Home Assistant, mit Klimasensoren für dein
  Lager und Nachrichten über die Home-Assistant-App auf deinem Handy. Eine Rolle aus dem AMS bestätigst du direkt in der
  Nachricht als zurückgelegt.
- **Als Integration:** fertige Karten fürs Dashboard, dazu Drucker, Kamera, Bild des Drucks, Rollen, Lager und
  Warteschlange als Entitäten für Automationen, mit jeder Variante. Füg dafür
  [pixxelspool-hacs](https://github.com/pixxelhoff/pixxelspool-hacs) im Marketplace hinzu.

### Außerdem

[Kabelloser Leser](#kabelloser-leser) und [Waage](#pixxelscale-neo) zum Selberbauen oder günstiger [USB-Leser](#nfc-leser) · Pixeluhr
(TC001, TC002) mit AWTRIX NG als Anzeige · Englisch, Deutsch, Spanisch, Französisch und Niederländisch · Preise in €, $,
£, CHF oder mit eigenem Symbol · Gramm oder Unzen, °C oder °F · Kennwort mit Passkeys · nächtliche Sicherungen · helles
und dunkles Design

## Welche Variante passt zu dir?

Alle Varianten haben dieselbe Oberfläche und dieselben Funktionen. Sie unterscheiden sich darin, worauf sie laufen,
welche Leser sie unterstützen und ob sie immer an sind.

| Variante | Am besten für | Hardware |
| --- | --- | --- |
| **[Home Assistant](#home-assistant)** | Immer an, in der Seitenleiste und den Sicherungen deines Home Assistant | Home Assistant OS (amd64 oder arm64), kabelloser Leser oder USB-Leser am Server |
| **[Windows-App](#windows-app)** | Ausprobieren auf dem PC, den du schon hast | Windows 10/11 (64 Bit), USB- oder kabelloser Leser |
| **[Mac-App](#mac-app)** | Ausprobieren auf dem Mac, den du schon hast | Apple Silicon (M1 oder neuer), macOS 12 oder neuer, USB- oder kabelloser Leser |
| **[Docker](#docker)** | Immer an, auf deinem eigenen Server oder NAS | Linux-Server oder NAS (amd64 oder arm64), kabelloser Leser |
| **[Raspberry Pi](#raspberry-pi)** | Immer an ohne Home Assistant, als kleines Gerät neben dem Drucker | Raspberry Pi 4 oder 5 (1 GB reicht), 32-GB-microSD-Karte, USB- oder kabelloser Leser |

**Unsere Empfehlung:** Hast du Home Assistant, nimm gleich die App dort. Sie ist immer an, und wenn du Home Assistant
unterwegs erreichst, dann auch PixxelSpool. Zum Ausprobieren reichen die Windows- oder Mac-App und ein günstiger
USB-Leser; deine Daten nimmst du später mit einer [Sicherung](#updates-und-sicherungen) mit. Push-Nachrichten, geplante
Drucke, das Erfassen jedes Drucks und die nächtliche Sicherung brauchen eine Variante, die immer an ist.

| | Home Assistant | Windows | Mac | Docker | Raspberry Pi |
| --- | :---: | :---: | :---: | :---: | :---: |
| Immer an | ja | solange der PC läuft | solange der Mac wach ist | ja | ja |
| Kabelloser Leser | ja | ja | ja | ja | ja |
| USB-Leser | am Server | ja | ja | für Bastler | ja |
| PN532 an den Pins (I2C) | – | – | – | – | ja |
| Updates | in Home Assistant | Download | Download | `docker compose` | in PixxelSpool |
| Fernzugriff | über Home Assistant | Tailscale | Tailscale | Tailscale auf dem Host | Tailscale |

Ein Leser ist kein Muss: Das AMS erkennt Bambu-Lab-Rollen, und Rollen lassen sich auch von Hand anlegen. Auf Handy
und Tablet reicht ein aktueller Browser; auf dem iPhone startet PixxelSpool wie eine App, wenn du es in Safari über
**Teilen › Zum Home-Bildschirm** hinzufügst.

## Installation

| Variante | Kurz gesagt | Anleitung |
| --- | --- | --- |
| <a name="home-assistant"></a>**Home Assistant** | Repository über den Knopf unten hinzufügen, **PixxelSpool** installieren und in der Seitenleiste öffnen | [Schritte](docs/installation.de.md#home-assistant) |
| <a name="windows-app"></a>**Windows-App** | `PixxelSpool-Setup-<version>.exe` aus den [Releases](../../releases) laden und starten | [Schritte](docs/installation.de.md#windows-app) |
| <a name="mac-app"></a>**Mac-App** | `PixxelSpool-<version>-macos.dmg` aus den [Releases](../../releases) laden und in den Ordner Programme ziehen | [Schritte](docs/installation.de.md#mac-app) |
| <a name="docker"></a>**Docker** (experimentell) | [docker-compose.yml](docker-compose.yml) in einen Ordner legen und `docker compose up -d` ausführen | [Schritte](docs/installation.de.md#docker) |
| <a name="raspberry-pi"></a>**Raspberry Pi** | Raspberry Pi OS Lite (64-bit), danach ein Skript mit Assistent | [Schritte](docs/installation.de.md#raspberry-pi) |

[![Repository zu Home Assistant hinzufügen](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fpixxelhoff%2Fpixxelspool-ha)

## Erste Schritte

1. **PixxelSpool öffnen.** In Home Assistant nimmst du die Seitenleiste. Die Windows- und die Mac-App öffnen sich von
   selbst und zeigen die Adresse für dein Handy. Mit Docker `http://<adresse>:8000`, auf dem Pi
   `http://pixxelspool.local` (dein Hostname; mit `:8000`, falls Port 80 belegt war).
2. **Dem Einrichtungsassistenten folgen:** Sprache und Land, dein Lager, der Drucker (IP-Adresse, Seriennummer und
   Zugangscode vom Display des Druckers), der Leser und, wenn du magst, Kennwort, erweiterte Steuerung und dein Handy.
3. **Rollen aufnehmen:** Im Lager unter **Ordnen › Viele Rollen aufnehmen** scannst du alle auf einmal, oder du legst
   neue Rollen einzeln auf den Leser. Du führst deine Rollen schon in einem anderen Programm? Dann nimm
   **Optionen › Lager › Aus anderem Programm importieren**.
4. **Später:** Ein **Inventur-Abgleich** ab und zu zeigt, ob alles dort liegt, wo PixxelSpool es vermutet.

**Rollen anderer Marken:** Leg die Linie unter **Optionen › Lager › Eigene Marken** an und füg Rollen unter **Optionen ›
Lager › Rolle manuell hinzufügen** hinzu. Mit einem günstigen NFC-Aufkleber (NTAG213, 215 oder 216) erkennt der Leser
sie wie eine Bambu-Rolle: Kleb ihn auf und tipp in der Rolle auf **NFC-Aufkleber**. Für den Link fürs Handy brauchen der
kabellose Leser mindestens Firmware 0.5.7 und die PixxelScale neo 0.9.4.

**Kennwort, Fernzugriff und Push-Nachrichten**

- **Kennwort** (**Optionen › System › Kennwort**, nötig für die erweiterte Steuerung): Jedes Gerät bleibt 30 Tage
  angemeldet, ein Wiederherstellungscode wird einmal angezeigt, und über die HTTPS-Adresse kannst du Passkeys
  hinzufügen. Vergessen? Home Assistant: in der Konfiguration der App, Windows/Mac: Symbol neben der Uhr bzw. in der
  Menüleiste › **Kennwort zurücksetzen**, Pi: `cd ~/pixxelspool && .venv/bin/python -m filament_tool.auth reset`,
  Docker: `docker exec pixxelspool python -m filament_tool.auth reset`.
- **Fernzugriff:** in Home Assistant über Home Assistant. Sonst über [Tailscale](https://tailscale.com): Installier es
  dort, wo PixxelSpool läuft (Pi: `./install.sh --remote`), schalt es unter **Optionen › System › Fernzugriff** ein und
  öffne die angezeigte `https://….ts.net`-Adresse auf dem Handy. Leite nie einen Port zu PixxelSpool weiter, und setz
  ein Kennwort.
- **Push-Nachrichten** (**Optionen › Hinweise › Push-Nachrichten**): mit verbundenem Home Assistant über die
  Home-Assistant-App auf deinem Handy. Oder öffne PixxelSpool auf dem Handy über die HTTPS-Adresse und schalte sie dort
  ein (Ende-zu-Ende-verschlüsselt).

## NFC-Leser

Ein Leser ist kein Muss, aber mit ihm wird PixxelSpool erst richtig einfach: Rolle drauflegen, fertig. Für den Anfang
reicht ein günstiger USB-Leser wie der ACR122U. **[Getestete Leser, Verkabelung und Schalter](docs/readers.de.md)**

<a name="funkleser"></a>

### Kabelloser Leser

Ein ESP32 mit PN532 zum Selberbauen, mit wenig Löten, kompakt oder mit Akku. Er funktioniert per WLAN mit jeder
Variante. **[Bauseite](https://pixxelhoff.github.io/PixxelSpool/reader/)** · [Koppeln und
Updates](docs/readers.de.md#kabelloser-leser)

### PixxelScale neo

<p align="center">
  <img src="docs/img/scale-14.webp" width="760" alt="PixxelScale neo auf dem Tischständer, mit und ohne Rolle">
</p>

Ein Rollenhalter zum Selberdrucken mit Wägezelle und NFC-Leser. Häng die externe Spule deines Druckers daran: PixxelSpool
erkennt sie am Tag, öffnet ihre Karte und zeigt darin live das Gewicht, den Rest und den Unterschied zu vorher. Bleibt die
Rolle hängen, stimmt die Restmenge nach jedem Druck. Willst du nur kurz wiegen, nimmst du sie gleich wieder ab.

Es gibt sie als Tischständer und für die Wand, die Druckdateien liegen auf [MakerWorld](https://makerworld.com/en/models/3860877). Der Halter für die
H2-Reihe kommt noch, weitere Drucker von Bambu Lab folgen nach und nach.

Auf der [Bauseite](https://pixxelhoff.github.io/PixxelSpool/reader/#device=scale) findest du Teileliste, Kabelplan, Zusammenbau
und die Firmware. Nach dem Koppeln führt dich PixxelSpool durch Tarieren und Kalibrieren; als Gewicht reicht eine
ungeöffnete 1-kg-Packung Zucker oder Mehl.

## Updates und Sicherungen

Neue Versionen zeigt PixxelSpool in der Glocke. Vor jedem Update und jede Nacht sichert es deine Daten von selbst.
**[Aktualisieren, Rückweg, Sicherungen und Datenordner](docs/updates.de.md)** · **[Wenn etwas nicht
klappt](docs/updates.de.md#wenn-etwas-nicht-klappt)**

### Datenschutz

Von selbst geht PixxelSpool nur online, um auf GitHub nach neuen Versionen von PixxelSpool und der Drucker-Firmware zu
sehen (abschaltbar) und um Fehlertexte der Drucker von Bambu Lab zu laden. Push-Nachrichten und Fernzugriff nutzen das
Internet, wenn du sie einschaltest. Damit bekannt ist, wie viele PixxelSpool nutzen, fragt es dich, ob es dich mitzählen darf.
Dann lädt es einmal pro Version eine winzige Datei von GitHub, und GitHub zählt die Downloads. Aus deinem Lager wird nichts
gesendet, GitHub sieht wie bei jedem Download die IP-Adresse. Abschalten kannst du es jederzeit unter
**Optionen › Über › Datenschutz**.

## Für Entwickler

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
FILAMENT_MOCK=1 .venv/bin/python run.py      # ohne Leser und Drucker, http://localhost:8000
```

Starlette-Backend in `filament_tool/`, schlichtes HTML/JS/CSS in `filament_tool/static/` (kein Build-Schritt),
Übersetzungen in `filament_tool/locales/`. Siehe [CONTRIBUTING.md](CONTRIBUTING.md).

**Du willst etwas ändern oder ergänzen?** PixxelSpool entwickelt sich noch schnell. Am besten
[fragst du kurz nach](https://github.com/pixxelhoff/pixxelspool/discussions), bevor du loslegst: Vielleicht ist es schon in
Arbeit. Eigene Versionen, die du veröffentlichst, brauchen einen eigenen Namen und ein eigenes Logo, siehe [NOTICE](NOTICE).

## Unterstützung und Kontakt

PixxelSpool ist kostenlos. Wenn es dir hilft, kannst du es über [GitHub Sponsors](https://github.com/sponsors/pixxelhoff)
oder [Ko-fi](https://ko-fi.com/pixxelhoff) unterstützen. Unterstützer werden im
[Supporters-Thread](https://github.com/pixxelhoff/PixxelSpool/discussions/5) bedankt.

Fehler: [Fehler melden](https://github.com/pixxelhoff/pixxelspool/issues/new?template=bug_report.yml) oder **Optionen › Über ›
Fehler melden**, auch Fehler in Übersetzungen. Wünsche: Schau in die
[Wunschliste](https://github.com/pixxelhoff/pixxelspool/issues?q=is%3Aissue%20is%3Aopen%20label%3A%22feature%20request%22%20sort%3Areactions-%2B1-desc)
und gib dem einen Daumen hoch, was du auch haben willst, oder [wünsch dir eine Funktion](https://github.com/pixxelhoff/pixxelspool/issues/new?template=feature_request.yml).
Alles andere: [contact@pixxelhoff.com](mailto:contact@pixxelhoff.com). Sicherheitslücken bitte vertraulich, siehe [SECURITY.md](SECURITY.md).

## Lizenz und Haftungsausschluss

Copyright (C) 2026 pixxelhoff. Veröffentlicht unter der [GNU Affero General Public License v3.0](LICENSE). Die Namen
„PixxelSpool“ und „pixxelhoff“ und ihre Logos sind nicht von der Lizenz abgedeckt, siehe [NOTICE](NOTICE).

PixxelSpool ist ein unabhängiges Hobbyprojekt, nicht mit Bambu Lab verbunden und nicht von Bambu Lab unterstützt.
„Bambu Lab“ und die Namen seiner Geräte und Filamente sind Marken oder Bezeichnungen ihrer Inhaber und beschreiben nur
die Kompatibilität. PixxelSpool verändert Bambu-Tags nie, es liest sie nur. Auf NFC-Aufkleber,
die du verknüpfst, schreibt es nur einen Link. Nutzung auf eigene Gefahr.
Schlüsselableitung und Tag-Aufbau basieren auf dem
[RFID Tag Guide der Bambu Research Group](https://github.com/Bambu-Research-Group/RFID-Tag-Guide).
