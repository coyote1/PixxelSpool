"""Blende für das CYD (ESP32-2432S028R) in der schrägen Display-Tasche des SpoolmanScale-Gehäuses
(housing NFC reader left). Ersetzt die Halterung des WT32-SC01 Plus, das Gehäuse bleibt unverändert.

Koordinaten der Blende: X quer zum Gehäuse (lange CYD-Seite), Y entlang der Schräge, Z = Dicke,
Sichtseite oben (Z = T). Zum Drucken umdrehen: Sichtseite aufs Bett.

Maße aus der Gehäuse-STL (in der Ebene der Schräge gemessen):
  Tasche 92,6 x 60,3 mm, 5,7 mm tief, Ecken r ~2,7; darunter Durchbruch 91,0 x 57,5 mm.
CYD (Datenblatt): Platine 86 x 50 x 1,6, Löcher 78 x 42 (4 mm vom Rand), Displaymodul 69,2 x 50, ~4,5 hoch,
sichtbare Fläche 58,4 x 45.
"""
import cadquery as cq

# ---- Gehäuse-Tasche
POCKET_X, POCKET_Y, POCKET_DEPTH, POCKET_R = 92.6, 60.3, 5.7, 3.0
FIT = 0.15                     # Luft pro Seite in der Tasche
# Die Tasche hat 8 Rastnasen (0,3 mm, 0,6 mm hoch, 2,6 mm unter der Oberfläche, für die alte Display-Blende).
# Eine umlaufende Nut in der Blende rastet dort ein.
SNAP_Z = 2.58                  # Mitte der Nasen über der Unterseite der Blende
SNAP_H, SNAP_D = 0.9, 0.5      # Nut: Höhe, Tiefe (ab Blendenkante)

# ---- CYD
PCB_X, PCB_Y = 86.0, 50.0
HOLE_X, HOLE_Y = 78.0, 42.0
LCD_X, LCD_Y, LCD_H = 69.2, 50.0, 4.5
VIS_X, VIS_Y = 58.4, 45.0
WINDOW_OFFSET_X = 0.0          # sichtbare Fläche liegt 3 mm außermittig: +3 / -3, wenn die Ausrichtung feststeht
WINDOW_EXTRA_X = 6.0           # solange unbekannt: Fenster in X um je 3 mm größer, damit beide Lagen passen

# ---- Blende
T = POCKET_DEPTH               # bündig mit der Gehäuseoberfläche
SKIN = 0.9                     # Wand vor dem Display
LCD_FIT = 0.3                  # Luft ums Displaymodul pro Seite
RELIEF = 1.2                   # flache Aussparung über der ganzen Platine (Bauteile vorne)
PAD_D = 7.0                    # Auflagen um die Schraublöcher
PILOT_D = 2.6                  # M3 selbstschneidend (oder M2,5 mit 2,2)
CHAMFER = 1.2                  # Fase am Fenster vorne

bx, by = POCKET_X - 2 * FIT, POCKET_Y - 2 * FIT
body = (cq.Workplane("XY").rect(bx, by).extrude(T)
        .edges("|Z").fillet(POCKET_R - FIT))

# umlaufende Rastnut
ring = (cq.Workplane("XY").workplane(offset=SNAP_Z - SNAP_H / 2).rect(bx + 2, by + 2).extrude(SNAP_H)
        .cut(cq.Workplane("XY").workplane(offset=SNAP_Z - SNAP_H / 2)
             .rect(bx - 2 * SNAP_D, by - 2 * SNAP_D).extrude(SNAP_H).edges("|Z").fillet(POCKET_R - FIT - SNAP_D)))
body = body.cut(ring)

# Unterseite: Aussparung für die Platinen-Vorderseite, Pads um die Löcher bleiben stehen
relief = cq.Workplane("XY").rect(PCB_X + 0.6, PCB_Y + 0.6).extrude(RELIEF)
for sx in (-1, 1):
    for sy in (-1, 1):
        relief = relief.cut(cq.Workplane("XY").center(sx * HOLE_X / 2, sy * HOLE_Y / 2).circle(PAD_D / 2).extrude(RELIEF))
body = body.cut(relief)
# Displaymodul
body = body.cut(cq.Workplane("XY").rect(LCD_X + 2 * LCD_FIT, LCD_Y + 2 * LCD_FIT).extrude(T - SKIN))
# Fenster mit Fase nach vorne
wx, wy = VIS_X + WINDOW_EXTRA_X + 0.4, VIS_Y + 0.4
window = (cq.Workplane("XY").workplane(offset=T - SKIN - 0.01).center(WINDOW_OFFSET_X, 0)
          .rect(wx, wy).workplane(offset=SKIN + 0.02).rect(wx + 2 * CHAMFER, wy + 2 * CHAMFER).loft())
body = body.cut(window)
# Schraublöcher von unten
for sx in (-1, 1):
    for sy in (-1, 1):
        body = body.cut(cq.Workplane("XY").center(sx * HOLE_X / 2, sy * HOLE_Y / 2).circle(PILOT_D / 2).extrude(T - SKIN))

if __name__ == "__main__":
    import sys
    out = sys.argv[1] if len(sys.argv) > 1 else "."
    cq.exporters.export(body, f"{out}/cyd_blende.step")
    cq.exporters.export(body, f"{out}/cyd_blende.stl", tolerance=0.02, angularTolerance=0.1)
    bb = body.val().BoundingBox()
    print("bbox", round(bb.xlen, 2), round(bb.ylen, 2), round(bb.zlen, 2), "volume", round(body.val().Volume(), 1))
