# NFC-Leser

[Zurück zur README](../README.de.md) · [English](readers.md)

Bambu-Lab-Rollen tragen seitlich einen MIFARE-Classic-Tag (13,56 MHz), meistens unter dem Logo. Halt diese Stelle an
den Leser. Für den Anfang reicht ein günstiger USB-Leser.

| Leser | Anschluss | Status | Beispiel |
| --- | --- | --- | --- |
| ACS ACR1252U (NFC Reader III) | USB | getestet | [Amazon](https://www.amazon.de/dp/B01KIKBYAG) |
| ACS ACR122U | USB | getestet | [Amazon](https://www.amazon.de/dp/B00GYPIZG6) |
| PN532-Modul mit USB-C („PN532 V2.0 USB-C“) | USB (seriell) | getestet | [Amazon](https://www.amazon.de/dp/B0H3GKGDRG) |
| ACS ACR1552U | USB | sollte gehen | – |
| PN532-Modul V3 (Elechouse, Hailege …) | GPIO (I2C), nur Pi | getestet | – |

Die Links sind Beispiele (Amazon Deutschland) für das, was wir getestet haben, ohne Affiliate-Codes. Nicht geeignet:
Leser, die eine Nummer wie eine Tastatur „tippen“, und 125-kHz-Leser. Du hast einen anderen Leser getestet? Sag uns
in einem Issue Bescheid.

<details>
<summary><b>PN532: Schalter und Verkabelung</b></summary>

**PN532-Modul mit USB-C:** Schalter auf HSU/UART (meist beide OFF). PixxelSpool findet den Anschluss von selbst
(mit der Einstellung `pn532_port` legst du einen fest). In der Home-Assistant-App wählst du den Anschluss stattdessen
in den Optionen.

**PN532-Modul V3 am Pi:** Schalter auf I2C (**1 = ON, 2 = OFF**), vier Jumperkabel Buchse–Buchse, nach der
Installation einmal neu starten.

| PN532 | Raspberry Pi |
| --- | --- |
| VCC | 3,3 V (Pin 1) |
| GND | GND (Pin 6) |
| SDA | GPIO 2 / SDA (Pin 3) |
| SCL | GPIO 3 / SCL (Pin 5) |

</details>

## Kabelloser Leser

Ein ESP32 mit PN532, der den Tag liest und per WLAN an PixxelSpool schickt, mit jeder Variante. Die
[Bauseite](https://pixxelhoff.github.io/PixxelSpool/reader/) bietet drei Bauweisen: **wenig löten**, **kompakt**
(Seeed XIAO ESP32-C3, unsere Empfehlung) oder **mit Akku** als Handleser, jeweils mit Teileliste, Verkabelung und
Druckblatt. Ein bisschen löten musst du immer: Der PN532 kommt ohne angelötete Pins.

Die Firmware installierst du im Browser unter **Optionen › Geräte und Verbindungen › NFC-Leser › Firmware installieren**
(Chrome oder Edge am Computer), dann koppelst du den Leser mit dem 6-stelligen Code aus **Gerät koppeln**. Spätere
Updates kommen per WLAN. Fällt der Leser immer wieder aus, zeigt PixxelSpool „Wackelkontakt“, und der **Kabeltest** auf
der Seite des Lesers piept bei jedem Aussetzer, während du die Kabel bewegst. Details:
[`firmware/esphome-reader`](../firmware/esphome-reader/README.md).
