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
HOLE_X, HOLE_Y = 79.7, 42.2       # nachgemessen am CYD (Datenblatt: 78 x 42)
LCD_X, LCD_Y, LCD_H = 69.2, 50.0, 4.0     # Höhe Platine -> Glas nachgemessen (4,0)
VIS_X, VIS_Y = 54.0, 44.0     # Bildbereich nachgemessen: 16 mm von beiden kurzen, 3 mm von beiden langen Kanten
WINDOW_OFFSET_X = 0.0          # sichtbare Fläche liegt 3 mm außermittig: +3 / -3, wenn die Ausrichtung feststeht
WINDOW_EXTRA_X = 2.0           # Bildbereich liegt mittig; je 1 mm Reserve gegen Messungenauigkeit

# ---- Blende
T = POCKET_DEPTH               # bündig mit der Gehäuseoberfläche
SKIN = 1.5                     # Wand vor dem Display (Tasche fürs Modul = LCD_H + 0,2)
LCD_FIT = 0.3                  # Luft ums Displaymodul pro Seite
RELIEF = 1.2                   # flache Aussparung über der ganzen Platine (Bauteile vorne)
PAD_D = 7.0                    # Auflagen um die Schraublöcher
PILOT_D = 2.6                  # M3 selbstschneidend (oder M2,5 mit 2,2)
CHAMFER = 1.4                  # Fase am Fenster vorne, 45°: mit der Sichtseite unten ohne Stützen druckbar

bx, by = POCKET_X - 2 * FIT, POCKET_Y - 2 * FIT
body = (cq.Workplane("XY").rect(bx, by).extrude(T)
        .edges("|Z").fillet(POCKET_R - FIT))

# umlaufende Rastnut; ihre untere Flanke 45° schräg, damit sie mit der Sichtseite unten ohne Stützen druckt
def rrect(w, h, r):
    return cq.Sketch().rect(w, h).vertices().fillet(r)
z_top = SNAP_Z + SNAP_H / 2
z_full = z_top - SNAP_H            # volle Tiefe ab hier
z_start = z_full - SNAP_D          # Fasenbeginn
ri = POCKET_R - FIT - SNAP_D
straight = (cq.Workplane("XY").workplane(offset=z_full).rect(bx + 2, by + 2).extrude(z_top - z_full)
            .cut(cq.Workplane("XY").workplane(offset=z_full).placeSketch(rrect(bx - 2 * SNAP_D, by - 2 * SNAP_D, ri))
                 .extrude(z_top - z_full)))
flank = (cq.Workplane("XY").workplane(offset=z_start).rect(bx + 2, by + 2).extrude(z_full - z_start)
         .cut(cq.Workplane("XY").workplane(offset=z_start)
              .placeSketch(rrect(bx, by, POCKET_R - FIT), rrect(bx - 2 * SNAP_D, by - 2 * SNAP_D, ri).moved(cq.Location((0, 0, z_full - z_start))))
              .loft()))
body = body.cut(straight).cut(flank)

# kleine Fase vorne außen: gegen den Elefantenfuß der ersten Schicht (Sichtseite liegt aufm Bett)
EDGE = 0.3
edge = (cq.Workplane("XY").workplane(offset=T - EDGE).rect(bx + 2, by + 2).extrude(EDGE)
        .cut(cq.Workplane("XY").workplane(offset=T - EDGE)
             .placeSketch(rrect(bx, by, POCKET_R - FIT), rrect(bx - 2 * EDGE, by - 2 * EDGE, POCKET_R - FIT - EDGE).moved(cq.Location((0, 0, EDGE))))
             .loft()))
body = body.cut(edge)

# Unterseite: Aussparung für die Platinen-Vorderseite, Pads um die Löcher bleiben stehen
relief = cq.Workplane("XY").rect(PCB_X + 0.6, PCB_Y + 0.6).extrude(RELIEF)
for sx in (-1, 1):
    for sy in (-1, 1):
        relief = relief.cut(cq.Workplane("XY").center(sx * HOLE_X / 2, sy * HOLE_Y / 2).circle(PAD_D / 2).extrude(RELIEF))
body = body.cut(relief)
# Displaymodul
body = body.cut(cq.Workplane("XY").rect(LCD_X + 2 * LCD_FIT, LCD_Y + 2 * LCD_FIT).extrude(T - SKIN))
# Fenster mit Fase nach vorne
wx, wy = VIS_X + WINDOW_EXTRA_X, VIS_Y + 1.0
window = (cq.Workplane("XY").workplane(offset=T - SKIN - 0.01).center(WINDOW_OFFSET_X, 0)
          .rect(wx, wy).workplane(offset=SKIN + 0.02).rect(wx + 2 * CHAMFER, wy + 2 * CHAMFER).loft())
body = body.cut(window)
# Schraublöcher von unten
for sx in (-1, 1):
    for sy in (-1, 1):
        body = body.cut(cq.Workplane("XY").center(sx * HOLE_X / 2, sy * HOLE_Y / 2).circle(PILOT_D / 2).extrude(T - 0.8))   # M3 x 6

if __name__ == "__main__":
    import sys
    out = sys.argv[1] if len(sys.argv) > 1 else "."
    cq.exporters.export(body, f"{out}/cyd_blende.step")
    cq.exporters.export(body, f"{out}/cyd_blende.stl", tolerance=0.02, angularTolerance=0.1)
    bb = body.val().BoundingBox()
    print("bbox", round(bb.xlen, 2), round(bb.ylen, 2), round(bb.zlen, 2), "volume", round(body.val().Volume(), 1))
