# Updates und Sicherungen

[Zurück zur README](../README.de.md) · [English](updates.md)

- **Updates:** PixxelSpool zeigt neue Versionen in der Glocke. **Home Assistant:** **Einstellungen › Apps**.
  **Windows/Mac:** den neuen Download über den alten installieren. **Docker:** `docker compose pull && docker compose up
  -d`. **Pi:** unter **Optionen › Über** (mit Sicherung und Rückweg) oder
  `cd ~/pixxelspool && git fetch && git checkout -B main origin/main && ./install.sh`.
- **Zurück zu einer früheren Version:** **Pi:** unter **Optionen › Über**. **Windows/Mac:** den früheren Download über den
  neuen installieren. **Docker:** ihre Nummer als Tag in `docker-compose.yml` eintragen, z. B. `:1.4.1-beta.3` statt `:latest`.
  Von 1.5 zurück auf 1.4 bleiben deine Daten erhalten. **Home Assistant:** dessen Sicherung von vor dem Update zurückspielen,
  was danach kam, fehlt dann.
- **Sicherungen:** PixxelSpool sichert vor jedem Update und jede Nacht um 3:30 Uhr (30 Tage aufbewahrt, einstellbar).
  **Optionen › System › Sicherung** lädt alles als ZIP herunter (auf Wunsch verschlüsselt) oder spielt eine Sicherung zurück,
  auch für den Umzug auf ein neues Gerät; die **Sicherung im Netzwerk** lädt auf eine SMB-Freigabe oder einen
  FTP/FTPS-Server hoch. Bei FTPS merkt sich PixxelSpool den Server: Antwortet ein anderer, bekommt er weder Kennwort noch
  Sicherung, und du wirst gefragt. Druckarchiv, Druckbilder und gekoppelte Leser sind in diesen Sicherungen nicht enthalten: Nach einem
  Umzug koppelst du die Leser neu.

| Plattform | Datenordner |
| --- | --- |
| Home Assistant | in der App, in den Sicherungen von Home Assistant enthalten |
| Windows-App | `%APPDATA%\PixxelSpool` |
| Mac-App | `~/Library/Application Support/PixxelSpool` |
| Docker | `data` neben `docker-compose.yml` |
| Raspberry Pi | `~/pixxelspool/data` |

## Wenn etwas nicht klappt

| Problem | Lösung |
| --- | --- |
| Seite nicht erreichbar | Gleiches WLAN? Probier die IP-Adresse (zeigt `install.sh` und das Symbol neben der Uhr bzw. in der Menüleiste). Windows/Mac: Firewall, Computer an. |
| `pixxelspool.local` nicht gefunden | Manche WLAN-Systeme benennen den Pi in `pixxelspool-2.local` um; `sudo systemctl restart avahi-daemon` hilft meistens. |
| Nach einem Stromausfall oder mit voller Karte während eines Updates startet PixxelSpool auf dem Pi nicht mehr | Deine Daten sind heil. Ist die Karte voll, erst Platz schaffen. Die frühere Version zurückholen: `cd ~/pixxelspool && for f in .update/old/*; do rm -rf "$(basename "$f")"; done; cp -a .update/old/. . && systemctl --user restart pixxelspool`. Mit git installiert: das Update mit `cd ~/pixxelspool && rm -f .git/index.lock && git checkout -f v1.5.0` abschließen (die Version, auf die aktualisiert wurde), dann neu starten. Bei Updates von 1.5 aus macht PixxelSpool das selbst. |
| PixxelSpool startet nicht mehr, und in `journalctl --user-unit pixxelspool` (Docker: `docker logs pixxelspool`) steht `malformed` oder `not a database` | Die Datenbank ist beschädigt, oft durch eine sterbende Speicherkarte. Setz die neueste nächtliche Sicherung an ihre Stelle, auf dem Pi mit `cd ~/pixxelspool && mv data/inventory.db data/inventory.damaged.db && rm -f data/inventory.db-journal && cp "$(ls data/backups/inventory-????-??-??.db | tail -n 1)" data/inventory.db && systemctl --user restart pixxelspool`. Mit Docker machst du dasselbe mit den Dateien in `data` und startest den Container neu. Tausch danach die Karte. |
| PN532 am Pi nicht gefunden | Schalter auf I2C, nach der Installation neu gestartet? `i2cdetect -y 1` muss `24` zeigen. |
| USB-Leser nicht gefunden | Neu einstecken. Windows: bei Bedarf ACS-Treiber. Pi: `pcsc_scan`. PN532 USB-C: Schalter auf HSU/UART. Home Assistant: Anschluss in den Optionen gewählt? |
| Tag nicht lesbar | Das Bambu-Lab-Logo ruhig auf den Leser halten. Passiert nichts, dreh die Rolle um eine Vierteldrehung. Andere Marken brauchen einen NFC-Aufkleber. |
| Drucker „Nicht erreichbar“ | Eingeschaltet, gleiches Netz, aktuelle IP, aktueller Zugangscode? Dann **Erneut verbinden**. Mac: Zugriff aufs lokale Netzwerk erlauben. |

Protokoll: **Optionen › System › Protokoll** (Geheimnisse geschwärzt), auf dem Pi auch
`journalctl --user-unit pixxelspool -f`.
