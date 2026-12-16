# CYD-Blende für das SpoolmanScale-Gehäuse

Ersetzt im Teil *housing NFC reader left* der [SpoolmanScale](https://makerworld.com/de/models/2713675-spoolmanscale)
die Halterung des WT32-SC01 Plus durch das CYD (ESP32-2432S028R). Das Gehäuse bleibt unverändert.

- `cyd_blende.stl`: drucken mit der **Sichtseite aufs Bett**, ohne Stützen (keine Fläche flacher als 45°). Elefantenfuß-Kompensation im Slicer an (~0,15 mm): nur 0,15 mm Luft in der Tasche.
- `cyd_blende.step`: zum Weiterbearbeiten im CAD.
- `cyd_bezel.py`: Quelle (CadQuery), alle Maße als Parameter oben.

Einbaulage: Steckerkante (CN1, P3) nach hinten zum hohen Ende der Schräge, USB-Ende zur Seite mit der hohen Lasche.

Das Gehäuse bleibt unverändert. Passen die Stecker von CN1/P3 nicht, wird von Hand ein Schlitz von ca. 32 × 6,5 mm in die hintere Schachtwand direkt unter der Platine geschnitten (ca. 49,5–81,5 mm vom USB-Ende der Platine). `housing_notches.py` zeigt die Lage nur als Referenz.
Der 4-polige Stecker am USB-Ende (VIN, TX, GND) passt nicht in den Schacht: Kabel dort anlöten.

Montage: CYD mit 4 × **M3 × 6 selbstschneidend** von hinten an die Blende schrauben, dann die Blende von vorne in die
schräge Tasche drücken. Sie rastet in die 8 kleinen Nasen der Tasche ein und schließt bündig ab.

Die Maße des CYD stammen aus Datenblättern (Platine 86 × 50, Löcher 78,5 × 42,1 nachgemessen, Displaymodul 70 × 50, Glas 4,0 über der Platine, sichtbarer Bildbereich 59 × 44, nachgemessen: 16 mm bis zur kurzen Kante auf der USB-Seite, 11 mm bis zur anderen). Das
Fenster ist 60 × 45 (0,5 mm Luft pro Seite) und sitzt 2,5 mm vom USB-Ende weg versetzt.

`cyd_blende_eingebaut.step` / `.stl`: die Blende schon an ihrem Platz, in den Koordinaten der Gehäuse-STL
(*housing NFC reader left*, so wie sie von MakerWorld kommt). Beide Dateien am Ursprung importieren, dann sitzt die
Blende in der Tasche. `assemble.py` rechnet diese Lage aus.
