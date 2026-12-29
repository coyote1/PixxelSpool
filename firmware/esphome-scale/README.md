# Wireless scale – ESPHome version (CYD)

Eine Filamentwaage für PixxelSpool: Rolle auflegen, per NFC-Tag erkennen oder auf dem Display auswählen, wiegen,
speichern. PixxelSpool zieht das Leergewicht der Spule selbst ab, Waage und PixxelSpool zeigen also dasselbe.

Technisch ist die Waage ein WLAN-Leser ([`../esphome-reader`](../esphome-reader)), der zusätzlich wiegt. Sie koppelt
sich genauso und nutzt dieselbe NFC-Komponente (`bambu_pn532`, liest Bambu-Tags und NFC-Sticker).

## Hardware

| Teil | |
|---|---|
| Board | CYD **ESP32-2432S028R** (2,8″, 320 × 240, resistiver Touch, ILI9341) |
| Wägezelle | Wägebalken 3 kg (4 Drähte) |
| ADC | HX711-Modul |
| NFC | PN532 V3, I2C (SW1 **ON**, SW2 OFF) |
| Lautsprecher | optional, 8 Ω, direkt am Lautsprecher-Stecker P4 (SPEAK) des CYD, Verstärker ist auf dem CYD; Lautstärke und „Test beep“ auf der Webseite der Waage |

## Verdrahtung

![Verdrahtung der Waage](wiring.svg)

| Modul | Signal | CYD | Stecker |
|---|---|---|---|
| PN532 | SDA | GPIO 27 | CN1 |
| PN532 | SCL | GPIO 22 | CN1 |
| HX711 | DOUT (rotes Modul: DO/RX) | GPIO 35 | P3 |
| HX711 | SCK (rotes Modul: CK/TX) | GPIO 1 (TX) | P5 (USB-C-CYD; ältere: P1) |
| PN532 + HX711 | VCC | 3V3 | CN1 (aufteilen) |
| PN532 + HX711 | GND | GND | CN1 / P3 |
| USB-C-Buchse außen | VBUS 5 V / GND | VIN / GND | P5 (Buchse mit 5,1-kΩ-CC-Widerständen; nicht gleichzeitig mit dem USB des CYD einstecken) |
| Lautsprecher | 8 Ω | – | P4 (SPEAK), nur einstecken |
| Wägezelle | rot / schwarz / weiß / grün | E+ / E− / A− / A+ | am HX711 |

- **GPIO 21 nicht benutzen**, daran hängt die Hintergrundbeleuchtung.
- **GPIO 35** ist nur ein Eingang. Für DOUT reicht das.
- **GPIO 1** ist der serielle TX-Pin. Der Logger läuft deshalb nur über WLAN (`baud_rate: 0`), und Improv über USB
  entfällt. Flashen per USB geht weiterhin.
- Zeigt die Waage bei mehr Gewicht **weniger** an, tausche A+ und A− an der Wägezelle. Die Aderfarben der Wägezelle
  (rot, schwarz, weiß, grün) sind üblich, aber nicht genormt: Im Zweifel ins Datenblatt der Zelle schauen.
- Andere CYD-Revisionen (USB-C) haben einen anderen Displaychip. Stell dann `display_model` auf
  `ESP32-2432S028-7789` oder `ESP32-2432S028-9342`.

## Bauen und flashen

```
pip install esphome==2026.11.1
esphome run firmware/esphome-scale/pixxelspool-scale-cyd.yaml
```

Beim ersten Start öffnet die Waage das WLAN **„PixxelSpool-Scale“**. Verbinde dich damit und trag dein WLAN ein.

Ohne eigenen Build: Unter *Actions › Wireless scale firmware* gibt es pro Lauf `factory.bin` und `ota.bin`.
Die `factory.bin` kommt beim ersten Mal per USB drauf (https://web.esphome.io, *Connect › Install*). Updates
gehen danach ohne Kabel: Webseite der Waage öffnen (`http://pixxelspool-scale.local` oder ihre IP), unten bei
*OTA Update* die `ota.bin` wählen und hochladen. Die Einstellungen (WLAN, Kopplung, Kalibrierung) bleiben erhalten.

## Einrichten

1. Öffne die Seite der Waage im Browser (`http://<ip-der-waage>/`, die IP steht oben auf dem Display).
2. **Koppeln:** Trag die PixxelSpool-Adresse ein. Dann in PixxelSpool unter *Optionen › NFC-Leser* auf
   *WLAN-Leser koppeln* gehen und den 6-stelligen Code in *Pairing code* eintragen.
3. **Kalibrieren:** Mit leerer Waage *Zero the scale* drücken. Danach ein bekanntes Gewicht auflegen (z. B. eine volle
   Packung oder ein Gewicht aus der Küche), den Wert unter *Calibration weight* eintragen und *Calibrate* drücken.
   Die Werte bleiben über Neustarts und Updates erhalten.

## Bedienung

- **Rolle mit Tag:** auflegen. Die Waage erkennt die Rolle und zeigt sie an.
- **Rolle ohne Tag:** *Rollen* tippen, mit `<` und `>` blättern, oben rechts nach Material filtern und die Kachel
  antippen.
- **Aus PixxelSpool heraus:** Rolle öffnen, *Wiegen* wählen. Sie erscheint auf dem Display der Waage, das Fenster zeigt das
  Gewicht live mit. Schließt du es ohne Gewicht, wartet die Waage nicht mehr auf die Rolle.
- **Automatisch speichern:** Nach jeder Auswahl (Tag, Kachel oder PixxelSpool) speichert die Waage einmal von selbst, sobald
  die Rolle 1,5 s ruhig liegt. Liegt die zuletzt gewogene Rolle noch auf, wartet sie, bis die herunter ist. Nach 3 Minuten
  ohne Rolle vergisst sie die Auswahl. PixxelSpool bietet danach *Rückgängig* an.
- **Null:** setzt die leere Waage auf 0 g.
- **Automatische Null:** Wägezelle und Befestigung kriechen, die leere Waage wandert dadurch über Stunden. Liegt die
  Anzeige 10 s lang ruhig innerhalb von ±30 g, setzt die Waage sie selbst auf 0. Alles unter 30 g zählt also als Drift.
  Weicht die leere Waage weiter ab, drück einmal *Null*. Drift, während eine Rolle aufliegt, wird erst nach dem
  Abnehmen ausgeglichen.
- **Speichern:** schickt das Gewicht von Hand an PixxelSpool, z. B. noch einmal. Das klappt erst, wenn das Gewicht ruhig ist (±2 g).

## Touch passt nicht

Landen Taps an der falschen Stelle, ändere in den `substitutions` die Werte `touch_swap_xy`, `touch_mirror_x` und
`touch_mirror_y`. Die CYD-Revisionen unterscheiden sich hier.

## Schnittstelle

| Aufruf | Zweck |
|---|---|
| `GET /api/wreader/spools?page=1&per=6[&material=PLA][&sort=id]` | eine Seite Rollen und die vorhandenen Materialien |
| `POST /api/wreader/lookup` `{"id": 12}` oder `{"uid", "blocks"}` | eine Rolle per ID oder per Tag finden, ohne etwas zu ändern |
| `POST /api/wreader/weigh` `{"spool_id": 12, "gross_g": 650}` | Bruttogewicht speichern, PixxelSpool zieht das Leergewicht ab |

Dazu kommen `pair` und `hello` wie beim WLAN-Leser. `hello` meldet zusätzlich das Gewicht (`"w": {"g", "steady"}`), die
Antwort bringt eine in PixxelSpool gewählte Rolle (`"pick"`) und wie lange die Waage jede Sekunde melden soll (`"fast"`). Damit
die Rolle sofort erscheint, drückt PixxelSpool dabei *Ask PixxelSpool* auf der Seite der Waage. `tools/dev/fake_cyd_scale.py` spielt eine Waage gegen den
Mock-Server (`tools/dev/mock.sh`).

## Wiegen im Inventur-Abgleich

*Optionen › Lager › Inventur-Abgleich*, Schalter **Angebrochene Rollen mitwiegen**: Die Rolle des jeweiligen Platzes erscheint von selbst auf dem
Display, nach dem Auflegen wird ihr Gewicht gespeichert und sie gilt als da. Ungeöffnete Rollen werden nicht gewogen. Die nächste Rolle geht erst
ans Display, wenn das Gewicht der aufliegenden gespeichert ist. Braucht keine neue Firmware (ab 0.3.0-scale).
